"""Week plan (v2): write the week's posts for the hypothesis, one per day, alternating conditions.

    python -m pipeline.week_plan --start 2026-12-09 --from runs/week-20261202   # one Claude call -> runs/week-20261209/
                                                                    # --from: last week's folder; its collect.md
                                                                    # (pipeline/collect.py) goes into the prompt
    python -m pipeline.week_plan --start 2026-12-09 --show-prompt   # print the prompt, call nothing
    python -m pipeline.week_plan --render runs/week-20261202        # rebuild plan.md, links and checks from plan.json
                                                                    # (after editing plan.json by hand)

Output in the week folder:
    plan.json   posts with id (<MMDD>-<condition>), date, condition, threads_text, card, ig_caption, photo prompt
                fields, link (the post's own UTM link) and checks (owner's rules, see pipeline/experiment.text_issues)
    plan.md     the same for reading; the owner edits plan.json (or tells Claude) and re-runs --render
    cards.json  input for tools/render_cards.py (photo cards; photos/<id>.png must be generated first)
    photo_prompts.md  one filled photo prompt per post (prompts/card_photo_v2.md) for Higgsfield in Claude Code
The prompt file is set in config/experiment.yaml week_plan.prompt (English; v2 since 12-02). Settings: config/experiment.yaml week_plan.
"""
import argparse
import sys
from datetime import date, timedelta

from pydantic import BaseModel

from pipeline.config import ROOT
from pipeline.experiment import cfg, load_plan, log, now_iso, post_id, text_issues, utm_link, week_dir, write_json
from pipeline.reels_common import brand_rules

# Sections of config/brand_rules.md that apply to posts. The reels-only sections (what reels are for, how they
# borrow from Shorts) are left out because they describe the v1 clone flow.
POST_SECTIONS = ("## Value to convey", "## Never (owner's rules)", "## Disclosure")


class Slide(BaseModel):
    label: str
    main: str
    sub: str
    photo_dish: str = ""   # v8: one meal per card; set -> the card gets its own photo


class Post(BaseModel):
    condition: str
    pillar: str
    first_line_pattern: str
    threads_text: str
    card_kicker: str
    card_main: str
    card_sub: str
    card_photo_prompt: str = ""   # v8: cover photo prompt (the raw ingredient, full frame)
    card_slides: list[Slide]
    ig_caption: str
    photo_dish: str
    photo_scene: str
    note: str


class Week(BaseModel):
    posts: list[Post]


def post_rules() -> str:
    text = brand_rules()
    parts = []
    for block in text.split("\n## ")[1:]:
        block = "## " + block
        if block.startswith(POST_SECTIONS):
            parts.append(block.strip())
    return "\n\n".join(parts)


def last_week_text(prev) -> str:
    if prev is None:
        return "(no data yet: first week)"
    path = prev / "collect.md"
    if not path.exists():
        sys.exit(f"{path} is missing; run `python -m pipeline.collect {prev}` first")
    return path.read_text(encoding="utf-8").strip()


def pillar_schedule(start: date) -> list[tuple[str, str | None]]:
    """[(condition, pillar)] for each day of the week starting at `start`. Pillars rotate separately inside each
    condition from week_plan.pillar_rotation_start, so each pillar lands in both conditions about equally."""
    wp = cfg()["week_plan"]
    order = wp["order"]
    rot_start = wp.get("pillar_rotation_start")
    if not rot_start or start < date.fromisoformat(str(rot_start)):
        return [(c, None) for c in order]
    w = (start - date.fromisoformat(str(rot_start))).days // 7
    seen, out = {}, []
    for cond in order:
        j = seen.get(cond, 0)
        seen[cond] = j + 1
        seq = wp[f"pillar_order_{cond}"]
        out.append((cond, seq[(w * order.count(cond) + j) % len(seq)]))
    return out


def build_prompt(start: date, prev=None) -> str:
    e = cfg()
    wp = e["week_plan"]
    tpl = (ROOT / wp["prompt"]).read_text(encoding="utf-8")
    return tpl.format(app_description=wp["app_description"].strip(), brand_rules=post_rules(),
                      card_voice=(ROOT / wp["card_voice"]).read_text(encoding="utf-8").strip(),
                      avoid_words=", ".join(wp.get("avoid_words") or []) or "(none)",
                      last_week=last_week_text(prev),
                      text_slides=wp["carousel"]["text_slides"],
                      schedule="\n".join(
                          f"- Day {i + 1} ({start + timedelta(days=i)}): {c}, pillar {p or 'free'}"
                          + (f": {wp['pillars'][p]}" if p else "")
                          for i, (c, p) in enumerate(pillar_schedule(start))),
                      hypothesis=e["hypothesis"]["statement"].strip(),
                      app_menus=", ".join(wp.get("app_menus") or []) or "(none)",
                      n_posts=wp["n_posts"], start_date=start.isoformat(),
                      conditions_order=", ".join(wp["order"]))


