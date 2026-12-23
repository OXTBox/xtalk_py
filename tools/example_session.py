#!/usr/bin/env python3
"""example_session.py - tg-08: the owner plays the 227 raylib examples in the Python window, about 20 a session.

    LIB_BAT/play_python_examples.bat [N]   by Windows' own Python, from V: (tools/windows_copy.py); N = the session (without: the next one)
    tools/example_session.sh [N]        the same in a Linux window (the pointer does not hide there: ISSUES 0090)
    .venv/bin/python -I tools/example_session.py --list     writes the list (LIST below), generated from the examples' own headers
    ... N --test                        a hidden run of session N, 30 frames each, answers nothing down (a check of this tool)

It says what the example should show and its keys, opens it at 200,32, and asks afterwards. His words go to PLAYED, one line an
answer: time, session, category / name, ok or his words, how it ran. The newest line of an example counts. Stopping (q) is fine
anywhere: the same session goes on where it stopped. Each example keeps its own log: run_files/examples_played/<name>.log.
"""
import glob, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.dirname(ROOT)
EXAMPLES = os.path.join(PROJ, 'xt3D_Raylib_Livecode_Bridge', 'examples_xt')
LIST = os.path.join(PROJ, 'LIB_DEV', 'PresentationTube', 'PYTHON_EXAMPLES_SESSIONS.md')
PLAYED = os.path.join(PROJ, 'LIB_LLMIN', 'xtalk_py', 'EXAMPLES_PLAYED.tsv')
LOGS = os.path.join(ROOT, 'run_files', 'examples_played')
AGAIN = os.path.join(ROOT, 'data', 'examples_play_again.tsv')     # time <tab> example <tab> what was fixed: asked again if his answer is older
if os.path.isdir(os.path.join(ROOT, 'examples_xt')):      # the copy for Windows' own Python (tools/windows_copy.py)
    EXAMPLES = os.path.join(ROOT, 'examples_xt')
    HOME = open(os.path.join(ROOT, 'home.txt'), encoding='utf-8').read().strip()          # ~/projects as Windows sees it
    if os.path.isdir(HOME):                               # his words go to the same file, and what was fixed is read there
        PLAYED = os.path.join(HOME, 'LIB_LLMIN', 'xtalk_py', 'EXAMPLES_PLAYED.tsv')
        AGAIN = os.path.join(HOME, 'xtalk_py', 'data', 'examples_play_again.tsv')
    else:
        PLAYED = os.path.join(ROOT, 'EXAMPLES_PLAYED.tsv')
SIZE = 20
NOTES = (('IsFileDropped', 'can take a file dropped on its window; not tried yet in Python', True),
         ('IsGamepad', 'can use a gamepad; not tried yet in Python (without one it says NOT DETECTED, or use the keys)', True),
         ('ToggleFullscreen|ToggleBorderless|MaximizeWindow|MinimizeWindow|SetWindowMonitor', 'can take the whole screen or move its window', True),
         ('GetTouch|GetGesture|IsGesture', 'made for a touch screen; the mouse stands in for one finger', True),
         ('[A-Za-z]*Clipboard', 'copies or pastes; try it with another Windows program too', False),
         ('InitAudioDevice', 'makes sound', False),
         ('DisableCursor', 'holds the mouse until you press Esc', False))
SLOW = {'models_waving_cubes': 15, 'textures_screen_buffer': 22, 'text_3d_drawing': 26}     # by Windows' own Python


def read(path):
    text = open(path, encoding='utf-8').read()
    head = text.split('-- How to run')[0]
    code = '\n'.join(l for l in text.splitlines() if not l.lstrip().startswith('--'))

    def part(a, b):
        m = re.search(a + r'(.*?)(?=' + b + r')', head, re.S)
        return ' '.join(re.sub(r'^\s*--', '', l).strip() for l in m[1].splitlines()).strip() if m else ''
    name = os.path.basename(path)[:-len('.livecodescript')]
    hits = [(n, own) for word, n, own in NOTES if re.search('xt3d_(%s)' % word, code, re.I)]
    if name in SLOW:
        hits.append(('slow in Python, about %d frames a second (measured 22 Dec): not a new fault' % SLOW[name], False))
    return {'path': path, 'name': name, 'title': '%s / %s' % (os.path.basename(os.path.dirname(path)), name),
            'shows': part('-- What it shows:', '-- Keys:'), 'keys': part('-- Keys:', r'--\s+Esc or the raylib|\Z'),
            'notes': [n for n, own in hits], 'own': any(own for n, own in hits)}


def sessions():
    order = ['core', 'shapes', 'textures', 'text', 'models', 'shaders', 'audio', 'others']
    files = [f for c in order for f in sorted(glob.glob(os.path.join(EXAMPLES, c, '*.livecodescript')))]
    ex = [read(f) for f in files]
    plain, last = [e for e in ex if not e['own']], [e for e in ex if e['own']]     # the awkward ones: the last session
    return [plain[i:i + SIZE] for i in range(0, len(plain), SIZE)] + [last]


