"""Look at a web app and record it on a phone-shaped screen (Playwright), for X posts (docs/tasks/dochi_x.md).

    python -m tools.screen_record explore https://100-leaves.vercel.app out/            # screenshot + elements.json
    python -m tools.screen_record record https://100-leaves.vercel.app shots.json out.mp4
    python -m tools.screen_record frames out.mp4 out_frames/ --n 6

explore: opens the page at the product's viewport, waits, saves screen.png and the visible things one can press or type
         into (number, tag, text, position), so the director agent can plan the shots.
record:  plays a shot list and saves an H.264 mp4 without sound, cut to start once the page has loaded. A soft circle
         marks each tap so viewers see what was pressed. Steps:
           {"do": "wait", "ms": 1200}
           {"do": "tap", "x": 360, "y": 900}             (also "el": <number from explore> instead of x, y)
           {"do": "drag", "x": 100, "y": 900, "x2": 600, "y2": 900, "ms": 800}
           {"do": "scroll", "dy": 600}
           {"do": "type", "text": "..."}                 (into the focused field)
           {"do": "hover", "x": 360, "y": 640}
frames:  n evenly spaced stills (for the video check agent).
Nothing here signs in, likes, comments, sends or uploads; pipeline/x_director.py drops such taps before recording.
Needs: playwright with chromium, ffmpeg.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VIEWPORT = (720, 1280)

ELEMENTS_JS = """
() => {
  const out = [];
  const sel = 'button, a[href], input, textarea, select, [role=button], [onclick], canvas, label, summary, [tabindex]';
  const seen = new Set();
  const all = Array.from(document.querySelectorAll(sel));
  for (const el of document.querySelectorAll('body *')) {
    if (getComputedStyle(el).cursor === 'pointer' && !all.includes(el)) all.push(el);
  }
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width < 6 || r.height < 6 || r.bottom < 0 || r.right < 0 || r.top > innerHeight || r.left > innerWidth) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || +st.opacity === 0) continue;
    const key = [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)].join(',');
    if (seen.has(key)) continue;
    seen.add(key);
    const text = (el.innerText || el.value || el.getAttribute('aria-label') || el.getAttribute('alt') ||
                  el.getAttribute('placeholder') || el.getAttribute('title') || '').trim().replace(/\\s+/g, ' ').slice(0, 60);
    out.push({tag: el.tagName.toLowerCase(), type: el.getAttribute('type') || '', text,
              x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
              w: Math.round(r.width), h: Math.round(r.height)});
    if (out.length >= 60) break;
  }
  return out.map((e, i) => ({i, ...e}));
}
"""

TAP_MARK_JS = """
() => {
  if (window.__tapMark) return; window.__tapMark = true;
  const style = document.createElement('style');
  style.textContent = '*{-webkit-user-select:none!important;user-select:none!important}' +   /* no blue text selection on swipes */
    '.__tap{position:fixed;width:56px;height:56px;margin:-28px 0 0 -28px;border-radius:50%;' +
    'background:rgba(255,255,255,.55);box-shadow:0 0 0 2px rgba(0,0,0,.25);pointer-events:none;z-index:2147483647;' +
    'animation:__tap .5s ease-out forwards}@keyframes __tap{from{transform:scale(.4);opacity:1}to{transform:scale(1.3);opacity:0}}';
  document.documentElement.appendChild(style);
  addEventListener('pointerdown', e => {
    const d = document.createElement('div'); d.className = '__tap';
    d.style.left = e.clientX + 'px'; d.style.top = e.clientY + 'px';
    document.documentElement.appendChild(d); setTimeout(() => d.remove(), 600);
  }, true);
}
"""


LOCALES = {"en": "en-US", "ko": "ko-KR"}

# Press the app's own language switch (a button reading exactly EN or KO) so the screen matches the post's language.
# 2026-12-06 owner: an English post went out with the app in Korean (the browser was always ko-KR).
LANG_JS = """
(code) => {
  const want = code.toUpperCase();
  const els = [...document.querySelectorAll('button, a, [role=button], [role=tab], span, div')]
    .filter(e => e.children.length === 0 && (e.innerText || '').trim().toUpperCase() === want);
  const el = els.find(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
  if (!el) return false;
  el.click(); return true;
}
"""


def set_lang(page, lang: str) -> bool:
    """Tap the app's EN/KO switch when it has one. True if something was pressed."""
    if lang not in LOCALES:
        return False
    try:
        return bool(page.evaluate(LANG_JS, lang))
    except Exception:
        return False


def _context(p, viewport, video_dir=None, lang: str = ""):
    b = p.chromium.launch()
    scale = viewport[2] if len(viewport) > 2 else 1
    kw = dict(viewport={"width": viewport[0], "height": viewport[1]}, device_scale_factor=scale, is_mobile=True,
              has_touch=True, locale=LOCALES.get(lang, "ko-KR"),
              user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                         "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
    if video_dir:
        kw["record_video_dir"] = str(video_dir)
        kw["record_video_size"] = {"width": viewport[0], "height": viewport[1]}   # a bigger size only pads with grey
    return b, b.new_context(**kw)


def explore(url: str, out_dir, viewport=VIEWPORT, settle_ms: int = 2500, lang: str = "") -> list[dict]:
    from playwright.sync_api import sync_playwright
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, ctx = _context(p, viewport, lang=lang)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=60000)
        page.wait_for_timeout(settle_ms)
        if set_lang(page, lang):
            page.wait_for_timeout(800)
        page.screenshot(path=str(out / "screen.png"))
        els = page.evaluate(ELEMENTS_JS)
        b.close()
    (out / "elements.json").write_text(json.dumps(els, ensure_ascii=False, indent=1), encoding="utf-8")
    return els


FIND_TEXT_JS = """
(names) => {
  const want = names.map(n => n.trim().toLowerCase());
  for (const e of document.querySelectorAll('button, a, [role=button]')) {
    const t = (e.innerText || e.getAttribute('aria-label') || '').trim().toLowerCase();
    const r = e.getBoundingClientRect();
    if (!want.includes(t) || r.width === 0 || r.height === 0) continue;
    if (r.bottom > innerHeight || r.top < 0) e.scrollIntoView({block: 'center'});   // off-screen: bring it in
    const q = e.getBoundingClientRect();
    return {x: q.x, y: q.y, w: q.width, h: q.height};
  }
  return null;
}
"""


def find_text(page, names) -> dict | None:
    names = [names] if isinstance(names, str) else list(names)
    try:
        return page.evaluate(FIND_TEXT_JS, names)
    except Exception:
        return None


def play(page, steps: list[dict], max_seconds: float) -> None:
    t0 = time.monotonic()
    for s in steps:
        if time.monotonic() - t0 > max_seconds:
            break
        do = s.get("do")
        if do == "wait":
            page.wait_for_timeout(min(int(s.get("ms", 800)), 5000))
        elif do == "tap":
            page.mouse.move(s["x"], s["y"], steps=8)
            page.mouse.down()
            page.wait_for_timeout(60)
            page.mouse.up()
            page.wait_for_timeout(int(s.get("ms", 700)))
        elif do == "tap_text":      # tap the visible element whose text is one of s["text"] (owner 2026-12-06: swipes
            box = find_text(page, s["text"])   # stopped turning pages; the app's own button is reliable)
            if box:
                x, y = box["x"] + box["w"] / 2, box["y"] + box["h"] / 2
                page.mouse.move(x, y, steps=8)
                page.mouse.down()
                page.wait_for_timeout(60)
                page.mouse.up()
            page.wait_for_timeout(int(s.get("ms", 700)))
        elif do == "drag":
            swipe(page, s["x"], s["y"], s["x2"], s["y2"], int(s.get("ms", 600)))
            page.wait_for_timeout(500)
        elif do == "scroll":
            page.mouse.wheel(0, int(s.get("dy", 500)))
            page.wait_for_timeout(int(s.get("ms", 900)))
        elif do == "type":
            page.keyboard.type(str(s.get("text", ""))[:120], delay=70)
            page.wait_for_timeout(500)
        elif do == "hover":
            page.mouse.move(s["x"], s["y"], steps=12)
            page.wait_for_timeout(int(s.get("ms", 500)))
    page.wait_for_timeout(1200)   # hold the last frame a little


def swipe(page, x, y, x2, y2, ms: int = 600) -> None:
    """A finger swipe (touch events through the DevTools protocol), as a phone user turns a page. Touch events also
    produce pointer events, so pages that listen to either react; a mouse drag would select text on many pages."""
    cdp = page.context.new_cdp_session(page)
    n = max(8, ms // 25)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for k in range(1, n + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove",
                                              "touchPoints": [{"x": x + (x2 - x) * k / n, "y": y + (y2 - y) * k / n}]})
        page.wait_for_timeout(ms / n)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.detach()


