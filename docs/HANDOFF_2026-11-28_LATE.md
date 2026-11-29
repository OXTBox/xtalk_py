# Handoff 28 Nov, late night: START HERE

Before this: HANDOFF_2026-11-28_NIGHT.md (x1-09 glows merged). This session worked the Priority Tube from the top:
ranks 1, 2, 3 and 4 (x1-17, x1-18, v1-01, x1-16 batch 6). Nothing merged, nothing pushed.

## Checked out right now
- xtalk_py: branch `reserved-words` (built on `const-names`; this file is on main too). Bridge: branch `raylib-examples-6`.
- LIB_SYSTEM, LIB_VectorMap: main. Everything else as the NIGHT handoff left it (main).

## Branches waiting for your look (each one can be merged on its own)

| Repo | Branch | What |
|---|---|---|
| xtalk_py | `const-names` | x1-17: the parser refuses constant names as variables (pI, cr, left, eof...), like LiveCode; `newline` is a plain variable in LiveCode (Python had it as a constant: fixed); a refused handler is reported as "will not compile" (run_example_xt, xtpy errors). x1-18: export_check PASS again (both exports were stale; exports also read the host script from the bridge folder since x1-12: fixed). Full test list passes, games survey 59/61 (same two), all 132 examples run clean. |
| xtalk_py | `reserved-words` | x1-19 (on top of const-names: merge that first, or both): the parser refuses every LiveCode word where LiveCode 9.6.3 does, measured from the Dictionary's api.sqlite + the engine token table (see the x1-19 section below). |
| xt3D_Raylib_Livecode_Bridge | `raylib-examples-6` | x1-16 batch 6: raygui's controls drawn in xTalk (`examples_xt/_parts/_gui.xtinc`) + 13 raylib examples that needed only raygui: **132 of 227 built**. |
| LIB_VectorMap (new repo) | main | v1-01: `PLAN.md`, ANSWERED by you 28 Nov late ("Your answers"): one session = one prefab city first, Vibecode3D neon, own app in LIB_DEV; distance from the centre decides the Tube order (3D web round the MCP). Next: step 1. |

LIB_SYSTEM main: ISSUES 0031 and 0032 fixed (on const-names), 0029 extended (`tO` = the word `to`), STATUS.

## Try these (Windows, LiveCode with raylib-xtalk, after the merge or from the branch)

`examples_xt/shapes/shapes_pie_chart.livecodescript`, `shapes_outlines_testbed`, `models_animation_timing`,
`core_clipboard_text`. Or from WSL, shown: `xtalk_py/tools/run_example_xt.py shapes_pie_chart --play`.
In the Python engine all 13 ran hidden with mouse clicks and drags; not yet in LiveCode's xt3d window.

## What is left of the 227 raylib examples (all need you)

- New bridge calls (your OK, your rebuild + repackage). Recounted after batch 6, in this order: a shader.locs setter
  unlocks 6 rows, + FontInfo 12, + SetShaderValueV 14, + every rlgl call 33, + LoadFontEx/codepoints 39, + image
  pixels 46, + mesh arrays 51, + dropped files 56 (PLAN_OUR_EXAMPLES.md, "Which missing calls unlock the most").
  227 = 51 bridge only + 92 with plain xTalk (all built but the hardware ones) + 84 waiting for calls.
- Your hardware or a shown window: gamepad, touch, high-DPI, monitors, window flags, keyboard testbed, clipboard
  image, gestures; custom frame control needs a differently built DLL.

## Still open from before

- The stale bench copy (Windows PID 8276, "xt3d bench server", since 06:58 28 Nov) holds port 8768: please close
  it, or say I may end it.
- Next in the tube after x1-16: s1-01 (pause + options screens in every game).

## Added after your answers (28 Nov late)
- New Tube bubble x1-19: scrape the LiveCode Dictionary stacks for every reserved word, so the Python parser
  refuses exactly what LiveCode refuses (closes ISSUES 0029). DONE later the same night (your pointer: api.sqlite): see the x1-19 section below.

## x1-19 done (28 Nov, later): branch `reserved-words` in xtalk_py (built on `const-names`)
- The Dictionary is `Documentation/html_viewer/resources/data/api/api.sqlite` (your pointer). Each entry is a LiveCode
  array with every byte shifted by its first byte: `tools/lc_dictionary_decode.py` reads all 3943 (9.6.3) and 3349
  (OXT-Beyond). Decoded copies stay local in `data/lc_dictionary/decoded/` (not in git).
- Plus the engine's token table from GitHub (livecode/livecode tag 9.6.3, `engine/src/lextable.cpp`): 294 words the
  Dictionary does not list. 3719 words in all, each compiled at 13 places on the 9.6.3 server and on OXT-Beyond
  (`tools/lc_reserved_words.py`, about 2 s; 17 places after a second pass): 1269 refused as a local/global/parameter, 49 as a repeat variable,
  466 as a put/add target (490 as `w[1]`, 469 under a chunk: 17 places in all). The engines agree except 3 OXT-only refusals (Seth notes 8).
- The parser now refuses exactly where 9.6.3 does (generated `xtalk/reserved_names.py`; test_measured sweeps the
  whole table). Found on the way: `put 1 before of item 2 of L` compiles in LiveCode (stray `of` skipped; fixed).
- Checks: full test list passes, export_check PASS, corpus 1129/1132 (same), 132/132 examples, games survey 59/61
  (same two). New refusals across all 1369 .livecodescript files: LCHarvest2 `tExt` and Spark's Bat Duel `sBs`, both
  files already fail in LiveCode for other reasons.
- Merge: const-names first (or both together), then reserved-words.

## Your answers before sleep (28 Nov, night)
- `data/lc_dictionary/lextable_words.txt` (from the GPL engine source) may go to GitHub: your word.
- Your 4 screenshots are on the public page: LIB_PUBLIC branch `screenshots-28nov` (new row "Tools made this month";
  not pushed). The Comfy Games picture shows folder paths in its bottom line.
- Old bench PID 8276 was already gone; port 8768 is free.

## START TOMORROW HERE
1. Look at and merge what waits (each its own branch): xtalk_py `const-names` then `reserved-words`; bridge
   `raylib-examples-6`; LIB_PUBLIC `screenshots-28nov`. Then push.
2. Tube top after that: s1-01 (pause + options screens in every game, LIB_SCREENS/PLAN.md, steps 1-7).

## Done 29 Nov (step 1)
- Merged + pushed on your word: xtalk_py `const-names` + `reserved-words` (main; full test list passes after the merge),
  bridge `raylib-examples-6` (raylib-xtalk master), LIB_PUBLIC `screenshots-28nov` (main).
- Comfy Games picture: bottom line with the folder paths cropped off (960x562) before it went public; the uncropped
  copy never left this machine. Your uncommitted launcher change in LIB_PUBLIC was left as it was.
- Next: step 2, s1-01.
