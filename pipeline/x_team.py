"""X marketing team: copywriters, a review panel and an editor discuss and check each other's posts for the week.

    python -m pipeline.x_team --start 2026-12-05 --days 7   # needs runs/x-week-20261205/x_refs.json (x_scout)

Owner (2026-12-05 22:47): not one line of agents, a team that discusses and checks each other. Each role is its own
Claude call with its own prompt file (prompts/x_team_*_v1.md); roles see only what the meeting hands them.
  0. researcher      prompts/x_patterns_v1.md: formats shared by >= 3 accounts (patterns.json is reused if present)
  1. copywriters     two writers with different angles draft candidates for every day, independently
  2. code checks     owner's banned characters and phrases, X length, no links or hashtags, overlap with every
                     reference post (pipeline.x_week.originality)
  3. panel, round 1  brand guardian, target reader, growth marketer, copy watch: score 1-5, pass / fix / block, comment
  4. revision        each writer answers the panel on its own drafts: revise, keep (with its reason) or withdraw
  5. panel, round 2  the same four judge the revised drafts, seeing the writer's reply
  6. editor          picks one per day with a reason; code enforces: nothing blocked by code checks or by a
                     blocking role (config/x.yaml team.blocking_roles) in the final round
Output in runs/x-week-<date>/: plan.json (posts[].x_text for tools/x_post.py), plan.md, meeting.md (the whole
discussion, for the owner and the report). The week's pattern hypothesis goes into docs/hypotheses.md first.
"""
import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from pydantic import BaseModel

from pipeline import product as prod
from pipeline.config import ROOT, load_settings
from pipeline.experiment import cfg as exp_cfg
from pipeline.experiment import log, now_iso, read_json, text_issues, write_json
from pipeline.x_scout import x_week_dir
from pipeline.x_week import (Drafts, Patterns, brand_rules_for_posts, originality, owner_notes, prompt_body,
                             register_hypothesis, valid_patterns, write_voice)
from tools.x_api import weighted_length


class ReviewItem(BaseModel):
    cid: str
    score: int
    verdict: str
    comment: str
    suggestion: str


class PanelReview(BaseModel):
    items: list[ReviewItem]


class RevisionItem(BaseModel):
    cid: str
    action: str
    text: str
    fact: str
    reply: str


class Revisions(BaseModel):
    items: list[RevisionItem]


class Pick(BaseModel):
    day: int
    cid: str
    reason: str


class Picks(BaseModel):
    picks: list[Pick]


def code_issues(text: str, pattern: str, names: set, refs: list[dict], wcfg: dict, pub: dict) -> tuple[list, dict]:
    issues = [i for i in text_issues(text) if i["level"] == "block"]
    if weighted_length(text, pub["url_weight"]) > wcfg["max_draft_weighted"]:
        issues.append({"level": "block", "what": "too long"})
    if re.search(r"https?://|@\w|#\S", text):
        issues.append({"level": "block", "what": "link, handle or hashtag in text"})
    if pattern not in names:
        issues.append({"level": "block", "what": f"unknown pattern {pattern}"})
    orig = originality(text, refs, wcfg["originality"])
    if orig["block"]:
        issues.append({"level": "block", "what": f"overlaps reference {orig['ref']}"})
    return issues, orig


def final_blocked(c: dict, blocking: list[str]) -> bool:
    return bool(c["code_issues"]) or any(c["reviews"].get(r, {}).get("verdict") == "block" for r in blocking)


def avg_score(c: dict) -> float:
    s = [v["score"] for v in c["reviews"].values() if isinstance(v.get("score"), int)]
    return round(sum(s) / len(s), 2) if s else 0.0