def record(url: str, steps: list[dict], out_mp4, viewport=VIEWPORT, settle_ms: int = 2500, max_seconds: float = 18,
           lang: str = "") -> Path:
    """Record the shot list; return the mp4 path (H.264, no sound, starts after the page has loaded and settled).
    Also saves what the screen looks like at the end (<name>_end.png, <name>_end.json with the things one can press),
    so the director can revise the plan after a failed video check."""
    from playwright.sync_api import sync_playwright
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="rec_"))
    with sync_playwright() as p:
        b, ctx = _context(p, viewport, video_dir=tmp, lang=lang)
        t_ctx = time.monotonic()
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=60000)
        page.wait_for_timeout(settle_ms)
        if set_lang(page, lang):                        # switch before the kept part starts, then the tap marks
            page.wait_for_timeout(1000)
        page.evaluate(TAP_MARK_JS)
        start = time.monotonic() - t_ctx - 0.6          # keep a short look at the settled page
        play(page, steps, max_seconds)
        page.screenshot(path=str(out_mp4.with_name(out_mp4.stem + "_end.png")))
        out_mp4.with_name(out_mp4.stem + "_end.json").write_text(
            json.dumps(page.evaluate(ELEMENTS_JS), ensure_ascii=False), encoding="utf-8")
        video = page.video
        ctx.close()
        b.close()
        webm = Path(video.path())
    to_mp4(webm, out_mp4, start=max(0.0, start), scale=viewport[2] if len(viewport) > 2 else 1)
    shutil.rmtree(tmp, ignore_errors=True)
    return out_mp4


