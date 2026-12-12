"""팔레트키친 인스타 캐러셀 카드 렌더러.

사용법:
    python tools/render_cards.py <cards.json> <출력 폴더> [--only <글 id>]   # --only: 그 글의 카드만

cards.json 형식:
    {"cards": [
        {"type": "cover", "kicker": "...", "title": "...", "sub": "..."},
        {"type": "step", "main": "...", "sub": "..."},
        {"type": "scene", "label": "...", "main": "...", "sub": "..."},
        {"type": "end", "main": "...", "sub": "..."},
        {"type": "photo", "photo": "photos/a.png", "kicker": "...", "main": "...", "sub": "..."}
    ]}
줄바꿈은 \n, 강조는 *단어* 로 쓴다. 단계 번호와 쪽수는 자동으로 붙는다.
scene은 번호 없이 장면 이름(label)을 다는 이야기형 카드다.
photo는 사진을 꽉 채우고 아래쪽을 어둡게 깐 뒤 (작은 윗줄 kicker,) 헤드라인 두세 줄과 작은 한 줄을 올리는 단일 카드다
(인스타 단독 게시용, 쪽수 없음). photo 경로는 cards.json 기준 상대 경로.
카드에 id가 있으면 파일 이름이 <id>.png가 된다(v2 주간 폴더, pipeline/week_plan.py가 넣음).
렌더 전에 config/card_lint.json으로 금지 표현을 검사하고, block에 걸리면 멈춘다.
"""
import html
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = ROOT / "templates" / "cards"
STYLE_PATH = ROOT / "config" / "card_style.json"
LINT_PATH = ROOT / "config" / "card_lint.json"
CHROME_CANDIDATES = ["/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def fmt(text: str) -> str:
    """HTML 이스케이프 후 *강조*만 <mark>로 바꾼다."""
    safe = html.escape(text or "")
    return re.sub(r"\*(.+?)\*", r"<mark>\1</mark>", safe)


def lint(cards, rules):
    found = []
    for i, card in enumerate(cards, 1):
        text = " ".join(str(v) for k, v in card.items() if k not in ("type", "art", "photo", "box", "tiles")) + " " + " ".join(
            str(v) for v in (card.get("box") or {}).values())
        for level in ("block", "warn"):
            for word in rules.get(level, []):
                if word in text:
                    found.append({"card": i, "level": level, "word": word})
    return found


def art_html(card, style):
    """card["art"]: 이모지와 도형을 1080x1350 좌표에 놓는다.
    {"e": "😋", "x": 540, "y": 700, "s": 140, "r": 0}  이모지, x/y는 중심, s는 크기(px), r은 회전(도)
    {"box": [x, y, w, h], "c": "surface", "round": 24}  도형, x/y는 왼쪽 위, c는 style 색 이름이나 #hex
    뒤에 적은 것이 위에 그려진다."""
    out = []
    colors = style["color"]
    for z, el in enumerate(card.get("art", []), 1):
        if "e" in el:
            out.append(
                f'<span class="emo" style="left:{el["x"]}px;top:{el["y"]}px;font-size:{el.get("s", 120)}px;'
                f'transform:translate(-50%,-50%) rotate({el.get("r", 0)}deg);z-index:{z}">{html.escape(el["e"])}</span>'
            )
        elif "box" in el:
            x, y, w, h = el["box"]
            c = colors.get(el.get("c", "surface"), el.get("c", "#ffffff"))
            out.append(
                f'<span class="shape" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
                f'background:{c};border-radius:{el.get("round", 0)}px;z-index:{z}"></span>'
            )
    return f'<div class="art">{"".join(out)}</div>' if out else ""


def card_html(card, idx, total, style, base=None):
    c, f = style["color"], style["font"]
    root_vars = (
        f"--w:{style['size']['width']}px;--h:{style['size']['height']}px;"
        f"--bg:{c['background']};--fg:{c['foreground']};--muted:{c['muted']};"
        f"--line:{c['line']};--point:{c['point']};--point-light:{c['point_light']};"
        f"--point-ink:{c.get('point_ink', c['point'])};--surface:{c.get('surface', c['background'])};"
        f"--font-body:'{f['body']}';--font-logo:'{f['logo']}';"
    )
    # v2 carousels: several posts share one cards.json, so each card can carry its own page number
    pager = f'<span class="pager">{card.get("page", idx)}/{card.get("pages", total)}</span>'
    logo = f'<span class="logo">{html.escape(style["brand_name"])}</span>'
    kind = card["type"]

    if kind == "cover":
        body = f"""
        <div class="card cover">
          <div class="kicker">{fmt(card.get('kicker', ''))}</div>
          <div class="title">{fmt(card['title'])}</div>
          {f'<div class="sub">{fmt(card["sub"])}</div>' if card.get('sub') else ''}
          <div class="top bottom">{logo}{pager}</div>
        </div>"""
    elif kind == "step":
        body = f"""
        <div class="card step">
          <div class="top">{logo}{pager}</div>
          <div class="num">{card['_step']:02d}</div>
          <div class="main">{fmt(card['main'])}</div>
          {f'<div class="sub">{fmt(card["sub"])}</div>' if card.get('sub') else ''}
        </div>"""
    elif kind == "scene":
        body = f"""
        <div class="card scene">
          <div class="top">{logo}{pager}</div>
          <div class="label">{fmt(card.get('label', ''))}</div>
          <div class="main">{fmt(card['main'])}</div>
          {f'<div class="sub">{fmt(card["sub"])}</div>' if card.get('sub') else ''}
        </div>"""
    elif kind == "end" and card.get("photo"):  # app card on the post's blurred cover photo
        src = (Path(base) / card["photo"]).resolve().as_uri() if base else card["photo"]
        b = card.get("box") or {}
        icon = (TEMPLATE_DIR / "app_icon.svg").read_text(encoding="utf-8")
        tiles = card.get("tiles") or []
        if len(tiles) == 4:  # the post's four meal photos as a 2x2 grid, not blurred
            cells = "".join(f"<div style=\"background-image:url('{(Path(base) / t).resolve().as_uri() if base else t}')\"></div>"
                            for t in tiles)
            bg = f'<div class="grid">{cells}</div>'
        else:
            bg = f'<div class="bg" style="background-image:url(\'{src}\')"></div>'
        body = f"""
        <div class="card endphoto">
          {bg}
          <div class="shade"></div>
          <div class="main">{fmt(card['main'])}</div>
          <div class="dots"><i></i><i></i><i></i></div>
          <div class="box">
            <div class="icon">{icon}</div>
            <div class="who"><div class="name">{fmt(b.get('name', ''))}</div><div class="desc">{fmt(b.get('desc', ''))}</div></div>
            <div class="btn">{fmt(b.get('button', ''))}</div>
          </div>
        </div>"""
    elif kind == "end":
        body = f"""
        <div class="card end">
          <div class="main">{fmt(card['main'])}</div>
          {f'<div class="endsub">{fmt(card["sub"])}</div>' if card.get('sub') else ''}
          <div class="handle">{html.escape(style.get('handle', ''))}</div>
          <div class="top bottom">{logo}{pager}</div>
        </div>"""
    elif kind == "meal":  # one meal per card: full-bleed photo, label / menu name / one line on a dark fade at the bottom
        src = (Path(base) / card["photo"]).resolve().as_uri() if base else card["photo"]
        body = f"""
        <div class="card meal" style="background-image:url('{src}')">
          <div class="shade"></div>
          <div class="copy">
            {f'<div class="label">{fmt(card["label"])}</div>' if card.get('label') else ''}
            <div class="main">{fmt(card['main'])}</div>
            {f'<div class="sub">{fmt(card["sub"])}</div>' if card.get('sub') else ''}
            <div class="top foot">{logo}{pager}</div>
          </div>
        </div>"""
    elif kind == "photo":
        src = (Path(base) / card["photo"]).resolve().as_uri() if base else card["photo"]
        # kicker가 있으면 헤드라인 위 작은 줄은 kicker, 브랜드명은 맨 아래 작게 (잡지 카드형)
        # 2026-12-03 owner: the title sits at the same height on every cover (feed row), like the owner's
        # references (docs/references/card_voice): no logo on the cover, the kicker (optional) only adds a line above.
        top = f'<div class="kicker">{fmt(card["kicker"])}</div>' if card.get("kicker") else ""
        bottom = ""
        body = f"""
        <div class="card photo" style="background-image:url('{src}')">
          <div class="shade"></div>
          <div class="copy">
            {top}
            <div class="main">{fmt(card['main'])}</div>
            {f'<div class="sub">{fmt(card["sub"])}</div>' if card.get('sub') else ''}
            {bottom}
          </div>
        </div>"""
    else:
        raise ValueError(f"모르는 카드 종류: {kind}")

    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<link rel="stylesheet" href="card.css"><style>:root{{{root_vars}}}</style></head>
<body>{body}{art_html(card, style)}</body></html>"""


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    cards_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    out_dir.mkdir(parents=True, exist_ok=True)

    style = json.loads(STYLE_PATH.read_text(encoding="utf-8"))
    rules = json.loads(LINT_PATH.read_text(encoding="utf-8"))
    cards = json.loads(cards_path.read_text(encoding="utf-8"))["cards"]
    if only:  # one post of a week: its cover and carousel cards (ids start with the post id)
        cards = [c for c in cards if str(c.get("id", "")).startswith(only)]
        if not cards:
            sys.exit(f"no cards with id starting {only}")

    started = time.time()
    issues = lint(cards, rules)
    blocked = [x for x in issues if x["level"] == "block"]
    for x in issues:
        print(f"[{x['level']}] {x['card']}번 카드: '{x['word']}'")
    log = {"source": str(cards_path), "cards": len(cards), "lint": issues}
    if blocked:
        log["status"] = "blocked"
        (out_dir / "render_cards.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        print("금지 표현이 있어 렌더하지 않았습니다.")
        sys.exit(2)

    missing = [c["photo"] for c in cards if (c["type"] in ("photo", "meal") or c.get("photo")) and not (cards_path.parent / c["photo"]).exists()]
    missing += [t for c in cards for t in c.get("tiles") or [] if not (cards_path.parent / t).exists()]
    if missing:
        log["status"] = "missing_photos"
        log["missing"] = missing
        (out_dir / "render_cards.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        sys.exit("사진이 없어 렌더하지 않았습니다: " + ", ".join(missing))

    step_no = 0
    for card in cards:
        if card["type"] == "step":
            step_no += 1
            card["_step"] = step_no

    from playwright.sync_api import sync_playwright

    chrome = next((p for p in CHROME_CANDIDATES if Path(p).exists()), None)
    files = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        page = browser.new_page(viewport={"width": style["size"]["width"], "height": style["size"]["height"]})
        for i, card in enumerate(cards, 1):
            tmp = TEMPLATE_DIR / f"_render_{i:02d}.html"
            tmp.write_text(card_html(card, i, len(cards), style, cards_path.parent), encoding="utf-8")
            page.goto(tmp.as_uri())
            page.evaluate("document.fonts.ready")
            out = out_dir / (f"{card['id']}.png" if card.get("id") else f"card_{i:02d}.png")
            page.screenshot(path=str(out))
            tmp.unlink()
            files.append(out.name)
        browser.close()

    log.update({"status": "rendered", "files": files, "seconds": round(time.time() - started, 1)})
    (out_dir / "render_cards.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(files)}장 렌더 완료: {out_dir}")


if __name__ == "__main__":
    main()
