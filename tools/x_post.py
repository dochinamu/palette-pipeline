"""Post one post's text to X (@palettekitchen_) from a week's plan.json, after a typed yes. Or delete one.

    python -m tools.x_post runs/week-20261209 --post 1209-problem --dry   # show what would be sent, send nothing
    python -m tools.x_post runs/week-20261209 --post 1209-problem         # show, ask yes, post
    python -m tools.x_post runs/week-20261209 --post 1209-problem --yes   # owner already approved this post in chat
    python -m tools.x_post runs/week-20261209 --delete 1209-problem       # delete the X post made for this id
    python -m tools.x_post runs/x-week-20261205 --today --auto            # scheduled run: today's post from
                                                                          # pipeline.x_week, no typed yes (owner decision
                                                                          # 2026-12-05 16:00), then a notification

Text: the post's `x_text` if plan.json has one, else its `threads_text`. The app link is the post's own UTM link
for X (utm_source=x, utm_content=x<MMDD><condition letter>, e.g. x1205f), on its own last line (config/x.yaml publish.link_position).
X counts Korean as 2 per character and a URL as 23, so long Threads texts need a shorter `x_text`.
The owner's rules (pipeline.experiment.text_issues) run first; a "block" finding or a text over the limit stops it.
Result goes to run.json "publish" with channel "x".
"""
import argparse
import json
import sys
import time

from pipeline.config import load_settings
from datetime import datetime

from pipeline.experiment import KST, load_plan, log, read_json, text_issues, utm_link, week_dir
from tools.threads_post import confirm, find_post
from pydantic import BaseModel

from pipeline import product as prod
from pipeline.x_week import prompt_body
from tools.notify import send as notify
from tools.x_api import X, weighted_length

AUTO = "auto (owner decision 2026-12-05 16:00: post when checks pass, notify, she deletes what is odd)"


def x_content(post_id: str) -> str:
    """Short utm_content for X: 1205-feature -> x1205f (owner wanted a short link; different from the Threads id)."""
    day, _, cond = post_id.partition("-")
    return f"x{day}" if cond == "x" else f"x{day}{cond[:1]}"   # pipeline.x_week posts are <MMDD>-x -> x1205


def parts(post: dict, cfg: dict) -> list[str]:
    """The texts to send, in order. A post with "x_thread" (owner 2026-12-07: a two-part diary) goes up as our own
    thread: every part but the last as is, the last with the link (and the video)."""
    if not post.get("x_thread"):
        return [compose(post, cfg)[0]]
    *head, last = [t.strip() for t in post["x_thread"]]
    link = post.get("link") or utm_link(x_content(post["id"]), "x")
    return head + [f"{last}\n\n{link}" if cfg["link_position"] == "text" else last]


def compose(post: dict, cfg: dict) -> tuple[str, str, str]:
    """(text to send, body without link, link). For a thread: the whole thread for the preview."""
    link = post.get("link") or utm_link(x_content(post["id"]), "x")   # products set their own link (pipeline/product.py)
    if post.get("x_thread"):
        ps = parts(post, cfg)
        return "\n\n---\n\n".join(ps), "\n\n".join(t.strip() for t in post["x_thread"]), link
    body = (post.get("x_text") or post.get("threads_text") or "").strip()
    if cfg["link_position"] == "text":
        return f"{body}\n\n{link}", body, link
    return body, body, link


def check(post: dict, text: str, body: str, cfg: dict) -> tuple[list[dict], int]:
    # the style rules (pipeline.experiment.text_issues) are for drafts the pipeline writes; text the owner wrote
    # herself ("owner_text": true) is hers, so only the length and the reviewer's block still apply (2026-12-07)
    issues = [] if post.get("owner_text") else text_issues(body)
    if post.get("x_thread"):      # each part has its own limit
        n = max(weighted_length(t, cfg["url_weight"]) for t in parts(post, cfg))
    else:
        n = weighted_length(text, cfg["url_weight"])
    if not body:
        issues.append({"level": "block", "what": "no x_text or threads_text"})
    if post.get("verdict") == "block":
        issues.append({"level": "block", "what": "reviewer verdict block (pipeline.x_week)"})
    if n > cfg["max_weighted"]:
        issues.append({"level": "block", "what": f"too long for X ({n}/{cfg['max_weighted']}); add a shorter x_text"})
    return issues, n


class VideoCheck(BaseModel):
    verdict: str
    reasons: str


