"""Stage 2: choose the reference Short whose format the next reel borrows.

Reads   runs/<run>/candidates.json   (written by: python -m tools.youtube_outliers --json ...)
Writes  runs/<run>/format.json, runs/<run>/format.md, appends to runs/<run>/run.json

Usage:
    python -m pipeline.format_picker --run runs/20261129-cabbage
    python -m pipeline.format_picker --run runs/20261129-cabbage --show-prompt   # print prompt, no API call
"""
import argparse
import json
import sys
from typing import Literal

from pydantic import BaseModel

from pipeline.collector import seconds, yt_get
from pipeline.config import ROOT, require
from pipeline.reels_common import brand_rules, call_claude, log_stage, read_json, run_dir, settings, write_json

PROMPT_FILE = "format_picker_v1.md"


class Exclusion(BaseModel):
    id: str
    reason_ko: str


class Beat(BaseModel):
    order: int
    role: Literal["hook", "build", "payoff", "cta"]
    start_sec: float
    end_sec: float
    structure_en: str
    caption_rhythm_en: str


class FormatPick(BaseModel):
    excluded: list[Exclusion]
    chosen_id: str
    reason_ko: str
    borrowed_structure_ko: str
    dropped_message_ko: str
    beats: list[Beat]
    inference_note_ko: str


def enrich(cands: list[dict], key: str, max_chars: int) -> list[dict]:
    ids = list(dict.fromkeys(c["id"] for c in cands))
    meta = {}
    for i in range(0, len(ids), 50):
        res = yt_get("videos", key, part="snippet,contentDetails", id=",".join(ids[i:i + 50]))
        for v in res.get("items", []):
            s = v.get("snippet") or {}
            meta[v["id"]] = {"channel": s.get("channelTitle", ""),
                             "description": (s.get("description") or "")[:max_chars],
                             "tags": (s.get("tags") or [])[:15],
                             "duration_sec": seconds(v["contentDetails"]["duration"])}
    out, seen = [], set()
    for c in cands:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        out.append({**c, **meta.get(c["id"], {})})
    return out


def to_markdown(pick: dict, chosen: dict) -> str:
    lines = [f"# 형식 고르기 결과 ({pick['prompt']}, {pick['model']})", "",
             f"**고른 영상**: {chosen['title']}", f"{chosen['url']} | {chosen.get('channel', '')} | "
             f"{chosen.get('duration_sec', '?')}초 | 점수 {chosen['score']}x", "",
             f"**고른 이유**: {pick['reason_ko']}", "", f"**빌리는 구조**: {pick['borrowed_structure_ko']}", "",
             f"**버리는 메시지**: {pick['dropped_message_ko']}", "", f"**추측이 섞인 부분**: {pick['inference_note_ko']}", "",
             "| # | 역할 | 초 | 구조 | 자막 리듬 |", "|---|---|---|---|---|"]
    for b in pick["beats"]:
        lines.append(f"| {b['order']} | {b['role']} | {b['start_sec']:g}~{b['end_sec']:g} | {b['structure_en']} | {b['caption_rhythm_en']} |")
    lines += ["", "**뺀 후보**", ""] + [f"- {e['title']}: {e['reason_ko']}" for e in pick["excluded"]]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--show-prompt", action="store_true")
    args = ap.parse_args()
    run, cfg = run_dir(args.run), settings()

    cands = read_json(run / "candidates.json")["candidates"]
    if not cands:
        sys.exit("candidates.json has no candidates")
    cands = enrich(cands, require("YOUTUBE_API_KEY")["YOUTUBE_API_KEY"], cfg["description_max_chars"])
    alias = {f"v{i:02d}": c for i, c in enumerate(cands, 1)}
    sent = [{"id": a, **{k: c.get(k) for k in ("query", "title", "channel", "views", "subs", "channel_median",
                                                 "score", "duration_sec", "description", "tags")}}
            for a, c in alias.items()]
    prompt = (ROOT / "prompts" / PROMPT_FILE).read_text(encoding="utf-8").format(
        brand_rules=brand_rules(), target_duration_sec=cfg["target_duration_sec"],
        meals_per_course=cfg["meals_per_course"], candidates=json.dumps(sent, ensure_ascii=False, indent=2))
    if args.show_prompt:
        print(prompt)
        return

    parsed, usage = call_claude(cfg, prompt, FormatPick)
    if parsed.chosen_id not in alias:
        sys.exit(f"Claude chose an unknown id {parsed.chosen_id!r}; nothing written")
    chosen = alias[parsed.chosen_id]
    pick = {"prompt": PROMPT_FILE, "model": cfg["model"], **parsed.model_dump(),
            "chosen": chosen,
            "excluded": [{**e.model_dump(), "title": alias.get(e.id, {}).get("title", "?"),
                          "url": alias.get(e.id, {}).get("url")} for e in parsed.excluded]}
    write_json(run / "format.json", pick)
    (run / "format.md").write_text(to_markdown(pick, chosen), encoding="utf-8")
    log_stage(run, "format_picker", prompt=PROMPT_FILE, model=cfg["model"], usage=usage,
              candidates=len(cands), excluded=len(parsed.excluded), chosen=chosen["url"])
    print(f"Chose: {chosen['title']} ({chosen['url']})")
    print(f"Excluded {len(parsed.excluded)} of {len(cands)}. Wrote format.json and format.md. Usage: {usage}")


if __name__ == "__main__":
    main()
