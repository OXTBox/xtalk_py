#!/bin/sh
# Open one of our own apps in the Python window (tg-09), from today's stack.
#   ~/projects/xtalk_py/tools/open_app.sh library | menu_maker | project_map | priority_tube | comfy_games | bit_editor | energy_editor | face_studio
# It is the real app: the Tube and the Map write the same files as in LiveCode. What Python can not do is in ../README.md.
# What it prints goes to run_files/open_app_NAME.log; every script error at once to run_files/app_errors.log.
cd "$(dirname "$0")/.." || exit 1
mkdir -p run_files
key="$1"; [ $# -gt 0 ] && shift                    # anything after the name goes to open_stack.py (--snap FILE: a picture, hidden)
case "$key" in library|menu_maker|project_map|priority_tube|comfy_games|bit_editor|energy_editor|face_studio) ;; *) sed -n '2,3p' "$0"; exit 1;; esac
python3 -I tools/harvest_own_apps.py --check | grep -q "^$key .*up to date" || python3 -I tools/harvest_own_apps.py "$key" || exit 1
. tools/gpu.sh                      # graphics card when WSL has one; XTALK_GPU=0: CPU
[ "$key" = library ] && set -- --engine "V:/Program Files (x86)/Vibecode3D" "$@"
set -- "run_files/own_apps/$key" "$@"
if ! .venv/bin/python -I tools/open_stack.py "$@" > run_files/open_app_$key.log 2>&1; then
  echo "open_app: it stopped with an error. Last lines of run_files/open_app_$key.log:"
  grep -v -E "libEGL|MESA|GLFW" run_files/open_app_$key.log | tail -5
fi
