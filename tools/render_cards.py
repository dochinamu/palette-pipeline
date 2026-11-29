"""팔레트키친 인스타 캐러셀 카드 렌더러.

사용법:
    python tools/render_cards.py <cards.json> <출력 폴더>

cards.json 형식:
    {"cards": [
        {"type": "cover", "kicker": "...", "title": "...", "sub": "..."},
        {"type": "step", "main": "...", "sub": "..."},
        {"type": "end", "main": "..."}
    ]}
줄바꿈은 \n, 강조는 *단어* 로 쓴다. 단계 번호와 쪽수는 자동으로 붙는다.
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
        text = " ".join(str(v) for k, v in card.items() if k != "type")
        for level in ("block", "warn"):
            for word in rules.get(level, []):
                if word in text:
                    found.append({"card": i, "level": level, "word": word})
    return found


def card_html(card, idx, total, style):
    c, f = style["color"], style["font"]
    root_vars = (
        f"--w:{style['size']['width']}px;--h:{style['size']['height']}px;"
        f"--bg:{c['background']};--fg:{c['foreground']};--muted:{c['muted']};"
        f"--line:{c['line']};--point:{c['point']};--point-light:{c['point_light']};"
        f"--font-body:'{f['body']}';--font-logo:'{f['logo']}';"
    )
    pager = f'<span class="pager">{idx}/{total}</span>'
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
    elif kind == "end":
        body = f"""
        <div class="card end">
          <div class="main">{fmt(card['main'])}</div>
          <div class="handle">{html.escape(style.get('handle', ''))}</div>
          <div class="top bottom">{logo}{pager}</div>
        </div>"""
    else:
        raise ValueError(f"모르는 카드 종류: {kind}")

    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<link rel="stylesheet" href="card.css"><style>:root{{{root_vars}}}</style></head>
<body>{body}</body></html>"""


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    cards_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    style = json.loads(STYLE_PATH.read_text(encoding="utf-8"))
    rules = json.loads(LINT_PATH.read_text(encoding="utf-8"))
    cards = json.loads(cards_path.read_text(encoding="utf-8"))["cards"]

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
            tmp.write_text(card_html(card, i, len(cards), style), encoding="utf-8")
            page.goto(tmp.as_uri())
            page.evaluate("document.fonts.ready")
            out = out_dir / f"card_{i:02d}.png"
            page.screenshot(path=str(out))
            tmp.unlink()
            files.append(out.name)
        browser.close()

    log.update({"status": "rendered", "files": files, "seconds": round(time.time() - started, 1)})
    (out_dir / "render_cards.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(files)}장 렌더 완료: {out_dir}")


if __name__ == "__main__":
    main()
