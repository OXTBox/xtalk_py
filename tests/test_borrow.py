#!/usr/bin/env python3
"""Arrays that are only read are not copied when handed over (xtalk/borrow.py, ISSUES 0094): the cases of borrow_cases.txt
in OXT-Beyond's engine, in Python, and in Python with every array copied; and which parameters are on the list."""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from xtalk.borrow import borrowed                             # noqa: E402
from xtalk.parser import Parser                               # noqa: E402
CASES = os.path.join(ROOT, 'tests', 'borrow_cases.txt')
bad = 0


def run(what, argv, **env):
    global bad
    out = subprocess.run(argv, capture_output=True, text=True, env=dict(os.environ, **env)).stdout
    no = [l for l in out.split('\n') if l.strip().startswith(('FAIL', 'THREW', 'COMPILE'))]
    n = out.count('PASS')
    if no or n != 25:
        bad += 1
    print('%s: %d of 25 pass' % (what, n), *no, sep='\n   ')


run('OXT-Beyond', ['python3', '-I', os.path.join(ROOT, '..', 'OXT-BEYOND', 'tests', 'oxt_headless.py'), CASES])
py = [sys.executable, '-I', os.path.join(ROOT, 'tools', 'run_xtalk_tests.py'), '--all', CASES]
run('Python', py)
run('Python, every array copied', py, XTALK_BORROW='0')

h = Parser(open(CASES, encoding='utf-8').read().split('\n--HANDLERS--\n')[1]).script()
got = {h[n][1][3:]: v for n, v in borrowed({k: v for k, v in h.items() if k[0] != '#'}).items()}
want = {'Read': ([0], True), 'Deep': ([0, 1, 2], True), 'Part': ([0, 1], True), 'PartThenWrite': ([0], True), 'Chain': ([0], False)}
for n, v in want.items():
    if got.get(n) != v:
        bad += 1
        print('FAIL %s: %r, want %r' % (n, got.get(n), v))
for n in ('Write', 'WriteDeep', 'Same', 'OwnWhile2', 'OwnCalled2', 'OwnFar2', 'GlobalWhile2', 'Both', 'Add', 'Del', 'Do'):
    if 0 in got.get(n, ([], 0))[0]:
        bad += 1
        print('FAIL %s reads its array without a copy' % n)
print('FAIL borrow' if bad else 'test_borrow: ALL OK')
sys.exit(1 if bad else 0)
