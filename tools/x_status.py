"""Which X posts of a week are up right now, from its run.json (a "deleted" entry cancels the published one).

    python -m tools.x_status runs/dochi-week-20261206 --is-up 1207-x      # exit 0 if 1207-x is up
    python -m tools.x_status runs/dochi-week-20261206 --next              # DONE (one went up today, KST) / NONE / date
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

KST = datetime.timezone(datetime.timedelta(hours=9))


def live(run: dict) -> list[dict]:
    pub = [e for e in run.get("publish", []) if e.get("channel") == "x"]
    gone = {e.get("tweet_id") for e in pub if e.get("status") == "deleted"}
    return [e for e in pub if e.get("status") == "published" and e.get("tweet_id") not in gone]


def _read(week: Path, name: str) -> dict:
    try:
        return json.loads((week / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def is_up(week: Path, post_id: str) -> bool:
    return any(e.get("post_id") == post_id for e in live(_read(week, "run.json")))


def next_post(week: Path, today: str | None = None) -> str:
    """Date of the first post in plan order that is not up; DONE if one went up today (KST); NONE if all are up."""
    today = today or datetime.datetime.now(KST).date().isoformat()
    up = live(_read(week, "run.json"))
    if any(str(e.get("at", "")).startswith(today) for e in up):
        return "DONE"
    done = {e.get("post_id") for e in up}
    rest = [p for p in _read(week, "plan.json").get("posts", []) if p["id"] not in done]
    return rest[0]["date"] if rest else "NONE"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("week")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--is-up", metavar="POST_ID")
    g.add_argument("--next", action="store_true")
    a = ap.parse_args()
    if a.is_up:
        sys.exit(0 if is_up(Path(a.week), a.is_up) else 1)
    print(next_post(Path(a.week)))


if __name__ == "__main__":
    main()
