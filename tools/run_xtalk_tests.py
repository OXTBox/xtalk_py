#!/usr/bin/env python3
"""run_xtalk_tests.py - the xTalk test bodies of OXT-BEYOND/tests/oxt_headless.py, run in the Python runtime (s1-19).

    .venv/bin/python -I tools/run_xtalk_tests.py [--jobs 6] [--timeout 240] [--all] [--view] ~/projects/LIB_SCREENS/tests/t114_ready_screens.txt ...

The same file, the same helpers (ck), a third engine beside OXT-Beyond and LiveCode 9.6.3. One process a test, each with its
own write folder under run_files/xtests/ (writes never reach the real files), so they can run side by side.
--view: with a hidden window, so text is measured in the real fonts (without: 7 a letter).
Printed: one line a test, then its FAIL / THREW lines (--all: every line). Exit status 1 when something failed.
"""
import json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADLESS = os.path.expanduser('~/projects/OXT-BEYOND/tests')
sys.path.insert(0, ROOT)


def child(path):
    sys.path.insert(0, HEADLESS)
    from oxt_headless import build_script
    from xtalk.interp import Frame
    from xtalk.parser import parse_expr
    from xtalk.stack import StackRuntime
    name = os.path.splitext(os.path.basename(path))[0]
    work = os.path.join(ROOT, 'run_files', 'xtests', '%s_%d' % (name, os.getpid()))
    folder = os.path.join(work, 'stack')
    os.makedirs(os.path.join(folder, 'scripts'))
    try:
        open(os.path.join(folder, 'scripts', 's.livecodescript'), 'w', encoding='utf-8').write(build_script(path))
        json.dump({'type': 'stack', 'name': 'oxt_runner', 'id': 1001, 'role': 'main', 'rect': [0, 0, 400, 400],
                   'script': {'file': 'scripts/s.livecodescript'},
                   'cards': [{'type': 'card', 'name': '', 'id': 1002, 'number': 1, 'controls': []}]},
                  open(os.path.join(folder, 'stack_main.json'), 'w'))
        json.dump({'format': 'livecode-harvest', 'formatVersion': 2, 'mainStack': 'oxt_runner', 'typeDefaults': {}, 'errors': [],
                   'stacks': [{'name': 'oxt_runner', 'role': 'main', 'file': 'stack_main.json', 'cards': 1, 'controls': 0}]},
                  open(os.path.join(folder, 'manifest.json'), 'w'))
        rt = StackRuntime(folder, files_dir=os.path.join(work, 'files'))
        rt.start_programs = False
        ticks = rt.tick

        def tick(ms, budget=None):                       # `wait N with messages` takes real time, as in the engines: scripts
            end = time.monotonic() + ms / 1000           # look at the milliseconds while they wait
            ticks(ms, budget)
            time.sleep(max(0, end - time.monotonic()))
        rt.tick = tick
        if os.environ.get('XTESTS_VIEW') == '1':
            from xtalk.stack.view import View
            View(rt, hidden=True)                    # the real fonts (a hidden window)
        for o, e in rt.load_errors:
            print('FAIL will not compile: %s %s' % (o, e))
        try:
            print(rt.ctx[id(rt.harvest.main)].ev(parse_expr('RunTest()'), Frame([])))
        except Exception as e:                       # noqa: BLE001
            import traceback
            traceback.print_exc()
            print('THREW: %s: %s' % (type(e).__name__, e))
        for e in rt.errors:
            print('FAIL script error: ' + ' '.join(str(x) for x in e))
        for o, e in rt.load_errors:
            print('FAIL will not compile (end): %s %s' % (o, e))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def one(path, limit):
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--child', path], capture_output=True, text=True,
                           timeout=limit, stdin=subprocess.DEVNULL)
        out, err = p.stdout, p.stderr
        if p.returncode:
            out += '\nFAIL the process ended with %d' % p.returncode
    except subprocess.TimeoutExpired as e:
        out, err = (e.stdout or b'').decode('utf-8', 'replace') + '\nFAIL not done in %d s' % limit, ''
    return path, out, err, time.time() - t0


def main(a):
    if not a or a[0] in ('-h', '--help'):
        sys.exit(__doc__)
    if a[0] == '--child':
        return child(a[1])
    jobs, limit, every = 6, 240, '--all' in a
    a = [x for x in a if x != '--all']
    for k in ('--jobs', '--timeout'):
        if k in a:
            i = a.index(k)
            jobs, limit = (int(a[i + 1]), limit) if k == '--jobs' else (jobs, int(a[i + 1]))
            del a[i:i + 2]
    if '--view' in a:
        a.remove('--view')
        os.environ['XTESTS_VIEW'] = '1'
    bad = 0
    with ThreadPoolExecutor(jobs) as pool:
        for path, out, err, dt in pool.map(lambda p: one(p, limit), [os.path.abspath(os.path.expanduser(p)) for p in a]):
            lines = out.splitlines()
            ok = sum(x.startswith('PASS') for x in lines)
            no = [x for x in lines if x.startswith(('FAIL', 'THREW', 'COMPILE'))]
            bad += len(no) or (ok == 0)
            print('== %s: %d pass, %d fail, %.1f s' % (os.path.basename(path), ok, len(no), dt))
            for x in (lines if every else no):
                print('   ' + x)
            if any(x.startswith('THREW') for x in no) or ok == 0:
                print('   ' + '\n   '.join(err.splitlines()[-6:]))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
