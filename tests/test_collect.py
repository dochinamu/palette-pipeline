import json
import shutil
from pathlib import Path

from pipeline import collect, week_plan
from pipeline.experiment import utm_link

OWNER = "8beb0cbc-873b-4fbf-8828-92e9a80c4c71"
ROOT = Path(__file__).resolve().parent.parent


class FakeThreads:
    cfg = {"review": {"list_limit": 50}}

    def me(self):
        return {"username": "superdochi"}

    def my_posts(self, limit):
        return [{"id": "M1", "text": "글\n" + utm_link("1202-problem")},
                {"id": "M2", "text": "다른 사이드 프로젝트 글"}]

    def replies(self, mid):
        return [{"text": "콩나물로 국밥도 돼요", "username": "someone"},
                {"text": "고마워요", "username": "superdochi"},
                {"text": "숨긴 댓글", "username": "x", "hide_status": "HIDDEN"}]


def week(tmp_path):
    shutil.copy(ROOT / "runs" / "week-20261202" / "plan.json", tmp_path / "plan.json")
    (tmp_path / "run.json").write_text(json.dumps({"checkpoints": {"1202-problem": {
        "condition": "problem", "views": 800, "people": 2, "per_1k": 2.5}}}))
    return tmp_path


TRENDS = {"videos": [1, 2, 3], "trends": [{"name": "알배추", "channels": 3, "videos": 3, "views": 170000}]}

EVENTS = [
    {"user_id": "u1", "name": "start", "props": {"kind": "menu", "text": "계란볶음밥"}},
    {"user_id": "u2", "name": "start", "props": {"kind": "menu", "text": "계란볶음밥"}},
    {"user_id": "u2", "name": "start", "props": {"kind": "link", "text": "https://youtu.be/x"}},
    {"user_id": "u3", "name": "next_meal_pick", "props": {"menu": "두부조림"}},
    {"user_id": OWNER, "name": "start", "props": {"kind": "menu", "text": "내가 테스트한 메뉴"}},
]


def test_collect_writes_material_without_usernames(tmp_path, monkeypatch):
    from pipeline import experiment
    real = experiment.cfg
    monkeypatch.setattr(collect, "cfg", lambda: {**real(), "collect": {"replies": True}})
    w = week(tmp_path)
    res = collect.collect(w, threads=FakeThreads(), events=EVENTS, trends=TRENDS)
    assert res["menus"]["typed"] == [{"menu": "계란볶음밥", "count": 2}]
    assert res["menus"]["picked"] == [{"menu": "두부조림", "count": 1}] and res["menus"]["people"] == 3
    assert res["replies"]["replies"] == {"1202-problem": ["콩나물로 국밥도 돼요"]}
    md = (w / "collect.md").read_text()
    assert "someone" not in md and "내가 테스트한" not in md and "youtu.be" not in md
    assert "1,000회당 2.5" in md


def test_week_plan_from_uses_collect_md(tmp_path):
    w = week(tmp_path)
    collect.collect(w, threads=None, events=EVENTS, trends=TRENDS)
    from datetime import date
    p = week_plan.build_prompt(date(2026, 12, 9), w)
    assert "계란볶음밥(2)" in p and "Never quote" in p and "알배추: 채널 3곳" in p


def test_replies_off_by_default(tmp_path):
    w = week(tmp_path)
    res = collect.collect(w, threads=FakeThreads(), events=EVENTS, trends=TRENDS)
    assert "replies" not in res and res["trends"][0]["name"] == "알배추" and "끔" in res["replies_error"]
