# Task: Picker (v1)

작성: Claude Code · 구현: Antigravity · 리뷰: Claude Code
먼저 [CLAUDE.md](../../CLAUDE.md)의 "지켜야 할 것"을 읽고 따를 것.

## 목적
Collector가 모은 후보(Status=collected)마다 Claude로 점수와 이유를 매기고,
그날 카드로 만들 소재 **하나**를 골라 Status=picked로 바꾼다.
13:00 실행에서 Collector 바로 뒤, Creator 바로 앞에 돈다.

## 흐름
1. **오늘 이미 골랐는지 확인**: `Picked At`(date 속성)이 오늘(KST 날짜)인 행이 하나라도 있으면, 점수만 매기고 새로 고르지 않는다(재실행 안전).
   - Status와 상관없이 본다. 오늘 고른 게 이미 generated나 rejected로 넘어갔어도 그날은 다시 고르지 않는다.
   - 사람이 오후에 거절하고 다른 걸 원하면, Notion에서 다른 후보를 직접 picked로 바꾸면 된다. 그 경우 Creator 수동 실행으로 처리한다.
2. **점수 안 매긴 후보 모으기**: Status=collected이고 `Score`가 비어 있는 행. 최근 `candidate_max_age_days`(기본 7일) 안에 만든 것만.
3. **영상 정보 보강**: YouTube `videos.list`(part=snippet)로 각 영상의 description과 tags를 가져온다. 재료 수를 추정할 때 쓴다.
   - 키 노출 금지: `collector.py`의 `yt_get()`을 재사용한다.
4. **과거 소재 모으기**: Status가 picked, generated, approved, posted인 행의 `Name`(제목) 최근 30개. 겹침 판단에 쓴다.
5. **Claude 호출 1회**: 후보 전체를 한 번에 보내서 후보마다 점수를 받는다. 한 번에 보내야 후보끼리 비교한 일관된 점수가 나온다.
6. **Notion 쓰기**: 후보마다 `Score`(0–100 정수)와 `Score Reason`(한국어 1–2문장)을 쓴다.
7. **하나 고르기**: 1번에서 오늘 이미 고른 게 없을 때만, 점수가 매겨진 collected 행 전체(최근 7일) 중 최고점 1개를 Status=picked로 바꾸고 `Picked At`에 오늘 날짜(KST, `YYYY-MM-DD`)를 쓴다.
   - 이 단계 때문에 사람의 승인 지점은 Picker가 아니라 **Creator 결과(카드) 확인**이다. 목표는 13:00 생성 → 오후 승인 → 20:30 게시를 하루 안에 끝내는 것.
   - `min_score_to_pick`(기본 60) 미만이면 고르지 않고 로그만 남긴다.
   - **rejected는 사람만 쓴다. Picker는 절대 rejected로 바꾸지 않는다.**

## 점수 기준 (프롬프트에 넣을 것, 배점은 config에)
| 항목 | 배점 | 보는 것 |
|---|---|---|
| target_fit | 40 | 1인 가구 집밥인가: 1인분, 저렴, 자취방에서 가능. 광고·협찬, 먹방·브이로그만 있는 영상, 대용량(김장, 6인분), 요리가 아닌 영상은 낮게 |
| simplicity | 25 | 재료 수와 단계가 적은가 (제목·설명·태그로 추정) |
| card_fit | 20 | 재료와 순서가 분명해서 4–5장짜리 레시피 카드로 옮길 수 있는가 |
| novelty | 15 | 과거 소재와 요리가 겹치지 않는가 |

- Reviewer가 반응 데이터를 쌓으면 기준을 바꾼다. v1에서는 `config/picker_feedback.md`를 프롬프트에 그대로 넣기만 한다. 처음 내용은 "No performance feedback yet."이다. 이 파일은 나중에 Reviewer가 쓴다.