def finish(week, plan: dict) -> dict:
    """Fill ids, links, card fields and checks; write plan.json, plan.md, cards.json."""
    for p in plan["posts"]:
        d = date.fromisoformat(p["date"])
        p["id"] = post_id(d, p["condition"])
        p["link"] = utm_link(p["id"])
        p.setdefault("card", {})
        p["card"].setdefault("photo", f"photos/{p['id']}{'_cover' if p['card'].get('photo_prompt') else ''}.png")
        for i, sl in enumerate(p.get("card_slides") or [], start=2):
            if sl.get("photo_dish") or sl.get("photo_prompt"):  # photo_prompt: a slide photo that is not a meal (owner, 2026-12-05)
                sl.setdefault("photo", f"photos/{p['id']}_{i}.png")
        p["checks"] = {"threads_text": text_issues(p["threads_text"]),
                       "card": text_issues(" ".join([p["card"].get(k, "") for k in ("kicker", "main", "sub")]
                                                    + [f"{s.get('label', '')} {s['main']} {s.get('sub', '')}"
                                                       for s in p.get("card_slides") or []]), card=True),
                       "ig_caption": text_issues(p.get("ig_caption", ""), card=True)}
    cards = carousel_cards(plan)  # sets posts[].carousel, so plan.json is written after it
    write_json(week / "plan.json", plan)
    write_json(week / "cards.json", {"_source": f"{week.name}/plan.json", "cards": cards})
    (week / "plan.md").write_text(render_md(plan), encoding="utf-8")
    (week / "photo_prompts.md").write_text(photo_prompts(plan), encoding="utf-8")
    return plan


def photo_prompts(plan: dict) -> str:
    tpl = (ROOT / "prompts" / "card_photo_v2.md").read_text(encoding="utf-8")
    body = tpl.split("## Prompt", 1)[1].split("## Checks", 1)[0].strip()
    L = [f"# {plan['week']} card photos", "",
         "Generate each with the Higgsfield MCP in Claude Code (one image, 4:5), save as the file named, "
         "then check it by eye (prompts/card_photo_v2.md, 'Checks before use').", ""]
    for p in plan["posts"]:
        own = p["card"].get("photo_prompt")  # a cover that is not a plated meal (e.g. the raw ingredient, owner 2026-12-02)
        L += [f"## {p['card']['photo']}", "",
              own or body.replace("{dish}", p.get("photo_dish", "")).replace("{scene}", p.get("photo_scene", "")), ""]
        for sl in p.get("card_slides") or []:  # meal cards carry their own photo
            if sl.get("photo") and sl.get("photo_prompt"):  # own prompt, e.g. the inside of a fridge (owner, 2026-12-05)
                L += [f"## {sl['photo']}", "", sl["photo_prompt"], ""]
            elif sl.get("photo") and sl.get("photo_dish"):
                L += [f"## {sl['photo']}", "", body.replace("{dish}", sl["photo_dish"])
                      .replace("{scene}", sl.get("photo_scene") or p.get("photo_scene", "")), ""]
    return "\n".join(L)


def carousel_cards(plan: dict) -> list[dict]:
    """Per post: photo cover, its card_slides as text cards, then the fixed last card. Sets posts[].carousel."""
    end = cfg()["week_plan"]["carousel"]["end_slide"]
    cards = []
    for p in plan["posts"]:
        slides = p.get("card_slides") or []
        n = 1 + len(slides) + 1
        group = [{"type": "photo", "id": p["id"], **{k: v for k, v in p["card"].items() if k != "photo_prompt"}}]
        for i, sl in enumerate(slides, start=2):
            card = {"type": "scene", "id": f"{p['id']}_{i}", "label": sl.get("label", ""),
                    "main": sl["main"], "sub": sl.get("sub", ""), "page": i, "pages": n}
            if sl.get("photo"):  # one meal per card: photo on top, text below (owner, 2026-12-02 21:40)
                card.update(type="meal", photo=sl["photo"])
            group.append(card)
        last = {"type": "end", "id": f"{p['id']}_{n}", "main": end["main"], "sub": end.get("sub", ""),
                "page": n, "pages": n}
        if end.get("box"):  # app card on the post's own cover photo (owner, 2026-12-02 22:50)
            last.update(photo=p["card"]["photo"], box=end["box"])
            meals = [sl["photo"] for sl in slides if sl.get("photo")]
            if len(meals) == 4:  # four meal photos: 2x2 grid behind the app card (owner, 2026-12-02 23:05)
                last["tiles"] = meals
        group.append(last)
        p["carousel"] = [f"{c['id']}.png" for c in group]
        cards += group
    return cards


