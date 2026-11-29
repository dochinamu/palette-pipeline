"""Stage 3a: download the chosen reference Short so Hypit can clone it.

Reads   runs/<run>/format.json (chosen video), or --url
Writes  runs/<run>/reference/source.mp4 and reference/info.json (git-ignored: used only as Hypit's reference;
        the reel never contains the original frames or audio)

Runs on the Mac (YouTube's video servers are not reachable from Claude's workspace):
    uv pip install --python .venv/bin/python yt-dlp     # once
    python -m pipeline.fetch_reference --run runs/20261129-course-02
"""
import argparse
import sys
from datetime import datetime

from pipeline.collector import KST
from pipeline.reels_common import log_stage, read_json, run_dir, write_json


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--url", help="override the chosen video")
    args = ap.parse_args()
    run = run_dir(args.run)
    url = args.url or read_json(run / "format.json")["chosen"]["url"]
    try:
        import yt_dlp
    except ImportError:
        sys.exit("yt-dlp is not installed: uv pip install --python .venv/bin/python yt-dlp")
    ref = run / "reference"
    ref.mkdir(exist_ok=True)
    opts = {"outtmpl": str(ref / "source.%(ext)s"), "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
            "merge_output_format": "mp4", "quiet": True, "no_warnings": True, "overwrites": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    meta = {"url": url, "title": info.get("title"), "uploader": info.get("uploader"), "duration": info.get("duration"),
            "width": info.get("width"), "height": info.get("height"), "file": "reference/source.mp4",
            "downloaded_at": datetime.now(KST).isoformat(timespec="seconds"),
            "use": "reference for Hypit cloning only; not committed, original frames and audio are not used in the reel"}
    write_json(ref / "info.json", meta)
    log_stage(run, "fetch_reference", url=url, duration=meta["duration"], size=f"{meta['width']}x{meta['height']}")
    print(f"Saved {meta['title']} ({meta['duration']}s) to {ref / 'source.mp4'}")


if __name__ == "__main__":
    main()
