#!/usr/bin/env python3
"""The held mouse (xtalk/xt3d/mouse.py, ISSUES 0089), with a fake hand on a hidden window: .venv/bin/python -I tests/test_mouse.py"""
import os, sys
os.environ['WAYLAND_DISPLAY'] = 'no-wayland'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
import raylib as rl
from raylib import ffi
from xtalk import xt3d
from xtalk.xt3d import mouse
from fake_mouse import Hand
if not sys.platform.startswith('linux') or not os.environ.get('DISPLAY'):
    print('test_mouse: skipped (needs an X display)'); sys.exit(0)
E = xt3d.load()
E['xt3d_settraceloglevel']('5')
E['xt3d_inithidden']('800', '450', 'test_mouse')
mouse.SOFT = True
hand, bad = Hand(rl, ffi), []
P = {'x': 0, 'y': 0, 'obeys': True}


def check(name, got, want):
    if got != want:
        bad.append(name)
    print('%-62s %s' % (name, 'ok' if got == want else 'NOT OK: %r, wanted %r' % (got, want)))


def warp(x, y):                       # raylib believes it went; the desktop may not have moved it
    rl.SetMousePosition(x, y)
    if P['obeys']:
        P['x'], P['y'] = x, y


mouse.warp = warp


def delta():
    return tuple(int(float(v)) for v in E['xt3d_getmousedelta']().split(','))


def frame():
    E['xt3d_begindrawing'](); E['xt3d_enddrawing']()


def move(dx, dy):
    P['x'] = min(799, max(0, P['x'] + dx)); P['y'] = min(449, max(0, P['y'] + dy))
    hand.at(P['x'], P['y'])
    frame()
    return delta()


def start(x, y, obeys):
    E['xt3d_enablecursor'](); mouse.reset()
    P.update(x=x, y=y, obeys=obeys)
    mouse.OBEYS[0] = None
    E['xt3d_disablecursor']()


# the start: no swing away from what the camera looks at
start(700, 40, True)
cam = E['xt3d_cameracreate'](*'10 10 10 0 0 0 0 1 0 45 0'.split())
E['xt3d_updatecamera'](cam, '1')
check('the camera still looks at 0,0,0 after the first frame', [round(float(v), 3) for v in E['xt3d_cameraget'](cam).split(',')[3:6]], [0, 0, 0])
check('no movement on the first frame', delta(), (0, 0))
check('the first reading only says where the pointer is', move(3, 0), (0, 0))
check('still = no movement', (frame(), delta())[1], (0, 0))
for obeys in (True, False):
    w = 'the middle allowed' if obeys else 'the middle refused'
    start(400, 225, obeys)
    move(1, 0)
    seen = [move(7, 0) for i in range(300)]                 # far more than a window's width to the right
    check('%s: never more than the hand moved, never backwards' % w, all(0 <= d[0] <= 13 and d[1] == 0 for d in seen), True)
    check('%s: it goes on turning past the edge' % w, min(d[0] for d in seen[-50:]) >= 5, True)
    if obeys:
        check('%s: the whole way is counted' % w, sum(d[0] for d in seen), 2100)
    if not obeys:                     # a fast hand: at the edge in a few frames, then nothing more arrives
        start(400, 225, False)
        move(1, 0)
        fast = [move(90, 0) for i in range(60)]
        check('%s: a fast hand goes on turning too' % w, min(d[0] for d in fast[-20:]) >= 5, True)
    back = [move(-7, 0) for i in range(30)]
    check('%s: back turns back' % w, sum(d[0] for d in back) < -100, True)
start(400, 225, False)
for i in range(4):
    move(0, 2)
hand.at(780, 20); frame()
check('out of the window and in elsewhere is not a movement', delta()[0], 0)
E['xt3d_enablecursor']()
check('let go: no jump', delta(), (0, 0))
frame()
check('let go: the mouse is where the pointer is', E['xt3d_getmouseposition']().split(',')[:2], ['780', '20'])
# no pointer (0090): only while the script hides it and it is over our window
asked = []
class Over:                            # the real raylib, but the pointer is over the window or not as we say
    on = True
    def __getattr__(self, k):
        return {'IsCursorOnScreen': lambda: self.on, 'IsWindowFocused': lambda: True}.get(k) or getattr(rl, k)
over = mouse.rl = Over()
real, mouse.pointer.hide = mouse.pointer.hide, lambda off: asked.append(off)
def say(f):
    if f: E[f]()
    frame(); return asked[-1]
check('shown at the start', say(None), False)
check('HideCursor: no pointer', say('xt3d_hidecursor'), True)
over.on = False
check('it leaves our window: back for the others', say(None), False)
over.on = True
check('it comes back in: gone again', say(None), True)
check('ShowCursor: back', say('xt3d_showcursor'), False)
check('DisableCursor: no pointer', say('xt3d_disablecursor'), True)
check('EnableCursor: back', say('xt3d_enablecursor'), False)
del mouse.pointer.hide
mouse.pointer.hide(True); mouse.pointer.hide(False)     # the real requests, one moment
check('the window system knows the request', bool(mouse.pointer.x), True)
print('test_mouse: %s' % ('ALL OK' if not bad else '%d NOT OK' % len(bad)))
sys.exit(1 if bad else 0)
