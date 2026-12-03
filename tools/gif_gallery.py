"""gif_gallery.py - the Giant GIF Gallery (x1-21): every raylib example and every Vibecode3D game, played hidden in
the Python engine, recorded as a short GIF, with a record of how long each took to load.

    .venv/bin/python -I tools/gif_gallery.py examples [NAME ...]    the raylib examples (all 227, or just these)
    .venv/bin/python -I tools/gif_gallery.py games [NAME ...]       the games (LIB_GAMES/Vibecode3D_Games, all or these)
    .venv/bin/python -I tools/gif_gallery.py all                    both
    .venv/bin/python -I tools/gif_gallery.py page                   index.html + TIMINGS.md from what is recorded
    options: --jobs 2 --seconds 15 --fps 15 --width 480 --timeout 900 --again (record again what is done) --still
             (examples get no mouse or keys) --cpu (draw on the CPU; the default is the graphics card, tools/gpu.sh)

Everything goes to run_files/gif_gallery/ (git-ignored: raylib's example pictures are CC-BY-NC, never committed):
    examples/<category>/<name>.gif   games/<name>.gif   timings.jsonl (one line an item)   index.html   TIMINGS.md
A run can stop at any time: the next run skips what is already recorded.

How a recording is made
- Every item runs in its own process (a hang or crash costs one item). Its frames go straight into ffmpeg.exe
  (Windows; found on the PATH) through a pipe: two-pass palette, scaled to --width, one GIF.
- Game time is steady, 1/60 s a frame, whatever the machine does (examples: GetFrameTime/GetTime fixed; games:
  the bench's test clock). So the GIF plays at the speed of a shown window running at 60 frames a second, even
  when the hidden run is slower. The REAL speed of the Python engine is measured too ("ms a frame") and shown
  beside every GIF: above 16.7 ms a frame, a shown window would play slower than the GIF.
- Examples: recorded from their first frame, with a little play (mouse circling, a held click, arrows, Space,
  W) unless --still.
- Games: wait until the game really plays: its loading screen gone (gLoadingBusy not true) and the picture not
  black and moving. Then Return and Space (title screens), then the recording with the games survey's play
  (W held, arrows, Space taps, clicks in the middle).

Load times (for judging recording by hand)
- examples: start_s = process start to the first frame drawn (Python start, translating the script, loading
  its files); games: start_s = the same to xbPlayGame done, load_frames = frames until it really plays
  (load_frames / 60 = seconds in a shown window), load_s = the wall time of those frames here.
"""
import glob, json, os, shutil, subprocess, sys, time

T_PROC = time.perf_counter()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
OUT = os.path.join(ROOT, 'run_files', 'gif_gallery')
BRIDGE = os.path.expanduser('~/projects/xt3D_Raylib_Livecode_Bridge')
EXAMPLES = os.path.join(BRIDGE, 'examples_xt')
GAMES = os.path.expanduser('~/projects/LIB_GAMES/Vibecode3D_Games')
TIMINGS = os.path.join(OUT, 'timings.jsonl')
# games that ask questions before they play: (frames after it shows, text typed); the recording starts after the last
# (Thrmnlra types its questions out slowly, so each answer is given twice)
TITLE_TYPE = {'Thrmnlra': [(300, 'y\n'), (420, 'y\n'), (720, 'ok\n'), (840, 'ok\n'), (960, '')]}
LOAD_CAP = 1800              # a game that has not started playing after 30 s of game time is recorded anyway


def opt(a, name, default):
    if name in a:
        i = a.index(name)
        v = a[i + 1]
        del a[i:i + 2]
        return type(default)(v)
    return default


