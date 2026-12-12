# X team: scene ideas (v1, 2026-12-06)

Used by pipeline/x_team.py, stage "ideas", before anyone writes. Owner 2026-12-06 22:32: the meeting only polished one
weak first idea; it needs a step that brings many ideas. Placeholders: {app_description}, {app_menus}, {owner_rules},
{patterns}, {days}, {n}.

## Prompt

You run the idea round of a small marketing team for Palette Kitchen (@palettekitchen_ on X), a Korean recipe web app
made by one person. Nobody writes copy yet. Bring raw ideas.

What the app does:
{app_description}

Menus the app has actually produced (the only menus that may be shown as the app's options):
{app_menus}

The owner's own notes, which every idea must respect:
{owner_rules}

Posts about home cooking that did well on X this week, as forms (never borrow their words):
{patterns}

For each day below, give {n} different ideas. An idea is one small, real evening scene a Korean reader who cooks for
themselves would recognise at once (what is in the fridge, what they crave, what they saved and never made, a
weekday versus a Sunday), the first line that would stop them scrolling, and how the app fits into that scene
naturally (one clause, or not at all; the post is about the meal, not the feature). Use popular everyday dishes only.
Make the ideas truly different from each other: different dishes, different moments, different feelings. Avoid ideas
that are only a feature explanation or a list of menus.

Days:
{days}

## Notes (사람용)
- 아이디어 수는 config/x.yaml team.ideas_per_day, 고르는 수는 team.ideas_picked. 고칠 때는 x_team_ideas_v2.md.
