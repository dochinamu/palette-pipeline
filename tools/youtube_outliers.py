"""Find Shorts that beat their own channel, using the YouTube Data API directly.

Steps:
  1. search.list: query, Shorts (videoDuration=short), uploaded in the last N days
  2. videos.list: duration + views, keep <= max_duration_sec
     keep views >= min_views
  3. channels.list: subscriber count + uploads playlist, keep min..max_subscribers
  4. playlistItems.list + videos.list: each channel's recent uploads -> median views
     (the candidate video itself is left out of its own channel's median)
  5. outlier score = views / channel median, print top N as a Markdown table

Read-only: nothing is written to Notion. Prints the quota units used at the end.

Usage:
    python -m tools.youtube_outliers
    python -m tools.youtube_outliers --query "1인분 집밥" --days 14 --top 5
"""
import argparse
from datetime import datetime, timedelta, timezone
from statistics import median

from pipeline.collector import seconds, yt_get
from pipeline.config import load_settings, require

# Quota cost per call: https://developers.google.com/youtube/v3/determine_quota_cost
COST = {"search": 100, "videos": 1, "channels": 1, "playlistItems": 1}


class Quota:
    def __init__(self):
        self.calls: dict[str, int] = {}

    def get(self, endpoint: str, key: str, **params) -> dict:
        self.calls[endpoint] = self.calls.get(endpoint, 0) + 1
        return yt_get(endpoint, key, **params)

    @property
    def units(self) -> int:
        return sum(COST[e] * n for e, n in self.calls.items())

    def report(self) -> str:
        parts = [f"{e} {n}x{COST[e]}" for e, n in self.calls.items()]
        return f"Quota used: {self.units} units ({', '.join(parts)}); daily default limit 10,000"


def chunks(xs: list, n: int = 50):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def search_ids(q: Quota, key: str, cfg: dict) -> list[str]:
    after = datetime.now(timezone.utc) - timedelta(days=cfg["published_within_days"])
    ids, token = [], None
    for _ in range(cfg["search_pages"]):
        params = dict(part="id", q=cfg["query"], type="video", videoDuration="short",
                      order="viewCount", maxResults=50, regionCode=cfg["region_code"],
                      relevanceLanguage=cfg["relevance_language"],
                      publishedAfter=after.strftime("%Y-%m-%dT%H:%M:%SZ"))
        if token:
            params["pageToken"] = token
        res = q.get("search", key, **params)
        ids += [it["id"]["videoId"] for it in res.get("items", [])]
        token = res.get("nextPageToken")
        if not token:
            break
    return list(dict.fromkeys(ids))


def video_details(q: Quota, key: str, ids: list[str]) -> list[dict]:
    out = []
    for part in chunks(ids):
        res = q.get("videos", key, part="snippet,contentDetails,statistics", id=",".join(part))
        for v in res.get("items", []):
            out.append({
                "id": v["id"],
                "title": v["snippet"]["title"],
                "channel_id": v["snippet"]["channelId"],
                "channel": v["snippet"]["channelTitle"],
                "views": int(v["statistics"].get("viewCount", 0)),
                "duration": seconds(v["contentDetails"]["duration"]),
            })
    return out


def channel_info(q: Quota, key: str, ids: list[str]) -> dict[str, dict]:
    out = {}
    for part in chunks(ids):
        res = q.get("channels", key, part="statistics,contentDetails", id=",".join(part))
        for c in res.get("items", []):
            st = c["statistics"]
            out[c["id"]] = {
                "subs": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)),
                "uploads": c["contentDetails"]["relatedPlaylists"]["uploads"],
            }
    return out


def recent_views(q: Quota, key: str, playlist: str, n: int) -> dict[str, int]:
    """{video_id: views} for a channel's latest n uploads."""
    res = q.get("playlistItems", key, part="contentDetails", playlistId=playlist, maxResults=min(n, 50))
    ids = [it["contentDetails"]["videoId"] for it in res.get("items", [])]
    views = {}
    for part in chunks(ids):
        r = q.get("videos", key, part="statistics", id=",".join(part))
        for v in r.get("items", []):
            views[v["id"]] = int(v["statistics"].get("viewCount", 0))
    return views


def main():
    cfg = load_settings("outliers")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--query", default=cfg["query"])
    ap.add_argument("--days", type=int, default=cfg["published_within_days"])
    ap.add_argument("--top", type=int, default=cfg["top_n"])
    args = ap.parse_args()
    cfg.update(query=args.query, published_within_days=args.days, top_n=args.top)

    key = require("YOUTUBE_API_KEY")["YOUTUBE_API_KEY"]
    q = Quota()

    ids = search_ids(q, key, cfg)
    videos = [v for v in video_details(q, key, ids) if 0 < v["duration"] <= cfg["max_duration_sec"]]
    n_short = len(videos)
    videos = [v for v in videos if v["views"] >= cfg["min_views"]]
    n_views = len(videos)
    chans = channel_info(q, key, sorted({v["channel_id"] for v in videos}))
    hidden = sum(1 for c in chans.values() if c["subs"] is None)
    videos = [v for v in videos
              if chans.get(v["channel_id"], {}).get("subs") is not None
              and cfg["min_subscribers"] <= chans[v["channel_id"]]["subs"] <= cfg["max_subscribers"]]

    cache: dict[str, dict[str, int]] = {}
    rows, thin = [], 0
    for v in videos:
        cid = v["channel_id"]
        if cid not in cache:
            cache[cid] = recent_views(q, key, chans[cid]["uploads"], cfg["channel_recent_videos"])
        others = [n for vid, n in cache[cid].items() if vid != v["id"]]
        if len(others) < cfg["min_median_samples"] or median(others) == 0:
            thin += 1
            continue
        med = median(others)
        rows.append({**v, "subs": chans[cid]["subs"], "median": med, "score": v["views"] / med})

    rows.sort(key=lambda r: r["score"], reverse=True)
    top = rows[:cfg["top_n"]]

    print(f"Query: {cfg['query']} | last {cfg['published_within_days']} days | "
          f"<= {cfg['max_duration_sec']}s | views >= {cfg['min_views']:,} | "
          f"subs {cfg['min_subscribers']:,}-{cfg['max_subscribers']:,}")
    print(f"Search hits {len(ids)} -> <= {cfg['max_duration_sec']}s {n_short} -> views {n_views} -> "
          f"subs filter {len(videos)} -> scored {len(rows)} "
          f"(hidden-subs channels: {hidden}, too few uploads for median: {thin})\n")
    print("| # | 제목 | 링크 | 조회수 | 구독자 수 | 채널 중앙값 | 아웃라이어 점수 |")
    print("|---|---|---|---:|---:|---:|---:|")
    for i, r in enumerate(top, 1):
        title = r["title"].replace("|", "/")
        print(f"| {i} | {title} | https://www.youtube.com/shorts/{r['id']} | {r['views']:,} | "
              f"{r['subs']:,} | {r['median']:,.0f} | {r['score']:.1f}x |")
    print("\n" + q.report())


if __name__ == "__main__":
    main()
