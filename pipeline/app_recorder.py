"""Stage 3: run the real app's "이어 먹기" flow in a fresh browser, record it in 9:16, and save what it produced.

Runs on the Mac (needs a local Chromium):
    uv pip install --python .venv/bin/python playwright && .venv/bin/python -m playwright install chromium   # once (.venv was made with uv, no pip)

Usage:
    python -m pipeline.app_recorder --run runs/20261129-course-01 \
        --link https://www.youtube.com/shorts/qqnaOJRzHd0 --ingredient 양배추
    add --show to watch the browser while it runs

Writes runs/<run>/app.json (real menu names and course, screen markers), runs/<run>/app/flow.webm
(one continuous recording) and runs/<run>/app/<screen>.png. Pipeline stage 5 cuts clips from flow.webm
using the markers. The flow (checked by hand in Chrome on 2026-11-29):
  home → 레시피 가져오기 → paste link → 레시피 읽기 → "레시피를 N개 찾았어요" → 저장
  → /folder/none → recipe page → 이 재료로 다음 끼니 차리기 → 3 options → pick (읽는 중 → 저장됨)
  → home → 코스 tab ("<first> 코스", "<first> 재료로 N끼")
"""
import argparse
import re
import sys
import time
from pathlib import Path

from pipeline.reels_common import log_stage, run_dir, settings, write_json

APP = "https://palette-kitchen-app.vercel.app"
VIEWPORT = {"width": 360, "height": 640}          # 9:16
VIDEO = {"width": 720, "height": 1280}
OPTION_RE = re.compile(r"이어 쓰는 재료\s*(?P<reuse>.*?)\s*(?:추가 재료\s*(?P<extra>.*))?$", re.S)


class Flow:
    def __init__(self, page, out: Path):
        self.page, self.out, self.t0, self.screens = page, out, time.monotonic(), {}

    def mark(self, key: str, what: str, hold: float = 1.5):
        """Hold the screen still for a moment, screenshot it, and note where it sits in the recording."""
        start = round(time.monotonic() - self.t0, 2)
        self.page.wait_for_timeout(int(hold * 1000))
        shot = self.out / f"{key}.png"
        self.page.screenshot(path=str(shot))
        self.screens[key] = {"what": what, "start_sec": start, "end_sec": round(time.monotonic() - self.t0, 2),
                             "screenshot": f"app/{shot.name}", "thumb_boxes": self.thumb_boxes()}

    def thumb_boxes(self) -> list[dict]:
        """Viewport boxes (CSS px) of other creators' video thumbnails, so stage 5 can blur them."""
        return self.page.evaluate("""() => [...document.querySelectorAll('img, iframe, video')]
            .filter(i => i.tagName !== 'IMG' || /ytimg|youtube|googleusercontent|instagram|cdninstagram/.test(i.currentSrc || i.src))
            .filter(i => !i.checkVisibility || i.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}))
            .map(i => i.getBoundingClientRect())
            .filter(r => r.width > 8 && r.height > 8 && r.bottom > 0 && r.top < innerHeight)
            .map(r => ({x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}))""")


