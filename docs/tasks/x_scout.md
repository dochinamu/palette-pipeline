# Task: X 레퍼런스 자동 수집과 패턴 글쓰기 (v1)

작성: Claude (대화, 2026-12-05 18:20) · 구현: 사람 확인 뒤 · 리뷰: Claude Code
먼저 CLAUDE.md, docs/tasks/critic.md, docs/tasks/orchestrator.md를 읽을 것. **사람이 이 명세를 확인하기 전에는 구현하지 않는다.**

## 사람 결정 (2026-12-05 18:13~18:15)
"X에서 홍보가 잘된 글을 따라서, 우리 앱을 잘 소개하는 내용으로 올리고 싶다. 그걸로 멀티 에이전트 상호 검증 파이프라인." 레퍼런스는 API로 자동 검색.
따르는 것은 여러 계정에 공통인 형식 패턴이다. 한 글의 문장, 순서, 고유한 소재는 가져오지 않는다(v1 릴스 클론 삭제의 교훈, CLAUDE.md "남의 콘텐츠를 따라 하지 않는다").

## 먼저 할 것 (사람)
개발자 콘솔의 사용 사례 설명에 검색을 더한다(지금 문장은 "남의 글을 검색하지 않는다"라서 이대로 검색하면 설명과 다르다). 문장은 아래 "콘솔 문장".

## 흐름 (에이전트)
1. 수집 `pipeline/x_scout.py`: 최근 7일 검색(GET /2/tweets/search/recent). 검색어는 `config/x.yaml scout.queries`
   (예: 앱 출시, 1인 개발, 사이드 프로젝트, 레시피 앱, 자취 요리, 집밥 기록, 각각 lang:ko -is:retweet -is:reply).
   expansions=author_id, user.fields=public_metrics로 팔로워 수를 함께 받아 "잘됨" = (좋아요 + 재게시×2 + 답글) / max(팔로워, 100).
   같은 사람 글은 한 개만. 상위 `scout.keep`(기본 20)개를 남긴다. 한 주 읽기 상한 `scout.max_reads`(기본 200, 비용 상한), 넘으면 멈춤.
   원문은 `runs/<주>/x_refs.json`에만 둔다(.gitignore, 커밋 안 함, 표절 점검용). 보고서에는 글 id와 숫자만.
2. 패턴 분석가 (Claude, `prompts/x_patterns_v1.md`): 상위 글에서 서로 다른 계정 3곳 이상에 보이는 형식만 뽑는다.
   첫 줄 유형, 줄 수와 길이, 제품을 몇 번째 줄에서 어떻게 꺼내는지, 마지막 줄(질문, 링크, 부탁), 이미지 유무, 링크 위치.
   결과 `runs/<주>/x_patterns.md`: 패턴마다 id(P1..), 설명, 보인 계정 수, 평균 "잘됨". 원문 문장은 넣지 않는다(다섯 단어 넘는 인용 금지).
3. 작가 (Claude, `prompts/x_write_v1.md`): 그 주 글마다 `x_text`를 쓴다. 패턴 하나를 골라 `x_pattern`에 id를 남긴다.
   내용은 앱이 실제로 하는 일(config/experiment.yaml app_description)과 앱이 실제로 낸 메뉴(app_menus)만.
4. 비평가: critic.md 그대로 (브랜드 규칙, 앱 주장, 지어낸 경험, 말투, 끝맺음).
5. 표절 점검가: 코드 + Claude. 코드: 초안과 x_refs.json 각 글의 가장 긴 공통 문자열이 12자 이상이거나 글자 3-gram 겹침이 0.35 이상이면 block.
   Claude(`prompts/x_originality_v1.md`): "이 레퍼런스를 본 사람이 우리가 베꼈다고 느낄까"를 글마다 판정, 그렇다면 block.
6. 편집장: block 없는 글만 그날 게시 대상으로. 걸린 글은 작가에게 한 번 돌려 다시 4~5. 두 번째도 걸리면 그날 X는 건너뛰고 알림.
7. 게시와 알림: orchestrator.md (점검 통과 시 자동 게시, 올린 뒤 텔레그램 알림, 사람이 지움).
8. 분석가: reviewer에 X 노출(impression_count)과 방문(utm_content x<MMDD><c>)을 더하고, 패턴별로 묶어 다음 주 패턴 고르기에 넘긴다.

## 가설과의 관계
- 이번 주(12-05~12-08)는 X1(채널, docs/hypotheses.md). 패턴 글은 다음 주부터.
- 다음 가설 후보(사람이 고르고 숫자 보기 전에 적음): "패턴 P의 글이 다른 패턴보다 X 노출 1,000회당 앱 방문이 많다".

## 콘솔 문장 (사용 사례에 더할 것)
3. Learning formats: once a week we search recent public posts in Korean about app launches and home cooking
(at most 200 posts per week) to find common post formats, such as how the first line is written and where the product
is mentioned. Only format patterns are kept. Post text is kept privately for one week only to check that our own drafts
do not copy anyone, is never republished, and is not used to train any model.

## 지켜야 할 것
- 검색 결과에 답글, 좋아요, 팔로우 등 어떤 반응도 하지 않는다. 남의 계정을 언급하거나 인용 게시하지 않는다.
- 키와 토큰 출력 금지. 검색 비용은 run.json에 읽은 글 수로 남긴다.
- 프롬프트는 영어, prompts/에 버전 파일.

## 완료 기준
- `--dry-run`: 검색어와 예상 읽기 수만 출력, API 호출 없음.
- 테스트: 잘됨 점수, 같은 계정 하나만, 읽기 상한, 표절 코드 점검(같은 문장 block, 다른 문장 통과), x_refs.json이 .gitignore에 있음.
- 실제 한 번: 검색 → 패턴 3개 이상 → 다음 주 글 7개 x_text → 비평가와 표절 점검 결과를 사람이 보고 판단.
