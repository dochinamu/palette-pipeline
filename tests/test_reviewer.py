import json
from datetime import datetime, timedelta

from pipeline import reviewer
from pipeline.experiment import KST, utm_link

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=KST)


class FakeThreads:
    def __init__(self, posts, views):
        self.posts, self.views = posts, views

    def my_posts(self, limit):
        return self.posts

    def media_insights(self, mid, metrics):
        return {"views": self.views[mid], "replies": 0, "likes": 1}, {}


def make_week(tmp_path, days, people_by_post, views_by_post, manual=()):
    plan = {"week": "2026-12-02", "hypothesis": "h1", "posts": []}
    posts, rows = [], []
    for i, (d, cond) in enumerate(days):
        pid = f"{d:%m%d}-{cond}"
        plan["posts"].append({"id": pid, "date": d.isoformat(), "condition": cond,
                              "threads_text": "t", "link": utm_link(pid)})
        published = datetime(d.year, d.month, d.day, 21, 0, tzinfo=KST)
        if pid in views_by_post:
            link = utm_link(pid)
            post = {"id": f"M{i}", "timestamp": published.astimezone().strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "permalink": f"https://threads.test/{i}"}
            if pid in manual:
                post["text"] = f"글 본문\n{link}"
            else:
                post["link_attachment_url"] = link
            posts.append(post)
        for j in range(people_by_post.get(pid, 0)):
            t = published + timedelta(hours=1)
            rows.append({"user_id": f"u-{pid}-{j}", "utm_content": pid, "utm_source": "threads",
                         "referrer": "https://l.threads.com/", "created_at": t.isoformat(),
                         "last_seen_at": (t + timedelta(seconds=40)).isoformat()})
        # a late visit after the 48 h checkpoint must not count in the frozen value
        rows.append({"user_id": f"late-{pid}", "utm_content": pid, "utm_source": "threads", "referrer": None,
                     "created_at": (published + timedelta(hours=60)).isoformat(), "last_seen_at": None})
        # a bot visit must never count
        rows.append({"user_id": f"bot-{pid}", "utm_content": pid, "utm_source": "threads",
                     "referrer": "http://m.facebook.com", "created_at": published.isoformat(), "last_seen_at": None})
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    views = {p["id"]: views_by_post[pid] for p, pid in
             zip(posts, [k for k in [f"{d:%m%d}-{c}" for d, c in days] if k in views_by_post])}
    return plan, FakeThreads(posts, views), rows


def test_supported_when_problem_posts_bring_more_people(tmp_path):
    from datetime import date
    days = [(date(2026, 12, 2), "problem"), (date(2026, 12, 3), "feature"), (date(2026, 12, 4), "problem"),
            (date(2026, 12, 5), "feature"), (date(2026, 12, 6), "problem"), (date(2026, 12, 7), "feature")]
    ids = [f"{d:%m%d}-{c}" for d, c in days]
    people = dict(zip(ids, [6, 2, 5, 2, 4, 3]))
    views = dict(zip(ids, [1000] * 6))
    plan, th, rows = make_week(tmp_path, days, people, views, manual={"1204-problem"})
    res = reviewer.collect(tmp_path, plan, th, rows, NOW + timedelta(days=1))  # 12-07 post needs 48 h
    v = res["verdict"]
    assert v["result"] == "supported", v
    assert v["medians"] == {"problem": 5.0, "feature": 2.0} and v["favoured_wins"] == 3
    cp = res["checkpoints"]["1202-problem"]
    assert cp["people"] == 6     # late visit (60 h) and bot excluded
    assert all(p["status"] == "posted" for p in res["posts"])
    md = reviewer.report_md(tmp_path, plan, res)
    assert "Supported" in md and "1202-problem" in md


def test_checkpoints_frozen_and_young_posts_left_out(tmp_path):
    from datetime import date
    days = [(date(2026, 12, 8), "problem"), (date(2026, 12, 2), "feature")]
    ids = [f"{d:%m%d}-{c}" for d, c in days]
    plan, th, rows = make_week(tmp_path, days, dict(zip(ids, [3, 1])), dict(zip(ids, [500, 500])))
    res = reviewer.collect(tmp_path, plan, th, rows, NOW)
    assert "1208-problem" not in res["checkpoints"]          # only 15 h old
    assert res["verdict"]["result"] == "not_enough"
    first = res["checkpoints"]["1202-feature"]["frozen_at"]
    th.views[next(iter(th.views))] = 99999                     # views change later
    res2 = reviewer.collect(tmp_path, plan, th, rows, NOW + timedelta(days=1))
    assert res2["checkpoints"]["1202-feature"]["frozen_at"] == first   # never overwritten


def test_not_supported_when_pairs_disagree():
    hyp = {"favoured": "problem", "conditions": ["problem", "feature"], "min_ratio": 1.5,
           "pair_majority": True, "min_posts_per_condition": 3}
    cps = {"1202-problem": {"condition": "problem", "per_1k": 10}, "1203-feature": {"condition": "feature", "per_1k": 1},
           "1204-problem": {"condition": "problem", "per_1k": 1}, "1205-feature": {"condition": "feature", "per_1k": 2},
           "1206-problem": {"condition": "problem", "per_1k": 1}, "1207-feature": {"condition": "feature", "per_1k": 3}}
    v = reviewer.verdict(cps, hyp)
    assert v["result"] == "not_supported" and v["favoured_wins"] == 1
