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
  of the same experiment condition, e.g. problem: "1인 가구 장보기의 흔한 결말" or "혼자 사는 집 냉장고 이야기";
  feature: "팔레트키친이 하는 일".
- headline: two lines (three at most), at most about 11 Korean characters per line, "\n" between lines, one phrase
  highlighted with *...*. It carries the same angle as that day's Threads first line.
- sub (small, under): one plain descriptive line.
- caption: two lines in polite 해요체, warm and plain; the last line points to the profile link (captions cannot hold
  links) and is the same for every post of the same condition.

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
- A cover that promises the result works: "콩나물 한 봉지로 / 사흘을 *챙겨 먹는* 법" (owner: good). A cover that stops at
  the problem ("~가 사흘치 식단이 될 때") does not show what changes.