def make_video(week, post: dict, product: dict, record=None, frames=None, check_call=None, tries: int = 2):
    """Record the post's shot list and let the video check agent look at stills. On "retry", the director sees the
    failed take (stills, end screen, the checker's reasons) and rewrites the shot list for one more take.
    Returns (mp4 path or None, list of results: one per take, with the checker's verdict and any revision)."""
    from tools import screen_record as sr
    from pipeline.x_director import ShotList, resolve
    record, frames = record or sr.record, frames or sr.frames
    if check_call is None:
        from pipeline.llm import call_with_images as check_call
    d = product["director"]
    team = load_settings("x")["team"]
    lcfg = {"model": team["model"], "effort": team["effort"], "max_tokens": 4000}
    tpl = prompt_body(d["check_prompt"])
    app = next(a for a in product["apps"] if a["slug"] == post["app"])
    steps = post["shots"]["steps"]
    names = {"en": "English", "ko": "Korean"}
    lang_name = names.get(post.get("lang", ""), "Korean")
    ui_langs = app.get("ui_langs") or []   # apps whose interface exists only in these languages (config/products/*.yaml)
    screen_lang_note = ""
    if ui_langs and post.get("lang", "ko") not in ui_langs:
        screen_lang_note = (f"Note: this app's interface exists only in {', '.join(names.get(l, l) for l in ui_langs)}; "
                            f"it has no {lang_name} version.")
    results = []
    for k in range(tries):
        mp4 = week / "video" / f"{post['id']}_{k + 1}.mp4"
        record(post["app_url"], steps, mp4, tuple(app.get("viewport") or d["viewport"]), d.get("settle_ms", 2500), d["max_seconds"],
               post.get("lang", ""))
        stills = frames(mp4, week / "video" / f"{post['id']}_{k + 1}_frames", 6)
        parsed, usage = check_call(lcfg, tpl.format(app_title=app["title"], post_text=post["x_text"], n=len(stills),
                                   lang=lang_name, screen_lang_note=screen_lang_note), stills, VideoCheck)
        res = {"take": k + 1, "steps": steps, "verdict": parsed.verdict, "reasons": parsed.reasons, "usage": usage}
        results.append(res)
        if parsed.verdict == "pass":
            return mp4, results
        if parsed.verdict == "block" or k + 1 >= tries:
            break
        # the director answers the checker (prompts/x_director_revise_v1.md)
        end_png, end_json = mp4.with_name(mp4.stem + "_end.png"), mp4.with_name(mp4.stem + "_end.json")
        end_els = json.loads(end_json.read_text(encoding="utf-8")) if end_json.exists() else []
        vp = tuple(app.get("viewport") or d["viewport"])[:2]
        rev, rusage = check_call(lcfg, prompt_body(d.get("revise_prompt", "prompts/x_director_revise_v1.md")).format(
            app_title=app["title"], app_notes=app["notes"].strip(), post_text=post["x_text"], lang=post.get("lang", ""),
            steps=json.dumps(steps, ensure_ascii=False), reasons=parsed.reasons, elements=json.dumps(end_els, ensure_ascii=False),
            width=vp[0], height=vp[1], max_seconds=d["max_seconds"], never_press=", ".join(product.get("never_press", [])),
            n=len(stills)), list(stills) + ([end_png] if end_png.exists() else []), ShotList)
        new_steps, dropped = resolve([s.model_dump() for s in rev.steps], end_els, product.get("never_press", []), vp)
        res["revision"] = {"note": rev.note, "dropped": dropped, "usage": rusage}
        if new_steps:
            steps = new_steps
    return None, results


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("week")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--post", metavar="POST_ID")
    g.add_argument("--delete", metavar="POST_ID")
    g.add_argument("--today", action="store_true", help="the post whose date is today (KST), or --date")
    ap.add_argument("--dry", action="store_true", help="with --post: show what would be sent, send nothing")
    ap.add_argument("--yes", dest="approved_in_chat", action="store_true",
                    help="the owner approved this exact action in chat; skip the typed yes")
    ap.add_argument("--date", help="with --today: use this YYYY-MM-DD instead of today (KST)")
    ap.add_argument("--product", default="palette", help="palette (default) or a config/products/<name>.yaml")
    ap.add_argument("--video-only", action="store_true",
                    help="products with video: record and check the video, post nothing (to look at it first)")
    ap.add_argument("--auto", action="store_true", help="scheduled run: no typed yes, notify after (with --today)")
    args = ap.parse_args()

    week = week_dir(args.week)
    cfg = load_settings("x")["publish"]
    product = prod.load(args.product)
    pre = prod.prefix(product)

    if args.delete:
        runlog = week / "run.json"
        done = [e for e in (read_json(runlog).get("publish", []) if runlog.exists() else [])
                if e.get("channel") == "x" and e.get("post_id") == args.delete]
        live = [e for e in done if e.get("status") == "published"
                and not any(d.get("status") == "deleted" and d.get("tweet_id") == e.get("tweet_id") for d in done)]
        if not live:
            sys.exit(f"run.json에 {args.delete}로 올린 X 글이 없어요")
        e = live[-1]
        lines = [f"=== X 글 삭제: {args.delete} ===", e.get("url", ""), e.get("text", "")[:200]]
        if not args.approved_in_chat:
            print("\n".join(lines))
            print("\n지우려면 delete 를 입력하세요 (되돌릴 수 없어요): ", end="", flush=True)
            try:
                if input().strip() != "delete":
                    print("취소함.")
                    return
            except EOFError:
                print("취소함.")
                return
        xd = X(prefix=pre)
        ok = all([xd.delete_post(t) for t in reversed(e.get("thread_ids") or [e["tweet_id"]])])
        log(week, "publish", {"channel": "x", "post_id": args.delete, "status": "deleted" if ok else "delete_failed",
                              "tweet_id": e["tweet_id"]})
        print("지웠어요." if ok else "X가 삭제를 확인해 주지 않았어요. 앱에서 확인해 주세요.")
        return

    plan = load_plan(week)
    if args.today:
        today = args.date or datetime.now(KST).date().isoformat()
        post = next((p for p in plan["posts"] if p.get("date") == today), None)
        if not post:
            if args.auto:
                notify(f"[X] 오늘({today}) 올릴 글이 {week.name}/plan.json에 없어서 건너뛰었어요.")
            sys.exit(f"{today} 날짜 글이 plan.json에 없어요")
    else:
        post = find_post(plan, args.post)
    text, body, link = compose(post, cfg)
    issues, n = check(post, text, body, cfg)
    lines = [f"=== X 게시 확인: {post['id']} ({post.get('condition', '-')}) ===", "-" * 40, text, "-" * 40,
             f"링크: {link}", f"길이(X 기준): {n} / {cfg['max_weighted']}"]
    if issues:
        lines.append("규칙 점검: " + ", ".join(f"[{i['level']}] {i['what']}" for i in issues))
    video = bool(product and product.get("video"))
    if not product and post.get("shots"):        # Palette Kitchen "screen" posts (config/x.yaml palette_video)
        product, video = load_settings("x")["palette_video"], True
    if video:
        shots = post.get("shots") or {}
        lines.append(f"영상: {post.get('app_url')} 촬영 단계 {len(shots.get('steps', []))}개 (게시할 때 찍고 점검)")
        if not shots.get("steps"):
            issues.append({"level": "block", "what": "no shot list (pipeline.x_director)"})
    if args.video_only and video and post.get("shots"):
        mp4, checks = make_video(week, post, product)
        log(week, "stages", {"stage": "x_video", "post_id": post["id"], "checks": checks, "video_only": True})
        print("\n".join(lines))
        for c in checks:
            print(f"영상 {c['take']}차: {c['verdict']} - {c['reasons']}")
        print(f"영상: {mp4 or '통과한 영상 없음'} (게시 안 함)")
        return
    if args.dry:
        print("\n".join(lines) + "\n\n(--dry: 아무것도 보내지 않았어요)")
        return
    if any(i["level"] == "block" for i in issues):
        print("\n".join(lines))
        if args.auto:
            notify(f"[X] {post['id']} 은 점검에 걸려서 올리지 않았어요: "
                   + ", ".join(i["what"] for i in issues if i["level"] == "block"))
        sys.exit("block 항목이 있어 게시하지 않아요. plan.json을 고친 뒤 다시 실행하세요.")

    x = X(prefix=pre)
    me = x.me()
    lines.insert(1, f"계정: @{me.get('username')}")
    t0 = time.time()
    if args.auto:
        print("\n".join(lines) + "\n(자동 게시: " + AUTO + ")")
    elif args.approved_in_chat:
        print("\n".join(lines) + "\n(채팅에서 받은 승인으로 게시)")
    elif not confirm(lines):
        print("취소함. 아무것도 보내지 않았어요.")
        return
    entry = {"channel": "x", "post_id": post["id"], "condition": post.get("condition"), "via": "api", "text": text,
             "link": link, "human_review_s": round(time.time() - t0, 1),
             "approved_via": AUTO if args.auto else "chat" if args.approved_in_chat else "terminal",
             "pattern": post.get("condition")}
    media = None
    if video:
        mp4, checks = make_video(week, post, product)
        log(week, "stages", {"stage": "x_video", "post_id": post["id"], "checks": checks})
        if not mp4:
            why = "; ".join(f"{c['take']}차 {c['verdict']}: {c['reasons']}" for c in checks)
            if args.auto:
                notify(f"[X {product['name']}] {post['id']} 영상 점검을 통과하지 못해 올리지 않았어요. {why}")
            sys.exit("영상 점검을 통과하지 못해 게시하지 않아요: " + why)
        media = [x.upload_video(mp4)]
        entry["video"] = str(mp4.relative_to(week))
    ids = []
    try:
        ps = parts(post, cfg)
        for i, t in enumerate(ps):
            ids.append(x.create_post(t, media_ids=media if i == len(ps) - 1 else None,
                                     reply_to=ids[-1] if ids else None))
    except SystemExit as e:
        log(week, "publish", {**entry, "status": "publish_failed" if not ids else "thread_partial", "error": str(e),
                              **({"tweet_id": ids[0], "thread_ids": ids} if ids else {})})
        raise
    tid = ids[0]
    url = f"https://x.com/{me.get('username')}/status/{tid}"
    log(week, "publish", {**entry, "status": "published", "tweet_id": tid, "url": url,
                          **({"thread_ids": ids} if len(ids) > 1 else {})})
    print(f"\n게시됨: {url}")
    notify(f"[X{' ' + product['name'] if product else ''}] 올렸어요 ({post['id']}, 패턴 {post.get('condition', '-')})\n{url}\n\n{text}\n\n"
           f"지우려면: python -m tools.x_post {week.relative_to(week.parents[1])} --delete {post['id']}"
           + (f" --product {product['key']}" if product else ""))


if __name__ == "__main__":
    main()
