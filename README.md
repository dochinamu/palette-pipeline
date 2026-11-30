# palette-pipeline

팔레트키친 인스타 계정([@palettekitch.en](https://www.instagram.com/palettekitch.en/))의 릴스를, 반응이 검증된 YouTube 쇼츠에서 출발해 만드는 파이프라인입니다. 연세대 PSY3172 캡스톤 결과물입니다.

레포: https://github.com/dochinamu/palette-pipeline

## 흐름

```
찾기 → 고르기 → 원본 받기 → 클론 지시서 [승인] → 자막 표 [승인] → 샷 목록과 크레딧 [승인]
→ 장면 생성 (Higgsfield) → 검수 [사람] → 편집 (Hypit) → 게시 [사람, 인스타 앱] → 반응
```

한 번 실행하면 `runs/<날짜-이름>/` 폴더 하나에 결과가 모입니다. 단계마다 `run.json`의 `stages`에 시작과 끝 시각, 비용, 결과 파일이 남습니다. 단계마다 앞 단계가 남긴 파일을 읽기 때문에 중간에 멈췄다가 이어서 돌릴 수 있습니다.

## 준비 (처음 한 번)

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

## 한 번 돌리기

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

## 설정과 규칙

| 파일 | 내용 |
|---|---|
| `config/brand_rules.md` | 모든 프롬프트에 들어가는 브랜드 규칙 (v1은 `brand_rules_v1.md`로 보관) |
| `config/reels.yaml` | 모델, 생성 도구, 모든 클론에 적용하는 바꿀 항목(default_swaps), 금지 문자 |
| `config/outliers.yaml` | 검색어, 기간, 구독자와 조회수 하한 |
| `config/instagram.yaml` | 게시 기본값, 반응 지표 |
| `prompts/` | 파이프라인 안의 프롬프트 (영어). 고칠 때는 새 버전 파일로 (`clone_brief_v1` → `v3`) |
| `.claude/commands/clone-reel.md` | 5단계 지시문. 승인을 기다리는 지점과 비용 규칙이 적혀 있음 |

## 지키는 것

- 결과물에 원본 영상의 화면과 소리를 넣지 않습니다. 장면은 새로 생성하고, 자막은 같은 정보를 우리 말투로 다시 씁니다. 원본 파일은 컷 시점과 자막 위치를 재는 데만 쓰고 커밋하지 않습니다.
- 크레딧이 드는 생성 전에 샷 목록과 비용을 보고 승인합니다. 가장 싼 Seedance 등급부터 씁니다.
- 사람이 승인하기 전에는 아무것도 올라가지 않습니다. AI로 만든 영상은 게시할 때 AI 정보 표시를 켭니다.
- 키와 토큰은 `.env`에만 둡니다.

## 다른 프로덕트에 쓰려면

`config/brand_rules.md`, `config/outliers.yaml`의 검색어, `prompts/`의 채널 설명, `config/reels.yaml`의 default_swaps를 바꿉니다.

## 예전 구조

`pipeline/collector.py`, `pipeline/picker.py`(Notion DB 연결)와 GitHub Actions(`produce.yml`, `publish.yml`)는 11월 26일 첫 설계입니다. 지금 릴스 흐름에서는 쓰지 않습니다. 앱 화면을 넣던 버전(`pipeline/app_recorder.py`, `script_writer`, `/render-reel`)은 `runs/20261129-course-01`에 기록이 있습니다. 경과는 [docs/worklog.md](docs/worklog.md), 규칙과 분업은 [CLAUDE.md](CLAUDE.md)에 있습니다.
