# palette-pipeline

팔레트키친([앱](https://palette-kitchen-app.vercel.app), 인스타 @palettekitch.en, 스레드는 만든 사람 계정 @superdochi)을 알리는 1인 메이커용 마케팅 파이프라인입니다. 연세대 PSY3172 캡스톤 결과물입니다.

**유입 가설을 검정하는 파이프라인**입니다. 매일 밤 스레드 글 하나와 같은 말을 담은 인스타 사진 카드 하나를 올리고, 글마다 고유 UTM 링크로 앱에 들어온 사람을 세어, 미리 적어 둔 가설이 맞는지 판정합니다.

레포: https://github.com/dochinamu/palette-pipeline

## 질문과 가설

어떤 글이 사람을 앱까지 데려오나. 가설(사전 등록, [docs/hypotheses.md](docs/hypotheses.md)): "같은 재료로 질리게 먹는다"는 문제를 꺼낸 글(problem)이 기능을 소개하는 글(feature)보다 조회 1,000회당 앱에 들어온 사람이 많다. 바꾸는 건 프레임 하나이고 날마다 번갈아 둡니다. 판정 규칙은 `config/experiment.yaml`에 있고 숫자를 보기 전에 정했습니다.

## 흐름

```
지난주 모으기 (앱 메뉴, 댓글, 숫자) → 주간 글 초안 (Claude) → [사람: 고르고 고침] → 카드 사진 생성 (Higgsfield) → [사람: 사진 검수] → 카드 렌더
→ 매일 20시 [사람: yes] 스레드 글 + 인스타 카드 게시 → 48시간 뒤 리뷰 (스레드 조회 + 앱 방문) → 주간 판정
```

한 주는 `runs/week-<첫 게시일>/` 폴더 하나입니다: `plan.json`(글), `plan.md`(읽는 용), `photo_prompts.md`, `photos/`, `cards/`, `run.json`(게시, 리뷰, 48시간 시점값), `report.md`.

## 준비 (처음 한 번)

1. Python 환경
   ```
   uv venv .venv
   uv pip install --python .venv/bin/python -r requirements.txt
   .venv/bin/playwright install chromium   # 크롬이 이미 있으면 생략 가능
   ```
2. 키: `cp .env.example .env` 후 값 채우기 (`.env`는 커밋하지 않습니다)
   - `ANTHROPIC_API_KEY`: 주간 글 초안
   - `THREADS_TOKEN`, `THREADS_USER_ID`: 스레드 게시와 조회수 (Meta 앱에 Threads 사용 사례, 권한 threads_basic, threads_content_publish, threads_manage_insights)
   - `IG_TOKEN`, `IG_USER_ID`, `IG_APP_SECRET`: 인스타 카드 게시와 반응
   - `SUPABASE_SERVICE_ROLE_KEY`: 앱 방문 읽기, 카드 이미지 공개 주소(Supabase Storage). 앱 프로젝트의 service_role 키라 권한이 큽니다. `.env`에만 두세요
3. Claude Code에 Higgsfield 연결 (카드 사진, 생성할 때마다 크레딧 차감)
   ```
   claude mcp add --transport http --scope user higgsfield https://mcp.higgsfield.ai/mcp
   ```
4. 확인 (아무것도 올리지 않음)
   ```
   .venv/bin/python -m tools.threads_api --check
   .venv/bin/python -m tools.publish runs/week-20261202 --check
   .venv/bin/python -m tools.app_visits
   ```
5. Claude가 기기 셸에서 돌릴 때는 허용 사이트에 `graph.threads.net`, `fztcakiphhlledxaxtin.supabase.co`가 있어야 합니다.

## 한 주 돌리기

| 언제 | 명령 | 결과 | 사람이 하는 일 |
|---|---|---|---|
| 주 끝 (5분) | `python -m pipeline.collect runs/week-20261202` | collect.md (유튜브에서 여러 채널에 같이 뜬 메뉴와 재료, 앱에서 사람들이 찾은 메뉴, 글별 숫자) | 읽어 보기 |
| 주 시작 (30분) | `python -m pipeline.week_plan --start 2026-12-09 --from runs/week-20261202` | plan.json, plan.md, cards.json, photo_prompts.md | 글 고르고 고치기. 고친 뒤 `--render <폴더>`로 링크와 규칙 점검 다시 |
| 주 시작 | Claude Code에서 `/card-photos runs/week-<날짜>` | photos/, cards/<글 id>.png | 사진 크레딧 승인, 사진 검수 |
| 매일 20시 (5분) | `python -m tools.threads_post <주> --post 1202-problem` | run.json publish | 글 확인하고 yes |
| 매일 20시 | `python -m tools.publish <주> --carousel-post 1202-problem` | run.json publish | 캐러셀(표지, 글자 카드 2장, 마지막 장) 확인하고 yes |
| 게시 48~60시간 뒤 | `python -m pipeline.reviewer <주>` | report.md, run.json checkpoints | 판정 읽기, 다음 주 글 정하기 |

- 명령은 `.venv/bin/python -m ...`으로 실행합니다. `week_plan`은 `--show-prompt`로 API를 부르지 않고 프롬프트만 볼 수 있습니다.
- 스레드 글을 앱에서 손으로 올려도 됩니다. 글에 그 글의 UTM 링크만 있으면 리뷰어가 찾아 씁니다(`threads_post --record <id>`로 기록도 가능).
- 인스타 카드에는 링크를 걸 수 없어서, 인스타 유입은 프로필 링크(`utm_content=link_in_bio`)로 채널 단위로만 봅니다.
- 리뷰는 글마다 48시간 시점 값을 한 번만 저장하고 다시 덮어쓰지 않습니다. 판정은 그 값으로만 합니다.

## X 마케팅 팀 (2026-12-05~, @palettekitchen_)

X 참고 글 정찰 → 마케팅 팀 회의(카피라이터 2, 패널 4: 브랜드 담당, 독자, 그로스, 표절 감시 → 작가 답변과 수정 → 패널 2차 → 편집장) → 매일 20시 자동 게시 → 알림.
명세 docs/tasks/x_pipeline.md, 설정 config/x.yaml, 패턴 config/x_voice.md("사람" 부분에 원하는 걸 적으면 작가에게 감), 사람이 고른 참고 글 docs/references/x/manual.md.

| 언제 | 어디서 | 명령 |
|---|---|---|
| 일요일 18:17 | GitHub Actions `x-weekly` (main에 있고 이 브랜치에서 돎) | `python -m pipeline.x_scout --week <시작일>` → `python -m pipeline.x_team --start <시작일> --days 7` |
| 매일 20:03 | GitHub Actions `x-daily` | `python -m tools.x_post runs/x-week-<날짜> --today --auto` |
| 손으로 | 로컬 | `--step`으로 한 단계씩, `tools.x_post ... --delete <id>`로 지우기 |

결과: runs/x-week-<날짜>/plan.md(고른 글과 편집장 이유), meeting.md(회의록). x_refs.json(남의 글 원문)은 커밋 안 함.
Secrets: ANTHROPIC_API_KEY, X_OAUTH2_ACCESS_TOKEN, X_OAUTH2_REFRESH_TOKEN, X_CLIENT_ID, X_CLIENT_SECRET, GH_PAT(이 레포 Secrets 쓰기, X가 갱신 토큰을 바꿀 때마다 새 값을 저장),
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID(없으면 알림은 로그에만). Actions가 X 토큰을 갱신하면 로컬 .env의 X 토큰은 더 이상 안 맞는다.

### Dochi & Co. (다른 X 계정, 2026-12-06~)
같은 팀을 config/products/dochi.yaml로 돌린다(앱 5개를 날마다 돌아가며, 한국어/영어 번갈아, 글마다 앱 화면 녹화). 명세 docs/tasks/dochi_x.md.
`dochi-weekly`(일 18:47): 정찰 → 팀 회의 → 디렉터(pipeline/x_director.py, 앱 첫 화면을 보고 촬영 순서) / `dochi-daily`(매일 21:07): tools/screen_record.py로 세로 녹화 →
영상 점검 에이전트 → X 동영상 업로드 → 게시 → 알림. 영상은 Actions 실행의 artifact(dochi-video, 14일)로 볼 수 있다. 계정 토큰은 `python -m tools.x_auth --product dochi`.
앱 메모(꼭 보여 줄 것)는 dochi.yaml apps[].notes, 말투 메모는 config/x_voice_dochi.md "사람", 참고 글은 docs/references/x/manual_dochi.md.

## 설정과 규칙

| 파일 | 내용 |
|---|---|
| `docs/hypotheses.md` | 가설, 바꾸는 것과 고정하는 것, 판정 기준 (사전 등록) |
| `config/experiment.yaml` | 가설과 판정 규칙, 게시 시간, UTM, 주간 글 순서, 앱 설명 |
| `config/exclusions.json` | 셀 때 빼는 기록 (본인 익명 id, 봇 리퍼러). 기록은 지우지 않습니다 |
| `config/threads.yaml` | 스레드 API, 링크 위치(미리보기 카드로 고정), 수집 지표 |
| `config/x.yaml` | X(@palettekitchen_) 게시 설정. 한국어는 글자당 2, 링크는 23으로 세서 280 넘으면 막음(긴 글은 plan.json에 `x_text`). 게시 `python -m tools.x_post <주> --post <id>`, 연결 확인 `python -m tools.x_api --check`, 삭제 `--delete <id>` |
| `config/instagram.yaml` | 인스타 게시 기본값, AI 표시, 카드 이미지 버킷 |
| `config/brand_rules.md` | 브랜드 규칙. 글에는 "가치", "하지 않는 것", "표시" 부분만 들어감 |
| `config/card_lint.json`, `config/reels.yaml` | 기계적으로 막는 문자와 표현 (block은 게시 안 함, warn은 사람이 봄) |
| `config/card_voice.md` | 인스타 카드와 캡션 말투. 사용자가 고른 레퍼런스(`docs/references/card_voice/`)와 패턴, 하지 말 것, 우리 예시. 주간 글 프롬프트에 통째로 들어감. 말투를 바꾸려면 이 파일을 고침 |
| `config/experiment.yaml` week_plan.avoid_words | 당분간 쓰지 않을 말 (지금: 양배추). 프롬프트에 들어가고, 모든 글에서 warn으로 걸림 |
| `prompts/week_plan_v5.md`, `prompts/trend_extract_v1.md`, `prompts/card_photo_v2.md` | 파이프라인 안의 프롬프트 (영어). 고칠 때는 새 버전 파일로 (week_plan v1~v4, card_photo_v1은 기록) |
| `.claude/skills/palette-card-copy/` | Claude Code에서 카드 문구를 쓰거나 고칠 때 쓰는 스킬. 사용자가 말투를 고치면 card_voice.md 예시에 쌓음 |
| `.claude/commands/card-photos.md` | 카드 사진 생성 지시문. 크레딧 승인과 사진 검수 지점이 적혀 있음 |
| `pipeline/trends.py` | Collector의 트렌드 부분. 최근 7일 유튜브 쇼츠 제목에서 메뉴와 재료 이름만 뽑아(Claude, `prompts/trend_extract_v1.md`) 서로 다른 채널 3곳 이상에서 보인 것만 트렌드로 침. 제목, 첫 문장, 순서는 가져오지 않음 |
| `config/experiment.yaml` week_plan.pillars | 주제 갈래 6개(재료 하나로 여러 끼, 요즘 뜨는 메뉴, 나를 위한 한 끼, 장보기와 냉장고, 오늘 저녁 고르기, 만드는 사람 이야기). 12-09 주부터 조건마다 따로 돌려서 두 조건에 고르게 들어감 |
| `pipeline/collect.py` | Collector v2. 남의 인기 글은 Meta 앱 심사(threads_keyword_search) 전에는 검색이 안 돼서, 우리 데이터만 모음. collect.json, collect.md는 남의 글이 들어 있어 커밋 안 함 |
| `analysis/funnel.sql` | 앱 안 퍼널(담기, 이어 먹기, 재방문). 파이프라인 밖, 대시보드 재료 |

## 지키는 것

- 사람이 yes를 입력하기 전에는 아무것도 올라가지 않습니다. 글은 올리기 전에 규칙 점검을 거치고, block이 있으면 올리지 않습니다.
- 앱이 실제로 내지 않은 메뉴를 앱이 추천한 것처럼 쓰지 않습니다. 만든 사람이 겪지 않은 경험이나 숫자를 지어내지 않습니다.
- 카드 사진은 AI로 만들기 때문에 인스타에 올릴 때 AI 표시를 켭니다(`config/instagram.yaml` ai_generated.image).
- 앱 방문 기록은 익명 id와 UTM, 리퍼러, 지역(도시)만 씁니다. IP는 앱이 저장하지 않습니다. 기록을 지우거나 고치지 않고, 셀 때만 뺍니다.
- 남의 콘텐츠를 따라 하지 않습니다. 유튜브 트렌드는 여러 채널에 같이 뜬 메뉴와 재료 이름만 씁니다.
- 키와 토큰은 `.env`에만 둡니다.

## 다른 프로덕트에 쓰려면

`config/experiment.yaml`(가설, 조건, 앱 설명, 앱 주소), `config/brand_rules.md`, `prompts/week_plan_v5.md`의 조건 설명을 바꿉니다. 앱이 `visits` 표에 UTM을 남기지 않는다면 `tools/app_visits.py`만 그 앱의 분석 도구에 맞게 바꾸면 됩니다.

## 테스트

```
.venv/bin/pip install pytest
.venv/bin/python -m pytest -q tests
```
네트워크 없이 가짜 응답으로 스레드 API, 앱 방문 집계(실제 표에서 뽑은 10줄로 SQL 결과와 대조), 리뷰 판정, 이미지 업로드, 주간 글 단계를 확인합니다.

## 이전 코드

`pipeline/`의 collector, picker, notion, format_picker, fetch_reference, clone_brief, clip_prep, app_recorder, script_writer, reels_common과 `.claude/commands/clone-reel.md`, `render-reel.md`, `config/reels.yaml`의 일부는 이전 버전의 코드입니다. 지금 흐름에서는 `reels_common`(Claude 호출 함수)과 `config/reels.yaml`의 금지 문자 목록만 씁니다. 경과는 [docs/worklog.md](docs/worklog.md)에 있습니다.
