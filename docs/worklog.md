# Worklog

## 2026-11-26 (목) — 레포 뼈대 + Collector
**누가**: Claude Code (설계·구현), 나 (구조 확인, 실행 시간·검색어·분업 결정)
**시간**: 02:41~02:51 (Claude Code 작업 시간, 내가 .env 채운 시간 포함)

**한 일**
- 레포 구조 제안 → 확인받고 생성: `pipeline/`(단계별 모듈 + 공통 `notion.py`, `config.py`), `config/`, `prompts/`, `docs/tasks/`, `.github/workflows/`
- GitHub Actions 두 개: `produce.yml`(Collector→Picker→Creator, 13:00 KST = `0 4 * * *`), `publish.yml`(Scheduler, 20:30 KST = `30 11 * * *`). 둘 다 수동 실행 가능, produce는 단계 선택 가능
- Collector 구현: YouTube 검색 → Shorts만 → Notion에 Status=collected
- CLAUDE.md에 분업 규칙 작성 (Picker부터 Claude Code가 명세, Antigravity가 구현, Claude Code가 git diff로 리뷰)

**결정과 이유**
- 실행을 두 번으로 나눔: 오후에 사람이 Notion에서 승인할 시간 + 저녁 인스타 트래픽 피크에 게시
- 검색어 4개(`자취 요리`, `1인분 집밥`, `혼밥 레시피`, `하이디라오 소스 조합`)를 `config/collector.yaml`로 뺌. 하이디라오는 팔레트키친 실사용 사례라 시리즈용
- 하루 최대 15개를 검색어별로 **번갈아(round-robin)** 채움: 조회수만으로 고르면 한 검색어가 15개를 다 차지해 하이디라오 시리즈 소재가 밀려날 수 있어서
- Shorts 판정: `videoDuration=short`(4분 미만)만으론 부족해서 실제 길이 180초 이하로 한 번 더 거름(Shorts 최대 3분)
- 중복 방지 키 = 유튜브 영상 ID. 저장 링크는 `youtube.com/shorts/<id>` 한 형식으로 통일하고, 기존 행은 어떤 형식의 유튜브 링크든 ID를 뽑아 비교 → 손으로 넣은 행과도 안 겹침
- Notion API 2025-09-03(데이터 소스 방식) 사용. NOTION_DB_ID에 DB ID든 데이터 소스 ID든 들어 있어도 동작하게 함
- 키 노출 방지: YouTube 오류에 `raise_for_status()`를 안 씀(오류 메시지에 key가 담긴 URL이 찍힘)
- YouTube 할당량: 검색 1회 100유닛 × 4 + videos 4회 ≈ 404/10,000

**막힌 곳**
- GitHub Secrets는 다시 읽을 수 없음 → 로컬 `.env`는 직접 채워야 함

**검증 (로컬 실행)**
- `--dry-run`: 검색어 4개 → Shorts 83개 (하이디라오는 8개뿐)
- 실제 실행 1회차: 15개 추가, Status=collected
- 2회차: Notion에 있던 영상은 건너뜀(중복 0) → 그런데 **새 15개를 또 넣어 총 30개가 됨**
  - 원인: 상한이 "실행 1회당 15개"였음. 요청은 "하루 최대 15개"
  - 수정: 오늘(KST 0시 이후) 만든 행 수를 세고 남은 자리만 채움 → 3회차 `added 0` 확인
- Notion 전체 30행, 영상 ID 중복 0 확인

**Picker에 넘길 관찰**
- 검색 결과에 소재로 쓰기 어려운 것들이 섞임: 광고(하기스), 1인 가구와 안 맞는 것(김장 40kg, 6인분 공동구매), 리뷰·브이로그 → Picker 점수 기준(타깃 적합)에서 걸러야 함
- 하이디라오 검색은 조회수가 낮고(수백~수천) 개수도 적음 → 시리즈 소재는 검색 말고 다른 경로도 생각해야 할 수 있음

## 2026-11-26 (목) — Picker 명세
**누가**: Claude Code (명세 작성) → 사용자 확인 대기 → Antigravity 구현 예정
- `docs/tasks/picker.md` 작성. 후보 전체를 Claude에 한 번에 보내 점수를 매김(후보끼리 비교해야 점수가 일관됨, 호출 1회라 비용도 적음)
- 점수 기준: 타깃 적합 40 / 단순함 25 / 카드화 가능 20 / 새로움 15. 광고·대용량은 낮게(Collector 실행에서 실제로 섞여 들어온 걸 보고 정함)
- Picker는 rejected를 쓰지 않음: 거절은 사람의 판단으로 남겨야 개입 기록이 됨
- 결정 대기: 최고점 자동 pick 여부, 고른 날짜를 어디에 남길지

## 2026-11-26 (목) — Picker v1 구현
**누가**: Antigravity (구현)
**시간**: 03:07–03:46 (39분, Antigravity가 스스로 적은 "~5분"은 틀려서 Claude Code가 고침)

**한 일**
- `pipeline/notion.py`: `Notion.update(page_id, properties)` (`PATCH /pages/{id}`) 및 `date(start)` 헬퍼 추가
- `config/picker.yaml`, `config/picker_feedback.md`: 모델(`claude-opus-5-5`), `effort: medium`, 후보 기간(7일), 최소 점수(60), 배점, 초기 피드백 파일 생성
- `prompts/picker_v1.md`: 영어 프롬프트 작성 (`{criteria}`, `{feedback}`, `{past_titles}`, `{candidates}` 자리표시자)
- `pipeline/picker.py`: 오늘 KST `Picked At` 확인 → 최근 7일 collected 조회(미채점/기채점 분리) → `yt_get()`으로 YouTube snippet 보강(50개 단위 배치) → 과거 소재 최근 30개 조회 → `client.messages.parse()` 1회 구조화 호출(refusal 시 종료 코드 1, page_id 검증 및 `total` 항목 합 재계산) → Notion 점수 기록 및 최고점 1개 `picked` + `Picked At` 기록 (`--dry-run` 지원, 토큰 사용량 출력)
- `requirements.txt`: `anthropic>=0.77`, `pydantic>=2.0` 추가
- `.github/workflows/produce.yml`: job 레벨 env에 `YOUTUBE_API_KEY`, `ANTHROPIC_API_KEY`, `NOTION_TOKEN`, `NOTION_DB_ID` 모두 확인되어 수정 없음

**결정과 이유**
- 최근 7일 collected를 한 번에 조회해 미채점/기채점으로 나눔: 미채점 후보만 Claude로 보내고, 최종 pick은 기채점+신규 채점 전체에서 최고점(동점 시 조회수 우선)을 고르도록 하여 `--dry-run`과 실제 실행의 선정 로직을 일치시킴
- `videos.list` 호출은 YouTube API 상한(50개)에 맞춰 50개씩 청크 처리
- 미채점 후보가 0개일 때는 Claude 호출을 건너뛰되, 오늘 아직 pick된 행이 없으면 기존 채점 행 중 선정 가능하도록 유지

**막힌 곳**
- 없음 (검증 명령은 리뷰어 실행 예정)

