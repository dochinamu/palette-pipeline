"""Collector (v2): gather last week's first-party signals as material for next week's posts.

    python -m pipeline.collect runs/week-20261202          # writes collect.json and collect.md in that folder
    python -m pipeline.collect runs/week-20261202 --no-threads

v1's Collector (pipeline/collector.py) searched YouTube for viral Shorts to clone; it is kept as a record and not used.
Searching other people's public Threads posts needs Meta App Review for threads_keyword_search (without it the search
covers only our own posts), so v2 collects only what is ours:
    1. menus people typed or picked in the app that week (events: start with kind=menu, example_menu, next_meal_pick,
       search), counted, owner excluded (config/exclusions.json)
    2. replies under our Threads posts of that week, without usernames (needs threads_read_replies). Off by default
       (config/experiment.yaml collect.replies): the owner found they are mostly self-promotion, not cooking talk
    3. each post's numbers and the verdict so far (run.json checkpoints, latest review)
    4. menus and ingredients popping up across many YouTube Shorts this week (pipeline/trends.py, names only),
       when config/experiment.yaml collect.youtube_trends is on. This is the outside signal while the app has few users
pipeline/week_plan.py --from <this folder> puts collect.md into next week's prompt. It is used only to pick topics,
ingredients and questions; the experiment's conditions do not change. collect.json and collect.md hold other people's
words, so they are git-ignored.
"""
import argparse
from collections import Counter
from datetime import date, datetime

import requests

from pipeline.config import require
from pipeline.experiment import KST, cfg, load_plan, log, now_iso, read_json, utm_content_of, week_dir, write_json
from tools import app_visits

MENU_EVENTS = ("start", "example_menu", "next_meal_pick", "search")
TOP_N = 15


def fetch_events(since_iso: str, session=None) -> list[dict]:
    key = require("SUPABASE_SERVICE_ROLE_KEY")["SUPABASE_SERVICE_ROLE_KEY"]
    base = cfg()["app"]["supabase_url"].rstrip("/")
    http = session or requests
    rows, start = [], 0
    while True:
        try:
            r = http.request("GET", f"{base}/rest/v1/events", timeout=60,
                             params={"select": "user_id,name,props,created_at", "created_at": f"gte.{since_iso}",
                                     "name": f"in.({','.join(MENU_EVENTS)})", "order": "created_at.asc"},
                             headers={"apikey": key, "Authorization": f"Bearer {key}",
                                      "Range-Unit": "items", "Range": f"{start}-{start + 999}"})
        except requests.RequestException as e:
            raise SystemExit(f"events: network error ({type(e).__name__})") from None
        if not r.ok:
            raise SystemExit(f"events: HTTP {r.status_code} {r.text[:200].replace(key, '<key>')}")
        page = r.json()
        rows += page
        if len(page) < 1000:
            return rows
        start += 1000


def menus_from_events(rows: list[dict], ex: dict) -> dict:
    """Counts of menu names people typed or picked, by kind. Links and pasted recipe text are left out."""
    owners = set(ex.get("owner_user_ids", []))
    picked, typed, searched = Counter(), Counter(), Counter()
    people = set()
    for r in rows:
        if r.get("user_id") in owners:
            continue
        p = r.get("props") or {}
        name = r.get("name")
        if name == "start" and p.get("kind") == "menu":
            typed[(p.get("text") or "").strip()[:40]] += 1
        elif name == "example_menu":
            picked[(p.get("menu") or "").strip()[:40]] += 1
        elif name == "next_meal_pick":
            picked[(p.get("menu") or "").strip()[:40]] += 1
        elif name == "search":
            searched[(p.get("q") or "").strip()[:40]] += 1
        else:
            continue
        people.add(r.get("user_id"))
    clean = lambda c: [{"menu": k, "count": v} for k, v in c.most_common(TOP_N) if k]
    return {"typed": clean(typed), "picked": clean(picked), "searched": clean(searched), "people": len(people)}


def replies_for_week(plan: dict, threads) -> dict:
    """{post_id: [reply texts]} for our posts in the plan, our own replies left out. Usernames are dropped."""
    me = threads.me().get("username")
    mine = threads.my_posts(threads.cfg["review"]["list_limit"])
    by_id = {}
    for m in mine:
        key = utm_content_of(m.get("link_attachment_url")) or utm_content_of(m.get("text"))
        if key and key not in by_id:
            by_id[key] = m["id"]
    out, skipped = {}, {}
    for p in plan["posts"]:
        mid = by_id.get(p["id"])
        if not mid:
            continue
        try:
            reps = threads.replies(mid)
        except SystemExit as e:
            skipped[p["id"]] = str(e)
            continue
        out[p["id"]] = [r.get("text", "") for r in reps
                        if r.get("username") != me and r.get("hide_status") not in ("HIDDEN", "COVERED") and r.get("text")]
    return {"replies": out, "skipped": skipped}


