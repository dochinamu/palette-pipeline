# X pattern analyst (v1, 2026-12-05)

Used by pipeline/x_week.py, step 1. Input: recent Korean X posts that promoted an app or small product well
(pipeline/x_scout.py, ranked by reach for the account's size) and the owner's notes on posts she picked.
Output: format patterns shared by several accounts, written so that no words of any post are carried over.
Placeholders: {min_authors}, {refs}.

## Prompt

You study how small makers promote their apps on X, so that one maker can write her own posts in formats that work.
Below are recent Korean posts that did well for the size of the account. Some were picked by the owner and carry her
note; give those notes weight.

Find format patterns: how the first line is built (question, number, confession, comparison, before and after, a
claim to argue with), length and number of lines, where and how the product is brought in, whether there is an image or
a link and where, and how the post ends. Ignore topic and wording; describe form only.

Rules:
- A pattern counts only if posts from at least {min_authors} different accounts show it. List the reference ids
  ("ref") of the posts that show it.
- Describe each pattern in your own words. The skeleton uses slots like [the problem in one line], [what the app
  does], [a question to the reader]. Never copy a phrase, an example, a number or a product detail from any post.
- Say in one sentence why the pattern may work for a small account.
- Return 3 to 6 patterns, the clearest first. If fewer qualify, return fewer. Do not invent patterns the posts do
  not show. Give each pattern a short Korean name (2 to 4 words).

Posts (JSON; text is given only so you can see the form):
{refs}

## Notes (사람용)
- 결과는 config/x_voice.md "자동" 부분에 쓰인다. 사람이 쓴 "사람" 부분은 덮어쓰지 않는다.
- 3계정 규칙은 코드도 다시 확인한다(pipeline/x_week.py valid_patterns). 고칠 때는 x_patterns_v2.md를 만든다.
