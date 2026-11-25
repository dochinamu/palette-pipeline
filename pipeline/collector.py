"""Collector: search YouTube for single-household home-cooking Shorts and add new
ones to Notion with Status=collected.

Dedup key is the YouTube video ID. Every link is stored in one canonical form
(https://www.youtube.com/shorts/<id>), and existing rows are read back with any
YouTube URL form recognised, so the same video is never added twice.

Usage:
    python -m pipeline.collector            # write to Notion
    python -m pipeline.collector --dry-run  # search and print only
"""
import argparse
import re
from datetime import datetime, timedelta, timezone

import requests

from pipeline import notion as N
from pipeline.config import load_settings, require

YT = "https://www.googleapis.com/youtube/v3"
ID_RE = re.compile(r"(?:shorts/|v=|youtu\.be/|embed/)([A-Za-z0-9_-]{11})")
DUR_RE = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


class YouTubeError(RuntimeError):
    pass


def yt_get(endpoint: str, key: str, **params) -> dict:
    r = requests.get(f"{YT}/{endpoint}", params={**params, "key": key}, timeout=30)
    if not r.ok:
        # Do not use raise_for_status(): its message contains the URL with the API key.
        try:
            msg = r.json()["error"]["message"]
        except (ValueError, KeyError):
            msg = r.text[:200]
        raise YouTubeError(f"YouTube {endpoint} -> {r.status_code}: {msg}")
    return r.json()


def canonical_url(video_id: str) -> str:
    return f"https://www.youtube.com/shorts/{video_id}"


def video_id_from_url(u: str | None) -> str | None:
    m = ID_RE.search(u or "")
    return m.group(1) if m else None


def seconds(iso: str) -> int:
    d, h, m, s = (int(x or 0) for x in DUR_RE.fullmatch(iso).groups())
    return ((d * 24 + h) * 60 + m) * 60 + s


def search(query: str, cfg: dict, key: str) -> list[dict]:
    """Return Shorts for one query, sorted by views (desc)."""
    after = datetime.now(timezone.utc) - timedelta(days=cfg["published_within_days"])
    res = yt_get(
        "search", key,
        part="snippet", q=query, type="video", videoDuration="short",
        order="viewCount", maxResults=cfg["results_per_query"],
        regionCode=cfg["region_code"], relevanceLanguage=cfg["relevance_language"],
        publishedAfter=after.strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    ids = [it["id"]["videoId"] for it in res.get("items", [])]
    if not ids:
        return []
    details = yt_get("videos", key, part="snippet,contentDetails,statistics", id=",".join(ids))
    videos = []
    for v in details.get("items", []):
        dur = seconds(v["contentDetails"]["duration"])
        if dur == 0 or dur > cfg["max_duration_sec"]:
            continue
        videos.append({
            "id": v["id"],
            "title": v["snippet"]["title"],
            "channel": v["snippet"]["channelTitle"],
            "views": int(v["statistics"].get("viewCount", 0)),
            "duration": dur,
            "query": query,
        })
    return sorted(videos, key=lambda x: x["views"], reverse=True)


def pick_round_robin(per_query: list[list[dict]], limit: int) -> list[dict]:
    """Take the top video from each query in turn so no single query fills the quota."""
    chosen, seen = [], set()
    queues = [list(q) for q in per_query]
    while len(chosen) < limit and any(queues):
        for q in queues:
            while q and q[0]["id"] in seen:
                q.pop(0)
            if q and len(chosen) < limit:
                v = q.pop(0)
                seen.add(v["id"])
                chosen.append(v)
    return chosen


def existing_video_ids(db: N.Notion) -> set[str]:
    pages = db.query({"property": "Source URL", "url": {"is_not_empty": True}})
    ids = set()
    for p in pages:
        vid = video_id_from_url(p["properties"]["Source URL"]["url"])
        if vid:
            ids.add(vid)
    return ids


KST = timezone(timedelta(hours=9))


def added_today(db: N.Notion) -> int:
    """Rows created since 00:00 KST today, so manual re-runs share the daily limit."""
    midnight = datetime.now(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    return len(db.query({"timestamp": "created_time",
                         "created_time": {"on_or_after": midnight.isoformat()}}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="search only, do not write to Notion")
    args = ap.parse_args()

    cfg = load_settings("collector")
    names = ["YOUTUBE_API_KEY"] + ([] if args.dry_run else ["NOTION_TOKEN", "NOTION_DB_ID"])
    env = require(*names)

    per_query = []
    for q in cfg["queries"]:
        vids = search(q, cfg, env["YOUTUBE_API_KEY"])
        print(f"[search] {q!r}: {len(vids)} shorts")
        per_query.append(vids)
    found = len({v["id"] for vs in per_query for v in vs})

    if args.dry_run:
        known, today = set(), 0
    else:
        db = N.Notion(env["NOTION_TOKEN"], env["NOTION_DB_ID"])
        known = existing_video_ids(db)
        today = added_today(db)
    fresh = [[v for v in vs if v["id"] not in known] for vs in per_query]
    dup = found - len({v["id"] for vs in fresh for v in vs})
    room = max(0, cfg["daily_limit"] - today)
    print(f"[collector] already added today (KST) {today} -> room for {room}")
    chosen = pick_round_robin(fresh, room)

    added = 0
    for v in chosen:
        line = f"{v['views']:>10,}  {v['duration']:>3}s  [{v['query']}] {v['title']} / {v['channel']}"
        if args.dry_run:
            print("  (dry) " + line)
            continue
        db.create({
            "Name": N.title(v["title"]),
            "Source URL": N.url(canonical_url(v["id"])),
            "Source Channel": N.rich_text(v["channel"]),
            "Source Views": N.number(v["views"]),
            "Status": N.select("collected"),
        })
        added += 1
        print("  + " + line)

    print(f"[collector] found {found} / already in Notion {dup} / "
          f"{'would add' if args.dry_run else 'added'} {len(chosen) if args.dry_run else added} "
          f"(limit {cfg['daily_limit']})")


if __name__ == "__main__":
    main()
