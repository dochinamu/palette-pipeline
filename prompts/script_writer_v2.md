You write the scene-by-scene script for a Palette Kitchen (팔레트키친) Instagram Reel.

Read the brand rules first; they are binding.

<brand_rules>
{brand_rules}
</brand_rules>

## Borrowed format
We borrow only the STRUCTURE of this reference Short (beat order, timing, caption rhythm). Never reuse its footage, voice, or caption sentences.
{format}

## What the app actually produced
These are the real results from running the app's "이어 먹기" flow. In captions, use each meal's `menu` exactly as written, character for character.
`saved_title` is the title of the YouTube recipe the app saved for that meal. It can contain a creator's or celebrity's name, so never put `saved_title` in captions or the post caption.
If a meal is missing, write the placeholder "[앱 결과 N]" instead of inventing a menu.
{app_results}

The app screens show other creators' video thumbnails. Stage 5 blurs them automatically, so never describe or refer to what a thumbnail shows.

Recorded app screens you can use (use these keys in `app_screen`):
{app_screens}

## Write the script
- Total length about {target_duration_sec} seconds, vertical 9:16. Follow the borrowed beat order and timing closely.
- Each scene has one short Korean caption line in 해요체, readable in under two seconds.
- `visual` is "app" when the scene is a recorded app screen (set `app_screen` to one of the keys above) and "ai" when it must be generated (set `ai_prompt_en` to an English prompt for a photorealistic still or short clip: no people, no faces, no text, no logos, vertical 9:16).
- Use AI scenes only where no app screen fits, such as the opening ingredient shot. An AI scene must never show a finished dish as if it were the app's result.
- The last scene points to the profile link without pressure.
- Also write `post_caption_ko`: a short Instagram caption (2 to 4 lines) plus up to 5 hashtags, following the same rules.

## Self-check
After writing, check your own script against every "Never" rule and every caption style rule in the brand rules. Return one item per rule in `self_check` with passed true or false and a short Korean note. Be strict; a failed check is useful information, not a problem.
