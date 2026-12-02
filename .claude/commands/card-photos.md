---
description: v2. Make the week's card photos with Higgsfield and render the Instagram photo cards (no posting).
argument-hint: runs/week-<date> [post id, e.g. 1202-problem]
---
Make card photos and cards for the week folder in `$ARGUMENTS` (first word). If a second word is given, do only that post.

1. Read `<week>/plan.json`, `<week>/photo_prompts.md` and `prompts/card_photo_v1.md` (the checks at the bottom).
   If plan.json or photo_prompts.md is missing, stop and say: run `python -m pipeline.week_plan --render <week>` first.
2. For each post whose `<week>/photos/<id>.png` does not exist yet, list the image you will generate with the Higgsfield
   MCP tools (model, size 4:5, one image each) and the credit cost Higgsfield reports. Stop and wait for the owner's
   approval in chat. If the Higgsfield tools are not available, stop and say so. Pick the cheapest image model that
   gives a natural photo; never a pricier one without asking.
3. After approval, generate one image per post with the filled prompt from photo_prompts.md, exactly as written.
   Save it as `<week>/photos/<id>.png` (convert to PNG if needed) and keep the prompt and model in
   `<week>/photos/<id>.prompt.txt`.
4. Look at every image yourself and apply the checks from prompts/card_photo_v1.md (odd chopsticks or bowls, restaurant
   plating, text or logos, bottom third busy). For each image say pass or fail and why. Regenerate a failed one only after
   the owner says so (it costs credits again).
5. Render the cards: `.venv/bin/python tools/render_cards.py <week>/cards.json <week>/cards --only <post id>` for each post
   whose photo exists (each post is a carousel: cover, text cards, last card; files listed in plan.json posts[].carousel)
   The renderer stops if a card breaks the owner's text rules. Show the contact sheet or the cards.
6. Append one line per generated image to `<week>/run.json` "stages" (post id, model, credits, pass/fail) and a short entry
   to docs/worklog.md. Do not post anything. Posting is `python -m tools.publish <week> --carousel-post <id>`
   and `python -m tools.threads_post <week> --post <id>`, run by the owner.
