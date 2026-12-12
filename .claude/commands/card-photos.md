---
description: v2. Make the week's card photos with Higgsfield and render the Instagram photo cards (no posting).
argument-hint: runs/week-<date> [post id, e.g. 1202-problem]
---
Make card photos and cards for the week folder in `$ARGUMENTS` (first word). If a second word is given, do only that post.

1. Read `<week>/plan.json`, `<week>/photo_prompts.md` and `prompts/card_photo_v2.md` (the checks at the bottom).
   If plan.json or photo_prompts.md is missing, stop and say: run `python -m pipeline.week_plan --render <week>` first.
2. Web reference for dishes the image model may not know (owner, 2026-12-05). For each photo still to make, if the
   dish is not a common Korean home dish (a new or foreign name, e.g. 시오콘부치즈두부), search the web for at least three
   photos or recipes of it and list only the features they share: the ingredient forms, toppings, colors, texture
   and how it is served. Write those features into that card's `photo_dish` in plan.json in English, re-run
   `python -m pipeline.week_plan --render <week>`, and show the owner the new description with the source links.
   Never pass a web photo to the image model, never copy one photo's plate, angle or composition (the scene stays
   the one from photo_prompts.md), and never save or use a web photo in a card. Put the source links in
   `<week>/photos/<id>.prompt.txt` with the prompt.
3. For each photo heading in photo_prompts.md (the cover `photos/<id>.png`, and meal cards `photos/<id>_<n>.png`)
   whose file does not exist yet, list the image you will generate with the Higgsfield
   MCP tools (model, size 4:5, one image each) and the credit cost Higgsfield reports. Also check the account's
   remaining credits with the Higgsfield balance tool and show the total estimated cost next to the remaining
   balance (owner, 2026-12-13). If the balance is lower than the total, say so before asking. Stop and wait for the
   owner's approval in chat. If the Higgsfield tools are not available, stop and say so. Pick the cheapest image model that
   gives a natural photo; never a pricier one without asking.
4. After approval, generate one image per post with the filled prompt from photo_prompts.md, exactly as written.
   Save it as `<week>/photos/<id>.png` (convert to PNG if needed) and keep the prompt and model in
   `<week>/photos/<id>.prompt.txt`.
5. Do not grade your own images (owner, 2026-12-05). Hand the new images to the `photo-checker` subagent
   (.claude/agents/photo-checker.md): for each, the image path, `<week>/photos/<id>.prompt.txt`, the kind of card
   (cover, meal card, other) and its card text from plan.json, plus the other photos of the same carousel.
   Show the owner its verdict for each image as it returned it. If you disagree, say so beside it; do not overrule it.
   Regenerate an image only after the owner says so (it costs credits again).
6. Render the cards: `.venv/bin/python tools/render_cards.py <week>/cards.json <week>/cards --only <post id>` for each post
   whose photo exists (each post is a carousel: cover, text cards, last card; files listed in plan.json posts[].carousel)
   The renderer stops if a card breaks the owner's text rules. Show the contact sheet or the cards.
7. Append one line per generated image to `<week>/run.json` "stages" (post id, model, credits, pass/fail) and a short entry
   to docs/worklog.md. Do not post anything. Posting is `python -m tools.publish <week> --carousel-post <id>`
   and `python -m tools.threads_post <week> --post <id>`, run by the owner.
