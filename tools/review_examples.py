#!/usr/bin/env python3
"""review_examples.py - tg-08: the 227 xTalk raylib examples checked hidden in the Python engine, harder than "no script error".

    .venv/bin/python -I tools/review_examples.py [--jobs 8] [--frames 240] [--only WORD,WORD] [--out DIR]

Every example runs twice, each in its own process, on the graphics card (tools/gpu.sh, as the owner's window does):
  sim   run_example_xt.run(): steady time, with keys and mouse (circling, a held click, arrows, W, Space)
  play  run_example_xt.play(): the way the owner starts it (real frame time), hidden, 60 frames, a fake hand on the mouse
Collected: script errors, errors a `try` swallowed, raylib's WARNING / ERROR lines, ms a frame, and the look by numbers:
  colours  how many different colours the frame has (1 = an empty window)
  moves    whether any frame differs from the first
  like     how near the nearest frame is to raylib's own picture of the example (correlation at 64 x 36, 1 = the same)
What was already looked at and found right (data/examples_looked_at.txt) is not flagged again.
Out: DIR/results.jsonl, DIR/<name>.png (the frame most like raylib's picture), a summary of everything flagged.
"""
import glob, json, math, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.dirname(ROOT)
EXAMPLES = os.path.join(PROJ, 'xt3D_Raylib_Livecode_Bridge', 'examples_xt')
THEIRS = os.path.join(PROJ, 'LIB_BIN', 'raylib', '6.5-dev-master', 'examples')
KNOWN = os.path.join(ROOT, 'data', 'examples_looked_at.txt')   # pictures and warnings already judged: not flagged again
PY = sys.executable
if os.path.isdir(os.path.join(ROOT, 'examples_xt')):      # the copy for Windows' own Python (tools/windows_copy.py)
    EXAMPLES = os.path.join(ROOT, 'examples_xt')
    THEIRS = os.path.join(EXAMPLES, 'raylib_examples')


def opt(a, k, d):
    return a[a.index(k) + 1] if k in a else d


def plan(frames, w=800, h=450):
    keys = [(262, 30, 50), (263, 60, 80), (265, 110, 125), (264, 130, 145), (32, 155, 155), (32, 190, 190), (87, 165, 180)]
    mouse = [(int(w / 2 + w * .3 * math.cos(f / 30)), int(h / 2 + h * .3 * math.sin(f / 30)), f, f, None)
             for f in range(20, frames, 4)]
    for a, b in ((84, 104), (200, 202)):
        x, y = min(mouse, key=lambda m: abs(m[2] - a))[:2]
        mouse.append((x, y, a, b, 0))
    return keys, sorted(mouse, key=lambda m: (m[2], m[4] is not None))