def enforce(picks: dict, cands: list[dict], days: int, blocking: list[str]) -> list[tuple[dict | None, str]]:
    """Per day: the editor's pick if it is allowed; else the best-scored allowed candidate (reason says so); else none."""
    out = []
    for d in range(1, days + 1):
        ok = [c for c in cands if c["day"] == d and not c.get("withdrawn") and not final_blocked(c, blocking)]
        p = picks.get(d)
        chosen = next((c for c in ok if p and c["cid"] == p["cid"]), None)
        if chosen:
            out.append((chosen, p["reason"]))
        elif p and p["cid"] == "" and not ok:
            out.append((None, p["reason"]))
        elif ok:
            best = max(ok, key=avg_score)
            why = "편집장 선택이 규칙상 안 돼서(막힘 또는 없음) 패널 평균이 가장 높은 후보로 대신함"
            out.append((best, why + (f". 편집장 메모: {p['reason']}" if p else "")))
        else:
            out.append((None, p["reason"] if p else "올릴 수 있는 후보가 없음"))
    return out


# revise2/panel3 (owner 2026-12-06 22:26: the meeting writes until it has a post, it does not give up): a third round
# runs only for days where no allowed draft averages 4 after round 2.
class Idea(BaseModel):
    day: int
    scene: str
    first_line: str
    app_role: str


class Ideas(BaseModel):
    ideas: list[Idea]


class DayPick(BaseModel):
    day: int
    idx: list[int]
    why: str


class IdeaPicks(BaseModel):
    days: list[DayPick]


STAGES = ["patterns", "ideas", "write", "panel1", "revise", "panel2", "revise2", "panel3", "editor"]


def _parallel(jobs: list):
    """Run independent model calls at once (each stage fits in one short command). jobs: [(key, fn)] -> {key: result}."""
    with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as ex:
        futs = {k: ex.submit(fn) for k, fn in jobs}
        return {k: f.result() for k, f in futs.items()}


def recent_posts(week, start: date, pattern: str, days: int = 21) -> str:
    """Texts of the product's posts planned in the last few weeks (other week folders), so the idea round does not
    repeat an ingredient (owner 2026-12-06 22:52: stuck on 콩나물 and 두부)."""
    out = []
    glob = pattern.split("/")[-1].replace("{yyyymmdd}", "*")
    for f in sorted((ROOT / "runs").glob(f"{glob}/plan.json")):
        if f.parent == week:
            continue
        try:
            plan = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for p in plan.get("posts", []):
            try:
                if 0 < (start - date.fromisoformat(p["date"])).days <= days:
                    out.append(f"- {p['date']}: " + p.get("x_text", "").replace("\n", " / "))
            except (KeyError, ValueError):
                continue
    return "\n".join(out) or "(none)"


