"""Stage 4 (clone mode): write the brief Hypit follows to clone the reference Short with Palette Kitchen elements swapped in.

Reads   runs/<run>/format.json, runs/<run>/reference/info.json, runs/<run>/app.json
Writes  runs/<run>/clone_brief.json, runs/<run>/clone_brief.md (human approval), appends to run.json

Usage:
    python -m pipeline.clone_brief --run runs/20261129-course-02 --direction "원본 거의 그대로, 앱 화면 없이" [--show-prompt]
"""
import argparse
import json
from typing import Optional

from pydantic import BaseModel

from pipeline.config import ROOT
from pipeline.reels_common import brand_rules, call_claude, log_stage, read_json, run_dir, settings, write_json

PROMPT_FILE = "clone_brief_v3.md"   # v2 -> v3: swap list only; everything else stays as the reference


class Swap(BaseModel):
    element_ko: str
    original_ko: str
    replacement_ko: str
    why_ko: str


class Check(BaseModel):
    rule_ko: str
    passed: bool
    note_ko: str


class Brief(BaseModel):
    swaps: list[Swap]
    hypit_instruction_en: str
    post_caption_ko: str
    self_check: list[Check]


def lint(b: dict, app: dict, cfg: dict) -> list[str]:
    problems = []
    texts = [(f"swap {i}", sw["replacement_ko"]) for i, sw in enumerate(b["swaps"], 1)] + [("post caption", b["post_caption_ko"])]
    for where, t in texts:
        problems += [f"{where}: banned character {ch!r}" for ch in cfg["banned_chars"] if ch in t]
        problems += [f"{where}: banned phrase {ph!r}" for ph in cfg["banned_phrases"] if ph in t]
    defaults = [d["element"] for d in cfg.get("default_swaps", [])]
    listed = " ".join(sw["element_ko"] for sw in b["swaps"])
    problems += [f"default swap missing: {d!r}" for d in defaults if d.split(" (")[0] not in listed]
    return problems


def app_section(app: dict, cfg: dict) -> str:
    if not app or not cfg.get("use_app_in_reels", False):
        return "## App\nThis reel does not show the app (reels are for channel awareness). Leave app_inserts empty unless the owner's direction says otherwise."
    screens = "\n".join(f"- {k} ({v['screenshot']}): {v['what']}" for k, v in app.get("screens", {}).items())
    meals = json.dumps({"ingredient": app.get("ingredient"), "meals": app.get("meals", [])}, ensure_ascii=False, indent=2)
    return ("## What the app actually produced\nUse each meal's `menu` exactly in captions; never use `saved_title`.\n"
            f"{meals}\n\nApp screenshots available to insert:\n{screens}")


def to_markdown(b: dict) -> str:
    L = [f"# 클론 지시서: 바꿀 것만 ({b['prompt']}, {b['model']})", "", f"원본: {b['reference']['title']} ({b['reference']['url']})", "",
         f"이번 방향: {b.get('direction', '')}", "", "아래 목록 말고는 전부 원본 그대로 클론한다. 빼거나 더할 게 있으면 말로 알려 주면 고친다.", "",
         "| # | 요소 | 원본 | 바꾸면 | 이유 |", "|---|---|---|---|---|"]
    L += [f"| {i} | {s['element_ko']} | {s['original_ko']} | {s['replacement_ko']} | {s['why_ko']} |" for i, s in enumerate(b["swaps"], 1)]
    L += ["", "**게시 캡션**", "", b["post_caption_ko"], "", "**Claude 자체 점검**", ""]
    L += [f"- {'통과' if c['passed'] else '어김'}: {c['rule_ko']} ({c['note_ko']})" for c in b["self_check"]]
    L += ["", "**코드 점검**", ""] + ([f"- {p}" for p in b["lint"]] or ["- 문제 없음"])
    L += ["", "**Hypit 지시 (영어)**", "", b["hypit_instruction_en"], "", "**승인**: (날짜, 고친 곳, 이유)", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--relint", action="store_true", help="re-run the code checks on the existing brief, no API call")
    ap.add_argument("--direction", default="원본을 거의 그대로 클론한다. 앱 화면은 넣지 않는다.",
                    help="the owner's direction for this run (recorded in run.json)")
    args = ap.parse_args()
    run, cfg = run_dir(args.run), settings()
    fmt = read_json(run / "format.json")
    app = read_json(run / "app.json") if (run / "app.json").exists() else {}
    if args.relint:
        b = read_json(run / "clone_brief.json")
        b["lint"] = lint(b, app, cfg)
        write_json(run / "clone_brief.json", b)
        (run / "clone_brief.md").write_text(to_markdown(b), encoding="utf-8")
        log_stage(run, "clone_brief_relint", lint_problems=len(b["lint"]))
        print(f"Re-linted: {len(b['lint'])} problems")
        return
    ref = read_json(run / "reference" / "info.json")
    ch = fmt["chosen"]
    reference = json.dumps({"title": ch["title"], "duration_sec": ref.get("duration") or ch.get("duration_sec"),
                            "description": ch.get("description", ""), "tags": ch.get("tags", [])}, ensure_ascii=False, indent=2)
    ref_path = str(run / "reference" / "source.mp4")
    defaults = "\n".join(f"- {d['element']} -> {d['to']}" for d in cfg.get("default_swaps", [])) or "(none)"
    prompt = (ROOT / "prompts" / PROMPT_FILE).read_text(encoding="utf-8").format(
        brand_rules=brand_rules(), reference=reference, direction=args.direction, default_swaps=defaults,
        reference_path=ref_path)
    if args.show_prompt:
        print(prompt)
        return
    parsed, usage = call_claude(cfg, prompt, Brief)
    b = {"prompt": PROMPT_FILE, "model": cfg["model"], "reference": {"title": ch["title"], "url": ch["url"], "file": "reference/source.mp4"},
         **parsed.model_dump()}
    b["direction"] = args.direction
    b["lint"] = lint(b, app, cfg)
    write_json(run / "clone_brief.json", b)
    (run / "clone_brief.md").write_text(to_markdown(b), encoding="utf-8")
    failed = sum(not c["passed"] for c in b["self_check"])
    log_stage(run, "clone_brief", prompt=PROMPT_FILE, model=cfg["model"], usage=usage, direction=args.direction,
              swaps=len(b["swaps"]), self_check_failed=failed, lint_problems=len(b["lint"]))
    print(f"Wrote clone_brief.json and clone_brief.md: {len(b['swaps'])} swaps. "
          f"Self-check failed: {failed}. Code lint problems: {len(b['lint'])}. Usage: {usage}")


if __name__ == "__main__":
    main()
