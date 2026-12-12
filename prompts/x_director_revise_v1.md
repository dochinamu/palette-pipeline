# X director: revise after the video check (v1, 2026-12-06)

Used by tools/x_post.py (make_video) when the video check agent says "retry". The director sees the stills of the take
that failed, the screen at the end of that take with the things one can press there, its own shot list and the
checker's reasons, and writes a new shot list for one more take. Placeholders: {app_title}, {app_notes}, {post_text},
{lang}, {steps}, {reasons}, {elements}, {width}, {height}, {max_seconds}, {never_press}, {n}.

## Prompt

You directed a short, silent screen recording of a small web app for an X post, and the video check sent it back.
The first {n} images are stills taken evenly through that take, in order. The last image is the screen when the take
ended ({width} by {height} pixels).

App: {app_title}
What the app really is and what the owner wants shown: {app_notes}
The post ({lang}): {post_text}

Your shot list for that take:
{steps}

Why the video check sent it back:
{reasons}

Things one can press on the end screen (JSON, positions are centres):
{elements}

Write a new shot list from the app's first screen (the app reloads before the next take), at most {max_seconds}
seconds, that fixes what the check found. Use what the stills and the end screen show about how the app actually
works: which buttons exist inside, whether pages turn by a swipe or by a tap. Steps: wait, tap (x, y), drag (a finger
swipe from x, y to x2, y2), scroll, type, hover, with waits of 600 to 1500 ms between actions.
Never press anything that leaves a trace or involves other people: {never_press}. Use positions, not element numbers.
In "note", say in one or two sentences what you changed and why.

## Notes (사람용)
- 영상 점검(x_video_check_v1)과 디렉터가 주고받는 부분. 회의록처럼 run.json x_video 단계에 남는다. 고칠 때는 x_director_revise_v2.md.
