# Handoff 28 Nov, night: START HERE (next: the raylib examples batch, x1-16)

Before this: HANDOFF_2026-11-28.md (the day: raylib examples, raylib-xtalk published).

## Checked out right now: main everywhere
- **MERGED 28 Nov night on his word** ("Looks great! merge"; he looked at NeonArcade): xtalk_py `effect-pixels`
  (which carried `raylib-examples-py`, the Python example runner) and LIB_SHADERS `effect-pixels`, both fast-forward
  into main. Full test list passes on xtalk_py main after the merge. Not pushed.
- xtalk_py and LIB_SHADERS stay a pair: the new shader uniforms need the new effects.py.
- Bridge (now github.com/OXTBox/raylib-xtalk): master, everything merged, published v0.1.0; BINDINGS.md pull request
  raysan5/raylib#6456 open. The local folder keeps the name xt3D_Raylib_Livecode_Bridge.
- LIB_SFX: main (raylibxtalk-id merged on his word: the cacophony demo plays on open).

## Done tonight: x1-09 step 2, the glows' pixels (DONE: seen by him, merged)
- Measured in LiveCode 9.6.3 WITH a window: the xt3d bench standalone (`tools/bench` in the bridge; it answered on
  port 8766 because 8768 is held, see below). `export snapshot from card 1 of stack ... to file ... as PNG` works
  there at the card's own size (the windowless standalone is still never to be used for snapshots).
- 29 probe cells (tests/effects_ref: LiveCode's pictures, the harvests, fxgrid.py). Findings in LIVECODE_FACTS
  "Graphic effects": filter and range draw the same; glow = gaussian sigma max(1, 0.95*(size/3+0.4)); spread grows
  the shape 1.1*size*spread-2 px (inner effects too) then blurs (1-spread)^0.75; shadow angle clockwise from the
  right; blendLevel = one layer with its effects; lineSize 0 = no border.
- Python now: mean 0.13, worst 0.44 of 255 over all 29 cells (test_effects, 91 checks). Full test list passes on
  this branch (465 / 935 / 203 / natives / 46 / 248 / 91 / 25 / 48), referee agrees, games survey 59/61.
- Found on the way: ISSUES 0034 (blendLevel was not drawn, lineSize 0 drew a border; graphics fixed; buttons,
  fields, groups, images open; a polygon with no points drew a fake diagonal: that was NeonArcade's cyan smear).

## His look: done
- NeonArcade in the Python window: "Looks great!" (tighter glows, no cyan smear). Merged.

## Open
- A stale bench copy from 06:58 this morning (Windows PID 8276, title "xt3d bench server") holds port 8768 with no
  token file: `tools/bench` cannot reach it and starts a new copy (which then answers on 8766). Ask him to close it
  (or for his OK to end it).
- x1-09 not covered: scale 1.25 compared only by eye, blendModes other than normal (none in his stacks), plan steps
  5 (the .fs files for xt3d) and 6 (the Tube's glass): outside x1-09 unless he asks.
- ISSUES 0031 (pI), 0032 (export_check), 0033 (golden slot 1), 0034 (rest): Tube bubbles x1-17, x1-18 for the first two.

## NEXT: x1-16, the next raylib examples batch
- 119 of 227 built. Left: rows that need NEW bridge calls (shader.locs setter unlocks 6, FontInfo 14): changing the
  extension (LCB/DLL) needs his OK and his rebuild + repackage (extension id now org.xtalk.raylibxtalk); rows that
  need his hardware (gamepad, touch, high-DPI, monitors, window flags, keyboard testbed, clipboard image).
- Plan and per-row status: bridge reference/raylib_examples/PLAN_OUR_EXAMPLES.md; release steps: docs/RELEASE_PREP.md.
