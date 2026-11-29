"""Fetch views, reach, saves, shares and profile visits for every post in run.json "publish"; append to "review".

    python -m tools.review runs/<run>              # snapshot now (label "manual")
    python -m tools.review runs/<run> --due        # only checkpoints that are due and not yet recorded (24h, 7d)
    python -m tools.review runs/<run> --label 7d   # force a label

Metrics per media type come from config/instagram.yaml. Metrics Meta does not offer for that type are skipped and
listed under "skipped"; a metric that errors is retried alone so one bad metric does not lose the rest.
Needs the instagram_business_manage_insights permission. Meta can lag up to 48 h.
"""
import argparse
import json
from datetime import datetime, timedelta

from pipeline.collector import KST
from pipeline.reels_common import read_json, run_dir, write_json
from tools.ig_api import IG
from tools.ig_token import auto_refresh

ALL = ["views", "reach", "saved", "shares", "profile_visits"]


def parse_ts(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")


def fetch(ig: IG, mid: str, metrics: list[str]) -> tuple[dict, dict]:
    def one_call(ms):
        d = ig.get(f"insights {mid}", f"{mid}/insights", metric=",".join(ms), period="lifetime")
        return {row["name"]: (row.get("values") or [{}])[0].get("value", row.get("total_value", {}).get("value"))
                for row in d.get("data", [])}
    try:
        return one_call(metrics), {}
    except SystemExit:
        vals, errs = {}, {}
        for m in metrics:
            try:
                vals.update(one_call([m]))
            except SystemExit as e:
                errs[m] = str(e)
        return vals, errs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run")
    ap.add_argument("--due", action="store_true")
    ap.add_argument("--label")
    args = ap.parse_args()

    run = run_dir(args.run)
    log = read_json(run / "run.json")
    posts = [p for p in log.get("publish", []) if p.get("status") == "published" and p.get("media_id")]
    if not posts:
        print("run.json에 게시된 항목이 없어요.")
        return
    auto_refresh()  # refresh the token first if it is close to expiry
    ig = IG()
    cfg = ig.cfg["review"]
    now = datetime.now(KST)
    done = {(r["media_id"], r["label"]) for r in log.get("review", [])}

    new = []
    for p in posts:
        mid, pub = p["media_id"], parse_ts(p["published_at"])
        age_h = (now - pub).total_seconds() / 3600
        if args.due:
            labels = [lab for lab, h in cfg["checkpoints_hours"].items() if age_h >= h and (mid, lab) not in done]
            nxt = [f"{lab} at {(pub + timedelta(hours=h)).astimezone(KST):%m-%d %H:%M}"
                   for lab, h in cfg["checkpoints_hours"].items() if age_h < h]
            if not labels:
                print(f"{mid}: due 없음 (다음: {', '.join(nxt) or '모두 기록됨'})")
                continue
            label = labels[-1]  # if 24h was missed and 7d is due, record 7d (one snapshot is the same data)
        else:
            label = args.label or "manual"
        mtype = p.get("media_product_type") == "REELS" and "REELS" or p.get("media_type") or "FEED"
        metrics = cfg["metrics"].get(mtype, cfg["metrics"]["FEED"])
        vals, errs = fetch(ig, mid, metrics)
        rec = {"media_id": mid, "label": label, "at": now.isoformat(timespec="seconds"),
               "age_hours": round(age_h, 1), "media_type": mtype, "metrics": vals,
               "skipped": [m for m in ALL if m not in metrics]}
        if errs:
            rec["errors"] = errs
        new.append(rec)
        print(json.dumps(rec, ensure_ascii=False))

    if new:
        log = read_json(run / "run.json")  # re-read: keep anything written meanwhile
        log.setdefault("review", []).extend(new)
        write_json(run / "run.json", log)
        print(f"run.json review에 {len(new)}건 기록")


if __name__ == "__main__":
    main()
