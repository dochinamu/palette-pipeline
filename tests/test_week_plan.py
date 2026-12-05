from datetime import date

import pytest

from pipeline import week_plan
from pipeline.week_plan import Post, Week


def post(cond, text="같은 재료로 사흘째\n둘째\n셋째\n그래서 만들었어\n너는?"):
    return Post(condition=cond, pillar="one_ingredient", first_line_pattern="x", threads_text=text, card_kicker="k", card_main="a\n*b*", card_sub="c",
                card_slides=[{"label": "l", "main": "m\n*n*", "sub": "s"}, {"label": "l2", "main": "m2", "sub": "s2"}],
                ig_caption="d", photo_dish="rice", photo_scene="table", note="")


ORDER = ["problem", "feature", "problem", "feature", "problem", "feature", "problem"]


def test_from_model_and_finish(tmp_path):
    w = Week(posts=[post(c) for c in ORDER[:-1]] + [post("problem", "오늘 진짜 맛있음!")])
    plan = week_plan.from_model(w, date(2026, 12, 2))
    out = week_plan.finish(tmp_path, plan)
    ids = [p["id"] for p in out["posts"]]
    assert ids[0] == "1202-problem" and ids[-1] == "1208-problem"
    assert out["posts"][0]["link"].endswith("utm_content=1202-problem")
    assert out["posts"][-1]["checks"]["threads_text"] == [{"level": "block", "what": "!"}]
    assert (tmp_path / "cards.json").exists() and (tmp_path / "photo_prompts.md").exists()
    assert "stir" not in (tmp_path / "photo_prompts.md").read_text() and "rice" in (tmp_path / "photo_prompts.md").read_text()


def test_wrong_condition_order_stops():
    w = Week(posts=[post("feature")] + [post(c) for c in ORDER[1:]])
    with pytest.raises(SystemExit):
        week_plan.from_model(w, date(2026, 12, 2))


def test_prompt_has_rules_but_not_reel_sections():
    p = week_plan.build_prompt(date(2026, 12, 9))
    assert "Never (owner's rules)" in p and "How reels borrow" not in p and "{" not in p.replace("{}", "")


def test_avoid_words_and_card_only_words():
    from pipeline.experiment import text_issues
    assert {"level": "warn", "what": "양배추"} in text_issues("양배추 한 통")
    assert text_issues("요리보다 힘든 건 질림") == []                 # fine in a casual Threads post
    assert {"level": "warn", "what": "질림"} in text_issues("요리보다 힘든 건 질림", card=True)


def test_prompt_carries_card_voice_and_avoid_words():
    p = week_plan.build_prompt(date(2026, 12, 9))
    assert "카드뉴스 말투" in p and "조금 다릅니다" in p and "양배추" in p


def test_pillar_rotation_balances_conditions():
    from collections import Counter
    seen = Counter()
    for w in range(6):                                   # six weeks from the rotation start
        start = date(2026, 12, 9) + __import__("datetime").timedelta(days=7 * w)
        for cond, pillar in week_plan.pillar_schedule(start):
            seen[(cond, pillar)] += 1
    pillars = {p for _, p in seen}
    assert len(pillars) == 6
    for p in pillars:                                    # every pillar shows up in both conditions
        assert seen[("problem", p)] >= 3 and seen[("feature", p)] >= 3
    assert week_plan.pillar_schedule(date(2026, 12, 2))[0][1] is None   # before the rotation: no pillar


def test_carousel_cards_per_post(tmp_path):
    w = Week(posts=[post(c) for c in ORDER])
    out = week_plan.finish(tmp_path, week_plan.from_model(w, date(2026, 12, 2)))
    p = out["posts"][0]
    assert p["carousel"] == ["1202-problem.png", "1202-problem_2.png", "1202-problem_3.png", "1202-problem_4.png"]
    import json
    cards = json.loads((tmp_path / "cards.json").read_text())["cards"]
    assert len(cards) == 28 and cards[3]["type"] == "end" and cards[3]["pages"] == 4
    saved = json.loads((tmp_path / "plan.json").read_text())
    assert saved["posts"][0]["carousel"] == p["carousel"]       # plan.json keeps the carousel list


def test_v8_fields(tmp_path):
    p = post("problem")
    p.card_photo_prompt = "raw sprouts, full frame"
    p.card_slides = [week_plan.Slide(label="둘째 끼니", main="콩나물국", sub="s", photo_dish="soup")]
    w = Week(posts=[p] + [post(c) for c in ORDER[1:]])
    out = week_plan.finish(tmp_path, week_plan.from_model(w, date(2026, 12, 2)))
    first = out["posts"][0]
    assert first["card"]["photo"] == "photos/1202-problem_cover.png"
    assert first["card_slides"][0]["photo"] == "photos/1202-problem_2.png"
    text = (tmp_path / "photo_prompts.md").read_text()
    assert "raw sprouts, full frame" in text and "## photos/1202-problem_2.png" in text
    assert "photo_dish" not in out["posts"][1]["card_slides"][0]      # text slides stay text slides


def test_meal_cards(tmp_path):
    w = Week(posts=[post(c) for c in ORDER])
    plan = week_plan.from_model(w, date(2026, 12, 2))
    plan["posts"][0]["card_slides"] = [{"label": "둘째 끼니", "main": "콩나물국", "sub": "s",
                                        "photo": "photos/1202-problem_2.png", "photo_dish": "soup"}]
    week_plan.finish(tmp_path, plan)
    import json
    cards = json.loads((tmp_path / "cards.json").read_text())["cards"]
    assert cards[1]["type"] == "meal" and cards[1]["photo"] == "photos/1202-problem_2.png" and cards[1]["pages"] == 3
    assert "## photos/1202-problem_2.png" in (tmp_path / "photo_prompts.md").read_text()
