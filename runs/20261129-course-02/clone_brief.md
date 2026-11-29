# 클론 지시서: 바꿀 것만 (clone_brief_v3.md, claude-opus-5-5)

원본: 자취생의 양배추 한 통 알차게 소분하는 방법!🔥#shorts #자취요리 #집밥 #요리 #양배추 (https://www.youtube.com/shorts/-XAupT4GYxc)

이번 방향: 원본을 거의 그대로 클론한다. 앱 화면은 넣지 않는다.

아래 목록 말고는 전부 원본 그대로 클론한다. 빼거나 더할 게 있으면 말로 알려 주면 고친다.

| # | 요소 | 원본 | 바꾸면 | 이유 |
|---|---|---|---|---|
| 1 | 원본 크리에이터 표시 (채널 이름, 워터마크, 로고, 얼굴) | 원본 채널의 이름, 워터마크, 로고, 손이나 얼굴 등 크리에이터를 알아볼 수 있는 표시 | 넣지 않거나 우리 채널 @palettekitch.en 표시로 | 항상 적용하는 기본 교체입니다. 원본 크리에이터를 드러내지 않고 우리 채널로 보여 주기 위함입니다. |
| 2 | 원본 소리 | 원본 영상의 배경음악, 효과음, 칼질 소리 등 오디오 전체 | 생성한 자연음 (음악은 인스타에서 추가) | 항상 적용하는 기본 교체입니다. 원본 오디오를 결과물에 넣지 않습니다. |
| 3 | 원본 자막 문장 | 원본 화면 자막 16개(시간 한 줄과 짧은 문장, 이모지 포함) | 같은 정보를 우리 말투로 다시 쓴 자막. 순서, 위치, 길이, 리듬은 그대로, 이모지도 우리 것으로 | 사람이 추가(11-29 17:08): 원본이 개인 크리에이터가 직접 찍은 영상이라 문장까지 그대로 가져오지 않음 |

**게시 캡션**

양배추 한 통, 처음에 한 번만 손질해 두세요
쌈용, 볶음용, 채 썬 것까지 나눠 두면
요리할 때마다 꺼내 쓰기 편해요
나를 위한 한 끼, 잘 해 먹자
#양배추손질 #양배추소분 #집밥 #자취요리 #1인가구집밥

**Claude 자체 점검**

- 통과: 돈 아끼기나 음식 버리지 않기를 릴스의 메시지로 삼지 않기 (원본의 핵심은 양배추 손질과 소분 방법입니다. 보관하다 버리는 경우 언급은 지나가는 실용 정보라 그대로 둡니다. 식비절약 태그는 영상 밖 메타데이터라 우리 캡션에 쓰지 않았습니다.)
- 통과: 어쩔 수 없이, 돈이 없어서 등 집밥을 마지못해 한다는 뉘앙스 금지 (원본은 손질해 두면 편하다는 긍정적인 톤이며, 우리 캡션도 즐겁게 해 먹는 방향입니다.)
- 통과: 계몽, 훈계 금지 (방법을 보여 주는 영상이며 시청자를 나무라는 표현은 없습니다.)
- 통과: 배달 음식이나 외식 깎아내리기 금지 (원본과 캡션 모두 배달이나 외식을 언급하지 않습니다.)
- 통과: 앱이 실제로 만들지 않은 메뉴나 코스 보여 주기 금지 (앱 화면과 메뉴, 코스를 전혀 넣지 않습니다.)
- 통과: 우리가 쓰는 글에 느낌표, 가운뎃점, 긴 줄표 금지 (게시 캡션과 해시태그에 느낌표, 가운뎃점, 긴 줄표를 쓰지 않았습니다. 영상 속 자막은 원본 문구를 그대로 클론합니다.)
- 통과: 이번 실행 방향: 원본을 거의 그대로 클론하고 앱 화면은 넣지 않기 (기본 교체 두 가지만 두고 나머지는 원본 그대로이며, 앱 화면은 넣지 않습니다. 게시할 때 Made with AI 라벨을 켭니다.)

**코드 점검**

- 문제 없음

**Hypit 지시 (영어)**

Clone this video: /Users/hyeeun/Documents/ys/12/palette-pipeline/runs/20261129-course-02/reference/source.mp4. Keep everything exactly as in the reference (shots, order, pacing, cut lengths, on-screen captions and their wording and placement, look, and content) except the following swaps: (1) original creator markers (channel name, watermark, logo, face) are removed or replaced with our channel handle @palettekitch.en; (2) the original audio is replaced with generated natural sound (cutting, rustling, wrapping sounds; no music, music will be added on Instagram). Do not add any app screens. Regenerate every shot with generation models; the output must not contain the original frames or audio. Output 1080x1920, 30 fps, same length as the reference (about 36 seconds). Additional swap decided by the owner: rewrite every on-screen caption in our own words with the same information, order, placement, length and rhythm (Korean 해요체, no exclamation marks, middle dots or long dashes; our own emoji choices).

**승인**: 2026-11-29 16:58, 김혜은. 17:08 사람이 3번(자막 우리 말투로) 추가. 한 줄 더하기와 출처 표시는 하지 않기로 함
