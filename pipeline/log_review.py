"""Record human review time for a run stage in run.json (approvals, checks, edits done by a person).

    python -m pipeline.log_review --run runs/<run> --stage script_approval --start 11:40 --end 11:55 --note "approved as written"
    python -m pipeline.log_review --run runs/<run> --stage clip_check --minutes 12
    python -m pipeline.log_review --run runs/<run> --stage shots_review --start 2026-11-29T19:30 --end 2026-11-29T20:05

Times are KST. HH:MM means today. Adds a stage record with by=human, started_at, ended_at, human_review_min.
"""
import argparse
from datetime import datetime, timedelta

from pipeline.collector import KST
from pipeline.reels_common import run_dir


def parse(t: str) -> datetime:
    if "T" in t or "-" in t:
        d = datetime.fromisoformat(t)
        return d if d.tzinfo else d.replace(tzinfo=KST)
    h, m = map(int, t.split(":"))
    return datetime.now(KST).replace(hour=h, minute=m, second=0, microsecond=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--stage", required=True, help="e.g. script_approval, clone_brief_approval, shots_review")
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.start and a.end:
        start, end = parse(a.start), parse(a.end)
    elif a.minutes is not None:
        end = parse(a.end) if a.end else datetime.now(KST)
        start = end - timedelta(minutes=a.minutes)
    else:
        raise SystemExit("--start and --end, or --minutes")
    if end < start:
        raise SystemExit("end is before start")
    mins = round((end - start).total_seconds() / 60, 1)
    run = run_dir(a.run)
    import pipeline.reels_common as rc
    log = rc.read_json(run / "run.json")
    log["stages"].append({"stage": a.stage, "by": "human", "at": rc._iso(end), "started_at": rc._iso(start),
                          "ended_at": rc._iso(end), "duration_s": mins * 60, "human_review_min": mins,
                          **({"note": a.note} if a.note else {})})
    rc.write_json(run / "run.json", log)
    print(f"{a.stage}: 사람 {mins}분 기록")


if __name__ == "__main__":
    main()
