"""Offline tests for products (Dochi & Co.): day plan and links, director safety, video upload, video check flow."""
import json
import os
from datetime import date
from pathlib import Path

os.environ.setdefault("X_OAUTH2_ACCESS_TOKEN", "A")
os.environ.setdefault("X_OAUTH2_REFRESH_TOKEN", "R")
os.environ.setdefault("X_CLIENT_ID", "C")
os.environ.setdefault("X_CLIENT_SECRET", "S")
os.environ.setdefault("X_DOCHI_OAUTH2_ACCESS_TOKEN", "DA")
os.environ.setdefault("X_DOCHI_OAUTH2_REFRESH_TOKEN", "DR")

from pipeline import product as prod
from pipeline.x_director import resolve
from tests.fakes import FakeSession
from tools.x_api import X
from tools.x_post import VideoCheck, compose, make_video


def test_load_and_day_plan_rotates_apps_and_languages():
    p = prod.load("dochi")
    assert prod.load("palette") is None and prod.prefix(p) == "X_DOCHI_" and prod.prefix(None) == "X_"
    plan = prod.day_plan(p, date(2026, 12, 7), 7)
    assert len({d["slug"] for d in plan[:5]}) == 5                       # five days, five different apps
    assert [d["lang"] for d in plan[:4]] in (["ko", "en", "ko", "en"], ["en", "ko", "en", "ko"])
    nxt = prod.day_plan(p, date(2026, 12, 14), 1)[0]
    assert nxt["slug"] == prod.day_plan(p, date(2026, 12, 7), 8)[7]["slug"]   # rotation carries over the week
    assert str(prod.week_dir(p, date(2026, 12, 7))).endswith("runs/dochi-week-20261207")
    link = prod.link(p, "1207-x", plan[0])
    assert link == f"https://dochi-and-co.vercel.app/{plan[0]['slug']}?utm_source=x&utm_content=d1207"
    ctx = prod.context(p, date(2026, 12, 7), 2)
    assert "write in" in ctx["days_txt"] and ctx["team"]["writers"][0]["role"] == "copywriter A"
    assert ctx["team"]["model"]                                            # defaults from config/x.yaml team


def test_compose_uses_the_products_link():
    text, body, link = compose({"id": "1207-x", "x_text": "hi", "link": "https://d.example/a?utm_content=d1207"},
                               {"link_position": "text"})
    assert text.endswith("utm_content=d1207") and link.startswith("https://d.example")


def test_resolve_drops_traces_and_offscreen():
    els = [{"i": 0, "tag": "button", "text": "좋아요 3", "x": 100, "y": 1200, "w": 80, "h": 40},
           {"i": 1, "tag": "button", "text": "Blow the candle", "x": 360, "y": 700, "w": 200, "h": 80},
           {"i": 2, "tag": "button", "text": "Send", "x": 600, "y": 100, "w": 80, "h": 40}]
    steps = [{"do": "wait", "ms": 800}, {"do": "tap", "el": 1}, {"do": "tap", "el": 0},
             {"do": "tap", "x": 600, "y": 100}, {"do": "tap", "x": 900, "y": 100}, {"do": "type", "text": "a@b.c"},
             {"do": "drag", "x": 10, "y": 10, "x2": 700, "y2": 1270}, {"do": "dance"}]
    out, dropped = resolve(steps, els, ["좋아요", "send"], (720, 1280))
    assert out == [{"do": "wait", "ms": 800}, {"do": "tap", "x": 360, "y": 700},
                   {"do": "drag", "x": 10, "y": 10, "x2": 700, "y2": 1270}]
    assert len(dropped) == 5


