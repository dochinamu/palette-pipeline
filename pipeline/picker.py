"""Picker: score collected YouTube Shorts candidates with Claude and pick one
for today's recipe card (Status=picked, Picked At=today KST).

Usage:
    python -m pipeline.picker            # score and pick in Notion
    python -m pipeline.picker --dry-run  # score and print only, no Notion writes
"""
import argparse
import json
import sys
from datetime import datetime, timedelta

import anthropic
from pydantic import BaseModel

from pipeline import notion as N
from pipeline.collector import KST, video_id_from_url, yt_get
from pipeline.config import ROOT, load_settings, require

PAST_STATUSES = ("picked", "generated", "approved", "posted")
PROMPT_PATH = ROOT / "prompts" / "picker_v1.md"
FEEDBACK_PATH = ROOT / "config" / "picker_feedback.md"


class CandidateScore(BaseModel):
    page_id: str
    target_fit: int
    simplicity: int
    card_fit: int
    novelty: int
    total: int
    reason_ko: str
    is_ad_or_offtopic: bool


class PickerResult(BaseModel):
    scores: list[CandidateScore]


def prop_title(page: dict, name: str) -> str:
    items = page.get("properties", {}).get(name, {}).get("title") or []
    return "".join(t.get("plain_text", "") for t in items)


def prop_rich_text(page: dict, name: str) -> str:
    items = page.get("properties", {}).get(name, {}).get("rich_text") or []
    return "".join(t.get("plain_text", "") for t in items)


def prop_number(page: dict, name: str):
    return page.get("properties", {}).get(name, {}).get("number")


def prop_url(page: dict, name: str) -> str | None:
    return page.get("properties", {}).get(name, {}).get("url")


def picked_today(db: N.Notion, today_kst: str) -> list[dict]:
    """Rows whose Picked At date equals today (KST), regardless of Status."""
    return db.query({"property": "Picked At", "date": {"equals": today_kst}})


def recent_collected_pages(db: N.Notion, max_age_days: int) -> list[dict]:
    cutoff = datetime.now(KST) - timedelta(days=max_age_days)
    return db.query({
        "and": [
            {"property": "Status", "select": {"equals": "collected"}},
            {"timestamp": "created_time", "created_time": {"on_or_after": cutoff.isoformat()}},
        ]
    })


def recent_past_titles(db: N.Notion, limit: int) -> list[str]:
    pages = db.query({
        "or": [
            {"property": "Status", "select": {"equals": s}}
            for s in PAST_STATUSES
        ]
    })
    pages.sort(key=lambda p: p.get("created_time", ""), reverse=True)
    titles: list[str] = []
    for p in pages:
        t = prop_title(p, "Name").strip()
        if t:
            titles.append(t)
        if len(titles) >= limit:
            break
    return titles


def fetch_video_snippets(video_ids: list[str], yt_key: str) -> dict[str, dict]:
    """Fetch snippet (description, tags, etc.) via YouTube videos.list in chunks of 50."""
    unique_ids = list(dict.fromkeys(vid for vid in video_ids if vid))
    snippets: dict[str, dict] = {}
    for i in range(0, len(unique_ids), 50):
        chunk = unique_ids[i:i + 50]
        res = yt_get("videos", yt_key, part="snippet", id=",".join(chunk))
        for item in res.get("items", []):
            snippets[item["id"]] = item.get("snippet") or {}
    return snippets


def build_candidates(pages: list[dict], yt_key: str, desc_max_chars: int) -> list[dict]:
    page_vid_pairs = [
        (p, video_id_from_url(prop_url(p, "Source URL")))
        for p in pages
    ]
    snippets = fetch_video_snippets([vid for _, vid in page_vid_pairs if vid], yt_key)
    candidates: list[dict] = []
    for p, vid in page_vid_pairs:
        snippet = snippets.get(vid, {}) if vid else {}
        title = prop_title(p, "Name") or snippet.get("title", "")
        channel = prop_rich_text(p, "Source Channel") or snippet.get("channelTitle", "")
        raw_views = prop_number(p, "Source Views")
        views = int(raw_views) if raw_views is not None else 0
        description = (snippet.get("description") or "")[:desc_max_chars]
        tags = snippet.get("tags") or []
        candidates.append({
            "page_id": p["id"],
            "title": title,
            "channel": channel,
            "views": views,
            "description": description,
            "tags": tags,
        })
    return candidates


