"""Write edit.svml / edit_look.svs / edit.svrun for the 10-shot short edit.

    python3 build_edit.py          -> edit.svml        silent, plain shadowed captions (render/reel_short.mp4)
    python3 build_edit.py audio    -> edit_audio.svml  clip sound with 0.1 s fades at every cut, outlined captions
                                                       (render/reel_short_audio.mp4)

Inputs: edit_plan.json (cuts, captions, end card, layout measured from the reference)
        ../design_tokens.json (colors and fonts shared with the card news)
Compose only: local clips, no model calls, no reference media.
"""
import json
import sys
import shutil
from pathlib import Path

HERE = Path(__file__).parent
AUDIO = len(sys.argv) > 1 and sys.argv[1] == "audio"
NAME = "edit_audio" if AUDIO else "edit"
FADE = "3f"  # 0.1 s at 30 fps
AUDIO_SEL = "default" if AUDIO else "none"
plan = json.loads((HERE / "edit_plan.json").read_text())
tok = json.loads((HERE.parent / "design_tokens.json").read_text())
C, F, SZ = tok["colors"], tok["fonts"], tok["sizes_px_at_1080w"]
REPO = HERE.parents[2]
# Overlay captions keep the clone's fonts (matched to the reference); the end card uses the shared card fonts.
OVERLAY = {"heading": {"package": "@fontsource/gaegu", "weight": 700},
           "body": {"package": "@fontsource/gowun-dodum", "weight": 400},
           "emoji": {"package": "@fontsource/noto-color-emoji", "weight": 400}}
FONT_DIR = HERE / "assets" / "fonts"
FONT_DIR.mkdir(parents=True, exist_ok=True)
for f in F.values():
    shutil.copy2(REPO / f["file"], FONT_DIR / Path(f["file"]).name)
L = plan["overlay_layout_from_reference"]
H = 1920


def pct(px):
    return f"{px / H * 100:.3f}%"


def band(fid, top, bottom, left="4%", right="96%"):
    return (f'  <space:Frame id="{fid}" within={{canvas.bounds}} left="{left}" '
            f'top="{pct(top)}" right="{right}" bottom="{pct(bottom)}"/>')


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


out = []
w = out.append
w('<?svml using="@hypit/markup@1"?>')
w("<svml>")
for a, m in [("visual", "@hypit/visual-track@1"), ("audio", "@hypit/audio-track@1"), ("media", "@hypit/media@1"), ("asset", "@hypit/media@1"),
             ("mediaop", "@hypit/media-operations@1"), ("time", "@hypit/timeline-author@1"),
             ("space", "@hypit/spatial@1"), ("fonts", "@hypit/fontsource@1"),
             ("typo", "@hypit/text-fine@1"), ("film", "@hypit/film@1"), ("html", "@hypit/html-video@1")]:
    w(f'  <import as="{a}" from="{m}"/>')
w('  <import as="look" source="./edit_look.svs"/>')
w("")
w('  <space:Canvas id="canvas" width="1080" height="1920"/>')
w('  <time:Clock id="clock" frame-rate="30"/>')
w('  <space:Frame id="full" within={canvas.bounds} left="0%" top="0%" right="100%" bottom="100%"/>')
w(band("watermark-band", *L["watermark_band"], left="10%", right="90%"))
w(band("clock-band", *L["clock_band"]))
w(band("caption-band", *L["caption_band"]))
w(band("title-band", *L["title_band"]))
w(band("end-heading-band", 600, 760, left="8%", right="92%"))
w(band("end-step1-band", 830, 920, left="12%", right="92%"))
w(band("end-step2-band", 930, 1020, left="12%", right="92%"))
w(band("end-step3-band", 1030, 1120, left="12%", right="92%"))
w(band("end-mark-band", 1640, 1720, left="10%", right="90%"))
w("")

# Local generated clips (Higgsfield, already paid). Silent variant drops their sound with audio="none".
shots = []
for p in plan["pieces"]:
    if p["shot"] not in shots:
        shots.append(p["shot"])
