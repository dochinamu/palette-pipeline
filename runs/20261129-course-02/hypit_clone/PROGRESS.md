# PROGRESS (render_clone, 2026-11-29)

상태: hypit plan까지 하고 멈춤(사용자 지시). 빌드 안 함, 유료 요청 0건 실행.

## 만든 것
- beats.json: 원본 읽기 결과. 자막 16개(문구는 원본 프레임에서 옮겨 적음), 워터마크 교체(@palettekitch.en), 영상 요청 4개의 샷 설명
- build_svml.py → clone.svml, look.svs, clone.svrun, hypit.runtime.json(HiAPI env 키, 선택됨)
- reference_notes/: 원본 1초 격자, 자막 띠 격자, 확대(이모지, 제목, 워터마크)

## 계획 (hypit plan, 2026-11-29)
유료 5건 / 로컬 11건
| 요청 | 모델 | 조건 | 정가(HiAPI 가격표) |
| set-still | gpt-image-2 text-to-image | 2K 9:16 | $0.040 |
| seg-a | seedance-2.0 | 1080p 10초 오디오 | 10 x $0.729 = $7.29 |
| seg-b | seedance-2.0 | 1080p 9초 | $6.561 |
| seg-c | seedance-2.0 | 1080p 9초 | $6.561 |
| seg-d | seedance-2.0 | 1080p 8초 | $5.832 |
합계 약 $26.28 (참조 영상 URL 없는 요율, 오디오 추가 요금 표시는 없음)

## 빌드 전에 할 것
- HiAPI 잔액 충전(worklog 기준 $0.02)
- 모델/해상도 결정(사용자), 토끼 인형 처리 결정(원본은 미피, 계획은 일반 토끼 인형)
- 자막 시작/끝 시간을 0.25초 단위로 다시 읽어 beats.json 보정
- 생성 영상의 컷 타이밍은 모델이 정하므로 자막과 어긋날 수 있음 → 결과를 보고 자막 시간이나 컷(trim)을 맞춤
