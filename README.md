# palette-pipeline

팔레트키친([앱](https://palette-kitchen-app.vercel.app), 인스타 @palettekitch.en, 스레드는 만든 사람 계정 @superdochi)을 알리는 1인 메이커용 마케팅 파이프라인입니다. 연세대 PSY3172 캡스톤 결과물입니다.

지금(v2, 2026-12-02부터)은 **유입 가설을 검정하는 파이프라인**입니다. 매일 밤 스레드 글 하나와 같은 말을 담은 인스타 사진 카드 하나를 올리고, 글마다 고유 UTM 링크로 앱에 들어온 사람을 세어, 미리 적어 둔 가설이 맞는지 판정합니다. v1(터진 쇼츠를 클론한 릴스)은 아래 "v1"에 남겨 두었습니다.

레포: https://github.com/dochinamu/palette-pipeline

## 질문과 가설

어떤 글이 사람을 앱까지 데려오나. 가설(사전 등록, [docs/hypotheses.md](docs/hypotheses.md)): "같은 재료로 질리게 먹는다"는 문제를 꺼낸 글(problem)이 기능을 소개하는 글(feature)보다 조회 1,000회당 앱에 들어온 사람이 많다. 바꾸는 건 프레임 하나이고 날마다 번갈아 둡니다. 판정 규칙은 `config/experiment.yaml`에 있고 숫자를 보기 전에 정했습니다.

## 흐름

```
지난주 모으기 (앱 메뉴, 댓글, 숫자) → 주간 글 초안 (Claude) → [사람: 고르고 고침] → 카드 사진 생성 (Higgsfield) → [사람: 사진 검수] → 카드 렌더
→ 매일 21시 [사람: yes] 스레드 글 + 인스타 카드 게시 → 48시간 뒤 리뷰 (스레드 조회 + 앱 방문) → 주간 판정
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
| 매일 21시 (5분) | `python -m tools.threads_post <주> --post 1202-problem` | run.json publish | 글 확인하고 yes |
| 매일 21시 | `python -m tools.publish <주> --image cards/1202-problem.png --post-id 1202-problem` | run.json publish | 카드 확인하고 yes |
| 게시 48~60시간 뒤 | `python -m pipeline.reviewer <주>` | report.md, run.json checkpoints | 판정 읽기, 다음 주 글 정하기 |

- 명령은 `.venv/bin/python -m ...`으로 실행합니다. `week_plan`은 `--show-prompt`로 API를 부르지 않고 프롬프트만 볼 수 있습니다.
- 스레드 글을 앱에서 손으로 올려도 됩니다. 글에 그 글의 UTM 링크만 있으면 리뷰어가 찾아 씁니다(`threads_post --record <id>`로 기록도 가능).
- 인스타 카드에는 링크를 걸 수 없어서, 인스타 유입은 프로필 링크(`utm_content=link_in_bio`)로 채널 단위로만 봅니다.
- 리뷰는 글마다 48시간 시점 값을 한 번만 저장하고 다시 덮어쓰지 않습니다. 판정은 그 값으로만 합니다.

## 설정과 규칙

| 파일 | 내용 |
|---|---|
| `docs/hypotheses.md` | 가설, 바꾸는 것과 고정하는 것, 판정 기준 (사전 등록) |
| `config/experiment.yaml` | 가설과 판정 규칙, 게시 시간, UTM, 주간 글 순서, 앱 설명 |
| `config/exclusions.json` | 셀 때 빼는 기록 (본인 익명 id, 봇 리퍼러). 기록은 지우지 않습니다 |
| `config/threads.yaml` | 스레드 API, 링크 위치(미리보기 카드로 고정), 수집 지표 |
| `config/instagram.yaml` | 인스타 게시 기본값, AI 표시, 카드 이미지 버킷 |
| `config/brand_rules.md` | 브랜드 규칙. 글에는 "가치", "하지 않는 것", "표시" 부분만 들어감 |
| `config/card_lint.json`, `config/reels.yaml` | 기계적으로 막는 문자와 표현 (block은 게시 안 함, warn은 사람이 봄) |
| `config/card_voice.md` | 인스타 카드와 캡션 말투. 사용자가 고른 레퍼런스(`docs/references/card_voice/`)와 패턴, 하지 말 것, 우리 예시. 주간 글 프롬프트에 통째로 들어감. 말투를 바꾸려면 이 파일을 고침 |
| `config/experiment.yaml` week_plan.avoid_words | 당분간 쓰지 않을 말 (지금: 양배추). 프롬프트에 들어가고, 모든 글에서 warn으로 걸림 |
| `prompts/week_plan_v3.md`, `prompts/card_photo_v1.md` | 파이프라인 안의 프롬프트 (영어). 고칠 때는 새 버전 파일로 (v1, v2는 기록) |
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
- 남의 콘텐츠를 클론하지 않습니다(v1에서 원본을 따라 했다는 댓글을 받고 삭제한 뒤 정한 것).
- 키와 토큰은 `.env`에만 둡니다.

## 다른 프로덕트에 쓰려면

`config/experiment.yaml`(가설, 조건, 앱 설명, 앱 주소), `config/brand_rules.md`, `prompts/week_plan_v1.md`의 조건 설명을 바꿉니다. 앱이 `visits` 표에 UTM을 남기지 않는다면 `tools/app_visits.py`만 그 앱의 분석 도구에 맞게 바꾸면 됩니다.

## 테스트

```
.venv/bin/pip install pytest
.venv/bin/python -m pytest -q tests
```
네트워크 없이 가짜 응답으로 스레드 API, 앱 방문 집계(실제 표에서 뽑은 10줄로 SQL 결과와 대조), 리뷰 판정, 이미지 업로드, 주간 글 단계를 확인합니다.

## v1: 터진 쇼츠를 클론한 릴스 (11-27 ~ 12-01)

첫 릴스를 11-30에 올렸다가, 원본 크리에이터를 순서까지 따라 했다는 댓글이 달려 12-01 새벽에 삭제했습니다. 생성한 요리 영상은 물리 오류가 많아 매번 사람이 검토해야 했습니다. 이 실패가 v2로 바꾼 이유이고, 코드와 기록은 보고서 재료로 그대로 둡니다.

### 흐름

```
찾기 → 고르기 → 원본 받기 → 클론 지시서 [승인] → 자막 표 [승인] → 샷 목록과 크레딧 [승인]
→ 장면 생성 (Higgsfield) → 검수 [사람] → 편집 (Hypit) → 게시 [사람, 인스타 앱] → 반응
```

한 번 실행하면 `runs/<날짜-이름>/` 폴더 하나에 결과가 모입니다. 단계마다 `run.json`의 `stages`에 시작과 끝 시각, 비용, 결과 파일이 남습니다. 단계마다 앞 단계가 남긴 파일을 읽기 때문에 중간에 멈췄다가 이어서 돌릴 수 있습니다.

### 준비 (처음 한 번)

1. Python 환경
   ```
   uv venv .venv
   uv pip install --python .venv/bin/python -r requirements.txt yt-dlp
   ```
2. 키: `cp .env.example .env` 후 값 채우기 (`.env`는 커밋하지 않습니다)
   - `YOUTUBE_API_KEY`: 찾기
   - `ANTHROPIC_API_KEY`: 고르기, 클론 지시서
   - `IG_TOKEN`, `IG_USER_ID`, `IG_APP_SECRET`: 게시 기록, 반응 수집 (토큰에 인사이트 권한 필요)
   - `NOTION_*`: 예전 Collector와 Picker용, 지금 흐름에서는 안 씀
3. Claude Code에 Higgsfield 연결 (유료 플랜, 생성할 때마다 크레딧 차감)
   ```
   claude mcp add --transport http --scope user higgsfield https://mcp.higgsfield.ai/mcp
   ```
   Claude Code를 다시 켜고 `/mcp`에서 higgsfield 로그인
4. Hypit과 FFmpeg
   ```
   npx skills add hypit-ai/hypit -g
   ```
5. 인스타 토큰 확인: `.venv/bin/python -m tools.publish runs/<run> --check` (아무것도 올리지 않음)

### 한 번 돌리기

예시 run: `runs/20261129-course-02` (양배추 소분 릴스)

| 단계 | 명령 | 결과 | 사람이 하는 일 |
|---|---|---|---|
| 1 찾기 | `python -m tools.youtube_outliers --json runs/<run>/candidates.json` | candidates.json | 검색어 정하기 (config/outliers.yaml) |
| 2 고르기 | `python -m pipeline.format_picker --run runs/<run>` | format.md, format.json | 고른 영상 확인 |
| 3 원본 받기 (맥) | `python -m pipeline.fetch_reference --run runs/<run>` | reference/ (커밋 안 됨) | |
| 4 클론 지시서 | `python -m pipeline.clone_brief --run runs/<run> --direction "이번 방향"` | clone_brief.md, clone_brief.json | clone_brief.md의 승인 줄 채우기 |
| 5 생성과 편집 (맥 Claude Code) | `/clone-reel runs/<run>` | hypit_clone/, render/ | 자막 표 승인, 샷 목록과 크레딧 승인, 생성 결과 검수 |
| 6 게시 | 인스타 앱에서 직접 올린 뒤 `python -m tools.publish runs/<run> --record <릴스 링크> --file render/<파일>.mp4 --ai` | run.json의 publish | 음원 고르기, AI 정보 표시 켜기 |
| 7 반응 | `python -m tools.review runs/<run> --due` | run.json의 review | 게시 24시간 뒤, 7일 뒤에 실행 |

- 명령은 `.venv/bin/python -m ...`으로 실행합니다. 2, 4단계는 `--show-prompt`를 붙이면 API를 부르지 않고 프롬프트만 보여 줍니다.
- 5단계에서 쓸 수 없는 샷을 버렸다면, 남은 샷으로 다시 편집합니다. 예시는 `runs/20261129-course-02/hypit_clone/build_edit.py` (edit_plan.json의 컷과 자막, design_tokens.json의 색과 폰트를 읽어 edit.svml을 만들고 Hypit으로 렌더).
- 사람이 검토한 시간은 따로 남깁니다: `python -m pipeline.log_review --run runs/<run> --stage shots_review --start 19:30 --end 20:05`
- 릴스를 API로 올릴 수도 있지만(`--reel`), API로는 인스타 음원을 붙일 수 없어서 지금은 앱에서 직접 올립니다.

### 설정과 규칙

| 파일 | 내용 |
|---|---|
| `config/brand_rules.md` | 모든 프롬프트에 들어가는 브랜드 규칙 (v1은 `brand_rules_v1.md`로 보관) |
| `config/reels.yaml` | 모델, 생성 도구, 모든 클론에 적용하는 바꿀 항목(default_swaps), 금지 문자 |
| `config/outliers.yaml` | 검색어, 기간, 구독자와 조회수 하한 |
| `config/instagram.yaml` | 게시 기본값, 반응 지표 |
| `prompts/` | 파이프라인 안의 프롬프트 (영어). 고칠 때는 새 버전 파일로 (`clone_brief_v1` → `v3`) |
| `.claude/commands/clone-reel.md` | 5단계 지시문. 승인을 기다리는 지점과 비용 규칙이 적혀 있음 |

### 지키는 것

- 결과물에 원본 영상의 화면과 소리를 넣지 않습니다. 장면은 새로 생성하고, 자막은 같은 정보를 우리 말투로 다시 씁니다. 원본 파일은 컷 시점과 자막 위치를 재는 데만 쓰고 커밋하지 않습니다.
- 크레딧이 드는 생성 전에 샷 목록과 비용을 보고 승인합니다. 가장 싼 Seedance 등급부터 씁니다.
- 사람이 승인하기 전에는 아무것도 올라가지 않습니다. AI로 만든 영상은 게시할 때 AI 정보 표시를 켭니다.
- 키와 토큰은 `.env`에만 둡니다.

### 예전 구조

`pipeline/collector.py`, `pipeline/picker.py`(Notion DB 연결)와 GitHub Actions(`produce.yml`, `publish.yml`)는 11월 26일 첫 설계입니다. 지금 릴스 흐름에서는 쓰지 않습니다. 앱 화면을 넣던 버전(`pipeline/app_recorder.py`, `script_writer`, `/render-reel`)은 `runs/20261129-course-01`에 기록이 있습니다. 경과는 [docs/worklog.md](docs/worklog.md), 규칙과 분업은 [CLAUDE.md](CLAUDE.md)에 있습니다.
