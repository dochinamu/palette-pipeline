"""Generate clone.svml from beats.json (caption copy and segment actions live there).

Re-run: python3 build_svml.py && hypit plan clone.svrun
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
b = json.loads((HERE / "beats.json").read_text())
FPS = 30


def f(sec: float) -> int:
    return round(sec * FPS)


SET_PERSON = (
    "Only a young woman's two hands and forearms are visible, entering the frame from the bottom and right edges. "
    "Natural light skin, short unpainted nails, no rings, no jewelry. No face or body is in frame."
)
SET_SHOT = (
    "A phone held directly overhead looking straight down at a kitchen counter, vertical frame. "
    "A large round light grey plastic cutting board fills the lower middle of the frame with one whole fresh green cabbage on it "
    "and a chef's knife beside it. Upper left: a small cream-colored ceramic rabbit figurine with a round body and short rounded ears, "
    "a plain handmade-looking ornament. Upper right: an empty light wooden bowl. Along the top edge: a dish rack and a patterned "
    "black and white tile backsplash."
)
SET_SETTING = (
    "A small Korean studio-apartment kitchen in the evening under warm indoor ceiling light. "
    "Speckled grey granite-look countertop, pale greens of the cabbage against warm wood and grey. "
    "Lived-in and tidy. No text, no labels, no logos anywhere."
)

VIDEO_CONTRACT = (
    "Real phone footage filmed from a fixed overhead camera looking straight down at the kitchen counter in @image1, "
    "matching its framing, props, countertop, cutting board, bowl, rabbit figurine and warm evening light. "
    "Only hands and forearms appear; no face. Practical real-world home cooking with believable physical causality. "
    "EDIT LANGUAGE: crisp jump cuts between the stages below, camera position locked and identical in every shot. "
    "SOUND: natural sounds only: knife on the cutting board, cabbage leaves rustling, plastic wrap and bag crinkling. "
    "No music, no speech, no voice. "
    "SCREEN AND TEXT HYGIENE: no subtitles, captions, timestamps, floating words, labels, watermarks or logos."
)

L = []
a = L.append
a('<?svml using="@hypit/markup@1"?>')
a("<svml>")
for imp in [
    'as="visual" from="@hypit/visual-track@1"',
    'as="audio" from="@hypit/audio-track@1"',
    'as="text" from="@hypit/text@1"',
    'as="gpt" from="@hypit/gpt-image@1"',
    'as="ugc" source="@hypit/gpt-image-kits/phone-ugc-v1"',
    'as="seedance" from="@hypit/seedance@1"',
    'as="mediaop" from="@hypit/media-operations@1"',
    'as="media" from="@hypit/media@1"',
    'as="time" from="@hypit/timeline-author@1"',
    'as="space" from="@hypit/spatial@1"',
    'as="fonts" from="@hypit/fontsource@1"',
    'as="typo" from="@hypit/text-fine@1"',
    'as="film" from="@hypit/film@1"',
    'as="html" from="@hypit/html-video@1"',
    'as="look" source="./look.svs"',
]:
    a(f"  <import {imp}/>")
a("")
a('  <space:Canvas id="canvas" width="1080" height="1920"/>')
a(f'  <time:Clock id="clock" frame-rate="{FPS}"/>')
a('  <space:Frame id="full" within={canvas.bounds} left="0%" top="0%" right="100%" bottom="100%"/>')
a('  <space:Frame id="watermark-band" within={canvas.bounds} left="10%" top="1.5%" right="90%" bottom="4.5%"/>')
a('  <space:Frame id="title-band" within={canvas.bounds} left="4%" top="42%" right="96%" bottom="54%"/>')
a('  <space:Frame id="time-band" within={canvas.bounds} left="6%" top="49.3%" right="94%" bottom="51.5%"/>')
a('  <space:Frame id="caption-band" within={canvas.bounds} left="4%" top="51.5%" right="96%" bottom="54.5%"/>')
a("")
a("  <!-- One set still (GPT Image 2) keeps the kitchen, props and light consistent across the four video requests. -->")
a(f'  <text:Value id="set-person">{escape(SET_PERSON)}</text:Value>')
a(f'  <text:Value id="set-shot">{escape(SET_SHOT)}</text:Value>')
a(f'  <text:Value id="set-setting">{escape(SET_SETTING)}</text:Value>')
a('  <text:Render id="set-prompt" template={ugc.phone-ugc-v1}>')
a('    <text:Set name="person" text={set-person}/>')
a('    <text:Set name="shot" text={set-shot}/>')
a('    <text:Set name="setting" text={set-setting}/>')
a("  </text:Render>")
a('  <gpt:Image id="set-still" prompt={set-prompt} aspect-ratio="9:16" resolution="2K"/>')
a("")
for s in b["segments"]:
    sid = s["id"]
    a(f'  <text:Value id="{sid}-prompt">{escape(VIDEO_CONTRACT + " " + s["action"])}</text:Value>')
    a(f'  <seedance:ReferenceVideo id="{sid}" model="standard" prompt={{{sid}-prompt}} duration="{s["seconds"]}"'
      f' resolution="1080p" aspect-ratio="9:16" generate-audio="true">')
    a('    <seedance:Reference image={set-still.image} person-reference="false"/>')
    a("  </seedance:ReferenceVideo>")
    a(f'  <mediaop:Normalize id="{sid}-media" source={{{sid}.video}} clock={{clock}} video="primary-moving" audio="default" span-authority="video"/>')
a("")
last = b["segments"][-1]["id"]
a(f'  <time:Timeline id="program" clock={{clock}} end="{last}.end">')
prev = "start"
for s in b["segments"]:
    a(f'    <time:Window id="{s["id"]}" from="{prev}" for="{s["seconds"] * FPS}f"/>')
    prev = f'{s["id"]}.end'
t = b["title"]
a(f'    <time:Window id="title" from="start" for="{f(t["until"] - t["from"])}f"/>')
for i, c in enumerate(b["captions"], 1):
    a(f'    <time:Window id="cap{i:02d}" from="start+{f(c["from"])}f" until="start+{f(c["until"])}f"/>')
a("  </time:Timeline>")
a("")
a('  <visual:Track id="picture" timeline={program.timeline}>')
for s in b["segments"]:
    a(f'    <visual:Clip id="{s["id"]}-pic" media={{{s["id"]}-media.media}} during={{program.{s["id"]}}} frame={{full}} z="10" fit="cover"/>')
a("  </visual:Track>")
a('  <audio:Track id="sound" timeline={program.timeline}>')
for s in b["segments"]:
    a(f'    <audio:Clip id="{s["id"]}-snd" source={{{s["id"]}-media.media}} during={{program.{s["id"]}}}/>')
a("  </audio:Track>")
a("")
a('  <fonts:Face id="hand-ko" package="@fontsource/gaegu" weight="700" style="normal"/>')
a('  <fonts:Face id="soft-ko" package="@fontsource/gowun-dodum" weight="400" style="normal"/>')
a('  <fonts:Face id="emoji" package="@fontsource/noto-color-emoji" weight="400" style="normal"/>')
a('  <media:FontStack id="title-font" primary={hand-ko}><media:Fallback font={emoji}/></media:FontStack>')
a('  <media:FontStack id="caption-font" primary={soft-ko}><media:Fallback font={emoji}/></media:FontStack>')
for sid, rec, font in [("title-style", "title", "title-font"), ("caption-style", "caption", "caption-font"),
                       ("time-style", "time", "caption-font"), ("mark-style", "mark", "title-font")]:
    a(f'  <typo:Style id="{sid}" recipe={{look.text.{rec}}} font={{{font}}}>')
    a('    <typo:Shadow color="#00000080" x="0" y="2" blur="4"/>')
    a('    <typo:Fill color="#FFFFFF"/>')
    a("  </typo:Style>")
a("")
a(f'  <typo:Flow id="watermark" timeline={{program.timeline}} within={{watermark-band}} style={{mark-style}} z="50" during={{program.window}} wrap="none">{escape(b["watermark"])}</typo:Flow>')
a('  <typo:Flow id="title" timeline={program.timeline} within={title-band} style={title-style} z="40" during={program.title}>'
  + "<typo:P>" + "<typo:Break/>".join(escape(x) for x in t["lines"]) + "</typo:P>" + "</typo:Flow>")
tracks = ["picture.visual", "sound.audio", "watermark.visual", "title.visual"]
for i, c in enumerate(b["captions"], 1):
    if c["time"]:
        a(f'  <typo:Flow id="time{i:02d}" timeline={{program.timeline}} within={{time-band}} style={{time-style}} z="40" during={{program.cap{i:02d}}} wrap="none">{escape(c["time"])}</typo:Flow>')
        tracks.append(f"time{i:02d}.visual")
    a(f'  <typo:Flow id="cap{i:02d}" timeline={{program.timeline}} within={{caption-band}} style={{caption-style}} z="40" during={{program.cap{i:02d}}} wrap="none" overflow="shrink" max-lines="1" minimum-scale="0.6">{escape(c["text"])}</typo:Flow>')
    tracks.append(f"cap{i:02d}.visual")
a("")
a('  <film:Film id="main" canvas={canvas.canvas} timeline={program.timeline} appearance={look.film.main}>')
for tr in tracks:
    a(f"    <film:Track source={{{tr}}}/>")
a("  </film:Film>")
a('  <html:Video id="final" composition={main.composition} timeline={program.timeline}/>')
a("</svml>")
(HERE / "clone.svml").write_text("\n".join(L) + "\n")
print(f"wrote clone.svml: {len(b['segments'])} video requests, {sum(s['seconds'] for s in b['segments'])} s")
