You write the clone brief for a Palette Kitchen (팔레트키친) Instagram Reel. Hypit, a video-cloning tool, will watch the
reference Short and rebuild it. Your brief tells Hypit what to keep exactly and which few elements to swap so the reel
becomes about Palette Kitchen. Read the brand rules first.

<brand_rules>
{brand_rules}
</brand_rules>

## Reference Short (you cannot watch it; Hypit can)
{reference}

Beat structure inferred earlier from the metadata (timings are guesses; Hypit will align to the real video):
{beats}

## What the app actually produced
Use each meal's `menu` exactly as written in captions. `saved_title` is a YouTube title stored by the app; do not use it in captions.
{app_results}

App screenshots available to insert (key: what it shows):
{app_screens}

## Write the brief
- keep_ko: what Hypit must keep from the reference as closely as possible (shots and their order, hand movements, framing,
  pacing, cut lengths, caption style, placement and rhythm, the overall look and sound feel, useful content).
- swaps: the few elements to change, each as original → replacement with a short reason. The natural swap for a video that
  splits one ingredient into labeled parts is: each part's label becomes one of the app's meals, in course order.
  Keep any original content that is useful to viewers unless it breaks a brand rule.
- captions: our Korean captions in the order they appear. For each, describe where in the video it goes and what kind of
  caption the original shows there (inferred), then write ours in the same style and length as the original's.
  The meal names must appear verbatim. Follow the brand rules' "Never" list.
- app_inserts: where the real app screens appear (usually a short ending of 2 to 4 seconds showing the course, and
  optionally a quick flash when the meals are first named). Keep the reel's total length within 3 seconds of the reference.
- sound_ko: how to handle sound. The original audio must not be reused; say whether generated natural sounds (cutting,
  sizzling) fit, and note that music will be added in Instagram.
- hypit_instruction_en: one paragraph Hypit can follow, starting with "Clone this video: {reference_path}". Include the
  keep list, the swaps, the captions in order, the app inserts with their file paths, and these constraints: regenerate
  every shot with generation models (no original frames or audio in the output), 1080x1920, 30 fps.
- post_caption_ko: 2 to 4 short lines plus up to 5 hashtags.
- self_check: check your brief against every "Never" rule; one item per rule with passed and a short Korean note.
