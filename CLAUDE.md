# xtalk_py: notes for Claude Code

A Python runtime for xTalk (LiveCode Script), so the owner's LiveCode 9.6.3 scripts and
stacks keep running after 9.6.3. Read `docs/ROADMAP.md` first (decisions, phases, next step).

## Who

The owner wrote the original iGame3D (2007) and is fluent in LiveCode Script. Explain
Python-side work plainly. Summarise data in words and small tables; raw JSON dumps are
not useful to him.

## Decisions already made (do not reopen without the owner)

- Interpreter first (reads xTalk text and runs it: package `xtalk/`, tests `tests/test_interp.py` against `tests/golden.json`); the translator to Python comes second, after thorough testing (owner, 21 Nov).
- Stacks run TRANSLATED since 25 Nov (owner: "translate to pure Python before running, not a slow walk over the
  code"): `xtalk/fastgen.py` is the fast mode of the translator (handler variables as Python variables, numbers as
  floats); `XTALK_INTERP=1` runs the interpreter instead. The interpreter stays the shared rule set and the
  reference the fast mode is checked against (tests run every golden case both ways).
- Native handlers (25 Nov, `xtalk/native/`): plain Python in place of xTalk handlers, tied to the xTalk they copy.
  After a change there run `python3 -I tests/test_native.py` and `tools/frame_referee.py --run` (and
  `tools/export_check.py` when exports are involved: `tools/export_py.py GAME` writes `exports/GAME`); after the engine's
  xt3d edition is generated again, `python3 -I tools/native_sigs.py` says which natives switched off.
- The translator exists (24 Nov): `xtalk/transpile.py` + `xtalk/pyrt.py`. After any change to `xtalk/`, run BOTH
  `python3 -I tests/test_interp.py` and `python3 -I tests/test_transpile.py`; after a corpus sync or a library
  change, `python3 -I tools/translate.py --libs` (the test fails on stale `generated/` files). Never edit `generated/`.
- GUI: raylib + Dear ImGui, for the editors, the stack runtime and 3D alike.
- xt3d, Vibecode3D and LIB_LLM are separate tools in their own projects. They meet
  through shared formats (harvest JSON, 0/1 sprite frames, models, raylib-named calls).

## Related projects (all under ~/projects, each its own git repository)

| Folder | What it is |
|---|---|
| `LIB_MCP` | Drives a running LiveCode: run/eval/compile, error log, MCP server. `tools/lcmcp` is the reference for differential tests (its standalone, port 8767, starts on demand: no owner action needed). |
| `xt3D_Raylib_Livecode_Bridge` | xt3d: raylib for LiveCode (LCB extension + DLL), test bench |
| `LIB_XTJSON` | stacks <-> JSON: harvester, rebuilder, diff |
| `LIB_BIT` | 1-bit grids (pure LiveCode, tested in LiveCode) |
| `LIB_TRACE` | outline tracing, grid to 3D map |
| `Vibecode3D` | the vector 3D engine (contains LIB_LLM) |

Measured LiveCode behaviour goes in `docs/LIVECODE_FACTS.md`.

## The script corpus (`corpus/`)

All the owner's LiveCode scripts in one place: knowledge base and test bench. Read
`corpus/INDEX.md` (or `corpus/index.json`) to find examples. `corpus/sources.json` is the
catalogue (descriptions are written there); `tools/corpus_sync.py` refreshes the copies
of project scripts and rebuilds the indexes. `originals/` holds scripts that live only
here (GridDraw, the Bitmap Vector Tracer). New scripts arrive in the shared inbox `~/projects/LIB_LLMIN/xtalk_py/toCorpus/` (process in
its README: Spark's draft in its `_spark/` from `tools/spark_catalogue.py`, your review,
corrected catalogue to `corpus/notes/<file>.md` with the draft as `<file>.spark.md`, entry in
`sources.json`, copy into the corpus, `tools/corpus_sync.py`, `tools/census_by_origin.py`, then
MOVE the original to `~/projects/LIB_LLMOUT/Read/xtalk_py/toCorpus/`). You may add comments to
scripts that live only in the corpus. Whole stacks arrive as XTJSON harvests in
`~/projects/LIB_LLMIN/xtalk_py/fromXJSON/`: one file per stack, every object's script under a
banner naming the object; the harvest then moves to `LIB_LLMOUT/Read/xtalk_py/fromXJSON/`. The owner's goal: reuse scripts and workarounds, and turn
repeating requirements into `LIB_<Name>` projects.

## Working rules

- The full test list (after any change to `xtalk/`; all must pass before a merge): `python3 -I tests/test_interp.py`,
  `tests/test_transpile.py`, `tests/test_stack.py`, `tests/test_native.py`; `.venv/bin/python -I tests/test_measured.py`,
  `tests/test_xt3d.py`, `tests/test_window_rules.py`, `tests/test_effects.py`, `tests/test_look.py`, `tests/test_xtpy.py`.
- To ask a stack or game something hidden (any number at once, its writes stay in run_files/xtpy/):
  `tools/xtpy GAME_OR_HARVEST 'frames 40' 'type hello' 'key left' 'eval EXPR' 'snap out.png'` (help: `tools/xtpy -h`).
- The reference for behaviour is LiveCode 9.6.3 itself, not documentation or memory.
  When unsure what LiveCode does, ask it: `~/projects/LIB_MCP/tools/lcmcp --standalone eval --server '<expr>'`,
  and record the answer in `docs/LIVECODE_FACTS.md`.
- `docs/GLOSSARY.md` and `docs/glossary.json` are generated by `tools/census_by_origin.py` (owner vs Claude/Spark split; `glossary_census.py` is the older single-set version);
  re-run it instead of editing them. Mark progress in the interpreter's own test list,
  not in the generated file.
- Never edit the owner's other projects from here without being asked.
- Python 3.14 in WSL; no system pip. Phase 2 packages live in `.venv/` (git-ignored; pip from bootstrap.pypa.io, owner OK 24 Nov): raylib + imgui-bundle + numpy (owner OK 25 Nov, for native handlers), pinned in `requirements.txt`. Core `xtalk/` and its tests stay standard-library only (`python3 -I`). Ask before adding packages.

## xTalk pitfalls already learned (from the owner's projects)

- Case-insensitive: a variable named `tExt` or `tHere` is the keyword `text` / `there`.
- A parameter named `pI` is the constant `pi`: LiveCode refuses it, and so does the Python parser since 28 Nov (ISSUES 0031, fixed).
- Any LiveCode word (object words like `sb`/`btn`, keywords like `to`, function and property names like `sin`/`name`) cannot be
  declared or used as a parameter: 1269 words, measured per place in `data/lc_dictionary/reserved_words.tsv`; the parser
  refuses the same (x1-19). After a LiveCode/OXT upgrade, re-run `tools/lc_reserved_words.py`.
- A one-line `if c then x` directly before an `else` line takes that else.
- `does not begin with` is not xTalk: `not (x begins with y)`.
- An array element is either a value or an array; putting into `a[i]["k"]` replaces `a[i]`.
- Chunks nest small-inside-big only: `word 1 to -1 of char 1 to 5 of x` is a compile error, "bad chunk order".
