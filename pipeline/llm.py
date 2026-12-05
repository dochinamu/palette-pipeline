"""Where the pipeline's Claude calls go: the owner's Claude subscription (Claude Code, `claude -p`) or the API key.

Owner 2026-12-06 00:58: use the Max plan's usage instead of API credits where possible.
- CLAUDE_CODE_OAUTH_TOKEN set (from `claude setup-token`, GitHub Secret of the same name): calls run through the
  Claude Code CLI in print mode with --json-schema, from an empty temporary folder, with no tools except Read for
  images (the folder is empty otherwise), and a short system prompt of our own. They count against the subscription's limits.
- Otherwise, or if the CLI call fails and ANTHROPIC_API_KEY is set: the API (pipeline.reels_common.call_claude,
  tools.claude_vision.call_with_images), billed per token.
Both return (parsed pydantic object, usage dict); usage carries "via" so run.json shows which one paid.
Docs read 2026-12-06: code.claude.com/docs/en/headless (structured_output field, --bare does not read OAuth, so not
used), cli-reference (--json-schema, --tools, --effort, --no-session-persistence).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SYSTEM = ("You are one role in a small marketing team's automated pipeline. Follow the user's instructions exactly and "
          "answer only through the structured output. Do not ask questions.")

MODEL_ALIAS = {"claude-opus-5-5": "opus", "claude-sonnet-5-5": "sonnet", "claude-haiku-5-5": "haiku"}


def _use_cli() -> bool:
    return bool(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")) and shutil.which("claude") is not None


def cli_call(cfg: dict, prompt: str, schema, images: list | None = None, timeout: int = 900, runner=subprocess.run):
    """One `claude -p` call with a JSON schema. Images are copied into the temporary folder and read with Read."""
    with tempfile.TemporaryDirectory(prefix="pp_llm_") as tmp:
        names = []
        for k, img in enumerate(images or []):
            dst = Path(tmp) / f"image_{k + 1}{Path(img).suffix or '.png'}"
            shutil.copy(img, dst)
            names.append(dst.name)
        if names:
            prompt = ("First open these images with the Read tool, in this order: " + ", ".join(names)
                      + ". They are the images the instructions below refer to.\n\n" + prompt)
        cmd = ["claude", "-p", "--output-format", "json", "--no-session-persistence",
               "--json-schema", json.dumps(schema.model_json_schema()),
               "--model", MODEL_ALIAS.get(cfg["model"], cfg["model"]), "--effort", cfg.get("effort", "medium"),
               "--system-prompt", SYSTEM, "--max-turns", str(4 + len(names)),
               "--tools", "Read", "--allowedTools", "Read", "--permission-mode", "dontAsk"]   # Read only, in an empty folder
        r = runner(cmd, input=prompt, capture_output=True, text=True, cwd=tmp, timeout=timeout,
                   env={k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"})   # never bill the API key here
    try:
        out = json.loads(r.stdout or "{}")
    except ValueError:
        out = {}
    if r.returncode != 0 or out.get("is_error") or "structured_output" not in out:
        raise RuntimeError(f"claude -p failed (exit {r.returncode}, subtype {out.get('subtype')}): "
                           f"{(out.get('result') or r.stderr or '')[:300]}")
    u = out.get("usage") or {}
    usage = {"input_tokens": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
             + u.get("cache_creation_input_tokens", 0), "output_tokens": u.get("output_tokens", 0),
             "via": "claude_code_subscription", "est_cost_usd": out.get("total_cost_usd")}
    return schema.model_validate(out["structured_output"]), usage


def _api(cfg, prompt, schema, images):
    if images:
        from tools.claude_vision import call_with_images
        parsed, usage = call_with_images(cfg, prompt, images, schema)
    else:
        from pipeline.reels_common import call_claude
        parsed, usage = call_claude(cfg, prompt, schema)
    return parsed, {**usage, "via": "api_key"}


def call(cfg: dict, prompt: str, schema):
    """Text call: same signature as pipeline.reels_common.call_claude."""
    return call_with_images(cfg, prompt, [], schema)


def call_with_images(cfg: dict, prompt: str, images: list, schema):
    """Same signature as tools.claude_vision.call_with_images."""
    if _use_cli():
        try:
            return cli_call(cfg, prompt, schema, images)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                sys.exit(f"Claude Code(구독)로 부르지 못했고 API 키도 없어요: {e}")
            print(f"  구독 호출 실패, API 키로 다시 부름: {e}")
    return _api(cfg, prompt, schema, images)