def run(week, start: date, days: int, call, xcfg: dict | None = None, max_stages: int | None = None,
        product: dict | None = None) -> dict | None:
    """Run the meeting from where team_state.json left off. max_stages=1 runs one stage and returns None unless the
    meeting finished (pipeline.x_team --step), so each command stays short. Returns the plan when done."""
    xcfg = xcfg or load_settings("x")
    ctx = prod.context(product, start, days)
    voice = (product or {}).get("voice_file", "config/x_voice.md")
    wcfg, tcfg, pub = xcfg["week"], ctx["team"], xcfg["publish"]
    refs_path = week / "x_refs.json"
    if not refs_path.exists():
        sys.exit(f"{refs_path} 이 없어요. 먼저 python -m pipeline.x_scout --week {start} 을 돌리세요.")
    refs = [r for r in read_json(refs_path).get("posts", []) if r.get("text")]
    if not refs:
        sys.exit("x_refs.json에 원문이 있는 참고 글이 없어요.")
    lcfg = {"model": tcfg["model"], "effort": tcfg["effort"], "max_tokens": tcfg["max_tokens"]}
    prm = {k: prompt_body(v) for k, v in tcfg["prompts"].items()}
    by_id = {r["id"]: r for r in refs}
    blocking = tcfg["blocking_roles"]
    dates = [start + timedelta(days=i) for i in range(days)]
    days_txt = ctx["days_txt"]
    common = dict(app_description=ctx["app_description"], app_menus=ctx["app_menus"], brand_rules=ctx["brand_rules"])
    common["recent_posts"] = recent_posts(week, start, (product or {}).get("week_dir", "runs/x-week-{yyyymmdd}"))
    common["owner_rules"] = owner_notes([], voice)   # the owner's own notes (voice file, 사람), for panel and editor
    max_chars = wcfg["max_draft_weighted"] // 2

    state_file = week / "team_state.json"
    st = read_json(state_file) if state_file.exists() else {
        "start": start.isoformat(), "days": days, "done": [], "patterns": None, "cands": [], "minutes": [], "usage": {}}
    if st["start"] != start.isoformat() or st["days"] != days:
        sys.exit(f"{state_file.name}는 {st['start']}부터 {st['days']}일 회의예요. 새로 하려면 그 파일 이름을 바꾸세요.")
    pat_file = week / "patterns.json"
    if st["patterns"] is None and pat_file.exists():
        st["patterns"] = read_json(pat_file)["patterns"]
        st["done"].append("patterns")
    cands, minutes, usage = st["cands"], st["minutes"], st["usage"]

    def save():
        write_json(state_file, st)

    def names():
        return {p["name"] for p in st["patterns"]}

    def panel(round_no: int, note: str):
        live = [c for c in cands if not c["code_issues"] and not c.get("withdrawn") and (round_no < 3 or not c["reviews"])]
        minutes.extend([f"## {({1: '2', 2: '4', 3: '4c'})[round_no]}. 패널 {round_no}차 평가", ""])
        if not live:
            minutes.extend(["(평가할 후보 없음)", ""])
            return
        view = json.dumps([{"cid": c["cid"], "day": c["day"], "pattern": c["pattern"], "text": c["text"],
                            "fact": c["fact"], "writer_reply": c.get("reply", ""),
                            "closest_reference": (by_id.get(c["originality"]["ref"]) or {}).get("text", "")}
                           for c in live], ensure_ascii=False)
        res = _parallel([(pnl["key"], (lambda pnl=pnl: call(lcfg, prm["review"].format(
            **common, role=pnl["role"], focus=pnl["focus"], round_note=note, candidates=view), PanelReview)))
            for pnl in tcfg["panel"]])
        for pnl in tcfg["panel"]:
            parsed, usage[f"panel{round_no}_{pnl['key']}"] = res[pnl["key"]]
            got = {i.cid: i.model_dump() for i in parsed.items}
            for c in live:
                r = got.get(c["cid"]) or {"cid": c["cid"], "score": 0, "verdict": "fix",
                                          "comment": "(이 패널이 평가를 내지 않음)", "suggestion": ""}
                if r["verdict"] not in ("pass", "fix", "block"):
                    r["verdict"] = "fix"
                c["reviews"][pnl["key"]] = r
            minutes.append(f"### {pnl['role']}")
            minutes.extend([f"- {c['cid']} {c['reviews'][pnl['key']]['score']}점 [{c['reviews'][pnl['key']]['verdict']}] "
                            f"{c['reviews'][pnl['key']]['comment']}"
                            + (f" 제안: {c['reviews'][pnl['key']]['suggestion']}" if c['reviews'][pnl['key']]['suggestion'] else "")
                            for c in live])
            minutes.append("")

    def weak_days() -> list[int]:
        """Days with no allowed draft averaging 4 or more."""
        out = []
        for d in range(1, len(dates) + 1):
            ok = [c for c in cands if c["day"] == d and not c.get("withdrawn") and not c["code_issues"]
                  and not final_blocked(c, blocking)]
            if not any(avg_score(c) >= 4 for c in ok):
                out.append(d)
        return out

    def revise(rnd: int, days_only):
        minutes.extend([f"## {3 if rnd == 1 else '4b'}. 카피라이터 답변과 수정" + ("" if rnd == 1 else " (2차, 4점 후보가 없던 날만)"), ""])
        jobs = []
        for w in tcfg["writers"]:
            mine = [c for c in cands if c["writer"] == w["key"] and not c["code_issues"] and not c.get("withdrawn")
                    and (days_only is None or c["day"] in days_only)]
            if not mine:
                continue
            drafts = json.dumps([{"cid": c["cid"], "day": c["day"], "pattern": c["pattern"], "text": c["text"],
                                  "fact": c["fact"],
                                  "panel": {k: {"score": v["score"], "verdict": v["verdict"], "comment": v["comment"],
                                                "suggestion": v["suggestion"]} for k, v in c["reviews"].items()}}
                                 for c in mine], ensure_ascii=False)
            jobs.append((w["key"], (lambda w=w, drafts=drafts: call(lcfg, prm["revise"].format(
                **common, role=w["role"], angle=w["angle"], max_chars=max_chars, drafts=drafts), Revisions))))
        res = _parallel(jobs) if jobs else {}
        for w in tcfg["writers"]:
            if w["key"] not in res:
                continue
            parsed, usage[f"revise_{w['key']}"] = res[w["key"]]
            answers = {i.cid: i for i in parsed.items}
            for c in [c for c in cands if c["writer"] == w["key"] and not c["code_issues"] and not c.get("withdrawn")
                      and (days_only is None or c["day"] in days_only)]:
                a = answers.get(c["cid"])
                c["history"].append({"round": rnd, "text": c["text"], "reviews": c["reviews"]})
                c["reviews"] = {}
                if a is None:
                    c["reply"] = "(답변 없음, 그대로 둠)"
                elif a.action == "withdraw":
                    c["withdrawn"], c["reply"] = True, a.reply
                else:
                    c["reply"] = a.reply
                    if a.action == "revise" and a.text.strip():
                        c["text"], c["fact"] = a.text.strip(), a.fact or c["fact"]
                        c["code_issues"], c["originality"] = code_issues(c["text"], c["pattern"], names(), refs,
                                                                         wcfg, pub)
                act = "철회" if c.get("withdrawn") else ("수정" if a and a.action == "revise" else "유지")
                minutes.append(f"- {c['cid']} {act}: {c['reply']}"
                               + (f"\n  -> {c['text'].replace(chr(10), ' / ')}" if act == "수정" else "")
                               + (f"  [코드 점검: {', '.join(i['what'] for i in c['code_issues'])}]"
                                  if c["code_issues"] else ""))
        minutes.append("")

    ran = 0
    for stage in STAGES:
        if stage in st["done"]:
            continue
        if max_stages is not None and ran >= max_stages:
            save()
            return None
        if stage == "patterns":
            ref_view = [{"ref": r["id"], "account": r.get("author_id") or r.get("username"),
                         "followers": r.get("followers"), "metrics": r.get("metrics"),
                         "owner_note": r.get("owner_note", ""), "text": r["text"]} for r in refs]
            parsed, usage["patterns"] = call(lcfg, prompt_body(wcfg["prompts"]["patterns"]).format(
                min_authors=wcfg["min_pattern_authors"], refs=json.dumps(ref_view, ensure_ascii=False)), Patterns)
            pats = valid_patterns([p.model_dump() for p in parsed.patterns], refs, wcfg["min_pattern_authors"])
            if not pats:
                sys.exit("서로 다른 계정 3곳 이상에 보이는 패턴이 없어요. 참고 글을 더하세요.")
            st["patterns"] = pats
            write_json(pat_file, {"made_at": now_iso(), "patterns": pats})
            write_voice(pats, now_iso(), voice)
        elif stage == "ideas" and "ideas" not in prm:
            st["ideas"] = {}                     # products without an idea round (Dochi's prompts)
        elif stage == "ideas":
            # owner 2026-12-06 22:32: many scene ideas first, the reader and growth pick, then the writers write those
            pat_view = json.dumps([{k: p[k] for k in ("name", "first_line", "structure", "skeleton")}
                                   for p in st["patterns"]], ensure_ascii=False, indent=1)
            got, usage["ideas"] = call(lcfg, prm["ideas"].format(**common, patterns=pat_view, days=days_txt,
                                                                   n=tcfg.get("ideas_per_day", 10)), Ideas)
            pool = [i.model_dump() for i in got.ideas if 1 <= i.day <= days]
            for k, i in enumerate(pool):
                i["idx"] = k
            picked, usage["idea_pick"] = call(lcfg, prm["idea_pick"].format(
                owner_rules=common["owner_rules"], ideas=json.dumps(pool, ensure_ascii=False),
                k=tcfg.get("ideas_picked", 3)), IdeaPicks)
            chosen = {}
            for dp in picked.days:
                chosen[dp.day] = [pool[i] for i in dp.idx if 0 <= i < len(pool) and pool[i]["day"] == dp.day]
            for d in range(1, days + 1):        # a day the pickers skipped keeps its first ideas
                if not chosen.get(d):
                    chosen[d] = [i for i in pool if i["day"] == d][:tcfg.get("ideas_picked", 3)]
            st["ideas"] = {str(d): v for d, v in chosen.items()}
            minutes.extend(["## 0b. 장면 아이디어", ""])
            for d in range(1, days + 1):
                minutes.append(f"### day {d}")
                ids = {i["idx"] for i in chosen[d]}
                minutes.extend(f"- {'[채택] ' if i['idx'] in ids else ''}{i['first_line']} / {i['scene']}"
                               for i in pool if i["day"] == d)
                why = next((dp.why for dp in picked.days if dp.day == d), "")
                if why:
                    minutes.append(f"- 고른 이유: {why}")
                minutes.append("")
        elif stage == "write":
            minutes.extend(["## 0. 리서처: 이번 주 패턴", ""]
                           + [f"- {p['name']} (계정 {p['authors']}곳): {p['skeleton']}" for p in st["patterns"]]
                           + ["", "## 1. 카피라이터 초안", ""])
            pat_view = json.dumps([{k: p[k] for k in ("name", "first_line", "structure", "product_mention", "ending",
                                                      "skeleton")} for p in st["patterns"]], ensure_ascii=False, indent=1)
            res = _parallel([(w["key"], (lambda w=w: call(lcfg, prm["writer"].format(
                **common, role=w["role"], angle=w["angle"], avoid_words=ctx["avoid_words"],
                patterns=pat_view, owner_notes=owner_notes(refs, voice), days=days_txt,
                n=tcfg["candidates_per_writer_per_day"], max_chars=max_chars,
                ideas=json.dumps(st.get("ideas") or {}, ensure_ascii=False)), Drafts))) for w in tcfg["writers"]])
            for w in tcfg["writers"]:
                parsed, usage[f"write_{w['key']}"] = res[w["key"]]
                k = 0
                for c in parsed.candidates:
                    if not 1 <= c.day <= days:
                        continue
                    k += 1
                    text = c.text.strip()
                    issues, orig = code_issues(text, c.pattern, names(), refs, wcfg, pub)
                    cands.append({"cid": f"{w['key']}{k}", "writer": w["key"], "day": c.day, "pattern": c.pattern,
                                  "text": text, "fact": c.fact, "code_issues": issues, "originality": orig,
                                  "reviews": {}, "history": []})
                    minutes.append(f"- {w['role']} {w['key']}{k} (day {c.day}, {c.pattern}): {text.replace(chr(10), ' / ')}"
                                   + (f"  [코드 점검: {', '.join(i['what'] for i in issues)}]" if issues else ""))
            minutes.append("")
        elif stage == "panel1":
            panel(1, "This is round 1: the first drafts.")
        elif stage in ("revise", "revise2"):
            rnd = 1 if stage == "revise" else 2
            need = weak_days()
            if rnd == 2 and not need:
                minutes.extend(["## 4b. 2차 수정", "", "(모든 날에 4점 이상 후보가 있어 건너뜀)", ""])
            else:
                revise(rnd, None if rnd == 1 else need)
        elif stage == "panel2":
            panel(2, "This is round 2: the writers revised their drafts or kept them; writer_reply is their answer to "
                     "the round 1 comments. Judge the text as it is now.")
        elif stage == "panel3":
            if any(not c["reviews"] for c in cands if not c["code_issues"] and not c.get("withdrawn")):
                panel(3, "This is round 3: the writers rewrote the drafts for days that had no strong post yet; "
                         "writer_reply is their answer. Judge the text as it is now.")
        elif stage == "editor":
            final = [c for c in cands if not c.get("withdrawn")]
            view = json.dumps([{"cid": c["cid"], "day": c["day"], "pattern": c["pattern"], "text": c["text"],
                                "writer_reply": c.get("reply", ""), "blocked": final_blocked(c, blocking),
                                "panel": {k: {"score": v["score"], "verdict": v["verdict"], "comment": v["comment"]}
                                          for k, v in c["reviews"].items()}} for c in final], ensure_ascii=False)
            parsed, usage["editor"] = call(lcfg, prm["editor"].format(
                owner_rules=common["owner_rules"], days=days_txt, candidates=view,
                pattern_note="Over the week, use each pattern at least twice where the quality allows, so the team "
                             "learns which pattern brings readers."), Picks)
            st["picks"] = {str(p.day): p.model_dump() for p in parsed.picks}
        for k, v in list(usage.items()):   # pydantic usage may be any dict; keep it JSON-safe
            usage[k] = dict(v) if not isinstance(v, dict) else v
        st["done"].append(stage)
        save()
        ran += 1

    return finish(week, start, dates, st, tcfg, blocking, product, ctx["day_meta"])


