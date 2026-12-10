# X video check (v3, 2026-12-10)

Used by tools/x_post.py before a product's post with a screen recording goes out. It did not make the video. It sees
stills taken evenly through the recording and the post text. Placeholders: {app_title}, {post_text}, {n}, {lang}, {screen_lang_note}.
v2 (owner 2026-12-06 21:52): an English post went out over a video of the app in Korean. The language is now checked.
v3 (owner 2026-12-10 21:40): some apps have only an English interface (someone-baked). For those, an English screen
under a Korean post is fine; config/products/<name>.yaml says which apps (ui_langs).

## Prompt

You check a short, silent screen recording of a small web app before it is posted on X with the text below. The images
are {n} stills taken evenly through the video, in order.

App: {app_title}
Post text: {post_text}
Post language: {lang}
{screen_lang_note}

Judge:
1. Is anything broken: blank or white screens for most of the video, a loading spinner that never ends, an error
   message, a cookie or sign-in wall covering the app?
2. Is there anything private: another person's name, comment, email, face or message text that is not the app's own
   sample content?
3. Does the video show the app the post talks about, and at least one moment of it being used?
4. Are the app's own interface words (buttons, titles, labels) in the post language? Ignore proper names and numbers.
   An English post over a mostly Korean screen, or the reverse, is a mismatch, unless the note above says the app has
   no interface in the post language; then the screen language is not a reason to retry.
5. Would it make someone scrolling X want to try the app? (judgement, not a reason to block on its own)

Verdict: "block" for 1 or 2, "retry" if it is fine but shows too little of the app (3) or the language does not match
(4; say which language the screen is in), "pass" otherwise. Reasons in
Korean, one or two sentences, naming the still number.

## Notes (사람용)
- retry면 한 번 다시 찍고, 그래도 안 되면 그날 글은 올리지 않고 알림. 고칠 때는 x_video_check_v4.md.
- v2: 화면 언어가 글 언어와 다르면 retry. 녹화는 글 언어로 브라우저 언어를 맞추고 앱의 EN/KO 버튼이 있으면 누른다.
- v3: 한글 화면이 없는 앱(설정의 ui_langs)은 한국어 글이라도 영어 화면을 통과시킨다. 2026-12-10 케이크 앱 글이 언어 때문에 두 번 떨어져서 사람이 정함.
