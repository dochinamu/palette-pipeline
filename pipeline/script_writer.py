"""Stage 4: write the scene-by-scene reel script from the borrowed format and the app's real results.

Reads   runs/<run>/format.json, runs/<run>/app.json (optional; placeholders are used if missing)
Writes  runs/<run>/script.json, runs/<run>/script.md (for human approval), appends to run.json

The script is linted in code after Claude's own self-check (banned characters and phrases from
config/reels.yaml, menu names must match app.json exactly, AI scenes need a prompt), so the report can
count what the model caught, what the code caught, and what the human still changed.

Usage:
    python -m pipeline.script_writer --run runs/20261129-cabbage
    python -m pipeline.script_writer --run runs/20261129-cabbage --show-prompt
"""
import argparse
import json
import sys
from typing import Literal, Optional

from pydantic import BaseModel

from pipeline.config import ROOT
from pipeline.reels_common import brand_rules, call_claude, log_stage, read_json, run_dir, settings, write_json

PROMPT_FILE = "script_writer_v2.md"   # v1 -> v2: menu vs saved_title, thumbnails are blurred


class Scene(BaseModel):
    order: int
    beat_order: int
    start_sec: float
    end_sec: float
    caption_ko: str
    visual: Literal["app", "ai"]
    app_screen: Optional[str] = None
    ai_prompt_en: Optional[str] = None
    note_ko: str


class Check(BaseModel):
    rule_ko: str
    passed: bool
    note_ko: str


class Script(BaseModel):
    title_ko: str
    scenes: list[Scene]
    post_caption_ko: str
    self_check: list[Check]


def lint(script: dict, app: dict | None, cfg: dict) -> list[str]:
    problems = []
    texts = [(f"scene {s['order']}", s["caption_ko"]) for s in script["scenes"]]
    texts.append(("post caption", script["post_caption_ko"]))
    for where, t in texts:
        for ch in cfg["banned_chars"]:
            if ch in t:
                problems.append(f"{where}: banned character {ch!r}")
        for ph in cfg["banned_phrases"]:
            if ph in t:
                problems.append(f"{where}: banned phrase {ph!r}")
    screens = set((app or {}).get("screens", {}))
    for s in script["scenes"]:
        if s["visual"] == "ai" and not s.get("ai_prompt_en"):
            problems.append(f"scene {s['order']}: AI scene without ai_prompt_en")
        if s["visual"] == "app" and screens and s.get("app_screen") not in screens:
            problems.append(f"scene {s['order']}: unknown app_screen {s.get('app_screen')!r}")
    if app:
        all_captions = " ".join(s["caption_ko"] for s in script["scenes"])
        everything = all_captions + " " + script["post_caption_ko"]
        for m in app.get("meals", []):
            if m["menu"] not in all_captions:
                problems.append(f"menu {m['menu']!r} from app.json does not appear verbatim in captions")
            st = m.get("saved_title")
            if st and st != m["menu"] and st in everything:
                problems.append(f"saved_title {st!r} (YouTube title) appears in captions")
    else:
        problems.append("app.json missing: menu captions are placeholders, run the app stage before approval")
    return problems


def to_markdown(s: dict) -> str:
    lines = [f"# 대본: {s['title_ko']} ({s['prompt']}, {s['model']})", "",
             "승인하려면 이 파일 맨 아래 '승인' 줄을 채운다. 고친 곳이 있으면 script.json도 같이 고친다.", "",
             "| # | 초 | 자막 | 화면 | 메모 |", "|---|---|---|---|---|"]
    for sc in s["scenes"]:
        visual = f"앱: {sc['app_screen']}" if sc["visual"] == "app" else f"AI: {sc['ai_prompt_en']}"
        lines.append(f"| {sc['order']} | {sc['start_sec']:g}~{sc['end_sec']:g} | {sc['caption_ko']} | {visual} | {sc['note_ko']} |")
    lines += ["", "**게시 캡션**", "", s["post_caption_ko"], "", "**Claude 자체 점검**", ""]
    lines += [f"- {'통과' if c['passed'] else '어김'}: {c['rule_ko']} ({c['note_ko']})" for c in s["self_check"]]
    lines += ["", "**코드 점검**", ""] + ([f"- {p}" for p in s["lint"]] or ["- 문제 없음"])
    lines += ["", "**승인**: (날짜, 고친 곳, 이유)", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--show-prompt", action="store_true")
    args = ap.parse_args()
    run, cfg = run_dir(args.run), settings()

    fmt = read_json(run / "format.json")
    app = read_json(run / "app.json") if (run / "app.json").exists() else None
    fmt_view = {"title": fmt["chosen"]["title"], "duration_sec": fmt["chosen"].get("duration_sec"),
                "borrowed_structure_ko": fmt["borrowed_structure_ko"], "dropped_message_ko": fmt["dropped_message_ko"],
                "beats": fmt["beats"]}
    if app:
        app_results = json.dumps({"ingredient": app.get("ingredient"), "meals": app.get("meals", [])},
                                 ensure_ascii=False, indent=2)
        screens = "\n".join(f"- {k}: {v.get('what', '')}" for k, v in app.get("screens", {}).items())
    else:
        app_results = f"(Not run yet. Use placeholders [앱 결과 1] .. [앱 결과 {cfg['meals_per_course']}].)"
        screens = ("- first_meal_saved: first recipe saved in the app\n- next_meal_button: tapping '이 재료로 다음 끼니 차리기'\n"
                   "- next_meal_options: suggested next meals with their YouTube recipes\n- course_view: the stacked course")
    prompt = (ROOT / "prompts" / PROMPT_FILE).read_text(encoding="utf-8").format(
        brand_rules=brand_rules(), format=json.dumps(fmt_view, ensure_ascii=False, indent=2),
        app_results=app_results, app_screens=screens, target_duration_sec=cfg["target_duration_sec"])
    if args.show_prompt:
        print(prompt)
        return

    parsed, usage = call_claude(cfg, prompt, Script)
    script = {"prompt": PROMPT_FILE, "model": cfg["model"], "app_results_used": app is not None, **parsed.model_dump()}
    script["lint"] = lint(script, app, cfg)
    failed_self = [c["rule_ko"] for c in script["self_check"] if not c["passed"]]
    write_json(run / "script.json", script)
    (run / "script.md").write_text(to_markdown(script), encoding="utf-8")
    log_stage(run, "script_writer", prompt=PROMPT_FILE, model=cfg["model"], usage=usage,
              scenes=len(script["scenes"]), ai_scenes=sum(s["visual"] == "ai" for s in script["scenes"]),
              self_check_failed=len(failed_self), lint_problems=len(script["lint"]), app_results_used=app is not None)
    print(f"Wrote script.json and script.md: {len(script['scenes'])} scenes. "
          f"Self-check failed: {len(failed_self)}. Code lint problems: {len(script['lint'])}. Usage: {usage}")


if __name__ == "__main__":
    main()
