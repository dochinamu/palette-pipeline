"""Offline tests for the X promo pipeline: scout ranking, originality check, pattern rule, editor, a full x_week run
with fake model calls, and the X post link id."""
import json
import os
import shutil
from datetime import date
from types import SimpleNamespace

os.environ.setdefault("X_OAUTH2_ACCESS_TOKEN", "A")
os.environ.setdefault("X_OAUTH2_REFRESH_TOKEN", "R")
os.environ.setdefault("X_CLIENT_ID", "C")
os.environ.setdefault("X_CLIENT_SECRET", "S")

import pipeline.x_scout as xs
import pipeline.x_week as xw
from pipeline.config import ROOT
from tools.x_post import x_content

M = lambda like=0, rt=0, rep=0: {"like_count": like, "retweet_count": rt, "reply_count": rep, "quote_count": 0}


def test_select_owner_first_per_author_and_min_engagement():
    posts = [
        {"id": "1", "author_id": "a", "followers": 100, "metrics": M(50)},
        {"id": "2", "author_id": "a", "followers": 100, "metrics": M(40)},
        {"id": "3", "author_id": "a", "followers": 100, "metrics": M(30)},
        {"id": "4", "author_id": "b", "followers": 10000, "metrics": M(60)},
        {"id": "5", "author_id": "c", "followers": 0, "metrics": M(1)},              # too weak
        {"id": "6", "author_id": "d", "followers": 0, "metrics": M(0), "owner": True},  # owner's pick, kept, first
        {"id": "1", "author_id": "a", "followers": 100, "metrics": M(50)},            # duplicate
    ]
    out = xs.select(posts, top_n=10, per_author=2, min_engagement=5)
    assert [p["id"] for p in out] == ["6", "1", "2", "4"]
    assert out[1]["score"] == 0.25 and out[3]["score"] < out[2]["score"]   # big account counts less


def test_manual_refs(tmp_path):
    f = tmp_path / "manual.md"
    f.write_text("예: https://x.com/someone/status/1234567890 예시\n"
                 "https://x.com/maker/status/111 첫 줄 숫자\n"
                 "- https://twitter.com/b/status/222\n", encoding="utf-8")
    assert xs.manual_refs(f) == [("111", "첫 줄 숫자"), ("222", "")]


def test_scout_run_manual_only(tmp_path):
    fake = SimpleNamespace(lookup=lambda ids: [{"id": i, "text": "t", "author_id": i, "followers": 5, "metrics": M()}
                                               for i in ids],
                           search_recent=lambda *a, **k: (_ for _ in ()).throw(AssertionError("search is off")))
    man = tmp_path / "m.md"
    man.write_text("https://x.com/a/status/11 좋음\n", encoding="utf-8")
    cfg = {"search": False, "queries": ["q"], "per_query": 25, "max_posts": 100, "min_engagement": 5, "top_n": 30,
           "per_author": 2}
    d = xs.run(tmp_path / "wk", fake, cfg, manual_path=man)
    assert d["posts_read"] == 1 and d["posts"][0]["owner_note"] == "좋음" and "text" not in d["all"][0]
    assert json.loads((tmp_path / "wk" / "x_refs.json").read_text(encoding="utf-8"))["search"] is False


def test_originality_blocks_copies_only():
    refs = [{"id": "r1", "text": "레시피 저장만 하고 안 보는 사람 손 이 앱은 그걸 끝냅니다"}]
    ocfg = {"min_common_chars": 12, "max_jaccard3": 0.30}
    assert xw.originality("레시피 저장만 하고 안 보는 사람, 이 앱이 그걸 끝냄", refs, ocfg)["block"]
    ok = xw.originality("오늘 고른 한 끼에서 다음 끼니가 이어져요", refs, ocfg)
    assert not ok["block"] and ok["ref"] == "r1"


def test_valid_patterns_needs_three_accounts():
    refs = [{"id": "1", "author_id": "a"}, {"id": "2", "author_id": "a"}, {"id": "3", "author_id": "b"},
            {"id": "4", "author_id": "c"}]
    ps = [{"name": "p1", "refs": ["1", "2", "3"]}, {"name": "p2", "refs": ["1", "3", "4", "zz"]}]
    out = xw.valid_patterns(ps, refs, 3)
    assert [p["name"] for p in out] == ["p2"] and out[0]["authors"] == 3


def test_pick_balances_patterns_and_never_blocks():
    days = [
        [{"pattern": "A", "verdict": "pass"}, {"pattern": "B", "verdict": "pass"}],
        [{"pattern": "A", "verdict": "pass"}, {"pattern": "B", "verdict": "pass"}],
        [{"pattern": "A", "verdict": "block"}, {"pattern": "B", "verdict": "fix"}],
        [{"pattern": "A", "verdict": "block"}],
    ]
    out = xw.pick(days)
    assert [o and o["pattern"] for o in out] == ["A", "B", "B", None]


