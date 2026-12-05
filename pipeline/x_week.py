"""X week: patterns from well-promoted posts -> our app posts -> independent checks -> one post per day.

    python -m pipeline.x_week --start 2026-12-05 --days 7       # needs runs/x-week-20261205/x_refs.json (x_scout)
    python -m pipeline.x_week --start 2026-12-05 --show-prompt  # print the pattern prompt, call nothing

Agents (docs/tasks/x_pipeline.md), each its own Claude call with its own prompt file; none sees another's prompt:
  1. pattern analyst  prompts/x_patterns_v1.md  -> patterns shown by >= min_pattern_authors accounts (code re-checks)
                                                  -> config/x_voice.md "자동" part (the owner's "사람" part is kept)
  2. writer           prompts/x_write_v1.md     -> candidates_per_day posts per day, each naming its pattern
  3. code checks      owner's banned characters and phrases, X length, no links or hashtags, overlap with every
                      reference post (longest shared run of characters, 3-gram overlap)
  4. reviewer         prompts/x_review_v1.md    -> copying (against the closest reference), brand rules, app claims,
                                                  invented facts, awkward Korean: pass / fix / block
  5. editor (code)    per day: a pass candidate (else fix) whose pattern has been used least so far; never block
Output in runs/x-week-<date>/: plan.json (posts[].x_text for tools/x_post.py, every candidate with its checks),
plan.md (for reading). This week's pattern hypothesis is appended to docs/hypotheses.md before anything is posted.
Settings: config/x.yaml week. Posting: tools/x_post.py (--today --auto for the scheduled run).
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from difflib import SequenceMatcher

from pydantic import BaseModel

from pipeline.config import ROOT, load_settings
from pipeline.experiment import cfg as exp_cfg
from pipeline.experiment import log, now_iso, read_json, text_issues, write_json
from pipeline.x_scout import x_week_dir
from tools.x_api import weighted_length

POST_SECTIONS = ("## Value to convey", "## Never (owner's rules)")


class Pattern(BaseModel):
    name: str
    first_line: str
    structure: str
    product_mention: str
    ending: str
    skeleton: str
    why: str
    refs: list[str]


class Patterns(BaseModel):
    patterns: list[Pattern]


class Candidate(BaseModel):
    day: int
    pattern: str
    text: str
    fact: str


class Drafts(BaseModel):
    candidates: list[Candidate]


class Issue(BaseModel):
    rule: str
    quote: str
    why: str


class Verdict(BaseModel):
    cid: str
    verdict: str
    issues: list[Issue]


class Review(BaseModel):
    verdicts: list[Verdict]


# -- small pure helpers (tested) -------------------------------------------------------------------------------------
def brand_rules_for_posts() -> str:
    text = (ROOT / "config" / "brand_rules.md").read_text(encoding="utf-8")
    return "\n\n".join(("## " + b).strip() for b in text.split("\n## ")[1:] if ("## " + b).startswith(POST_SECTIONS))


def _norm(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s or "")


def jaccard3(a: str, b: str) -> float:
    A = {a[i:i + 3] for i in range(len(a) - 2)}
    B = {b[i:i + 3] for i in range(len(b) - 2)}
    return round(len(A & B) / len(A | B), 3) if A and B else 0.0


def originality(text: str, refs: list[dict], ocfg: dict) -> dict:
    """Closest reference by 3-gram overlap and the longest shared run of characters (spaces and punctuation removed)."""
    t = _norm(text)
    best = {"ref": None, "jaccard3": 0.0, "common_chars": 0}
    for r in refs:
        rt = _norm(r.get("text", ""))
        if not rt:
            continue
        j = jaccard3(t, rt)
        c = SequenceMatcher(None, t, rt, autojunk=False).find_longest_match(0, len(t), 0, len(rt)).size
        if best["ref"] is None or (j, c) > (best["jaccard3"], best["common_chars"]):   # always name one reference
            best = {"ref": r["id"], "jaccard3": j, "common_chars": c}
    best["block"] = best["common_chars"] >= ocfg["min_common_chars"] or best["jaccard3"] >= ocfg["max_jaccard3"]
    return best


def valid_patterns(patterns: list[dict], refs: list[dict], min_authors: int) -> list[dict]:
    author = {r["id"]: (r.get("author_id") or r.get("username")) for r in refs}
    out = []
    for p in patterns:
        authors = {author[i] for i in p.get("refs", []) if i in author}
        if len(authors) >= min_authors:
            out.append({**p, "authors": len(authors)})
    return out


def pick(day_options: list[list[dict]]) -> list[dict | None]:
    """Editor: per day, pass before fix (never block); among those, the pattern used least so far; then the order given."""
    used, out = {}, []
    for opts in day_options:
        ok = [o for o in opts if o["verdict"] == "pass"] or [o for o in opts if o["verdict"] == "fix"]
        if not ok:
            out.append(None)
            continue
        c = min(ok, key=lambda o: (used.get(o["pattern"], 0), opts.index(o)))
        used[c["pattern"]] = used.get(c["pattern"], 0) + 1
        out.append(c)
    return out


def write_voice(patterns: list[dict], made: str, rel: str = "config/x_voice.md") -> None:
    path = ROOT / rel
    text = path.read_text(encoding="utf-8") if path.exists() else "# X 글 패턴\n\n## 사람\n\n## 자동\n"
    head = text.split("\n## 자동", 1)[0].rstrip() + "\n\n## 자동\n"
    lines = [f"({made}, pipeline.x_week)", ""]
    for p in patterns:
        lines += [f"### {p['name']} (계정 {p['authors']}곳)", f"- 첫 줄: {p['first_line']}", f"- 구조: {p['structure']}",
                  f"- 앱을 꺼내는 곳: {p['product_mention']}", f"- 끝: {p['ending']}", f"- 뼈대: {p['skeleton']}",
                  f"- 왜: {p['why']}", ""]
    path.write_text(head + "\n".join(lines), encoding="utf-8")


def owner_notes(refs: list[dict], rel: str = "config/x_voice.md") -> str:
    path = ROOT / rel
    mine = ""
    if path.exists():
        t = path.read_text(encoding="utf-8")
        if "## 사람" in t:
            mine = t.split("## 사람", 1)[1].split("\n## ", 1)[0].strip()
    picked = [f"- {r['owner_note']}" for r in refs if r.get("owner") and r.get("owner_note")]
    return "\n".join(x for x in [mine, *picked] if x) or "(none)"


def prompt_body(path) -> str:
    return (ROOT / path).read_text(encoding="utf-8").split("## Prompt", 1)[1].split("\n## Notes", 1)[0].strip()


# -- the run ---------------------------------------------------------------------------------------------------------
def run(week, start: date, days: int, call, xcfg: dict | None = None) -> dict:
    """`call(cfg, prompt, schema) -> (parsed, usage)` is pipeline.reels_common.call_claude (a fake in tests)."""
    xcfg = xcfg or load_settings("x")
    wcfg, pub = xcfg["week"], xcfg["publish"]
    refs_path = week / "x_refs.json"
    if not refs_path.exists():
        sys.exit(f"{refs_path} 이 없어요. 먼저 python -m pipeline.x_scout --week {start} 을 돌리세요.")
    refs = [r for r in read_json(refs_path).get("posts", []) if r.get("text")]
    if not refs:
        sys.exit("x_refs.json에 원문이 있는 참고 글이 없어요(14일이 지났거나 고른 글이 없음).")
    wp = exp_cfg()["week_plan"]
    lcfg = {"model": wcfg["model"], "effort": wcfg["effort"], "max_tokens": wcfg["max_tokens"]}
    prm = {k: prompt_body(v) for k, v in wcfg["prompts"].items()}
    usage = {}

    # 1. pattern analyst
    ref_view = [{"ref": r["id"], "account": r.get("author_id") or r.get("username"), "followers": r.get("followers"),
                 "metrics": r.get("metrics"), "owner_note": r.get("owner_note", ""), "text": r["text"]} for r in refs]
    parsed, usage["patterns"] = call(lcfg, prm["patterns"].format(min_authors=wcfg["min_pattern_authors"],
                                                                  refs=json.dumps(ref_view, ensure_ascii=False)), Patterns)
    patterns = valid_patterns([p.model_dump() for p in parsed.patterns], refs, wcfg["min_pattern_authors"])
    if not patterns:
        sys.exit(f"서로 다른 계정 {wcfg['min_pattern_authors']}곳 이상에 보이는 패턴이 없어요. "
                 "참고 글을 더하세요(manual.md 또는 자동 검색).")
    write_voice(patterns, now_iso())

    # 2. writer
    dates = [start + timedelta(days=i) for i in range(days)]
    pat_view = [{k: p[k] for k in ("name", "first_line", "structure", "product_mention", "ending", "skeleton")}
                for p in patterns]
    common = dict(app_description=wp["app_description"].strip(),
                  app_menus=", ".join(wp.get("app_menus") or []) or "(none)", brand_rules=brand_rules_for_posts())
    parsed, usage["write"] = call(lcfg, prm["write"].format(
        **common, avoid_words=", ".join(wp.get("avoid_words") or []) or "(none)",
        patterns=json.dumps(pat_view, ensure_ascii=False, indent=1), owner_notes=owner_notes(refs),
        days="\n".join(f"- Day {i + 1}: {d}" for i, d in enumerate(dates)),
        n=wcfg["candidates_per_day"], max_chars=wcfg["max_draft_weighted"] // 2), Drafts)
    names = {p["name"] for p in patterns}

    # 3. code checks
    cands = []
    for k, c in enumerate(parsed.candidates):
        if not 1 <= c.day <= days:
            continue
        text = c.text.strip()
        issues = [i for i in text_issues(text) if i["level"] == "block"]
        if weighted_length(text, pub["url_weight"]) > wcfg["max_draft_weighted"]:
            issues.append({"level": "block", "what": "too long"})
        if re.search(r"https?://|@\w|#\S", text):
            issues.append({"level": "block", "what": "link, handle or hashtag in text"})
        if c.pattern not in names:
            issues.append({"level": "block", "what": f"unknown pattern {c.pattern}"})
        orig = originality(text, refs, wcfg["originality"])
        if orig["block"]:
            issues.append({"level": "block", "what": f"overlaps reference {orig['ref']}"})
        cands.append({"cid": f"c{k + 1}", "day": c.day, "pattern": c.pattern, "text": text, "fact": c.fact,
                      "code_issues": issues, "originality": orig})

    # 4. reviewer (only candidates that passed the code checks)
    by_id = {r["id"]: r for r in refs}
    live = [c for c in cands if not c["code_issues"]]
    verdicts = {}
    if live:
        view = [{"cid": c["cid"], "text": c["text"], "pattern": c["pattern"],
                 "closest_reference": (by_id.get(c["originality"]["ref"]) or {}).get("text", "")} for c in live]
        parsed, usage["review"] = call(lcfg, prm["review"].format(**common, candidates=json.dumps(view, ensure_ascii=False)),
                                       Review)
        verdicts = {v.cid: v for v in parsed.verdicts}
    for c in cands:
        v = verdicts.get(c["cid"])
        if c["code_issues"]:
            c["verdict"], c["issues"] = "block", []
        elif v is None or v.verdict not in ("pass", "fix", "block"):
            c["verdict"], c["issues"] = "block", [{"rule": "review", "quote": "", "why": "reviewer gave no verdict"}]
        else:
            c["verdict"], c["issues"] = v.verdict, [i.model_dump() for i in v.issues]

    # 5. editor
    chosen = pick([[c for c in cands if c["day"] == i + 1] for i in range(days)])
    posts, skipped = [], []
    for d, c in zip(dates, chosen):
        if c is None:
            skipped.append(d.isoformat())
            continue
        posts.append({"id": f"{d:%m%d}-x", "date": d.isoformat(), "condition": c["pattern"], "x_text": c["text"],
                      "fact": c["fact"], "verdict": c["verdict"], "issues": c["issues"], "originality": c["originality"],
                      "chosen_from": c["cid"]})
    plan = {"week": start.isoformat(), "kind": "x", "made_at": now_iso(),
            "source": f"pipeline/x_week.py, {', '.join(wcfg['prompts'].values())}, {wcfg['model']}",
            "patterns": patterns, "posts": posts, "skipped_days": skipped, "candidates": cands}
    write_json(week / "plan.json", plan)
    (week / "plan.md").write_text(render_md(plan), encoding="utf-8")
    log(week, "stages", {"stage": "x_week", "model": wcfg["model"], "usage": usage,
                         "verdicts": {c["cid"]: c["verdict"] for c in cands}})
    register_hypothesis(plan)
    return plan


def render_md(plan: dict) -> str:
    L = [f"# X 주간 글 {plan['week']}", "", f"만든 방법: {plan['source']}", "",
         "패턴: " + ", ".join(f"{p['name']}(계정 {p['authors']}곳)" for p in plan["patterns"]), "", "## 고른 글", ""]
    for p in plan["posts"]:
        L += [f"### {p['date']} {p['id']} (패턴: {p['condition']}, 점검: {p['verdict']})", "", p["x_text"], "",
              f"근거: {p['fact']}"]
        L += [f"- [{i['rule']}] '{i['quote']}' {i['why']}" for i in p["issues"]]
        L.append("")
    if plan["skipped_days"]:
        L += [f"올릴 글이 없는 날(후보가 모두 block): {', '.join(plan['skipped_days'])}", ""]
    L += ["## 후보 전체", ""]
    for c in plan["candidates"]:
        why = "; ".join([i["what"] for i in c["code_issues"]] + [f"{i['rule']}: {i['why']}" for i in c["issues"]])
        L.append(f"- {c['cid']} day {c['day']} [{c['verdict']}] ({c['pattern']}) {c['text'].replace(chr(10), ' / ')}"
                 + (f"  <- {why}" if why else ""))
    return "\n".join(L) + "\n"


def register_hypothesis(plan: dict, label: str = "X", utm: str = "x<MMDD>") -> None:
    """Append this week's pattern hypothesis to docs/hypotheses.md before any of its posts go out."""
    path = ROOT / "docs" / "hypotheses.md"
    mark = f"### {label} 패턴 주간 {plan['week']}"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if mark in text:
        return
    counts = {}
    for p in plan["posts"]:
        counts[p["condition"]] = counts.get(p["condition"], 0) + 1
    block = []
    if "## X 패턴 주간 가설" not in text:
        block.append("\n## X 패턴 주간 가설 (pipeline.x_week가 매주 게시 전에 덧붙임)")
    block += [
        "", mark, f"- 적은 때: {plan['made_at']} (pipeline.x_week, 게시 전)",
        "- 가설: 이번 주 패턴 중 X 노출 1,000회당 앱에 들어온 사람이 가장 많은 패턴이 있다(다음 주에 그 패턴을 늘려 다시 본다)",
        "- 패턴별 글 수: " + ", ".join(f"{k} {v}" for k, v in counts.items()),
        f"- 숫자: X 노출은 게시 48~60시간 첫 리뷰 값, 방문은 utm_content {utm} 게시 48시간 안. 글이 2개 미만인 패턴은 판정 안 함",
        "- 판정: 1등 패턴이 2등의 1.5배 이상이면 '앞섬', 아니면 '차이 없음'. 방문 합이 3명 이하면 방향만 적음",
    ]
    path.write_text(text.rstrip("\n") + "\n" + "\n".join(block) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--start", required=True, help="first posting day, YYYY-MM-DD (same as x_scout --week)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--show-prompt", action="store_true", help="print the pattern prompt with this week's posts")
    a = ap.parse_args()
    start = date.fromisoformat(a.start)
    week = x_week_dir(start)
    if a.show_prompt:
        wcfg = load_settings("x")["week"]
        refs = read_json(week / "x_refs.json")["posts"]
        print(prompt_body(wcfg["prompts"]["patterns"]).format(
            min_authors=wcfg["min_pattern_authors"], refs=json.dumps(refs[:3], ensure_ascii=False) + " ..."))
        return
    if (week / "plan.json").exists():
        sys.exit(f"{week.name}/plan.json 이 이미 있어요. 다시 만들려면 그 파일을 옮긴 뒤 실행하세요.")
    from pipeline.reels_common import call_claude
    run(week, start, a.days, call_claude)
    print((week / "plan.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
