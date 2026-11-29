# Hypit 렌더링 기록 (5b, 20261129-course-02)

작성: Claude Code, 2026-11-29 12:29 KST

## 결론
- `render/reel.mp4`는 만들어졌지만 **게시하면 안 된다.** 4번 장면(s04, first_meal_saved)에 다른 크리에이터의 유튜브 플레이어가 흐림 없이 그대로 나온다(프로필 사진, 채널명 "하람키친HaramKitchen", 영상 제목, 썸네일).
  - 원인은 5a 단계다. scenes.json에서 s04의 `blurred_regions`가 0이다. course_on_recipe 화면처럼 임베드 플레이어(iframe)를 recorder가 thumb_boxes로 못 잡은 것으로 보인다.
  - 이번 작업은 scenes.json, app.json을 고치지 말라는 지시라 손대지 않았다. 고칠 방법: app.json `screens.first_meal_saved.manual_blur`에 플레이어 영역을 넣고 → `python -m pipeline.clip_prep --run runs/20261129-course-02` → 아래 "다시 렌더링" 순서대로 다시 돌린다.
- 그래서 run.json에 `checks_passed: false`로 남겼다.

## Hypit이 한 일
- 프로젝트: `runs/20261129-course-02/hypit/`
  - `build_svml.py`: scenes.json을 읽어 `reel.svml`을 만든다. 자막과 길이를 손으로 옮겨 적지 않고 그대로 복사한다.
  - `reel.svml`: 1080x1920, 30fps, 1095프레임(36.5초). 11개 장면을 순서대로 이어 붙였고 장면 사이는 모두 컷이다.
    - 앱 장면: 5a가 만든 클립(`render/clips/s02.mp4`~`s11.mp4`)을 그대로 쓰고, 가운데 기준으로 3% 천천히 확대한다. 흐림은 클립 픽셀에 이미 들어가 있어서, 확대해도 가장자리가 약 1.5%씩 잘릴 뿐 흐린 곳이 드러나지 않는다.
    - AI 장면(s01): GPT Image 2로 9:16 정지 이미지 한 장을 만들고(1440x2560, `hypit/assets/s01_cabbage.png`에 사본 저장) 5% 천천히 확대한다.
    - 자막: Noto Sans KR ExtraBold(800), 흰 글자에 반투명 검정 둥근 상자. 높이 55~70% 구간 가운데에 놓고 장면 내내 보인다. 긴 자막은 한 줄을 지키려고 글자가 자동으로 작아진다.
  - `look.svs`(글자 크기, 배경), `reel.svrun`(렌더 대상과 AI 이미지 재사용), `hypit.runtime.json`(HiAPI 연결, 로컬 FFmpeg, 시스템 Chrome)
  - `PROGRESS.md`: 진행 기록
- 빌드
  1. `bld_20261129T031944660Z_D466C28C37` 실패: Migaku 번들 FFmpeg 5.0.1에 `-fps_mode`가 없다. 이미지 생성 전에 멈춰서 요금은 나가지 않은 것으로 보인다.
  2. `bld_20261129T032418520Z_3241BF235D` 성공: 사용자가 `brew install ffmpeg`(9.1)을 설치한 뒤 돌렸다. GPT Image 2 호출 1회가 여기서 나갔다.
  3. `bld_20261129T032735163Z_919D70096F` 성공(최종): 자막 여백을 고쳐 다시 렌더링했다. AI 이미지는 2번 빌드 결과를 재사용해서 모델을 다시 부르지 않았다.

