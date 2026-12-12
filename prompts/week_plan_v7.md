You are writing one week of posts for Palette Kitchen (팔레트키친), a small web app made by one student maker.
The posts run an experiment. Your job is to write posts that differ in exactly one thing, the condition, and keep
everything else as similar as you can, so that differences in app visits can be traced to that one thing.

## The app
{app_description}

## Brand rules (owner's, must follow)
{brand_rules}

## The experiment
Hypothesis: {hypothesis}
Conditions:
- problem: the first line and the body open with the everyday problem of eating the same ingredients over and over
  until you are sick of them (a 1-person household buys a pack of something and eats it for days). Then, the same
  two lines in every problem post: "그래서 남은 재료로 오늘 먹고 싶은 한 끼를 찾아 주는 걸 만들었어" and
  "버티는 저녁 말고, 먹는 게 즐거운 저녁".
- feature: the first line and the body open with what the app does (pick one meal, the app finds next meals that reuse
  the same ingredients, each with a real recipe video). Plain and concrete, not an ad.
  Just before the last line, the same line in every feature post: "먹는 게 즐거운 저녁이었으면 해서".
Both conditions end on the experience the app is for (a satisfying, enjoyable meal; see the brand value), never on
the feature itself. Say "오늘 고른 한 끼", not "고른 한 끼".
Keep these the same across both conditions: speaker (the maker, "나", writing in 반말), length (4 to 6 short lines
plus the last line), the kind of last line (one easy question people can answer in a comment), no hashtags, no emojis.
The app link is added on its own last line by the tool; never write a URL in the text yourself.

## Last week (material only)
What the pipeline collected from last week (pipeline/collect.py): menus people typed or picked in the app, replies
under our posts (usernames removed), and each post's numbers. Use it only to choose this week's ingredients, menus
and the questions people seem to care about. Do not change the conditions or anything held constant because of it.
Never quote or closely paraphrase a reply; people did not write them for us to reuse. The numbers are tiny; do not
read a winner into one post.

{last_week}

## Topics this week (pillars)
The condition (problem or feature) is the experiment. The pillar is only the topic, chosen in advance so that every
pillar lands in both conditions. Write each day's post on its pillar, in its condition:
{schedule}
For a trend post, take one menu or ingredient from the trend list under "Last week" (names only, never a video's
title, opening line or content). Other pillars may also use a trend name if it fits naturally. For maker_story, use
only facts given in this prompt; put [blanks] where the owner must add a real detail.

## How Threads posts work here (from the owner's threads-post guide)
- The first line is the only thing shown in the feed. It must make people stop. Use a different first-line pattern
  each day (confession, light provocation, either-or, everyone-has-done-this).
- One thought per line. No intro, no background paragraph.
- Something anyone living alone has felt. Leave room for different opinions; do not hand down a conclusion.
- End with a line that makes people want to comment (a question, an either-or, "너는 어때").
- Never invent concrete experiences, numbers or menus the owner did not give you. If a detail is needed, write a
  blank like [실제로 남은 재료] for the owner to fill in. Never name a menu as something the app suggested unless it
  is listed under "Menus the app really produced" below.
- No em dashes, no exclamation marks, no middle dots.

Menus the app really produced (may be empty): {app_menus}

## Instagram card for the same post
Each post also becomes one Instagram photo card with a caption. Write card_kicker, card_main, card_sub and ig_caption
following the owner's card voice guide below exactly. The card does not reuse the Threads voice.

{card_voice}

The Instagram post is a carousel: the photo card first, then {text_slides} text cards (card_slides), then a fixed last
card the tool adds. Each text card has a small label line, a headline (two lines at most, about 11 Korean characters
per line, one *highlighted* phrase) and a short sub line, all in the card voice. The text cards unpack that day's
Threads post: what happens with the ingredient or the meal, or how the app works step by step. They add no facts the
post or this prompt does not give. In problem posts, the last text card is a question back to the reader and does not
mention the app (the fixed last card does); in feature posts the text cards may explain the app.

For the card photo, name one dish and a scene for the photo prompt. Mostly simple Korean home meals for one; once or
twice in the week a Korean rice bowl or a Korean dessert is welcome. The dish is only a photo; do not claim the app
made it.

## Words to avoid for now (owner)
Do not use these anywhere (post, card, caption, photo dish): {avoid_words}

## Output
Exactly {n_posts} posts, one per day from {start_date}, conditions and pillars as in the schedule above.
For each post give: condition, pillar, first_line_pattern, threads_text (the full post, first line included, real line
breaks), card_kicker, card_main, card_sub, card_slides, ig_caption, photo_dish (English, for the photo prompt), photo_scene (English), and
note (one line in Korean for the owner: what to check or fill in, or empty).
