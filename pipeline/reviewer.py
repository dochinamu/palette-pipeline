"""Reviewer (v2): per post, Threads views and app visits; then the hypothesis verdict. Writes report.md.

    python -m pipeline.reviewer runs/week-20261202

For every post in plan.json it finds the Threads post carrying that post's UTM link (posted by API or by hand),
reads its views, and counts the people who came to the app through that link (tools/app_visits.py rules).
Result number: people per 1,000 views.

The verdict uses each post's numbers frozen at its checkpoint (config/experiment.yaml hypothesis.checkpoint_hours
after publishing), so posts are compared at the same age. Checkpoints are stored once in run.json "checkpoints"
and never overwritten; visits are counted only up to the checkpoint time. Younger posts show "current" numbers
but do not enter the verdict. Each run also appends a full snapshot to run.json "review".
"""
import argparse
import statistics
from datetime import datetime, timedelta

from pipeline.config import load_settings
from pipeline.experiment import (KST, cfg, load_plan, now_iso, parse_db_ts, parse_ts, read_json, utm_content_of,
                                 week_dir, write_json)
from tools import app_visits


# ---------------------------------------------------------------------------------------------- collect
def match_threads(plan: dict, my_posts: list[dict]) -> dict:
    """utm_content -> Threads post (newest first in the API list, so keep the first match)."""
    out = {}
    for m in my_posts:
        key = utm_content_of(m.get("link_attachment_url")) or utm_content_of(m.get("text"))
        if key and key not in out:
            out[key] = m
    return out


def people_until(rows: list[dict], ex: dict, content: str, until: datetime | None, bounce_s: int) -> dict:
    users, bounced, no_time, visits = set(), 0, 0, 0
    for r in rows:
        if r.get("utm_content") != content or app_visits.is_excluded(r, ex):
            continue
        created = parse_db_ts(r["created_at"])
        if until and created > until:
            continue
        visits += 1
        users.add(r["user_id"])
        seen = r.get("last_seen_at")
        if not seen:
            no_time += 1
        elif (parse_db_ts(seen) - created).total_seconds() < bounce_s:
            bounced += 1
    return {"people": len(users), "visits": visits, "bounced": bounced, "no_time": no_time}


def per_1k(people: int, views) -> float | None:
    if not views:
        return None
    return round(people / views * 1000, 2)


def collect(week, plan, threads, rows: list[dict], now: datetime) -> dict:
    """threads: object with my_posts(limit) and media_insights(id, metrics) (tools.threads_api.Threads)."""
    e = cfg()
    hyp = e["hypothesis"]
    tcfg = load_settings("threads")["review"]
    ex = app_visits.load_exclusions()
    bounce_s = e["app"]["bounce_seconds"]
    run_path = week / "run.json"
    run = read_json(run_path) if run_path.exists() else {"run": week.name}
    checkpoints = run.setdefault("checkpoints", {})

    matched = match_threads(plan, threads.my_posts(tcfg["list_limit"])) if threads else {}
    if threads:  # link in a reply (config/threads.yaml link_position: reply): the post itself has no UTM link
        for rec in run.get("publish", []):
            if rec.get("channel") == "threads" and rec.get("status") == "published" and rec.get("media_id") \
                    and rec["post_id"] not in matched:
                matched[rec["post_id"]] = threads.media(rec["media_id"])
    posts = []
    for p in plan["posts"]:
        row = {"id": p["id"], "condition": p["condition"], "date": p["date"], "status": "not_posted"}
        m = matched.get(p["id"])
        if m:
            published = parse_ts(m["timestamp"])
            age_h = round((now - published).total_seconds() / 3600, 1)
            ins, skipped = threads.media_insights(m["id"], tcfg["media_metrics"])
            cur = people_until(rows, ex, p["id"], None, bounce_s)
            row.update(status="posted", media_id=m["id"], permalink=m.get("permalink"),
                       published_at=published.astimezone(KST).isoformat(timespec="minutes"), age_h=age_h,
                       views=ins.get("views"), replies=ins.get("replies"), likes=ins.get("likes"),
                       insights_skipped=list(skipped), **cur, per_1k=per_1k(cur["people"], ins.get("views")))
            if age_h >= hyp["checkpoint_hours"] and p["id"] not in checkpoints:
                cp_time = published + timedelta(hours=hyp["checkpoint_hours"])
                at_cp = people_until(rows, ex, p["id"], cp_time, bounce_s)
                # Threads gives lifetime views only; the first review after the checkpoint freezes them.
                checkpoints[p["id"]] = {"condition": p["condition"], "frozen_at": now.isoformat(timespec="minutes"),
                                        "views": ins.get("views"), "views_age_h": age_h, **at_cp,
                                        "per_1k": per_1k(at_cp["people"], ins.get("views"))}
            row["checkpoint"] = checkpoints.get(p["id"])
        posts.append(row)

    run["checkpoints"] = checkpoints
    write_json(run_path, run)
    return {"posts": posts, "checkpoints": checkpoints, "verdict": verdict(checkpoints, hyp),
            "baseline": {k: people_until(rows, ex, k, None, bounce_s) for k in e.get("baseline_utm_content", [])},
            "by_source": app_visits.summarize(rows, ex, bounce_s)["by_source"]}


