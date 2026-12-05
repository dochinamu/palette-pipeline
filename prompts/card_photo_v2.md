# Card photo prompt (v3 file card_photo_v2.md, 2026-12-05)

Change from card_photo_v1.md (owner, 2026-12-05): meal photos showed the window and the room; the owner wants closer
shots of the food only, no window or room in the frame.

Used by Claude Code with the Higgsfield MCP (image model) to make one background photo for an Instagram photo card.
Fill {dish} and {scene} from plan.json (pipeline/week_plan.py writes photo_prompts.md with them filled in). Output: 4:5 portrait, full resolution, saved to runs/week-<date>/photos/<post id>.png.
Korean note: 사진은 카드 아래 40%가 어둡게 깔리고 헤드라인이 올라가니, 음식은 화면 위쪽 2/3에 두게 한다.

## Prompt

A candid phone photo of simple Korean home food for one person: {dish}.
Setting: {scene}, at home in a studio apartment in Seoul, warm indoor light.
Frame it close: shot from slightly above at about 45 degrees, the food and the rice bowl fill most of the frame with only the table surface around them. No window, no wall and no room in the frame.
Everyday dishes, one portion, food a real person would make for themselves after work.
Place the food in the upper two thirds of the frame; keep the bottom third calm (table surface or cloth) so text can sit on it.
Slightly imperfect, lived-in, not a restaurant or studio shoot.
No people, no hands, no text, no logos, no packaging brands, no cartoon characters.
Portrait 4:5.

## Checks before use (사람이 본다)
- 젓가락, 숟가락, 그릇 모양이 이상하지 않은가
- 음식이 1인분으로 보이는가 (레스토랑 플레이팅이면 버림)
- 창밖이나 방이 보이지 않고 음식에 가까이 찍혔는가 (사람, 2026-12-05)
- 아래쪽 1/3이 비어 있어 글씨가 읽히는가
- 게시할 때 "AI로 만듦" 표시
