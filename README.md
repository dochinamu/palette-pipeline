# palette-pipeline

A reusable social media marketing pipeline, first run for **Palette Kitchen**, a recipe app where you pick a meal
and it suggests the next meals you can make with the same ingredients
(https://palette-kitchen-app.vercel.app). Built for the PSY3172 "AI as Tools" capstone (Yonsei University, Fall 2026).

The marketing steps are the same for every service: set a strategy, pick topics, create content, adapt it to each
channel, post, review the results, and feed them back into the next strategy. This repo turns those steps into code
that runs once a week (drafts) and once a day (posting), so the owner only edits, picks and approves.

## How it runs

```
Weekly (Sunday)                         Threads (daily)                Instagram (picked posts)
-----------------                       ---------------                ------------------------
collect last week                       tracking link per post         /card-photos in Claude Code
  pipeline.collect                        (UTM, pipeline.experiment)     photo prompts + credit quote -> owner approves
  app menus, post numbers,              owner approves preview          Higgsfield MCP makes the photos
  YouTube trend names                   auto-post                        photo-checker agent reviews them
        |                                 tools.threads_post             tools/render_cards.py renders the cards
7 weekly drafts (Claude API)            views + app visits per post     owner does the final check, approves
  pipeline.week_plan                      tools.threads_api,             auto-post
  service brief + strategy                tools.app_visits                tools.publish (Graph API, AI label on)
        |                                                               app visits via profile and ad links
owner reads, edits, picks posts                                           tools.app_visits
for Instagram
```

The timed steps (Sunday drafts, the evening approval and posting, the nightly numbers) are run by Claude scheduled
tasks that call the commands below. Nothing is posted without the owner's "yes" in chat.

Since 2026-12-10, Threads posting is paused: after one week, Instagram brought far more app visitors
(Threads: 588 views, 1 visitor; Instagram posts: 95 views, 6 visitors; Instagram ads: 795 views, 34 visitors).
The Threads code stays here as part of the pipeline.

## Setup

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium     # card rendering
cp .env.example .env                                  # fill in keys; never commit .env
```

Keys (`.env`): `ANTHROPIC_API_KEY`, `THREADS_TOKEN`, `THREADS_USER_ID`, `IG_TOKEN` (starts with EAA, so the API host is
graph.facebook.com), `IG_USER_ID`, `SUPABASE_SERVICE_ROLE_KEY` (reads the app's visits table, uploads card images),
`YOUTUBE_API_KEY` (trend names). Errors never print URLs that carry keys.

## One week

```
# 1. collect last week (app menus, post numbers, trend names)
.venv/bin/python -m pipeline.collect runs/week-<last>
# 2. write next week's 7 drafts with Claude (streams progress, stops if the answer is cut off)
.venv/bin/python -m pipeline.week_plan --start <YYYY-MM-DD> --from runs/week-<last>
#    after editing plan.json by hand:
.venv/bin/python -m pipeline.week_plan --render runs/week-<next>
# 3. Instagram cards, in Claude Code opened in this folder (Higgsfield MCP connected):
/card-photos runs/week-<next> <post id>
# 4. daily: preview, then post after approval
.venv/bin/python -m tools.threads_post runs/week-<next> --post <id> --dry
.venv/bin/python -m tools.threads_post runs/week-<next> --post <id>
.venv/bin/python -m tools.publish runs/week-<next> --carousel-post <id>
# 5. numbers
.venv/bin/python -m pipeline.reviewer runs/week-<next>
```

`runs/week-20261209/` is a real week from the pipeline: `plan.md` (the 7 drafts), `photo_prompts.md`, and the rendered
egg carousel in `cards/1209-problem*.png`, posted to Instagram on 2026-12-10 with the AI label on.

## Files

| Path | What it is |
|---|---|
| `pipeline/collect.py`, `pipeline/trends.py`, `tools/youtube_outliers.py` | Last week's material. Trend names count only if three or more different channels show them; no single video's title or structure is reused |
| `pipeline/week_plan.py` | Weekly drafts with the Claude API (structured JSON, streaming). Prompt in `prompts/week_plan_v9.md` |
| `prompts/` | Every prompt version, in English, kept as new files (`week_plan_v1` to `v9`, `card_photo_v1`, `v2`) |
| `config/brand_rules.md`, `config/card_voice.md` | The service brief: what to say, how it sounds, words to avoid. The prompt includes them whole, so changing the voice means editing these |
| `config/card_lint.json`, `config/reels.yaml` | Characters and phrases that are blocked (not posted) or flagged |
| `.claude/commands/card-photos.md`, `.claude/agents/photo-checker.md` | Card photo step in Claude Code and the separate reviewing agent |
| `tools/render_cards.py`, `templates/cards/` | Renders the card images (HTML template, Playwright) |
| `tools/threads_api.py`, `tools/threads_post.py` | Threads posting and insights |
| `tools/publish.py`, `tools/ig_api.py`, `tools/image_host.py`, `tools/ig_token.py` | Instagram carousel posting (images hosted on Supabase storage), token refresh |
| `tools/app_visits.py`, `config/exclusions.json` | App visits per UTM tag from the app's visits table (read only). The owner's visits and bot referrers are skipped when counting, never deleted |
| `pipeline/reviewer.py` | Views and visits per post, weekly report |
| `config/experiment.yaml` | Settings (counts, times, model, max tokens) |
| `tests/` | Tests with fake API responses: `python -m pytest -q` |

Korean notes from the build, including the v1 Reels flow and the X pipelines, are in `docs/README_ko.md`; the day-by-day log is `docs/worklog.md`.

## Also in this repo

- **v1, Reels (Nov 2026):** finding Shorts that did well (`tools/youtube_outliers.py`), clone briefs and shot generation with Higgsfield, editing with Hypit (`pipeline/clone_brief.py`, `.claude/commands/clone-reel.md`). The first Reel was taken down after viewers pointed out it copied the original's structure; v2 above was rebuilt from that lesson. Its run files were removed; the code stays as a record.
- **X posting (`pipeline/x_*.py`, `.github/workflows/x-*.yml`, `dochi-*.yml`):** a separate experiment for other accounts, run from the `main` branch. Not part of the capstone pipeline.

Post ids such as `1209-problem` come from an early problem-vs-feature split of the drafts. They are kept because the
tracking links use them.
