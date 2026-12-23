"""Run one of our xTalk raylib examples (xt3D_Raylib_Livecode_Bridge/examples_xt, x1-16) in the Python runtime,
hidden: the example's own raylib window never shows. Pictures of chosen frames are saved, script errors listed.

    .venv/bin/python -I tools/run_example_xt.py EXAMPLE [--frames N] [--snap 30,90] [--out DIR]
                                                [--keys 'right:10-40,space:50'] [--mouse 'x,y:F' ...]

EXAMPLE: a path to a .livecodescript, or a name (core_basic_window) found under examples_xt/.
--keys:  KEY:FROM-TO held down from frame FROM to frame TO (or KEY:F for one frame); KEY is a raylib key
         number or a name (space, right, left, up, down, enter, a..z, 0..9).
--mouse: X,Y:F the mouse moves to X,Y at frame F; X,Y:F:left (or F-T:left, :right) holds that button
         from frame F (to frame T).
--type:  TEXT:FRAME typed at that frame, read one character a call by GetCharPressed (no commas in TEXT).
--drop:  PATH:FRAME a file dropped on the window at that frame (IsFileDropped true until LoadDroppedFiles reads it);
         give --drop again for more; the same FRAME twice = several files in one drop. A Windows path C:/... works.
--all:   every example under examples_xt, one line each (frames, errors) and a picture at the last frame.
--browser: the Examples browser itself in the Python engine, a window at 200,32 (tools/open_stack.py; its hidden
         --snap mode is sandboxed and cannot read the plan beside the stack: it shows 0 of 0).
--play:  the example SHOWN at 200,32 with real keys and mouse, until Esc or the close box (tools/play_example_xt.sh;
         the Examples browser's "Run in Python" button starts that from Windows).

Engine 2 (xt3d) on Python raylib 6.2 (the bridge is raylib 6.2 too). This is the second engine the tube asks for
("both engines"): the same xTalk file that runs in LiveCode with the xt3d extension runs here unchanged.
Everything the script writes stays in run_files/examples_xt/<name>/.
"""
import argparse, glob, json, os, shutil, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools'), os.path.join(ROOT, 'packages')]     # packages: tools/windows_copy.py
BRIDGE = os.path.expanduser('~/projects/xt3D_Raylib_Livecode_Bridge')
EXAMPLES = os.path.join(BRIDGE, 'examples_xt')
if os.path.isdir(os.path.join(ROOT, 'examples_xt')):      # a copy on its own (tools/windows_copy.py): its examples are inside it
    EXAMPLES = os.path.join(ROOT, 'examples_xt')
OUT = os.path.join(ROOT, 'run_files', 'examples_xt')
KEYNAMES = {'space': 32, 'enter': 257, 'escape': 256, 'right': 262, 'left': 263, 'down': 264, 'up': 265,
            'tab': 258, 'backspace': 259, 'shift': 340, 'control': 341}


def keynum(k):
    k = k.strip().lower()
    if k in KEYNAMES:
        return KEYNAMES[k]
    if len(k) == 1:
        return ord(k.upper())
    return int(k)


def find(name):
    if os.path.isfile(name):
        return os.path.abspath(name)
    hits = glob.glob(os.path.join(EXAMPLES, '*', name + '.livecodescript'))
    if not hits:
        raise SystemExit('no example called %s under %s' % (name, EXAMPLES))
    return hits[0]


def make_harvest(src, folder):
    """the example (a script-only stack) as a one-card harvest the runtime opens"""
    name = os.path.splitext(os.path.basename(src))[0]
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    os.makedirs(os.path.join(folder, 'scripts'))
    os.makedirs(os.path.join(folder, 'files'))
    text = open(src, encoding='utf-8').read()
    lines = text.split('\n')
    if lines and lines[0].lower().startswith('script '):   # the script-only stack's first line is not script
        lines = lines[1:]
    open(os.path.join(folder, 'scripts', 'stack.livecodescript'), 'w', encoding='utf-8').write('\n'.join(lines))
    stack = {'type': 'stack', 'name': name, 'id': 1001, 'role': 'main', 'rect': [200, 32, 700, 92],
             'size': [500, 60], 'effective': {'textFont': 'Segoe UI', 'textSize': 12},
             'script': {'file': 'scripts/stack.livecodescript'},
             'cards': [{'type': 'card', 'name': '', 'id': 1002, 'number': 1, 'controls': []}]}
    json.dump(stack, open(os.path.join(folder, 'stack_main.json'), 'w'), indent=1)
    json.dump({'format': 'livecode-harvest', 'formatVersion': 2, 'mainStack': name,
               'note': 'made by tools/run_example_xt.py from %s' % src, 'sourceFile': src,
               'stacks': [{'name': name, 'role': 'main', 'file': 'stack_main.json', 'cards': 1, 'controls': 0}],
               'typeDefaults': {}, 'errors': []}, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1)
    return name


