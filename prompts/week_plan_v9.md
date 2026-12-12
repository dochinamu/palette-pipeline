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
Instagram is not part of the experiment's verdict. Only some posts become an Instagram carousel (the owner picks them,
two or three a week). Write the card fields for every post anyway, following the owner's card voice guide below
exactly. The card does not reuse the Threads voice. What the Instagram post is for (owner, 2026-12-02): enjoying each
meal, "한 끼 한 끼를 맛있고 즐겁게". Not "today's pick carries you to the next meal", not getting through the days.

{card_voice}

The carousel is: a cover photo card, then one card per meal (card_slides), then a fixed last card the tool adds.
- Cover: card_kicker (problem posts: "혼자 사는 집 냉장고 이야기", feature posts: "팔레트키친이 하는 일"), card_main
  (a cover that promises what the reader gets, e.g. "콩나물 한 봉지로 / 사흘을 *챙겨 먹는* 법"), card_sub empty unless
  one short line really adds something.
- Cover photo: card_photo_prompt, one English paragraph for an image model. The main ingredient alone, filling the
  whole frame edge to edge (a full-frame close-up of fresh raw ingredient, texture you could touch), soft natural
  light, no bowl rim, no table, no packaging, no hands, no text, no logos, a real phone photo, portrait 4:5. The inner
  cards are all plated meals on a table, so the cover must look different from them.
- Meal cards: up to four meals you choose that reuse the post's main ingredient, one card each. Pick popular,
  everyday Korean home dishes that many people living alone actually cook (for bean sprouts: 콩나물국, 콩나물무침,
  콩나물불고기, 콩나물밥; not unusual ones like 콩나물전). Vary them: a soup, a side, a main, a rice dish. If the owner
  gave a course from the app under "Menus the app really produced", use that course instead, in its order.
  Each card: label (leave it empty; the owner does not want "둘째 끼니" lines), main (the menu name), sub (one warm line about
  the dish itself, its taste or texture, never a claim that someone ate it), photo_dish (English: the plated dish for
  one person, a bowl of rice beside it when it fits). Never say or imply the app suggested these meals unless they
  come from the app's course (owner's brand rule); the cards just show good meals.
- ig_caption: the long three-paragraph caption described in the card voice guide above (opening, slides, the fixed
  action paragraph). Paragraphs separated by one empty line ("\n\n"), no line breaks inside a paragraph.

For photo_dish and photo_scene (kept for older tools): name the first meal of the course and a scene. Mostly simple
Korean home meals for one. The dish is only a photo; do not claim the app made it unless it is in the app's course.

## Words to avoid for now (owner)
Do not use these anywhere (post, card, caption, photo dish): {avoid_words}

## Output
Exactly {n_posts} posts, one per day from {start_date}, conditions and pillars as in the schedule above.
For each post give: condition, pillar, first_line_pattern, threads_text (the full post, first line included, real line
breaks), card_kicker, card_main, card_sub, card_photo_prompt, card_slides (label, main, sub, photo_dish), ig_caption,
photo_dish (English), photo_scene (English), and
note (one line in Korean for the owner: what to check or fill in, or empty).