def played():
    out = {}
    if os.path.exists(PLAYED):
        for l in open(PLAYED, encoding='utf-8'):
            b = l.rstrip('\n').split('\t')
            if len(b) >= 4:
                out[b[2]] = (b[0], b[3])
    fixed = {}
    if os.path.exists(AGAIN):
        for l in open(AGAIN, encoding='utf-8'):
            b = l.rstrip('\n').split('\t')
            if len(b) == 3 and b[1] in out and out[b[1]][0] <= b[0]:
                fixed[b[1]] = (out.pop(b[1])[1], b[2])
    return out, fixed


def write_list():
    S = sessions()
    L = ['# The 227 raylib examples in the Python window: the play sessions (tg-08)', '',
         'Made by `xtalk_py/tools/example_session.py --list` from the examples\' own headers; do not edit by hand.', '',
         'Start: double-click `LIB_BAT/play_python_examples.bat` (it goes on where you stopped). It shows these lines, opens the example,',
         'and takes your word afterwards: Enter = good, or type what was wrong. Esc in the example ends it.', '',
         '%d sessions, %d examples. The last session holds the awkward ones (whole screen, gamepad, dropped files, touch).' % (len(S), sum(map(len, S)))]
    for i, s in enumerate(S, 1):
        L += ['', '## Session %d' % i, '', '| # | Example | What you should see | Keys | Note |', '|---|---|---|---|---|']
        L += ['| %d | %s | %s | %s | %s |' % ((n, e['title']) + tuple(x.replace('|', '\\|') for x in (e['shows'], e['keys'], '; '.join(e['notes']))))
              for n, e in enumerate(s, 1)]
    open(LIST, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('%d examples in %d sessions (%s) -> %s' % (sum(map(len, S)), len(S), ' '.join(str(len(s)) for s in S), LIST))
    return [e['title'] for s in S for e in s if not e['shows'] or not e['keys']]


def start(e, test):
    os.makedirs(LOGS, exist_ok=True)
    log = os.path.join(LOGS, e['name'] + ('_test' if test else '') + '.log')
    env = dict(os.environ, WAYLAND_DISPLAY='no-wayland')
    if test:
        env['XTALK_PLAY_TEST'] = '30'
    with open(log, 'w') as fh:
        code = subprocess.call([sys.executable, '-I', '-X', 'utf8', os.path.join(ROOT, 'tools', 'run_example_xt.py'), e['path'], '--play'],
                               stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, cwd=ROOT)
    text = open(log, errors='replace').read()
    m = re.search(r'(\d+) frames in \d+ s \((\d+) a second\), (\d+) script errors', text)
    ran = '%s a second, %s script errors' % (m[2], m[3]) if m else 'stopped early (code %s)' % code
    bad = [l.strip() for l in text.splitlines() if 'script error:' in l]
    return ran + (': ' + bad[0][:200] if bad else '')


def main(a):
    if '--list' in a:
        missing = write_list()
        print('no "shows" or "keys" line:', missing or 'none')
        return 1 if missing else 0
    test = '--test' in a
    S, (done, fixed) = sessions(), played()
    left = [i for i, s in enumerate(S, 1) if any(e['title'] not in done for e in s)]
    nums = [x for x in a if x.isdigit()]
    if not nums and not left:
        print('All %d examples have your word. Thank you!' % sum(map(len, S)))
        return 0
    n = int(nums[0]) if nums else left[0]
    if not 1 <= n <= len(S):
        print('Sessions are 1 to %d.' % len(S))
        return 1
    todo = [(k, e) for k, e in enumerate(S[n - 1], 1) if test or e['title'] not in done]
    if not todo:
        print('Session %d is finished. Left: %s' % (n, ' '.join(map(str, left)) or 'none'))
        return 0
    print('\nSESSION %d of %d: %d examples left in it. Esc in the example ends it. q here stops; it goes on from there next time.' % (n, len(S), len(todo)))
    bad = 0
    for k, e in todo:
        print('\n' + '-' * 78 + '\n%d of %d   %s\n\n  You should see: %s\n  Keys: %s' % (k, len(S[n - 1]), e['title'], e['shows'], e['keys']))
        if e['title'] in fixed:
            print('  AGAIN: you wrote: %s\n         Fixed: %s' % fixed[e['title']])
        for x in e['notes']:
            print('  Note: ' + x)
        again = False
        while True:
            go = '' if test or again else input('\n  Enter = open it, s = skip for now, q = stop: ').strip().lower()
            if go == 'q':
                return 0
            if go == 's':
                break
            ran = start(e, test)
            print('  It ran: ' + ran)
            if test:
                bad += ' 0 script errors' not in ran
                break
            word = input('  Enter = good, a = again, q = stop, or type what was wrong: ').strip()
            if word.lower() == 'a':
                again = True
                continue
            if word.lower() == 'q':
                return 0
            os.makedirs(os.path.dirname(PLAYED), exist_ok=True)
            with open(PLAYED, 'a', encoding='utf-8') as fh:
                fh.write('\t'.join((time.strftime('%Y-%m-%d %H:%M'), str(n), e['title'], word.replace('\t', ' ') or 'ok', ran)) + '\n')
            break
    print('\nSession %d is done.%s' % (n, ' %d with a problem' % bad if test else ' Thank you! Your words are saved.'))
    return 1 if bad else 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (KeyboardInterrupt, EOFError):
        print('\nStopped. What you answered is saved.')