# ---------------------------------------------------------------------------------------------- verdict
def verdict(checkpoints: dict, hyp: dict) -> dict:
    fav = hyp["favoured"]
    other = next(c for c in hyp["conditions"] if c != fav)
    vals = {c: [(pid, cp["per_1k"]) for pid, cp in sorted(checkpoints.items())
                if cp["condition"] == c and cp.get("per_1k") is not None] for c in (fav, other)}
    n = {c: len(v) for c, v in vals.items()}
    out = {"favoured": fav, "other": other, "n": n, "min_ratio": hyp["min_ratio"]}
    if min(n.values()) < hyp["min_posts_per_condition"]:
        out.update(result="not_enough", text=f"Verdict on hold: needs {hyp['min_posts_per_condition']}+ posts per condition "
                                             f"(now {fav} {n[fav]}, {other} {n[other]})")
        return out
    med = {c: statistics.median(x for _, x in v) for c, v in vals.items()}
    ratio = None if med[other] == 0 else round(med[fav] / med[other], 2)
    pairs = list(zip([x for _, x in vals[fav]], [x for _, x in vals[other]]))
    wins = sum(1 for a, b in pairs if a > b)
    ratio_ok = (ratio is None and med[fav] > 0) or (ratio is not None and ratio >= hyp["min_ratio"])
    pairs_ok = (not hyp.get("pair_majority")) or wins * 2 > len(pairs)
    supported = ratio_ok and pairs_ok
    ratio_txt = ratio if ratio is not None else ("∞" if med[fav] > 0 else "0/0")
    out.update(medians=med, ratio=ratio, pairs=len(pairs), favoured_wins=wins,
               result="supported" if supported else "not_supported",
               text=("Supported" if supported else "Not supported") +
                    f": median {fav} {med[fav]} vs {other} {med[other]} (ratio {ratio if ratio is not None else '∞'}, "
                    f"threshold {hyp['min_ratio']}), pairwise {wins}/{len(pairs)}")
    return out


# ---------------------------------------------------------------------------------------------- report
def fmt(v):
    return "-" if v is None else v


def report_md(week, plan, res: dict) -> str:
    e = cfg()
    hyp = e["hypothesis"]
    L = [f"# {week.name} review ({now_iso()})", "",
         f"Hypothesis {hyp['id']}: {hyp['statement'].strip()}", "",
         f"**Verdict: {res['verdict']['text']}**", "",
         f"Per post (verdict uses the value {hyp['checkpoint_hours']}h after posting; people = app visitors via that post's link)", "",
         "| Post | Condition | Posted | Views now | People now | Bounced | Views at checkpoint | People at checkpoint | Per 1,000 views |",
         "|---|---|---|---|---|---|---|---|---|"]
    for p in res["posts"]:
        cp = p.get("checkpoint") or {}
        if p["status"] != "posted":
            L.append(f"| {p['id']} | {p['condition']} | not yet | | | | | | |")
            continue
        L.append(f"| [{p['id']}]({p.get('permalink') or ''}) | {p['condition']} | {p['published_at'][5:16]} "
                 f"({p['age_h']}h) | {fmt(p.get('views'))} | {p['people']} | {p['bounced']} | "
                 f"{fmt(cp.get('views'))} | {fmt(cp.get('people'))} | {fmt(cp.get('per_1k'))} |")
    L += ["", "By channel (after exclusions, incl. pre-experiment visits)", "", "| Source | Visits | People |", "|---|---|---|"]
    for k, v in res["by_source"].items():
        L.append(f"| {k} | {v['visits']} | {v['people']} |")
    L += ["", "Pre-experiment baseline (not used for the verdict)", "", "| utm_content | People | Visits |", "|---|---|---|"]
    for k, v in res["baseline"].items():
        L.append(f"| {k} | {v['people']} | {v['visits']} |")
    L += ["", "How to read: with 0-3 people, look at direction only, not a single number. "
              "Bounced = left within 15 seconds (a check on whether the problem frame works only as clickbait).", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("week")
    ap.add_argument("--no-threads", action="store_true", help="skip the Threads API (app visits only)")
    args = ap.parse_args()
    week = week_dir(args.week)
    plan = load_plan(week)
    threads = None
    if not args.no_threads:
        from tools.threads_api import Threads
        threads = Threads()
    rows = app_visits.fetch_visits(app_visits.load_exclusions()["since"])
    now = datetime.now(KST)
    res = collect(week, plan, threads, rows, now)
    run = read_json(week / "run.json")
    run.setdefault("review", []).append({"at": now_iso(), "posts": res["posts"], "verdict": res["verdict"]})
    write_json(week / "run.json", run)
    md = report_md(week, plan, res)
    (week / "report.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
