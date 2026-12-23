"""The held mouse (DisableCursor) in a WSL window (ISSUES 0089).

raylib's DisableCursor hides the pointer and puts it back in the middle all the time, so it can move forever. A Linux window under
Windows (WSLg) does not play along: the owner, 22 Dec: "the offsets are CRAZY and the camera cant be controlled". And DisableCursor
itself puts the mouse in the middle, which the first frame reads as a movement of half the window (400,225: the view swings away).

Here the pointer is only hidden, and how far it really went is counted. raylib is told that clean movement as its own mouse position
(an automation event: nothing moves on the screen), so GetMouseDelta, GetMousePosition and UpdateCamera all agree.
Near the edge the pointer is asked back to the middle; where Windows refuses that, holding it at the edge keeps turning.
XTALK_HARD_GRAB=1, or any system but WSL: raylib's own way.
"""
import os, platform
import raylib as rl
from raylib import ffi

SOFT = 'microsoft' in platform.release().lower() and not os.environ.get('XTALK_HARD_GRAB')
EDGE_TURN = 6                       # pixels a frame while the pointer is held at the edge (middle refused)
POSITION = 7                        # raylib's INPUT_MOUSE_POSITION event
warp = lambda x, y: rl.SetMousePosition(x, y)     # (the tests put their own here)
M = {}
LEVEL = [rl.LOG_INFO]               # the script's own xt3d_SetTraceLogLevel
OBEYS = [None]                      # does the pointer go where it is asked? learnt the first time it is tried


class Pointer:
    """No pointer at all (the X server's own XFixesHideCursor). raylib hides it by a see-through picture, which a Linux window under
    Windows may show as an arrow all the same (the owner, 22 Dec: core_input_mouse, H; ISSUES 0090; microsoft/wslg 376).
    It counts for every Linux window at once, so it is asked for only while the pointer is over ours, and ends with the program."""
    def __init__(self):
        self.off, self.x, self.dpy = False, None, None

    def open(self):
        import ctypes as C
        self.x = False
        try:
            x11, fix = C.CDLL('libX11.so.6'), C.CDLL('libXfixes.so.3')
            x11.XOpenDisplay.restype, x11.XDefaultRootWindow.restype = C.c_void_p, C.c_ulong
            d = x11.XOpenDisplay(None)
            a, b = C.c_int(), C.c_int()
            if d and fix.XFixesQueryExtension(C.c_void_p(d), C.byref(a), C.byref(b)):
                fix.XFixesQueryVersion(C.c_void_p(d), C.byref(a), C.byref(b))
                if a.value >= 4:                     # HideCursor came with version 4
                    self.dpy, self.root = C.c_void_p(d), C.c_ulong(x11.XDefaultRootWindow(C.c_void_p(d)))
                    self.x, self.fix = x11, fix
        except (OSError, AttributeError):
            pass

    def hide(self, off):
        if off == self.off:
            return
        if self.x is None:
            self.open()
        self.off = off
        if self.x:
            (self.fix.XFixesHideCursor if off else self.fix.XFixesShowCursor)(self.dpy, self.root)
            self.x.XFlush(self.dpy)


pointer = Pointer()


def reset():
    pointer.hide(False)
    M.update(on=False, v=(0, 0), last=None, wait=None, silent=0, still=None, seen=False)


reset()


def _read():
    p, d = rl.GetMousePosition(), rl.GetMouseDelta()
    return (int(p.x), int(p.y)), (int(p.x - d.x), int(p.y - d.y))


def _tell(xy):
    e = ffi.new('AutomationEvent *')
    e.type = POSITION
    e.params[0], e.params[1] = int(xy[0]), int(xy[1])
    rl.SetTraceLogLevel(rl.LOG_NONE)                 # raylib logs every such event: one line a frame
    rl.PlayAutomationEvent(e[0])
    rl.SetTraceLogLevel(LEVEL[0])


def _middle():
    return rl.GetScreenWidth() // 2, rl.GetScreenHeight() // 2


def hold():
    if M['on']:
        return
    M['still'] = _read()[1]         # no movement until the next frame's reading
    M.update(on=True, v=_middle(), last=None, wait=None, silent=0)
    rl.HideCursor()
    _tell(M['v'])


def let_go():
    if M['on']:
        M['still'] = _read()[1]
        M['on'] = False
        _tell(M['last'] or M['v'])  # where the real pointer is
    rl.ShowCursor()


def polled():
    """raylib has just read the mouse (the end of EndDrawing)"""
    pointer.hide(bool(rl.IsCursorHidden() and rl.IsCursorOnScreen() and rl.IsWindowFocused()))
    M['still'] = None
    cur, prev = _read()
    if not M['on']:
        if not M['seen'] and cur != (0, 0):          # the pointer comes in for the first time: raylib counts it from 0,0
            M['seen'] = True
            M['still'] = cur
        return
    dx = dy = 0
    w, h = rl.GetScreenWidth(), rl.GetScreenHeight()
    if cur != M['v']:                                # the real pointer moved: cur is where it is now
        M['seen'] = True
        a = M['last']
        if M['wait']:                                # asked back to the middle: did it go?
            c = _middle()
            if (cur[0] - c[0]) ** 2 + (cur[1] - c[1]) ** 2 < (cur[0] - a[0]) ** 2 + (cur[1] - a[1]) ** 2:
                a = c
                M['wait'], OBEYS[0] = None, True
            else:
                M['wait'] -= 1
                if M['wait'] == 0:
                    M['wait'], OBEYS[0] = None, OBEYS[0] or False     # one bad try after a good one: ask again
        if a is not None:
            dx, dy = cur[0] - a[0], cur[1] - a[1]
            if abs(dx) > w // 3 or abs(dy) > h // 3:     # it left the window and came in elsewhere: not a movement
                dx = dy = 0
        M['last'], M['silent'] = cur, 0
    else:
        M['silent'] += 1
    if M['last']:
        (x, y), e = M['last'], min(w, h) // 8
        if not (e < x < w - e and e < y < h - e):
            if OBEYS[0] is not False and not M['wait']:
                warp(*_middle())
                M['wait'] = 3
            elif OBEYS[0] is False or (OBEYS[0] is None and M['silent'] > 8):    # refused, or stuck at the edge and not known yet
                dx += EDGE_TURN * ((x >= w - e) - (x <= e))
                dy += EDGE_TURN * ((y >= h - e) - (y <= e))
    M['v'] = (M['v'][0] + dx, M['v'][1] + dy)
    _tell(M['v'])


class steady:
    """with steady(): raylib sees no movement in a frame whose movement is not the person's"""
    def __enter__(self):
        self.now = None
        if M['still'] is not None:
            self.now = _read()[0]
            _tell(_read()[1])

    def __exit__(self, *a):
        if self.now is not None:
            _tell(self.now)
