"""Shared helpers for the v2 flow (acquisition hypothesis): week folders, plan.json, UTM links, text checks.

A week lives in one folder, runs/week-<YYYYMMDD>/ (the Wednesday or first posting day):
    plan.json    the week's posts (written by pipeline/week_plan.py or by hand), one per day
    plan.md      the same, for reading and editing
    cards/       rendered Instagram photo cards (tools/render_cards.py)
    run.json     everything that happened: stages, publishes, reviews
    report.md    the latest review (pipeline/reviewer.py)

plan.json:
    {"week": "2026-12-02", "hypothesis": "h1", "posts": [
        {"id": "1202-problem", "date": "2026-12-02", "condition": "problem",
         "threads_text": "...", "card": {"main": "...", "sub": "...", "photo": "photos/1202.png"},
         "link": "https://...?...utm_content=1202-problem"}, ...]}
"""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from pipeline.config import ROOT, load_settings

KST = timezone(timedelta(hours=9))


def cfg() -> dict:
    return load_settings("experiment")


def now_iso() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def week_dir(arg: str) -> Path:
    d = Path(arg)
    if not d.is_absolute():
        d = ROOT / d
    if not d.is_dir():
        sys.exit(f"Week folder not found: {d}")
    return d


def load_plan(week: Path) -> dict:
    p = week / "plan.json"
    if not p.exists():
        sys.exit(f"No plan.json in {week}")
    return read_json(p)


def log(week: Path, key: str, entry: dict) -> None:
    """Append one entry under run.json[key] (stages, publish, review)."""
    path = week / "run.json"
    data = read_json(path) if path.exists() else {"run": week.name}
    data.setdefault(key, []).append({"at": now_iso(), **entry})
    write_json(path, data)


def post_id(day: date, condition: str) -> str:
    return f"{day:%m%d}-{condition}"


def utm_link(content: str, channel: str = "threads") -> str:
    c = cfg()
    params = dict(c["utm"][channel])
    params["utm_content"] = content
    return c["app"]["url"] + "?" + urlencode(params)


def utm_content_of(text: str | None) -> str | None:
    """Find utm_content in any app link inside a text or URL."""
    if not text:
        return None
    for url in re.findall(r"https?://\S+", text):
        q = parse_qs(urlparse(url.rstrip(").,")).query)
        if q.get("utm_content"):
            return q["utm_content"][0]
    return None


def text_issues(text: str, card: bool = False) -> list[dict]:
    """Owner's banned characters and phrases (config/reels.yaml) plus the card lint list (config/card_lint.json).
    level "block" means do not post as is; "warn" means a person should look at it.
    Words in card_lint "card_only" (casual words fine in a 반말 Threads post) are checked only when card=True."""
    reels = load_settings("reels")
    lint = read_json(ROOT / "config" / "card_lint.json")
    found = []
    for ch in reels.get("banned_chars", []):
        if ch in text:
            found.append({"level": "block", "what": ch})
    for ph in reels.get("banned_phrases", []):
        if ph in text:
            found.append({"level": "block", "what": ph})
    for w in cfg().get("week_plan", {}).get("avoid_words") or []:   # owner's "not for now" words
        if w in text:
            found.append({"level": "warn", "what": w})
    skip = set() if card else set(lint.get("card_only", []))
    for level in ("block", "warn"):
        for w in lint.get(level, []):
            if w in skip:
                continue
            if w in text and not any(f["what"] == w for f in found):
                found.append({"level": level, "what": w})
    return found


def parse_db_ts(s: str | None) -> datetime | None:
    """Postgres/Supabase timestamps (e.g. 2026-11-30T21:51:22.63814+09:00 or ...Z). Python 3.10's fromisoformat
    accepts only 3 or 6 fraction digits, and Postgres drops trailing zeros, so pad the fraction to 6."""
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    m = re.match(r"^(.*T\d{2}:\d{2}:\d{2})(\.\d+)?(.*)$", s)
    if m and m.group(2):
        frac = (m.group(2)[1:] + "000000")[:6]
        s = f"{m.group(1)}.{frac}{m.group(3)}"
    return datetime.fromisoformat(s)


def parse_ts(s: str) -> datetime:
    """Meta timestamps look like 2026-12-02T12:00:05+0000."""
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")