def render_prompt(cfg: dict, past_titles: list[str], candidates: list[dict]) -> str:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    feedback = (
        FEEDBACK_PATH.read_text(encoding="utf-8").strip()
        if FEEDBACK_PATH.exists()
        else ""
    ) or "No performance feedback yet."
    past_block = "\n".join(f"- {t}" for t in past_titles) if past_titles else "(None yet)"
    candidates_block = json.dumps(candidates, ensure_ascii=False, indent=2)
    return template.format(
        **{f"w_{k}": v for k, v in cfg["weights"].items()},
        feedback=feedback,
        past_titles=past_block,
        candidates=candidates_block,
    )


def score_candidates(
    cfg: dict,
    past_titles: list[str],
    candidates: list[dict],
) -> tuple[dict[str, dict], object]:
    """Call Claude once with structured output and validate/recalculate scores.

    Candidates are sent with short aliases (c01, c02, ...) instead of Notion page
    UUIDs: with 30 long UUIDs the model returned a single made-up id (2026-11-26).
    """
    alias = {f"c{i:02d}": c["page_id"] for i, c in enumerate(candidates, 1)}
    sent = [{**c, "page_id": a} for a, c in zip(alias, candidates)]
    prompt = render_prompt(cfg, past_titles, sent)
    client = anthropic.Anthropic()
    response = client.messages.parse(
        model=cfg["model"],
        max_tokens=cfg.get("max_tokens", 16000),
        output_config={"effort": cfg["effort"]},
        messages=[{"role": "user", "content": prompt}],
        output_format=PickerResult,
    )

    if response.stop_reason == "refusal":
        print("[picker] error: Claude refused the request; aborting without Notion writes.",
              file=sys.stderr)
        print_usage(response.usage)
        sys.exit(1)

    parsed = response.parsed_output
    if parsed is None:
        print(f"[picker] error: empty parsed output (stop_reason={response.stop_reason}); "
              f"aborting without Notion writes.", file=sys.stderr)
        print_usage(response.usage)
        sys.exit(1)

    weights = cfg["weights"]
    scored: dict[str, dict] = {}
    for item in parsed.scores:
        if item.page_id not in alias:
            print(f"[picker] warning: ignoring unknown id {item.page_id!r}")
            continue
        page_id = alias[item.page_id]
        if page_id in scored:
            print(f"[picker] warning: duplicate id {item.page_id!r}; keeping first")
            continue
        tf = max(0, min(weights["target_fit"], item.target_fit))
        sp = max(0, min(weights["simplicity"], item.simplicity))
        cf = max(0, min(weights["card_fit"], item.card_fit))
        nv = max(0, min(weights["novelty"], item.novelty))
        total = tf + sp + cf + nv
        if item.total != total:
            print(f"[picker] note: recalculated total for {item.page_id} "
                  f"({item.total} -> {total})")
        scored[page_id] = {
            "target_fit": tf,
            "simplicity": sp,
            "card_fit": cf,
            "novelty": nv,
            "total": total,
            "reason_ko": item.reason_ko.strip(),
            "is_ad_or_offtopic": item.is_ad_or_offtopic,
        }

    for c in candidates:
        if c["page_id"] not in scored:
            print(f"[picker] warning: missing score for {c['page_id']} ({c['title']}); "
                  f"leaving Score empty for next run")

    return scored, response.usage


