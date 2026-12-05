import os

os.environ.setdefault("THREADS_TOKEN", "TESTTOKEN123")
os.environ.setdefault("THREADS_USER_ID", "1234567")

import pytest

from tests.fakes import FakeSession
from tools.threads_api import Threads, ThreadsError


def test_create_and_publish_text():
    s = FakeSession([("POST", "/1234567/threads_publish", 200, {"id": "M1"}),
                     ("POST", "/1234567/threads", 200, {"id": "C1"})])
    th = Threads(session=s)
    assert th.create_text("hello", link_attachment="https://x.test/?utm_content=1202-problem") == "C1"
    assert th.publish("C1") == "M1"
    data = s.calls[0][2]["data"]
    assert data["media_type"] == "TEXT" and data["link_attachment"].endswith("1202-problem")
    assert s.calls[0][1].startswith("https://graph.threads.net/v1.0/")


def test_create_text_topic_tag():
    s = FakeSession([("POST", "/1234567/threads", 200, {"id": "C2"})])
    th = Threads(session=s)
    assert th.create_text("hello", topic_tag="집밥") == "C2"
    assert s.calls[0][2]["data"]["topic_tag"] == "집밥"
    th.create_text("hello")
    assert "topic_tag" not in s.calls[1][2]["data"]


def test_error_masks_token():
    s = FakeSession([("GET", "/me", 400, {"error": {"message": "bad token TESTTOKEN123", "code": 190}})])
    with pytest.raises(ThreadsError) as e:
        Threads(session=s).me()
    assert "TESTTOKEN123" not in str(e.value) and "<token>" in str(e.value)
    assert "graph.threads.net" not in str(e.value)


def test_media_insights_retries_bad_metric_alone():
    def body(kw):
        m = kw["params"]["metric"]
        if "shares" in m.split(","):
            return {"error": {"message": "metric not supported", "code": 100}}
        return {"data": [{"name": x, "values": [{"value": 7}]} for x in m.split(",")]}
    s = FakeSession([("GET", "/M1/insights", 200, body)])
    got, skipped = Threads(session=s).media_insights("M1", ["views", "replies", "shares"])
    assert got == {"views": 7, "replies": 7} and "shares" in skipped


def test_setup_writes_env_without_leaking(tmp_path, monkeypatch):
    from tools import threads_api
    monkeypatch.setattr(threads_api, "ROOT", tmp_path)
    (tmp_path / ".env").write_text("IG_TOKEN=keep\nTHREADS_TOKEN=\n")
    monkeypatch.setenv("THREADS_APP_SECRET", "APPSECRET")
    s = FakeSession([("GET", "/access_token", 200, {"access_token": "LONGTOKEN", "expires_in": 5183944}),
                     ("GET", "/v1.0/me", 200, {"id": "998877", "username": "palettekitch.en"})])
    out = threads_api.setup(session=s, short_token="SHORT")
    env = (tmp_path / ".env").read_text()
    assert "THREADS_TOKEN=LONGTOKEN" in env and "THREADS_USER_ID=998877" in env and "IG_TOKEN=keep" in env
    assert out == {"username": "palettekitch.en", "days": 59}
    assert s.calls[0][2]["params"]["grant_type"] == "th_exchange_token"


def test_setup_keeps_token_that_is_already_long(tmp_path, monkeypatch):
    from tools import threads_api
    monkeypatch.setattr(threads_api, "ROOT", tmp_path)
    monkeypatch.setenv("THREADS_APP_SECRET", "APPSECRET")
    s = FakeSession([("GET", "/access_token", 400, {"error": {"message": "token already long-lived"}}),
                     ("GET", "/v1.0/me", 200, {"id": "42", "username": "superdochi"})])
    out = threads_api.setup(session=s, short_token="ALREADYLONG")
    assert "THREADS_TOKEN=ALREADYLONG" in (tmp_path / ".env").read_text() and out["days"] == 0
