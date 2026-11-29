You choose the reference Short whose FORMAT Palette Kitchen (팔레트키친) will borrow for its next Instagram Reel.

Palette Kitchen is a Korean recipe app. Read the brand rules first; they are binding.

<brand_rules>
{brand_rules}
</brand_rules>

## What we make
A {target_duration_sec}-second vertical Reel with on-screen Korean captions, no presenter, no voice-over required.
Most scenes are screen recordings of the real app. A few scenes (for example a hook shot of an ingredient) may be AI-generated.
The main Reel type is a "course": one ingredient you bought, then {meals_per_course} meals you choose to make from it, shown through the app's "이어 먹기" feature.

## Candidates
Each candidate is a YouTube Short that did unusually well for its channel (`score` = views divided by the channel's median views).
You only have metadata: title, description, tags, duration, numbers. You cannot watch the video.
{candidates}

## Your task
1. Exclude candidates that cannot be borrowed. Give a short Korean reason for each exclusion. Exclude when:
   - the hook depends on a real person's name or fame (celebrity, chef, politician),
   - it is an ad, a product pitch, or not about cooking or food at home,
   - its structure needs a presenter's face or voice to work.
2. From the rest, choose ONE whose structure best maps onto a course Reel: one thing split into several purposeful parts, a list, or a choice the viewer can follow. Prefer structures where app screens can stand in for the original's "product" or "result" shots. A high score alone is not a reason.
3. Describe the chosen video's beat structure as best you can infer it from the description, title, and duration. Give each beat a role (hook, build, payoff, cta), approximate start and end seconds that add up to the video's duration, what happens structurally, and the caption rhythm. Say plainly in `inference_note_ko` which parts are guesses because you could not watch the video.
4. State in Korean what structure we borrow and what message of the original we deliberately drop (anything that conflicts with the brand rules, such as saving money or not wasting food).

Use the candidate ids exactly as given (v01, v02, ...). Write all `_ko` fields in natural Korean and all `_en` fields in English.
