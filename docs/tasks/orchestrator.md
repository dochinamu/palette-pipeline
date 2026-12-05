# Task: Orchestrator (v1, 자동 운영)

작성: Claude (대화, 2026-12-05 16:00) · 구현: 사람 확인 뒤 · 리뷰: Claude Code
먼저 [CLAUDE.md](../../CLAUDE.md)와 [critic.md](critic.md)를 읽을 것. **사람이 이 명세를 확인하기 전에는 구현하지 않는다.**

## 사람 결정 (2026-12-05 16:00)
"일단 승인하고, 알림 보내주면 이상한 건 내가 삭제할게."
게시 전 yes를 없앤다. 점검(critic, 사진 점검)을 통과하면 자동으로 올리고, 올린 직후 알림을 보낸다. 사람은 알림을 보고 이상한 글을 지운다.
README "지키는 것" 첫 줄(사람 yes 전에는 안 올라감)을 이 날짜와 이유로 고친다. 수동 모드(--yes 없는 확인)는 그대로 남긴다.

## 목적
사람이 단계마다 보던 흐름을 에이전트들이 돌린다. 사람은 알림을 읽고, 필요하면 지운다.

## 에이전트와 순서
주간 (일요일 저녁, 자동):
1. 분석가: `pipeline.collect`, `pipeline.reviewer` (있는 코드)
2. 기획 회의 (새 `pipeline/meeting.py`, 프롬프트 `prompts/meeting_v1.md`): 관점이 다른 에이전트 3개(1인 가구 독자, 브랜드 담당, 데이터 담당)가
   collect.md와 report.md를 읽고 다음 주 글 7개의 주제와 첫 줄 후보를 낸다 → 서로의 안을 한 번 반박 → 편집장 에이전트가 고른다.
   회의가 바꿀 수 있는 것: 주제(pillar 안에서), 첫 줄 방향, 다룰 메뉴(app_menus 안에서). 바꿀 수 없는 것: 조건 순서(problem/feature),
   가설, 판정 규칙, 게시 시간, 브랜드 규칙. 회의록은 `runs/week-<날짜>/meeting.md`(보고서 부록 재료).
3. 작가: `pipeline.week_plan --from` (회의 결과를 프롬프트에 넣는 자리 하나 추가, week_plan_v10)
4. 비평가: `pipeline.critic` → block/fix가 있는 글만 작가가 한 번 고치고 critic이 다시 본다(critic.md 2단계의 --revise)
5. 사진가 + 사진 점검: 사진 생성 API로 만들고, 사진 점검은 API(이미지 입력) 호출 `prompts/photo_check_v1.md`
   (내용은 .claude/agents/photo-checker.md와 같게). 주간 크레딧 상한 `config/experiment.yaml auto.max_image_credits`.
6. 알림: 주간 요약(글 7개 첫 줄, 점검 결과, 쓴 크레딧, 회의에서 고른 이유 세 줄)

매일 20:00 (자동):
7. 게시: 그날 글이 critic block 없음 + 사진 점검 "다시 만들기" 없음이면 스레드 글 + 인스타 캐러셀을 올린다.
   하나라도 걸리면 그날은 올리지 않고 알림으로 이유를 보낸다.
8. 알림: 올린 글 링크 두 개, 점검에서 fix로 남은 것, 지우는 방법

48시간 뒤: reviewer가 시점값을 남긴다(있는 코드). 판정은 지금 규칙 그대로.

## 실행 장소
GitHub Actions 예약 실행(맥이 꺼져 있어도 됨). `auto-weekly.yml`(일 18:30), `auto-daily.yml`(매일 20:00).
Claude 대화의 예약 작업으로는 하지 않는다(그 경로에서는 게시마다 사람 yes가 필요하다).
- Secrets에 추가: THREADS_TOKEN, THREADS_USER_ID, SUPABASE_SERVICE_ROLE_KEY, 사진 API 키, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
- 상태 저장: 실행이 끝나면 runs/ 변경을 `auto` 브랜치에 커밋(collect.json처럼 남의 글이 든 파일은 제외, 지금 .gitignore 규칙대로)
- 키 노출 금지 규칙 그대로(로그에 URL과 토큰 안 찍기)

## 알림
텔레그램 봇(새 `tools/notify.py`). 실패해도 파이프라인은 멈추지 않고 run.json에 남긴다.
지우기: 인스타와 스레드 앱에서 사람이. 지운 글은 `python -m tools.threads_post <주> --record-deleted <id>`(새 옵션)로 표시해
리뷰와 판정에서 어떻게 셀지 정한다(지운 글은 판정에서 빼고 보고서에 사례로).

## 확인할 것 (구현 전)
- 사진 생성 API: 지금 카드 사진은 Claude Code의 Higgsfield MCP로만 만든다. 자동 실행에서 쓸 API(Higgsfield API, HiAPI 이미지 모델 등)와 값을 확인.
  못 찾으면 v1은 "사진은 일요일에 사람이 /card-photos 한 번, 나머지 자동".
- Threads API로 글 삭제가 되는지(되면 알림에 삭제 명령 한 줄).
- 회의 에이전트 3개 + 편집장 + 작가 + 비평가 주 1회, 사진 점검 7~21장: 한 주 API 비용 추정을 run.json에 남김.

## 지켜야 할 것
- 에이전트가 사람인 척 댓글에 답하지 않는다(이번 범위에서 댓글 답글 없음).
- 남의 콘텐츠를 따라 하지 않는다. 회의 에이전트는 남의 글 문장을 가져오지 않는다(collect.md 트렌드는 메뉴와 재료 이름만).
- 인스타 AI 라벨 자동으로 켬. 앱이 안 낸 메뉴 금지는 critic이 block으로 막는다.
- 사람이 지운 글, 사람이 고친 설정은 에이전트가 되돌리지 않는다.

## 완료 기준
- 모든 단계에 `--dry-run`(API 호출과 게시 없이 무엇을 할지 출력). Actions에서 dry-run 한 번 성공.
- 테스트: 게시 판단(block이면 안 올림), 알림 실패해도 계속, 크레딧 상한 넘으면 멈춤.
- 12-09 20:00 첫 자동 게시, 알림 도착 확인.
