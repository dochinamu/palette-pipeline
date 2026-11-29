---
description: Stage 5b. Render a Palette Kitchen reel with Hypit from a prepared run folder (no posting).
argument-hint: runs/<run>
---
Render the Instagram Reel for the run folder `$ARGUMENTS` with Hypit. This is stage 5b of the palette-pipeline (see docs/tasks/render_hypit.md). Follow these steps in order and stop after step 6.

1. Read `$ARGUMENTS/render/scenes.json` and `config/brand_rules.md`. If `scenes.json` is missing, stop and say: run `python -m pipeline.clip_prep --run $ARGUMENTS` first.
2. Make sure the Hypit skill is available. If `/hypit` is not installed, run `npx skills add hypit-ai/hypit -g`, then let the skill prepare its executable. Node 22.15+ and pnpm are required; if they are missing, stop and report what is missing instead of installing system software.
3. Model provider for generated scenes: HiAPI. The key is `HIAPI_API_KEY` in this repo's `.env`. Load it into the environment for Hypit; never print, echo, log, or commit the key. Use an image model (GPT Image 2 preferred) for AI scenes. Do not call video, voice, music, or transcription models; this reel has no voice-over and no music (music is added in Instagram).
4. Build the Hypit project in `$ARGUMENTS/hypit/` (keep the .svml source and any assets there so the render can be re-run). Use `/hypit` without a reference video: describe the composition from scenes.json. Rules:
   - Output 1080x1920, 30 fps, H.264 MP4, total length equal to the last scene's `end_sec`.
   - Scenes in the given order with the given durations. Each app scene uses its `clip` file exactly as provided. These clips are already blurred where other creators' thumbnails or players appear. Never crop, zoom, or reframe in a way that reveals or removes a blurred area, and never add other footage.
   - Gentle motion on app clips is fine (slow push-in up to 5%), and simple cuts or quick slide transitions between scenes.
   - AI scenes (`visual` = "ai"): generate one still from `ai_prompt_en` at 9:16 with HiAPI, then animate it with a slow push-in. No text, people, or logos inside the image.
   - Captions: each scene's `caption_ko` exactly as written, one line, Korean sans-serif, bold, white text with a dark outline or a solid dark pill behind it, centered horizontally, placed between 55% and 70% of the frame height (clear of Instagram's bottom UI and the app's top bar). Show it for the whole scene. Do not add, translate, or reword captions, and add no other on-screen text.
   - No exclamation marks, middle dots, or long dashes anywhere you add text (you should add none).
5. Render to `$ARGUMENTS/render/reel.mp4`. Then check it with ffprobe (size, fps, duration) and extract one frame per scene to `$ARGUMENTS/render/reel_frames.jpg` (a horizontal strip). Look at the frames yourself and confirm: every caption matches scenes.json, every blurred area is still blurred, the AI scene shows only raw cabbage or the stated subject.
6. Write `$ARGUMENTS/render/hypit_notes.md` (Korean): what Hypit did, which model calls were made and their cost or credits, anything you could not follow and why, and the check results from step 5. Append one entry to `$ARGUMENTS/run.json` under "stages": {"stage": "render_hypit", "at": <ISO time KST>, "tool": "hypit", "models": [...], "output": "render/reel.mp4", "checks_passed": true|false, "notes": "render/hypit_notes.md"}.

Do not post to Instagram or anywhere else. Do not edit scenes.json, script.json, or app.json.