def render_md(plan: dict) -> str:
    L = [f"# {plan['week']} weekly posts ({plan['hypothesis']})", "",
         f"Made by: {plan.get('source', '-')}", "",
         "To edit: change plan.json, then rebuild with `python -m pipeline.week_plan --render <folder>`.", ""]
    for p in plan["posts"]:
        flags = [f"{k} [{i['level']}] {i['what']}" for k, v in p["checks"].items() for i in v]
        L += [f"## {p['date']} {p['id']} ({p['condition']}, topic {p.get('pillar', '-')}, "
              f"{p.get('first_line_pattern', '-')})", "",
              "Threads:", "", p["threads_text"], "",
              f"Link (added as the last line): {p['link']}", "",
              f"Card: [{p['card'].get('kicker', '')}] {p['card'].get('main', '').replace(chr(10), ' / ')}  |  "
              f"{p['card'].get('sub', '')}",
              f"Card photo: {p.get('photo_dish', '-')}, {p.get('photo_scene', '-')} -> {p['card']['photo']}"]
        for i, sl in enumerate(p.get("card_slides") or [], start=2):
            L.append(f"Card {i}: [{sl.get('label', '')}] {sl['main'].replace(chr(10), ' / ')}  |  {sl.get('sub', '')}")
        L += ["",
              "Instagram caption:", "", p.get("ig_caption", ""), ""]
        if p.get("note"):
            L += [f"Check: {p['note']}", ""]
        L += [f"Rule check: {', '.join(flags) if flags else 'no issues'}", ""]
    return "\n".join(L)


def from_model(week_obj: Week, start: date) -> dict:
    order = cfg()["week_plan"]["order"]
    if len(week_obj.posts) != len(order):
        sys.exit(f"Claude returned {len(week_obj.posts)} posts, expected {len(order)}")
    posts = []
    for i, (p, (cond, pillar)) in enumerate(zip(week_obj.posts, pillar_schedule(start))):
        if p.condition != cond:
            sys.exit(f"post {i + 1}: condition {p.condition!r}, expected {cond!r} (order is fixed by config)")
        if pillar and p.pillar != pillar:
            sys.exit(f"post {i + 1}: pillar {p.pillar!r}, expected {pillar!r} (rotation is fixed by config)")
        posts.append({"date": (start + timedelta(days=i)).isoformat(), "condition": cond, "pillar": pillar or p.pillar,
                      "first_line_pattern": p.first_line_pattern, "threads_text": p.threads_text.strip(),
                      "card": {"kicker": p.card_kicker, "main": p.card_main, "sub": p.card_sub,
                               **({"photo_prompt": p.card_photo_prompt} if p.card_photo_prompt else {})},
                      "card_slides": [{k: v for k, v in s.model_dump().items() if v != "" or k != "photo_dish"}
                                      for s in p.card_slides], "ig_caption": p.ig_caption.strip(),
                      "photo_dish": p.photo_dish, "photo_scene": p.photo_scene, "note": p.note})
    return {"week": start.isoformat(), "hypothesis": cfg()["hypothesis"]["id"], "posts": posts}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--start", help="first posting day, YYYY-MM-DD")
    g.add_argument("--render", metavar="WEEK", help="rebuild links, checks, plan.md, cards.json from plan.json")
    ap.add_argument("--from", dest="prev", metavar="LAST_WEEK", help="last week's folder (uses its collect.md)")
    ap.add_argument("--show-prompt", action="store_true")
    args = ap.parse_args()

    if args.render:
        week = week_dir(args.render)
        plan = finish(week, load_plan(week))
        print((week / "plan.md").read_text(encoding="utf-8"))
        return

    start = date.fromisoformat(args.start)
    prev = week_dir(args.prev) if args.prev else None
    prompt = build_prompt(start, prev)
    if args.show_prompt:
        print(prompt)
        return
    from pipeline.reels_common import call_claude
    wp = cfg()["week_plan"]
    week = ROOT / "runs" / f"week-{start:%Y%m%d}"
    if (week / "plan.json").exists():
        sys.exit(f"{week}/plan.json exists; edit it and use --render, or remove it first")
    week.mkdir(parents=True, exist_ok=True)
    parsed, usage = call_claude(wp, prompt, Week)
    plan = from_model(parsed, start)
    plan["source"] = (f"pipeline/week_plan.py, {wp['prompt']}, {wp['model']}, {now_iso()}"
                      + (f", material from {prev.name}/collect.md" if prev else ""))
    finish(week, plan)
    log(week, "stages", {"stage": "week_plan", "prompt": wp["prompt"], "model": wp["model"], "usage": usage})
    print((week / "plan.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
