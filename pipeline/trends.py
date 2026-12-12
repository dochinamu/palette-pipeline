"""Trends (part of the v2 Collector): menus and ingredients popping up across many YouTube Shorts this week.

    python -m pipeline.trends runs/week-20261202            # writes trends.json (pipeline/collect.py calls this too)
    python -m pipeline.trends runs/week-20261202 --show-prompt

1. YouTube Data API search: Shorts from the last N days for each query in config/experiment.yaml trends.queries,
   ordered by views (same search as tools/youtube_outliers.py, without the channel-median scoring).
2. One Claude call (prompts/trend_extract_v1.md) lists the menu and ingredient names in each title.
3. Code counts, for each name, how many different channels used it and their total views. A name is a trend only if
   at least trends.min_channels channels used it, so it is common ground rather than one creator's idea.
Only the names and counts are kept for the week plan. Titles stay in trends.json (git-ignored) so the owner can check
where a name came from; they are never given to the post-writing prompt.
"""
import argparse
from collections import defaultdict

from pydantic import BaseModel

from pipeline.config import ROOT, require
from pipeline.experiment import cfg, log, now_iso, read_json, week_dir, write_json


class TitleNames(BaseModel):
    id: str
    names: list[str]


class Extracted(BaseModel):
    items: list[TitleNames]


def search_videos(tcfg: dict) -> tuple[list[dict], int]:
    from tools.youtube_outliers import Quota, search_ids, video_details
    key = require("YOUTUBE_API_KEY")["YOUTUBE_API_KEY"]
    q = Quota()
    seen, videos = set(), []
    for query in tcfg["queries"]:
        ids = [i for i in search_ids(q, key, query, tcfg) if i not in seen]
        seen.update(ids)
        for v in video_details(q, key, ids):
            v["query"] = query
            videos.append(v)
    return videos, q.units


def build_prompt(videos: list[dict]) -> str:
    tpl = (ROOT / cfg()["trends"]["prompt"]).read_text(encoding="utf-8")
    lines = "\n".join(f"{v['id']}\t{v['title']}" for v in videos)
    return tpl.replace("{titles}", lines)


def aggregate(videos: list[dict], extracted: dict[str, list[str]], min_channels: int, top: int) -> list[dict]:
    """extracted: video id -> names. Returns names used by >= min_channels channels, most channels first."""
    chans, views, vids = defaultdict(set), defaultdict(int), defaultdict(list)
    for v in videos:
        for name in {n.strip() for n in extracted.get(v["id"], []) if n and n.strip()}:
            chans[name].add(v["channel_id"])
            views[name] += v.get("views", 0)
            vids[name].append(v["id"])
    rows = [{"name": n, "channels": len(c), "videos": len(vids[n]), "views": views[n]}
            for n, c in chans.items() if len(c) >= min_channels]
    rows.sort(key=lambda r: (-r["channels"], -r["views"]))
    return rows[:top]


def to_md(rows: list[dict], tcfg: dict, n_videos: int) -> str:
    L = [f"## 요즘 뜨는 메뉴와 재료 (유튜브 쇼츠 {n_videos}개, 최근 {tcfg['published_within_days']}일, "
         f"서로 다른 채널 {tcfg['min_channels']}곳 이상)", ""]
    if not rows:
        L.append("- 기준을 넘는 이름이 없음")
    for r in rows:
        L.append(f"- {r['name']}: 채널 {r['channels']}곳, 영상 {r['videos']}개, 조회 합계 {r['views']:,}")
    L += ["", "이름만 쓴다. 영상 제목, 첫 문장, 순서, 한 영상의 내용은 가져오지 않는다.", ""]
    return "\n".join(L)


def run(week, videos=None, extracted=None, units=0) -> dict:
    tcfg = cfg()["trends"]
    if videos is None:
        videos, units = search_videos(tcfg)
    usage = None
    if extracted is None:
        from pipeline.reels_common import call_claude
        parsed, usage = call_claude(tcfg, build_prompt(videos), Extracted)
        extracted = {it.id: it.names for it in parsed.items}
    rows = aggregate(videos, extracted, tcfg["min_channels"], tcfg["top"])
    out = {"collected_at": now_iso(), "quota_units": units, "videos": videos, "extracted": extracted, "trends": rows}
    write_json(week / "trends.json", out)
    log(week, "stages", {"stage": "trends", "videos": len(videos), "quota_units": units, "usage": usage,
                         "prompt": tcfg["prompt"], "trends": [r["name"] for r in rows]})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("week")
    ap.add_argument("--show-prompt", action="store_true", help="search YouTube, print the extraction prompt, stop")
    args = ap.parse_args()
    week = week_dir(args.week)
    if args.show_prompt:
        videos, units = search_videos(cfg()["trends"])
        print(build_prompt(videos))
        print(f"\n({len(videos)} videos, {units} quota units)")
        return
    out = run(week)
    print(to_md(out["trends"], cfg()["trends"], len(out["videos"])))
    print(f"quota {out['quota_units']} units")


if __name__ == "__main__":
    main()
