# Task: 릴스 렌더링 (5단계, v1)

작성: Claude (claude.ai) · 실행: 맥의 Claude Code `/render-reel runs/<run>` · 확인: 사람

## 왜 둘로 나눴나
- 5a `python -m pipeline.clip_prep --run runs/<run>` (코드, 매번 같은 결과): 승인된 대본의 앱 장면을 스크린샷으로 클립(1080x1920)을 만들고, 남의 썸네일과 영상 플레이어를 흐린다. 무엇을 보여 주고 무엇을 가릴지는 여기서 정해진다.
- 5b `/render-reel runs/<run>` (Hypit, 에이전트가 실행): 자막, 전환, 움직임, AI 장면(HiAPI 이미지)을 입혀 reel.mp4로 렌더링한다. Hypit 설계도(.svml)는 runs/<run>/hypit/에 남아 다시 렌더링할 수 있다.
- Hypit은 렌더링에 Chromium을 써서 Claude(claude.ai) 작업 공간에서는 못 돌린다(브라우저 실행이 막힘, 2026-11-29). 그래서 맥의 Claude Code에서 돌린다.

## 확인할 것 (사람)
- reel_frames.jpg로 자막, 흐림, AI 장면 확인 → 괜찮으면 영상 승인(run.json에 기록)
- AI 장면이 있으면 인스타 게시 때 "AI로 만듦" 표시를 켠다
