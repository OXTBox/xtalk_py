"""A hand for a hidden raylib window: mouse movements sent to that window only (XSendEvent; WM_MOUSEMOVE on Windows). The real pointer is never touched.
GLFW and raylib read them as they read the owner's mouse, so mouse look is tested through the whole chain."""
import ctypes as C
import sys


class _Motion(C.Structure):
    _fields_ = [('type', C.c_int), ('serial', C.c_ulong), ('send_event', C.c_int), ('display', C.c_void_p), ('window', C.c_ulong),
                ('root', C.c_ulong), ('sub', C.c_ulong), ('time', C.c_ulong), ('x', C.c_int), ('y', C.c_int), ('xr', C.c_int),
                ('yr', C.c_int), ('state', C.c_uint), ('hint', C.c_char), ('same', C.c_int)]


class _Event(C.Union):
    _fields_ = [('m', _Motion), ('pad', C.c_long * 24)]


class Hand:
    def __init__(self, rl, ffi):
        if sys.platform == 'win32':
            self.win = int(ffi.cast('uintptr_t', rl.GetWindowHandle()))
            return
        self.x11 = C.CDLL('libX11.so.6')
        self.x11.XOpenDisplay.restype = C.c_void_p
        self.dpy = C.c_void_p(self.x11.XOpenDisplay(None))
        self.win = int(ffi.cast('unsigned long *', rl.GetWindowHandle())[0])

    def at(self, x, y):
        if sys.platform == 'win32':         # WM_MOUSEMOVE; while raylib holds the mouse it reads the hardware instead
            C.windll.user32.PostMessageW(C.c_void_p(self.win), 0x200, C.c_size_t(0), C.c_ssize_t(int(y) << 16 | int(x)))
            return
        e = _Event()
        e.m.type, e.m.window, e.m.x, e.m.y, e.m.same = 6, self.win, int(x), int(y), 1      # MotionNotify
        self.x11.XSendEvent(self.dpy, C.c_ulong(self.win), 0, C.c_long(1 << 6), C.byref(e))
        self.x11.XSync(self.dpy, 0)