def to_mp4(src, dst, start: float = 0.0, scale: float = 1) -> None:
    vf = ["-vf", f"scale=trunc(iw*{scale}/2)*2:trunc(ih*{scale}/2)*2:flags=lanczos"] if scale != 1 else []
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(src), *vf, "-an", "-c:v", "libx264",
           "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", str(dst)]
    subprocess.run(cmd, check=True)


def duration(path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip() or 0)


def frames(mp4, out_dir, n: int = 6) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    d = duration(mp4)
    paths = []
    for k in range(n):
        t = d * (k + 0.5) / n
        f = out / f"frame_{k + 1}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1",
                        "-vf", "scale=360:-2", str(f)], check=True)
        paths.append(f)
    return paths


def look(url: str, out_dir, steps: list[dict] | None = None, viewport=(390, 844, 2), settle_ms: int = 3000) -> dict:
    """For Claude to see a page as a first-time phone visitor (.github/workflows/x-explore.yml): play steps, then save
    the screen, the whole page, the visible things one can press and the page text."""
    from playwright.sync_api import sync_playwright
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, ctx = _context(p, viewport)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=60000)
        page.wait_for_timeout(settle_ms)
        page.screenshot(path=str(out / "0_start.png"))
        if steps:
            play(page, steps, 60)
            page.wait_for_timeout(1500)
        page.screenshot(path=str(out / "screen.png"))
        page.screenshot(path=str(out / "full.png"), full_page=True)
        els = page.evaluate(ELEMENTS_JS)
        text = page.evaluate("() => document.body.innerText")
        info = {"url": page.url, "elements": els}
        b.close()
    (out / "elements.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "text.txt").write_text(text, encoding="utf-8")
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    lk = sub.add_parser("look"); lk.add_argument("url"); lk.add_argument("out"); lk.add_argument("--steps", default="[]")
    e = sub.add_parser("explore"); e.add_argument("url"); e.add_argument("out")
    r = sub.add_parser("record"); r.add_argument("url"); r.add_argument("shots"); r.add_argument("out")
    f = sub.add_parser("frames"); f.add_argument("mp4"); f.add_argument("out"); f.add_argument("--n", type=int, default=6)
    a = ap.parse_args()
    if a.cmd == "look":
        print(json.dumps(look(a.url, a.out, json.loads(a.steps or "[]")), ensure_ascii=False, indent=1)[:4000])
    elif a.cmd == "explore":
        print(json.dumps(explore(a.url, a.out), ensure_ascii=False, indent=1))
    elif a.cmd == "record":
        steps = json.loads(Path(a.shots).read_text(encoding="utf-8"))
        print(record(a.url, steps.get("steps", steps) if isinstance(steps, dict) else steps, a.out))
    else:
        for p in frames(a.mp4, a.out, a.n):
            print(p)


if __name__ == "__main__":
    sys.exit(main())
