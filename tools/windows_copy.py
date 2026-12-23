#!/usr/bin/env python3
"""windows_copy.py - the raylib examples with the Python engine as a folder of their own, run by Windows' own Python (no Linux window).

    python3 -I tools/windows_copy.py [V:/APPS/Raylib_Examples_Python_Windows]      (again = brought up to date)

Why: a Linux window under Windows does not hide the pointer (ISSUES 0090) or hold the mouse well (0089). The folder must be new, or made by
this tool (it has windows_copy.txt in it). raylib and numpy (the versions in requirements.txt) go into its own packages/, not into Windows.
"Play raylib examples.cmd" plays the sessions; the owner's words go to LIB_LLMIN/xtalk_py/EXAMPLES_PLAYED.tsv as before."""
import glob, os, re, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(os.path.dirname(ROOT), 'xt3D_Raylib_Livecode_Bridge', 'examples_xt')


def main(a):
    win = (a or ['V:/APPS/Raylib_Examples_Python_Windows'])[0].replace('\\', '/').rstrip('/')
    out = '/mnt/%s/%s' % (win[0].lower(), win[3:])
    mark = os.path.join(out, 'windows_copy.txt')
    if os.path.exists(out) and not os.path.exists(mark):
        sys.exit('%s is there already and was not made by this tool: nothing done' % win)
    os.makedirs(os.path.join(out, 'tools'), exist_ok=True)
    open(mark, 'w').write('made by xtalk_py/tools/windows_copy.py, %s\n' % time.strftime('%Y-%m-%d %H:%M'))
    skip = shutil.ignore_patterns('__pycache__')
    shutil.copytree(os.path.join(ROOT, 'xtalk'), os.path.join(out, 'xtalk'), dirs_exist_ok=True, ignore=skip)
    for f in ('run_example_xt.py', 'example_session.py', 'review_examples.py', 'fake_mouse.py'):
        shutil.copy(os.path.join(ROOT, 'tools', f), os.path.join(out, 'tools'))
    os.makedirs(os.path.join(out, 'data'), exist_ok=True)
    shutil.copy(os.path.join(ROOT, 'data', 'examples_looked_at.txt'), os.path.join(out, 'data'))
    shutil.copy(os.path.join(ROOT, 'LICENSE'), out)
    distro = os.environ.get('WSL_DISTRO_NAME', 'Ubuntu')
    open(os.path.join(out, 'home.txt'), 'w').write('\\\\wsl$\\' + distro + os.path.dirname(ROOT).replace('/', '\\'))
    raylib = os.path.join(os.path.dirname(ROOT), 'LIB_BIN', 'raylib', '6.5-dev-master', 'examples')
    for cat in ('core', 'shapes', 'textures', 'text', 'models', 'shaders', 'audio', 'others'):
        to = os.path.join(out, 'examples_xt', cat)
        os.makedirs(to, exist_ok=True)
        for f in glob.glob(os.path.join(SRC, cat, '*.livecodescript')):
            shutil.copy(f, to)
        for a_, b_ in ((os.path.join(SRC, cat, 'resources'), os.path.join(to, 'resources')),
                       (os.path.join(raylib, cat, 'resources'), os.path.join(out, 'examples_xt', 'raylib_examples', cat, 'resources'))):
            if os.path.isdir(a_):       # raylib's own pictures and models are for this PC only (CC-BY-NC): never publish the folder
                shutil.copytree(a_, b_, dirs_exist_ok=True)
        for f in glob.glob(os.path.join(raylib, cat, '*.png')):
            shutil.copy(f, os.path.join(out, 'examples_xt', 'raylib_examples', cat))
    open(os.path.join(out, 'Play raylib examples.cmd'), 'w', newline='\r\n').write(
        '@echo off\nrem The 227 raylib examples by Windows Python, about 20 a session: "Play raylib examples.cmd" [SESSION]\n'
        'cd /d "%~dp0"\npython -X utf8 tools\\example_session.py %*\npause\n')
    want = re.findall(r'^(?:raylib|numpy)==[\d.]+', open(os.path.join(ROOT, 'requirements.txt')).read(), re.M)      # numpy: review_examples.py
    if not os.path.isdir(os.path.join(out, 'packages', 'numpy')):
        r = subprocess.run(['cmd.exe', '/c', 'python', '-m', 'pip', 'install', '--only-binary', ':all:', '--upgrade', '--target',
                            win.replace('/', '\\') + '\\packages'] + want, cwd='/mnt/c', stdin=subprocess.DEVNULL)
        if r.returncode:
            sys.exit('raylib did not go in')
    print('ready:', win)


main(sys.argv[1:])
