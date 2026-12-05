# X video check (v1, 2026-12-06)

Used by tools/x_post.py before a product's post with a screen recording goes out. It did not make the video. It sees
stills taken evenly through the recording and the post text. Placeholders: {app_title}, {post_text}, {n}.

## Prompt

You check a short, silent screen recording of a small web app before it is posted on X with the text below. The images
are {n} stills taken evenly through the video, in order.

App: {app_title}
Post text: {post_text}

Judge:
1. Is anything broken: blank or white screens for most of the video, a loading spinner that never ends, an error
   message, a cookie or sign-in wall covering the app?
2. Is there anything private: another person's name, comment, email, face or message text that is not the app's own
   sample content?
3. Does the video show the app the post talks about, and at least one moment of it being used?
4. Would it make someone scrolling X want to try the app? (judgement, not a reason to block on its own)

Verdict: "block" for 1 or 2, "retry" if it is fine but shows too little of the app (3), "pass" otherwise. Reasons in
Korean, one or two sentences, naming the still number.

## Notes (사람용)
- retry면 한 번 다시 찍고, 그래도 안 되면 그날 글은 올리지 않고 알림. 고칠 때는 x_video_check_v2.md.
