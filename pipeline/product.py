"""Products the X pipeline can promote. "palette" (default) is Palette Kitchen with the settings that were already in
config/x.yaml and config/experiment.yaml; others live in config/products/<name>.yaml (docs/tasks/dochi_x.md).

A product context gives the team what it writes about: the app facts, the brand rules, which app and language each
day gets, the week folder, the account (env prefix) and each post's link.
"""
from datetime import date, timedelta

import yaml

from pipeline.config import ROOT, load_settings


def load(name: str | None) -> dict | None:
    if not name or name == "palette":
        return None
    path = ROOT / "config" / "products" / f"{name}.yaml"
    if not path.exists():
        raise SystemExit(f"config/products/{name}.yaml 이 없어요")
    with open(path, encoding="utf-8") as f:
        p = yaml.safe_load(f)
    p["key"] = name
    return p


def prefix(p: dict | None) -> str:
    return p["account_prefix"] if p else "X_"


def week_dir(p: dict | None, start: date):
    if not p:
        return ROOT / "runs" / f"x-week-{start:%Y%m%d}"
    return ROOT / p["week_dir"].format(yyyymmdd=f"{start:%Y%m%d}")


def day_plan(p: dict, start: date, days: int) -> list[dict]:
    """Which app and language each day gets. Apps rotate by calendar day (so the rotation carries over between weeks),
    newest app first in the list order; languages alternate the same way."""
    apps, langs = p["apps"], p.get("languages") or ["ko"]
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        a = apps[d.toordinal() % len(apps)]
        out.append({"day": i + 1, "date": d.isoformat(), "slug": a["slug"], "title": a["title"], "url": a["url"],
                    "lang": langs[d.toordinal() % len(langs)]})
    return out


def link(p: dict | None, post_id: str, day: dict | None = None) -> str | None:
    """Link for a post, or None to let tools/x_post.py build the Palette Kitchen UTM link."""
    if not p or not day:
        return None
    mmdd = post_id.split("-")[0]
    return p["link"].format(slug=day["slug"], content=p["utm_content"].format(mmdd=mmdd))


def formats(xcfg: dict, dates: list) -> list[str]:
    """Palette Kitchen's post format for each day (config/x.yaml format_order, repeating from format_start)."""
    order = xcfg.get("format_order") or ["scene"]
    s = date.fromisoformat(str(xcfg.get("format_start") or dates[0]))
    return [order[(d - s).days % len(order)] for d in dates]


def context(p: dict | None, start: date, days: int) -> dict:
    """Fields the team prompts need. For Palette Kitchen this is what x_team used before products existed."""
    xcfg = load_settings("x")
    if not p:
        from pipeline.experiment import cfg as exp_cfg
        from pipeline.x_week import brand_rules_for_posts
        wp = exp_cfg()["week_plan"]
        dates = [start + timedelta(days=i) for i in range(days)]
        return {"app_description": wp["app_description"].strip(),
                "app_menus": "\n".join(f"- {m}" for m in wp.get("app_menus") or []) or "(none)",
                "avoid_words": ", ".join(wp.get("avoid_words") or []) or "(none)",
                "brand_rules": brand_rules_for_posts(),
                "days_txt": "\n".join(f"- Day {i + 1}: {d} ({d:%A}, posted at 8 pm), format: {fmt}. {xcfg['formats_available'][fmt].strip()}"
                                      for i, (d, fmt) in enumerate(zip(dates, formats(xcfg, dates)))),
                "day_meta": [{"format": f} for f in formats(xcfg, dates)], "team": xcfg["team"]}
    plan = day_plan(p, start, days)
    apps = "\n".join(f"- {a['title']} ({a['slug']}): {a['desc']} Notes: {a['notes'].strip()}" for a in p["apps"])
    team = {**xcfg["team"], **p.get("team", {})}
    lang_name = {"ko": "Korean", "en": "English"}
    return {"app_description": p["description"].strip() + "\n\nThe apps:\n" + apps,
            "app_menus": "(not used for this product: describe only what the app notes say)",
            "avoid_words": "(none)", "brand_rules": p["brand_rules"].strip(),
            "days_txt": "\n".join(f"- Day {d['day']}: {d['date']}, app: {d['title']} ({d['slug']}), "
                                  f"write in {lang_name.get(d['lang'], d['lang'])}" for d in plan),
            "day_meta": plan, "team": team}
