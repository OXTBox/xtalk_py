#!/usr/bin/env python3
"""windows_copy.py - some raylib examples with the Python engine as a folder of their own, run by Windows' own Python (no Linux window).

    python3 -I tools/windows_copy.py V:/APPS/Raylib_Examples_Python_Windows core_input_mouse [NAME...]

The folder must be new, or made by this tool (it has windows_copy.txt in it). raylib (the version in requirements.txt) goes into the folder's
own packages/, not into Windows. Each example gets a "Play <name>.cmd"; its last run is in <name>_log.txt."""
import glob, os, re, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(os.path.dirname(ROOT), 'xt3D_Raylib_Livecode_Bridge', 'examples_xt')


def main(a):
    win = a[0].replace('\\', '/').rstrip('/')
    out = '/mnt/%s/%s' % (win[0].lower(), win[3:])
    mark = os.path.join(out, 'windows_copy.txt')
    if os.path.exists(out) and not os.path.exists(mark):
        sys.exit('%s is there already and was not made by this tool: nothing done' % win)
    os.makedirs(os.path.join(out, 'tools'), exist_ok=True)
    open(mark, 'w').write('made by xtalk_py/tools/windows_copy.py, %s: %s\n' % (time.strftime('%Y-%m-%d %H:%M'), ' '.join(a[1:])))
    skip = shutil.ignore_patterns('__pycache__')
    shutil.copytree(os.path.join(ROOT, 'xtalk'), os.path.join(out, 'xtalk'), dirs_exist_ok=True, ignore=skip)
    shutil.copy(os.path.join(ROOT, 'tools', 'run_example_xt.py'), os.path.join(out, 'tools'))
    shutil.copy(os.path.join(ROOT, 'LICENSE'), out)
    for n in a[1:]:
        src = glob.glob(os.path.join(SRC, '*', n + '.livecodescript'))[0]
        to = os.path.join(out, 'examples_xt', os.path.basename(os.path.dirname(src)))
        os.makedirs(to, exist_ok=True)
        shutil.copy(src, to)
        open(os.path.join(out, 'Play %s.cmd' % n), 'w', newline='\r\n').write(
            '@echo off\ncd /d "%%~dp0"\necho %s, by Windows Python (no Linux window). Esc ends it.\n'
            'python -X utf8 -c "import sys,runpy; sys.path[:0]=[\'packages\']; sys.argv=[\'tools/run_example_xt.py\',\'%s\',\'--play\']; '
            'runpy.run_path(sys.argv[0], run_name=\'__main__\')" > %s_log.txt 2>&1\n'
            'findstr /c:"frames in" /c:"script error" /c:"Error" %s_log.txt\nif not defined XTALK_PLAY_TEST pause\n' % (n, n, n, n))
    want = re.search(r'^raylib==\S+', open(os.path.join(ROOT, 'requirements.txt')).read(), re.M)[0]
    if not os.path.isdir(os.path.join(out, 'packages', 'raylib')):
        r = subprocess.run(['cmd.exe', '/c', 'python', '-m', 'pip', 'install', '--only-binary', ':all:', '--target',
                            win.replace('/', '\\') + '\\packages', want], cwd='/mnt/c', stdin=subprocess.DEVNULL)
        if r.returncode:
            sys.exit('raylib did not go in')
    print('ready:', win)


main(sys.argv[1:])