def numbers(week) -> dict:
    run_path = week / "run.json"
    run = read_json(run_path) if run_path.exists() else {}
    reviews = run.get("review") or []
    return {"checkpoints": run.get("checkpoints", {}), "verdict": (reviews[-1].get("verdict") if reviews else None)}


def to_md(plan: dict, res: dict) -> str:
    L = [f"# {plan['week']} 주 모은 것 (pipeline/collect.py, {res['collected_at']})", "",
         "다음 주 글의 소재(재료, 메뉴, 사람들이 궁금해한 것)를 고르는 데만 쓴다. 실험 조건은 바꾸지 않는다. "
         "댓글 문장을 그대로 옮기지 않는다.", "", "## 앱에서 사람들이 찾은 메뉴 (본인 제외)", ""]
    m = res.get("menus")
    if not m:
        L.append(f"- 못 모음: {res.get('menus_error', '-')}")
    else:
        L.append(f"- 메뉴를 입력하거나 고른 사람: {m['people']}명")
        for label, key in (("직접 입력", "typed"), ("골라서 시작", "picked"), ("검색", "searched")):
            items = ", ".join(f"{x['menu']}({x['count']})" for x in m[key]) or "없음"
            L.append(f"- {label}: {items}")
    L += ["", "## 우리 스레드 글에 달린 댓글 (아이디 뺌)", ""]
    rep = res.get("replies")
    if not rep:
        L.append(f"- 못 모음: {res.get('replies_error', '-')}")
    else:
        if not rep["replies"]:
            L.append("- 댓글 없음")
        for pid, texts in rep["replies"].items():
            L.append(f"- {pid}: " + (" / ".join(t.replace(chr(10), ' ') for t in texts) if texts else "댓글 없음"))
        for pid, why in rep["skipped"].items():
            L.append(f"- {pid}: 못 읽음 ({why[:80]})")
    L += ["", "## 글별 숫자 (게시 48시간 시점값)", ""]
    cps = res["numbers"]["checkpoints"]
    if not cps:
        L.append("- 아직 48시간이 지난 글이 없음")
    for pid, cp in sorted(cps.items()):
        L.append(f"- {pid} ({cp['condition']}): 조회 {cp.get('views')}, 들어온 사람 {cp.get('people')}, "
                 f"1,000회당 {cp.get('per_1k')}")
    v = res["numbers"]["verdict"]
    if v:
        L += ["", f"판정: {v.get('text')}"]
    L += ["", "숫자는 아주 작다(파일럿). 글 하나의 결과로 주제를 단정하지 않는다.", ""]
    if "trends" in res:
        from pipeline.trends import to_md as trends_md
        L += ["", trends_md(res["trends"], cfg()["trends"], res.get("trend_videos", 0))]
    elif res.get("trends_error"):
        L += ["", f"## 요즘 뜨는 메뉴와 재료", "", f"- 못 모음: {res['trends_error'][:120]}", ""]
    return "\n".join(L)


def collect(week, threads=None, events=None, trends=None) -> dict:
    plan = load_plan(week)
    res = {"collected_at": now_iso(), "week": plan["week"]}
    start = datetime.combine(date.fromisoformat(plan["week"]), datetime.min.time(), KST)
    try:
        rows = events if events is not None else fetch_events(start.astimezone().isoformat())
        res["menus"] = menus_from_events(rows, app_visits.load_exclusions())
    except SystemExit as e:
        res["menus_error"] = str(e)
    if not cfg().get("collect", {}).get("replies", False):
        res["replies_error"] = "끔(config/experiment.yaml collect.replies: 댓글이 대부분 자기 채널 홍보라 소재 신호가 아님)"
    elif threads is not None:
        try:
            res["replies"] = replies_for_week(plan, threads)
        except SystemExit as e:
            res["replies_error"] = str(e)
    else:
        res["replies_error"] = "스레드 확인 안 함(--no-threads)"
    res["numbers"] = numbers(week)
    if cfg().get("collect", {}).get("youtube_trends", False):
        try:
            if trends is None:
                from pipeline import trends as trend_step
                trends = trend_step.run(week)
            res["trends"] = trends["trends"]
            res["trend_videos"] = len(trends["videos"])
        except SystemExit as e:
            res["trends_error"] = str(e)
    write_json(week / "collect.json", res)
    (week / "collect.md").write_text(to_md(plan, res), encoding="utf-8")
    log(week, "stages", {"stage": "collect", "menus": bool(res.get("menus")), "replies": bool(res.get("replies"))})
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("week")
    ap.add_argument("--no-threads", action="store_true")
    args = ap.parse_args()
    week = week_dir(args.week)
    threads = None
    if not args.no_threads and cfg().get("collect", {}).get("replies", False):
        from tools.threads_api import Threads
        threads = Threads()
    collect(week, threads)
    print((week / "collect.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