## 2026-11-26 (목) — Picker 리뷰 · 수정 · 실제 실행
**누가**: Claude Code (리뷰, 작은 수정, 검증 실행) · **재위임**: 0회 (위임 시도 3회 중 2회는 실행 자체가 실패)

**위임하면서 막힌 곳**
1. `agy -p --mode accept-edits "..."` → `-p`가 `--mode`를 프롬프트로 먹어서 실행 거부. 순서를 `agy --mode accept-edits -p "..."`로 바꿈(CLAUDE.md 예시도 고침)
2. 프롬프트에 "dry-run으로 테스트해도 된다"고 썼더니, Antigravity가 명령을 실행하려다 accept-edits 모드에서 거부되어 아무것도 안 하고 끝남 → "파일만 고치고 명령은 실행하지 말 것, 검증은 리뷰어가 함"으로 다시 맡김. `--dangerously-skip-permissions`는 쓰지 않음
- 교훈: 구현은 Antigravity, 실행·검증은 Claude Code로 역할을 나누니 권한 문제도 같이 풀림

**리뷰에서 고친 것 (Claude Code가 직접, 작은 수정이라 재위임 안 함)**
- 점수 기준 설명이 코드(`format_criteria`)에 박혀 있었음 → `prompts/picker_v1.md`로 옮김(부록에서 프롬프트 전체를 한 파일로 보여 주려고). 배점만 config에서 채움
- 프롬프트 "strictly between 0 and max" → "0 to max inclusive"(광고에 0–5점을 주라는 규칙과 모순이어서)
- Antigravity가 적은 작업 시간 "~5분" → 실제 39분으로 정정

**검증에서 드러난 실패와 고친 과정** (보고서 "잘 안 된 것" 재료)
- dry-run 1회차: 후보 30개를 보냈는데 Claude가 **점수 2개**만 돌려줌. 그중 하나는 `...-placeholder`라는 지어낸 ID, 이유 칸은 "placeholder". 코드의 ID 검증이 걸러서 Notion에는 아무것도 안 쓰임(검증 장치가 실제로 작동한 사례)
- 가설: 긴 Notion UUID 30개를 정확히 베껴 쓰게 한 게 원인 → 후보에 `c01~c30` 짧은 번호를 주고 코드에서 다시 UUID로 바꿈 → 30/30 점수 반환
- 같은 프롬프트에서 ID 형식만 바꿨더니 해결됨. 출력 형식 설계가 내용만큼 중요하다는 근거

**완료 기준 확인**
1. dry-run: Notion 변화 없음 ✅
2. 실제 실행: 30개 모두 Score/Score Reason, 1개 picked + Picked At=2026-11-26 ✅ → "간장 비빔국수 레시피" (96점)
3. 같은 날 재실행: Claude 호출 0회, 새 pick 없음 ✅
4. 광고·대용량 하위권: 하기스 0점, 미니 전기밥솥 7점, 6인분 공동구매 10점, 김장 40kg 14점, 모두 [AD/OFF] ✅
5. 출력에 키 없음, `.env` 커밋 안 됨 ✅
6. 영어 프롬프트 파일을 코드가 읽음 ✅
- 비용: 입력 16,737 + 출력 3,625 토큰 ≈ $0.14 (Opus 5.5, $4/$20 per 1M)

**관찰 (다음 버전 후보)**
- 하이디라오 소스 영상들은 52~78점: 비율이 설명에 없으면 card_fit이 낮음. 시리즈로 밀려면 별도 기준이 필요할 수 있음
- "[엔믹스] 하이디라오 소스 조합"은 연예인 콘텐츠라 off-topic 처리됨. 맞는 판단인지 사람이 볼 것

## 2026-11-27 (금) — YouTube 아웃라이어 조회 도구
**누가**: Claude Code (직접 작성·실행. 파이프라인 단계가 아닌 리서치 도구라 명세·위임 생략) · **걸린 시간**: 약 25분

**한 일**
- Apify Actor로 "자취 요리" 최근 1주 쇼츠 아웃라이어 조회 시도 → 실패
  - zaiq/youtube-outlier-finder: 쇼츠 옵션은 있으나 YouTube가 Actor 프록시를 403으로 차단, 2회 모두 0개
  - datascoutlab/youtube-outlier-finder: 1주·1달 모두 0개(원인 로그 없음, 차단으로 추정). Apify 비용 합계 약 $0.02
- YouTube Data API 직접 조회로 전환: `tools/youtube_outliers.py`, 설정은 `config/outliers.yaml`
  - search(쇼츠, 1주) → videos(3분 이하) → channels(구독자 10만 이하, 비공개는 제외) → 채널 최근 20개 업로드 중앙값(대상 영상 제외) 대비 배수
  - collector의 `yt_get`을 재사용해 오류 메시지에 키가 담기지 않게 함. Notion에는 쓰지 않음

**결과**: 검색 50 → 3분 이하 49 → 구독자 필터 39 → 점수 38. 1위 55.4x(구독자 277명 채널)
**할당량**: 1회 164 units(search 100 + 나머지 64), 하루 기본 한도 10,000의 약 1.6%

**관찰**
- 구독자가 아주 적은 채널은 중앙값이 작아 배수가 튐(1위 277명, 55x). 최소 조회수나 최소 구독자 하한이 필요할 수 있음
- 연예인 언급 영상이 상위에 섞임 → Picker의 off-topic 기준과 맞춰 볼 것
- (추가) 하한 설정: `min_views: 10000`, `min_subscribers: 1000`. 조회수 필터는 채널 조회 전에 걸어 할당량 절약
  - 재실행: 검색 50 → 3분 이하 49 → 조회수 1만+ 20 → 구독자 1천~10만 11 → 점수 11. 할당량 120 units
  - 1위 13.2x(연예인 언급 영상), 2배 이상은 4개뿐. 6~10위는 채널 중앙값 이하(0.2~0.9x)라 엄밀히는 아웃라이어 아님
  - 1주·검색 50개로는 후보가 적음 → 필요하면 `search_pages: 2`나 기간 확대
- (추가) 여러 검색어 지원: `queries` 목록, `min_score: 2`, `top_per_query: 3`, 기간 14일. 채널 조회는 검색어끼리 캐시 공유
  - 검색어: 자취 꿀템 / 자취 필수 앱 / 다이소 꿀템 / 이거 모르면 손해. 할당량 466 units(search 4회 = 400)
  - "자취 필수 앱"은 검색 단계부터 0건(쇼츠·KR·14일 조건). 앱 소개 쇼츠는 다른 표현으로 찾아야 할 듯
  - "다이소 꿀템"은 50개 모두 1만 회 이상, 2배 이상이 37개로 가장 강한 주제
  - 제목 기준 "물건/앱 하나 소개" 구조는 상위 10개 중 2개뿐. 대부분 "N가지" 목록형이나 생활 팁

## 2026-11-28 (토) — 아웃라이어 재조회 (생활 꿀템 검색어 4개)
**누가**: Claude Code (직접 실행) · **걸린 시간**: 약 5분

