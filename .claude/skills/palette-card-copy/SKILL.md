---
name: palette-card-copy
description: Write or fix Palette Kitchen Instagram card copy (kicker, headline, sub line, caption) in the owner's card-news voice. Use when the owner asks to write, rewrite or check a card or its caption, or when editing card fields in a week's plan.json.
---
# 팔레트키친 인스타 카드 문구

1. Read `config/card_voice.md` (the owner's voice guide and reference headlines) and look at the screenshots in
   `docs/references/card_voice/`. Read `config/brand_rules.md` "Never" and `config/experiment.yaml` week_plan.avoid_words.
2. If the card belongs to a week, read `runs/week-<date>/plan.json` for that post: its condition (problem or feature),
   its Threads text (the card carries the same angle) and the kicker and caption last line already used for that
   condition that week (keep them the same, they are held constant in the experiment).
3. Write kicker, headline (two lines, about 11 Korean characters per line at most, one *highlighted* phrase), sub line
   and a two-line 해요체 caption ending with the condition's profile-link line. Borrow the reference patterns, never a
   reference sentence. No 음슴체, no slang, no !, ·, —, no avoid_words, no menu the app did not produce.
4. Put the fields into plan.json, run `.venv/bin/python -m pipeline.week_plan --render runs/week-<date>` and make sure
   the "규칙 점검" line for that post shows nothing. If photos exist, render the card
   (`.venv/bin/python tools/render_cards.py runs/week-<date>/cards.json runs/week-<date>/cards`) and look at it:
   the headline must stay within three lines.
5. If the owner corrects the voice, add the before and after to "Our examples" in `config/card_voice.md`, so the next
   week's drafts learn it, and note it in docs/worklog.md.