def test_x_content():
    assert x_content("1205-x") == "x1205" and x_content("1205-feature") == "x1205f"


def _parsed(model, data):
    return model.model_validate(data), {"input_tokens": 1, "output_tokens": 1}


def test_x_week_run_end_to_end(tmp_path, monkeypatch):
    for d in ("prompts", "config", "docs", "runs/x-week-20261205"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    for f in ("x_patterns_v1.md", "x_write_v1.md", "x_review_v1.md"):
        shutil.copy(ROOT / "prompts" / f, tmp_path / "prompts" / f)
    (tmp_path / "config" / "brand_rules.md").write_text(
        "# rules\n\n## What the app does\nx\n\n## Value to convey\nenjoy\n\n## Never (owner's rules)\n- no lecture\n",
        encoding="utf-8")
    (tmp_path / "config" / "x_voice.md").write_text("# X\n\n## 사람\n반말 말고 존댓말\n\n## 자동\n", encoding="utf-8")
    (tmp_path / "docs" / "hypotheses.md").write_text("# 가설\n", encoding="utf-8")
    monkeypatch.setattr(xw, "ROOT", tmp_path)
    week = tmp_path / "runs" / "x-week-20261205"
    refs = [{"id": str(i), "author_id": f"a{i}", "followers": 10, "metrics": M(9), "text": f"남의 홍보 글 {i}번 내용",
             "owner": i == 1, "owner_note": "질문으로 시작해서 좋음" if i == 1 else ""} for i in range(1, 5)]
    (week / "x_refs.json").write_text(json.dumps({"posts": refs}, ensure_ascii=False), encoding="utf-8")
    seen = {}

    def call(cfg, prompt, schema):
        seen[schema.__name__] = prompt
        if schema is xw.Patterns:
            return _parsed(schema, {"patterns": [
                {"name": "질문 첫 줄", "first_line": "q", "structure": "s", "product_mention": "m", "ending": "e",
                 "skeleton": "[q]", "why": "w", "refs": ["1", "2", "3"]},
                {"name": "한 계정뿐", "first_line": "q", "structure": "s", "product_mention": "m", "ending": "e",
                 "skeleton": "[q]", "why": "w", "refs": ["1"]}]})
        if schema is xw.Drafts:
            return _parsed(schema, {"candidates": [
                {"day": 1, "pattern": "질문 첫 줄", "text": "오늘 저녁 뭐 먹을지 고르는 게 제일 어렵지 않나요", "fact": "f"},
                {"day": 1, "pattern": "질문 첫 줄", "text": "오늘 저녁!", "fact": "f"},                 # banned "!"
                {"day": 2, "pattern": "한 계정뿐", "text": "다른 패턴 글", "fact": "f"},               # unknown pattern
                {"day": 2, "pattern": "질문 첫 줄", "text": "남의 홍보 글 1번 내용", "fact": "f"},       # copy
                {"day": 9, "pattern": "질문 첫 줄", "text": "범위 밖", "fact": "f"}]})
        return _parsed(schema, {"verdicts": [{"cid": "c1", "verdict": "pass", "issues": []}]})

    plan = xw.run(week, date(2026, 12, 5), 2, call)
    assert [p["name"] for p in plan["patterns"]] == ["질문 첫 줄"]
    assert [p["id"] for p in plan["posts"]] == ["1205-x"] and plan["skipped_days"] == ["2026-12-06"]
    verdict = {c["cid"]: c["verdict"] for c in plan["candidates"]}
    assert verdict == {"c1": "pass", "c2": "block", "c3": "block", "c4": "block"}
    assert "Review" in seen and "남의 홍보 글" in seen["Review"]          # reviewer sees the closest reference
    assert "존댓말" in seen["Drafts"] and "질문으로 시작해서 좋음" in seen["Drafts"]   # owner's notes reach the writer
    assert "## 사람\n반말 말고 존댓말" in (tmp_path / "config" / "x_voice.md").read_text(encoding="utf-8")
    assert "### X 패턴 주간 2026-12-05" in (tmp_path / "docs" / "hypotheses.md").read_text(encoding="utf-8")
    assert json.loads((week / "run.json").read_text(encoding="utf-8"))["stages"][0]["stage"] == "x_week"


def test_x_team_discussion_end_to_end(tmp_path, monkeypatch):
    import pipeline.x_team as xt
    for d in ("prompts", "config", "docs", "runs/x-week-20261205"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    for f in ("x_team_ideas_v1.md", "x_team_idea_pick_v1.md", "x_team_writer_v3.md", "x_team_review_v2.md",
              "x_team_revise_v1.md", "x_team_editor_v3.md", "x_patterns_v1.md"):
        shutil.copy(ROOT / "prompts" / f, tmp_path / "prompts" / f)
    (tmp_path / "config" / "brand_rules.md").write_text("# r\n\n## Value to convey\nenjoy\n\n## Never (owner's rules)\n- x\n",
                                                        encoding="utf-8")
    (tmp_path / "config" / "x_voice.md").write_text("# X\n\n## 사람\n\n## 자동\n", encoding="utf-8")
    (tmp_path / "docs" / "hypotheses.md").write_text("# 가설\n", encoding="utf-8")
    monkeypatch.setattr(xw, "ROOT", tmp_path)
    monkeypatch.setattr(xt, "ROOT", tmp_path)
    week = tmp_path / "runs" / "x-week-20261205"
    refs = [{"id": str(i), "author_id": f"a{i}", "followers": 10, "metrics": M(9), "text": f"남의 홍보 글 {i}번 내용"}
            for i in range(1, 5)]
    (week / "x_refs.json").write_text(json.dumps({"posts": refs}, ensure_ascii=False), encoding="utf-8")
    (week / "patterns.json").write_text(json.dumps({"patterns": [
        {"name": "P", "first_line": "q", "structure": "s", "product_mention": "m", "ending": "e", "skeleton": "[q]",
         "why": "w", "refs": ["1", "2", "3"], "authors": 3}]}, ensure_ascii=False), encoding="utf-8")
    calls = []

    def call(cfg, prompt, schema):
        calls.append(schema.__name__)
        if schema is xt.Ideas:
            return _parsed(schema, {"ideas": [{"day": d, "scene": f"장면 {d}-{k}", "first_line": f"첫 줄 {d}-{k}",
                                               "app_role": ""} for d in (1, 2) for k in range(4)]})
        if schema is xt.IdeaPicks:
            return _parsed(schema, {"days": [{"day": 1, "idx": [1, 2], "why": "찔림"}]})   # day 2 left out
        if schema is xw.Drafts:
            assert "장면 1-1" in prompt and "장면 2-0" in prompt            # chosen ideas, and day 2's fallback
            w = "A" if "카피라이터 A" in prompt else "B"
            return _parsed(schema, {"candidates": [
                {"day": 1, "pattern": "P", "text": f"{w} 첫날 글", "fact": "f"},
                {"day": 2, "pattern": "P", "text": f"{w} 둘째날 글", "fact": "f"}]})
        if schema is xt.PanelReview:
            second = "round 2" in prompt
            brand = "브랜드 담당" in prompt
            items = []
            for cid in ("a1", "a2", "b1", "b2"):
                if cid not in prompt:
                    continue
                v = "block" if (brand and cid == "a1") else "pass"     # brand keeps blocking a1 in both rounds
                items.append({"cid": cid, "score": 5 if cid == "b1" else 3, "verdict": v, "comment": "c",
                              "suggestion": ""})
            return _parsed(schema, {"items": items})
        if schema is xt.Revisions:
            if "a1" in prompt:
                return _parsed(schema, {"items": [
                    {"cid": "a1", "action": "keep", "text": "", "fact": "", "reply": "의도한 표현이라 유지"},
                    {"cid": "a2", "action": "withdraw", "text": "", "fact": "", "reply": "철회"}]})
            return _parsed(schema, {"items": [
                {"cid": "b1", "action": "revise", "text": "B 첫날 글 고침", "fact": "f2", "reply": "첫 줄을 바꿈"},
                {"cid": "b2", "action": "revise", "text": "B 둘째날!", "fact": "f", "reply": "느낌표 추가"}]})
        # editor picks the blocked a1 for day 1 (code must refuse) and nothing for day 2
        return _parsed(schema, {"picks": [{"day": 1, "cid": "a1", "reason": "a1이 좋음"},
                                          {"day": 2, "cid": "", "reason": "좋은 후보 없음"}]})

    plan, steps = None, 0
    while plan is None:   # one stage per command, as pipeline.x_team --step does
        plan = xt.run(week, date(2026, 12, 5), 2, call, max_stages=1)
        steps += 1
    assert steps == 8     # ideas, write, panel1, revise, panel2, revise2, panel3, editor (patterns.json existed)
    assert calls.count("Drafts") == 2 and calls.count("PanelReview") == 8 and calls.count("Revisions") == 2
    assert [(p["id"], p["chosen_from"], p["x_text"]) for p in plan["posts"]] == [("1205-x", "b1", "B 첫날 글 고침")]
    assert "대신함" in plan["posts"][0]["editor_reason"] and plan["skipped_days"] == ["2026-12-06"]
    b2 = next(c for c in plan["candidates"] if c["cid"] == "b2")
    assert b2["code_issues"] and b2["history"][0]["text"] == "B 둘째날 글"        # revision broke a rule -> blocked
    m = (week / "meeting.md").read_text(encoding="utf-8")
    assert "[채택] 첫 줄 1-1" in m and "고른 이유: 찔림" in m
    assert "의도한 표현이라 유지" in m and "철회" in m and "패널 2차 평가" in m and "편집장 결정" in m
