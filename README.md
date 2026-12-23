# xtalk_py

Carrying LiveCode forward: a Python runtime for xTalk (LiveCode Script) and harvested
LiveCode stacks, drawn with raylib + Dear ImGui. Working name.

Status: early, but it runs: the Vibecode3D games, the raylib examples and several of our own apps play in its window
(`docs/GAMES_SURVEY.md` has the games one by one). Needs Python 3 and the packages in `requirements.txt`.

## Our own apps in the Python window

**Status, 23 December 2026: looked over once, not ready to ship.** They open and their main buttons work; not every game and button
has been tried by a person, and known faults are open (BitEditor is too slow to use, there is no color picker, the glow panel does nothing).

`tools/open_app.sh NAME` opens one, made from today's stack: `library` (Vibecode3D Library), `menu_maker` (Menu Screen Maker),
`project_map`, `priority_tube`, `comfy_games`, `bit_editor`. `tests/test_own_apps.py` opens all six hidden, presses their main buttons
and compares every control with the real xTalk engine after each step (23 Dec 2026: the same, 69 steps).

What is missing or different there:
- **Saving a stack.** Python can not write a stack file, so `save stack` leaves the file as it is and says "can't open stack file" in
  `the result`. What the apps keep as text (menus, maps, ratings, the Tube's order) is saved as always.
- **Speed:** BitEditor needs about 5 seconds to open (well under a second in the xTalk engines): Python copies its map each time it is handed over.
- **Groups** do not fit themselves again round their controls when one moves (BitEditor: a frame one pixel off).
- **Tabs** (Menu Screen Maker) are drawn in our own way, not as Windows draws them.
- **Fonts:** the font list is that of the computer it runs on; text may break a line elsewhere.
- Not tried by a test: choosing colours and files in the system's own dialogs, "Make a new one" and "Open in ComfyUI" in Comfy Games.

Not in the Python window: the **sound editor** (LIB_AUDIO's SOUND EDIT). It makes its sounds with LIB_SFX, a small Windows
extension that only the xTalk engines can load. Use the editor there; the sounds it saves are ordinary sound files.

Stacks made for OXT-Beyond are drawn with its dark look: every `.oxtstack`, and the names in `data/oxt_stacks.txt`.

| Path | What it is |
|---|---|
| `docs/ROADMAP.md` | decisions, phases, next step |
| `docs/GLOSSARY.md` | the LiveCode vocabulary the owner's scripts use, most used first (generated) |
| `docs/glossary.json` | the same, as data (generated) |
| `tools/glossary_census.py` | makes the two above: `python3 tools/glossary_census.py [paths...]` |
| `CLAUDE.md` | working notes for Claude Code |

## Licence

GPL-3.0 (see `LICENSE`), because the xTalk work here is built on the GPL-licensed LiveCode Community 9 engine. Copyright (c) 2026 xAction.

The Python files (`.py`) and other material that is not xTalk are also offered under the MIT licence, Copyright (c) 2026 xAction: you may use them under either licence.
