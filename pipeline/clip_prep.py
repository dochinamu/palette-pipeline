"""Stage 5a: turn the approved script's app scenes into clips from the app screenshots, blurring other creators' thumbnails and players.

Reads   runs/<run>/script.json (approved), runs/<run>/app.json, runs/<run>/app/<screen>.png
Writes  runs/<run>/render/clips/sNN.mp4 (1080x1920, 30 fps, no audio), runs/<run>/render/scenes.json,
        runs/<run>/render/preview.mp4 (app clips joined, AI scenes as black, no captions; for a quick look)

Stage 5b (Hypit, run in Claude Code on the Mac: /render-reel runs/<run>) adds captions, transitions and the
AI scenes, and renders the reel. Splitting it this way keeps the deterministic part (what is shown, what is
blurred) in code, and gives Hypit only composition.

Usage:
    python -m pipeline.clip_prep --run runs/20261129-course-02
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from pipeline.reels_common import log_stage, read_json, run_dir, settings, write_json

W, H, FPS = 1080, 1920, 30
BLUR = r"boxblur=lr=min(w\,h)/5:lp=3:cr=min(cw\,ch)/5:cp=3"   # radius scales with the box (max is half the box)


def ffmpeg(args: list[str]) -> None:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed: {r.stderr[-800:]}")


def blur_chain(boxes: list[dict], scale: float) -> str:
    """Filter graph: scale to 1080x1920, then blur each box (viewport px * scale)."""
    if not boxes:
        return f"[0:v]scale={W}:{H},fps={FPS}[v]"
    parts = [f"[0:v]scale={W}:{H},fps={FPS},split={len(boxes) + 1}[base]" + "".join(f"[c{i}]" for i in range(len(boxes)))]
    last = "base"
    for i, b in enumerate(boxes):
        x, y = max(0, int(b["x"] * scale)), max(0, int(b["y"] * scale))
        w, h = min(int(b["w"] * scale), W - x), min(int(b["h"] * scale), H - y)
        if w < 4 or h < 4:
            continue
        parts.append(f"[c{i}]crop={w}:{h}:{x}:{y},{BLUR}[b{i}]")
        parts.append(f"[{last}][b{i}]overlay={x}:{y}[o{i}]")
        last = f"o{i}"
    parts.append(f"[{last}]null[v]")
    return ";".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    run = run_dir(args.run)
    script, app = read_json(run / "script.json"), read_json(run / "app.json")
    if "승인**: 20" not in (run / "script.md").read_text(encoding="utf-8"):
        sys.exit("script.md is not approved yet (fill the 승인 line first)")
    scale = W / app["viewport"]["width"]
    out = run / "render" / "clips"
    out.mkdir(parents=True, exist_ok=True)
    screens = app["screens"]

    scenes, blurred = [], 0
    for sc in script["scenes"]:
        dur = round(sc["end_sec"] - sc["start_sec"], 2)
        item = {k: sc[k] for k in ("order", "start_sec", "end_sec", "caption_ko", "visual", "note_ko")}
        item["duration_sec"] = dur
        if sc["visual"] == "ai":
            item["ai_prompt_en"] = sc["ai_prompt_en"]
            scenes.append(item)
            continue
        key = sc["app_screen"]
        if key not in screens:
            sys.exit(f"scene {sc['order']}: app screen {key!r} not in app.json")
        m = screens[key]
        boxes = (m.get("thumb_boxes", []) + m.get("manual_blur", [])) if settings().get("blur_thumbnails", False) else []
        # Playwright's video pads a small frame with grey instead of scaling it, so the sharp screenshot of each
        # screen is the source (found 2026-11-29). Hypit adds motion and transitions on top.
        shot = run / m["screenshot"]
        clip = out / f"s{sc['order']:02d}.mp4"
        graph = blur_chain(boxes, scale) + ";[v]null[vo]"
        ffmpeg(["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.2f}", "-i", str(shot), "-filter_complex", graph,
                "-map", "[vo]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-t", f"{dur:.2f}", str(clip)])
        blurred += len(boxes)
        item.update(app_screen=key, clip=f"render/clips/{clip.name}", screenshot=m["screenshot"], blurred_regions=len(boxes))
        scenes.append(item)

    # quick preview: app clips in order, AI scenes as black frames
    parts = []
    for it in scenes:
        if it.get("clip"):
            parts.append(str(run / it["clip"]))
        else:
            black = out / f"s{it['order']:02d}_placeholder.mp4"
            ffmpeg(["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}:d={it['duration_sec']}", "-c:v", "libx264",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", str(black)])
            parts.append(str(black))
    with tempfile.TemporaryDirectory() as tmp:            # list lives outside the run folder
        lst = Path(tmp) / "concat.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
        ffmpeg(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(run / "render" / "preview.mp4")])

    write_json(run / "render" / "scenes.json", {"run": run.name, "size": [W, H], "fps": FPS, "title_ko": script["title_ko"],
                                                 "post_caption_ko": script["post_caption_ko"], "scenes": scenes})
    log_stage(run, "clip_prep", clips=sum(1 for s in scenes if s.get("clip")), ai_scenes=sum(1 for s in scenes if s["visual"] == "ai"),
              blurred_thumbnails=blurred, total_sec=scenes[-1]["end_sec"])
    print(f"Wrote {sum(1 for s in scenes if s.get('clip'))} clips, render/scenes.json and render/preview.mp4 "
          f"({blurred} thumbnails blurred).")


if __name__ == "__main__":
    main()
