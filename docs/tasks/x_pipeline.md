# Task: X 홍보 파이프라인 (v1, 잘된 홍보 글의 패턴 → 우리 앱 소개 글, 에이전트 상호 검증)

작성: Claude (대화, 2026-12-05 18:20) · 구현: 사람 확인 뒤 · 리뷰: Claude Code
먼저 [CLAUDE.md](../../CLAUDE.md), [critic.md](critic.md), [orchestrator.md](orchestrator.md)(자동 게시와 알림 부분)를 읽을 것.
**사람이 이 명세를 확인하기 전에는 구현하지 않는다.**

## 사람 결정 (2026-12-05)
- 18:13 X에서 홍보가 잘된 글을 따라 올리고 싶다. 내용은 우리 앱을 잘 소개하는 것. 이걸 멀티 에이전트 상호 검증 파이프라인으로.
- 18:17 참고 글은 자동 검색(X API). 사람은 나중에 결과를 보고 고치거나 더한다.
- 16:00 점검을 통과하면 승인 없이 자동 게시, 올린 뒤 알림, 이상한 글은 사람이 지움(orchestrator.md).
- 따라 하는 범위: 여러 계정에 공통으로 보이는 형식 패턴만. 한 글의 문장, 순서, 고유 소재는 가져오지 않는다(v1 릴스 클론 교훈, README "남의 콘텐츠를 따라 하지 않습니다").

## 흐름
주간 (일요일, 자동):
1. 정찰 `pipeline/x_scout.py`: X 최근 검색(/2/tweets/search/recent, 최근 7일)으로 한국어 홍보 글을 모은다.
   검색어는 `config/x.yaml scout.queries`(예: 앱 출시, 앱 만들었, 서비스 오픈, 1인 개발, 사이드 프로젝트; lang:ko -is:retweet -is:reply).
   글마다 public_metrics와 작성자 팔로워 수. 점수 = (좋아요 + 2×리포스트 + 답글) / (팔로워 + 100). 상위 30개, 한 계정에서 2개까지.
   주당 읽는 글 수 상한 `scout.max_posts_per_week`(첫 값 100, 비용 확인 뒤 사람이 조정). 결과 `runs/x-week-<날짜>/scout.json`.
   원문은 표절 점검용으로만 14일 보관 후 지움, 커밋 안 함(.gitignore).
2. 사람 추가(아무 때나): `docs/references/x/manual.md`에 링크와 메모. 정찰은 이 글들도 같이 읽고 "owner" 표시를 붙여 우선한다.
3. 패턴 분석가 `prompts/x_patterns_v1.md`: 상위 글에서 서로 다른 계정 3곳 이상에 보이는 형식 패턴만 뽑는다
   (첫 줄 유형, 길이와 줄 수, 제품을 꺼내는 위치와 방식, 링크와 사진 위치, 마지막 줄). 패턴마다 이름, 설명, 빈칸 뼈대(원문 단어 없이).
   `config/x_voice.md`에 쓴다. 사람이 쓴 줄(owner 표시)은 덮어쓰지 않는다.
4. 작가 `prompts/x_write_v1.md`: 7일치, 날마다 후보 3개. 각 후보에 쓴 패턴 이름. 사실은 app_description, app_menus, brand_rules에 있는 것만.
   X 길이 200 이하(한국어 2, 링크 23으로 셈).
5. 비평가: critic_v1(브랜드 규칙, 앱 주장, 지어낸 경험, 말투).
6. 표절 점검가: 코드로 먼저 모든 참고 글과 비교(공백 뺀 12자 이상 같은 문자열, 또는 글자 3-gram 자카드 0.3 이상이면 block).
   걸리지 않아도 가장 비슷한 참고 글 하나와 함께 LLM에 "이 글을 본 사람이 R을 베꼈다고 느낄까"를 묻고, 그렇다면 block.
7. 편집장: 통과한 후보 중 날마다 하나. 패턴마다 주 2번 이상 들어가게 고른다(어느 패턴이 데려오는지 보려고). 한 자리는 새 패턴 시험.
   이번 주 가설 카드(패턴 비교)를 `docs/hypotheses.md`에 게시 전에 적는다.
8. 알림: 주간 요약(고른 7개, 쓴 패턴, 점검에서 걸린 것, 검색 비용).

매일 20:00 (자동): 그날 글 게시(`tools/x_post.py --yes` 경로를 자동 실행용으로), 알림. 이상하면 사람이 `--delete` 또는 앱에서 삭제.
48시간 뒤: 분석가가 X 노출(impression_count)과 앱 방문(utm_content x<MMDD><c>)으로 패턴별 표. 다음 주 편집장이 참고하되 한 자리는 늘 새 패턴.

## 바꿀 파일
새 파일: pipeline/x_scout.py, pipeline/x_week.py(패턴, 작가, 비평, 표절, 편집장), tools/notify.py(텔레그램), prompts/x_patterns_v1.md,
prompts/x_write_v1.md, prompts/x_originality_v1.md, config/x_voice.md, docs/references/x/manual.md, tests/test_x_scout.py, tests/test_x_week.py.
고칠 파일: tools/x_api.py(search, users), config/x.yaml(scout), .gitignore(scout.json), README.

## 지켜야 할 것
- X 개발자 콘솔의 사용 사례 설명을 먼저 고친다(사람). 지금 설명은 "남의 글을 검색하거나 수집하지 않는다"라서 이대로는 정찰이 설명과 어긋난다.
- 검색 비용 상한을 넘으면 멈추고 알림. 키와 토큰은 출력하지 않는다.
- 남의 글에 좋아요, 답글, 리포스트, 팔로우, DM 하지 않는다. 남의 글 원문을 우리 글이나 문서에 옮기지 않는다(패턴 문서에도).
- 프롬프트는 영어, prompts/에 버전 파일.

## 완료 기준
- 테스트: 점수 계산, 한 계정 2개 제한, 비용 상한, 표절 코드 점검(같은 문자열, 자카드), 패턴 3계정 규칙, 편집장 패턴 배분.
- `--dry-run`: 검색어와 예상 비용만 출력. 실제 첫 실행 뒤 사람이 scout.json 상위 30개와 x_voice.md를 보고 고칠 것을 manual.md에.
