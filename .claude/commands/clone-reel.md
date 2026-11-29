---
description: Stage 5 (clone mode). Clone the reference Short with Hypit following the approved clone brief (no posting).
argument-hint: runs/<run>
---
Clone the reference Short for the run folder `$ARGUMENTS` with Hypit, following the approved clone brief. Stop after step 6.

1. Read `$ARGUMENTS/clone_brief.json`, `$ARGUMENTS/clone_brief.md`, `$ARGUMENTS/app.json` and `config/brand_rules.md`.
   If the 승인 line in clone_brief.md is still "(날짜, 고친 곳, 이유)", stop: the brief is not approved yet.
   If `$ARGUMENTS/reference/source.mp4` is missing, stop and say: run `python -m pipeline.fetch_reference --run $ARGUMENTS` first.
2. Hypit is installed globally (skill and @hypit/hypit CLI); FFmpeg is installed. Read `generator` in config/reels.yaml.
   - `higgsfield_mcp` (current): generate the footage yourself with the Higgsfield MCP tools connected to this Claude Code
     (`claude mcp add --transport http --scope user higgsfield https://mcp.higgsfield.ai/mcp`). Save every generated image and
     clip into `$ARGUMENTS/hypit_clone/assets/` with the prompt used, and give them to Hypit as existing material so Hypit
     makes no paid model calls. If the Higgsfield tools are not available, stop and say so.
   - `hiapi`: Hypit calls models through HiAPI with `HIAPI_API_KEY` from this repo's `.env`, loaded at run time only.
   Never print, log, or commit any key or token.
3. Make the project in `$ARGUMENTS/hypit_clone/` and run `/hypit` with the brief's `hypit_instruction_en` as the request.
   Keep the .svml source and generated assets there so the render can be re-run.
   - Keep everything as in the reference: shots and order, framing, hand movements, pacing, captions with their wording,
     look and placement, overall feel. Change only the items in the brief's `swaps`, nothing else.
   - If the brief lists app screens to insert (older briefs), use the screenshots from app.json as they are; current briefs have none.
   - Regenerate every shot with generation models. The output must not contain the reference video's frames or audio.
     Generated natural sounds are fine if the video model makes them; otherwise leave it silent (music is added in Instagram).
   - 1080x1920, 30 fps, H.264, total length within 3 seconds of the reference.
3b. If the swaps include rewriting captions, write `$ARGUMENTS/hypit_clone/captions.md`: a table with time, the original
   caption, and ours (same information, order, placement, length and rhythm; Korean 해요체; no !, ·, or —; our own emoji).
   Show the table and wait for the owner's approval in chat before any paid build. Record the approval at the bottom of the file.
4. Before generating anything that costs money or credits: with Hypit, run `hypit plan`; with Higgsfield, list the shots you will
   generate, the model and settings for each, and the credit cost Higgsfield reports. Stop and wait for the owner's approval of that
   list in chat. Prefer the cheapest Seedance tier that fits; never pick a pricier tier without asking.
5. Render to `$ARGUMENTS/render/reel_clone.mp4`. Check with ffprobe, and extract one frame every 2 seconds into
   `$ARGUMENTS/render/reel_clone_frames.jpg`. Look at the frames yourself next to the same moments of the reference and
   confirm: everything matches the reference except the swaps, every swap was applied, nothing from the original video's
   frames was pasted in.
6. Write `$ARGUMENTS/render/hypit_clone_notes.md` (Korean): what Hypit did, model calls and cost or credits, what differs
   from the reference and why, check results. Append to `$ARGUMENTS/run.json` "stages":
   {"stage": "render_clone", "at": <ISO time KST>, "tool": "hypit", "generator": "higgsfield_mcp|hiapi", "models": [...],
    "paid_requests": N, "credits_or_usd": <as reported>,
    "output": "render/reel_clone.mp4", "checks_passed": true|false, "notes": "render/hypit_clone_notes.md"}.

Do not post anywhere. Do not edit clone_brief.json or app.json.
