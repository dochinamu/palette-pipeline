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
