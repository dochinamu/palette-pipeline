"""Shared helpers for the reels stages.

Every stage reads and writes files in one run folder (runs/<YYYYMMDD>-<slug>/) and appends a
line to run.json, so a whole reel can be inspected or re-run stage by stage.
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import anthropic

from pipeline.collector import KST
from pipeline.config import ROOT, load_settings


def settings() -> dict:
    return load_settings("reels")


def brand_rules() -> str:
    return (ROOT / "config" / "brand_rules.md").read_text(encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_dir(arg: str) -> Path:
    d = Path(arg)
    if not d.is_absolute():
        d = ROOT / d
    if not d.is_dir():
        sys.exit(f"Run folder not found: {d}")
    return d


# Each stage runs as its own command, so the process start is the stage start. A second log_stage call in the
# same process starts where the previous one ended.
_last_mark = datetime.now(KST)


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def log_stage(run: Path, stage: str, started: datetime | None = None, **info) -> None:
    """Append one record to run.json (who ran what, with which prompt and model, and cost).

    Adds started_at / ended_at / duration_s. `at` stays (= ended_at) so older readers keep working.
    Human review time is logged separately with `python -m pipeline.log_review`.
    """
    global _last_mark
    end = datetime.now(KST)
    start = started or _last_mark
    _last_mark = end
    path = run / "run.json"
    log = read_json(path) if path.exists() else {"run": run.name, "stages": []}
    log["stages"].append({"stage": stage, "at": _iso(end), "started_at": _iso(start), "ended_at": _iso(end),
                          "duration_s": round((end - start).total_seconds(), 1), **info})
    write_json(path, log)


def call_claude(cfg: dict, prompt: str, schema):
    """One structured Claude call, streamed so long answers are allowed and progress shows in the terminal.
    Returns (parsed, usage_dict). Exits on refusal, a cut-off answer or empty output."""
    client = anthropic.Anthropic()
    label = cfg.get("prompt", "Claude")
    print(f"[Claude] Request sent: {label} (model={cfg['model']}, max {cfg.get('max_tokens', 16000):,} tokens)",
          file=sys.stderr, flush=True)
    t0 = time.monotonic()
    last = 0.0
    chars = 0
    with client.messages.stream(
        model=cfg["model"],
        max_tokens=cfg.get("max_tokens", 16000),
        output_config={"effort": cfg["effort"]},
        messages=[{"role": "user", "content": prompt}],
        output_format=schema,
    ) as stream:
        for event in stream:
            delta = getattr(event, "delta", None)
            if getattr(delta, "type", "") == "text_delta":
                chars += len(delta.text)
            now = time.monotonic()
            if now - last >= 2:
                state = "Writing" if chars else "Thinking"
                print(f"\r[Claude] {state}... {int(now - t0)}s, {chars:,} chars", end="", file=sys.stderr, flush=True)
                last = now
        resp = stream.get_final_message()
    print(f"\r[Claude] Done: {int(time.monotonic() - t0)}s, {chars:,} chars          ", file=sys.stderr, flush=True)
    usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    if resp.stop_reason == "max_tokens":
        sys.exit(f"Claude's answer was cut off at max_tokens. Raise max_tokens in config (usage={usage})")
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        sys.exit(f"Claude returned no usable output (stop_reason={resp.stop_reason}, usage={usage})")
    return resp.parsed_output, usage
