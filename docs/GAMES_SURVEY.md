# Games survey (26 Nov 2026)

`.venv/bin/python -I tools/games_survey.py` plays every `LIB_GAMES/Vibecode3D_Games/Vibecode3D_Play_*.livecodescript`
in Python (hidden window, test clock, the same keys and clicks for all, 600 frames, own process each; a hang reports
where it was). Full list: `run_files/games_survey.txt` (not in git). Takes about 15 minutes, 4 at a time.

| Pass | ok | errors | hang | black |
|---|---|---|---|---|
| first (main after the merges) | 50 | 8 | 3 | 0 |
| after the fixes below | 58 | 2 | 0 | 1 |

Fixed, each measured in LiveCode first (LIVECODE_FACTS 26 Nov, golden cases):
- `split` / `combine` did not exist (PhotonBall's clip loader; then its frame loop spun).
- an array used as text stopped with an error; LiveCode: empty text, and a non-empty array equals no text (5 games).
- `bitAnd` / `bitOr` / `bitXor` / `bitNot` did not exist (lib_cellmap lost 5 handlers: Amazing_Couple). Corpus +22 handlers.
- `is among the keys of` = lines.
- `stack "<path of a script file>"` loads that script-only stack (Thrmnlra's sequencer).

Open:
- ~~Script behaviors~~: done 26 Nov (branch script-behaviors), see "Behaviors" below.
- Simple_Test2 and demo set the label of btn "Next Preset", which the engine deletes on purpose: a bug in those game
  scripts (would fail in LiveCode too); not changed without the owner.
- Every game logs two caught errors from the loading screen (both in `try` on purpose): `Users.Driver` (LIB_USERS not
  loaded in the test host) and `export snapshot` (not built in Python).
- Slowest in Python: DotMaze 16 fps, MeadowMarsh 18, DeadDays 21, SquadBuggy 26 (the rest 35-60).

## The owner's own apps (26 Nov): harvested to run_files/target_harvests (lcmcp harvest), stack survey
Owner 26 Nov: Pythonize OUR apps (Vibecode3D Library, xt3d, Project Map, Priority Tube, MCP work; iGame3D XT editor =
deep test); the XTJSON harvests are test material only.
- ProjectMap, PriorityTube: stopped at open on `the stacksInUse` (empty = "unknown property"): fixed, both open with
  no errors. They draw their boards themselves (no buttons), so the survey clicks nothing: the real test is a window.
- Vibecode3D_Launcher: `$#` / `$1` did not parse (fixed). Its `send setStackScript to card 1` fails in LiveCode too
  (no handler anywhere): a launcher bug, left for the owner.
- Example harvests: all clean (TKInter-izer 14/15, the missing button is not in the stack; XtRedeemer does not load:
  not a stack harvest).

## Behaviors (26 Nov, branch script-behaviors)

`set the behavior of X to <a button | a stack | a script-only stack file>` and a harvested `behavior` now work as
LiveCode 9.6.3 does (measured first: LIVECODE_FACTS "Behaviors"): the path is the object, its behavior, the
behavior's behavior, then the object's groups / card / stack; `me` is the object; each object using a behavior has
its own script locals; `dispatch function` gives the handler's value as the result; `dispatch ... with` an array
keeps the array (before, it arrived empty: the sequencer's clip settings).

| Pass | ok | errors | hang | black |
|---|---|---|---|---|
| all 61 games with behaviors | 59 | 2 | 0 | 0 |

- Thrmnlra: no longer black. The Sequencer group runs its clips (Wait, Type, Ask clip buttons, each with its own clip
  behavior) and types "GREETINGS. WOULD YOU LIKE TO PLAY A GAME? [Y] / [N]" in vector lines; no script errors, in
  both run modes (translated and XTALK_INTERP=1). The survey's keys do not answer Y/N, so it waits there.
- The 2 errors are the known Simple_Test2 / demo game-script bug (btn "Next Preset").
- Harvest survey (tools/survey_stacks.py): the same as before, click for click. No harvest in ~/projects/XTJSON has a
  script behavior: their "behavior" keys are listBehavior / backgroundBehavior / radioBehavior flags.
- Done 27 Nov (x1-05): `it` after dispatch (handled / unhandled / passed) is set; `the long id` of a script-only
  stack loaded from a file now gives its path, as LiveCode does (LIVECODE_FACTS, 27 Nov).

## 22 Dec 2026 (tg-06): 67 games

| ok | errors | hang | black |
|---|---|---|---|
| 66 | 2 (Simple_Test2, demo: btn "Next Preset", left on the owner's word) | 0 | 0 |

(24 Dec 2026, em-01: 68 games with FireflyJar, the same two with errors. Played while other tests ran: its speeds do not count.)

(24 Dec 2026, fa-01: 68 games, the same two with errors.)

**The slow ones**, one game at a time on a quiet machine, 600 frames, frames a second:

| Game | 26 Nov (4 at a time, no glow) | processor, now | graphics card, now |
|---|---|---|---|
| MeadowMarsh | 18.4 | 17.6 | 20.4 |
| DeadDays | 20.6 | 19.8 | 25.4 |
| VectorToss | 39.0 | 23.7 | 28.2 |
| DotMaze | 16.3 | 24.8 | 33.1 |
| SquadBuggy | 26.2 | 25.9 | 32.7 |
| uDead | 39.9 | 26.9 | 33.7 |
| BlockCityHustle | - | 35.2 | 55.2 |

(his launch scripts use the graphics card: tools/gpu.sh; the survey uses the processor)
- The game rules and the scene cost the same as on 26 Nov or less; the drawing costs more, because the glow (x1-09, 28 Nov)
  is drawn now. With `gNeonOff` true uDead is at 41.0 again (VectorToss 33.2), with the lit pixels of 26 Nov.
- The Games bench's own tests (bridge tests/*_bench_headless.txt) pass in Python: three gaps in the engine fixed (a made
  stack's fileName, $NAME in arguments, focus in a stack that is not shown: LIVECODE_FACTS 22 Dec).
- The survey on many games at once: `LP_NUM_THREADS=2` in front and `--jobs 6` (about 13 minutes); speeds from it mean nothing.
- Through the Game Player (tools/play_xt.py, 720 frames): 65 of 67 too. Nine Ball (133 s) and Bank Shot Bounce (over 200 s) crawled:
  with the mouse off the table their screen-to-table solver tried every start in vain, over 1000 projections a step, in LiveCode too
  (20 ms a step there). Now the table's four corners answer (LIB_GAMES, XX.ByCorners): 0.5 ms; 17 and 15 s. The survey never saw it: it plays
  with no mouse (gNoMouse).
