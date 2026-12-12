from pipeline import trends


VIDEOS = [
    {"id": "v1", "channel_id": "c1", "views": 100000, "title": "알배추 쌈"},
    {"id": "v2", "channel_id": "c2", "views": 50000, "title": "알배추 찜"},
    {"id": "v3", "channel_id": "c3", "views": 20000, "title": "알배추 국"},
    {"id": "v4", "channel_id": "c3", "views": 90000, "title": "두부 스테이크"},
    {"id": "v5", "channel_id": "c3", "views": 90000, "title": "두부 조림"},
]
EXTRACTED = {"v1": ["알배추"], "v2": ["알배추"], "v3": ["알배추", "알배추"], "v4": ["두부"], "v5": ["두부"]}


def test_trend_needs_several_channels():
    rows = trends.aggregate(VIDEOS, EXTRACTED, min_channels=3, top=10)
    assert rows == [{"name": "알배추", "channels": 3, "videos": 3, "views": 170000}]   # 두부: one channel only


def test_prompt_lists_titles_and_md_has_names_only():
    p = trends.build_prompt(VIDEOS)
    assert "v1\t알배추 쌈" in p
    md = trends.to_md(trends.aggregate(VIDEOS, EXTRACTED, 3, 10), {"published_within_days": 7, "min_channels": 3}, 5)
    assert "알배추: 채널 3곳" in md and "쌈" not in md


def test_run_writes_json(tmp_path):
    out = trends.run(tmp_path, videos=VIDEOS, extracted=EXTRACTED, units=800)
    assert out["trends"][0]["name"] == "알배추" and (tmp_path / "trends.json").exists()
