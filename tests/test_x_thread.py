"""Thread posts (owner 2026-12-07: a two-part diary, video on the last part)."""
from tools import x_post as xp
from tools.x_api import X, weighted_length

CFG = {"link_position": "text", "url_weight": 23, "max_weighted": 280}
POST = {"id": "1209-x", "link": "https://dochi-and-co.vercel.app/solomon?utm_source=x&utm_content=d1209",
        "x_thread": ["첫 번째 글", "두 번째 글"]}


def test_parts_put_the_link_on_the_last_part_only():
    ps = xp.parts(POST, CFG)
    assert ps[0] == "첫 번째 글"
    assert ps[1].startswith("두 번째 글\n\n") and ps[1].endswith("utm_content=d1209")
    text, body, link = xp.compose(POST, CFG)
    assert "첫 번째 글" in text and "두 번째 글" in body and link == POST["link"]


def test_each_part_has_its_own_limit():
    long = {**POST, "x_thread": ["가" * 130, "나" * 100]}
    issues, n = xp.check(long, *xp.compose(long, CFG)[:2], CFG)
    assert n == 260 and not any(i["level"] == "block" for i in issues)
    too = {**POST, "x_thread": ["가" * 141, "나"]}
    issues, _ = xp.check(too, *xp.compose(too, CFG)[:2], CFG)
    assert any("too long" in i["what"] for i in issues)


def test_reply_goes_into_the_request(monkeypatch):
    sent = []
    x = X.__new__(X)
    monkeypatch.setattr(x, "_call", lambda m, what, path, **kw: sent.append(kw["json"]) or {"data": {"id": "9"}},
                        raising=False)
    x.create_post("둘째", media_ids=["m1"], reply_to="8")
    assert sent[0] == {"text": "둘째", "media": {"media_ids": ["m1"]}, "reply": {"in_reply_to_tweet_id": "8"}}
    assert weighted_length("가나") == 4


def test_owner_text_skips_style_rules_but_not_length():
    mine = {**POST, "owner_text": True, "x_thread": ["“언니! 포폴 정리는 어떻게 했어?”", "그래서 만들었어요"]}
    assert xp.check(mine, *xp.compose(mine, CFG)[:2], CFG)[0] == []
    drafted = {**mine, "owner_text": False}
    assert any(i["what"] == "!" for i in xp.check(drafted, *xp.compose(drafted, CFG)[:2], CFG)[0])