def review_md(dates: list, cands: list, blocking: list, top: int = 3) -> str:
    """For the owner's review (2026-12-06 22:01: drafts get her review before posting): per day, the best drafts by
    panel average, picked or not, with the panel's lowest-scoring comment."""
    out = ["", "## 검토용 후보 (날마다 패널 평균 상위)", ""]
    for i, d in enumerate(dates, 1):
        day = sorted([c for c in cands if c["day"] == i and not c.get("withdrawn")], key=avg_score, reverse=True)[:top]
        out.append(f"### {d}")
        for c in day:
            worst = min(c["reviews"].values(), key=lambda r: r["score"]) if c.get("reviews") else {}
            mark = " (막힘)" if final_blocked(c, blocking) else ""
            out.append(f"- {c['cid']} 평균 {avg_score(c)}{mark}, {c['pattern']}")
            out.extend("  > " + ln for ln in c["text"].splitlines())
            if worst:
                out.append(f"  가장 낮은 평가 {worst['score']}점: {worst['comment']}")
        out.append("")
    return "\n".join(out)


def finish(week, start: date, dates: list, st: dict, tcfg: dict, blocking: list, product: dict | None = None,
           day_meta: list | None = None) -> dict:
    cands, minutes = st["cands"], st["minutes"]
    picks = {int(k): v for k, v in (st.get("picks") or {}).items()}
    chosen = enforce(picks, cands, len(dates), blocking)
    posts, skipped, decision = [], [], ["## 5. 편집장 결정", ""]
    day_meta = day_meta or [None] * len(dates)
    for d, (c, reason), meta in zip(dates, chosen, day_meta):
        if c is None:
            skipped.append(d.isoformat())
            decision.append(f"- {d}: 올리지 않음. {reason}")
            continue
        pid = f"{d:%m%d}-x"
        post = {"id": pid, "date": d.isoformat(), "condition": c["pattern"], "x_text": c["text"],
                "fact": c["fact"], "verdict": "pass", "panel_avg": avg_score(c), "editor_reason": reason,
                "chosen_from": c["cid"], "issues": [], "originality": c["originality"]}
        if meta and "slug" in meta:   # products with one app per day (config/products/*.yaml)
            post.update(app=meta["slug"], app_url=meta["url"], lang=meta["lang"], link=prod.link(product, pid, meta))
        elif meta and meta.get("format"):   # Palette Kitchen: the day's format; "screen" posts carry the recording
            post["format"] = meta["format"]
            pv = load_settings("x").get("palette_video") or {}
            if meta["format"] == "screen" and pv.get("shots", {}).get("screen"):
                app = pv["apps"][0]
                post.update(app=app["slug"], app_url=app["url"], lang="ko",
                            shots={"steps": pv["shots"]["screen"], "note": "config/x.yaml palette_video.shots.screen"})
        posts.append(post)
        decision.append(f"- {d}: {c['cid']} ({c['pattern']}, 패널 평균 {avg_score(c)}). {reason}")
    plan = {"week": start.isoformat(), "kind": "x", "product": (product or {}).get("key", "palette"), "made_at": now_iso(),
            "source": "pipeline/x_team.py, " + ", ".join(tcfg["prompts"].values()) + f", {tcfg['model']}",
            "patterns": st["patterns"], "posts": posts, "skipped_days": skipped, "candidates": cands}
    write_json(week / "plan.json", plan)
    (week / "plan.md").write_text(render_md(plan) + review_md(dates, cands, blocking), encoding="utf-8")
    (week / "meeting.md").write_text(f"# X 마케팅 팀 회의록 {start} ({now_iso()})\n\n"
                                     + "\n".join(minutes + decision) + "\n", encoding="utf-8")
    log(week, "stages", {"stage": "x_team", "model": tcfg["model"], "usage": st["usage"],
                         "picked": {p["date"]: p["chosen_from"] for p in posts}})
    register_hypothesis(plan, label="Dochi X" if product else "X", utm="d<MMDD>" if product else "x<MMDD>")
    return plan


