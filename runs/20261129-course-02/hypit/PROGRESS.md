# PROGRESS (render_hypit, 2026-11-29)

- 프로젝트 준비 완료: reel.svml(build_svml.py로 scenes.json에서 생성), look.svs, reel.svrun, hypit.runtime.json
  - HiAPI 키는 env 스토어(HIAPI_API_KEY)로 읽음. 키 값은 파일에 없음.
  - hypit check / plan 통과. 유료 요청은 GPT Image 2(2K, 9:16) 1건뿐, 나머지 26건은 로컬.
- 1차 빌드 bld_20261129T031944660Z_D466C28C37 실패(1초 만에): s02 normalize에서 FFmpeg 오류.
  - Migaku 번들 FFmpeg 5.0.1은 `-fps_mode`가 없음(5.1부터). CapCut 번들 FFmpeg에는 libx264가 없음.
  - Hypit media-local과 html-local은 libx264와 -fps_mode가 필요함.
  - s01-still Output은 저장되지 않음 → 이미지 생성은 돌지 않은 것으로 보임.
- 다음: FFmpeg 7.x(libx264 포함, ffprobe 포함) 준비 → hypit.runtime.json의 ffmpegPath/ffprobePath 수정(PATH에 있으면 config 삭제)
  → `set -a; eval "$(grep -E '^HIAPI_API_KEY=' ../../../.env)"; set +a; hypit build reel.svrun --asset-root ../render --follow`
