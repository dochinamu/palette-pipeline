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