def test_upload_video_chunked_then_post(tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 10)
    state = {"polls": 0}

    def status(kw):
        state["polls"] += 1
        return {"data": {"processing_info": {"state": "succeeded" if state["polls"] > 1 else "in_progress",
                                             "check_after_secs": 1}}}
    s = FakeSession([("POST", "/2/media/upload/initialize", 200, {"data": {"id": "M9"}}),
                     ("POST", "/2/media/upload/M9/append", 204, {}),
                     ("POST", "/2/media/upload/M9/finalize", 200,
                      {"data": {"processing_info": {"state": "pending", "check_after_secs": 1}}}),
                     ("GET", "/2/media/upload", 200, status),
                     ("POST", "/2/tweets", 201, {"data": {"id": "T1"}})])
    x = X(session=s, prefix="X_DOCHI_")
    mid = x.upload_video(f, chunk=4, sleep=lambda s: None)
    assert mid == "M9" and x.create_post("hi", media_ids=[mid]) == "T1"
    appends = [c for c in s.calls if c[1].endswith("/append")]
    assert [c[2]["data"]["segment_index"] for c in appends] == ["0", "1", "2"]
    assert s.calls[0][2]["json"]["media_category"] == "tweet_video"
    assert s.calls[-1][2]["json"] == {"text": "hi", "media": {"media_ids": ["M9"]}}
    assert s.calls[-1][2]["headers"]["Authorization"] == "Bearer " + x._access


def test_make_video_retries_once_then_passes(tmp_path):
    p = prod.load("dochi")
    post = {"id": "1207-x", "app": p["apps"][1]["slug"], "app_url": p["apps"][1]["url"], "x_text": "t",
            "shots": {"steps": [{"do": "wait", "ms": 100}]}}
    takes = []

    def record(url, steps, out, *a):
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_bytes(b"v")
        takes.append(url)

    def frames(mp4, out, n):
        return [mp4] * n
    verdicts = iter(["retry", "pass"])
    from pipeline.x_director import ShotList, Step

    def check(cfg, prompt, images, schema):
        if schema is ShotList:   # the director answers the checker with a new plan
            assert "pages do not turn" in prompt and len(images) == 6
            return ShotList(steps=[Step(do="drag", x=600, y=640, x2=100, y2=640, ms=600)], note="swipe instead"), {}
        assert schema is VideoCheck and len(images) == 6
        return schema(verdict=next(verdicts), reasons="pages do not turn"), {}
    played = []
    mp4, results = make_video(tmp_path, post, p, record=lambda u, st, o, *a: (played.append(st), record(u, st, o)),
                              frames=frames, check_call=check)
    assert mp4.name == "1207-x_2.mp4" and [r["verdict"] for r in results] == ["retry", "pass"] and len(takes) == 2
    assert played[1] == [{"do": "drag", "x": 600, "y": 640, "x2": 100, "y2": 640, "ms": 600}]
    assert results[0]["revision"]["note"] == "swipe instead"


def test_make_video_block_stops(tmp_path):
    p = prod.load("dochi")
    post = {"id": "1207-x", "app": p["apps"][0]["slug"], "app_url": "u", "x_text": "t", "shots": {"steps": []}}
    mp4, results = make_video(tmp_path, post, p, record=lambda *a: Path(a[2]).parent.mkdir(parents=True, exist_ok=True),
                              frames=lambda m, o, n: [m] * n,
                              check_call=lambda c, pr, im, sc: (sc(verdict="block", reasons="남의 댓글"), {}))
    assert mp4 is None and len(results) == 1


def test_director_run_with_fakes(tmp_path, monkeypatch):
    import pipeline.x_director as xd
    p = prod.load("dochi")
    week = tmp_path / "w"
    week.mkdir()
    slug = p["apps"][1]["slug"]
    (week / "plan.json").write_text(json.dumps({"posts": [
        {"id": "1207-x", "app": slug, "lang": "ko", "x_text": "글"},
        {"id": "1208-x", "app": slug, "lang": "en", "x_text": "post"}]}), encoding="utf-8")
    explored = []

    def explore(url, out, viewport, settle):
        explored.append(url)
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / "screen.png").write_bytes(b"png")
        return [{"i": 0, "tag": "canvas", "text": "", "x": 360, "y": 640, "w": 720, "h": 1280},
                {"i": 1, "tag": "button", "text": "댓글", "x": 600, "y": 1240, "w": 80, "h": 40}]

    def call(cfg, prompt, images, schema):
        assert "never" in prompt.lower() and images[0].name == "screen.png"
        return schema(steps=[xd.Step(do="tap", el=0), xd.Step(do="tap", el=1), xd.Step(do="wait", ms=900)],
                      note="leaf floor"), {"input_tokens": 1}

    plan = xd.run(week, p, call, explore=explore)
    assert explored == [p["apps"][1]["url"]]                    # one look per app, reused for its second post
    s = plan["posts"][0]["shots"]
    assert s["steps"] == [{"do": "tap", "x": 360, "y": 640}, {"do": "wait", "ms": 900}] and s["dropped"]


