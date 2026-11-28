#!/bin/sh
# Play one of our xTalk raylib examples in the Python engine, in a shown window at 200,32 (x1-16).
#   ~/projects/xtalk_py/tools/play_example_xt.sh core_basic_window
# From Windows (the Examples browser's "Run in Python" button does this):
#   wsl.exe -d Ubuntu -e sh /home/igame3d/projects/xtalk_py/tools/play_example_xt.sh shapes_double_pendulum
# Esc or the close box ends it. What it prints goes to xtalk_py/run_files/play_example_xt.log.
# It draws on the graphics card (tools/gpu.sh); XTALK_GPU=0 in front draws on the CPU.
cd "$(dirname "$0")/.." || exit 1
mkdir -p run_files
. tools/gpu.sh
export WAYLAND_DISPLAY=no-wayland   # X11 under WSLg: the window can be placed at 200,32
if ! .venv/bin/python -I tools/run_example_xt.py "${1:-core_basic_window}" --play > run_files/play_example_xt.log 2>&1; then
  echo "play_example_xt: it stopped with an error. Last lines of run_files/play_example_xt.log:"
  grep -v -E "libEGL|MESA|GLFW" run_files/play_example_xt.log | tail -5
fi
