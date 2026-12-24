# xtalk_py

Run xTalk scripts, the language family of HyperCard, in Python: our games and stacks play in a Python window from the same script files (0.9, early access, for developers).

<!-- PICTURE SLOT: the same game side by side: in the Game Player and in the Python window -->

**You need:** Python 3. The language alone needs nothing more. For the window: the packages in `requirements.txt`, and the repos you want to play from in a folder called `projects` in your home folder, beside this one: [raylib-xtalk](https://github.com/OXTBox/raylib-xtalk) (saved as `xt3D_Raylib_Livecode_Bridge`), and for games LIB_GAMES and LIB_DEV.

**Start it:**
1. In a terminal (Linux, or WSL on Windows):
   ```
   mkdir -p ~/projects && cd ~/projects
   git clone https://github.com/OXTBox/xtalk_py
   git clone https://github.com/OXTBox/raylib-xtalk xt3D_Raylib_Livecode_Bridge
   cd xtalk_py
   ```
2. Try the language: `python3 -c "from xtalk import Interp; print(Interp().run('return 6 * 7'))"` prints `42`.
3. Open a window (on Ubuntu, first `sudo apt install python3-venv`): `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`, then `tools/play_example_xt.sh core_basic_window`. Esc ends it.

**Ask or report:** [Issues](https://github.com/OXTBox/xtalk_py/issues) for bugs, [Discussions](https://github.com/orgs/OXTBox/discussions) for questions.

---

## More about this project

Carrying LiveCode forward: a Python runtime for xTalk (LiveCode Script) and harvested
LiveCode stacks, drawn with raylib + Dear ImGui. Working name.

Status: early, but it runs: the Vibecode3D games, the raylib examples and several of our own apps play in its window
(`docs/GAMES_SURVEY.md` has the games one by one). Needs Python 3 and the packages in `requirements.txt`.

## Our own apps in the Python window

**Status, 23 December 2026: looked over once, not ready to ship.** They open and their main buttons work; not every game and button
has been tried by a person, and known faults are open (BitEditor is slow, there is no color picker, the glow panel does nothing).

`tools/open_app.sh NAME` opens one, made from today's stack: `library` (Vibecode3D Library), `menu_maker` (Menu Screen Maker),
`project_map`, `priority_tube`, `comfy_games`, `bit_editor`, `energy_editor`, `face_studio`. `tests/test_own_apps.py` opens all eight hidden, presses their
main buttons and compares every control with the real xTalk engine after each step (24 Dec 2026: the same but for the differences listed, with
their reasons, in `tools/own_apps_check.py`).

What is missing or different there:
- **Saving a stack.** Python can not write a stack file, so `save stack` leaves the file as it is and says "can't open stack file" in
  `the result`. What the apps keep as text (menus, maps, ratings, the Tube's order) is saved as always.
- **Speed:** BitEditor needs about 2 seconds to open and 0.6 for a click on its map (the xTalk engines: well under a second to open). Until
  24 Dec it was 4 and 2.8: arrays a handler only reads are no longer copied (`xtalk/borrow.py`).
- **Face Studio:** every line drawn is the same as in the xTalk engine, but the mesh look takes about 0.35 seconds to redraw (engine: 0.09), so
  the face follows a dragged slider in steps.
- **Energy Editor:** Help > AI port says it can not start (no network ports in the Python window), and there is no color picker. It runs at about
  20 to 45 frames a second, by the power, and the duel (SPELL SPLAT) at about 20.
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
