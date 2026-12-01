import json
import os
from pathlib import Path

os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "SERVICEKEY")

from tests.fakes import FakeSession
from tools import app_visits

ROWS = json.loads((Path(__file__).parent / "data" / "visits_20261202.json").read_text())


def test_summary_matches_sql_on_live_rows():
    # Expected numbers came from the same filter run as SQL on the live table (2026-12-02 02:00 KST)
    out = app_visits.summarize(ROWS, app_visits.load_exclusions(), 15)
    got = {k: (v["visits"], v["people"], v["bounced"], v["no_time"]) for k, v in out["by_content"].items()}
    assert got == {"(none)": (1, 1, 0, 1), "evt_free": (1, 1, 1, 0), "link_in_bio": (2, 2, 0, 2)}
    assert out["excluded"] == {"owner": 3, "bot_referrer": 3}
    assert out["by_source"]["ig"]["people"] == 2


def test_fetch_pages_and_hides_key():
    pages = [ROWS * 100, ROWS[:3]]   # 1000 rows, then 3
    def body(kw):
        return pages.pop(0)
    s = FakeSession([("GET", "/rest/v1/visits", 200, body)])
    rows = app_visits.fetch_visits("2026-11-30T09:00:00Z", session=s)
    assert len(rows) == 1003
    assert s.calls[1][2]["headers"]["Range"] == "1000-1999"
    s2 = FakeSession([("GET", "/rest/v1/visits", 401, {"message": "bad SERVICEKEY"})])
    try:
        app_visits.fetch_visits("x", session=s2)
    except SystemExit as e:
        assert "SERVICEKEY" not in str(e)


def test_parse_db_ts_handles_short_fractions():
    from pipeline.experiment import parse_db_ts
    a = parse_db_ts("2026-11-30T21:51:22.63814+09:00")
    b = parse_db_ts("2026-11-30T12:51:22.638140Z")
    assert a == b and parse_db_ts(None) is None and parse_db_ts("2026-12-01T20:12:28+09:00").second == 28
