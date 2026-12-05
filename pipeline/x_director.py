"""Director: plan a short screen recording for each post of a product's X week (docs/tasks/dochi_x.md).

    python -m pipeline.x_director --product dochi --start 2026-12-07     # after pipeline.x_team for that week

For each post in runs/<week>/plan.json: open the post's app on a phone-shaped screen (tools/screen_record.explore),
show the director agent the screenshot and the list of things one can press (prompts/x_director_v1.md), and store
its shot list in posts[].shots. Taps on anything that leaves a trace (likes, comments, send, upload, sign-in; config
never_press) are removed here again, and positions are kept inside the screen. Recording itself happens on the day of
posting (tools/x_post.py), so the app is filmed as it is that day.
"""
import argparse
import json
import sys
from datetime import date

from pydantic import BaseModel

from pipeline import product as prod
from pipeline.config import load_settings
from pipeline.experiment import log, now_iso, read_json, write_json
from pipeline.x_week import prompt_body


class Step(BaseModel):
    do: str
    el: int = -1
    x: int = -1
    y: int = -1
    x2: int = -1
    y2: int = -1
    dy: int = 0
    ms: int = 0
    text: str = ""


class ShotList(BaseModel):
    steps: list[Step]
    note: str


def resolve(steps: list[dict], elements: list[dict], never: list[str], viewport) -> tuple[list[dict], list[str]]:
    """Turn element numbers into positions, drop forbidden taps and anything off-screen. Returns (steps, dropped)."""
    W, H = viewport
    by_i = {e["i"]: e for e in elements}
    bad = [w.lower() for w in never]
    out, dropped = [], []

    def inside(x, y):
        return 0 <= x < W and 0 <= y < H

    def forbidden_at(x, y):
        for e in elements:   # the smallest element under the point decides
            if abs(e["x"] - x) <= e["w"] / 2 and abs(e["y"] - y) <= e["h"] / 2 and any(b in e["text"].lower() for b in bad):
                return e["text"]
        return None

    for s in steps:
        s = {k: v for k, v in s.items()   # drop unset fields (model defaults), so the recorder uses its own pauses
             if k == "do" or (v not in (-1, "", None) and not (k in ("dy", "ms") and v == 0))}
        do = s.get("do")
        if do == "tap" and "el" in s:
            e = by_i.get(s.pop("el"))
            if not e:
                dropped.append("tap on unknown element")
                continue
            if any(b in e["text"].lower() for b in bad):
                dropped.append(f"tap '{e['text']}' (never_press)")
                continue
            s["x"], s["y"] = e["x"], e["y"]
        if do in ("tap", "hover", "drag") and not inside(s.get("x", -1), s.get("y", -1)):
            dropped.append(f"{do} outside the screen")
            continue
        if do == "drag" and not inside(s.get("x2", -1), s.get("y2", -1)):
            dropped.append("drag ends outside the screen")
            continue
        if do == "tap":
            hit = forbidden_at(s["x"], s["y"])
            if hit:
                dropped.append(f"tap at '{hit}' (never_press)")
                continue
        if do == "type" and ("@" in s.get("text", "") or not s.get("text")):
            dropped.append("type with an address or empty text")
            continue
        if do not in ("wait", "tap", "drag", "scroll", "type", "hover"):
            dropped.append(f"unknown step {do}")
            continue
        out.append(s)
    return out, dropped


def run(week, product: dict, call, explore=None) -> dict:
    from tools.screen_record import explore as real_explore
    explore = explore or real_explore
    d = product["director"]
    team = {**load_settings("x")["team"], **product.get("team", {})}
    lcfg = {"model": team["model"], "effort": team["effort"], "max_tokens": 8000}
    viewport = tuple(d["viewport"])
    plan = read_json(week / "plan.json")
    apps = {a["slug"]: a for a in product["apps"]}
    tpl = prompt_body(d["prompt"])
    seen, usage = {}, {}
    for post in plan["posts"]:
        slug = post.get("app")
        if not slug:
            continue
        if slug not in seen:
            out = week / "explore" / slug
            seen[slug] = (explore(apps[slug]["url"], out, viewport, d.get("settle_ms", 2500)), out / "screen.png")
        elements, shot = seen[slug]
        prompt = tpl.format(app_title=apps[slug]["title"], app_notes=apps[slug]["notes"].strip(), post_text=post["x_text"],
                            lang=post.get("lang", ""), elements=json.dumps(elements, ensure_ascii=False),
                            width=viewport[0], height=viewport[1], max_seconds=d["max_seconds"],
                            never_press=", ".join(product.get("never_press", [])))
        parsed, usage[post["id"]] = call(lcfg, prompt, [shot], ShotList)
        steps, dropped = resolve([s.model_dump() for s in parsed.steps], elements, product.get("never_press", []), viewport)
        post["shots"] = {"steps": steps, "note": parsed.note, "dropped": dropped, "made_at": now_iso()}
    write_json(week / "plan.json", plan)
    log(week, "stages", {"stage": "x_director", "model": lcfg["model"], "usage": usage})
    return plan


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--product", required=True)
    ap.add_argument("--start", required=True)
    a = ap.parse_args()
    product = prod.load(a.product)
    if not product or not product.get("video"):
        sys.exit("이 제품은 영상을 쓰지 않아요 (config/products/<name>.yaml video).")
    week = prod.week_dir(product, date.fromisoformat(a.start))
    if not (week / "plan.json").exists():
        sys.exit(f"{week}/plan.json 이 없어요. 먼저 pipeline.x_team --product {a.product}")
    from tools.claude_vision import call_with_images
    plan = run(week, product, call_with_images)
    for p in plan["posts"]:
        s = p.get("shots") or {}
        print(f"{p['id']} {p.get('app')}: 단계 {len(s.get('steps', []))}개" + (f", 뺀 것 {s['dropped']}" if s.get("dropped") else "")
              + f" | {s.get('note', '')}")


if __name__ == "__main__":
    main()
