#!/usr/bin/env python3
"""Fields as LiveCode 9.6.3 and OXT-Beyond have them, measured 24 Dec 2026 (BitEditor's list, ISSUES 0102):

- the scroll: a whole new text shows from its top, a chunk put keeps the scroll, never past the text's end (both engines,
  OXT-BEYOND/tests/oxt_headless.py --engine both FILE);
- the clickLoc, clickLine, clickText, clickChunk, clickField (9.6.3 on Windows with real clicks: click_words.txt sent with
  LIB_MCP/tools/lcmcp --standalone run --server). Only the lines at mouseUp are compared: a scripted click there changes the
  clickLoc after mouseDown;
- set the text of a chunk; the value of x = value(x); the hilitedText; the effective colours;
- send_stack: a message to another stack has that stack as its defaultStack; a palette made invisible stays so (ISSUES 0103).

    .venv/bin/python -I tests/test_fields.py
"""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WANT = {
    'field_scroll_1': '''800 -> 2 lines: 0 48
all again: 0
800 -> 3 lines: 0 68
all again: 0
800 -> 50 lines: 0 1008
all again: 0
800 -> 0 lines: 0 28
all again: 0
a line put: 800
lines deleted: 8
html: 0
same html: 0
same text: 0
too far: 1928 2028''',
    'field_scroll_2': '''after: 800
before: 800
after line 2: 800
into all lines: 0
short text: 0
below 0: 0
sort: 0
replace: 0
colour of a line: 800
hilitedLine: 800
taller: 128
set the text of a line: 800
hScroll: 0
empty: 0''',
    'chunk_text': '''line 1
zz|zz 1
zz|zz''',
    'value_of': 'two x|two x|two x||7|7|',
    'click_words': '''up A 16,22 | line 1 of field 1 |  |  | field 1
up A 60,38 | line 2 of field 1 | four | char 15 to 18 of field 1 | field 1
up A 190,38 | line 2 of field 1 |  |  | field 1
up A 16,70 | line 4 of field 1 |  |  | field 1
up A 60,86 | line 5 of field 1 | word | char 35 to 38 of field 1 | field 1
up A 20,105 |  |  |  | field 1
up F 16,142 | line 1 of field 2 | one two | char 1 to 7 of field 2 | field 2
up F 60,158 | line 2 of field 2 | three four five | char 9 to 23 of field 2 | field 2
up F 190,158 | line 2 of field 2 | three four five | char 9 to 23 of field 2 | field 2
up F 16,190 | line 4 of field 2 |  |  | field 2
up F 60,206 | line 5 of field 2 | last-word here. | char 30 to 44 of field 2 | field 2
300,300
card: 300,300||||''',
    'hilited_text': '|two x|||',
    'effective': '''1,2,3 9,8,7 9,8,7 9,8,7 9,8,7
9,9,9 9,9,9 9,9,9 9,9,9 9,9,9
9,9,9 9,9,9 9,9,9 9,9,9 9,9,9
12 12 12 12 12
plain plain plain plain plain
16 16 16 16 16''',
    'send_stack': '''got: stack "QA"
after send stack "QB"
got: stack "QA"
after dispatch stack "QB"
after send that sets it stack "QB"
after dispatch that sets it stack "QB"
got: stack "QA"
after send in stack "QB"
invisible palette: false 4
shown: true''',
}
good = 0
for name, want in WANT.items():
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'run_xtalk_tests.py'), '--all', '--view',
                        os.path.join(ROOT, 'tests', name + '.txt')], capture_output=True, text=True,
                       env=dict(os.environ, WAYLAND_DISPLAY='no-wayland'))
    got = [l.strip() for l in r.stdout.split('\n')[1:]]
    got = [l for l in got if l and not any(w in l for w in ('EGL', 'MESA', 'GLFW', 'RAYLIB')) and not l.startswith('down ')]
    ok = got == [l.strip() for l in want.split('\n')]
    good += ok
    if not ok:
        print('FAIL %s\n  want %s\n  got  %s' % (name, want.split('\n'), got))
print('%d of %d field tests as the engines' % (good, len(WANT)))
sys.exit(good < len(WANT))
