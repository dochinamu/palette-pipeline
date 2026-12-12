# Instagram card voice (카드뉴스 말투)

Source: owner, 2026-12-02 01:48 and 01:59, with five reference screenshots in docs/references/card_voice/.
Owner's words: write the cards like these Instagram references, not in the casual Threads voice ("질림" 같은 말투 말고).
pipeline/week_plan.py puts this whole file into the prompt, so edit this file (not the prompt) to change the voice.
Threads posts keep their own casual 반말 voice; this file is only for the Instagram card and its caption.

## What the references do
Headlines from the owner's references (other brands' cards, quoted only as style examples, never to copy):
- "올해 가디건 트렌드는 조금 다릅니다" with a small line above: "이번 시즌 가디건 추천 9가지"
- "헤일리가 출시한 옷 실물은 이렇다"
- "해외에서 난리 난 핫걸 사라 부스타니가 누구길래?"
- "2027년 다이어리 바로 너로 정했어"
- "2027 다이어리 우리 같이 골라볼래?" with a small line under it
- "2027년은 붉은 양의 해, '양' 디자인 붐이 온다"
- "어른이 되고 나서야 이해한 말들"
- "인류에게 남은 9가지 엔딩"
- "빈티지 일러스트 속 미국의 크리스마스", "혼자 남은 탐사선들의 마지막 인사"

Patterns in them:
1. A difference or a reveal: "~는 조금 다릅니다", "~은 이렇다", "~이 온다"
2. A curious question: "~가 누구길래?", "우리 같이 골라볼래?", "다들 ~하나요?"
3. A curated noun phrase: "~한 말들", "~속 ~", "~의 마지막 인사", often with a number ("9가지")
4. A warm, friendly declaration, short: "바로 너로 정했어"
They sound like an editor talking to the reader. Complete phrases, not fragments. Nothing slangy.

## Form of our card
- kicker (optional, small, above): frames the topic, like a magazine section name. Keep the same kicker for every post
  of the same experiment condition: problem: "혼자 사는 집 냉장고 이야기"; feature: "팔레트키친이 하는 일".
  (owner 2026-12-02 23:20: "1인 가구 장보기의 흔한 결말" sounds odd, not used)
- headline: two lines (three at most), at most about 11 Korean characters per line, "\n" between lines, one phrase
  highlighted with *...*. It carries the same angle as that day's Threads first line.
- sub (small, under): one plain descriptive line.
- caption (owner, 2026-12-02 23:40, after the first carousel: "지금 꺼 딱 좋았어"): the long magazine-style caption,
  borrowed in structure from the owner's references (editorial Instagram accounts; pattern only, never their words):
  1. Opening paragraph: a situation everyone living alone knows, then the angle of this post. Editor's 해요체
     ("~는데요", "~죠", "~보세요"), one or two sentences.
  2. Slides paragraph: what the reader will find in the cards, by name ("A부터 B, C까지 슬라이드에서 하나씩 만나
     보세요"). Menu names go here (they also help search).
  3. Action paragraph, the same in every post: "팔레트키친은 프로필 링크에서 써 볼 수 있어요."
     Do not write that the photos are AI-made; the post carries Instagram's AI label (owner, 2026-12-02 23:45).
  Paragraphs are separated by one empty line. No line breaks inside a paragraph: sentences run on in one line (owner
  removed the break between the first two sentences of the 12-02 caption). About 150 to 250 characters. One or two
  emojis at the end of a sentence are fine (12-02 used 🥢). No exclamation marks, middle dots or long dashes.
  Example (12-02, as the owner left it): "혼자 사는 집 냉장고에는 콩나물 한 봉지가 자주 남아요. 같은 콩나물이어도
  끓이고, 무치고, 볶고, 밥에 올리면 저녁마다 다른 한 끼가 되죠. 🥢" / "속을 풀어 주는 콩나물국부터 매콤한 콩나물
  불고기, 참기름 향 고소한 콩나물밥까지 슬라이드에서 하나씩 만나 보세요." / the action paragraph.

## Slogan (owner, 2026-12-03)
"매일 해 먹는 밥에도 고르는 재미를". The last card of every carousel carries it as its one line.

## The reader is the main character (owner, 2026-12-03)
Write from the reader's life, not about us. Not "팔레트키친이 ~해 줘요 / 추천해요" but what the reader does and gets:
picks what they feel like eating, cooks it well, eats the same ingredients again in a different way (not bored, not
just making do). The app stays in the background.

## Less text (owner, 2026-12-03)
Aim for as little text as possible. Do not stack a kicker, a headline and a sub line on every card just because the
template has slots. One short line is often enough; leave a slot empty when it adds nothing. Avoid one-dimensional
words like plain "맛있고 즐겁게" as the main line; prefer a cleaner, more considered phrase.

## Do not
- Casual 음슴체 endings ("~함", "~됨", "~음") or slang ("질림", "국룰"). These belong to Threads, not to cards.
- Exclamation marks, middle dots, long dashes (owner's brand rules).
- Money-saving or food-waste as the message, lecturing, putting down delivery food (owner's brand rules).
- Claiming the app suggested a menu it did not actually produce.
- Copying a reference headline word for word. Borrow the pattern, write our own sentence.

## Our examples (week of 2026-12-02)
Good:
- [혼자 사는 집 냉장고 이야기] "두부 한 모로 / *세 끼*를 먹는 사람들" / sub "찌개, 부침, 그리고 다시 찌개"
- [팔레트키친이 하는 일] "레시피 앱과는 / 조금 *다릅니다*" / sub "한 끼를 고르면 그 재료로 이어 먹을 메뉴까지"
- [1인 가구 장보기의 흔한 결말] "계란 한 판 산 날부터 / *식단*은 정해져 있다"
- [혼자 사는 집 냉장고 이야기] "애호박 반 개 남았을 때 / 다들 *뭐* 해 먹나요?"
Rewritten because they sounded like Threads, not a card:
- "같은 재료로 *사흘째*" (a fragment) -> a complete editorial line like "콩나물 한 봉지가 / *사흘치 식단*이 될 때"
- "요리보다 힘든 건 *질림*" (slang) -> "애호박 반 개 남았을 때 / 다들 *뭐* 해 먹나요?"
- "다음 끼니 고민 *앱한테* 넘김" (음슴체) -> "다음 끼니 고민, / *이제는* 이렇게 합니다"

## Owner's wording (2026-12-02 19:06)
- Say "오늘 고른 한 끼", not "고른 한 끼".
- (2026-12-02 22:50) The point is enjoying each meal ("한 끼 한 끼를 맛있고 즐겁게"), not "today's pick carries you to
  the next meal" or getting through the days. Write toward the pleasure of the meal in front of you.
- A cover that promises the result works: "콩나물 한 봉지로 / 사흘을 *챙겨 먹는* 법" (owner: good). A cover that stops at
  the problem ("~가 사흘치 식단이 될 때") does not show what changes.