def sim(src, frames, out):
    import numpy as np
    sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools'), os.path.join(ROOT, 'packages')]
    import run_example_xt as R
    from raylib import ffi
    name = os.path.basename(src)[:-len('.livecodescript')]
    cat = os.path.basename(os.path.dirname(src))
    look = {'colours': 0, 'moves': False, 'like': None}
    state = {'first': None, 'want': None}

    def small(rl, img):
        rl.ImageFormat(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8)
        rl.ImageResize(img, 64, 36)
        a = np.frombuffer(bytes(ffi.buffer(img.data, 64 * 36 * 3)), np.uint8).astype(float)
        rl.UnloadImage(img[0])
        return a

    def grab(f, rl):
        if f < 0 or f % 16 != 3:
            return
        img = ffi.new('Image *', rl.LoadImageFromScreen())
        px = np.frombuffer(bytes(ffi.buffer(img.data, img.width * img.height * 4)), np.uint32)
        look['colours'] = max(look['colours'], len(np.unique(px)))
        crc = hash(px.tobytes())
        if state['first'] is None:
            state['first'] = crc
            pic = os.path.join(THEIRS, cat, name + '.png')
            if os.path.exists(pic):
                state['want'] = small(rl, ffi.new('Image *', rl.LoadImage(pic.encode())))
        look['moves'] |= crc != state['first']
        full = rl.ImageCopy(img[0])
        a, w = small(rl, img), state['want']
        c = -1.0
        if w is not None and a.std() > 0 and w.std() > 0:
            c = float(np.corrcoef(a, w)[0, 1])
        if look['like'] is None or c > look['like']:
            look['like'] = round(c, 3)
            rl.ExportImage(full, os.path.join(out, name + '.png').encode())
        rl.UnloadImage(full)
    keys, mouse = plan(frames)
    r = R.run(src, frames, set(), os.path.join(out, '_work', name), keys, mouse, quiet=True, grab=grab)
    ms = sorted(r['all_ms'])
    print('REVIEW ' + json.dumps(dict(look, frames=r['frames'], ms=round(r['ms_median'], 1), size=r['size'],
          ms_p90=round(ms[len(ms) * 9 // 10], 1) if ms else 0,
          errors=[' '.join(map(str, e))[:300] for e in r['errors'][:5]], caught=[str(c)[:300] for c in r['caught'][:5]])), flush=True)


def child(cmd, env, timeout):
    t = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=timeout, env=env, cwd=ROOT)
        text, code = p.stdout + '\n' + p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        text, code = (e.stdout or b'').decode(errors='replace'), 'hang'
    warn = sorted({l.strip()[:220] for l in text.splitlines() if re.match(r'\s*(WARNING|ERROR|FATAL):', l)})
    # "" for a shader file = raylib's own default shader, on purpose (27 examples): not a fault
    warn = [w for w in warn if 'FILEIO: [] Failed' not in w]
    if text.count('FILEIO: [] Failed') >= 2 * max(1, text.count('Shader files provided are not valid')):
        warn = [w for w in warn if 'Shader files provided are not valid' not in w]
    return text, code, warn, round(time.time() - t, 1)


def both(src, frames, out, env):
    name = os.path.relpath(src, EXAMPLES)[:-len('.livecodescript')].replace(os.sep, '/')
    text, code, warn, s = child([PY, '-I', '-X', 'utf8', os.path.abspath(__file__), '--sim', src, '--frames', str(frames), '--out', out], env, 100)
    line = [l for l in text.splitlines() if l.startswith('REVIEW ')]
    rec = {'example': name, 'code': code, 'seconds': s}
    rec.update(json.loads(line[-1][7:]) if line else {'errors': ['no result: ' + ' | '.join(text.strip().splitlines()[-3:])[:400]]})
    rec['warnings'] = warn
    text, code, warn, s = child([PY, '-I', '-X', 'utf8', os.path.join(ROOT, 'tools', 'run_example_xt.py'), src, '--play'],
                                dict(env, XTALK_PLAY_TEST='60'), 60)
    m = re.search(r'a frame: ([\d.]+) ms \(median\), ([\d.]+)', text)
    n = re.search(r': (\d+) frames in', text)
    h = re.search(r'mouse: held (\d+) times, biggest movement read (\d+), biggest turn ([\d.]+)', text)
    rec['play'] = {'held': int(h[1]) if h else None, 'moved': int(h[2]) if h else None, 'turn': float(h[3]) if h else None, 'code': code, 'seconds': s, 'frames': int(n[1]) if n else 0, 'ms': float(m[1]) if m else None, 'warnings': warn,
                   'errors': [l.strip()[:300] for l in text.splitlines() if 'script error:' in l or 'Traceback' in l][:5],
                   'caught': [l.strip()[:300] for l in text.splitlines() if 'caught by a try:' in l][:5]}
    return rec


def looked_at():
    out = {}
    for l in open(KNOWN, encoding='utf-8'):
        if not l.startswith('#') and l.count('\t') == 2:
            n, kind, why = l.rstrip('\n').split('\t')
            out.setdefault(n, {})[kind] = why
    return out


def flags(r, known):
    f, p = [], r['play']
    if r['code'] != 0 or r.get('errors'):
        f.append('sim error %s %s' % (r['code'], (r.get('errors') or [''])[0]))
    if p['code'] != 0 or p['errors'] or p['frames'] < 60:
        f.append('play %s, %d frames %s' % (p['code'], p['frames'], (p['errors'] or [''])[0]))
    if p['held'] is None or p['moved'] > 12 or p['turn'] > 5:       # the fake hand goes 6,3 pixels a frame (1.2 degrees)
        f.append('mouse: movement %s, turn %s degrees a frame' % (p['moved'], p['turn']))
    f += ['caught: ' + c for c in sorted(set(r.get('caught', []) + p['caught']))[:2]]
    if 'warning' not in known:
        f += sorted(set(r['warnings'] + p['warnings']))[:3]
    if r.get('colours', 0) < (2 if 'look' in known else 3):
        f.append('empty picture (%s colours)' % r.get('colours'))
    if r.get('ms', 0) > 16 or (p['ms'] or 0) > 20:
        f.append('slow: sim %s ms, play %s ms' % (r.get('ms'), p['ms']))
    if (r.get('like') or 0) < .5 and 'look' not in known:
        f.append('unlike raylib\'s picture: %s' % r.get('like'))
    return f


def main(a):
    out = os.path.abspath(opt(a, '--out', os.path.join(ROOT, 'run_files', 'examples_review')))
    frames = int(opt(a, '--frames', '240'))
    if '--sim' in a:
        return sim(opt(a, '--sim', ''), frames, out)
    only = [w for w in opt(a, '--only', '').split(',') if w]
    files = [f for f in sorted(glob.glob(os.path.join(EXAMPLES, '*', '*.livecodescript')))
             if '_parts' not in f and '/build/' not in f.replace(os.sep, '/') and (not only or any(w in f.replace(os.sep, '/') for w in only))]
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, WAYLAND_DISPLAY='no-wayland')
    if os.path.exists('/dev/dxg') and os.environ.get('XTALK_GPU', '1') == '1':
        env.update(GALLIUM_DRIVER='d3d12', MESA_D3D12_DEFAULT_ADAPTER_NAME=os.environ.get('XTALK_GPU_NAME', 'NVIDIA'))
    t, bad, known = time.time(), 0, looked_at()
    with open(os.path.join(out, 'results.jsonl'), 'w') as fh, ThreadPoolExecutor(int(opt(a, '--jobs', '8'))) as ex:
        for r in ex.map(lambda f: both(f, frames, out, env), files):
            r['flags'] = flags(r, known.get(r['example'].split('/')[1], {}))
            fh.write(json.dumps(r) + '\n'); fh.flush()
            if r['flags']:
                bad += 1
                print('%s\n    %s' % (r['example'], '\n    '.join(x[:200] for x in r['flags'])), flush=True)
    print('%d examples, %d flagged, %.0f s' % (len(files), bad, time.time() - t))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
