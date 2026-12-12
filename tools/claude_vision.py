"""One structured Claude call with images (screenshots, video stills), like pipeline.reels_common.call_claude.

Used by pipeline/x_director.py (shot list from a screenshot) and tools/x_post.py (video check). Returns (parsed, usage).
"""
import base64
import sys
from pathlib import Path


def image_block(path) -> dict:
    p = Path(path)
    mt = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return {"type": "image", "source": {"type": "base64", "media_type": mt,
                                        "data": base64.b64encode(p.read_bytes()).decode()}}


def call_with_images(cfg: dict, prompt: str, images: list, schema):
    import anthropic
    client = anthropic.Anthropic()
    content = [image_block(i) for i in images] + [{"type": "text", "text": prompt}]
    resp = client.messages.parse(model=cfg["model"], max_tokens=cfg.get("max_tokens", 8000),
                                 output_config={"effort": cfg["effort"]},
                                 messages=[{"role": "user", "content": content}], output_format=schema)
    usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        sys.exit(f"Claude returned no usable output (stop_reason={resp.stop_reason}, usage={usage})")
    return resp.parsed_output, usage
