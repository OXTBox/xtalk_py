#!/usr/bin/env python3
"""The look of fields and buttons (ISSUES 0051; pixels measured 22 Dec 2026 in LiveCode 9.6.3 and OXT-Beyond), a change
showing in the next frame (the memo of ISSUES 0046), a GIF by its fileName that moves (0045). Hidden windows.

    .venv/bin/python -I tests/test_look.py
"""
import os, struct, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ['WAYLAND_DISPLAY'] = 'no-wayland'
from xtalk.stack import StackRuntime                                         # noqa: E402
from xtalk.stack.view import View, rl                                        # noqa: E402

N, BAD = [0], []


def check(name, got, want):
    N[0] += 1
    if got != want:
        BAD.append(name)
        print('FAIL  %s\n        want %r\n        got  %r' % (name, want, got))


def gif(path, delays):
    """a GIF of one-colour frames, 40 x 40: red, green"""
    out = b'GIF89a' + struct.pack('<HHBBB', 40, 40, 0x80 | 1, 0, 0) + bytes([0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0, 255])
    for k, d in enumerate(delays):
        bits = ''.join(format(v, '03b')[::-1] for v in sum(([4, k + 1] for _ in range(1600)), []) + [5])
        data = bytes(int(bits[i:i + 8][::-1].rjust(8, '0'), 2) for i in range(0, len(bits), 8))
        out += b'!\xf9\x04\x04' + struct.pack('<H', d // 10) + b'\0\0,' + struct.pack('<4HB', 0, 0, 40, 40, 0) + b'\x02'
        out += b''.join(bytes([len(data[i:i + 255])]) + data[i:i + 255] for i in range(0, len(data), 255)) + b'\0'
    open(path, 'wb').write(out + b';')


g = os.path.join(tempfile.mkdtemp(), 'two.gif')
gif(g, [200, 200])
WANT = {t: (p, b, s) for t, p, b, s in (('light', (255, 255, 255), (240, 240, 240), (225, 225, 225)),
                               ('dark', (32, 32, 32), (23, 23, 23), (32, 32, 32)))}
if len(sys.argv) < 2:                      # one window a process: each look in its own, at the same time
    ps = [subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__), t]) for t in WANT]
    sys.exit(1 if any([p.wait() for p in ps]) else 0)
for theme in sys.argv[1:2]:
    plain, bar, std = WANT[theme]
    os.environ['XTALK_THEME'] = theme
    r2 = StackRuntime(os.path.join(ROOT, 'tests/stacks/mini'), files_dir=os.path.join(ROOT, 'run_files', 'test'))
    r2.open()
    v2 = View(r2, hidden=True)

    def px(x, y):
        rl.begin_drawing()
        v2.draw_card()
        rl.end_drawing()
        im = rl.load_image_from_screen()
        c = rl.get_image_color(im, x, y)
        rl.unload_image(im)
        return (c.r, c.g, c.b)
    r2.run('set the backgroundColor of this stack to "18,20,28"\ncreate field "Q"\nset the rect of field "Q" to 10,60,90,120\n'
           'set the opaque of field "Q" to true\nset the vScrollbar of field "Q" to true\ncreate button "S"\nset the style of button "S" to "standard"\n'
           'set the opaque of button "S" to true\nset the rect of button "S" to 110,60,190,120')
    check(theme + ' look: a field, its scrollbar and a standard button do not take the stack colour',
          (px(60, 90), px(80, 90), px(120, 66)), (plain, bar, std))
    r2.obj('field "Q"').props['backColor'] = [43, 43, 48]           # a harvest's name for it
    check(theme + ' look: a field with a backColor of its own', px(60, 90), (43, 43, 48))
    r2.run('set the backgroundColor of field "Q" to "90,20,20"')
    check(theme + ' look: a new colour shows in the next frame', px(60, 90), (90, 20, 20))
    r2.run('hide field "Q"')
    check(theme + ' look: hidden in the next frame', px(60, 90), (18, 20, 28))
    # measured 24 Dec 2026 in OXT-Beyond's Windows pictures of the Energy Editor
    r2.run('create field "L"\nset the opaque of field "L" to true\nset the rect of field "L" to 10,60,90,120\nset the threeD of field "L" to false\nset the showBorder of field "L" to true\n'
           'set the borderColor of field "L" to "70,70,86"\nset the backgroundColor of field "L" to "22,22,28"\nset the hiliteColor of field "L" to "64,224,255"\n'
           'set the margins of field "L" to 4\nset the listBehavior of field "L" to true\nset the lockText of field "L" to true\n'
           'put "a" & cr & "b" into field "L"\nset the hilitedLine of field "L" to 1')
    check(theme + ' look: a flat border is 2 thick, a chosen line has the hiliteColor', (px(10, 100), px(11, 100), px(12, 100), px(60, 66)),
          ((70, 70, 86), (70, 70, 86), (22, 22, 28), (64, 224, 255)))
    r2.run('hide field "L"\ncreate scrollbar "Z"\nset the style of scrollbar "Z" to "scale"\nset the showValue of scrollbar "Z" to false\n'
           'set the startValue of scrollbar "Z" to 0\nset the endValue of scrollbar "Z" to 100\nset the rect of scrollbar "Z" to 10,60,110,80\nset the thumbPosition of scrollbar "Z" to 50')
    check(theme + ' look: a slider is a line and a blue thumb, the stack shows behind', (px(20, 64), px(20, 71), px(60, 64)),
          ((18, 20, 28), (231, 234, 234), (0, 120, 215)))
    r2.run('hide scrollbar "Z"\ncreate group "G"\nset the rect of group "G" to 10,60,60,120\nset the lockLoc of group "G" to true\n'
           'create graphic "R" in group "G"\nset the style of graphic "R" to "rectangle"\nset the filled of graphic "R" to true\n'
           'set the backgroundColor of graphic "R" to "200,10,10"\nset the lineSize of graphic "R" to 0\nset the rect of graphic "R" to 20,70,100,140')
    check(theme + ' look: a locked group cuts off what is outside it', (px(40, 100), px(80, 100), px(40, 130)),
          ((200, 10, 10), (18, 20, 28), (18, 20, 28)))
    if theme == 'light':
        r2.G['gg'] = g
        r2.run('global gG\ncreate image "M"\nset the fileName of image "M" to gG\nset the loc of image "M" to 150,160')
        a = (r2.eval('the currentFrame of image "M"'), px(150, 160))
        r2.tick(250)
        check('a GIF by its fileName plays', (a, (r2.eval('the currentFrame of image "M"'), px(150, 160))),
              (('1', (255, 0, 0)), ('2', (0, 255, 0))))
    rl.close_window()

print('%d of %d look checks pass (%s)' % (N[0] - len(BAD), N[0], sys.argv[1]))
sys.exit(1 if BAD else 0)