def render_md(plan: dict) -> str:
    L = [f"# X 주간 글 {plan['week']} (마케팅 팀)", "", f"만든 방법: {plan['source']}", "",
         "패턴: " + ", ".join(f"{p['name']}(계정 {p['authors']}곳)" for p in plan["patterns"]), "",
         "회의 과정은 meeting.md", "", "## 고른 글", ""]
    for p in plan["posts"]:
        L += [f"### {p['date']} {p['id']} (패턴: {p['condition']}, 패널 평균 {p['panel_avg']}, {p['chosen_from']})"
              + (f" [{p['app']}, {p['lang']}]" if p.get("app") else ""), "",
              p["x_text"], "", f"편집장: {p['editor_reason']}", ""]
    if plan["skipped_days"]:
        L += [f"올리지 않는 날: {', '.join(plan['skipped_days'])}", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--start", required=True, help="first posting day, YYYY-MM-DD (same as x_scout --week)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--product", default="palette", help="palette (default) or a config/products/<name>.yaml")
    ap.add_argument("--step", action="store_true",
                    help="run only the next stage and stop (state in team_state.json); run again to continue")
    a = ap.parse_args()
    start = date.fromisoformat(a.start)
    product = prod.load(a.product)
    week = prod.week_dir(product, start)
    if (week / "plan.json").exists():
        sys.exit(f"{week.name}/plan.json 이 이미 있어요. 다시 만들려면 plan.json과 team_state.json 이름을 바꾼 뒤 실행하세요.")
    from pipeline.llm import call   # Claude subscription (CLAUDE_CODE_OAUTH_TOKEN) first, else the API key
    plan = run(week, start, a.days, call, max_stages=1 if a.step else None, product=product)
    if plan is None:
        st = read_json(week / "team_state.json")
        left = [s for s in STAGES if s not in st["done"]]
        print(f"끝낸 단계: {', '.join(st['done'])} / 남은 단계: {', '.join(left)} (다시 실행하면 이어서)")
        return
    print((week / "plan.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
