# palette-pipeline

팔레트키친 인스타 계정을 위한 마케팅 파이프라인: Collector → Picker → Creator → Scheduler → Reviewer.
단계 사이는 Notion DB, 실행은 GitHub Actions(13:00 KST 생성, 20:30 KST 게시). 규칙과 분업은 [CLAUDE.md](CLAUDE.md), 기록은 [docs/worklog.md](docs/worklog.md).

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # 값 채우기
.venv/bin/python -m pipeline.collector --dry-run
.venv/bin/python -m pipeline.collector
```
