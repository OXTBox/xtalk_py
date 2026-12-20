#!/bin/sh
# Play a game in the Python window with the real Game Player: its menus, pause screen and GAMES list (s1-19).
#   ~/projects/xtalk_py/tools/play_xt.sh GameList          (or SquadBuggy, DotMaze, ...)
# What it prints goes to xtalk_py/run_files/play_xt.log. XTALK_GPU=0 in front draws on the CPU.
cd "$(dirname "$0")/.." || exit 1
mkdir -p run_files
. tools/gpu.sh
if ! .venv/bin/python -I tools/play_xt.py "${1:-GameList}" > run_files/play_xt.log 2>&1; then
  echo "play_xt: it stopped with an error. Last lines of run_files/play_xt.log:"
  grep -v -E "libEGL|MESA|GLFW" run_files/play_xt.log | tail -5
fi
