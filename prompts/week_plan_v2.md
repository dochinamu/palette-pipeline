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
  until you are sick of them (a 1-person household buys a pack of something and eats it for days). The app appears
  only at the end, in one plain line, as what the maker built for that problem.
- feature: the first line and the body open with what the app does (pick one meal, the app finds next meals that reuse
  the same ingredients, each with a real recipe video). Plain and concrete, not an ad.
Keep these the same across both conditions: speaker (the maker, "나", writing in 반말), length (3 to 5 short lines
plus the last line), the kind of last line (one easy question people can answer in a comment), no hashtags, no emojis.
The app link is added on its own last line by the tool; never write a URL in the text yourself.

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
Each post also becomes one Instagram photo card in the style of Korean magazine and brand card news (the owner's
references: "올해 가디건 트렌드는 조금 다릅니다", "헤일리가 출시한 옷 실물은 이렇다", "해외에서 난리 난 핫걸 사라 부스타니가
누구길래?", "어른이 되고 나서야 이해한 말들", "2027년 다이어리 바로 너로 정했어").
- The card does NOT reuse the Threads voice. No casual 음슴체 endings like "~함", "~됨", "~음", and no slang words
  like "질림", "국룰". Write an editorial headline: a noun phrase, "~다" or "~니다" ending, or a curious question.
- card_kicker: one small line above the headline that frames the topic (for example "1인 가구 장보기의 흔한 결말",
  "팔레트키친이 하는 일"). Keep the same kicker for every post of the same condition.
- card_main: the headline, two lines (three at most), each line at most about 11 Korean characters, \n between lines,
  *one word or phrase* highlighted. It carries the same angle as the Threads first line (problem or feature).
- card_sub: one short descriptive line under the headline.
- ig_caption: 2 lines in polite 해요체, plain and warm. The last line points to the profile link, because Instagram
  captions cannot carry links. Same last line for every post of the same condition.
For the card photo, name one dish and a scene for the photo prompt. Mostly simple Korean home meals for one; once or
twice in the week a Korean rice bowl or a Korean dessert is welcome. The dish is only a photo; do not claim the app
made it.

## Output
Exactly {n_posts} posts, one per day from {start_date}, conditions in this order: {conditions_order}.
For each post give: condition, first_line_pattern, threads_text (the full post, first line included, real line
breaks), card_kicker, card_main, card_sub, ig_caption, photo_dish (English, for the photo prompt), photo_scene (English), and
note (one line in Korean for the owner: what to check or fill in, or empty).