## 모델 호출과 비용
| 모델 | 경로 | 횟수 | 비용 |
| --- | --- | --- | --- |
| GPT Image 2 (`gpt-image-2/text-to-image`, 2K, 9:16) | HiAPI (`@hypit/provider-hiapi` 0.1.0) | 1회 | Hypit이 금액을 기록하지 않음. HiAPI 대시보드에서 확인 필요(https://www.hiapi.ai/en/pricing) |

- 영상, 음성, 음악, 전사(transcription) 모델은 쓰지 않았다.
- 나머지 26건은 모두 로컬 처리(FFmpeg, Chrome)라 요금이 없다.
- HiAPI 키는 `.env`의 `HIAPI_API_KEY`를 실행할 때만 환경변수로 읽었다(Hypit env 크레덴셜 스토어). 키 값은 어떤 파일에도 쓰지 않았고 출력하지도 않았다.

## 지키지 못한 것과 이유
- **오디오 트랙**: Hypit이 무음 AAC 트랙을 넣는다(최대 -91 dB, 소리 없음). 인스타에서 음악을 넣는 데는 문제가 없어서 그대로 뒀다.
- **긴 자막의 상자 오른쪽 여백**: 7, 8번 장면은 자막이 길어서(23자, 20자) 글자가 줄어드는데, 검정 상자의 오른쪽 여백이 자막 구간 끝에서 잘려 마지막 글자가 상자 끝에 붙는다. 글자는 다 보인다. 텍스트 여백(padding)을 넣어 한 번 다시 렌더링했지만 그대로였다. 다음에 고칠 방법: 기본 글자 크기를 줄이거나 자막 구간을 좌우로 넓힌다.
- **전환**: 슬라이드 전환은 넣지 않았다. 모두 컷이다(지시에서 허용한 범위).
- **FFmpeg**: 처음에는 FFmpeg이 PATH에 없었다. 시스템 소프트웨어라 직접 설치하지 않고 멈췄고, 사용자가 `brew install ffmpeg`으로 설치했다.

## 5단계 검사 결과
ffprobe (`render/reel.mp4`):
- 영상: H.264 High, yuv420p, 1080x1920, 30/1 fps, 1095프레임
- 길이: 36.500초 (마지막 장면 end_sec 36.5와 같음)
- 크기: 2,821,963 bytes
- 오디오: AAC 무음

장면별 프레임(`render/reel_frames.jpg`, 각 장면 가운데 시점, 360x640 x 11장 가로로 이음):

| # | 자막이 scenes.json과 같은가 | 흐림 | 비고 |
| --- | --- | --- | --- |
| 1 | 같음 | 해당 없음 | AI 장면. 나무 조리대 위 생 양배추 한 통. 글자, 사람, 로고 없음 |
| 2 | 같음 | 해당 없음(0곳) | |
| 3 | 같음 | 해당 없음(0곳) | |
| 4 | 같음 | **실패: 흐림 0곳인데 남의 유튜브 플레이어가 그대로 보임** | 5a에서 고쳐야 함 |
| 5 | 같음 | 해당 없음(0곳) | |
| 6 | 같음 | 3곳 흐림 유지 | |
| 7 | 같음 | 3곳 흐림 유지 | 상자 오른쪽 여백 잘림(글자는 다 보임) |
| 8 | 같음 | 3곳 흐림 유지 | 상자 오른쪽 여백 잘림(글자는 다 보임) |
| 9 | 같음 | 4곳 흐림 유지(상단 플레이어 포함) | |
| 10 | 같음 | 4곳 흐림 유지 | |
| 11 | 같음 | 4곳 흐림 유지 | |

- 내가 넣은 글자는 자막뿐이다. 느낌표, 가운뎃점, 긴 줄표는 없다.
- checks_passed: **false** (4번 장면 때문)

## 다시 렌더링
```
cd runs/20261129-course-02/hypit
python3 build_svml.py
set -a; eval "$(grep -E '^HIAPI_API_KEY=' ../../../.env)"; set +a
hypit build reel.svrun --asset-root ../render --follow
rm ../render/reel.mp4; hypit get <build-id> --output final.video --to ../render/reel.mp4
```
`reel.svrun`이 2번 빌드의 양배추 이미지를 재사용하므로 다시 돌려도 HiAPI 요금이 나가지 않는다. 새 이미지가 필요하면 `build-record`와 `satisfy` 두 줄을 지운다.