def print_usage(usage) -> None:
    if usage is None:
        return
    print(f"[picker] tokens: input={usage.input_tokens:,} output={usage.output_tokens:,}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="score candidates and print results without writing to Notion")
    args = ap.parse_args()

    cfg = load_settings("picker")
    env = require("YOUTUBE_API_KEY", "ANTHROPIC_API_KEY", "NOTION_TOKEN", "NOTION_DB_ID")
    db = N.Notion(env["NOTION_TOKEN"], env["NOTION_DB_ID"])

    today_kst = datetime.now(KST).strftime("%Y-%m-%d")
    max_age_days = cfg.get("candidate_max_age_days", 7)
    min_score = cfg.get("min_score_to_pick", 60)
    past_limit = cfg.get("past_titles_limit", 30)
    desc_max_chars = cfg.get("description_max_chars", 800)

    # 1. Check whether a row has already been picked today (KST), regardless of Status.
    already_picked = picked_today(db, today_kst)
    print(f"[picker] today (KST): {today_kst} | already picked today: {len(already_picked)}")

    # 2. Gather recent collected rows and split into unscored vs. already scored.
    recent = recent_collected_pages(db, max_age_days)
    unscored_pages = [p for p in recent if prop_number(p, "Score") is None]
    already_scored_pages = [p for p in recent if prop_number(p, "Score") is not None]
    print(f"[picker] recent collected (last {max_age_days}d): {len(recent)} "
          f"({len(unscored_pages)} unscored, {len(already_scored_pages)} already scored)")

    scored_by_id: dict[str, dict] = {}
    usage = None

    if unscored_pages:
        # 3. Enrich with YouTube snippet (description, tags).
        candidates = build_candidates(unscored_pages, env["YOUTUBE_API_KEY"], desc_max_chars)
        candidates_by_id = {c["page_id"]: c for c in candidates}

        # 4. Gather recent past titles for novelty check.
        past_titles = recent_past_titles(db, past_limit)
        print(f"[picker] past titles loaded: {len(past_titles)}")

        # 5. Call Claude once to score all unscored candidates together.
        scored_by_id, usage = score_candidates(cfg, past_titles, candidates)

        # Print score table sorted high to low.
        ranked = sorted(
            scored_by_id.items(),
            key=lambda kv: (kv[1]["total"], candidates_by_id[kv[0]]["views"]),
            reverse=True,
        )
        print(f"[picker] scores ({len(ranked)}/{len(candidates)} scored):")
        for pid, s in ranked:
            c = candidates_by_id[pid]
            flag = " [AD/OFF]" if s["is_ad_or_offtopic"] else ""
            print(
                f"  {s['total']:>3} "
                f"(tf={s['target_fit']} sp={s['simplicity']} cf={s['card_fit']} nv={s['novelty']})"
                f"{flag}  {c['title']} / {c['channel']}"
            )
            print(f"      -> {s['reason_ko']}")

        # 6. Write Score and Score Reason to Notion.
        if args.dry_run:
            print(f"[picker] (dry-run) would write Score and Score Reason for {len(scored_by_id)} rows")
        else:
            for pid, s in scored_by_id.items():
                db.update(pid, {
                    "Score": N.number(s["total"]),
                    "Score Reason": N.rich_text(s["reason_ko"]),
                })
            print(f"[picker] updated Score and Score Reason for {len(scored_by_id)} rows")
    else:
        print("[picker] no unscored candidates; skipping Claude call")

    # 7. Pick one top candidate if nothing was picked today yet.
    if already_picked:
        picked_names = ", ".join(prop_title(p, "Name") or p["id"] for p in already_picked)
        print(f"[picker] skipping pick (already picked today): {picked_names}")
    else:
        pool: list[dict] = []
        for p in already_scored_pages:
            raw_views = prop_number(p, "Source Views")
            pool.append({
                "page_id": p["id"],
                "score": prop_number(p, "Score"),
                "views": int(raw_views) if raw_views is not None else 0,
                "title": prop_title(p, "Name"),
                "channel": prop_rich_text(p, "Source Channel"),
            })
        for p in unscored_pages:
            if p["id"] in scored_by_id:
                raw_views = prop_number(p, "Source Views")
                pool.append({
                    "page_id": p["id"],
                    "score": scored_by_id[p["id"]]["total"],
                    "views": int(raw_views) if raw_views is not None else 0,
                    "title": prop_title(p, "Name"),
                    "channel": prop_rich_text(p, "Source Channel"),
                })

        if not pool:
            print("[picker] no scored collected candidates available to pick")
        else:
            best = max(pool, key=lambda x: (x["score"], x["views"]))
            if best["score"] < min_score:
                print(
                    f"[picker] top candidate score {best['score']} < min_score_to_pick ({min_score}); "
                    f"not picking ({best['title']})"
                )
            elif args.dry_run:
                print(
                    f"[picker] (dry-run) would pick: [{best['score']}] "
                    f"{best['title']} / {best['channel']} (Picked At={today_kst})"
                )
            else:
                db.update(best["page_id"], {
                    "Status": N.select("picked"),
                    "Picked At": N.date(today_kst),
                })
                print(
                    f"[picker] picked: [{best['score']}] "
                    f"{best['title']} / {best['channel']} (Picked At={today_kst})"
                )

    if usage is not None:
        print_usage(usage)
    else:
        print("[picker] tokens: input=0 output=0 (no Claude call)")


if __name__ == "__main__":
    main()
