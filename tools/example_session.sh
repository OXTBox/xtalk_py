#!/bin/sh
# A play session of the raylib examples in the Python window (tg-08): tools/example_session.sh [session number]
# From Windows: LIB_BAT/play_python_examples.bat. Draws on the graphics card (tools/gpu.sh).
cd "$(dirname "$0")/.." || exit 1
. tools/gpu.sh
exec .venv/bin/python -I tools/example_session.py "$@"