- 설정은 전날 것 그대로(검색어 4개, 14일, `min_score: 2`, 검색어별 3개). 할당량 472 units
- 2배 이상 남은 수: 자취 꿀템 1 / 자취 필수 앱 0(검색 0건) / 다이소 꿀템 36 / 이거 모르면 손해 4
- 상위 7개를 제목으로 보면 "물건 하나 소개"로 보이는 건 1개("다이소에서 이거 모르면 인생 손해보는 혁명템"), 판단이 애매한 게 1개. 나머지는 "N가지" 목록형이나 팁
- "이거 모르면 손해"는 오토바이·수능 등 주제가 흩어짐 → 단독보다는 "다이소/자취 + 이거 모르면 손해"처럼 묶어야 쓸 만함

## 2026-11-29 (일) — 릴스 파이프라인 2·4단계 코드
**누가**: Claude (claude.ai, 기기 연결 셸에서 직접 작성. CLAUDE.md의 Antigravity 위임 절차는 이번 주 사용자 지시로 생략) · **걸린 시간**: 약 1시간

**한 일**
- `tools/youtube_outliers.py`에 `--json` 추가: 남은 후보를 `runs/<run>/candidates.json`으로 저장
- `config/reels.yaml`, `config/brand_rules.md`(SWAI 컨셉 노트 기준 브랜드 규칙, 모든 릴스 프롬프트에 들어감)
- `pipeline/reels_common.py`: run 폴더, run.json 기록, Claude 구조화 호출 공통
- `pipeline/format_picker.py` + `prompts/format_picker_v1.md`: 후보 중 실존 인물 훅, 광고, 진행자 필요한 형식을 빼고 하나를 골라 장면 구조(beat)로 정리 → format.json, format.md
- `pipeline/script_writer.py` + `prompts/script_writer_v1.md`: 빌린 구조와 앱 실제 결과로 장면별 대본 → script.json, script.md. Claude 자체 점검 뒤 코드로 다시 점검(금지 문자, 금지 표현, 메뉴 이름 일치, AI 장면 프롬프트 유무)
- 첫 실행: `runs/20261129-course-01/` 찾기 단계 성공(후보 11개, 할당량 661 units)

**막힌 곳**
- Claude 작업 공간(기기 셸)에서 api.anthropic.com은 열려 있지만, 우리 키든 가짜 키든 똑같이 평문 "Unauthorized" 401 → 프록시가 막는 것으로 보임(Anthropic 원래 오류는 JSON). Claude를 부르는 단계는 맥에서 실행해야 함
- 앱 녹화용 브라우저: Playwright 다운로드 주소 차단, npm의 @sparticuz/chromium은 x86용, GitHub의 arm64 실행 파일은 보안 검사로 실행 거부 → 녹화도 맥에서

## 2026-11-29 (일) 06:30 — 3단계 앱 녹화 코드
**누가**: Claude (claude.ai, 사용자 Chrome에서 앱 흐름을 직접 따라가 본 뒤 작성) · **걸린 시간**: 약 30분

