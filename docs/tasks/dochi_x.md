# Task: Dochi & Co. X 계정 (v1, 같은 마케팅 팀 + 화면 녹화)

작성: Claude (대화, 2026-12-06 00:10) · 구현: Claude(사람이 "지금 해" 흐름) · 리뷰: Claude Code
먼저 [CLAUDE.md](../../CLAUDE.md), [x_pipeline.md](x_pipeline.md), [orchestrator.md](orchestrator.md)를 읽을 것.

## 사람 결정 (2026-12-05 23:58 ~ 12-06 00:05)
- 팔레트키친 X 파이프라인을 Dochi & Co.(https://dochi-and-co.vercel.app, 레포 dochinamu/dochi-and-co) 앱들에도 쓴다. 다른 X 계정에 올린다.
- 글마다 그 앱의 화면 녹화를 붙인다. 기획에서 중요한 부분, 보기에 끌리는 부분을 보여 준다.
- 언어는 한국어와 영어를 번갈아(어느 쪽이 데려오는지도 본다). 매일 1개.

## 흐름
제품을 설정 파일로 나눈다: `config/products/palette.yaml`(지금 값), `config/products/dochi.yaml`(새로).
제품마다 X 계정 토큰(.env와 Secrets 이름 앞머리가 다름: `X_` / `X_DOCHI_`), 앱 설명, 브랜드 규칙, 정찰 검색어, 링크 주소와 UTM.

주간 (일요일, Actions):
1. 정찰: Dochi 검색어(작은 웹 장난감, 사이드 프로젝트, "I made a website" 류, 한국어/영어)로 잘된 글. 기존 x_scout 그대로, 제품 설정만 다름.
2. 팀 회의(x_team): 날마다 소개할 앱과 언어를 코드가 먼저 정한다(앱 5개를 돌아가며, 최근 배포 앱 우선, 언어 KO/EN 번갈아).
   카피라이터 2, 패널 4(브랜드 담당은 Dochi 규칙으로, 독자는 "X에서 재밌는 웹사이트를 찾는 사람"), 수정, 2차, 편집장. 같은 코드.
3. 연출(새, `pipeline/x_director.py`, 프롬프트 `prompts/x_director_v1.md`): 앱마다 한 번, Playwright로 앱을 열어 화면 캡처와
   누를 수 있는 요소 목록을 뽑고, 디렉터 에이전트(이미지 입력)가 그 주 글에 맞는 촬영 순서(shot list: 기다리기, 누르기, 스크롤, 입력, 끌기,
   최대 20초)를 쓴다. 사람이 `config/products/dochi.yaml` apps[].notes에 적은 "꼭 보여 줄 것"이 우선.

매일 20시대 (Actions, Dochi는 팔레트키친과 시간을 다르게):
4. 촬영(새, `tools/screen_record.py`): Playwright 세로 720x1280(모바일 화면)으로 촬영 순서대로 녹화 → ffmpeg로 mp4(H.264), 앞뒤 자르기.
   소리는 녹음되지 않는다(X에서도 기본은 음소거로 재생).
5. 영상 점검(새, 프롬프트 `prompts/x_video_check_v1.md`): 영상에서 뽑은 장면 6장을 보고 빈 화면, 로딩, 오류, 개인정보(남의 댓글 이름 등),
   글과 안 맞는 장면을 본다. 걸리면 한 번 다시 찍고, 또 걸리면 그날은 글만 올리지 않고 건너뛰고 알림.
6. 게시: X 동영상 업로드(v2 chunked: initialize, append, finalize, status, OAuth 2.0 `media.write`) 후 글과 함께. 알림.

## 계정과 권한
- 새 X 계정은 사람이 만든다. 토큰은 콘솔 생성 화면에 media.write가 없어서, 우리가 OAuth 2.0 PKCE 로그인 화면을 띄워 받는다:
  `python -m tools.x_auth --product dochi`(맥 터미널, 브라우저에서 Dochi 계정으로 로그인 후 허용) → .env `X_DOCHI_*`. 그다음 Secrets에.
  콜백 http://127.0.0.1:8000/callback (앱 설정에 이미 있음). 스코프: tweet.read tweet.write users.read offline.access media.write.
- 사용 사례 설명은 가입 때 이미 "Dochi & Co. 계정, 자기 제품만"으로 적음.

## 지켜야 할 것
- 각 앱은 사람이 만든 것. 없는 기능, 숫자, 후기를 쓰지 않는다. 남의 글과 영상 따라 하지 않는다(표절 감시 그대로).
- 녹화 중 좋아요, 댓글, 업로드처럼 남는 행동을 하지 않는다(촬영 순서에서 막음: 그런 버튼은 누르지 않음). World Table 사진 올리기, 공유 버튼 금지. Solomon "병에 담기"는 눌러도 됨(사람 2026-12-07 21:20: 지금은 애니메이션만 나오고, 쌓인 시험 고민은 나중에 지움). 이메일은 입력하지 않음.
- 남의 댓글이나 이름이 화면에 나오면 영상 점검에서 막는다.
- 링크: `https://dochi-and-co.vercel.app/<slug>?utm_source=x&utm_content=d<MMDD>`.

## 완료 기준
- 테스트: 제품 설정 읽기, 날짜별 앱과 언어 배정, 촬영 순서 실행기(가짜 페이지), 금지 버튼 막기, 업로드 순서(가짜 응답), 토큰 앞머리.
- Actions dry-run: 한 앱 촬영 → mp4 → 점검까지, 게시 없이. 사람이 영상을 보고 OK한 뒤 매일 자동.
