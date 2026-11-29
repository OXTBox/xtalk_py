#!/usr/bin/env python3
"""Graphic effects (x1-09, docs/SHADERS.md) on a HIDDEN window: the effect properties, a stack without effects
makes nothing, the pixels of a glow, a drop shadow, an inner glow and a color overlay, and 26 probe cells against
LiveCode 9.6.3's own pictures (tests/effects_ref, measured 28 Nov 2026). Needs the .venv.

    .venv/bin/python -I tests/test_effects.py
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ['WAYLAND_DISPLAY'] = 'no-wayland'
from xtalk.stack import StackRuntime           # noqa: E402
from xtalk.stack.view import View, rl          # noqa: E402

N, BAD = [0], []
def check(name, got, want):
    N[0] += 1
    if got != want:
        BAD.append(name)
        print('FAIL  %s\n        want %r\n        got  %r' % (name, want, got))


MINI = os.path.join(ROOT, 'tests/stacks/mini')
rt = StackRuntime(MINI, files_dir=os.path.join(ROOT, 'run_files', 'test'))
v = View(rt, hidden=True)
rt.open()
SHOT = os.path.join(ROOT, 'run_files', 'test', 'effects.png')
os.makedirs(os.path.dirname(SHOT), exist_ok=True)


def pixels():
    """the window as drawn -> a function (x, y) -> (r, g, b)"""
    v.snapshot(SHOT)
    img = rl.load_image(SHOT)
    cols = rl.load_image_colors(img)
    w = img.width
    def at(x, y):
        c = cols[y * w + x]
        return (c.r, c.g, c.b)
    return at, (lambda: (rl.unload_image_colors(cols), rl.unload_image(img)))


def frame():
    rl.begin_drawing(); v.draw_card(); v.draw_panel(); rl.end_drawing()


# the properties
rt.run('set the backgroundColor of this card to "255,255,255"')
for c in ('button "B"', 'field "F"'):
    rt.run('hide %s' % c)
rt.run('hide group "Grp"')
rt.run('set the rect of graphic "G" to 100,60,160,120\nset the filled of graphic "G" to true\n'
       'set the backgroundColor of graphic "G" to "0,0,0"\nset the foregroundColor of graphic "G" to "0,0,0"')
frame()
check('no effects: no object looked after', len(v.fx.objs), 0)
check('no effects: no shader loaded, no texture', (v.fx.shaders, len(v.fx.cache)), (None, 0))
check('no effect: its size reads empty', rt.eval('the outerGlow["size"] of graphic "G"'), '')
rt.run('set the outerGlow["color"] of graphic "G" to "255,0,0"\nset the outerGlow["size"] of graphic "G" to 12\n'
       'set the outerGlow["opacity"] of graphic "G" to 255')
check('set one key, read it back', rt.eval('the outerGlow["size"] of graphic "G"'), '12')
check('the whole array: LiveCode filled in the rest', sorted(rt.eval('the keys of the outerGlow of graphic "G"').split('\n')),
      ['blendmode', 'color', 'filter', 'opacity', 'range', 'size', 'spread'])
frame()
check('an effect: the object is looked after', len(v.fx.objs), 1)
at, free = pixels()
check('outer glow: red just outside the shape', at(161, 90)[0] == 255 and at(161, 90)[1] < 200, True)
check('outer glow: fades out', at(176, 90), (255, 255, 255))
check('outer glow: under the object (black stays black)', at(130, 90), (0, 0, 0))
free()
made = v.fx.cache[id(rt.obj('graphic "G"'))]['sig']
frame(); frame()
check('nothing changed: textures not made again', v.fx.cache[id(rt.obj('graphic "G"'))]['sig'] is made, True)
rt.run('set the outerGlow of graphic "G" to empty')
frame()
check('set to empty: gone', (len(v.fx.objs), len(v.fx.cache)), (0, 0))

# drop shadow: distance 10 at angle 0 -> to the right only
rt.run('set the dropShadow["color"] of graphic "G" to "0,0,255"\nset the dropShadow["size"] of graphic "G" to 2\n'
       'set the dropShadow["distance"] of graphic "G" to 10\nset the dropShadow["angle"] of graphic "G" to 0\n'
       'set the dropShadow["opacity"] of graphic "G" to 255')
frame()
at, free = pixels()
check('drop shadow: to the right of the shape', at(165, 90)[2] > 150 and at(165, 90)[0] < 100, True)
check('drop shadow: not to the left', at(95, 90), (255, 255, 255))
free()
rt.run('set the dropShadow of graphic "G" to empty')

# inner glow and color overlay, on a white shape
rt.run('set the backgroundColor of graphic "G" to "255,255,255"\nset the foregroundColor of graphic "G" to "255,255,255"\n'
       'set the innerGlow["color"] of graphic "G" to "0,255,0"\nset the innerGlow["size"] of graphic "G" to 10\n'
       'set the innerGlow["opacity"] of graphic "G" to 255')
frame()
at, free = pixels()
check('inner glow: green inside near the edge', at(102, 90)[1] > at(102, 90)[0] + 60, True)
check('inner glow: not in the middle', at(130, 90), (255, 255, 255))
check('inner glow: not outside', at(97, 90), (255, 255, 255))
free()
rt.run('set the innerGlow of graphic "G" to empty\nset the colorOverlay["color"] of graphic "G" to "255,0,0"\n'
       'set the colorOverlay["opacity"] of graphic "G" to 255')
frame()
at, free = pixels()
check('color overlay: the shape in the colour', at(130, 90), (255, 0, 0))
check('color overlay: only the shape', at(90, 90), (255, 255, 255))
free()
rt.run('set the colorOverlay of graphic "G" to empty\nhide graphic "G"')

# a field (drawn with scissors inside the shape texture) and a button, at the owner's scale 1.25
v.set_scale(1.25)
rt.run('show field "F"\nset the rect of field "F" to 40,40,120,100\nset the opaque of field "F" to true\n'
       'set the backgroundColor of field "F" to "0,0,0"\nset the outerGlow["color"] of field "F" to "0,255,0"\n'
       'set the outerGlow["size"] of field "F" to 8')
frame()
at, free = pixels()
check('field glow at 1.25: green just right of the field', at(int(121 * 1.25), int(70 * 1.25))[1] > 200
      and at(int(121 * 1.25), int(70 * 1.25))[0] < 200, True)
check('field glow at 1.25: the field still black', at(int(80 * 1.25), int(70 * 1.25)), (0, 0, 0))
check('field glow at 1.25: gone far away', at(int(140 * 1.25), int(70 * 1.25)), (255, 255, 255))
free()
rt.run('hide field "F"\nshow button "B"\nset the rect of button "B" to 150,40,230,70')
# a handler sets the glow (his hover scripts), run the way stacks run (translated)
rt.run('set the script of button "B" to "on mouseUp" & cr & "set the outerGlow[" & quote & "size" & quote & "] of me to 9" & cr & '
       '"set the outerGlow[" & quote & "color" & quote & "] of me to " & quote & "0,0,255" & quote & cr & "end mouseUp"')
rt.click('button "B"')
check('a handler set the glow', rt.eval('the outerGlow["size"] of button "B"'), '9')
frame()
check('a handler set the glow: drawn', id(rt.obj('button "B"')) in v.fx.objs and id(rt.obj('button "B"')) in v.fx.cache, True)
at, free = pixels()
check('button glow at 1.25: blue just under the button', at(int(190 * 1.25), int(71 * 1.25))[2] > 200
      and at(int(190 * 1.25), int(71 * 1.25))[0] < 200, True)
free()

# LiveCode 9.6.3's own answers (measured 28 Nov, LIVECODE_FACTS "Graphic effects"), on a graphic with no effects yet
rt.run('create graphic "M"')
def fx(expr):
    return rt.eval(expr.replace('X', 'graphic "M"'))
def fx_err(stmt):
    try:
        rt.run(stmt.replace('X', 'graphic "M"'))
        return 'no error'
    except Exception:
        return 'error'
rt.run('set the outerGlow["size"] of graphic "M" to 7')
check('first key fills the defaults', [fx('the outerGlow["%s"] of X' % k) for k in
      ('size', 'color', 'filter', 'opacity', 'spread', 'blendmode', 'range')],
      ['7', '0,0,0', 'box3pass', '191', '0', 'normal', '255'])
rt.run('set the dropShadow["color"] of graphic "M" to "red"')
check('drop shadow defaults', [fx('the dropShadow["%s"] of X' % k) for k in
      ('color', 'size', 'distance', 'angle', 'knockout', 'opacity')], ['255,0,0', '5', '5', '60', 'true', '191'])
rt.run('set the innerGlow["opacity"] of graphic "M" to 100')
check('inner glow source', fx('the innerGlow["source"] of X'), 'edge')
rt.run('set the colorOverlay["color"] of graphic "M" to "blue"')
check('color overlay keys', sorted(fx('the keys of the colorOverlay of X').split('\n')), ['blendmode', 'color', 'opacity'])
check('color overlay opacity', fx('the colorOverlay["opacity"] of X'), '191')
for key, val, want in [('size', '999', '255'), ('size', '2.4', '2'), ('size', '2.5', '3'), ('size', '-4', '0'),
                       ('angle', '400', '40'), ('angle', '360', '0'), ('angle', '-30', '0'), ('angle', '359.6', '0'),
                       ('opacity', '300', '255'), ('opacity', '100.5', '101'), ('spread', '-5', '0'),
                       ('distance', '5000', '5000'), ('distance', '-3', '0'), ('distance', '2.5', '3'),
                       ('color', '"#00FF80"', '0,255,128'), ('knockout', 'false', 'false'),
                       ('filter', '"GAUSSIAN"', 'gaussian'), ('blendmode', '"Multiply"', 'multiply')]:
    rt.run('set the dropShadow["%s"] of graphic "M" to %s' % (key, val))
    check('dropShadow[%s] %s reads' % (key, val), fx('the dropShadow["%s"] of X' % key), want)
rt.run('set the outerGlow["range"] of graphic "M" to 300')
check('range 300 reads', fx('the outerGlow["range"] of X'), '255')
rt.run('set the outerGlow["SIZE"] of graphic "M" to 11')
check('key in any case', fx('the outerGlow["size"] of X'), '11')
check('a good set: no error', fx_err('set the outerGlow["size"] of X to 6'), 'no error')
check('glow has no angle: error', fx_err('set the outerGlow["angle"] of X to 45'), 'error')
for stmt in ('set the outerGlow["size"] of X to "abc"', 'set the outerGlow["blendmode"] of X to "silly"',
             'set the outerGlow["filter"] of X to "silly"', 'set the outerGlow["color"] of X to "notacolour"',
             'set the innerGlow["source"] of X to "silly"', 'set the dropShadow["knockout"] of X to "maybe"'):
    check(stmt + ': error', fx_err(stmt), 'error')
check('after the errors knockout stays', fx('the dropShadow["knockout"] of X'), 'false')
rt.run('put 9 into tA["size"]\nput 50 into tA["bogus"]\nset the outerGlow of graphic "M" to tA')
check('whole array set: unknown key dropped, rest filled', sorted(fx('the keys of the outerGlow of X').split('\n')),
      ['blendmode', 'color', 'filter', 'opacity', 'range', 'size', 'spread'])
check('whole array set: size', fx('the outerGlow["size"] of X'), '9')
rt.run('set the outerGlow of graphic "M" to empty')
check('set to empty: size reads empty', fx('the outerGlow["size"] of X'), '')
rt.run('delete graphic "M"')
v.close()

# the pixels against LiveCode 9.6.3's own (measured 28 Nov 2026 with the xt3d bench; tests/effects_ref: 26 probe cells,
# red 60 x 60 squares on black, white effects; fxgrid.py says which cell is which). Each harvest drawn by tools/xtpy
# in its own process (one raylib window a process), compared cell by cell on the colour channels.
import subprocess, tempfile
REF = os.path.join(ROOT, 'tests', 'effects_ref')
sys.path.insert(0, REF)
import fxgrid                                    # noqa: E402
def load_png(path):
    img = rl.load_image(path)
    cols = rl.load_image_colors(img)
    w, h = img.width, img.height
    px = [(cols[i].r, cols[i].g, cols[i].b) for i in range(w * h)]
    rl.unload_image_colors(cols); rl.unload_image(img)
    return w, h, px
cells = []
with tempfile.TemporaryDirectory() as tmp:
    for n, batch in enumerate(fxgrid.batches()):
        shot = os.path.join(tmp, 'py%d.png' % n)
        subprocess.run([os.path.join(ROOT, 'tools', 'xtpy'), os.path.join(REF, 'harv_b%d' % n), 'snap ' + shot],
                       capture_output=True, timeout=300)
        if not os.path.isfile(shot):
            check('effects ref batch %d drawn' % n, False, True)
            continue
        w, h, P = load_png(shot)
        _, _, L = load_png(os.path.join(REF, 'lc_batch%d.png' % n))
        for i, spec in enumerate(batch):
            c, r = i % fxgrid.COLS, i // fxgrid.COLS
            tot = 0
            for y in range(r * fxgrid.CELL, (r + 1) * fxgrid.CELL):
                for x in range(c * fxgrid.CELL, (c + 1) * fxgrid.CELL):
                    a, b = P[y * w + x], L[y * w + x]
                    tot += abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
            mean = tot / (3 * fxgrid.CELL * fxgrid.CELL)
            cells.append(mean)
            check('as LiveCode draws it: %s (mean %.2f of 255)' % (spec[0], mean), mean <= 0.5, True)
if cells:
    print('against LiveCode: %d cells, mean %.2f, worst %.2f of 255' % (len(cells), sum(cells) / len(cells), max(cells)))
check('as LiveCode draws it: all %d cells together within 0.2 of 255' % len(cells),
      bool(cells) and sum(cells) / len(cells) <= 0.2, True)

print('%d of %d effect checks pass' % (N[0] - len(BAD), N[0]))
sys.exit(1 if BAD else 0)