# ------------------------------------------------------------------ the recorder
def find_ffmpeg():
    if os.environ.get('XTALK_FFMPEG'):
        return os.environ['XTALK_FFMPEG']
    p = shutil.which('ffmpeg')
    if p:
        return p
    try:
        r = subprocess.run(['cmd.exe', '/c', 'where', 'ffmpeg'], capture_output=True, text=True, timeout=20,
                           cwd='/mnt/c')
        for line in r.stdout.splitlines():
            if line.strip().lower().endswith('.exe'):
                return subprocess.run(['wslpath', '-u', line.strip()], capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    raise SystemExit('no ffmpeg found: put one on the PATH, or XTALK_FFMPEG=/path/to/ffmpeg(.exe)')


class Gif:
    """frames in (RGBA bytes), one GIF out; the size is fixed by the first frame (others are left out, counted)"""

    def __init__(self, path, fps, width):
        self.path, self.fps, self.width = path, fps, width
        self.p, self.size, self.n, self.wrong = None, None, 0, 0

    def add(self, w, h, data):
        if self.p is None:
            self.size = (w, h)
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            scale = 'scale=%d:-2:flags=lanczos,' % self.width if self.width and self.width < w else ''
            vf = ('format=rgb24,%ssplit[a][b];[a]palettegen=stats_mode=diff[p];'
                  '[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle' % scale)
            self.out = open(self.path + '.part', 'wb')
            self.p = subprocess.Popen([find_ffmpeg(), '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba',
                                       '-s', '%dx%d' % (w, h), '-r', str(self.fps), '-i', '-', '-vf', vf,
                                       '-loop', '0', '-f', 'gif', '-'], stdin=subprocess.PIPE, stdout=self.out,
                                      cwd='/mnt/c' if os.path.isdir('/mnt/c') else None)
        if (w, h) != self.size:
            self.wrong += 1
            return
        self.p.stdin.write(data)
        self.n += 1

    def close(self):
        if self.p is None:
            return 0
        self.p.stdin.close()
        try:
            self.p.wait(timeout=300)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.out.close()
        if self.p.returncode == 0 and self.n:
            os.replace(self.path + '.part', self.path)
            return os.path.getsize(self.path)
        return 0


def screen_bytes(rl, ffi, img_fn):
    """the window's picture now: (w, h, RGBA bytes)"""
    img = img_fn()
    try:
        return img.width, img.height, bytes(ffi.buffer(img.data, img.width * img.height * 4))
    finally:
        rl.UnloadImage(img) if hasattr(rl, 'UnloadImage') else rl.unload_image(img)


def gpu_env(env, cpu):
    """tools/gpu.sh in Python: the graphics card under WSL (Mesa d3d12), unless --cpu"""
    if not cpu and os.path.exists('/dev/dxg') and glob.glob('/usr/lib/*/dri/d3d12_dri.so'):
        env['GALLIUM_DRIVER'] = 'd3d12'
        env.setdefault('MESA_D3D12_DEFAULT_ADAPTER_NAME', 'NVIDIA')
    return env


def renderer():
    return 'GPU (d3d12)' if os.environ.get('GALLIUM_DRIVER') == 'd3d12' else 'CPU'


def pct(ms, q):
    ms = sorted(ms)
    return round(ms[min(len(ms) - 1, int(len(ms) * q))], 2) if ms else 0


# ------------------------------------------------------------------ one example
def example_play(frames, w=800, h=450):
    """a little play for an example: keys (key, from, to) and mouse (x, y, from, to, button) as run() takes them"""
    import math
    keys = [(262, 120, 179), (263, 200, 259), (265, 380, 419), (264, 440, 479), (32, 540, 540), (32, 660, 660),
            (32, 780, 780), (87, 600, 640)]
    mouse = []
    for f in range(0, frames, 4):
        a = f / 120.0
        mouse.append((int(w / 2 + w * 0.3 * math.cos(a)), int(h / 2 + h * 0.3 * math.sin(a)), f, f, None))
    for a, b in ((300, 360), (480, 482), (720, 722)):
        x, y = mouse[a // 4][:2]
        mouse.append((x, y, a, b, 0))
    mouse.sort(key=lambda m: (m[2], m[4] is not None))
    return [k for k in keys if k[1] < frames], mouse


def one_example(name, seconds, fps, width, still):
    import run_example_xt as R
    src = R.find(name)
    cat = os.path.basename(os.path.dirname(src))
    frames = int(seconds * 60)
    every = max(1, round(60 / fps))
    gif = Gif(os.path.join(OUT, 'examples', cat, name + '.gif'), round(60 / every), width)
    first = {}
    from raylib import ffi

    def grab(f, rl):
        if 'f' not in first:
            first['f'] = time.perf_counter()
        if 0 <= f < frames and f % every == 0:
            gif.add(*screen_bytes(rl, ffi, rl.LoadImageFromScreen))
    keys, mouse = ((), ()) if still else example_play(frames)
    work = os.path.join(OUT, '_work', name)
    try:
        r = R.run(src, frames, set(), work, keys, mouse, quiet=True, grab=grab)
    finally:
        size = gif.close()
        shutil.rmtree(work, ignore_errors=True)
    return {'kind': 'example', 'name': name, 'category': cat,
            'start_s': round(first.get('f', time.perf_counter()) - T_PROC, 2),
            'frames': r['frames'], 'gif_frames': gif.n, 'wrong_size': gif.wrong, 'gif_bytes': size,
            'size': list(gif.size or ()), 'ms_median': round(r['ms_median'], 2), 'ms_p90': pct(r.get('all_ms', []), .9),
            'errors': len(r['errors']), 'first_error': ' '.join(str(x) for x in r['errors'][0])[:300] if r['errors'] else '',
            'renderer': renderer(), 'gif': os.path.relpath(gif.path, OUT) if size else ''}


# ------------------------------------------------------------------ one game
def survey_keys(i):
    """the games survey's play, i = frames since the recording began"""
    k = []
    if i % 60 == 30:
        k.append(32)                     # Space
    k.append(ord('w'))
    if 60 <= i < 90:
        k.append(65361)
    if 180 <= i < 210:
        k.append(65363)
    return k


def one_game(name, seconds, fps, width):
    import random
    import bench_xt3d as B
    from xt3d_game_check import make_stack, HOST
    from xtalk import interp
    from xtalk.interp import Interp
    from xtalk.stack import StackRuntime
    from xtalk.stack.view import View, rl
    random.seed(1)
    Interp.CATCH_LOG = []
    w, h = 720, 540
    folder = os.path.join(OUT, '_work', 'game_' + name)
    make_stack(folder, w, h)
    rt = StackRuntime(folder, real_folders=True)
    clock = {'ms': B.START_MS}

    def test_clock():
        clock['ms'] = max(clock['ms'] + B.READ_MS, B.START_MS + rt.clock)
        return clock['ms']
    interp.CLOCK[0] = test_clock
    rt.harvest.main.filename = HOST
    rt.G['gxbviewrect'] = '0,0,%d,%d' % (w, h)
    rt.G['gnomouse'] = 'true'
    rt.start_programs = False
    v = View(rt, hidden=True)
    rt.open()
    card = rt.default_stack.children[0]
    r = {'kind': 'game', 'name': name, 'category': 'games', 'renderer': renderer()}
    every = max(1, round(60 / fps))
    gif = Gif(os.path.join(OUT, 'games', name + '.gif'), round(60 / every), width)
    try:
        rt.message(card, 'xbPlayGame', [name])
    except Exception as e:                                # noqa: BLE001
        r['crash'] = '%s: %s' % (type(e).__name__, e)
    r['start_s'] = round(time.perf_counter() - T_PROC, 2)
    held, state, prev = [], 'loading', None
    still_n, i, rec, ms = 0, 0, 0, []
    t_load = time.perf_counter()
    rec_frames = int(seconds * 60)
    try:
        while 'crash' not in r:
            if state == 'loading':
                now = []
            elif state == 'title':                        # Return, then Space: past a title screen
                j = i - r['load_frames']
                now = [65293] if j in (2, 3) else [32] if j in (8, 9) else []
                for at, text in TITLE_TYPE.get(name, ()):   # a game that asks questions first, not recorded
                    if j == at:
                        for ch in text:
                            rt.type_char(ch)

            else:
                now = survey_keys(rec)
            for c in now:
                if c not in held:
                    rt.raw_key(c)
            held = now
            rt.test_keys = list(now)
            rt.held_codes, rt.keys_down, rt.buttons_down = list(now), set(), set()
            rt.mouse_move(w // 2, h // 2)
            if state == 'play' and rec % 90 == 45:
                rt.mouse_down(w // 2, h // 2, 1)
                rt.mouse_up(w // 2, h // 2, 1)
            t = time.perf_counter()
            rl.begin_drawing()
            v.draw_card()
            rl.rl_draw_render_batch_active()
            shot = None
            if state == 'play' and rec % every == 0:
                shot = screen_bytes(rl, rl.ffi, rl.load_image_from_screen)
            elif state == 'loading' and i % 10 == 0:
                shot = screen_bytes(rl, rl.ffi, rl.load_image_from_screen)
            rl.end_drawing()
            rt.tick(B.FRAME_MS)
            if state == 'play':
                ms.append((time.perf_counter() - t) * 1000)
            if shot and state == 'play':
                gif.add(*shot)
            elif shot:                                    # loading: is it playing yet?
                import numpy as np
                px = np.frombuffer(shot[2], np.uint8).reshape(-1, 4)[:, :3]
                lit = int(np.count_nonzero(px.max(axis=1) > 24))     # pixels not (near) black: thin lines count
                busy = str(rt.G.get('gloadingbusy', '')).lower() == 'true'
                moving = prev is not None and (prev.shape != px.shape or bool(np.any(prev != px)))
                prev = px
                still_n = still_n + 1 if (not busy and lit > 150 and (moving or i > 600) and i >= 30) else 0
                if still_n >= 2 or i >= LOAD_CAP:
                    r['load_frames'] = i
                    r['load_s'] = round(time.perf_counter() - t_load, 2)
                    r['never_seemed_to_play'] = i >= LOAD_CAP and still_n < 2
                    state = 'title'
                    r['question_frames'] = max([0] + [t[0] for t in TITLE_TYPE.get(name, ())])
            if state == 'title' and i - r['load_frames'] >= max([45] + [t[0] for t in TITLE_TYPE.get(name, ())]):
                state = 'play'
            elif state == 'play':
                rec += 1
                if rec >= rec_frames:
                    break
            i += 1
            if rt.closed:
                r['closed_at'] = i
                break
    except Exception as e:                                # noqa: BLE001
        r['crash'] = '%s: %s' % (type(e).__name__, e)
    finally:
        size = gif.close()
        try:
            rt.message(card, 'xbStopGame')
        except Exception:                                 # noqa: BLE001
            pass
        v.close()
        shutil.rmtree(folder, ignore_errors=True)
    errs = list(rt.load_errors) + list(rt.errors)
    r.update({'frames': i, 'gif_frames': gif.n, 'wrong_size': gif.wrong, 'gif_bytes': size,
              'size': list(gif.size or ()), 'ms_median': pct(ms, .5), 'ms_p90': pct(ms, .9), 'errors': len(errs),
              'first_error': ' '.join(str(x) for x in errs[0])[:300] if errs else '',
              'gif': os.path.relpath(gif.path, OUT) if size else ''})
    return r


# ------------------------------------------------------------------ the batch
def all_examples():
    return sorted(os.path.splitext(os.path.basename(p))[0]
                  for p in glob.glob(os.path.join(EXAMPLES, '*', '*.livecodescript'))
                  if not os.path.basename(os.path.dirname(p)).startswith(('_', 'build')))


def all_games():
    return sorted(os.path.basename(p)[len('Vibecode3D_Play_'):-len('.livecodescript')]
                  for p in glob.glob(os.path.join(GAMES, 'Vibecode3D_Play_*.livecodescript')))


def done_rows():
    rows = {}
    if os.path.isfile(TIMINGS):
        for line in open(TIMINGS, encoding='utf-8'):
            try:
                d = json.loads(line)
                rows[(d['kind'], d['name'])] = d
            except (ValueError, KeyError):
                pass
    return rows


def child(kind, name, a, jobs):
    args = [sys.executable, '-I', os.path.abspath(__file__), '--one', kind, name] + a
    env = gpu_env(dict(os.environ), '--cpu' in a)
    t = time.time()
    timeout = int(opt(list(a), '--timeout', 900))
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env, cwd=ROOT)
        for line in reversed(p.stdout.splitlines()):
            if line.startswith('{'):
                d = json.loads(line)
                break
        else:
            tail = [x for x in (p.stderr or '').splitlines() if x.strip() and not x.startswith(('INFO', 'WARNING'))]
            d = {'kind': kind, 'name': name, 'crash': 'process ended: ' + ' | '.join(tail[-3:])[:400]}
    except subprocess.TimeoutExpired:
        d = {'kind': kind, 'name': name, 'crash': 'timeout after %d s' % timeout}
    d['wall_s'] = round(time.time() - t, 1)
    d['jobs'] = jobs
    d['when'] = time.strftime('%Y-%m-%d %H:%M')
    return d


def batch(kind_names, a):
    from concurrent.futures import ThreadPoolExecutor
    jobs = int(opt(a, '--jobs', 2))
    again = '--again' in a
    if again:
        a.remove('--again')
    os.makedirs(OUT, exist_ok=True)
    have = done_rows()
    todo = [(k, n) for k, n in kind_names if again or not have.get((k, n), {}).get('gif')]
    print('%d to record (%d already done), %d at a time' % (len(todo), len(kind_names) - len(todo), jobs), flush=True)
    n = 0

    def go(item):
        return child(item[0], item[1], a, jobs)
    with ThreadPoolExecutor(jobs) as ex:
        for d in ex.map(go, todo):
            n += 1
            with open(TIMINGS, 'a', encoding='utf-8') as f:
                f.write(json.dumps(d) + '\n')
            print('%3d/%d %-7s %-38s %s' % (n, len(todo), d['kind'], d['name'], line_of(d)), flush=True)
    page()


def line_of(d):
    if d.get('crash') and not d.get('gif'):
        return 'NO GIF: ' + d['crash'][:120]
    s = 'start %.1fs' % d.get('start_s', 0)
    if d['kind'] == 'game':
        s += ', plays after %d frames (%.1fs here)' % (d.get('load_frames', 0), d.get('load_s', 0))
        if d.get('never_seemed_to_play'):
            s += ' NEVER SEEMED TO PLAY'
    s += ', %.1f ms a frame, %.0f KB' % (d.get('ms_median', 0), d.get('gif_bytes', 0) / 1024)
    if d.get('errors'):
        s += ', %d script errors' % d['errors']
    return s


# ------------------------------------------------------------------ the page
def page():
    rows = done_rows()
    if not rows:
        print('nothing recorded yet')
        return
    groups = {}
    for d in rows.values():
        groups.setdefault('games' if d['kind'] == 'game' else d.get('category', '?'), []).append(d)
    order = sorted(groups, key=lambda g: (g == 'games', g))
    import html
    E = html.escape
    out = ['<!DOCTYPE html><html><head><meta charset="utf-8"><title>Giant GIF Gallery</title><style>',
           'body{background:#111;color:#ddd;font:14px Segoe UI,sans-serif;margin:16px}h1,h2{color:#8cf}',
           'a{color:#8cf}.g{display:flex;flex-wrap:wrap;gap:12px}.c{background:#1c1c1c;border:1px solid #333;',
           'padding:6px;width:490px}.c img{width:480px;display:block;background:#000;min-height:120px}',
           '.n{font-weight:bold;margin:4px 0}.s{color:#aaa;font-size:12px}.bad{color:#f88}.slow{color:#fc6}',
           'nav a{margin-right:10px}</style></head><body><h1>Giant GIF Gallery</h1>',
           '<p>Every raylib example and Vibecode3D game, played hidden in the Python engine (xtalk_py) and recorded. '
           'The GIFs play at game speed (60 frames a second of game time); <b>ms a frame</b> is how long the Python '
           'engine really took: above 16.7 a shown window plays slower than the GIF (in <span class="slow">yellow'
           '</span>). Times: see TIMINGS.md.</p><nav>']
    out += ['<a href="#%s">%s (%d)</a>' % (E(g), E(g), len(groups[g])) for g in order]
    out.append('</nav>')
    for g in order:
        out.append('<h2 id="%s">%s</h2><div class="g">' % (E(g), E(g)))
        for d in sorted(groups[g], key=lambda d: d['name'].lower()):
            title = '%s / %s' % (g, d['name']) if d['kind'] == 'example' else d['name']
            img = ('<img loading="lazy" src="%s">' % E(d['gif'].replace(os.sep, '/'))) if d.get('gif') else \
                '<div class="bad">no GIF: %s</div>' % E(d.get('crash', '?')[:200])
            slow = d.get('ms_median', 0) > 16.7
            st = 'start %.1f s' % d.get('start_s', 0)
            if d['kind'] == 'game':
                st += ' &middot; plays after %.1f s of game time' % (d.get('load_frames', 0) / 60.0)
                if d.get('never_seemed_to_play'):
                    st += ' <span class="bad">(never seemed to play)</span>'
            st += ' &middot; <span class="%s">%.1f ms a frame</span>' % ('slow' if slow else '', d.get('ms_median', 0))
            if d.get('errors'):
                st += ' &middot; <span class="bad" title="%s">%d script errors</span>' % (
                    E(d.get('first_error', '')), d['errors'])
            out.append('<div class="c"><div class="n">%s</div>%s<div class="s">%s</div></div>' % (E(title), img, st))
        out.append('</div>')
    out.append('</body></html>')
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write('\n'.join(out))
    timings_md(rows, order, groups)
    print('page:', os.path.join(OUT, 'index.html'))


def timings_md(rows, order, groups):
    """the load-time record, for judging how long recording everything by hand would take"""
    L = ['# Giant GIF Gallery: load times', '',
         'start = process start to the first frame (examples) or to the game started (games), in this hidden run.',
         'plays after = frames until the game really played (loading screen gone, picture moving) / 60 = seconds '
         'in a shown window. ms a frame = the Python engine\'s real time a frame (16.7 = 60 a second).', '']
    total_hand = 0.0
    for g in order:
        L += ['## ' + g, '', '| name | start s | plays after s | ms a frame | errors | GIF KB | note |',
              '|---|---|---|---|---|---|---|']
        for d in sorted(groups[g], key=lambda d: d['name'].lower()):
            after = d.get('load_frames', 0) / 60.0
            hand = d.get('start_s', 0) + after + 15 + 10      # open + load + 15 s recorded + 10 s to set up/save
            total_hand += hand
            note = d.get('crash', '') or ('never seemed to play' if d.get('never_seemed_to_play') else '')
            L.append('| %s | %.1f | %s | %.1f | %d | %.0f | %s |' % (
                d['name'], d.get('start_s', 0), '%.1f' % after if d['kind'] == 'game' else '-', d.get('ms_median', 0),
                d.get('errors', 0), d.get('gif_bytes', 0) / 1024, note[:80].replace('|', '/')))
        L.append('')
    L += ['## By hand', '', 'Each item: its start + load + 15 s recorded + about 10 s to start and save a recording.',
          'All %d items: about %.0f minutes (%.1f hours).' % (len(rows), total_hand / 60, total_hand / 3600), '']
    open(os.path.join(OUT, 'TIMINGS.md'), 'w', encoding='utf-8').write('\n'.join(L))


def main(a):
    a = list(a)
    seconds = opt(a, '--seconds', 15.0)
    fps = opt(a, '--fps', 15)
    width = opt(a, '--width', 480)
    if a[:1] == ['--one']:
        opt(a, '--timeout', 0)
        opt(a, '--jobs', 0)
        kind, name = a[1], a[2]
        if kind == 'example':
            d = one_example(name, seconds, fps, width, '--still' in a)
        else:
            d = one_game(name, seconds, fps, width)
        print(json.dumps(d), flush=True)
        os._exit(0)                                       # raylib/imgui teardown can hang a hidden process
    if not a or a[0] in ('-h', '--help'):
        sys.exit(__doc__)
    jobs = opt(a, '--jobs', 2)
    timeout = opt(a, '--timeout', 900)
    flags = [x for x in a[1:] if x.startswith('--')]
    what, names = a[0], [x for x in a[1:] if not x.startswith('--')]
    rest = flags + ['--seconds', str(seconds), '--fps', str(fps), '--width', str(width), '--jobs', str(jobs),
                    '--timeout', str(timeout)]
    if what == 'page':
        return page()
    items = []
    if what in ('examples', 'all'):
        items += [('example', n) for n in (names if what == 'examples' and names else all_examples())]
    if what in ('games', 'all'):
        items += [('game', n) for n in (names if what == 'games' and names else all_games())]
    if not items:
        sys.exit(__doc__)
    batch(items, rest)


if __name__ == '__main__':
    main(sys.argv[1:])
