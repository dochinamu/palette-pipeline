import json

from tools.x_status import is_up, next_post


def _week(tmp_path, publish):
    (tmp_path / "plan.json").write_text(json.dumps({"posts": [{"id": "1206-x", "date": "2026-12-06"},
                                                              {"id": "1207-x", "date": "2026-12-07"},
                                                              {"id": "1208-x", "date": "2026-12-08"}]}))
    (tmp_path / "run.json").write_text(json.dumps({"publish": publish}))
    return tmp_path


def test_deleted_post_is_not_up(tmp_path):
    w = _week(tmp_path, [
        {"channel": "x", "post_id": "1206-x", "status": "published", "tweet_id": "1", "at": "2026-12-06T01:37:00+09:00"},
        {"channel": "x", "post_id": "1207-x", "status": "published", "tweet_id": "2", "at": "2026-12-06T21:50:00+09:00"},
        {"channel": "x", "post_id": "1207-x", "status": "deleted", "tweet_id": "2"}])
    assert is_up(w, "1206-x") and not is_up(w, "1207-x")
    assert next_post(w, "2026-12-06") == "DONE"          # 1206-x went up today
    assert next_post(w, "2026-12-07") == "2026-12-07"    # the deleted one comes back first


def test_reposted_after_delete_is_up(tmp_path):
    w = _week(tmp_path, [
        {"channel": "x", "post_id": "1207-x", "status": "published", "tweet_id": "2"},
        {"channel": "x", "post_id": "1207-x", "status": "deleted", "tweet_id": "2"},
        {"channel": "x", "post_id": "1207-x", "status": "published", "tweet_id": "3"}])
    assert is_up(w, "1207-x")