def test_x_team_finish_adds_app_language_and_link(tmp_path, monkeypatch):
    import pipeline.x_team as xt
    import pipeline.x_week as xw
    monkeypatch.setattr(xw, "ROOT", tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "hypotheses.md").write_text("# h\n", encoding="utf-8")
    p = prod.load("dochi")
    meta = prod.day_plan(p, date(2026, 12, 7), 1)
    cand = {"cid": "a1", "day": 1, "pattern": "P", "text": "t", "fact": "f", "code_issues": [],
            "originality": {"ref": None}, "reviews": {"brand": {"score": 5, "verdict": "pass", "comment": ""}}}
    st = {"cands": [cand], "minutes": [], "usage": {}, "patterns": [], "picks": {"1": {"day": 1, "cid": "a1", "reason": "r"}}}
    week = tmp_path / "wk"
    week.mkdir()
    plan = xt.finish(week, date(2026, 12, 7), [date(2026, 12, 7)], st, {"prompts": {}, "model": "m"}, ["brand"], p, meta)
    post = plan["posts"][0]
    assert post["app"] == meta[0]["slug"] and post["lang"] == meta[0]["lang"] and post["link"].endswith("utm_content=d1207")
    assert "### Dochi X 패턴 주간 2026-12-07" in (tmp_path / "docs" / "hypotheses.md").read_text(encoding="utf-8")


def test_llm_cli_call_parses_structured_output(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from pipeline import llm
    from tools.x_post import VideoCheck
    img = tmp_path / "f.jpg"
    img.write_bytes(b"jpg")
    seen = {}

    def runner(cmd, input, capture_output, text, cwd, timeout, env):
        seen.update(cmd=cmd, prompt=input, files=sorted(p.name for p in Path(cwd).iterdir()), env=env)
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({
            "is_error": False, "subtype": "success", "structured_output": {"verdict": "pass", "reasons": "ok"},
            "usage": {"input_tokens": 10, "cache_read_input_tokens": 5, "output_tokens": 7}, "total_cost_usd": 0.01}))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-leak")
    parsed, usage = llm.cli_call({"model": "claude-opus-5-5", "effort": "medium"}, "check", VideoCheck, [img], runner=runner)
    assert parsed.verdict == "pass" and usage == {"input_tokens": 15, "output_tokens": 7,
                                                  "via": "claude_code_subscription", "est_cost_usd": 0.01}
    c = seen["cmd"]
    assert c[c.index("--model") + 1] == "opus" and "--json-schema" in c and c[c.index("--tools") + 1] == "Read"
    assert seen["files"] == ["image_1.jpg"] and "image_1.jpg" in seen["prompt"]
    assert "ANTHROPIC_API_KEY" not in seen["env"]


def test_llm_falls_back_to_api_when_cli_fails(monkeypatch):
    from pipeline import llm
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "t")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(llm.shutil, "which", lambda name: "/usr/bin/claude")
    monkeypatch.setattr(llm, "cli_call", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("limit")))
    monkeypatch.setattr(llm, "_api", lambda cfg, prompt, schema, images: ("API", {"via": "api_key"}))
    assert llm.call({"model": "m"}, "p", object) == ("API", {"via": "api_key"})