for s in shots:
    sid = s.replace("_", "-")
    w(f'  <media:Video id="{sid}-file" src="./assets/clips/{s}.mp4"/>')
    w(f'  <mediaop:Normalize id="{sid}-media" source={{{sid}-file}} clock={{clock}} '
      f'video="primary-moving" audio="{AUDIO_SEL}" span-authority="video"/>')
w("")

ec = plan["end_card"]
end_from, end_len = ec["from"], ec["for"]
w(f'  <time:Timeline id="program" clock={{clock}} end="start+{end_from + end_len}f">')
for i, p in enumerate(plan["pieces"]):
    w(f'    <time:Window id="p{i:02d}" from="start+{p["from"]}f" until="start+{p["until"]}f"/>')
for c in plan["captions"]:
    w(f'    <time:Window id="cap{c["n"]:02d}" from="start+{c["from"]}f" until="start+{c["until"]}f"/>')
w(f'    <time:Window id="footage" from="start" until="start+{end_from}f"/>')
w(f'    <time:Window id="endcard" from="start+{end_from}f" until="end"/>')
for k, d in enumerate(ec["step_delay"], 1):
    w(f'    <time:Window id="step{k}" from="start+{end_from + d}f" until="end"/>')
w("  </time:Timeline>")
w("")

w('  <visual:Track id="picture" timeline={program.timeline}>')
for i, p in enumerate(plan["pieces"]):
    sid = p["shot"].replace("_", "-")
    w(f'    <visual:Clip id="pic{i:02d}" media={{{sid}-media.media}} during={{program.p{i:02d}}} '
      f'frame={{full}} z="10" fit="cover">')
    w(f'      <visual:Map target-at="start" source-at="start+{p["src"]}f" rate="1"/>')
    w("    </visual:Clip>")
w("  </visual:Track>")
w("")
if AUDIO:
    # Generated natural sound of each clip, sampled from the same in-point as its picture.
    # Every cut gets a short fade-in/out so the sound does not click at the boundary. End card is silent.
    w('  <audio:Track id="sound" timeline={program.timeline}>')
    for i, p in enumerate(plan["pieces"]):
        sid = p["shot"].replace("_", "-")
        w(f'    <audio:Clip id="snd{i:02d}" source={{{sid}-media.media}} during={{program.p{i:02d}}} '
          f'fade-in="{FADE}" fade-out="{FADE}">')
        w(f'      <audio:Map target-at="start" source-at="start+{p["src"]}f" rate="1"/>')
        w("    </audio:Clip>")
    w("  </audio:Track>")
    w("")


def face(fid, f):
    return (f'  <fonts:Face id="{fid}" package="{f["package"]}" weight="{f["weight"]}" style="normal"/>')


w(face("heading-face", OVERLAY["heading"]))
w(face("body-face", OVERLAY["body"]))
w(face("emoji-face", OVERLAY["emoji"]))
for key in ("heading", "body", "logo"):
    f = F[key]
    w(f'  <asset:Font id="end-{key}-face" src="./assets/fonts/{Path(f["file"]).name}" weight="{f["weight"]}" style="normal"/>')
    w(f'  <media:FontStack id="end-{key}-font" primary={{end-{key}-face}}/>')
w('  <media:FontStack id="heading-font" primary={heading-face}><media:Fallback font={emoji-face}/></media:FontStack>')
w('  <media:FontStack id="body-font" primary={body-face}><media:Fallback font={emoji-face}/></media:FontStack>')


def style(sid, recipe, font, color, shadow=True, outline=False):
    w(f'  <typo:Style id="{sid}" recipe={{look.text.{recipe}}} font={{{font}}}>')
    if outline:
        # Readability over pale cabbage: dark outline in the app foreground color plus a weak shadow.
        o = tok["caption_outline"]
        w(f'    <typo:Shadow color="{o["shadow"]}" x="0" y="{o["shadow_y"]}" blur="{o["shadow_blur"]}"/>')
        w(f'    <typo:Stroke color="{C["ink"]}" width="{o["width"]}" placement="outside"/>')
    elif shadow:
        w(f'    <typo:Shadow color="{C["on_video_shadow"]}" x="0" y="2" blur="4"/>')
    w(f'    <typo:Fill color="{color}"/>')
    w("  </typo:Style>")


