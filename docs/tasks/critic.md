# Task: Critic (v1, 글 점검 에이전트)

작성: Claude (대화, 2026-12-05) · 구현: 사람 확인 뒤 정함 · 리뷰: Claude Code
먼저 [CLAUDE.md](../../CLAUDE.md)의 "지켜야 할 것"을 읽고 따를 것. **사람이 이 명세를 확인하기 전에는 구현하지 않는다.**

## 목적
지금은 Claude가 쓴 주간 글을 사람이 처음부터 끝까지 읽으며 브랜드 규칙, 말투, 앱이 안 낸 메뉴, 사진과 문구가
맞는지를 손으로 확인한다. 코드 점검(text_issues, card_lint)은 금지 문자와 금지 표현만 잡는다.
글을 쓰지 않은 두 번째 에이전트가 의미로 점검하고, 사람은 걸린 것(block, fix)만 읽게 한다.
글을 쓴 호출과 점검하는 호출은 맥락을 나눈다. 점검 에이전트는 글을 쓴 프롬프트를 보지 않는다.

## 흐름
1. `python -m pipeline.critic runs/<주>`: plan.json을 읽는다. week_plan이 만든 주든, 대화에서 쓴 주(ad-1205)든 같다.
2. 프롬프트 `prompts/critic_v1.md`를 채운다. 넣는 것: app_description, app_menus, avoid_words
   (config/experiment.yaml week_plan), brand_rules의 글 관련 부분(week_plan.post_rules() 재사용), config/card_voice.md,
   글들(posts에서 id, condition, threads_text, card, card_slides, ig_caption, photo_dish, photo_scene만. checks, link, carousel 제외).
3. Claude 호출 1회(`reels_common.call_claude`, 구조화 출력). 모델과 effort는 `config/experiment.yaml`의 `critic:`에 둔다.
   week_plan과 다른 모델을 써도 되게 설정으로 둔다.
4. 결과를 plan.json `posts[].critic`에 쓴다: `{prompt, model, at, verdict, issues}`. 다시 돌리면 덮어쓴다(이전 값은 run.json에 남김).
5. plan.md에 글마다 "AI 점검: 통과" 또는 "AI 점검: [block] 카드 제목 '...' 앱 주장, 고칠 안: ..." 줄을 넣는다
   (week_plan.render_md에서 posts[].critic이 있으면 표시).
6. run.json "stages"에 `{"stage": "critic", prompt, model, usage, verdicts: {id: verdict}}`.
7. `--show-prompt`: 호출 없이 채운 프롬프트만 출력.

## 출력 스키마 (pydantic)
- Issue: post_id, field(threads_text, card, card_slides[n], ig_caption, photo), quote, rule(brand_rule, app_claim,
  invented_fact, ending, voice, photo_text, cross_channel 중 하나), severity(block, fix, note), why, suggestion
- PostVerdict: post_id, verdict(pass, fix, block), issues: list[Issue]
- Review: posts: list[PostVerdict]. 글 수와 id가 plan.json과 다르면 멈춘다.

## 지켜야 할 것
- 점검 에이전트는 글을 고치지 않는다. plan.json의 글 필드(threads_text, card, card_slides, ig_caption)는 건드리지 않고 critic만 쓴다.
- block이 있어도 게시를 자동으로 막지는 않는다(게시는 원래 사람 yes). threads_post와 publish 미리보기에 critic block을 한 줄 보여 주는 것은 2단계.
- 프롬프트는 영어, prompts/에 버전 파일. 키는 출력하지 않는다.
- 실험 조건(problem/feature), 주제, 판정 규칙은 점검 대상이 아니다(사람이 정한 것).

## 바꿀 파일
새 파일 `pipeline/critic.py`, `tests/test_critic.py`(가짜 call_claude로: 결과가 plan.json과 plan.md에 들어가는지, 글 필드가 안 바뀌는지,
id가 안 맞으면 멈추는지). 고칠 파일 `pipeline/week_plan.py`(render_md에 한 줄), `config/experiment.yaml`(critic: model, effort, max_tokens, prompt).
README "한 주 돌리기" 표에 한 줄.

## 완료 기준
- `.venv/bin/python -m pytest -q tests` 전부 통과
- `.venv/bin/python -m pipeline.critic runs/ad-1205 --show-prompt` 가 API 없이 프롬프트를 출력
- 실제 확인(사람이 정한 뒤, 호출 1~2회): 첫 주 초안 `git show 4b20f86:runs/week-20261202/plan.json`을 임시 폴더에 두고 critic을 돌린다.
  docs/worklog.md에서 사람이 그 뒤 고친 것(카드 작은 줄 말투, 끝맺음, 문구의 주인공 등)을 점검이 잡았는지 사례로 비교한다.
  숫자를 세지 않고 "잡은 것 / 놓친 것" 두세 개씩 보고서용으로 남긴다.

## 2단계 (나중, 사람이 정함)
- `--revise`: block과 fix가 있는 글만 글쓴이 호출에 이슈를 넘겨 한 번 고치게 하고, critic이 다시 본다. 두 번째에도 걸리면 사람에게.
  말투는 사람이 많이 고치는 영역이라, 자동 수정이 사람 말투에서 멀어지지 않는지 먼저 본 뒤에 켠다.
- 다른 회사 모델을 critic으로(같은 모델끼리 같은 실수를 놓치는 것 줄이기). 키가 하나 더 필요하다.
- 게시 미리보기(threads_post, publish)에 critic 결과 한 줄.

## 함께 바뀐 것 (이 명세와 같이, 12-05)
- `.claude/agents/photo-checker.md`: 사진을 만든 에이전트 말고 따로 보는 서브에이전트(읽기만 함).
- `.claude/commands/card-photos.md` 5단계: 직접 채점하지 않고 photo-checker에게 넘겨 그 판정을 그대로 보여 준다.