def run(src, frames=60, snaps=(), out=None, keys=(), mouse=(), quiet=False, wheel=(), typed=(), drops=(), grab=None):
    """one example: answers a dict (frames run, errors, pictures saved, ms a frame, the window's size).
    grab: grab(frame, rl) is called at the end of every drawn frame, the frame's shapes flushed (LIB_GIF/python/gif_log.py, the GIF Log maker)"""
    from xtalk.interp import Interp
    from xtalk import interp
    from xtalk.stack import StackRuntime
    from xtalk import xt3d
    rl = xt3d.rl
    name = os.path.splitext(os.path.basename(src))[0]
    folder = out or os.path.join(OUT, name)
    make_harvest(src, folder)
    Interp.CATCH_LOG = []
    rt = StackRuntime(folder, files_dir=os.path.join(folder, 'files'))
    rt.harvest.main.filename = src.replace(os.sep, '/')             # its own place: xtExResource finds resources/ beside it (reads only)
    rt.log_clicks = []
    rt.start_programs = False
    rt.on_dialog = lambda *a, **k: ''          # the example's answer dialogs (no extension...) say nothing here
    E = interp.EXTERNALS
    real = {k: E[k] for k in ('xt3d_initwindow', 'xt3d_swapscreenbuffer', 'xt3d_clearwindowstate', 'xt3d_setwindowstate',
                              'xt3d_enddrawing', 'xt3d_iskeydown', 'xt3d_iskeypressed', 'xt3d_iskeyreleased',
                              'xt3d_iskeyup', 'xt3d_getmousex', 'xt3d_getmousey', 'xt3d_getmouseposition',
                              'xt3d_ismousebuttondown', 'xt3d_ismousebuttonpressed', 'xt3d_ismousebuttonreleased',
                              'xt3d_windowshouldclose', 'xt3d_disablecursor', 'xt3d_enablecursor', 'xt3d_getframetime', 'xt3d_gettime',
                              'xt3d_getfps', 'xt3d_getmousewheelmove') if k in E}
    state = {'frame': 0, 'down': set(), 'was': set(), 'mouse': (0, 0), 'buttons': set(), 'was_b': set(),
             'size': None, 'saved': [], 'ms': []}
    hidden = rl.FLAG_WINDOW_HIDDEN

    def init_window(*a):                       # always hidden, whatever the example asks
        r = E['xt3d_inithidden'](*a)
        state['size'] = (rl.GetScreenWidth(), rl.GetScreenHeight())
        return r

    def strip_hidden(fn):
        def f(*a):
            try:
                flags = int(float(a[0])) & ~hidden
            except (ValueError, IndexError):
                return ''
            return fn(str(flags)) if flags else ''
        return f

    def snap():
        if grab is not None and xt3d.ready():
            rl.rlDrawRenderBatchActive()
            grab(state['frame'], rl)
        if state['frame'] in snaps and xt3d.ready():
            rl.rlDrawRenderBatchActive()       # raylib holds shapes and text in a batch until the frame ends
            img = rl.LoadImageFromScreen()
            path = os.path.join(folder, '%s_f%03d.png' % (name, state['frame']))
            rl.ExportImage(img, path.encode())
            rl.UnloadImage(img)
            state['saved'].append(path)

    def end_drawing(*a):
        snap()
        return real['xt3d_enddrawing'](*a)

    def swap_buffer(*a):                       # others/rlgl_standalone shows its frames itself (no EndDrawing)
        snap()
        return real['xt3d_swapscreenbuffer'](*a)

    def key_q(kind):
        def f(*a):
            try:
                k = int(float(a[0]))
            except (ValueError, IndexError):
                return 'false'
            d, w = k in state['down'], k in state['was']
            sim = {'down': d, 'up': not d, 'pressed': d and not w, 'released': w and not d}[kind]
            # raylib's own key state too: a hidden window gets no real keys, but PlayAutomationEvent sets it
            if kind == 'up':
                return 'true' if sim and not (0 < k < 512 and rl.IsKeyDown(k)) else 'false'
            ray = 0 < k < 512 and {'down': rl.IsKeyDown, 'pressed': rl.IsKeyPressed,
                                   'released': rl.IsKeyReleased}[kind](k)
            return 'true' if sim or ray else 'false'
        return f

    def button_q(kind):
        def f(*a):
            try:
                b = int(float(a[0])) if a and a[0] != '' else 0
            except ValueError:
                b = 0
            d, w = b in state['buttons'], b in state['was_b']
            return 'true' if {'down': d, 'pressed': d and not w, 'released': w and not d}[kind] else 'false'
        return f

    E['xt3d_initwindow'] = init_window
    for k in ('xt3d_clearwindowstate', 'xt3d_setwindowstate'):
        if k in real:
            E[k] = strip_hidden(real[k])
    E['xt3d_enddrawing'] = end_drawing
    E['xt3d_swapscreenbuffer'] = swap_buffer
    E['xt3d_iskeydown'], E['xt3d_iskeyup'] = key_q('down'), key_q('up')
    E['xt3d_iskeypressed'], E['xt3d_iskeyreleased'] = key_q('pressed'), key_q('released')
    E['xt3d_getmousex'] = lambda *a: str(state['mouse'][0])
    E['xt3d_getmousey'] = lambda *a: str(state['mouse'][1])
    E['xt3d_getmouseposition'] = lambda *a: '%d,%d' % state['mouse']
    E['xt3d_getmousedelta'] = lambda *a: '%d,%d' % (state['mouse'][0] - state.get('prev', state['mouse'])[0],
                                                    state['mouse'][1] - state.get('prev', state['mouse'])[1])
    E['xt3d_ismousebuttondown'] = button_q('down')
    E['xt3d_ismousebuttonpressed'] = button_q('pressed')
    E['xt3d_ismousebuttonreleased'] = button_q('released')
    E['xt3d_windowshouldclose'] = lambda *a: 'true' if state.get('close') else 'false'
    E['xt3d_getframetime'] = lambda *a: '0.016667'   # a steady 60 frames a second, as a shown window runs:
    E['xt3d_gettime'] = lambda *a: '%.6f' % ((state['frame'] + 1) / 60.0)   # a hidden frame takes ~1 ms
    E['xt3d_getfps'] = lambda *a: '60'

    def draw_fps(*a):                                # and DrawFPS draws that (ISSUES 0045): raylib's own counts this machine's speed
        import raylib
        x, y = (int(float(v)) if str(v).strip() else 0 for v in (list(a) + [0, 0])[:2])
        raylib.rl.DrawText(b'60 FPS', x, y, 20, (0, 158, 47, 255))     # LIME, as raylib at 30 and above
        return ''
    E['xt3d_drawfps'] = draw_fps
    turns = dict((f, n) for n, f in wheel)     # frame -> wheel steps that frame
    E['xt3d_getmousewheelmove'] = lambda *a: '%g' % turns.get(state['frame'], 0)
    queue = []                                 # GetCharPressed: the characters typed this frame, one a call

    def char_pressed(*a):
        if typed and not state.get('queued') == state['frame']:
            state['queued'] = state['frame']
            queue[:] = [ord(c) for text, f in typed if f == state['frame'] for c in text]
        return str(queue.pop(0)) if queue else '0'
    E['xt3d_getcharpressed'] = char_pressed
    pending = []                               # dropped files waiting for LoadDroppedFiles

    def file_dropped(*a):
        pending.extend(d for d in drops if d[1] == state['frame'] and d not in pending)
        return 'true' if pending else 'false'

    def dropped_files(*a):
        file_dropped()
        out = '\n'.join(p for p, f in pending)
        drops[:] = [d for d in drops if d not in pending]
        pending[:] = []
        return out
    drops = list(drops)
    E['xt3d_isfiledropped'] = file_dropped
    E['xt3d_loaddroppedfiles'] = dropped_files
    E['xt3d_disablecursor'] = E['xt3d_enablecursor'] = lambda *a: ''   # no pointer grab in a hidden check: a
    # grabbed pointer in a hidden window gives raylib's own camera (UpdateCamera) a wild mouse movement
    real_audio = E['xt3d_initaudiodevice']

    def silent_audio(*a):                      # a hidden check makes no sound: the device opens (sounds load,
        r = real_audio(*a)                     # play and time as usual) at master volume 0
        rl.SetMasterVolume(0.0)
        return r
    E['xt3d_initaudiodevice'] = silent_audio
    E['xt3d_setmastervolume'] = lambda *a: ''
    try:
        t0 = time.perf_counter()
        state['frame'] = -1                    # openStack draws a first frame before the loop: not frame 0
        rt.open()
        for f in range(frames):
            state['frame'] = f
            state['was'], state['was_b'] = set(state['down']), set(state['buttons'])
            state['down'] = {k for k, a, b in keys if a <= f <= b}
            state['buttons'] = set()
            state['prev'] = state['mouse']     # GetMouseDelta = this frame's move
            for x, y, at, upto, btn in mouse:
                if at <= f:
                    state['mouse'] = (x, y)
                if at <= f <= upto and btn is not None:
                    state['buttons'].add(btn)
            t = time.perf_counter()
            rt.tick(16)
            state['ms'].append((time.perf_counter() - t) * 1000)
            if not xt3d.ready() and f > 0:
                break
        state['frame'] += 1
        state['close'] = True                  # the close box: the example's own stop runs (xtExFree...)
        rt.tick(16)
        if xt3d.ready():
            rt.send_text(rt.harvest.main, 'xtExStop')
        total = time.perf_counter() - t0
    finally:
        E.update(real)
        if rl.IsWindowReady():
            rl.CloseWindow()
    ms = sorted(state['ms'])
    # a handler LiveCode would not compile (the parser lists it, the handler is left out): reported first
    load = [('script', obj, err) for obj, err in getattr(rt, 'load_errors', [])]
    res = {'name': name, 'frames': state['frame'] + 1, 'errors': load + list(rt.errors),
           'caught': list(Interp.CATCH_LOG), 'saved': state['saved'], 'size': state['size'],
           'all_ms': state['ms'], 'ms_median': ms[len(ms) // 2] if ms else 0, 'seconds': total}
    if not quiet:
        print('%s: %d frames, window %s, %.1f ms a frame (median), %d script errors' % (
            name, res['frames'], 'x'.join(map(str, res['size'] or ('none',))), res['ms_median'], len(res['errors'])))
        for e in res['errors'][:10]:
            print('  script error:', *e)
        for c in res['caught'][:5]:
            print('  caught by a try:', str(c)[:300])
        for p in res['saved']:
            print('  saved', p)
    return res


def play(src):
    """the example in a shown raylib window at 200,32, real keys and mouse, until it ends (Esc / close box).
    Its writes (the painting's PNG...) go to run_files/examples_xt/<name>/files, never beside the example."""
    from xtalk.interp import Interp
    from xtalk import interp
    from xtalk.stack import StackRuntime
    from xtalk import xt3d
    rl = xt3d.rl
    name = os.path.splitext(os.path.basename(src))[0]
    folder = os.path.join(OUT, name + '_play')
    make_harvest(src, folder)
    Interp.CATCH_LOG = []
    rt = StackRuntime(folder, files_dir=os.path.join(folder, 'files'))
    rt.harvest.main.filename = src.replace(os.sep, '/')             # resources/ beside the example
    rt.log_clicks = []
    rt.start_programs = False
    rt.on_dialog = lambda *a, **k: ''
    E = interp.EXTERNALS
    real_init = E['xt3d_initwindow']

    test = int(os.environ.get('XTALK_PLAY_TEST', '0') or 0)   # N: a hidden check of this mode, ends at frame N

    def init_window(*a):                       # shown, placed where the owner's windows open
        r = (E['xt3d_inithidden'] if test else real_init)(*a)
        if rl.IsWindowReady():
            rl.SetWindowPosition(200, 32)
        return r
    keep, look, hand = dict(E), {}, None
    E['xt3d_initwindow'] = init_window
    if test:                                   # the hidden check of this mode is silent too, and stays hidden:
        hidden = rl.FLAG_WINDOW_HIDDEN         # every example clears that flag (128) right after InitWindow

        def strip_hidden(fn):
            def f(*a):
                try:
                    flags = int(float(a[0])) & ~hidden
                except (ValueError, IndexError):
                    return ''
                return fn(str(flags)) if flags else ''
            return f
        for k in ('xt3d_clearwindowstate', 'xt3d_setwindowstate'):
            if k in E:
                E[k] = strip_hidden(E[k])
        for k in ('xt3d_maximizewindow', 'xt3d_minimizewindow', 'xt3d_restorewindow', 'xt3d_togglefullscreen',
                  'xt3d_toggleborderlesswindowed', 'xt3d_setwindowfocused'):
            if k in E:                         # these would show the window
                E[k] = lambda *a: ''
        # a fake hand moves the mouse in the hidden window (never the real pointer), 6,3 pixels a frame, and what the
        # example gets of it is watched: the biggest movement it reads, the biggest turn UpdateCamera makes (ISSUES 0089)
        import math
        from xtalk.xt3d import mouse as held
        held.warp = lambda *a: None            # the real pointer stays where it is
        look.update(delta=0.0, turn=0.0, hold=0)
        real_delta, real_camera, real_hold, get = (E['xt3d_getmousedelta'], E['xt3d_updatecamera'], E['xt3d_disablecursor'],
                                                   E['xt3d_cameraget'])

        def delta(*a):
            v = real_delta(*a)
            look['delta'] = max([look['delta']] + [abs(float(x)) for x in v.split(',') if x])
            return v

        def aim(cam):
            v = [float(x) for x in get(cam).split(',')[:6]]
            d = [v[k + 3] - v[k] for k in range(3)]
            n = math.sqrt(sum(x * x for x in d)) or 1
            return [x / n for x in d]

        def camera(*a):
            if str(a[1]).strip() == '2':       # CAMERA_ORBITAL goes round by itself, by the clock: no mouse in it
                return real_camera(*a)
            b = aim(a[0])
            v = real_camera(*a)
            look['turn'] = max(look['turn'], math.degrees(math.acos(max(-1, min(1, sum(x * y for x, y in zip(b, aim(a[0]))))))))
            return v

        def hold(*a):
            look['hold'] += 1
            return real_hold(*a)
        E['xt3d_getmousedelta'], E['xt3d_updatecamera'], E['xt3d_disablecursor'] = delta, camera, hold
        real_audio = E['xt3d_initaudiodevice']

        def silent_audio(*a):
            r = real_audio(*a)
            rl.SetMasterVolume(0.0)
            return r
        E['xt3d_initaudiodevice'] = silent_audio
        E['xt3d_setmastervolume'] = lambda *a: ''
    started, frames, t0, ms = False, 0, time.perf_counter(), []
    try:
        rt.open()
        while True:
            t = time.perf_counter()
            if xt3d.ready():
                started = True
            elif started or frames > 120:      # the example closed its window (or never opened one)
                break
            if test and started:
                if hand is None:
                    from fake_mouse import Hand
                    hand = Hand(rl, xt3d.ffi)
                hand.at(200 + 6 * (frames % 60), 100 + 3 * (frames % 60))
            rt.tick(16)
            ms.append((time.perf_counter() - t) * 1000)
            frames += 1
            if test and frames == test:            # as if the close box was clicked
                rt.send_text(rt.harvest.main, 'xtExStop')
            if rt.errors:
                break
            time.sleep(max(0.0, 0.016 - (time.perf_counter() - t)))
    finally:
        E.clear()
        E.update(keep)
        E['xt3d_initwindow'] = real_init
        if rl.IsWindowReady():
            rl.CloseWindow()
    dt = time.perf_counter() - t0
    print('%s: %d frames in %.0f s (%.0f a second), %d script errors' % (name, frames, dt, frames / dt if dt else 0,
                                                                          len(rt.errors)))
    ms.sort()
    if ms:
        print('  a frame: %.1f ms (median), %.1f ms (slowest tenth from)' % (ms[len(ms) // 2], ms[len(ms) * 9 // 10]))
    if look:
        print('  mouse: held %(hold)d times, biggest movement read %(delta).0f, biggest turn %(turn).1f degrees' % look)
    for e in rt.errors[:10]:
        print('  script error:', *e)
    for c in list(Interp.CATCH_LOG)[:5]:
        print('  caught by a try:', str(c)[:300])
    return 1 if rt.errors else 0


def parse_keys(text):
    out = []
    for part in (text or '').split(','):
        if ':' not in part:
            continue
        k, span = part.split(':', 1)
        a, _, b = span.partition('-')
        out.append((keynum(k), int(a), int(b or a)))
    return out


def parse_mouse(items):
    out = []
    for m in items or ():
        bits = m.split(':')
        x, y = (int(v) for v in bits[0].split(','))
        btn = {'left': 0, 'right': 1, 'middle': 2}.get(bits[2]) if len(bits) > 2 else None
        a, _, b = bits[1].partition('-')
        out.append((x, y, int(a), int(b or a), btn))
    return out


def browser(rest):
    """the Examples browser (examples_xt/ExamplesBrowser.livecodescript) in the Python engine, through
    tools/open_stack.py: a window at 200,32, or hidden with --snap OUT.png [--click ...]"""
    import subprocess
    src = os.path.join(EXAMPLES, 'ExamplesBrowser.livecodescript')
    folder = os.path.join(OUT, 'ExamplesBrowser')
    make_harvest(src, folder)
    return subprocess.call([sys.executable, '-I', os.path.join(ROOT, 'tools', 'open_stack.py'), folder] + rest)


def main(argv):
    if argv and argv[0] == '--browser':
        return browser(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('example', nargs='?')
    ap.add_argument('--frames', type=int, default=60)
    ap.add_argument('--snap', default='')
    ap.add_argument('--out')
    ap.add_argument('--keys', default='')
    ap.add_argument('--mouse', action='append')
    ap.add_argument('--type', default='', help="TEXT:FRAME,... characters typed that frame (GetCharPressed)")
    ap.add_argument('--drop', action='append', default=[], help="PATH:FRAME a file dropped at that frame")
    ap.add_argument('--wheel', default='', help="STEPS:FRAME,... e.g. '-3:10,2:20' (the mouse wheel that frame)")
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--play', action='store_true', help='a shown window with real keys and mouse (tools/play_example_xt.sh)')
    a = ap.parse_args(argv)
    if not os.environ.get('XTALK_KEEP_WAYLAND'):
        os.environ['WAYLAND_DISPLAY'] = 'no-wayland'   # X11 under WSLg: a hidden window stays hidden
    if a.all:
        bad = 0
        files = sorted(glob.glob(os.path.join(EXAMPLES, '*', '*.livecodescript')))
        for src in files:
            r = run(src, a.frames, {a.frames - 1}, quiet=True)
            bad += bool(r['errors'])
            print('%-40s %3d frames  %6.1f ms  %s  %s' % (r['name'], r['frames'], r['ms_median'],
                  'x'.join(map(str, r['size'] or ('-',))), '%d ERRORS: %s' % (len(r['errors']), r['errors'][0][2][:120])
                  if r['errors'] else 'ok'))
        print('%d of %d examples ran with no script error' % (len(files) - bad, len(files)))
        return 1 if bad else 0
    if not a.example:
        ap.error('an example name, or --all')
    if a.play:
        return play(find(a.example))
    snaps = {int(s) for s in a.snap.split(',') if s.strip()} or {a.frames - 1}
    wheel = [(float(x.split(':')[0]), int(x.split(':')[1])) for x in a.wheel.split(',') if ':' in x]
    typed = [(x.rsplit(':', 1)[0], int(x.rsplit(':', 1)[1])) for x in a.type.split(',') if ':' in x]
    r = run(find(a.example), a.frames, snaps, a.out, parse_keys(a.keys), parse_mouse(a.mouse), wheel=wheel,
            typed=typed, drops=[(d.rsplit(':', 1)[0], int(d.rsplit(':', 1)[1])) for d in a.drop])
    return 1 if r['errors'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