style("title-style", "title", "heading-font", C["on_video"], outline=AUDIO)
style("caption-style", "caption", "body-font", C["on_video"], outline=AUDIO)
style("clock-style", "clock", "body-font", C["on_video"], outline=AUDIO)
style("mark-style", "mark", "heading-font", C["on_video"])
style("end-heading-style", "endheading", "end-heading-font", C["accent"], shadow=False)
style("end-step-style", "endstep", "end-body-font", C["ink"], shadow=False)
style("end-mark-style", "endmark", "end-logo-font", C["accent"], shadow=False)
w("")

tracks = ["picture"]
audio_tracks = ["sound"] if AUDIO else []


def flow(fid, frame, st, during, body, extra=""):
    w(f'  <typo:Flow id="{fid}" timeline={{program.timeline}} within={{{frame}}} style={{{st}}} '
      f'z="40" during={{program.{during}}}{extra}>{body}</typo:Flow>')
    tracks.append(fid)


one = ' wrap="none" overflow="shrink" max-lines="1" minimum-scale="0.6"'
flow("watermark", "watermark-band", "mark-style", "footage", "@palettekitch.en", ' wrap="none"')
for c in plan["captions"]:
    n = f'{c["n"]:02d}'
    if "title" in c:
        a, b = (esc(x) for x in c["title"])
        flow("title", "title-band", "title-style", f"cap{n}", f"<typo:P>{a}<typo:Break/>{b}</typo:P>",
             ' wrap="none" overflow="shrink" max-lines="2" minimum-scale="0.7"')
    else:
        flow(f"clock{n}", "clock-band", "clock-style", f"cap{n}", esc(c["clock"]), ' wrap="none"')
        flow(f"cap{n}", "caption-band", "caption-style", f"cap{n}", esc(c["text"]), one)
flow("end-heading", "end-heading-band", "end-heading-style", "endcard", esc(ec["heading"]), one)
for k, s in enumerate(ec["steps"], 1):
    flow(f"end-step{k}", f"end-step{k}-band", "end-step-style", f"step{k}", esc(s),
         one + ' align="start"')
flow("end-mark", "end-mark-band", "end-mark-style", "endcard", esc(tok["handle"]), ' wrap="none"')
w("")

w('  <film:Film id="main" canvas={canvas.canvas} timeline={program.timeline} appearance={look.film.main}>')
for t in tracks:
    w(f"    <film:Track source={{{t}.visual}}/>")
for t in audio_tracks:
    w(f"    <film:Track source={{{t}.audio}}/>")
w("  </film:Film>")
w('  <html:Video id="final" composition={main.composition} timeline={program.timeline}/>')
w("</svml>")
(HERE / f"{NAME}.svml").write_text("\n".join(out) + "\n")

look = f"""<?svml using="@hypit/recipe@1"?>
<sheet version="1">
  text.title {{ size: {L["size_title"]}; weight: {OVERLAY["heading"]["weight"]}; }}
  text.caption {{ size: {L["size_caption"]}; weight: {OVERLAY["body"]["weight"]}; }}
  text.clock {{ size: {L["size_clock"]}; weight: {OVERLAY["body"]["weight"]}; }}
  text.mark {{ size: {L["size_watermark"]}; weight: {OVERLAY["heading"]["weight"]}; }}
  text.endheading {{ size: {SZ["end_heading"]}; weight: {F["heading"]["weight"]}; }}
  text.endstep {{ size: {SZ["end_step"]}; weight: {F["body"]["weight"]}; }}
  text.endmark {{ size: {SZ["end_mark"]}; weight: {F["logo"]["weight"]}; }}
  film.main {{ background: {C["bg"]}; }}
</sheet>
"""
(HERE / "edit_look.svs").write_text(look)
(HERE / f"{NAME}.svrun").write_text(
    '<?svml using="@hypit/markup/run@1"?>\n<svrun version="1">\n'
    f'  <author source="./{NAME}.svml"/>\n  <target output="final.video"/>\n</svrun>\n')
print(f"wrote {NAME}.svml, edit_look.svs, {NAME}.svrun")
