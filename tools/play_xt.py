#!/usr/bin/env python3
"""play_xt.py - a game in the real Game Player (LIB_DEV game_launch: GL.Open, the xTalk engine's drawing), in the Python window:
the pause screen, the option pages and the GAMES list as they are in LiveCode and OXT-Beyond (s1-19, 20 Dec 2026).

    tools/play_xt.sh GameList                     the window, to play (or: SquadBuggy, DotMaze, ... any game's name)
    .venv/bin/python -I tools/play_xt.py GameList 'frames 60' 'key down' 'snap out.png' errors      hidden: steps, as tools/xtpy

tools/xtpy GAME plays through the xt3d test bench instead (raylib's drawing). In the shown window
what a game writes (scores, options) is real, as in the Game Player; hidden, it stays in a test folder."""
import json, os, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PROJECTS = os.path.dirname(ROOT)

SCRIPT = '''on openCard
   send "XTPlay.Begin" to me in 20 milliseconds
end openCard

on XTPlay.Begin
   global gXTSaid
   start using stack "%(projects)s/LIB_DEV/livecode/game_launch.livecodescript"
   put GL.Open("%(projects)s", "%(game)s", true) into gXTSaid
   if gXTSaid is not empty then answer gXTSaid
end XTPlay.Begin
'''


def make(folder, game):
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.join(folder, 'scripts'))
    with open(os.path.join(folder, 'scripts', 's.livecodescript'), 'w', encoding='utf-8') as f:
        f.write(SCRIPT % {'projects': PROJECTS, 'game': game})
    with open(os.path.join(folder, 'stack_main.json'), 'w') as f:
        json.dump({'type': 'stack', 'name': 'XTPlay', 'id': 1001, 'role': 'main', 'rect': [0, 0, 900, 600],
                   'script': {'file': 'scripts/s.livecodescript'}, 'props': {'backgroundColor': '0,0,0'},
                   'cards': [{'type': 'card', 'name': '', 'id': 1002, 'number': 1, 'controls': []}]}, f)
    with open(os.path.join(folder, 'manifest.json'), 'w') as f:
        json.dump({'format': 'livecode-harvest', 'formatVersion': 2, 'mainStack': 'XTPlay', 'typeDefaults': {}, 'errors': [],
                   'stacks': [{'name': 'XTPlay', 'role': 'main', 'file': 'stack_main.json', 'cards': 1, 'controls': 0}]}, f)
    return folder


def main(a):
    if not a or a[0] in ('-h', '--help'):
        sys.exit(__doc__)
    folder = make(os.path.join(ROOT, 'run_files', 'play_xt', '%s_%d' % (a[0], os.getpid())), a[0])
    try:
        if len(a) == 1:
            sys.path.insert(0, os.path.join(ROOT, 'tools'))
            import open_stack
            return open_stack.main([folder])
        from xtalk.session import Session
        s = Session(folder)
        s.frames(5)
        bad = 0
        for line in a[1:]:
            ok, said = s.step(line)
            bad += not ok
            print('%s%s\n%s' % ('' if ok else '! FAILED ', line, said), flush=True)
        s.close()
        return 1 if bad else 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
