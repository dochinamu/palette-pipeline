# palette-pipeline

팔레트키친을 알리는 마케팅 파이프라인. 대학 캡스톤(PSY3172) 과제의 결과물이기도 하다.

## 지금 (v2, 2026-12-02~): 유입 가설 검정
지난주 모으기(pipeline/collect.py: 앱에서 찾은 메뉴, 우리 글 댓글, 글별 숫자) → 주간 글 초안(pipeline/week_plan.py --from) → 사람이 고침 → 카드 사진(/card-photos, Higgsfield) → 매일 21시 사람이 yes 후
스레드 글(tools/threads_post.py) + 인스타 사진 카드(tools/publish.py --image) → 48시간 뒤 리뷰(pipeline/reviewer.py:
스레드 조회 + 앱 방문 tools/app_visits.py) → 주간 판정. 가설과 판정 규칙은 docs/hypotheses.md, config/experiment.yaml.
판정 규칙은 숫자를 보기 전에 정한 것이라, 결과를 보고 바꾸지 않는다(바꿔야 하면 사람에게 묻고 hypotheses.md에 날짜와 이유).
한 주 = runs/week-<첫 게시일>/ 폴더. v1(릴스 클론, Collector/Picker, Notion)은 README "v1"에 기록으로 남김. Notion DB와
GitHub Actions 예약 실행은 쓰지 않는다(12-02에 schedule 제거, 수동 실행만 남김).
앱 방문을 셀 때는 config/exclusions.json(본인 익명 id, m.facebook.com 봇)을 적용하고, visits 표는 읽기만 한다.

## (v1 설명) 처음 구조
Collector → Picker → Creator → Scheduler → Reviewer, 단계 사이는 Notion DB.

## 지켜야 할 것
- 키는 GitHub Secrets에 있다: IG_TOKEN, IG_USER_ID, YOUTUBE_API_KEY, ANTHROPIC_API_KEY, NOTION_TOKEN, NOTION_DB_ID.
  v2에서 추가(로컬 .env): THREADS_TOKEN, THREADS_USER_ID, SUPABASE_SERVICE_ROLE_KEY(권한이 큰 키, 출력 금지).
  로컬에서는 `.env`로 읽는다(`.env`는 .gitignore에 있음). 키 값을 출력하거나 로그에 남기거나 커밋하지 않는다.
  HTTP 오류 메시지에 키가 담긴 URL이 들어가지 않게 한다(`raise_for_status()` 쓰지 않기).
- 인스타 토큰은 EAA로 시작한다 → API 주소는 `graph.facebook.com`을 쓴다(graph.instagram.com 아님).
- Notion 속성 이름과 Status 값(collected, picked, generated, approved, posted, rejected)은 DB에 있는 그대로 쓴다.
  공통 Notion 접근은 `pipeline/notion.py`를 거친다.
- 파이프라인 안에서 Claude에게 보내는 프롬프트는 영어로 쓰고 `prompts/`에 파일로 둔다.
  고칠 때는 덮어쓰지 말고 `picker_v1.md` → `picker_v2.md`처럼 새 버전 파일을 만든다(보고서 부록용).
- 설정값(검색어, 개수, 시간 등)은 코드에 박지 말고 `config/*.yaml`에 둔다.
- 작업할 때마다 `docs/worklog.md`에 날짜, 누가(Claude Code / Antigravity), 한 일, 결정과 이유, 막힌 곳, 걸린 시간을 짧게 남긴다.

## 실행 일정 (v1 기록. 2026-12-02부터 schedule은 꺼져 있고 workflow_dispatch만 남음)
- `produce.yml`: Collector → Picker → Creator, 매일 13:00 KST(`0 4 * * *`). 오후에 사람이 Notion에서 검토·승인한다.
- `publish.yml`: Scheduler, 매일 20:30 KST(`30 11 * * *`). Status=approved만 게시하고, 없으면 그날은 건너뛴다.
- 둘 다 workflow_dispatch로 수동 실행할 수 있다.

## 분업: Claude Code = 플래너/리뷰어, Antigravity = 구현 (Picker부터)
(2026-12-02 사람 결정: v2 첫 구현은 사람이 "Claude가 밤사이 직접 개발"하라고 해서 Claude가 직접 짰다. 다음 기능부터
아래 순서로 돌아갈지는 사람이 정한다.)
Collector는 마감 때문에 Claude Code가 직접 짰다. Picker부터는 아래 순서를 따른다.

1. **명세**: Claude Code가 `docs/tasks/<이름>.md`에 태스크 명세를 쓴다.
   목적, 입력/출력(Notion 속성·Status 변화), 바꿀 파일, 지켜야 할 것(위 규칙), 완료 기준(검증 명령 포함)을 담는다.
   **사용자의 확인을 받기 전에는 구현을 맡기지 않는다.**
2. **구현 위임**: 확인되면 터미널에서 Antigravity를 부른다.
   - 먼저 `agy --help`로 파일 수정 허용 모드 플래그를 다시 확인한다(2026-11-26 기준 `--mode accept-edits`).
   - 예: `agy --mode accept-edits -p "Implement the task in docs/tasks/picker.md. Follow CLAUDE.md."`
     (`-p`는 바로 뒤 인자를 프롬프트로 먹는다. `agy -p --mode ...`로 쓰면 `--mode`가 프롬프트가 되어 실행이 거부된다. 2026-11-26 실제로 겪음.)
   - `--dangerously-skip-permissions`는 쓰지 않는다.
3. **리뷰**: agy는 TTY가 아닐 때 출력이 비어 있을 수 있다(버그). 출력에 기대지 말고
   `git status` / `git diff`로 실제 바뀐 내용을 보고, 태스크의 완료 기준대로 리뷰하고 검증 명령을 직접 돌린다.
   기준에 못 미치면 고칠 점을 정리해서 다시 위임한다.
4. **기록**: `docs/worklog.md`에 누가 무엇을 했는지(명세 작성, 구현, 리뷰 결과, 재위임 횟수)를 남긴다.

## 실행
```
pip install -r requirements.txt
cp .env.example .env   # 값 채우기
python -m pipeline.collector --dry-run   # Notion에 쓰지 않고 검색만
python -m pipeline.collector
```
