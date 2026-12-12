"""Post one day's Threads text from a week's plan.json, after a typed yes. Or register a post made in the app.

    python -m tools.threads_post runs/week-20261202 --post 1202-problem          # shows the post, asks yes, publishes
    python -m tools.threads_post runs/week-20261202 --post 1202-problem --dry    # shows only, sends nothing
    python -m tools.threads_post runs/week-20261202 --post 1202-problem --yes    # owner already said yes in chat
                                                                                 # (scheduled 21:00 run), no prompt
    python -m tools.threads_post runs/week-20261202 --record 1202-problem        # find a post made by hand in the app
                                                                                 # (matched by the utm link) and log it

The app link is the post's own UTM link (utm_content = post id), placed as configured in config/threads.yaml
(publish.link_position). Text is checked against the owner's rules first; a "block" finding stops the post.
Result goes to run.json "publish". The reviewer does not need this record (it matches posts by their UTM link),
but it keeps who posted what and when, for the report.
"""
import argparse
import sys
import time

from pipeline.config import load_settings
from pipeline.experiment import load_plan, log, text_issues, utm_content_of, week_dir
from tools.threads_api import Threads


def compose(post: dict, link_position: str) -> tuple[str, str | None]:
    text = post["threads_text"].strip()
    if link_position == "text":
        return f"{text}\n\n{post['link']}", None
    if link_position == "reply":   # link goes in a reply under the post (see config/threads.yaml)
        return text, None
    return text, post["link"]


def confirm(lines: list[str]) -> bool:
    print("\n".join(lines))
    print("\nType yes to post (anything else cancels): ", end="", flush=True)
    try:
        return input().strip() == "yes"
    except EOFError:
        return False


def find_post(plan: dict, pid: str) -> dict:
    post = next((p for p in plan["posts"] if p["id"] == pid), None)
    if not post:
        sys.exit(f"{pid} is not in plan.json (ids: {', '.join(p['id'] for p in plan['posts'])})")
    return post


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("week")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--post", metavar="POST_ID")
    g.add_argument("--record", metavar="POST_ID")
    ap.add_argument("--dry", action="store_true", help="with --post: show what would be sent, send nothing")
    ap.add_argument("--yes", dest="approved_in_chat", action="store_true",
                    help="the owner approved this exact post in chat (scheduled run); skip the typed yes")
    args = ap.parse_args()

    week = week_dir(args.week)
    plan = load_plan(week)
    post = find_post(plan, args.post or args.record)

    if args.record:
        th = Threads()
        mine = th.my_posts(th.cfg["review"]["list_limit"])
        hit = next((m for m in mine if post["id"] in (utm_content_of(m.get("text")),
                                                       utm_content_of(m.get("link_attachment_url")))), None)
        if not hit:
            sys.exit(f"최근 {len(mine)}개 글에서 utm_content={post['id']} 링크가 달린 글을 못 찾았어요")
        log(week, "publish", {"channel": "threads", "post_id": post["id"], "via": "threads_app", "status": "published",
                              "media_id": hit["id"], "permalink": hit.get("permalink"),
                              "published_at": hit.get("timestamp")})
        print(f"기록함: {hit['id']} {hit.get('timestamp')} {hit.get('permalink')}")
        return

    pub = load_settings("threads")["publish"]
    text, attachment = compose(post, pub["link_position"])
    issues = text_issues(post["threads_text"])
    lines = [f"=== Threads post preview: {post['id']} ({post['condition']}) ===", "-" * 40, text, "-" * 40,
             f"Link: {post['link']} ({'preview card' if attachment else 'reply right below' if pub['link_position'] == 'reply' else 'end of post'})",
             f"Topic: {pub.get('topic_tag') or 'none'}",
             *(["Reply: " + pub["reply_text"].format(link=post["link"]).replace("\n", " / ")]
               if pub["link_position"] == "reply" else []),
             f"Characters: {len(text)} / {pub['max_chars']}"]
    if issues:
        lines.append("Rule check: " + ", ".join(f"[{i['level']}] {i['what']}" for i in issues))
    blocked = [i for i in issues if i["level"] == "block"]
    if len(text) > pub["max_chars"]:
        blocked.append({"what": "too long"})
    if args.dry:
        print("\n".join(lines))
        print("\n(--dry: nothing was sent)")
        return
    if blocked:
        print("\n".join(lines))
        sys.exit("Blocked by a rule, so nothing was posted. Fix the post in plan.json and run again.")

    th = Threads()
    me = th.me()
    lim = th.publishing_limit()
    lines.insert(1, f"계정: @{me.get('username')}  24시간 게시 {lim.get('quota_usage')}"
                    f"/{(lim.get('config') or {}).get('quota_total')}")
    t0 = time.time()
    if args.approved_in_chat:
        print("\n".join(lines) + "\n(채팅에서 받은 승인으로 게시)")
    elif not confirm(lines):
        print("Cancelled. Nothing was sent.")
        return
    review_s = round(time.time() - t0, 1)

    topic = pub.get("topic_tag")
    if topic and (len(topic) > 50 or "." in topic or "&" in topic):
        sys.exit(f"config/threads.yaml topic_tag '{topic}': 1-50자, 마침표와 & 없이")
    cid = th.create_text(text, link_attachment=attachment, topic_tag=topic)
    wait = pub["wait_before_publish_seconds"]
    print(f"  container {cid} 만듦, {wait}초 기다린 뒤 게시")
    time.sleep(wait)
    entry = {"channel": "threads", "post_id": post["id"], "condition": post["condition"], "via": "api",
             "text": text, "link": post["link"], "topic_tag": topic, "container_id": cid, "human_review_s": review_s,
             "approved_via": "chat" if args.approved_in_chat else "terminal"}
    try:
        mid = th.publish(cid)
    except SystemExit as e:
        log(week, "publish", {**entry, "status": "publish_failed", "error": str(e)})
        raise
    info = th.media(mid)
    reply = {}
    if pub["link_position"] == "reply":
        rcid = th.create_text(pub["reply_text"].format(link=post["link"]), reply_to_id=mid)
        print(f"  답글 container {rcid} 만듦, {wait}초 기다린 뒤 게시")
        time.sleep(wait)
        try:
            reply = {"reply_media_id": th.publish(rcid)}
        except SystemExit as e:
            reply = {"reply_error": str(e)}
            print(f"  답글 게시 실패(본문은 올라감): {e}")
    log(week, "publish", {**entry, "status": "published", "media_id": mid, "permalink": info.get("permalink"),
                          "published_at": info.get("timestamp"), **reply})
    print(f"\nPosted: {mid}\n  time {info.get('timestamp')}\n  link {info.get('permalink')}")
    if reply.get("reply_media_id"):
        print(f"  링크 답글: {reply['reply_media_id']}")


if __name__ == "__main__":
    main()