def pick_options(options: list[dict], ingredient: str, n: int) -> list[dict]:
    """Prefer options that keep using the main ingredient, then the app's own order."""
    ranked = sorted(options, key=lambda o: (ingredient not in o["reuse"], o["order"]))
    return ranked[:n]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--link", required=True, help="first meal's recipe link (chosen by a person)")
    ap.add_argument("--ingredient", required=True, help="main ingredient the course is about, e.g. 양배추")
    ap.add_argument("--picks", type=int, help="how many next meals to pick (default: meals_per_course - 1)")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    run, cfg = run_dir(args.run), settings()
    picks = args.picks or cfg["meals_per_course"] - 1
    out = run / "app"
    out.mkdir(exist_ok=True)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright is not installed: uv pip install --python .venv/bin/python playwright && .venv/bin/python -m playwright install chromium")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.show)
        ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=3, locale="ko-KR",
                                  record_video_dir=str(out), record_video_size=VIDEO)
        page = ctx.new_page()
        page.set_default_timeout(60000)
        f = Flow(page, out)
        try:

            page.goto(APP, wait_until="networkidle")
            f.mark("home", "empty recipe book")
            page.get_by_role("button", name="레시피 가져오기").click()
            page.get_by_placeholder("링크나 레시피 글을 붙여넣어 주세요").fill(args.link)
            f.mark("import_link", "pasting the first meal's recipe link", 1.0)
            page.get_by_role("button", name="레시피 읽기").click()
            page.get_by_text(re.compile(r"레시피를 \d+개 찾았어요")).wait_for()
            f.mark("recipe_found", "the app read the recipe from the link")
            page.get_by_role("button", name="저장", exact=True).click()
            # Saving is async. Wait until home shows the folder card ("... 레시피 N 개") before moving on;
            # going straight to /folder/none raced the save once (2026-11-29, course-02).
            folder = page.get_by_role("link", name=re.compile(r"레시피\s*\d+\s*개"))
            folder.first.wait_for(timeout=90000)
            folder.first.click()
            cards = page.locator("a[href^='/recipe/']")
            try:
                cards.first.wait_for(timeout=20000)
            except Exception:
                page.reload(wait_until="networkidle")
                cards.first.wait_for(timeout=30000)
            first_name = cards.first.inner_text().strip().splitlines()[-1]
            cards.first.click()
            page.wait_for_url(re.compile(r"/recipe/[0-9a-f-]+$"))
            page.get_by_role("heading").first.wait_for()
            f.mark("first_meal_saved", f"first meal saved: {first_name}")

            btn = page.get_by_role("button", name="이 재료로 다음 끼니 차리기")
            btn.scroll_into_view_if_needed()
            f.mark("next_meal_button", "the 이 재료로 다음 끼니 차리기 button", 1.0)
            btn.click()
            page.get_by_text("다음 끼니는 뭘로 차려 볼까요?").wait_for()
            option_btns = page.get_by_role("button").filter(has_text="이어 쓰는 재료")
            option_btns.first.scroll_into_view_if_needed()
            options = []
            for i in range(option_btns.count()):
                text = option_btns.nth(i).inner_text().strip()
                name = text.splitlines()[0].strip()
                m = OPTION_RE.search(text)
                options.append({"order": i + 1, "name": name,
                                "reuse": (m.group("reuse") if m else "").strip(),
                                "extra": ((m.group("extra") or "") if m else "").strip()})
            f.mark("next_meal_options", "suggested next meals with their YouTube recipes", 2.0)

            chosen = pick_options(options, args.ingredient, picks)
            for k, o in enumerate(chosen, 1):
                b = option_btns.filter(has_text=o["name"]).first
                b.scroll_into_view_if_needed()
                b.click()
                b.filter(has_text="저장됨").wait_for(timeout=90000)
                f.mark(f"picked_{k}", f"picked next meal {k}: {o['name']}", 1.0)

            chain = page.get_by_text("이어 먹는 끼니").first
            chain.scroll_into_view_if_needed()
            page.wait_for_timeout(500)
            page.mouse.wheel(0, -120)                    # keep the section title in frame
            chain_text = page.locator("main:visible").first.inner_text()
            f.mark("course_on_recipe", "the 이어 먹는 끼니 list on the first meal's page", 2.0)

            page.goto(APP, wait_until="networkidle")
            page.get_by_role("button", name="코스").click()
            page.get_by_text(re.compile(r"코스$")).first.wait_for()
            course_card = page.locator("main:visible").first.locator("a").filter(has_text="코스")
            if course_card.count():                      # open the course if the card is a link
                course_card.first.click()
                page.wait_for_load_state("networkidle")
            course_text = page.locator("main:visible").first.inner_text()
            f.mark("course_view", "the stacked course", 2.5)

        except Exception:
            page.screenshot(path=str(out / "error.png"))
            (out / "error.txt").write_text(f"url: {page.url}\nlast screen: {list(f.screens)[-1:] or None}\n\n"
                                           + page.locator("body").inner_text()[:3000], encoding="utf-8")
            ctx.close()
            browser.close()
            print(f"Stopped. See {out / 'error.png'} and error.txt", file=sys.stderr)
            raise
        video_path = Path(page.video.path())
        ctx.close()
        browser.close()

    video = out / "flow.webm"
    video_path.replace(video)
    # The app picks a menu name for each option (e.g. "양배추 라면"), then saves the YouTube recipe under
    # that video's own title (e.g. a title with a chef's name). Captions use the app's menu name;
    # the saved title is kept only for the record. Seen on 2026-11-29 run 20261129-course-01.
    saved = [m.group(2).strip() for m in re.finditer(r"(?m)^(\d+)끼[ \t]*\n\s*(.+)$", course_text or chain_text)]
    meals = [{"order": 1, "menu": first_name, "saved_title": saved[0] if saved else first_name}]
    for k, o in enumerate(chosen, 1):
        meals.append({"order": k + 1, "menu": o["name"], "saved_title": saved[k] if len(saved) > k else None})
    title = next((ln.strip() for ln in course_text.splitlines() if ln.strip().endswith("코스")), "")
    app = {"ingredient": args.ingredient, "first_link": args.link, "first_meal": first_name,
           "options": options, "picked": [o["name"] for o in chosen], "viewport": VIEWPORT, "video_size": VIDEO,
           "course": {"title": title, "text": course_text}, "meals": meals,
           "screens": f.screens, "video": "app/flow.webm", "app_url": APP}
    write_json(run / "app.json", app)
    log_stage(run, "app_recorder", link=args.link, ingredient=args.ingredient, options=len(options),
              picked=app["picked"], meals=[m["menu"] for m in meals], saved_titles=[m["saved_title"] for m in meals])
    print(f"Course: {title} -> {[m['menu'] for m in meals]}")
    print(f"Wrote app.json, app/flow.webm and {len(f.screens)} screenshots.")


if __name__ == "__main__":
    main()
