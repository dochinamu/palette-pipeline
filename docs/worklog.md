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

## 2026-12-02 · Claude Code · week-20261202 카드 사진 1202-problem (/card-photos)
- 한 일: Higgsfield MCP GPT Image 2.6(medium, 1k, 4:5)로 photos/1202-problem.png 1장(896x1120), photo_prompts.md 프롬프트 그대로. 카드 1장 렌더 cards/1202-problem.png(금지 표현 점검 통과). 이 포스트만 하라고 해서 임시 cards.json(이 카드 하나)으로 렌더.
- 결정: 견적 low 0.75 / medium 1 / Nano Banana 1 크레딧 → 사람이 medium 선택(자연스러운 질감).
- 점검(card_photo_v1): 통과. 수저, 그릇 정상, 1인분 집밥, 글자와 로고 없음, 아래 1/3 빈 식탁. 숟가락 머리가 kicker 줄 끝("결말")에 살짝 겹침.
- 크레딧: 1 (잔액 162 → 161 예상). 게시 안 함. 걸린 시간: 약 10분.

## 2026-12-02 20:50 · Claude (예약 작업) · 첫 글 1202-problem 스레드 게시
- 사람 결정(20:49): 스레드만 올림. 인스타 캐러셀은 사진을 더 넣는 설계로 바꾸기로 해서 오늘은 안 올림.
- 한 일: threads_post --yes로 게시(20:50 KST, https://www.threads.com/@superdochii/post/DgcfJiiI1jB). reviewer 실행, 판정 보류(조건마다 3개 필요).
- 막힌 곳: week_plan.finish()가 plan.json을 carousel_cards()보다 먼저 저장해서 posts[].carousel이 plan.json에 안 남음. 이번엔 cards.json 순서로 plan.json에 직접 채움(코드는 그대로). 기기 셸에서 레포 안 venv는 삭제 권한 문제로 설치 실패, 레포 밖 venv 사용. 카드 렌더는 기기에 Chromium이 없어 클라우드에서 렌더 후 복사(지금 카드 4장은 캐러셀 재설계 전 버전).
- 걸린 시간: 약 15분.

## 2026-12-02 21:00 · Claude (예약 작업 대화) · 스레드 주제 "집밥" 고정
- 사람 결정(20:58): 실험 전 글은 Food Threads, 집밥, Cooking Threads에 올렸음. 앞으로 "집밥" 하나로 계속. 숫자 보기 전이라 고정 조건에 추가.
- 한 일: config/threads.yaml publish.topic_tag: 집밥. threads_api.create_text(topic_tag=), threads_post가 미리보기에 "주제" 줄을 보여 주고 게시 때 보내고 run.json에 남김(1-50자, 마침표와 & 금지는 스레드 문서 2026-12-02 확인). hypotheses.md 고정하는 것에 추가. 테스트 1개 추가.
- 막힌 곳: 전체 pytest를 한 번에 돌리면 test_threads_api 3개가 실패(파일만 돌리면 6개 통과). 다른 테스트가 .env를 먼저 읽어 테스트용 토큰을 덮는 순서 문제로 보임, 이번 변경 전 테스트도 같이 실패. 안 고침.
- 1202-problem은 결정 전에 주제 없이 올라감(예외로 기록).

## 2026-12-02 21:45 · Claude (예약 작업 대화) · 인스타 캐러셀 한 장에 한 끼
- 사람 결정(21:30~21:40): 앱에서 받은 "전자레인지 콩나물밥 코스"(전자레인지 콩나물밥, 콩나물국, 콩나물 무침, 콩나물 불고기, 초간단 콩나물밥) 메뉴를 나열. 앱 화면과 유튜브 썸네일은 안 넣음. 한 장에 한 끼(사진 위, 설명 아래).
- 한 일: render_cards.py에 meal 카드(사진 위 860px, 아래 끼니 순서, 메뉴 이름, 한 줄 소개), card.css. week_plan: card_slides에 photo가 있으면 meal 카드, photo_prompts.md에 끼니 사진 프롬프트 추가, plan.json을 캐러셀 목록 만든 뒤 저장하도록 순서 고침. /card-photos가 끼니 사진도 만들게. config experiment.yaml app_menus에 코스 기록. 1202-problem: 표지 sub를 "전자레인지 콩나물밥에서 이어지는 다섯 끼"로, 안쪽 4장(둘째~다섯째 끼니). 테스트 1개 추가, test_week_plan 8개 통과.
- 남은 것: 끼니 사진 4장(photos/1202-problem_2~5.png)은 맥 Claude Code의 /card-photos(Higgsfield)로. cards/의 _2~_4.png는 이전 글자 카드라 다시 렌더될 때 덮어씀. 다음 주 글 프롬프트(week_plan_v7)는 아직 글자 카드 기준, 한 끼 카드로 바꿀지 사람이 정함.

## 2026-12-02 22:20 · Claude Code · 1202-problem 끼니 사진 4장 + 캐러셀 렌더 (/card-photos)
- 사람 결정: 한 장에 한 끼, 끼니 사진 4장 생성 승인(견적 장당 1크레딧, 표지와 같은 GPT Image 2.6 medium 1k 4:5).
- 한 일: photos/1202-problem_2~5.png(896x1120)와 각 .prompt.txt(photo_prompts.md 프롬프트 그대로). render_cards.py --only 1202-problem로 캐러셀 6장(표지, 끼니 4장, 마지막 장, 1080x1350) 렌더, 글자 규칙 점검 통과. run.json stages에 4줄.
- 점검(card_photo_v1): 4장 모두 통과. 수저·그릇 정상, 1인분 집밥, 글자와 로고 없음. 넷째(불고기) 접시가 약간 큼.
- 크레딧: 4 (161 → 157 예상). 게시 안 함. 걸린 시간: 약 10분.

## 2026-12-02 22:35 · Claude Code · 끼니 카드 배치를 사진 전체 + 아래 흰 글씨로
- 사람 결정: 둘째 장부터 참고 이미지(사진이 카드 전체, 아래쪽 어둡게, 그 위 흰 굵은 제목과 설명)처럼.
- 한 일: render_cards.py meal 카드를 사진 전체 배경 + 아래 어둡게(.shade) + 아래쪽 글자(끼니 순서, 메뉴 이름, 한 줄 소개, 로고와 쪽수)로. card.css .meal 교체. 1202-problem 6장 다시 렌더, 글자 규칙 통과. 표지와 마지막 장은 그대로.
- 걸린 시간: 약 10분.

## 2026-12-02 22:55 · Claude (예약 작업 대화) · 마지막 장 새 디자인, 앱 새 색
- 사람 판단: 마지막 장이 안 예쁨. 참고(사진 흐리게 + 반투명 프로필 카드)처럼, 다만 팔로우 대신 앱 접속. 포인트는 "오늘 고른 한 끼로 다음까지 버티기"가 아니라 "한 끼 한 끼를 맛있고 즐겁게". 앱 색을 peach, sun kiss, citron으로 바꿨음.
- 한 일: 마지막 장 = 그 글 표지 사진을 흐리고 어둡게, "한 끼 한 끼를 / 맛있고 즐겁게", 반투명 흰 카드(앱 아이콘, 팔레트키친, "오늘 먹고 싶은 한 끼를 골라 보세요", "앱 열기" 버튼), 아래 "링크는 프로필에 있어요"(인스타 카드는 링크 불가). experiment.yaml end_slide에 box, week_plan이 마지막 장에 표지 사진을 넣음. 앱 아이콘은 palette-kitchen-app src/app/icon.svg 그대로 templates/cards/app_icon.svg. card_style.json 색을 앱 globals.css에 맞춤(point #ffb181, point_ink #c8642c, point_light #dfde9b, surface #ebd1bb). card_voice.md에 사람 표현 추가. 1202-problem 6장 다시 렌더(클라우드에서, 기기에 Chromium 없음).
- 남은 것: 스레드 글의 고정 문장("남은 재료로 오늘 먹고 싶은 한 끼", "버티는 저녁 말고")은 실험 고정 조건이라 안 건드림. 바꿀지는 사람이 정함.

## 2026-12-02 23:10 · Claude (예약 작업 대화) · 마지막 장을 참고 카드 배치로
- 사람 판단: 흐린 표지 사진 말고 다른 배경, 글씨 크기와 배치는 참고 카드(작은 두 줄, 점 세 개, 반투명 프로필 카드)처럼. 지금은 촌스러움. 앱 색은 흰 까치밥나무 열매 사진에서 뽑은 색.
- 한 일: 배경을 그 글의 끼니 사진 4장 2x2(흐리지 않고 어둡게만, 끼니 사진이 4장일 때, 아니면 표지 사진). 위쪽 작은 두 줄 "한 끼 한 끼를 맛있고 즐겁게 / 프로필 링크에서 팔레트키친 열어 보기", 점 세 개, 앱 카드(아이콘, 팔레트키친, "오늘 먹고 싶은 한 끼 고르기", 앱 열기). 로고와 쪽수 뺌. 버튼은 진한 주황 대신 피치 바탕에 진한 글씨(열매 사진의 부드러운 색에 맞게). render_cards가 tiles 사진도 있는지 확인. 1202-problem 6장 다시 렌더.

## 2026-12-02 23:04 · Claude (예약 작업 대화) · 1202-problem 인스타 캐러셀 게시
- 사람 결정: "앱 열기" 글씨 흰색, 그다음 yes("그래").
- 한 일: publish --carousel-post 1202-problem --yes, 6장, 23:04 KST, https://www.instagram.com/p/DgcudkbD_ey/
- 막힌 곳: config/instagram.yaml ai_generated.carousel이 false라 AI 라벨 없이 올라감(사진은 AI로 만듦, README 규칙 위반). carousel: true로 고침. 이 글은 사람이 앱에서 AI 정보 라벨을 붙일 수 있는지 확인.
- 23:09 발견(사람): 올라간 6장째의 "앱 열기"가 검은 글씨. 원인: 흰 글씨 버전을 기기로 복사할 때 같은 경로의 이전 파일(검은 글씨)이 들어감, 복사 뒤 확인을 안 함. 흰 글씨 버전을 다시 넣고 픽셀로 확인함. 게시물 사진은 API로 바꿀 수 없음.
- 23:20 사람 판단: 표지 작은 줄 "1인 가구 장보기의 흔한 결말", "전자레인지 콩나물밥에서 이어지는 다섯 끼"가 말투가 이상함. kicker를 "혼자 사는 집 냉장고 이야기"(12-08 문제 글과 같은 말), 아래 sub는 뺌. 표지 다시 렌더, 기기 파일과 픽셀 대조로 확인(마지막 장 흰 글씨도 확인).
- 23:25 사람 제안: 표지를 콩나물만 가득한 사진으로(안쪽 끼니 사진들과 같은 구도가 반복됨). plan.json card.photo를 photos/1202-problem_cover.png로, card.photo_prompt(표지 전용 프롬프트)를 넣음. week_plan.photo_prompts가 photo_prompt가 있으면 그걸 씀, cards.json에는 안 넣음. 사진은 맥 /card-photos로(1크레딧).

## 2026-12-02 23:15 · Claude Code · 1202-problem 새 표지 사진 (/card-photos)
- 사람 결정: 콩나물만 가득한 표지 사진 생성 승인(1크레딧, GPT Image 2.6 medium 1k 4:5).
- 한 일: photos/1202-problem_cover.png(896x1120)와 .prompt.txt(photo_prompts.md 그대로). 6장 다시 렌더, 글자 규칙 통과. run.json stages에 1줄.
- 점검: 통과. 그릇·수저·글자·로고 없음. 아래 1/3은 콩나물로 차 있지만(의도한 구도) 그림자 덕에 흰 글씨가 읽힘.
- 크레딧: 1 (157 → 156 예상). 이미 23:04에 올라간 인스타 게시물은 그대로(사진 교체 불가). 걸린 시간: 약 5분.

## 2026-12-02 23:40 · Claude (예약 작업 대화) · 앞으로의 흐름(사람 승인: "응응")
- 사람 결정: 스레드는 매일 그대로, 인스타는 사람이 고른 글만 주 2~3개, 준비는 주 시작에 몰아서.
- 한 일: prompts/week_plan_v8.md(인스타 = 재료만 가득한 표지 사진 프롬프트 card_photo_prompt + 앱이 실제로 낸 코스의 끼니 카드(최대 4) + 앱 카드, 캡션 끝줄 고정 "오늘 먹고 싶은 한 끼는 프로필 링크에서 골라 보세요.", 방향 "한 끼 한 끼를 맛있고 즐겁게". 스레드 조건 문장은 v7 그대로). experiment.yaml prompt를 v8로. week_plan: Slide.photo_dish, Post.card_photo_prompt, finish가 끼니 사진 경로와 _cover 경로를 정함. card_voice kicker 정리. 테스트 9개 통과. 예약 작업 "팔레트키친 밤 게시 승인" 지시문 갱신(레포 밖 venv, 렌더는 맥 /card-photos, 인스타는 카드 준비된 날만, AI 라벨 확인, 옮긴 파일 다시 확인, 주제 집밥).
- 남은 것: 스레드 고정 문장 두 줄을 새 방향으로 바꿀지(사람), 이번 주 인스타 올릴 글 고르기(사람), 1202 인스타 재게시(사람이 앱에서 지운 뒤, 캡션 번호).
- 23:50 사람 판단: 끼니 카드를 앱 코스가 있을 때만 만들 필요 없음, Claude가 고르면 됨. 다만 콩나물전 같은 낯선 메뉴 말고 대중적인 메뉴. prompts/week_plan_v9.md(v8은 쓰이기 전에 바뀜), experiment.yaml prompt를 v9로. 앱이 추천했다고 쓰지 않는 규칙은 그대로.
- 23:58 사람: 쪽수(1/6) 빼기, 로고를 다 넣어야 하나. card.css에서 쪽수 숨김, 끼니 카드의 로고 줄 숨김(로고는 표지에만 작게). 6장 다시 렌더(클라우드), 맥 파일과 픽셀 대조 6장 모두 같음.
- 00:00 사람: 끼니 카드의 "둘째 끼니" 같은 줄 삭제. 1202 card_slides label 비움, week_plan_v9(아직 한 번도 안 쓴 초안이라 그 파일에서 고침) label은 비우게.
- 23:30 다시 게시: 사람이 23:04 게시물을 앱에서 지움(API 조회로 없음 확인). 사람 승인("이제 올려도 될 거 같아") 뒤 publish --carousel-post 1202-problem --yes, 새 표지(콩나물 가득), 끼니 카드 라벨 없음, 쪽수 없음, 로고는 표지만, 긴 캡션(구조만 참고 계정에서 빌림), AI 라벨 is_ai_generated=true. https://www.instagram.com/p/DgcxcPHD4aj/ (run.json publish에 23:04 기록과 새 기록 둘 다 있음, 23:04 것은 삭제됨)
- 23:40 사람: 긴 캡션 구조로 계속(레퍼런스는 잡지형 인스타 계정 캡션들, 구조만), 쓸데없는 줄바꿈 금지(오늘 캡션 첫 두 문장 사이 줄바꿈을 사람이 앱에서 지움). card_voice.md caption 규칙을 세 문단 구조로 바꾸고, week_plan_v9 ig_caption 지시를 맞춤, plan.json 캡션도 사람이 고친 대로.
- 23:45 사람: 캡션에 "카드 속 사진은 AI로 만들었어요"는 쓰지 않기(AI 라벨이 있으니). card_voice.md 고침. 이미 올라간 1202 캡션은 사람이 앱에서 정리.
- 23:50 사람이 올라간 캡션에서 AI 문장을 지움. plan.json도 맞춤.

## 2026-12-02 23:52 · Claude Code · runs/intro 표지 사진
- 사람 요청: 김치찌개 1인 저녁 프롬프트로 사진 한 장, runs/intro/photos/cover.png(4:5, 지난번과 같은 모델).
- 한 일: GPT Image 2.6 medium 1k 4:5로 1장(896x1120), cover.prompt.txt에 프롬프트·모델·job_id. 새 폴더 runs/intro/photos.
- 점검: 통과. 양은 냄비 김치찌개, 밥, 반찬 두 개(오이무침, 콩나물무침), 수저 정상, 글자와 로고 없음, 아래 1/3 빈 식탁. 창밖에 남산타워가 보임.
- 크레딧: 1 (156 → 155 예상). 걸린 시간: 약 3분.
- 00:00 예약 작업 "팔레트키친 주간 준비" 만듦(매주 일요일 18:37 KST, 첫 실행 12-06): collect, reviewer, week_plan(다음 주), 글 7개 확인과 인스타 글 고르기, 고른 글만 /card-photos 안내, 카드 모아 보기. 게시는 안 함. 사람이 claude.ai에 Higgsfield 커넥터를 연결했지만 그 커넥터는 이미지 생성이 안 됨(조회만). 사진은 계속 맥 /card-photos로.

## 2026-12-03 00:30 · Claude (예약 작업 대화) · 앱 소개 고정 게시물 runs/intro
- 사람 판단: 첫 게시물(파란 이모지 카드)은 피드와 안 맞음, 앱 소개 글 하나 올리기. 이어지는 한 그림 말고 한 장씩, 톤은 1202 매거진처럼. 콩나물 사진과 김치찌개 AI 사진은 1202와 너무 비슷해서 안 씀, 사람이 고른 Unsplash 사진(Kevin McCutcheon, APDMfLHZiRA, 표기 의무 없음). 레시피 읽기만 따로 강조하지 않기. 스탠스: 어디서 본 먹고 싶은 레시피를 다 담고, 먹고 싶은 것부터 해 먹고, 남은 재료도 맛있게(해치우기 아님). brand_rules.md 가치에 기록.
- 한 일: 앱 화면은 사람 Chrome(사람 계정, ?notrack=1)과 클라우드 브라우저(새 익명 계정, ?notrack=1)에서 캡처. 6장(표지, 담아 두기, 먹고 싶은 한 끼부터, 남은 재료로도, 코스, 앱 카드), runs/intro/cards, plan.json(캡션). AI 사진 없음, 게시할 때 --no-ai.
- 막힌 곳: 클라우드와 기기 셸 모두 Unsplash, i.ytimg.com, jsdelivr 접속이 막혀서, 썸네일이 있는 화면은 사람 Chrome에서 캡처. 클라우드 캡처 중 테스트 익명 계정이 제육볶음, 김치찌개를 한 번씩 검색함(사람 계정과 무관).
- 00:50 사람: 슬로건이 안 정해진 느낌, '맛있고 즐겁게'는 일차원적, 텍스트는 최소로(큰 제목, 아래 줄 다 넣지 않기). card_voice.md에 'Less text' 추가. 슬로건은 사람이 고르는 중.
- 01:00 사람: 슬로건 '매일 해 먹는 밥에도 고르는 재미를'로 확정. brand_rules.md, card_voice.md에 기록, experiment.yaml 마지막 장 문구를 슬로건 한 줄로. 앱 소개 글은 5장(표지 슬로건, 담아 두고, 먹고 싶은 것부터, 남은 재료는 다음 한 끼로, 앱 카드), 텍스트 최소.
- 01:35 사람: 앱 소개 글 각 장이 슬로건처럼 돼서 이해가 안 됨, '바로 열려요', '한 끼 골라 볼까요'도 어색. 2~4장을 기능 한 줄로, 마지막 장 '링크는 프로필에 있어요', 캡션 고정 끝줄을 '팔레트키친은 프로필 링크에서 써 볼 수 있어요.'로(card_voice.md, week_plan_v9도).
- 01:45 사람: 문구의 주인공은 사용자(우리가 아니라). card_voice.md에 추가.
- 01:55 앱 소개 글 사용자 시점 문구 추천안 승인, 2~5장과 캡션 반영, 픽셀 확인.
- 00:53(12-03) 앱 소개 캐러셀 게시(사람 yes): publish runs/intro --carousel-post intro --no-ai --yes, 5장, https://www.instagram.com/p/Dgc6-cWj1b_/ . 고정과 예전 첫 게시물 보관은 사람이 앱에서.
- 01:10(12-03) 사람: 피드에서 두 표지의 제목 높이가 달라 불편, 레퍼런스(docs/references/card_voice ref2, ref5)는 로고 없이 제목만, 작은 줄은 제목 위. render_cards.py photo 카드에서 로고를 빼고 제목을 항상 같은 높이에(작은 줄은 위로만 추가). 이미 올라간 1202, intro 표지는 그대로(교체 불가).
- 01:04(12-03) 두 게시물 다시 올림(사람이 앱에서 지운 것 API로 확인 뒤): 1202-problem https://www.instagram.com/p/Dgc8FjMD-JP/ (AI 라벨 켬, 캡션 끝줄은 예전 '오늘 먹고 싶은 한 끼는 프로필 링크에서 골라 보세요.'), intro https://www.instagram.com/p/Dgc8O57j268/ (AI 라벨 없음). 표지는 로고 없이 제목 높이 통일.
- 01:15(12-03) 보고서 수정본 한국어 초안 practical_ai/Assignment3_HyeeunKim_v6_ko.docx (릴스 이야기 없이 v2 기준, 결과 숫자와 그림 2, 부록 B~D는 자리만).

## 2026-12-03 19:20 · Claude (대화) · 스레드 링크를 답글로, 1203 문장 고침
- 사람 판단: 어제 글(1202) 조회 18로 저조(12-01 글은 118, 댓글 13). 미리 써 둔 글을 그대로 올리지 말고 문장만 고치기. 링크는 첫 글이 아니라 이어지는 답글에.
- 한 일: config/threads.yaml link_position: reply, reply_text "써 보고 싶으면 여기서\n{링크}". threads_post가 본문을 올린 뒤 답글로 링크를 달고 run.json에 reply_media_id를 남김. reviewer는 본문에 UTM이 없는 글을 run.json의 media_id로 찾음. hypotheses.md 링크 위치에 날짜와 이유. 1203-feature 문장을 사용자 쪽으로(예전 문장은 plan.json threads_text_before_1203에 남김), 마지막 줄을 답하기 쉬운 질문으로. 제육볶음→앞다리살김치찌개는 앱이 실제로 낸 이어 먹을 메뉴.
- 확인: test_reviewer, test_week_plan 12개 통과, --dry 미리보기.
- 남은 것: 판정 규칙(1.5배, 짝 비교, 3개)은 사람이 정한 적 없음(12-02 새벽 Claude가 코드 짜며 정함). 채택할지 바꿀지 사람이 정하는 중.

## 2026-12-03 19:53 · Claude 예약 작업 · 1203-feature 스레드 게시
- 한 일: 미리보기(규칙 점검 통과, 주제 집밥, 링크는 답글) 보여 준 뒤 사람 yes 받고 threads_post --yes. https://www.threads.com/@superdochii/post/Dge9aOvo4vI (19:53 KST). reviewer 돌림: 판정 보류(조건마다 3개 필요), 새 48시간 시점값 없음.
- 인스타: 이번엔 없음. 1203-feature 끼니 사진(photos/1203-feature.png)과 cards/1203-feature*.png가 없음.
- 막힌 곳: 없음. 연결 폴더 권한을 이번 실행에서 다시 요청함.

## 2026-12-04 20:21 · Claude 예약 작업 · 1204-problem 스레드 게시
- 한 일: 미리보기(규칙 점검 통과, 주제 집밥, 링크는 답글) 보여 준 뒤 사람 승인("일단 올려보자") 받고 threads_post --yes. https://www.threads.com/@superdochii/post/DghlaB9o2M7 (20:21 KST). reviewer 돌림: 판정 보류(조건마다 3개 필요), 새 48시간 시점값 없음(1202-problem 47.5h, 조회 18, 사람 0 / 1203-feature 24.5h, 조회 33, 사람 0).
- 인스타: 이번엔 없음. 1204-problem 끼니 사진 카드가 없음.
- 사람 의견(대화): 교수님 말씀 "가치가 먹히면 여러 채널 중 하나에선 터진다". 스레드는 쓰는 사람이 넘치는 채널이라 이걸 보기에 맞지 않는 것 같다. 에브리타임 evt_free 글은 좋아요 5, 스크랩 5에 접속 1명. 틱톡이나 인스타 몇 개를 광고로 돌리는 것을 고민 중. 아직 정한 것 없음.
- 남은 것: 사람이 evt_free 링크로 직접 접속함(오늘). 기록이 남았는지 확인하고 셀 때 뺄지 사람 답 기다림.
- 막힌 곳: 없음. 연결 폴더 권한을 이번 실행에서 다시 요청함.

## 2026-12-05 12:15 · Claude (대화) · 스레드 링크 기록 확인
- 사람 판단: 앱 방문 0이 메시지 문제인지 측정 문제인지 먼저 보기로. 사람이 폰 데이터로 스레드 앱에서 1204-problem 답글 링크를 눌러 시험.
- 확인: 방문이 기록됨(utm_content=1204-problem, 리퍼러 https://l.threads.com/, 봇 규칙에 안 걸림). 실제 사람이 스레드에서 누르면 l.threads.com으로 찍히므로, 1203-feature의 facebook.com 리퍼러 3건(게시 1~2분 뒤 30초 간격으로 차례로, 각 25~30초)은 봇으로 빼는 게 맞음. 스레드 0명은 측정 문제가 아님.
- 한 일: 시험 방문의 익명 id를 config/exclusions.json owner_user_ids에 추가(기록은 지우지 않음). 앞서 와이파이로 누른 것은 OWNER_IPS로 저장 안 됨.
- 사람 메모: 스레드 프로필 링크는 키친 앱이 아니라 dochiandco.
- 12:30(12-05) 사람 요청으로 시험 방문 1건을 Supabase visits에서 영구 삭제(id 9d828491, 12:14 1204-problem 링크, 사람 폰). "기록은 지우지 않는다" 규칙의 예외, 사람이 두 번 확인함. events에는 그 시간 기록 없음. exclusions.json의 익명 id는 같은 폰 방문이 또 생길 때를 위해 남겨 둠.
- 사람 메모: 인스타 광고 예산 만 원 검토 중(1202-problem 캐러셀, 12/6~12/9, 링크 utm_source=ig_ad). 기준(h2)은 아직 안 정함.

## 2026-12-05 13:00 · Claude (대화) · 광고용 두부 캐러셀 준비, /card-photos에 웹 참고 단계
- 사람 판단: 스레드는 공급이 넘치는 채널이라 가치 검증에 안 맞음(교수님: 가치가 먹히면 여러 채널 중 하나에선 터진다). 인스타 광고 예산 만 원 검토. 기존 1202 캐러셀은 메뉴가 카드 안에서 다 나와 누를 이유가 없어서, 누를 이유가 있는 캐러셀을 하나 더 올리고 그걸로 광고하기로.
- 한 일: runs/ad-1205/plan.json(h1 실험 밖, 글 id 1205-ad). 표지 "두부 반 모가 남은 날 / 오늘은 뭘 먹을까요?", 두부김치, 시오콘부치즈두부(사람이 정한 순서), "내 냉장고엔 다른 재료가 있다면", 고정 마지막 장. 메뉴는 사람이 보낸 앱 화면(두부: 코스 첫 끼 초간단 시오콘부치즈두부, 다음 메뉴 두부김치, 두부조림, 마파두부)을 config/experiment.yaml app_menus에 추가. --render 규칙 점검 걸린 것 없음.
- 한 일: .claude/commands/card-photos.md에 2단계 "모르는 메뉴는 웹 사진과 레시피 3개 이상에서 공통 특징만 글로 옮겨 photo_dish에, 웹 사진은 생성기에 주지도 카드에 쓰지도 않음"을 넣음(사람 요청). 뒤 단계 번호 하나씩 밀림. 시오콘부치즈두부 설명은 사람이 보낸 사진과 delishkitchen, macaroni, 만개의레시피(전자레인지 치즈 두부)를 보고 씀.
- 남은 것: 맥 Claude Code에서 /card-photos runs/ad-1205 (사진 3장 크레딧 승인), 미리보기 뒤 사람 yes로 게시, 광고 설정은 사람이. h2 기준 미정.

## 2026-12-05 · Claude Code · ad-1205 카드 사진과 캐러셀 (/card-photos)
- 한 일: Higgsfield MCP GPT Image 2.6(medium, 1k, 4:5)로 사진 3장(표지 1205-ad_cover, 두부김치 1205-ad_2, 시오콘부치즈두부 1205-ad_3), photo_prompts.md 그대로. render_cards --only 1205-ad로 캐러셀 5장 렌더(금지 표현 점검 통과).
- 웹 참고: 시오콘부치즈두부 photo_dish는 이미 사람 사진과 레시피로 써 둔 것이라 그대로 둠. 다시 찾은 레시피 4곳 링크를 photos/1205-ad_3.prompt.txt에 남김. 웹 사진은 생성기에 안 줌.
- 점검: 3장 모두 통과. 표지는 두부가 반 모보다 한 모 통째로 보여 문구와 살짝 어긋남(사람 판단 필요).
- 막힌 곳: Higgsfield MCP 로그인 만료 → 사람이 /mcp로 다시 로그인.
- 크레딧: 3 (잔액 155 → 152 예상). 게시 안 함. 걸린 시간: 약 15분.
- 13:30(12-05) 사람: 안쪽 음식 사진 구도가 별로(창밖까지 보일 필요 없음), 4번째 글자 카드에도 사진이 있으면 좋겠다. 한 일: 메뉴 두 장 photo_scene을 식탁 위 가까이 45도, 창과 방 없이로 바꿈(예전 사진은 photos/old/로 옮김). 4번째 장에 반쯤 빈 1인 가구 냉장고 사진(photo_prompt).
- 13:35(12-05) pipeline/week_plan.py 두 곳 고침: card_slides에 photo_prompt가 있으면 그 문장으로 사진을 만듦(음식이 아닌 사진용), photo 경로도 photo_prompt만 있어도 붙음. CLAUDE.md 분업 규칙(명세, Antigravity 구현)의 예외로 Claude가 바로 고침, 사람이 "바로 고쳐"로 승인. 확인: --render runs/ad-1205 규칙 점검 걸린 것 없음, photo_prompts.md에 1205-ad_4 들어감, cards.json 4번째 장 meal 타입, test_week_plan과 test_reviewer 12개 통과(venv-pp에 pytest 설치).

## 2026-12-05 16:00 · Claude (대화) · 검증 에이전트 설계: 글 점검(critic)과 사진 점검(photo-checker)
- 사람 요청: 지금은 사람이 다 검증해서 자동성이 떨어짐. 에이전트 여럿이 서로 검증하게 하고 싶음.
- 확인: 지금 자동 점검은 text_issues와 card_lint(금지 문자, 금지 표현)뿐. 사진은 만든 Claude Code가 스스로 채점(/card-photos 5단계).
  worklog에서 사람이 고친 것은 (1) 말투와 어색한 문장, 문구의 주인공 (2) 사진과 문구 불일치(두부 반 모) (3) 디자인 취향(구도, 제목 높이)
  (4) 과정 실수(검은 글씨 파일 복사, AI 라벨 꺼짐) (5) 전략(채널, 광고, 판정 규칙). 에이전트 점검이 줄일 수 있는 건 (1)(2), (4)는 코드 점검이 맞고, (3)(5)는 사람.
- 한 일: docs/tasks/critic.md(명세, 구현 전 사람 확인 필요), prompts/critic_v1.md(영어), .claude/agents/photo-checker.md,
  .claude/commands/card-photos.md 5단계를 photo-checker에게 넘기게 고침. 파이썬 코드는 안 건드림. 커밋 안 함.
- 남은 것: 사람이 명세 확인 → critic.py 구현(Claude 직접 또는 agy) → 첫 주 초안으로 잡은 것/놓친 것 비교.
- 16:00(12-05) 사람 결정: 게시 전 yes를 없애고 점검 통과 시 자동 게시, 올린 뒤 알림, 이상한 글은 사람이 지움("일단 승인하고, 알림 보내주면 이상한건 내가 삭제할게").
  docs/tasks/orchestrator.md 명세(기획 회의 3개 + 편집장, 작가, 비평가, 사진 점검, 자동 게시, 텔레그램 알림, GitHub Actions). 구현 전 사람 확인 필요. README 규칙 문장은 구현 때 고침.
- 17:55(12-05) 사람 결정("응응"): 앞으로 음식 사진도 창밖과 방 없이 가까이. prompts/card_photo_v2.md 새로 만듦(v1은 기록으로 둠): Setting 뒤에 45도 가까이, 음식과 밥공기가 화면 대부분, 창과 벽과 방 없음, 점검 항목 한 줄 추가. week_plan.py와 card-photos.md가 v2를 보게 바꿈, README 표도. test_week_plan 통과, ad-1205 다시 render 규칙 점검 걸린 것 없음.
- 확인: 사람이 "만들었어"라고 했지만 runs/ad-1205/photos에 새 사진(1205-ad_2, _3, _4)이 없고 cards도 12:45 것 그대로. 맥 Claude Code에서 /card-photos가 끝나지 않았거나 다른 곳에 저장됐을 수 있음.

## 2026-12-05 18:10 · Claude (대화) · X 연결 (tools/x_api.py, tools/x_post.py)
- 사람: X 계정 @palettekitchen_ 만듦, 개발자 PPU 가입(사용 사례에 팔레트키친과 도치앤코 두 계정, 자기 글 게시와 자기 글 숫자 읽기만, DM/좋아요/팔로우/남의 글 수집 없음), 5달러 충전,
  OAuth 2.0 토큰(tweet.read, tweet.write, users.read, offline.access; 콘솔에 media.write 없음)을 .env에. 맥 터미널에서 /2/users/me로 palettekitchen_ 확인.
- 한 일: config/x.yaml, tools/x_api.py(OAuth 2.0, 401이면 갱신 토큰으로 한 번 갱신하고 새 토큰 둘 다 .env에, 값과 토큰은 출력/오류에 안 나옴), tools/x_post.py(--dry, 사람 yes, --yes, --delete),
  experiment.yaml utm.x(utm_source=x, utm_campaign=x1), .env.example, README 설정 표 한 줄, tests/test_x_api.py.
  CLAUDE.md 분업(명세 먼저)의 예외: 사람이 키를 넣으며 바로 붙이기로 한 흐름이라 Claude가 바로 짬.
- 확인: 클라우드에서 test_x_api + test_threads_api 11개 통과. week-20261202 글로 --dry: 1205-feature 229, 1206-problem 276, 1207-feature 240, 1208-problem 287(막힘, x_text 필요)/280.
- 막힌 곳: 기기 셸 네트워크가 허용 목록 바꾼 뒤 전부 timeout(pypi 포함). 실제 API 확인은 사람 맥 터미널에서.
- 남은 것: 사람 맥에서 `python -m tools.x_api --check`, 첫 게시는 사람 yes. 사진 올리기는 media.write 없음(필요하면 OAuth 1.0a 키 또는 권한 다시 받기).

## 2026-12-05 · Claude Code · ad-1205 사진 다시 만들기 (/card-photos 1205-ad)
- 한 일: 사람이 _2, _3을 photos/old로 옮기고 장면을 45도 근접(창문, 벽, 방 없음)으로 바꾸고 냉장고 사진 _4를 추가함 → GPT Image 2.6(medium, 1k, 4:5)로 3장, photo_prompts.md 그대로. 캐러셀 5장 다시 렌더(금지 표현 점검 통과).
- 점검: 만든 쪽이 채점하지 않게 photo-checker 에이전트가 봄. 3장 통과. 참고: 시오콘부 가닥이 굵어 김자반처럼 보일 수 있음, _2와 _3이 같은 테이블과 각도라 비슷해 보임(사람 판단).
- 크레딧: 3 (잔액 152 → 149 예상). 게시 안 함. 걸린 시간: 약 10분.
- 18:15(12-05) 사람: X에서 홍보가 잘된 글을 따라 앱 소개 글을 올리고 싶음, 레퍼런스는 API 자동 검색. 오늘 X 첫 글은 A안(1205-feature 짧게, plan.json x_text).
  docs/tasks/x_scout.md 명세(수집, 패턴 분석, 작가, 비평가, 표절 점검, 편집장, 게시, 분석). 따르는 건 계정 3곳 이상 공통 형식만, 원문은 x_refs.json(.gitignore)에 한 주만.
  사람이 콘솔 사용 사례에 검색 문장을 더한 뒤 구현. 링크 utm_content는 x<MMDD><c>(사람이 짧게 원함, 스레드 글과 안 섞이게).
- 18:20(12-05) 사람: X에서 홍보가 잘된 글을 따라 우리 앱 소개 글을 올리고, 멀티 에이전트 상호 검증으로. 참고 글은 자동 검색, 사람은 나중에 고치거나 더함.
  링크는 짧게(utm_content x<MMDD><c>, 예 x1205f; 스레드와 섞이지 않게). docs/tasks/x_pipeline.md 명세(정찰, 패턴 분석가, 작가, 비평가, 표절 점검가, 편집장, 자동 게시, 분석가). 구현 전 사람 확인 필요.
  X 콘솔 사용 사례 설명을 검색 포함으로 고쳐야 함(사람).
- 18:20(12-05) 사람: 4번째 장 작은 줄 "오늘 고를 한 끼"가 어색. "남은 재료 하나로 오늘 먹고 싶은 한 끼를 골라 보세요"로 고침(--render 규칙 점검 통과). 카드 렌더를 처음으로 클라우드 작업 공간에서 함(레포의 templates/cards 폰트 그대로): 바뀌지 않은 장은 맥 렌더와 눈으로 같고, 바뀐 4번째 장만 맥에 옮긴 뒤 다시 가져와 픽셀 비교 일치.
- 18:20(12-05) 사람 yes("응응응") 받고 publish runs/ad-1205 --carousel-post 1205-ad --yes. https://www.instagram.com/p/Dgj8ZBFGEHC/ (AI 라벨 is_ai_generated=true, 5장). 광고 버튼 링크는 utm_source=ig_ad, utm_content=1205-ad. 광고 설정은 사람이.
- 메모: Higgsfield 전체 커넥터를 클라우드 대화에도 연결함(사람). 다음 카드부터 사진 생성도 대화에서 가능.

## 2026-12-05 18:20~21:50 · Claude (대화) · X 홍보 파이프라인 구현 (pipeline/x_scout.py, pipeline/x_week.py)
- 사람: "지금 당장 시작" (x_pipeline.md 명세 확인으로 봄). 기기 연결이 끊겨 클라우드에서 짜고 zip으로 전달, 연결 뒤 나머지 파일 맞춤.
- 한 일: 정찰(x_scout: manual.md 링크 우선 + 최근 검색, 점수 = 반응/(팔로워+100), 한 계정 2개, 상한 max_posts, 원문 14일 뒤 지움),
  주간 글(x_week: 패턴 분석가 → 작가 → 코드 점검(금지 문자, 길이, 링크/해시태그, 참고 글과 12자 이상 같은 문자열이나 3-gram 0.3 이상) →
  검토 에이전트(가장 비슷한 참고 글과 나란히, 베낌/브랜드 규칙/앱 주장/지어낸 사실/어색한 한국어) → 편집장(pass 우선, 패턴 고르게, block 안 씀)),
  config/x_voice.md(사람/자동 부분), 프롬프트 x_patterns_v1, x_write_v1, x_review_v1(영어), tools/x_post.py --today --auto(사람 결정 16:00의 자동 게시, 점검 걸리면 안 올리고 알림),
  tools/notify.py(텔레그램, 키 없으면 터미널에만), 링크 utm_content x<MMDD>(x_week 글). 게시 전에 그 주 패턴 가설을 hypotheses.md에 덧붙임.
- 확인: 클라우드에서 테스트 19개 통과(가짜 모델 응답으로 x_week 한 번 끝까지 포함). 실제 X, Claude 호출은 아직(기기 셸 네트워크가 계속 timeout).
- 21:45 사람 결정: 자동 검색 켬(config/x.yaml scout.search: true). 가입 때 쓴 사용 사례는 "남의 글 검색 안 함"이고 콘솔에서 고칠 곳이 없음.
  문의 창구도 없음(21:43 확인: help.x.com/forms/platform은 첫 화면으로, docs.x.com 지원 페이지는 기업용과 결제 양식만, 사용 사례 변경 양식은 기업 고객용).
  사람이 위험을 알고 켬. 범위는 명세대로(실행당 글 100개 이하, 원문은 표절 점검용 14일, 좋아요/답글/리포스트/팔로우/DM 없음). 보고서 윤리 부분 재료.

## 2026-12-05 21:58~22:40 - Claude 예약 작업 - 1205-feature 스레드 게시
- 한 일: 1205-feature 미리보기(규칙 점검 통과, 주제 집밥, 122/500자) 보내고, 사람 승인("걍 지금 올려", 22:3x) 받아 `threads_post --yes`로 게시(22:35 KST, 링크 답글 포함).
  게시 뒤 reviewer 돌림: 판정 보류(조건마다 3개 필요, 지금 problem 1, feature 1). 1203-feature 48시간 시점값 새로 저장(조회 34, 사람 0).
- 인스타: 없음(1205-feature는 끼니 사진 카드와 cards/ 파일이 없음).
- 막힌 곳: 예약 작업이 19:46 예정에서 21:58에 늦게 돌아 게시가 22:35로 20시 전후 조건을 벗어남(판정 때 참고). 처음엔 기기 셸 네트워크가 막혀
  venv 설치가 안 됐고 미리보기는 클라우드에서 돌림. 맥 연결이 한 번 끊김. 22:34에 다시 확인하니 네트워크가 돼서 venv 만들고 직접 게시.
- 22:47(12-05) 사람: "스레드 글과 상관없이 멀티 에이전트가 서로 논의하고 검증하는 마케팅 팀". pipeline/x_team.py(카피라이터 A/B, 패널 4명 1차, 작가 답변과 수정/유지/철회, 패널 2차, 편집장, 회의록 meeting.md),
  프롬프트 x_team_writer/review/revise/editor_v1(영어). 한 줄짜리 x_week 결과는 runs/x-week-20261205/plan_v1_line.*로 이름만 바꿈, 패턴은 patterns.json으로 재사용.
- 23:00 Claude 기기 셸은 명령당 3분 제한 + Anthropic API가 401(셸 프록시가 키를 막는 것으로 보임, 맥에서는 같은 키로 됨) → x_team에 --step(단계별 이어 하기, 패널과 작가는 동시 호출) 추가.
- 23:20 사람 "지금해": 실행 장소를 GitHub Actions로. .github/workflows/x-weekly.yml(일 18:17 KST), x-daily.yml(매일 20:03 KST), main에도 같은 파일(예약은 기본 브랜치에서만 돎).
  main의 produce/publish 예약이 아직 켜져 있어 매일 돌고 있었음(v2 브랜치에서만 12-02에 끔) → main에서도 예약 끔(수동 실행만).
  X 갱신 토큰은 갱신 때마다 바뀌므로 Actions에서는 GH_PAT으로 Secrets를 새 값으로 덮어씀(tools/x_api.py persist_github_secrets). 로컬 .env 토큰은 그 뒤로 안 맞음.
  기기 레포의 커밋 안 된 변경 전부(Claude outputs/ 제외, .gitignore 따름)를 클라우드 클론에서 커밋해 push. 기기에서는 git이 GitHub 인증을 못 하고 잠금 파일을 못 지워서.
- 23:44~23:56(12-05) Actions 첫 실행. x-weekly 1회차는 Secrets의 X 갱신 토큰이 예전 값이라 실패(맥에서 21:47에 이미 갱신됨) → 사람이 .env 값으로 바꾼 뒤 2회차 성공:
  정찰, 팀 회의(meeting.md 374줄, 7일치 모두 고름), 결과 커밋 7dba390. 사람 "올려" 뒤 x-daily 수동 실행으로 1205-x 게시 https://x.com/palettekitchen_/status/2129228111715729465 .
  이때 Actions가 X 토큰을 갱신하고 GH_PAT으로 Secrets에 저장함(오류 없음). 맥 .env의 X 토큰은 이제 안 맞음, X 명령은 Actions로만.
  남은 것: 텔레그램 키(알림이 지금은 로그에만), 맥 레포 git pull.

## 2026-12-06 00:10 · Claude (대화) · Dochi & Co. X 계정 준비
- 사람: Dochi & Co.(dochi-and-co.vercel.app) 앱들도 같은 파이프라인으로 다른 X 계정에, 화면 녹화(기획상 중요한 부분, 끌리는 부분)와 함께. 한국어/영어 번갈아, 매일 1개.
- 한 일: docs/tasks/dochi_x.md(제품 설정 분리, 디렉터 에이전트의 촬영 순서, Playwright 세로 녹화, 영상 점검 에이전트, X 동영상 업로드).
  tools/x_auth.py(브라우저 로그인 PKCE로 계정 토큰 받기, media.write 포함; 콘솔 토큰 버튼엔 media.write가 없고 개발자 본인 계정만 됨),
  tools/x_api.X(prefix=) 계정 선택(X_ / X_DOCHI_). 테스트 45개 통과.
- 남은 것: 사람이 Dochi X 계정 만들고 x_auth 실행 → 녹화, 연출, 업로드, 제품 설정 구현.
- 00:20~00:50(12-06) Dochi 구현: pipeline/product.py(제품 설정, 날짜별 앱과 언어, 링크 d<MMDD>), config/products/dochi.yaml(앱 5개와 메모, 누르면 안 되는 말, 검색어, 팀 역할),
  x_team/x_scout --product, 프롬프트 x_team_*_dochi_v1, x_director_v1(이미지 입력), x_video_check_v1, pipeline/x_director.py(앱 화면 캡처와 누를 수 있는 요소 → 촬영 순서, 흔적 남는 버튼은 코드가 다시 지움),
  tools/screen_record.py(Playwright 720x1280 모바일, 탭 표시, ffmpeg H.264, 장면 추출; 로컬 테스트 페이지로 녹화 확인), tools/claude_vision.py, X 동영상 chunked 업로드(x_api.upload_video),
  x_post --product(촬영 → 영상 점검(retry면 한 번 더, block이면 안 올림) → 업로드 → 게시). 워크플로 dochi-weekly, dochi-daily. 정찰은 팔레트키친 계정으로 읽음(같은 개발자 앱).
  테스트 53개 통과. 클라우드에서는 vercel.app에 못 붙어서 실제 앱 녹화는 Actions에서 처음 확인.
- 00:48(12-06) 사람: 첫 주는 팀 전원 Opus 5.5 그대로(패널 포함). 회의록 보고 패널을 Sonnet으로 내릴지 정함. 비용 정리: 오늘 Anthropic 약 3.3달러(팔레트키친 회의 2.0, Dochi 회의 중단분 1.0, 맥 x_week 0.3), v1 produce 하루 약 6센트(오늘 끔). Anthropic 크레딧 소진으로 Dochi 회의 패널 2차에서 멈춤.
- 00:50(12-06) 사람: Anthropic 5달러 충전. Dochi X는 이번 주(12-06~12-12)만 시험 → dochi-weekly 예약 끔(수동만), dochi-daily는 plan이 있는 날만 올리므로 12-12 뒤엔 저절로 건너뜀.
- 01:00(12-06) 사람: Max 구독 사용량으로 돌리기. pipeline/llm.py: CLAUDE_CODE_OAUTH_TOKEN(claude setup-token)이 있으면 claude -p(--json-schema, 빈 임시 폴더, Read만, 우리 시스템 프롬프트, API 키는 넘기지 않음)로 부르고, 실패하면 API 키로. x_team, x_week, x_director, 영상 점검이 이걸 씀. 워크플로 3개에 Claude Code 설치와 토큰. run.json usage에 via(구독/API) 남김. 테스트 55개.
- 01:10(12-06) 첫 영상 시험: 12-06(100점 낙엽) 통과, 12-07(World Table) 두 번 다 retry(마우스 드래그가 글자를 선택해 페이지가 안 넘어감). 영상 점검은 구독으로 돈 것 확인(run.json via). 고침: 녹화 중 글자 선택 막음, drag를 손가락 스와이프(터치 이벤트)로, retry면 디렉터가 실패 장면과 점검 이유를 보고 촬영 순서를 다시 짬(prompts/x_director_revise_v1.md, 디렉터와 점검 에이전트가 주고받음), 디렉터 프롬프트 v2.

## 2026-12-06 21:40~22:00 (Claude Code)
- 한 일: GitHub 예약 실행이 8~9시간 늦어 팔레트 12-06 20:03 글이 안 올라감. 사람 결정(21:40)대로 수동 실행으로 바로 올림(팔레트 1206-x, Dochi 1207-x 월드테이블 당겨 올림).
- 결정과 이유: 정시 시작은 Claude 예약 작업 두 개가 workflow_dispatch를 보냄(팔레트 매일 19:58, Dochi 12-07~12-12 21:04). GitHub 자체 schedule은 백업으로 남기되 19~23시 KST에만 동작(자정 넘어 늦게 돌면 다음 날 글이 밤에 올라가는 문제 방지). x-weekly 예약 실행은 일요일 KST이고 다음 주 폴더가 없을 때만 동작.
- Dochi: 첫 글이 12-06 01:37에 올라가서 사람이 하루씩 당기기로 함. 날짜 입력 없이 돌면 plan 순서대로 아직 안 올린 다음 글을 하루 하나 올림. 끝은 12-11.
- 막힌 곳: x-weekly를 지금 수동 실행하는 것은 권한 확인에서 막힘(사람 확인 필요).
- 22:05 Dochi 영상 언어: 영어 글(월드테이블)이 한국어 화면으로 나감. 녹화 브라우저가 늘 ko-KR이었고 앱의 EN 버튼을 안 눌렀음. 녹화가 글 언어로 locale을 맞추고 EN/KO 버튼이 있으면 누르게 함(tools/screen_record.py). 영상 검사 프롬프트 v2(prompts/x_video_check_v2.md)가 화면 언어가 다르면 retry.
- 22:10 팔레트 X 글 품질: 사람이 "내용이 별로, 회의한 거 맞냐"고 함. 회의는 돌았지만 원인 셋: 앱 실제 메뉴 예시가 두 개뿐이라 거의 모든 초안이 두부 코스(시오콘부치즈두부)를 돌려 씀, 패널이 사람 기준을 몰랐음(x_voice.md 사람 칸 비어 있음, 낯선 메뉴명을 장점으로 봄, "팔레트키친이 찾아준"을 통과), 점수가 너무 후했음(거의 4~5점). 고친 것: x_voice.md 사람 칸에 사람이 전에 정한 기준 모음, 프롬프트 writer/review/editor v2(일반 대중 메뉴 허용하되 앱 추천처럼 쓰지 않기, 날마다 다른 메뉴, 엄격한 점수표, 2점 이하 block, 평균 4 미만은 안 고름), reader도 막을 수 있게 함. 사람 결정 "오늘 글부터 다시 올리자": 12-06부터 6일치 회의를 다시 돌림.
- 22:50 사람: "새로 써서 올리는 거지 고르는 회의를 한 거냐". 편집장이 "올릴 글 없음"으로 끝내던 것을 바꿈: 4점 후보가 없는 날은 작가가 패널 의견으로 한 번 더 고쳐 쓰고(revise2) 패널이 다시 봄(panel3), 편집장은 날마다 꼭 하나 고르고 약한 점을 적음(editor v3). 사람이 검토한 뒤에만 올라감. 12-06 회의를 2차 수정부터 이어서 돌림.
- 22:50 Dochi 월드테이블 영상: 3쪽에서 멈춤(스와이프가 안 먹음) → 앱의 Next page 버튼을 글자로 찾아 누르는 tap_text 단계 추가, 영상 회색 여백 제거(녹화는 페이지 크기, ffmpeg로 2배), 390x720 폰 크기. 시험 녹화 통과(표지와 5쪽). 세부 정보 아래 흰 띠는 앱 자체 레이아웃.
- 22:45 사람: "새 글도 다 별로, 회의가 제대로 안 되는 것 같다". 회의록으로 원인 확인: 참고 글 검색이 인디게임 개발 일지, 앱 출시 공지 같은 것만 잡아서 패턴이 "개발 일지형/출시 공지형"이 됨, 초안이 하루 4개뿐이고 2개는 길이 초과로 패널 전에 빠짐, 패널은 평가만 하고 아이디어를 내는 단계가 없어 약한 첫 생각을 계속 다듬기만 함. 사람 승인("응")으로 바꿈: 검색어를 집밥, 자취요리, 저녁메뉴, 냉장고로(min_engagement 20), 장면 아이디어 회의 추가(하루 10개 → 독자와 그로스가 3개 고름, prompts/x_team_ideas_v1.md, x_team_idea_pick_v1.md), 작가는 고른 장면마다 한 개씩(writer v3), 길이 한도 200 → 240. 오늘 팔레트는 쉼. Dochi 1207-x(한국어 화면) 삭제 후 영어 영상으로 다시 게시.
- 22:50 사람: "우리 서비스와 관련이 있긴 해?" 장면 회의 첫 결과(12-07)는 앱 얘기가 없는 집밥 일기였음. ideas v1이 앱을 "없어도 된다"고 했고 패널은 기능 문장을 2점으로 깎아서 팀이 앱을 빼 버림. ideas v2(모든 아이디어에 그 사람이 앱으로 한 일 한 줄), review v3(앱과 관계없는 글 2점 이하), x_voice.md 사람 칸에 같은 기준과 요일 맞추기, 날짜에 요일 표시. 12-07 회의 다시 돌림(이전 결과는 *_v1_noapp 파일로 남김).
- 22:55 사람: "왜 자꾸 콩나물 두부에 갇히냐". 원인: config/experiment.yaml app_menus(앱이 실제로 제안한 메뉴 두 묶음)를 고를 메뉴 목록으로 받아들여 아이디어 10개 중 8개가 콩나물, 두부. ideas v3, writer v4: 앱은 어떤 요리든 된다, 그 목록은 "앱이 다음 끼니로 제안했다"고 말할 때만, 아이디어끼리 같은 재료 금지, 최근 3주 글의 재료 반복 금지(pipeline/x_team.recent_posts). 12-07 다시 돌림.
- 23:15 사람: "use case만 계속 올리는 게 앱을 소개하는 가장 좋은 방법이냐" → 형식을 섞기로 하고 첫 번째로 "화면 보여주기"를 고름. config/x.yaml format_order(지금은 screen만), formats_available(scene, screen, maker, useful, question). 처음 방문자가 보는 화면을 x-explore 워크플로로 확인: 첫 화면 세 갈래 → "예시부터 볼래요" → 양배추 코스(성시경 양배추볶음, 양배추계란덮밥, 양배추라면). 로그인이나 AI 호출 없이 보임. 이걸 찍는 고정 촬영 단계(palette_video.shots.screen), utm_source=recording으로 열고 방문 집계에서 뺌(config/exclusions.json skip_utm_sources, tools/app_visits.py). x-daily에 녹화 도구 설치. 12-07 회의를 화면 형식으로 다시 돌림(이전 결과는 *_v3_scene).
- 23:20 화면 형식 첫 회의: 아이디어는 양배추 코스였는데 작가들이 콩나물로 씀. 원인: 앱이 실제 제안한 메뉴 목록(app_menus)에 양배추 코스가 없어서 "앱이 제안했다"고 쓰려면 콩나물만 가능했음. app_menus에 앱 첫 화면 예시인 양배추 코스 추가 후 다시 돌림.
- 23:33 사람이 12-07 글(a2, 화면 영상) 승인. plan.json approved: true. 내일 19:58 예약 작업이 x-daily를 돌리면 영상과 함께 올라감.
- 23:45 사람: 솔로몬 글을 한국어 초안 A로, 12-07에 올리기로. 1209-x를 하이디라오(1208-x) 앞으로 옮기고 한국어로 바꿈(원래 영어 초안은 '일주일 뒤'라 지금 앱과 다름). 녹화에서 쓰는 예시 고민도 한국어로.
- 2026-12-07 03:55 (Claude Code) 사람이 솔로몬 글을 본인 일기(후배의 "언니, 포폴 정리는 어떻게 했어?")로 바꾸고, 두 개로 이어 올리기로 함(B안), 영상은 2/2. tools/x_post.py에 이어 쓰기(x_thread: 앞 글들은 그대로, 마지막 글에 링크와 영상, 다음 글은 앞 글의 답글), 삭제도 이어 쓴 글을 모두 지움, tools/x_api.create_post에 reply_to. 테스트 tests/test_x_thread.py. 12-07 21:04 예약 작업이 올림.
- 2026-12-07 21:25 (Claude Code, 예약 작업 세션) 1207-x 첫 실행이 영상 업로드에서 403: 팔레트 토큰이 콘솔 버튼으로 받은 것이라 media.write가 없었음(12-05, 12-06 글은 글만이라 몰랐음). 사람이 x_auth --product palette로 토큰을 다시 받았는데 처음엔 브라우저가 @booreokjam1로 로그인돼 있어 21:11 재실행이 1207-x를 도치앤코 계정에 올림. x-delete(product=dochi)는 X_DOCHI 리프레시 토큰이 거절돼(HTTP 400) 실패, 사람이 앱에서 손으로 지우기로. run.json의 그 기록을 status wrong_account로 바꾸고 x-daily 다시 실행. 사람이 @palettekitchen_로 토큰 다시 받아 Secrets 갱신함. 남은 것: X_DOCHI 토큰 다시 받기(x_auth --product dochi), x_post.py 267줄 KeyError 'key'(게시 뒤 알림 줄에서 남).
- 2026-12-07 21:20 (Claude Code, 예약 작업 세션) 사람: 1209-x 솔로몬 영상이 고민 쓰기에서 끝나고 병에 담는 장면이 없다고 함. 원인: dochi.yaml 솔로몬 notes와 과제 명세가 "보내기 금지, 고민 제출 금지"라 디렉터가 "병에 담기"를 뺌. 사람 결정: 지금은 애니메이션만 나오고 쌓이는 시험 고민은 나중에 지우면 되니 눌러도 됨. notes를 "병에 담기 누르고 애니메이션 끝까지"로, 바로 옆 공유하기 버튼은 never_press에 공유/share 추가로 막음, 명세 고침. 확인: resolve가 병에 담기는 남기고 공유하기는 뺌, 테스트 49개 통과(anthropic 모듈 없는 2개 제외). 이번 주 남은 Dochi 글에 솔로몬은 없어서 다음 솔로몬 글부터 적용.

## 2026-12-10 · Claude Code · 케이크 앱 글(1210-x) 영상 점검 통과시키기
- 막힌 곳: 1210-x가 영상 점검에서 두 번 retry. 케이크 앱(someone-baked)은 화면이 영어뿐인데 글은 한국어라 언어 불일치, 그리고 녹화가 빈 노래 검색 칸에서 멈춤.
- 결정(사람, 21:40): 한글 화면이 없는 앱은 영어 화면을 허용.
- 한 일: prompts/x_video_check_v3.md(새 버전), config/products/dochi.yaml에 someone-baked `ui_langs: [en]`, tools/x_post.py가 이 설정을 점검 프롬프트에 알려 줌. plan.json 1210-x 촬영 순서에 노래 검색 칸을 누르고 곡 이름을 치는 단계 추가(이전 순서는 previous에 남김). dry run으로 화면을 보면서 이어 고침.
- 결과: dry run 2번(1차: 노래 검색 결과까지, 2차: 첫 곡을 골라 초를 꽂는 데까지, 둘 다 pass) 뒤 실제 실행에서 1210-x 게시됨(21:44 KST, 영상 점검 1차 pass). 초를 부는 장면은 마이크가 필요해 녹화에 넣지 않음.
- 걸린 시간: 약 45분(ffmpeg 수정 포함).

## 2026-12-10 · Claude Code · dochi-daily ffmpeg 설치 실패 수정
- 막힌 곳: 12-10 dochi-daily 실행(run 48541806210)이 post 잡의 ffmpeg 설치에서 두 번 실패. 러너 이미지의 apt 목록이 오래돼 libsndfile1 파일이 404.
- 한 일: 설치 전에 `sudo apt-get update -qq`를 넣음(사람 확인 후). 고친 뒤 dochi-daily 다시 실행.
- 걸린 시간: 약 15분.

## 2026-12-12 (Claude, 채팅 세션) 레포 공개 준비
- 한 일: 맥에 커밋 안 된 v2 변경 중 원격에서 안 바뀐 파일(week_plan.py, reviewer.py, reels_common.py, threads_post.py)을 반영, experiment.yaml은 max_tokens 두 줄만 반영(원격의 X 관련 수정은 유지). runs/week-20261209 계획과 카드 이미지 추가. 영어 README를 맨 앞에 두고 기존 한국어 README는 docs/README_ko.md로 옮김. 리뷰 판정 문구가 영어로 바뀐 것에 맞춰 test_reviewer.py 한 줄 수정(61개 통과).
- 결정과 이유: 보고서에 레포 링크를 넣고 교수님이 볼 수 있게 public으로 바꾸기로 함(사람 결정). X 코드는 그대로 둠(사람 결정). 공개 전에 전체 기록에서 키 패턴을 검사했고 걸린 것 없음.
- 걸린 시간: 약 30분

## 2026-12-12 (Claude, 채팅 세션) v2를 main에 합침
- 한 일: v2-threads-hypothesis를 main에 병합. 워크플로 파일은 main 쪽을 그대로 씀(예약 실행은 main의 워크플로로 돌고, 결과는 지금처럼 v2 브랜치에 올라감). worklog는 두 쪽 기록을 합침.
- 결정과 이유: 보고서 링크를 레포 기본 주소로 두고, 첫 화면에 v2 README가 보이게 하려고(사람 결정).

## 2026-12-12 (Claude, 채팅 세션) X 워크플로를 main 기준으로
- 한 일: x-daily, x-weekly, x-explore, x-delete, dochi-daily, dochi-weekly 6개가 v2-threads-hypothesis 대신 main을 꺼내 돌리고 결과도 main에 올리도록 바꿈.
- 결정과 이유: v2를 main에 합쳤으니 브랜치를 하나로 씀(사람 결정). 다음 실행부터 적용.

## 2026-12-13 (Claude, 채팅 세션) /card-photos에 남은 크레딧 표시
- 한 일: 사진을 만들기 전 승인 단계에서 예상 크레딧 합계와 함께 Higgsfield 계정의 남은 크레딧도 보여 주고, 남은 크레딧이 모자라면 먼저 알리도록 명령 파일에 추가. 맥 로컬 파일도 같은 내용으로 고침.
- 결정과 이유: 사람 결정. 비용을 보고 승인하려고.

## 2026-12-13 (Claude, 채팅 세션) 양배추 경고 해제
- 한 일: config/experiment.yaml avoid_words에서 양배추를 뺌(빈 목록). 이 말에 기대던 테스트 두 줄을 정리(61개 통과). 맥 로컬 파일도 같게 고침.
- 결정과 이유: 사람 결정.

## 2026-12-14 (Claude, 채팅 세션) 빠진 v2 커밋을 main에 합침
- 막힌 곳: 12-12에 v2를 main에 합칠 때 로컬 커밋(영어 README, docs/README_ko.md, runs/week-20261209, reviewer와 week_plan 수정)이 빠진 채로 병합됨. 보고서 점검하다 공개 레포 README가 아직 한국어인 걸 보고 알게 됨.
- 한 일: 그 커밋을 main에 병합. 충돌은 worklog 하나라 두 쪽 기록을 날짜순으로 합침. 테스트 다시 돌림.
- 걸린 시간: 약 15분.
