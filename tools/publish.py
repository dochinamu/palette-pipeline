"""Publish one run's reel (mp4, resumable upload) or carousel (card PNGs) to Instagram, after a typed yes.

    python -m tools.publish runs/<run> --check                       # token, account, publishing limit; posts nothing
    python -m tools.publish runs/<run> --reel [render/x.mp4]         # default from config/instagram.yaml
    python -m tools.publish runs/<run> --carousel [cards] --image-base-url https://.../   # PNGs must be public
    python -m tools.publish runs/week-20261202 --carousel-post 1202-problem
                                          # v2: the post's card carousel (cover + text cards + last card, listed in
                                          # plan.json posts[].carousel); each image hosted on Supabase Storage
    python -m tools.publish runs/week-20261202 --image cards/1202-problem.png --post-id 1202-problem
                                          # v2: one photo card; uploaded to Supabase Storage (tools/image_host.py)
                                          # for a public URL, caption from plan.json ig_caption
    python -m tools.publish runs/<run> --record https://www.instagram.com/reel/... --file render/x.mp4 --ai
                                          # register a post made in the Instagram app (music) for review.py

Before anything is sent it shows the caption, files, AI label and a preview path, and asks for `yes`.
The result (media id, publish time, link) is appended to run.json "publish". Settings: config/instagram.yaml.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from pipeline.collector import KST
from pipeline.config import load_settings
from pipeline.reels_common import read_json, run_dir, write_json
from tools.ig_api import IG
from tools.ig_token import auto_refresh


def now():
    return datetime.now(KST).isoformat(timespec="seconds")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def record(run: Path, entry: dict):
    path = run / "run.json"
    log = read_json(path) if path.exists() else {"run": run.name}
    log.setdefault("publish", []).append(entry)
    write_json(path, log)


def caption_for(run: Path, cfg: dict, caption_file: str | None, post_id: str | None = None) -> tuple[str, str]:
    if caption_file:
        return Path(caption_file).read_text(encoding="utf-8").strip(), caption_file
    if post_id:
        plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
        post = next((p for p in plan["posts"] if p["id"] == post_id), None)
        if not post or not post.get("ig_caption"):
            sys.exit(f"plan.json has no ig_caption for {post_id}")
        return post["ig_caption"].strip(), f"plan.json:{post_id}.ig_caption"
    for fname, key in cfg["caption_sources"]:
        p = run / fname
        if p.exists():
            v = json.loads(p.read_text(encoding="utf-8")).get(key)
            if v:
                return v.strip(), f"{fname}:{key}"
    sys.exit("No caption found (config publish.caption_sources); pass --caption-file")


def caption_warnings(text: str, cfg: dict) -> list[str]:
    reels = load_settings("reels")
    w = [f"금지 문자 {c!r}" for c in reels.get("banned_chars", []) if c in text]
    w += [f"금지 표현 {p!r}" for p in reels.get("banned_phrases", []) if p in text]
    if len(text) > cfg["caption_max_chars"]:
        w.append(f"캡션 {len(text)}자 > {cfg['caption_max_chars']}")
    if text.count("#") > cfg["caption_max_hashtags"]:
        w.append(f"해시태그 {text.count('#')}개 > {cfg['caption_max_hashtags']}")
    return w


def probe(mp4: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
                          "-of", "json", str(mp4)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    return {"duration": round(float(d["format"]["duration"]), 2), "video": f'{v["codec_name"]} {v["width"]}x{v["height"]}',
            "audio": a["codec_name"] if a else "none"}


def reel_preview(mp4: Path, duration: float) -> Path:
    out = mp4.with_name(mp4.stem + "_publish_preview.jpg")
    times = [0.5, duration / 2, max(duration - 1.5, 0)]
    inputs = sum((["-ss", f"{t:.2f}", "-i", str(mp4)] for t in times), [])
    fc = "".join(f"[{i}:v]scale=360:-2[v{i}];" for i in range(3)) + "[v0][v1][v2]hstack=3"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-frames:v", "1", str(out)], check=True)
    return out


def confirm(summary: list[str]) -> bool:
    print("\n".join(summary))
    print("\n게시하려면 yes 를 입력하세요 (다른 입력은 취소): ", end="", flush=True)
    try:
        return input().strip() == "yes"
    except EOFError:
        return False


def wait_finished(ig: IG, cid: str, cfg: dict):
    t0 = time.time()
    while True:
        st = ig.get("container status", cid, fields="status_code,status").get("status_code")
        print(f"  container {cid}: {st}")
        if st in ("FINISHED", "PUBLISHED"):
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"container {cid} -> {st}")
        if time.time() - t0 > cfg["status_timeout_seconds"]:
            raise SystemExit(f"container {cid} still {st} after {cfg['status_timeout_seconds']} s; not published")
        time.sleep(cfg["status_poll_seconds"])


def finish(ig: IG, run: Path, cid: str, entry: dict):
    try:
        mid = ig.post("media_publish", f"{ig.user_id}/media_publish", creation_id=cid)["id"]
    except SystemExit as e:
        record(run, {**entry, "status": "publish_failed", "container_id": cid, "error": str(e), "at": now()})
        raise
    info = ig.get("media info", mid, fields="id,permalink,timestamp,media_type,media_product_type")
    entry.update(status="published", container_id=cid, media_id=mid, permalink=info.get("permalink"),
                 published_at=info.get("timestamp"), media_type=info.get("media_type"),
                 media_product_type=info.get("media_product_type"), at=now())
    record(run, entry)
    print(f"\n게시됨: media_id={mid}\n  시각 {info.get('timestamp')}\n  링크 {info.get('permalink')}")


def record_manual(ig: IG, run: Path, args):
    """Find a post made in the app by its link and add it to run.json publish (no posting)."""
    want = args.record.split("?")[0].rstrip("/")
    d = ig.get("media list", f"{ig.user_id}/media",
               fields="id,permalink,timestamp,media_type,media_product_type,caption", limit=50)
    m = next((x for x in d.get("data", []) if (x.get("permalink") or "").split("?")[0].rstrip("/") == want), None)
    if not m:
        sys.exit("이 링크의 게시물을 최근 50개에서 찾지 못했어요 (우리 계정 게시물인지 확인)")
    if any(e.get("media_id") == m["id"] for e in read_json(run / "run.json").get("publish", [])):
        sys.exit(f"이미 run.json에 있어요: {m['id']}")
    entry = {"kind": "reel" if m.get("media_product_type") == "REELS" else m.get("media_type", "").lower(),
             "files": [args.file] if args.file else [], "via": "instagram_app", "status": "published",
             "media_id": m["id"], "permalink": m.get("permalink"), "published_at": m.get("timestamp"),
             "media_type": m.get("media_type"), "media_product_type": m.get("media_product_type"),
             "caption": m.get("caption"), "is_ai_generated": args.ai, "at": now()}
    if args.file and (run / args.file).exists():
        entry["sha"] = sha(run / args.file)
    record(run, entry)
    print(f"기록함: {m['id']} {m.get('timestamp')} {m.get('permalink')}")


def already_posted(run: Path, digest: str) -> dict | None:
    if not (run / "run.json").exists():
        return None
    for e in read_json(run / "run.json").get("publish", []):
        if e.get("status") == "published" and e.get("sha") == digest:
            return e
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="account info and content_publishing_limit only")
    g.add_argument("--reel", nargs="?", const="", help="mp4 path relative to the run (default from config)")
    g.add_argument("--carousel", nargs="?", const="", help="folder with card_*.png (default from config)")
    g.add_argument("--carousel-post", metavar="POST_ID",
                   help="v2: post plan.json posts[id].carousel from cards/ as one carousel (images hosted on Supabase)")
    g.add_argument("--image", metavar="PNG", help="one photo card (path relative to the run); hosted on Supabase Storage")
    g.add_argument("--record", metavar="PERMALINK",
                   help="register a post made in the Instagram app (e.g. reel with music) so review.py tracks it")
    ap.add_argument("--file", help="with --record: the run file that was uploaded (for run.json)")
    ap.add_argument("--caption-file")
    ap.add_argument("--post-id", help="v2 week folder: take the caption from plan.json posts[id].ig_caption")
    ap.add_argument("--image-base-url", help="public URL prefix where the card PNGs are already served")
    ap.add_argument("--ai", dest="ai", action="store_true", default=None, help="force is_ai_generated=true")
    ap.add_argument("--no-ai", dest="ai", action="store_false", help="force no AI label")
    ap.add_argument("--again", action="store_true", help="allow posting a file that run.json says is already published")
    ap.add_argument("--yes", dest="approved_in_chat", action="store_true",
                    help="the owner approved this exact post in chat (scheduled run); skip the typed yes")
    args = ap.parse_args()

    run = run_dir(args.run)
    auto_refresh()  # refresh the token first if it is close to expiry
    ig = IG()
    cfg = ig.cfg["publish"]

    acct = ig.account()
    limit = ig.publishing_limit()
    if args.check:
        print(json.dumps({"login": ig.login, "host": ig.base.rsplit("/", 1)[0], "account": acct,
                          "IG_USER_ID_matches": str(acct.get("user_id")) == ig.user_id if ig.login == "instagram_login" else None,
                          "content_publishing_limit": limit}, ensure_ascii=False, indent=2))
        return

    if args.record:
        record_manual(ig, run, args)
        return

    if args.carousel_post and not args.post_id:
        args.post_id = args.carousel_post
    caption, cap_src = caption_for(run, cfg, args.caption_file, args.post_id)
    warns = caption_warnings(caption, cfg)

    if args.reel is not None:
        kind = "reel"
        mp4 = run / (args.reel or cfg["default_reel"])
        if not mp4.exists():
            sys.exit(f"not found: {mp4}")
        p = probe(mp4)
        lo, hi = cfg["reel_duration_sec"]
        if not lo <= p["duration"] <= hi:
            sys.exit(f"reel length {p['duration']} s outside {lo}-{hi} s")
        files, preview, digest = [mp4], reel_preview(mp4, p["duration"]), sha(mp4)
        file_lines = [f"  {mp4.relative_to(run)}  {p['duration']} s, {p['video']}, audio {p['audio']}, "
                      f"{mp4.stat().st_size / 1e6:.1f} MB"]
    elif args.image:
        kind = "image"
        img = run / args.image
        if not img.exists():
            sys.exit(f"not found: {img}")
        files, preview, digest = [img], img, sha(img)
        file_lines = [f"  {img.relative_to(run)}  {img.stat().st_size / 1e6:.2f} MB",
                      f"  -> Supabase Storage 공개 버킷에 올린 뒤 그 주소로 게시 (tools/image_host.py)"]
    elif args.carousel_post:
        kind = "carousel"
        plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
        post = next((p for p in plan["posts"] if p["id"] == args.carousel_post), None)
        if not post or not post.get("carousel"):
            sys.exit(f"plan.json has no carousel for {args.carousel_post}; run pipeline.week_plan --render first")
        files = [run / "cards" / name for name in post["carousel"]]
        missing = [str(f.relative_to(run)) for f in files if not f.exists()]
        if missing:
            sys.exit("cards not rendered yet: " + ", ".join(missing))
        lo, hi = cfg["carousel_items"]
        if not lo <= len(files) <= hi:
            sys.exit(f"{len(files)} cards for {args.carousel_post}; need {lo}-{hi}")
        preview = files[0]
        digest = hashlib.sha256("".join(sha(f) for f in files).encode()).hexdigest()[:16]
        file_lines = [f"  {f.relative_to(run)}" for f in files] + \
                     ["  -> 한 장씩 Supabase Storage 공개 버킷에 올린 뒤 그 주소로 게시 (tools/image_host.py)"]
    else:
        kind = "carousel"
        d = run / (args.carousel or cfg["default_cards_dir"])
        files = sorted(d.glob("card_*.png"))
        lo, hi = cfg["carousel_items"]
        if not lo <= len(files) <= hi:
            sys.exit(f"{len(files)} cards in {d}; need {lo}-{hi}")
        if not args.image_base_url:
            sys.exit("Carousel images need a public URL (Meta downloads them). No image host is set up yet "
                     "(config publish.image_host is null); choose one first, then pass --image-base-url.")
        preview = d / "contact.png"
        digest = hashlib.sha256("".join(sha(f) for f in files).encode()).hexdigest()[:16]
        file_lines = [f"  {f.relative_to(run)}  -> {args.image_base_url.rstrip('/')}/{f.name}" for f in files]

    ai = cfg["ai_generated"][kind] if args.ai is None else args.ai
    prev = already_posted(run, digest)
    if prev and not args.again:
        sys.exit(f"already published as {prev.get('media_id')} ({prev.get('permalink')}); use --again to post again")

    q = limit.get("quota_usage")
    tot = (limit.get("config") or {}).get("quota_total")
    summary = [
        f"=== Instagram {kind} 게시 확인 ===",
        f"계정: @{acct.get('username')} ({acct.get('account_type') or '-'}) via {ig.login}",
        f"게시 한도: 24시간 {q}/{tot} 사용",
        f"캡션 ({cap_src}, {len(caption)}자):", "-" * 40, caption, "-" * 40,
        "파일:", *file_lines,
        f"AI 라벨: {'is_ai_generated=true' if ai else '없음'}",
        f"미리보기: {preview}",
    ]
    if warns:
        summary.append("캡션 경고: " + ", ".join(warns))
    t_review = time.time()
    if args.approved_in_chat:
        print("\n".join(summary) + "\n(채팅에서 받은 승인으로 게시)")
    elif not confirm(summary):
        print("취소함. 아무것도 보내지 않았어요.")
        return
    review_s = round(time.time() - t_review, 1)

    entry = {"kind": kind, "files": [str(f.relative_to(run)) for f in files], "sha": digest,
             "caption_source": cap_src, "caption": caption, "is_ai_generated": ai, "login": ig.login,
             "confirmed_at": now(), "human_review_s": review_s,
             "approved_via": "chat" if args.approved_in_chat else "terminal"}
    ai_param = {"is_ai_generated": "true"} if ai else {}

    if args.post_id:
        entry["post_id"] = args.post_id
    if kind == "image":
        from tools.image_host import upload
        url = upload(files[0], f"{run.name}/{files[0].name}")
        entry["image_url"] = url
        cid = ig.post("create image container", f"{ig.user_id}/media", image_url=url, caption=caption, **ai_param)["id"]
        wait_finished(ig, cid, cfg)
    elif kind == "reel":
        c = ig.post("create reel container", f"{ig.user_id}/media", media_type="REELS", upload_type="resumable",
                    caption=caption, share_to_feed=str(cfg["reel_share_to_feed"]).lower(), **ai_param)
        cid, uri = c["id"], c["uri"]
        print(f"  container {cid} created, uploading {files[0].stat().st_size / 1e6:.1f} MB")
        try:
            ig.upload_binary("resumable upload", uri, files[0])
            wait_finished(ig, cid, cfg)
        except SystemExit as e:
            record(run, {**entry, "status": "upload_failed", "container_id": cid, "error": str(e), "at": now()})
            raise
    else:
        if args.carousel_post:
            from tools.image_host import upload
            urls = [upload(f, f"{run.name}/{f.name}") for f in files]
            entry["image_urls"] = urls
        else:
            base = args.image_base_url.rstrip("/")
            urls = [f"{base}/{f.name}" for f in files]
        children = []
        for f, url in zip(files, urls):  # AI label goes on the carousel container only; on children it is an error
            ch = ig.post(f"carousel item {f.name}", f"{ig.user_id}/media", image_url=url,
                         is_carousel_item="true")
            children.append(ch["id"])
        for ch in children:
            wait_finished(ig, ch, cfg)
        cid = ig.post("create carousel container", f"{ig.user_id}/media", media_type="CAROUSEL",
                      children=",".join(children), caption=caption, **ai_param)["id"]
        entry["children"] = children
        wait_finished(ig, cid, cfg)
    finish(ig, run, cid, entry)


if __name__ == "__main__":
    main()
