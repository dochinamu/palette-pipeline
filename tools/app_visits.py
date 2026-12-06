"""Count app visits per post (utm_content) from the app's own visits table in Supabase.

    python -m tools.app_visits                     # table since config/exclusions.json "since"
    python -m tools.app_visits --since 2026-12-02  # from a date (KST midnight)
    python -m tools.app_visits --json out.json     # also save the numbers

The app (palette-kitchen-app) writes one row per browser tab when it is opened: anonymous user id, UTM tags,
referrer, and last_seen_at (updated every 15 s while the page is visible). Rows are never changed here.
Left out when counting (config/exclusions.json): the owner's anonymous ids, bot referrers (m.facebook.com) and the
pipeline's own screen recordings (utm_source=recording).
The table is readable only with the service key, so this needs SUPABASE_SERVICE_ROLE_KEY in .env (never commit it).

Per utm_content it reports:
    visits   rows (tab opens)
    people   distinct anonymous users
    bounced  visits that stayed under app.bounce_seconds ("left right away")
    no_time  visits without last_seen_at (rows written before the app started recording it, about 2026-12-01
             afternoon), so their length is unknown; they are not counted as bounced
"""
import argparse
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import requests

from pipeline.config import ROOT, require
from pipeline.experiment import KST, cfg, parse_db_ts, read_json, write_json

FIELDS = "id,user_id,utm_source,utm_medium,utm_campaign,utm_content,referrer,path,created_at,last_seen_at"
PAGE = 1000


def fetch_visits(since_iso: str, session=None) -> list[dict]:
    key = require("SUPABASE_SERVICE_ROLE_KEY")["SUPABASE_SERVICE_ROLE_KEY"]
    base = cfg()["app"]["supabase_url"].rstrip("/")
    http = session or requests
    rows, start = [], 0
    while True:
        try:
            r = http.request("GET", f"{base}/rest/v1/visits", timeout=60,
                             params={"select": FIELDS, "created_at": f"gte.{since_iso}", "order": "created_at.asc"},
                             headers={"apikey": key, "Authorization": f"Bearer {key}",
                                      "Range-Unit": "items", "Range": f"{start}-{start + PAGE - 1}"})
        except requests.RequestException as e:
            raise SystemExit(f"visits: network error ({type(e).__name__})") from None
        if not r.ok:
            raise SystemExit(f"visits: HTTP {r.status_code} {r.text[:200].replace(key, '<key>')}")
        page = r.json()
        rows += page
        if len(page) < PAGE:
            return rows
        start += PAGE


def load_exclusions() -> dict:
    return read_json(ROOT / cfg()["exclusions"])


def is_excluded(row: dict, ex: dict) -> str | None:
    if row.get("user_id") in set(ex.get("owner_user_ids", [])):
        return "owner"
    ref = (row.get("referrer") or "").lower()
    if any(p in ref for p in ex.get("bot_referrer_patterns", [])):
        return "bot_referrer"
    if (row.get("utm_source") or "") in set(ex.get("skip_utm_sources", [])):
        return "recording"
    return None


def _ts(s: str | None) -> datetime | None:
    return parse_db_ts(s)


def summarize(rows: list[dict], ex: dict, bounce_seconds: int) -> dict:
    """{"by_content": {content: {...}}, "by_source": {...}, "excluded": {reason: n}}"""
    by_content = defaultdict(lambda: {"source": None, "visits": 0, "people": set(), "bounced": 0, "no_time": 0})
    by_source = defaultdict(lambda: {"visits": 0, "people": set()})
    excluded = defaultdict(int)
    for row in rows:
        why = is_excluded(row, ex)
        if why:
            excluded[why] += 1
            continue
        content = row.get("utm_content") or "(none)"
        source = row.get("utm_source") or "(none)"
        c = by_content[content]
        c["source"] = c["source"] or source
        c["visits"] += 1
        c["people"].add(row["user_id"])
        start, seen = _ts(row.get("created_at")), _ts(row.get("last_seen_at"))
        if not seen:
            c["no_time"] += 1
        elif (seen - start).total_seconds() < bounce_seconds:
            c["bounced"] += 1
        s = by_source[source]
        s["visits"] += 1
        s["people"].add(row["user_id"])
    out_c = {k: {**v, "people": len(v["people"])} for k, v in sorted(by_content.items())}
    out_s = {k: {**v, "people": len(v["people"])} for k, v in sorted(by_source.items())}
    return {"by_content": out_c, "by_source": out_s, "excluded": dict(excluded)}


def counts(since_iso: str | None = None, session=None) -> dict:
    ex = load_exclusions()
    since_iso = since_iso or ex["since"]
    rows = fetch_visits(since_iso, session=session)
    out = summarize(rows, ex, cfg()["app"]["bounce_seconds"])
    out.update(since=since_iso, fetched_at=datetime.now(KST).isoformat(timespec="seconds"), rows=len(rows))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", help="YYYY-MM-DD (KST) or ISO time; default: exclusions.json since")
    ap.add_argument("--json", help="save the numbers to this file")
    args = ap.parse_args()
    since = args.since
    if since and len(since) == 10:
        since = datetime.fromisoformat(since).replace(tzinfo=KST).isoformat()
    out = counts(since)
    print(f"since {out['since']}  rows {out['rows']}  excluded {out['excluded']}")
    print(f"{'utm_content':<20}{'source':<12}{'visits':>7}{'people':>8}{'bounced':>9}{'no_time':>9}")
    for k, v in out["by_content"].items():
        print(f"{k:<20}{v['source']:<12}{v['visits']:>7}{v['people']:>8}{v['bounced']:>9}{v['no_time']:>9}")
    if args.json:
        path = Path(args.json)
        write_json(path if path.is_absolute() else ROOT / path, out)


if __name__ == "__main__":
    main()