- 앱 흐름 확인: 레시피 가져오기 → 링크 → 레시피 읽기 → 저장 → 레시피 화면 → 이 재료로 다음 끼니 차리기 → 후보 3개(이어 쓰는 재료, 추가 재료, 유튜브 썸네일) → 고르면 읽는 중 → 저장됨 → 코스 탭에 "양배추 덮밥 코스, 재료로 3끼"
- 시험 데이터(사용자 Chrome의 앱): 양배추 덮밥(https://www.youtube.com/shorts/qqnaOJRzHd0) → 양배추전, 중화 새우볶음밥
- `pipeline/app_recorder.py`: 새 브라우저(9:16)로 위 흐름을 돌리며 한 번에 녹화(flow.webm), 화면마다 스크린샷과 녹화 속 시각을 app.json에 남김. 후보는 주재료를 이어 쓰는 것 먼저 고름. 맥에서 실행
- `config/reels.yaml` meals_per_course 4 → 3 (후보 3개 중 2개를 고르는 게 실제 "고르기"에 가까움)

**관찰**
- 후보 이름과 저장된 이름이 다를 수 있음: 후보 "새우볶음밥" → 저장 "중화 새우볶음밥"(유튜브 레시피 제목 기준). 대본에는 코스 화면에 나온 이름을 씀
- 앱 버그: "후추 약간"이 재료 두 개(후추, 약간)로 나뉨 (SWAI 쪽에서 고칠 것)
- 후보와 코스 화면에 다른 사람의 유튜브 썸네일이 크게 보임 → 릴스에 그대로 쓸지 미정

## 2026-11-29 (일) 06:40 — 3·4단계 첫 실행 (runs/20261129-course-01) 과 v2
**누가**: 사용자가 맥에서 실행, Claude가 결과 검토·수정

**결과**
- 앱 후보가 Chrome 시험 때와 달랐음(같은 첫 끼인데 양배추 계란볶음 / 양배추 라면 / 새우볶음밥) → 앱 추천은 매번 달라질 수 있음. run.json과 app.json에 그때 나온 결과를 남기는 이유
- 고른 후보 이름과 저장된 이름이 다름: 양배추 계란볶음 → "양배추 계란전", 양배추 라면 → "윤남노 셰프의 비법라면". 저장 이름은 유튜브 레시피 제목
- script_writer v1: Claude 자체 점검 2개 어김(실명, 화면과 자막 불일치), 코드 점검 1개. Claude가 실명 메뉴를 지어내지 않고 [앱 결과 3] 자리표시자로 둠 → 점검 장치가 실제 문제를 잡음
- 화면 확인(Claude가 스크린샷 직접 봄): 후보 썸네일에 다른 크리에이터 얼굴, "65kg→44kg" 같은 다이어트 문구가 보임. 코스 탭은 카드 한 장(남의 썸네일)만 보여서 코스 장면으로 약함

**고친 것 (v2)**
- app_recorder: 화면마다 남의 썸네일 위치(thumb_boxes)를 남겨 5단계에서 자동으로 흐리게. 메뉴는 앱이 고른 이름(menu), 유튜브 제목은 saved_title로 따로 기록. 코스 장면으로 첫 끼 화면의 "이어 먹는 끼니" 목록(course_on_recipe) 추가
- prompts/script_writer_v2.md: saved_title은 자막에 쓰지 말 것, 썸네일 내용 언급 금지. 코드 점검에 saved_title 노출 검사 추가
- 재실행 폴더 runs/20261129-course-02 (1·2단계 결과는 course-01에서 복사)
- (06:45) course-02 3단계 실패: 저장 직후 /folder/none으로 바로 가서 레시피 카드가 안 보임(60초 대기 초과). 저장이 비동기라 경쟁 상태로 보임 → 홈의 폴더 카드("레시피 N 개")가 뜰 때까지 기다린 뒤 눌러 들어가게 고침. 실패하면 app/error.png와 error.txt를 남기게 함
- (06:47) 다시 실패: 앱이 지나온 화면을 숨겨 둔 채 남겨서 <main>이 3개 → 보이는 main만 읽게 고침 (main:visible)
- (06:50) course-02 3·4단계 성공. 후보: 양배추 계란볶음밥 / 새우 부추전 / 양배추 샐러드 → 주재료 우선으로 계란볶음밥, 샐러드 고름. 저장 이름은 "양배추 볶음밥", "강남 한정식집 스타일 샐러드"(유튜브 제목). 대본 v2: 11장면, AI 장면 1개(생양배추 훅), Claude 자체 점검 어김 1(자막 길이), 코드 점검 0. 썸네일 위치는 후보 화면부터 3~4개씩 기록됨
- v1 대 v2: 자체 점검 어김 2 → 1, 코드 점검 1 → 0, 실명 노출 0

## 2026-11-29 (일) 12:00 — 대본 승인, 5단계 준비
- 11:55 사람이 course-02 대본 승인(수정 없음). 5단계는 Hypit으로 하기로 사람이 결정(조립 스크립트 대신)
- 5a `pipeline/clip_prep.py`: 앱 장면 클립 + 흐림. 처음엔 녹화 영상에서 잘랐는데 Playwright 녹화가 360x640 화면을 720x1280 틀 왼쪽 위에 회색 여백으로 넣어서(확대 안 함) 흐림 위치가 어긋남 → 장면마다 찍은 스크린샷을 원본으로 바꿈. 코스 화면의 유튜브 플레이어(iframe)가 흐림에서 빠짐 → 이번 run은 app.json에 manual_blur로 직접 추가(run.json에 기록), 녹화 코드는 iframe, video까지 잡고 숨은 요소는 빼게 고침, 스크린샷 배율 2 → 3
- Claude가 클립 프레임을 직접 보고 흐림 위치 확인(render/check_frames.jpg)
- 5b `.claude/commands/render-reel.md` + `docs/tasks/render_hypit.md`: 맥 Claude Code에서 Hypit으로 렌더링, HiAPI는 이미지 모델만
- 관찰: 코스 목록에는 유튜브 제목 기반 저장 이름("강남 한정식집 스타일 샐러드")이 보이는데 자막은 앱이 고른 이름("양배추 샐러드") → 화면과 자막이 다르게 읽힘. 앱(SWAI)에서 코스 목록에 고른 메뉴 이름을 보여 주게 고치는 게 근본 해결

## 2026-11-29 (일) 15:30 — Hypit 렌더 1차 (Claude Code)와 4번 장면 수정
- Claude Code가 /render-reel로 렌더링: 1080x1920, 30fps, 36.5초, 자막 11개 일치, GPT Image 2 호출 1번(HiAPI), FFmpeg가 없어 한 번 멈췄다가 사용자가 brew로 설치
- Claude Code 자체 확인에서 4번 장면(first_meal_saved)에 남의 유튜브 플레이어가 흐림 없이 보여 checks_passed=false로 기록, 게시 안 함 → 같은 종류의 빈틈이 두 번째로 사람 개입 없이 잡힘
- app.json에 first_meal_saved.manual_blur 추가(run.json 기록), clip_prep 다시 실행. 녹화 코드는 이미 iframe을 잡게 고쳐져 있어 다음 run부터는 수동 추가 필요 없음
- 남은 작은 문제: 7, 8번 긴 자막의 상자 오른쪽 여백 잘림(Claude Code 메모), Hypit이 무음 오디오 트랙을 넣음

## 2026-11-29 (일) 16:00 — 방향 전환: 클론 모드
- 사람 피드백(15:51): 1차 렌더는 원본을 거의 안 닮은 앱 화면 슬라이드라 올릴 수 없음. Hypit을 쓴 이유는 터진 영상을 거의 그대로 가져오고 요소만 바꾸기 위해서. 썸네일 흐림은 앱을 못생기게 만들고 필요 없음. Claude가 덧붙인 제한이 너무 빡빡했음. 원본이 터진 이유는 내용이 쓸모 있고 소리와 영상 느낌이 좋아서라고 봄
- 바꾼 것
  - `config/brand_rules.md` v2(v1은 brand_rules_v1.md로 보관): 원본을 가깝게 클론, 사용자 규칙만 남김(돈/낭비 프레임, 타협 표현, 계몽, 배달 비하, 앱이 안 만든 메뉴, ! · —). 원본 화면과 소리를 결과물에 직접 넣지 않는 것만 유지
  - `config/reels.yaml`: blur_thumbnails false, 금지어에서 소분 뺌
  - 새 단계 `pipeline/fetch_reference.py`(맥, yt-dlp): 고른 쇼츠 mp4를 runs/<run>/reference/에 받음(.gitignore, 참고용)
  - 새 단계 `pipeline/clone_brief.py` + `prompts/clone_brief_v1.md`: 그대로 둘 것, 바꿀 것, 자막, 앱 화면 위치, 소리, Hypit 지시문 → clone_brief.md 승인
  - 새 명령 `.claude/commands/clone-reel.md`: Hypit이 원본 파일과 지시서로 클론. 유료 요청 10개 넘으면 멈추고 보고
- 1차 렌더(render-reel, 앱 슬라이드)는 비교 자료로 남김
- (16:15) 사람이 fetch_reference(원본 36초, 2160x3840)와 clone_brief를 실행. 지시서: 샷 순서와 손질 정보는 그대로, 라벨 3개를 앱 코스(덮밥, 계란볶음밥, 샐러드)로, 훅은 낭비 대신 선택 문장으로, 엔딩은 앱 코스 화면. 자체 점검 어김 0
- 코드 점검 2개는 지시서가 앱 화면을 키 대신 파일 경로로 적어서 생긴 것 → 둘 다 받게 고치고 `--relint`(API 호출 없이 다시 점검) 추가 → 0개
- `tools/hiapi_balance.py`: HiAPI 잔액을 run.json에 기록. 첫 렌더 뒤 잔액 $0.02, 누적 사용 $0.08 (무료 200 크레딧은 약 $0.10이었던 것으로 보임). 클론은 영상 생성이 여러 번 필요해 충전 필요
- (16:20) 사람 방향: 릴스는 앱 홍보가 아니라 채널 존재를 알리는 게 우선, 앱 코스 화면도 넣지 않음, 원본 거의 그대로 → brand_rules v2에 "릴스의 쓰임" 추가, reels.yaml use_app_in_reels false, `prompts/clone_brief_v2.md`(최소 변경, 사람 지시 우선), clone_brief에 `--direction` 추가(run.json에 기록), app.json 없어도 동작
- (16:25) 사람 피드백: 가치를 "즐거움"으로 바꿨으니 "버린다"를 금지어처럼 엄격하게 막을 필요는 없음 → brand_rules: 돈/낭비를 릴스의 메시지로 삼지 않는 것만 남기고, 지나가는 실용적 언급은 허용. 코드 금지어는 "어쩔 수 없이", "돈이 없어서" 두 개만(맥락 판단은 Claude 자체 점검)
- (16:30) 사람 피드백: 클론이면 "무엇을 바꿀지"만 정하면 됨 → `prompts/clone_brief_v3.md`: 지시서는 바꿀 목록(요소, 원본, 바꾸면, 이유)만. 나머지는 원본 그대로가 기본. `config/reels.yaml` default_swaps(원본 크리에이터 표시 → 넣지 않거나 @palettekitch.en, 원본 소리 → 생성 자연음)는 매번 들어감. clone-reel 명령도 "swaps 말고는 전부 원본 그대로"로 고침

## 2026-11-29 (일) 17:10 — 클론 plan (Claude Code, /clone-reel, 빌드 안 함)
- 승인된 clone_brief(v3, 바꿀 것 2개)로 `runs/20261129-course-02/hypit_clone/` 만들고 `hypit plan`까지만 실행(사용자 지시). 빌드와 유료 요청 없음
- 원본 읽기: 36초, 고정 탑뷰, 손만 나옴, 점프컷 약 25개, 자막 16개(시간 + 짧은 문장, 제목만 손글씨체), 워터마크 @dabung_meal → @palettekitch.en
- 구성: GPT Image 2로 세트 정지 이미지 1장 → Seedance 2.0(1080p, 자연음) 4개 요청(10/9/9/8초)에 참조로 넣어 같은 부엌 유지. 자막과 워터마크는 Hypit 글자로 얹음
- plan: 유료 5건, 정가 약 $26.28. 720p면 약 $10.59, fast 720p 약 $6.42, mini 720p 약 $1.34
- 결정 필요: 모델/해상도, HiAPI 충전(잔액 $0.02), 원본의 미피 인형(라이선스 캐릭터) → 계획은 일반 토끼 인형으로 바꿔 둠(brief swaps 밖 변경이라 사람 확인 필요)
- Claude Code 메모(17:00): 앞선 /render-reel 실행 기록은 15:30 항목에 있음. 걸린 시간 약 40분
- (17:10) hypit plan(Claude Code): 1080p Seedance 2.0이면 한 편 약 $26.28 → 사람 결정: Seedance 2.0 mini 720p(약 $1.34)로 먼저, 미피 인형(라이선스 캐릭터)은 일반 토끼 인형으로
- (17:10) 윤리 논의: 원본이 개인 크리에이터가 직접 찍은 영상이라 문장까지 가져오는 건 걸림. 인스타는 원본 아닌 콘텐츠를 추천에서 빼서(우리 목표인 채널 알리기와 충돌) 이 점도 고려. 사람 결정: 자막은 같은 정보를 우리 말투로 다시 쓰기(기본 교체에 추가), 한 줄 더하기와 출처 표시는 하지 않음. clone-reel에 자막 표 승인 단계(3b) 추가
- (17:56) HiAPI 대시보드(사람 확인): 무료 할당량 $0.10, 총 호출 2번, 누적 $0.08 → GPT Image 2 2K 장당 약 $0.04로 보면 FFmpeg 때문에 멈춘 첫 빌드 시도도 실제로 과금됨(Claude Code는 과금 안 됐을 거라고 봤음). 실패한 시도도 비용으로 셀 것. 자동 충전은 꺼 둠, 1회 $10 충전 예정
- (18:00) 사람 결정: 장면 생성은 HiAPI 대신 힉스필드(구독, MCP 연결)로. 구독 플랜 크레딧은 MCP/CLI로 연결해야 쓸 수 있음(API는 별도 결제). config/reels.yaml에 generator: higgsfield_mcp. clone-reel: Claude Code가 힉스필드 MCP로 장면을 만들어 hypit_clone/assets/에 저장하고 Hypit은 편집만. 생성 전에 샷 목록, 모델, 크레딧을 보여 주고 사람 승인
- (18:19) 사람: Higgsfield Starter 월간 결제. 다음은 `claude mcp add --transport http --scope user higgsfield https://mcp.higgsfield.ai/mcp`, `/mcp`에서 로그인, 그다음 `/clone-reel runs/20261129-course-02`. HiAPI는 더 충전 안 함. 업그레이드는 결과 보고 결정

## 2026-11-29 23:25 · Claude Code · course-02 10샷 짧은 편집 (render_short)
- 한 일: 기존 Higgsfield 클립 10개(s01, s02, s03, s04a, s04b, s07, s08, s09, s11, s12)와 승인 자막 10줄, 글자만 있는 끝 장면(4초)으로 Hypit 로컬 렌더. render/reel_short.mp4, 21.9초, 1080x1920 30fps, 무음.
- 결정: 원본 mp4는 측정 증거로만 썼음(장면 전환 컷 시점, 자막 줄 픽셀 위치). SVML에는 넣지 않아 결과물에 원본 화면과 소리가 들어갈 수 없음. 끝 장면 색과 폰트는 runs/20261129-course-02/design_tokens.json 변수로 빼서 카드뉴스와 같이 씀.
- 막힌 곳: `hypit get`이 기존 파일을 덮어쓰지 않아 첫 렌더 파일이 남아 있었음(오류는 grep에 가려짐). 지우고 다시 내보내 확인. 제목 2줄째가 원본보다 길어 잘려서 줄여 맞춤.
- 크레딧: 0 (로컬 요청 23건). 걸린 시간: 약 25분.

## 2026-11-29 23:55 · Claude Code · 카드 템플릿 들여오기, 끝 장면 색 통일, 소리 버전
- 한 일: practical_ai/palette-cards의 config, templates, tools, samples를 레포에 복사(덮어쓴 파일 없음). card_style.json handle을 @palettekitch.en으로. 카드 7장 렌더(1080x1350, 3.2초, 금지 표현 0건). 릴스 끝 장면을 card_style 색과 Pretendard/Fredoka로 다시 렌더. 생성음 살린 reel_short_audio.mp4(컷마다 0.1초 페이드, 자막 5px 테두리 #1f1a17) 따로 저장, 무음 reel_short.mp4는 유지.
- 결정: handle은 config/reels.yaml(사람이 정한 우리 채널 @palettekitch.en)을 근거로 바꿈. 영상 위 자막 폰트(Gaegu, Gowun Dodum)는 원본 클론이라 그대로, 끝 장면만 카드 폰트로.
- 막힌 곳: 시스템 python에 playwright 없음 → .venv로 실행. Python 3.10 f-string 따옴표 오류 수정.
- 크레딧: 0.

## 2026-11-30 · Claude Code · 게시(tools/publish.py)와 반응(tools/review.py)
- 한 일: `tools/ig_api.py`(공용 클라이언트), `tools/publish.py`(릴스 resumable upload, 캐러셀, `--check`), `tools/review.py`(조회, 도달, 저장, 공유, 프로필 방문 → run.json review, `--due`로 24h와 7d 지점만), `config/instagram.yaml`.
- 결정: 사람이 직접 지시해 손으로 돌리는 도구(yes 입력 후 게시)로 tools/에 둠. 자동 게시 단계 pipeline/scheduler.py는 그대로(명세 → Antigravity 순서 유지). 호스트는 토큰으로 고름: EAA → graph.facebook.com, 그 밖(Instagram Login) → graph.instagram.com. AI 라벨은 is_ai_generated(Meta 문서 확인, 캐러셀은 부모 컨테이너에만).
- 확인: 게시 없이 `--check`만. 현재 .env 토큰은 EAA(Facebook Login)라 그걸로 조회됨(@palettekitch.en, 게시물 0, 한도 0/100). 확인 화면에서 no 입력 시 아무 요청도 안 보내는 것 확인.
- 막힌 곳: .env의 IG_USER_ID 끝에 `=`가 붙어 있어 계정 조회 실패 → 코드가 숫자가 아니면 멈추게 함. .env 값은 사람이 고칠 것. 인사이트에는 instagram_business_manage_insights 권한이 추가로 필요. 캐러셀 이미지 공개 URL 호스트는 미정(사람 승인 대기).
- 걸린 시간: 약 30분.
- (추가) Meta 대시보드가 "Instagram 로그인" 대신 "통합 로그인(Unified login)"으로 바뀌어 있었음. 통합 로그인 토큰도 EAA라 graph.facebook.com 그대로 씀(CLAUDE.md 규칙 유지). posts 앱 구성에 instagram_manage_insights 추가 → 토큰 문자열은 같고 권한만 늘어남(me/permissions 확인, 계정 insights 조회 성공). 사람이 IG_USER_ID의 `=` 고침. `--check` 통과: @palettekitch.en, 게시물 0, 한도 0/100. 막힌 곳: 토큰 발급 팝업이 Business Suite(업무용 로그인)로 넘어가 대시보드로 못 돌아옴 → 시크릿 창에서 Facebook 로그인으로 해결.
- (추가) `tools/ig_token.py`: debug_token으로 만료일과 권한 확인, 14일 안 남으면 fb_exchange_token으로 갱신(Instagram Login 토큰이면 refresh_access_token). 새 토큰이 유효하고 권한이 다 있고 더 늦게 만료될 때만 .env의 IG_TOKEN 줄을 바꿈(값 출력 안 함). `--github`이면 gh secret set으로 Actions 비밀값도 바꿈. publish.py, review.py가 시작할 때 자동으로 점검. 필요: .env에 IG_APP_SECRET(사람이 넣을 것). Meta 문서상 유효한 장기 토큰을 다시 교환하면 연장되는지는 확인 안 됨 → 같은 만료일이 돌아오면 대시보드에서 다시 생성하라고 안내하게 함.
- (추가) 음악: API로는 인스타 음악을 붙일 수 없음 → 앱에서 직접 올린 게시물을 `publish.py --record <링크>`로 run.json에 등록해 review.py가 추적하게 함.

## 2026-11-30 · Claude Code · 보고서 숫자 정리
- 한 일: `docs/report_numbers.md`. run.json, worklog, git 로그에서만 뽑음. 없는 값은 "기록 없음".
- 드러난 빈칸: 단계별 걸린 시간 대부분이 기록 없음(기록된 제작 시간은 약 65분뿐) → 게시물 하나 총 시간을 손 작업 2~4시간과 비교할 수 없음. 릴스 작업은 커밋 없음. 다음 run부터 단계 시작/끝 시각과 사람 검토 시간을 run.json에 남길 것.

## 2026-11-30 · Claude Code · 시간 기록 추가, 보고서 수정, 커밋
- 결정(사람): Reviewer 자동화(명세, Antigravity, Actions)는 보류, review.py 수동 실행.
- 한 일: `log_stage`가 started_at, ended_at, duration_s를 남김(단계마다 별도 명령이라 프로세스 시작 = 단계 시작). 사람 검토 시간은 `python -m pipeline.log_review --run ... --stage ... --start HH:MM --end HH:MM`. publish.py는 확인 화면에서 yes까지 걸린 시간(human_review_s)을 남김.
- report_numbers.md: s04를 "물리 문제, AI(Claude Code 프레임 비교)가 잡음"으로 옮김(사람 확인). 대화 타임스탬프 기준 시간표는 요청에 표가 빠져 있어 자리만 둠.
- 커밋: 코드, config, prompts, docs, run 폴더의 글 기록. .env, 원본 mp4(runs/*/reference/), 렌더와 생성 영상, 이미지, node_modules, .hypit 캐시는 .gitignore로 뺌.

## 2026-11-30 05:40 · Claude (claude.ai) · README 다시 쓰기
- 한 일: README를 지금 릴스 흐름 기준으로 다시 씀. 준비(키, Higgsfield MCP, Hypit), 단계별 명령과 사람이 하는 일 표, 설정 파일, 지키는 것, 다른 프로덕트에 쓰는 법, 예전 구조. 레포 링크 넣음.
- 근거: 각 모듈 docstring, .claude/commands/clone-reel.md, config/reels.yaml, worklog. 커밋은 안 함(사람이 확인 후).

## 2026-12-02 01:40~ · Claude (claude.ai, 사람이 "밤사이 직접 개발" 요청) · v2: 유입 가설 검정 파이프라인
- 배경(사람 결정, 12-01 밤 ~ 12-02 01시): 릴스 클론은 원본을 따라 했다는 댓글로 삭제(12-01 새벽). 스레드에 매일 밤 글을 올리고 같은 말을 인스타 사진 카드로 올리되, 파이프라인은 "어떤 글이 앱으로 사람을 데려오나" 하나만 본다. 가설: 문제 프레임(같은 재료로 질림) 글이 기능 소개 글보다 조회 1,000회당 앱 유입이 높다. 이어 먹기 사용과 재방문은 파이프라인 밖(앱 대시보드). AI 결과 확인은 횟수나 비율을 세지 않고 로그에 한 줄씩(가이드 요구 수준).
- 분업: CLAUDE.md는 "명세 → Antigravity"지만 사람이 이번엔 Claude가 직접 짜라고 함. 브랜치 v2-threads-hypothesis에만 올리고 main 합치기는 사람이 확인 후.
- 한 일:
  - 카드: practical_ai/palette-cards의 photo 카드 타입(사진 꽉 채움, 아래 어둡게, 헤드라인 두 줄, 작은 한 줄)을 tools/render_cards.py, templates/cards/card.css에 옮김. 카드에 id가 있으면 <id>.png로 저장, 사진이 없으면 렌더하지 않음. prompts/card_photo_v1.md(영어 사진 프롬프트), .claude/commands/card-photos.md(Higgsfield로 사진 생성, 크레딧 승인과 사람 검수 지점)
  - 스레드: tools/threads_api.py(텍스트 게시, 내 글 목록, 글별 insights, 토큰 갱신, 토큰 마스킹), tools/threads_post.py(plan의 하루 글을 yes 후 게시, 손으로 올린 글은 --record로 UTM 링크로 찾아 기록), config/threads.yaml(링크는 본문 마지막 줄로 고정. API로 올리든 손으로 올리든 같게)
  - 앱 방문: tools/app_visits.py(Supabase visits를 서비스 키로 읽기만, config/exclusions.json 적용, utm_content별 방문, 사람, 15초 안에 나감, 시간 모름)
  - 리뷰: pipeline/reviewer.py(plan의 글마다 UTM 링크로 스레드 글을 찾아 조회수, 그 링크로 들어온 사람 수, 1,000회당 사람. 게시 48시간 시점값을 run.json checkpoints에 한 번만 저장, 방문은 48시간 안의 것만. 판정: 중앙값 1.5배 이상 + 날짜순 짝 비교 과반, 조건마다 3개 미만이면 보류. report.md)
  - 인스타: tools/publish.py --image(사진 카드 한 장, 캡션은 plan의 ig_caption, AI 표시 켬), tools/image_host.py(앱 Supabase Storage 공개 버킷 pipeline-cards, 처음 쓸 때 만듦, PNG를 JPEG로 바꿔 올림. 인스타 게시 API가 JPEG만 받음)
  - 주간 글: pipeline/week_plan.py + prompts/week_plan_v1.md(영어, 조건 설명, 고정할 것, threads-post 스킬 원칙, 브랜드 규칙 중 글에 해당하는 부분만). --render로 링크, 규칙 점검, plan.md, cards.json, photo_prompts.md 다시 만듦
  - 첫 주 글: runs/week-20261202/plan.json(12-02~12-08, problem 4개 feature 3개 번갈아). ANTHROPIC 키가 없어 week_plan.py로 부르지 않고 Claude가 대화에서 같은 조건으로 직접 씀(plan.json source에 적음). 규칙 점검 걸린 것 없음. 사진은 아직 없음
  - config/experiment.yaml(가설, 판정 규칙, UTM, 주간 순서), config/exclusions.json, docs/hypotheses.md(사전 등록, 코드의 판정 규칙과 맞춤), analysis/funnel.sql(대시보드 재료)
  - .github/workflows의 schedule 제거(Notion 흐름이 매일 13:00, 20:30에 돌게 남아 있었음), README와 CLAUDE.md v2로, .env.example에 새 키 3개
- 확인: tests/ 14개(가짜 응답, 네트워크 없음), Python 3.10(맥 .venv와 같은 버전)과 3.13 둘 다 통과. Postgres 시각의 소수 자릿수가 5자리일 때 3.10 fromisoformat이 실패해서 parse_db_ts로 맞춤. app_visits는 실제 visits 표에서 뽑은 10줄로 같은 조건의 SQL 결과(Supabase에서 직접 실행)와 대조해 일치. 리뷰는 48시간 뒤 방문과 봇이 시점값에 안 들어가는지, 시점값이 덮어써지지 않는지 확인. 카드 7장 문구는 자리 시험 렌더로 두 줄 안에 들어가는 것 확인.
- 확인 못 한 것: 스레드, 인스타, Supabase 실제 호출(키 없음). 스레드 permalink 필드와 user insights clicks 응답 모양은 문서 기준. 아침에 --check부터.
- 드러난 것: 앱 visits의 last_seen_at이 12-01 오후 전 방문에는 비어 있음 → 그때 방문은 머문 시간 "모름"으로 따로 셈.

## 2026-12-02 01:50 · Claude (claude.ai) · 인스타 카드 말투를 잡지 카드뉴스 톤으로
- 사람 요청(01:48, 레퍼런스 이미지 5장): 카드에 "질림" 같은 말투 말고 인스타 레퍼런스처럼("조금 다릅니다", "누구길래?", "~한 말들", 작은 윗줄).
- 한 일: photo 카드에 kicker(헤드라인 위 작은 줄) 추가, kicker가 있으면 브랜드명은 맨 아래 작게. 헤드라인 88px. 첫 주 카드 7장과 인스타 캡션을 다시 씀(조건마다 kicker와 캡션 마지막 줄 같게). 스레드 글(반말)은 그대로. prompts/week_plan_v2.md(카드 톤 지침, card_kicker), config가 v2를 가리킴. card_lint에 card_only(질림, 국룰: 카드와 캡션에만 warn).
- 확인: 자리 시험 렌더 7장 모두 두 줄 안. 테스트 14개 통과.

## 2026-12-02 02:00 · Claude (claude.ai) · 카드 말투를 문서로, 양배추 빼기
- 사람 요청(01:59): 오늘 카드만이 아니라 앞으로 파이프라인이 레퍼런스 톤을 쓸 수 있게 문서화나 스킬로. 양배추는 당분간 언급하지 않기.
- 한 일: config/card_voice.md(레퍼런스 헤드라인, 패턴 4가지, 카드 형식, 하지 말 것, 우리 좋은 예와 고친 예). 레퍼런스 스크린샷 5장 docs/references/card_voice/. prompts/week_plan_v3.md는 card_voice.md를 통째로 넣고 avoid_words를 넣음(말투를 바꿀 때 프롬프트 새 버전 없이 card_voice.md만 고치면 됨). config/experiment.yaml에 card_voice, avoid_words: [양배추]. text_issues가 avoid_words를 모든 글에서 warn으로 검사. .claude/skills/palette-card-copy(Claude Code에서 카드 문구 쓰고 고칠 때, 사람이 고친 말투를 card_voice.md 예시에 쌓기). 첫 주 1202 글의 양배추를 콩나물로(글, 카드, 캡션, 사진).
- 확인: 테스트 16개(양배추 warn, 질림은 카드에서만 warn, 프롬프트에 card_voice와 avoid_words가 들어가는지). plan.md 규칙 점검 7개 모두 걸린 것 없음.

## 2026-12-02 02:15 · Claude (claude.ai) · 스레드 토큰 받기 도우미
- 한 일: `python -m tools.threads_api --setup`. Graph API Explorer에서 받은 짧은 토큰을 보이지 않게 붙여 넣으면, .env의 THREADS_APP_SECRET으로 60일 토큰으로 바꾸고 /me로 user id를 찾아 THREADS_TOKEN, THREADS_USER_ID를 .env에 씀(값 출력 안 함, 오류 메시지에서도 가림). 토큰이 셸 기록에 남지 않게 curl 대신 이걸로. .env.example에 THREADS_APP_SECRET. 테스트 17개.
- 근거: Meta 문서 long-lived tokens(grant_type=th_exchange_token, Threads App secret), get started(Threads Tester 초대, 웹사이트 권한에서 수락).

## 2026-12-02 02:45 · Claude (claude.ai) · 밤 게시를 승인 요청 방식으로
- 사람 결정: 맥은 대체로 켜져 있으니 21시쯤 승인 요청을 보내고, 채팅에서 yes 하면 바로 올리기.
- 한 일: threads_post.py, publish.py에 --yes(채팅에서 받은 승인, run.json에 approved_via: chat). 예약 작업(매일 20:46 KST, 맥 필요): 오늘 글과 카드를 보여 주고 승인을 받으면 두 군데 게시, 이어서 리뷰. hypotheses.md 고정 조건에 게시 시각(승인 즉시, 22시 넘으면 다시 물음)을 데이터 보기 전에 적음. .venv-linux는 gitignore(맥 안 리눅스 셸용 환경).
- 막힌 곳: 맥 안 리눅스 셸에서 graph.threads.net, fztcakiphhlledxaxtin.supabase.co가 허용 사이트에 없어 막힘(graph.facebook.com, pypi는 됨). 사람이 허용 사이트에 추가해야 예약 작업이 돌 수 있음.

## 2026-12-02 03:10 · Claude (claude.ai) · Collector v2
- 사람 요청: 지난주 결과를 다음 주 글에 쓰기, 그리고 Collector는 그래도 써야 함.
- 확인: 스레드 키워드 검색은 threads_keyword_search 앱 심사 전에는 로그인한 사용자 본인 글만 검색됨(Meta 문서). 발표 전 심사는 어려움. 비공식 스크래퍼는 v1에서 스크래핑을 접고 공식 API로 간 이유와 맞지 않아 안 씀.
- 한 일: pipeline/collect.py(앱 events에서 사람들이 입력하거나 고른 메뉴, 우리 스레드 글 댓글을 아이디 없이, 글별 48시간 시점값과 판정 → collect.json, collect.md, 둘 다 gitignore). tools/threads_api.py replies(), threads.yaml에 threads_read_replies. prompts/week_plan_v4.md(지난주 자료는 소재 고르기에만, 댓글 문장 옮기지 않기, 조건 안 바꿈), week_plan --from. v1 collector.py는 기록으로 둠. 테스트 20개(3.10, 3.13).
- (02:58 추가) 사람 판단: 댓글은 대부분 자기 채널 키우려는 홍보라 소재 신호가 아님 → collect.replies: false로 끔. threads_read_replies 권한은 안 받아도 됨. 보고서 재료: "스레드 댓글은 쓰임 신호가 아니어서 앱 안 입력(메뉴)을 소재 신호로 씀".

## 2026-12-02 03:20 · Claude (claude.ai) · 트렌드와 주제 갈래
- 사람 판단: 앱 사용자가 아직 없어 앱 데이터만으로는 소재가 안 나옴, 요즘 유행은 보고 올리고 싶음. 카드뉴스가 재료 얘기만 되지 않게 주제 갈래 6개 전부 쓰기.
- 결정과 이유: 유튜브(공식 API, 키와 허용 사이트가 이미 있음)에서 메뉴와 재료 "이름"만 모음. 한 영상을 따라 하면 v1처럼 베낀 게 되므로 제목, 훅, 순서는 안 가져오고, 서로 다른 채널 3곳 이상에서 보인 이름만 트렌드로 침. 스레드 키워드 검색은 앱 심사 전이라 못 씀.
- 한 일: pipeline/trends.py(쇼츠 검색 → Claude가 제목에서 메뉴와 재료 이름 추출, prompts/trend_extract_v1.md → 채널 수로 걸러 상위 10개, trends.json은 gitignore), collect.py가 트렌드를 collect.md에 넣음(collect.youtube_trends). 주제 갈래 6개와 조건별 회전 순서(config), week_plan이 날짜마다 조건과 갈래를 정해 프롬프트에 넣고 결과를 검사(prompts/week_plan_v5.md). hypotheses.md에 주제 회전 규칙을 데이터 보기 전에 적음. 첫 주 plan에 pillar one_ingredient. 테스트 25개.
- 확인 못 한 것: 유튜브 검색과 Claude 추출 실제 호출(이 환경에 키 없음). 일요일 첫 실행 때 quota와 결과 확인.

## 2026-12-02 03:25 · Claude (claude.ai) · 릴스 생성물 정리
- 사람 결정: 최종본에서는 릴스 이야기를 꺼내지 않음. 파이프라인 폴더의 릴스 관련 생성물은 지우고 코드는 남김.
- 한 일: git에서 지움 runs/20261129-course-01, runs/20261129-course-02(대본, 클론 지시서, 샷 프롬프트, Hypit 편집 파일, 렌더 기록), docs/outliers-1129.md, docs/report_numbers.md, samples/cabbage_cards.json, samples/out/render_cards.json. git 기록에는 남아 있어 필요하면 되살릴 수 있음. README의 v1 설명을 "이전 코드" 한 문단으로 줄임. pipeline/ 코드, prompts, .claude/commands, config는 그대로.
- 맥에만 있는 파일(커밋 안 된 영상, 이미지, 원본 다운로드, node_modules)은 사람이 지움.

## 2026-12-02 18:45 · Claude (claude.ai) · 인스타 카드뉴스를 캐러셀로
- 사람 결정(18:40): 카드 한 장이 아니라 캐러셀.
- 한 일: 글마다 표지 사진 카드 + 글자 카드 2장(card_slides) + 고정 마지막 장(config week_plan.carousel.end_slide). week_plan이 cards.json에 글별 쪽수를 넣고 posts[].carousel에 파일 목록. render_cards.py --only <글 id>(그 글 카드만), 쪽수는 카드마다. publish.py --carousel-post <글 id>(카드를 한 장씩 Supabase Storage에 올려 캐러셀 게시, 캡션은 ig_caption). prompts/week_plan_v6.md(글자 카드 지침: 문제 글의 마지막 글자 카드는 앱 언급 없이 질문). 첫 주 7개 글의 글자 카드를 Claude가 대화에서 씀(사람 검토 전). /card-photos와 README를 캐러셀 기준으로. 테스트 26개. 사진은 표지 한 장만 필요해서 크레딧은 그대로.

## 2026-12-02 19:15 · Claude (claude.ai) · 글이 앱의 가치로 끝나게
- 사람 판단(18:55~19:12): 캐러셀 글자 카드가 대충이고 가치가 안 느껴짐. 가치는 "밥을 만족스럽고 즐겁게 잘 챙겨 먹는 경험을 드릴게요"이고, 같은 재료로 다른 메뉴를 찾는 건 수단. "고른 한 끼"가 아니라 "오늘 고른 한 끼". 가치만 다룬 카드뉴스는 무거워서 만들지 않음.
- 한 일: brand_rules.md 가치에 사람 문장. 첫 주 문제 글 4개의 앱 소개를 같은 두 줄로("그래서 남은 재료로 오늘 먹고 싶은 한 끼를 찾아 주는 걸 만들었어 / 버티는 저녁 말고, 먹는 게 즐거운 저녁"), 기능 글 3개는 마지막 질문 앞에 같은 한 줄("먹는 게 즐거운 저녁이었으면 해서"). 마지막 장 "오늘 고른 한 끼가 다음 끼니까지 / 즐겁게 잘 챙겨 먹는 저녁, 팔레트키친". prompts/week_plan_v7.md. hypotheses.md 고정 문장 갱신(첫 글 게시 전이라 데이터 없음).
- 남은 것: 캐러셀 안쪽 장을 "한 장에 한 끼, 사진 위 설명 아래"로 다시 설계(사진 장수와 앱 코스 결과 필요). 오늘은 스레드만 올리기로 제안.

## 2026-12-02 19:50 · Claude (claude.ai) · 게시 시간 21시 → 20시
- 사람 결정(19:49): 21시는 늦은 느낌, 20시로. 첫 글 전이라 데이터 없음. experiment.yaml post_time 20:00, 승인 요청 19:46, 21:00 넘으면 다시 묻기. hypotheses.md, README, CLAUDE.md 갱신. 예약 작업 시간도 19:46으로.
