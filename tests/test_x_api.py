import os

os.environ.setdefault("X_OAUTH2_ACCESS_TOKEN", "OLDACCESS")
os.environ.setdefault("X_OAUTH2_REFRESH_TOKEN", "OLDREFRESH")
os.environ.setdefault("X_CLIENT_ID", "CID")
os.environ.setdefault("X_CLIENT_SECRET", "CSECRET")

import pytest

import tools.x_api as xa
from tests.fakes import FakeSession
from tools.x_api import X, XError, weighted_length
from tools.x_post import check, compose


def test_weighted_length_korean_and_url():
    assert weighted_length("abc") == 3
    assert weighted_length("두부") == 4
    assert weighted_length("두부\n\nhttps://palette-kitchen-app.vercel.app/?utm_source=x&utm_content=1209-problem") == 4 + 2 + 23


def test_create_post_sends_json_text():
    s = FakeSession([("POST", "/2/tweets", 201, {"data": {"id": "T1", "text": "hi"}})])
    assert X(session=s).create_post("hi") == "T1"
    method, url, kw = s.calls[0]
    assert url == "https://api.x.com/2/tweets" and kw["json"] == {"text": "hi"}
    assert kw["headers"]["Authorization"].startswith("Bearer ")


def test_expired_token_refreshes_once_and_saves_both(monkeypatch):
    saved = {}
    monkeypatch.setattr(xa, "set_env", lambda k, v: saved.__setitem__(k, v))
    state = {"n": 0}

    def me(kw):
        state["n"] += 1
        return {"data": {"username": "palettekitchen_"}} if kw["headers"]["Authorization"] == "Bearer NEWACCESS" \
            else {"title": "Unauthorized"}

    class S(FakeSession):
        def request(self, method, url, **kw):
            self.calls.append((method, url, kw))
            if url.endswith("/2/oauth2/token"):
                return xa_resp(200, {"access_token": "NEWACCESS", "refresh_token": "NEWREFRESH"})
            body = me(kw)
            return xa_resp(200 if "data" in body else 401, body)

    from tests.fakes import FakeResp as xa_resp
    x = X(session=S([]))
    assert x.me()["username"] == "palettekitchen_"
    assert saved == {"X_OAUTH2_ACCESS_TOKEN": "NEWACCESS", "X_OAUTH2_REFRESH_TOKEN": "NEWREFRESH"}
    token_call = [c for c in x.http.calls if c[1].endswith("/oauth2/token")][0]
    assert token_call[2]["data"]["grant_type"] == "refresh_token" and token_call[2]["auth"] == (x._client_id, x._client_secret)   # real .env values win over setdefault


def test_error_masks_secrets():
    s = FakeSession([("POST", "/2/tweets", 403, lambda kw: {"detail": "bad token " + x._access})])
    x = X(session=s)   # (an earlier test may have refreshed the env token, so read it from the client)
    with pytest.raises(XError) as e:
        x.create_post("hi")
    assert x._access not in str(e.value) and "<secret>" in str(e.value) and "403" in str(e.value)


def test_compose_and_check_blocks_long_and_banned():
    cfg = {"link_position": "text", "max_weighted": 280, "url_weight": 23}
    post = {"id": "1209-problem", "threads_text": "가" * 200}
    text, body, link = compose(post, cfg)
    assert text.endswith(link) and link.endswith("?utm_source=x&utm_content=x1209p")
    issues, n = check(post, text, body, cfg)
    assert n > 280 and any(i["level"] == "block" for i in issues)
    post = {"id": "1209-problem", "threads_text": "긴 글", "x_text": "오늘 저녁!"}
    text, body, _ = compose(post, cfg)
    issues, _ = check(post, text, body, cfg)
    assert body == "오늘 저녁!" and any(i["what"] == "!" and i["level"] == "block" for i in issues)


def test_prefix_picks_the_account(monkeypatch):
    monkeypatch.setenv("X_DOCHI_OAUTH2_ACCESS_TOKEN", "DA")
    monkeypatch.setenv("X_DOCHI_OAUTH2_REFRESH_TOKEN", "DR")
    x = X(session=FakeSession([]), prefix="X_DOCHI_")
    assert (x._access, x._refresh, x.k_refresh) == ("DA", "DR", "X_DOCHI_OAUTH2_REFRESH_TOKEN")


def test_pkce_and_authorize_url():
    import hashlib, base64
    from urllib.parse import parse_qs, urlparse
    from tools.x_auth import authorize_url, pkce_pair
    v, c = pkce_pair()
    assert c == base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    q = parse_qs(urlparse(authorize_url("CID", "http://127.0.0.1:8000/callback", ["tweet.read", "media.write"], "S", c)).query)
    assert q["scope"] == ["tweet.read media.write"] and q["code_challenge_method"] == ["S256"] and q["state"] == ["S"]