## 바꾸거나 만들 파일
- `pipeline/picker.py`: 위 흐름. `--dry-run`이면 Notion에 쓰지 않고 점수표만 출력한다.
- `pipeline/notion.py`: `update(page_id, properties)` 추가(`PATCH /pages/{id}`). 다른 기존 함수의 동작은 바꾸지 않는다.
- `prompts/picker_v1.md`: **영어** 프롬프트. 코드가 이 파일을 읽어서 쓴다(프롬프트를 코드에 박지 않기).
  - 자리표시자: `{criteria}`, `{feedback}`, `{past_titles}`, `{candidates}`. 후보는 page_id, title, channel, views, description(앞 800자), tags를 담는다.
- `config/picker.yaml`: `model: claude-opus-5-5`, `effort: medium`, `candidate_max_age_days: 7`, `min_score_to_pick: 60`, `weights`(위 표).
- `config/picker_feedback.md`: 위 초기 문구.
- `requirements.txt`: `anthropic`, `pydantic` 추가.
- `.github/workflows/produce.yml`: Picker step에 필요한 env(YOUTUBE_API_KEY, ANTHROPIC_API_KEY, NOTION_*)가 들어 있는지만 확인. 이미 job 레벨에 있으면 손대지 않는다.

## Claude 호출 방법
- 공식 SDK `anthropic`, `client = anthropic.Anthropic()` (ANTHROPIC_API_KEY는 환경변수에서 읽음).
- 구조화 출력: Pydantic 모델을 정의하고 `client.messages.parse(model=..., max_tokens=16000, output_config={"effort": cfg["effort"]}, messages=[...], output_format=PickerResult)`로 호출한다.
  - `PickerResult = {scores: [{page_id: str, target_fit: int, simplicity: int, card_fit: int, novelty: int, total: int, reason_ko: str, is_ad_or_offtopic: bool}]}`
  - 응답의 page_id가 보낸 후보와 정확히 맞는지 코드에서 확인한다. 모르는 id는 버리고, 빠진 후보는 로그로 남기고 Score를 비워 둔다(다음 실행에서 다시 매김).
  - `total`은 코드에서 항목 합으로 다시 계산해서 쓴다(모델이 낸 total은 검산용).
- `stop_reason == "refusal"`이면 Notion에 아무것도 쓰지 않고 종료 코드 1로 끝낸다.
- `temperature`, `top_p`, `thinking={"type":"disabled"}`, `budget_tokens`는 쓰지 않는다(이 모델에서 400 오류).
- 실행 끝에 입력·출력 토큰 수(`response.usage`)를 출력한다. 보고서의 비용 기록에 쓴다.

## 지켜야 할 것
- 키 값 출력 금지. Notion 접근은 `pipeline/notion.py`를 거친다. 속성 이름은 `Name`, `Score`, `Score Reason`, `Status`, `Source URL`, `Picked At` 그대로 쓴다.
- 설정값은 `config/picker.yaml`에서 읽는다.
- 새 의존성은 `anthropic`, `pydantic` 말고는 추가하지 않는다.

## 완료 기준 (리뷰 때 Claude Code가 직접 돌림)
1. `python -m pipeline.picker --dry-run`: 후보 수, 후보별 점수·이유, 고를 후보를 출력하고 Notion은 바뀌지 않는다.
2. `python -m pipeline.picker`: 점수가 없던 collected 행에 모두 `Score`와 `Score Reason`이 채워지고, 정확히 1개가 picked가 되며 그 행의 `Picked At`이 오늘이다(최고점이 60 이상일 때).
3. 같은 날 다시 실행: 새로 picked가 생기지 않고, 이미 점수가 있는 행은 다시 매기지 않는다(호출 0회 또는 새 후보만).
4. 광고나 대용량 영상(예: 하기스 광고, 김장 40kg)이 하위권이다.
5. 출력과 로그에 키 값이 없다. `git diff`에 `.env`가 없다.
6. `prompts/picker_v1.md`가 영어로 되어 있고, 코드가 그 파일을 읽어서 쓴다.
