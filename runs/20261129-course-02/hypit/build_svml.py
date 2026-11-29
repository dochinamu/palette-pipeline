"""Generate reel.svml from ../render/scenes.json (captions and durations copied verbatim).

Re-run: python3 build_svml.py && hypit build reel.svrun
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
scenes = json.loads((RUN / "render" / "scenes.json").read_text())
FPS = scenes["fps"]
W, H = scenes["size"]


def frames(sec: float) -> int:
    f = round(sec * FPS)
    assert abs(f - sec * FPS) < 1e-6, f"{sec}s is not a whole frame at {FPS} fps"
    return f


items = scenes["scenes"]
assert [s["order"] for s in items] == list(range(1, len(items) + 1))
for a, b in zip(items, items[1:]):
    assert abs(a["end_sec"] - b["start_sec"]) < 1e-9, "scenes must be contiguous"

L = []
L.append('<?svml using="@hypit/markup@1"?>')
L.append("<svml>")
L.append('  <import as="visual" from="@hypit/visual-track@1"/>')
L.append('  <import as="text" from="@hypit/text@1"/>')
L.append('  <import as="gpt" from="@hypit/gpt-image@1"/>')
L.append('  <import as="mediaop" from="@hypit/media-operations@1"/>')
L.append('  <import as="media" from="@hypit/media@1"/>')
L.append('  <import as="time" from="@hypit/timeline-author@1"/>')
L.append('  <import as="space" from="@hypit/spatial@1"/>')
L.append('  <import as="fonts" from="@hypit/fontsource@1"/>')
L.append('  <import as="typo" from="@hypit/text-fine@1"/>')
L.append('  <import as="film" from="@hypit/film@1"/>')
L.append('  <import as="html" from="@hypit/html-video@1"/>')
L.append('  <import as="look" source="./look.svs"/>')
L.append("")
L.append(f'  <space:Canvas id="canvas" width="{W}" height="{H}"/>')
L.append(f'  <time:Clock id="clock" frame-rate="{FPS}"/>')
L.append('  <space:Frame id="full" within={canvas.bounds} left="0%" top="0%" right="100%" bottom="100%"/>')
# Caption band: 55%..70% of frame height, clear of IG bottom UI and the app top bar.
L.append('  <space:Frame id="caption-band" within={canvas.bounds} left="4%" top="55%" right="96%" bottom="70%"/>')
L.append("")
L.append("  <!-- Motion: app clips max 3% push-in (centered, blur is baked into pixels); AI still 5%. -->")
L.append('  <visual:Motion id="app-push">')
L.append('    <visual:Pose at="start" scale="1"/>')
L.append('    <visual:Pose at="end" scale="1.03"/>')
L.append("  </visual:Motion>")
L.append('  <visual:Motion id="ai-push">')
L.append('    <visual:Pose at="start" scale="1"/>')
L.append('    <visual:Pose at="end" scale="1.05"/>')
L.append("  </visual:Motion>")
L.append("")

# Media sources
for s in items:
    sid = f"s{s['order']:02d}"
    if s["visual"] == "ai":
        L.append(f'  <text:Value id="{sid}-prompt">{escape(s["ai_prompt_en"])}</text:Value>')
        L.append(f'  <gpt:Image id="{sid}-still" prompt={{{sid}-prompt}} aspect-ratio="9:16" resolution="2K"/>')
        L.append(f'  <mediaop:StillVideo id="{sid}-video" source={{{sid}-still.image}} duration="{frames(s["duration_sec"])}f" clock={{clock}}/>')
        L.append(f'  <mediaop:Normalize id="{sid}-media" source={{{sid}-video.video}} clock={{clock}} video="primary-moving" audio="none" span-authority="video"/>')
    else:
        L.append(f'  <media:Video id="{sid}-file" src="../{s["clip"]}"/>')
        L.append(f'  <mediaop:Normalize id="{sid}-media" source={{{sid}-file}} clock={{clock}} video="primary-moving" audio="none" span-authority="video"/>')
L.append("")

# Timeline: scenes in order with exact durations; end = last scene end.
L.append(f'  <time:Timeline id="program" clock={{clock}} end="{"s%02d" % items[-1]["order"]}.end">')
prev = "start"
for s in items:
    sid = f"s{s['order']:02d}"
    L.append(f'    <time:Window id="{sid}" from="{prev}" for="{frames(s["duration_sec"])}f"/>')
    prev = f"{sid}.end"
L.append("  </time:Timeline>")
L.append("")

L.append('  <visual:Track id="picture" timeline={program.timeline}>')
for s in items:
    sid = f"s{s['order']:02d}"
    motion = "ai-push" if s["visual"] == "ai" else "app-push"
    L.append(f'    <visual:Clip id="{sid}-clip" media={{{sid}-media.media}} during={{program.{sid}}} frame={{full}} z="10" fit="cover" motion={{{motion}}}/>')
L.append("  </visual:Track>")
L.append("")

L.append('  <fonts:Face id="caption-font" package="@fontsource-variable/noto-sans-kr" weight="800" style="normal"/>')
L.append('  <typo:Style id="caption-style" recipe={look.text.caption} font={caption-font}>')
L.append('    <typo:Box target="line" continuity="isolated" color="#000000B3" padding="18 34" radius="22"/>')
L.append('    <typo:Fill color="#FFFFFF"/>')
L.append("  </typo:Style>")
for s in items:
    sid = f"s{s['order']:02d}"
    L.append(
        f'  <typo:Flow id="{sid}-caption" timeline={{program.timeline}} within={{caption-band}} style={{caption-style}} z="40"'
        f' during={{program.{sid}}} padding="0 40" align="center" block-align="center" wrap="none" overflow="shrink" max-lines="1" minimum-scale="0.5">'
        f'{escape(s["caption_ko"])}</typo:Flow>'
    )
L.append("")
L.append('  <film:Film id="main" canvas={canvas.canvas} timeline={program.timeline} appearance={look.film.main}>')
L.append("    <film:Track source={picture.visual}/>")
for s in items:
    L.append(f'    <film:Track source={{s{s["order"]:02d}-caption.visual}}/>')
L.append("  </film:Film>")
L.append('  <html:Video id="final" composition={main.composition} timeline={program.timeline}/>')
L.append("</svml>")

(HERE / "reel.svml").write_text("\n".join(L) + "\n")
print(f"wrote reel.svml: {len(items)} scenes, {frames(items[-1]['end_sec'])} frames")
