"""The stack window: raylib draws the card, ImGui the runtime panel (errors, answers). Needs .venv.

    .venv/bin/python -I tools/open_stack.py ~/projects/XTJSON/Game_card_reader_11_13_2025

Drawn: card colour; graphics (rectangle, roundrect, oval, line, polygon, curve, regular) with fill,
border and label; buttons (standard, rectangle, roundrect, transparent, checkbox, radio, menu kinds as
a plain button); fields (plain text, scroll, list hilite); scrollbars (track + thumb); images from the
harvest's assets. Styled text (htmlText runs: face, size, bold/italic, underline, strikeout, colours) and word wrap.
NOT drawn yet: players, widgets, gradients, ink effects, rotated images.
"""
import json, math, os, platform, struct, time
from array import array
import pyray as rl
from imgui_bundle import imgui
from .host import canon
from ..values import to_num
from .styled import COLOR_NAMES, PLAIN
from . import styled

FONT_DIRS = ['/mnt/c/Windows/Fonts', '/usr/share/fonts/truetype/dejavu']
FAMILIES = {   # face -> (regular, bold, italic, bold italic) files in the Windows fonts folder
    'segoe ui': ('segoeui', 'segoeuib', 'segoeuii', 'segoeuiz'), 'arial': ('arial', 'arialbd', 'ariali', 'arialbi'),
    'consolas': ('consola', 'consolab', 'consolai', 'consolaz'), 'courier new': ('cour', 'courbd', 'couri', 'courbi'),
    'times new roman': ('times', 'timesbd', 'timesi', 'timesbi'), 'verdana': ('verdana', 'verdanab', 'verdanai', 'verdanaz'),
    'georgia': ('georgia', 'georgiab', 'georgiai', 'georgiaz'), 'tahoma': ('tahoma', 'tahomabd', 'tahoma', 'tahomabd')}
ALIASES = {'': 'segoe ui', 'lucida grande': 'segoe ui', 'helvetica': 'arial', 'geneva': 'verdana',
           'courier': 'courier new', 'monaco': 'consolas', 'times': 'times new roman', 'menlo': 'consolas'}
CODEPOINTS = list(range(32, 127)) + list(range(160, 384)) + list(range(0x2010, 0x2040)) + [0x20AC, 0x2122, 0x2190,
              0x2191, 0x2192, 0x2193, 0x2022, 0x2026]
CODEPOINT_SET = frozenset(CODEPOINTS)
NAMES = {k: v for k, v in COLOR_NAMES.items()}
RUN_FILES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'run_files')
WINDOWS_FILE = os.path.join(RUN_FILES, 'windows.json')     # per stack: scale, place, size (docs/WINDOW_RULES.md)
SCALE_FILE = os.path.join(RUN_FILES, 'window_scale.json')  # the scales before 27 Nov (read, no longer written)
SCALE_MIN, SCALE_MAX, SCALE_STEP = 0.5, 3.0, 0.05
OPEN_AT = (200, 32)       # owner rule: a stack opens with its topLeft at 200,32 (screen units, his screenRect 1536x864)
TASKBAR = 48              # screen units kept free at the bottom of the screen (the Windows taskbar)
TITLE_BAR = 32            # pixels of window frame above the card (WSLg's title bar): kept on the screen
GRIP = 14                 # the resize grip in the lower-right corner, in pixels


FONTS_FILE = os.path.join(RUN_FILES, 'fonts.json')
_FONTS = None


def font_family(path):
    """(family name, regular / bold / italic / bold italic as 0..3) a font file says it is (its name table); None"""
    with open(path, 'rb') as f:
        head = f.read(12)
        at = 0
        if head[:4] == b'ttcf':                   # several faces in one file: the first
            at = struct.unpack('>I', f.read(4))[0]
            f.seek(at)
            head = f.read(12)
        tables = f.read(16 * struct.unpack('>H', head[4:6])[0])
        for i in range(0, len(tables), 16):
            if tables[i:i + 4] == b'name':
                off, size = struct.unpack('>II', tables[i + 8:i + 16])
                f.seek(off)
                t = f.read(size)
                break
        else:
            return None
    n, base = struct.unpack('>HH', t[2:6])
    got = {}
    for i in range(6, 6 + 12 * n, 12):
        plat, _, lang, what, size, off = struct.unpack('>6H', t[i:i + 12])
        if what in (1, 2):
            s = t[base + off:base + off + size].decode('utf-16-be' if plat != 1 else 'latin-1', 'replace')
            if what not in got or (plat == 3 and lang == 0x409):      # the English name Windows shows
                got[what] = s
    if not got.get(1):
        return None
    style = got.get(2, '').lower()
    return got[1], ('bold' in style) + 2 * ('italic' in style or 'oblique' in style)


def font_box(path):
    """(ascent, ascent + descent) of a font file, as parts of the text size. raylib scales a font so that this whole box is the
    height asked for; LiveCode's textSize is the size itself (the em)"""
    with open(path, 'rb') as f:
        head, at = f.read(12), 0
        if head[:4] == b'ttcf':
            f.seek(12)
            at = struct.unpack('>I', f.read(4))[0]
            f.seek(at)
            head = f.read(12)
        t = {}
        for _ in range(struct.unpack('>H', head[4:6])[0]):
            k, _, off, _ = struct.unpack('>4sIII', f.read(16))
            t[k] = off
        f.seek(t[b'head'] + 18)
        em = struct.unpack('>H', f.read(2))[0]
        f.seek(t[b'hhea'] + 4)
        up, down = struct.unpack('>hh', f.read(4))
    return up / em, (up - down) / em


def all_fonts():
    """every family in the font folders: lower case name -> [name, regular file, bold, italic, bold italic] (a face that is not
    there: the regular). Read once (a second or two over /mnt/c) and kept in run_files/fonts.json until a folder changes"""
    global _FONTS
    if _FONTS is not None:
        return _FONTS
    stamp = [[d, os.path.getmtime(d)] for d in FONT_DIRS if os.path.isdir(d)]
    kept = _read_json(FONTS_FILE)
    if isinstance(kept, dict) and kept.get('stamp') == stamp:
        _FONTS = kept['fonts']
        return _FONTS
    out = {}
    for d, _ in stamp:
        for f in sorted(os.listdir(d)):
            if not f.lower().endswith(('.ttf', '.otf', '.ttc')):
                continue
            path = os.path.join(d, f)
            try:
                got = font_family(path)
            except (OSError, struct.error, IndexError):
                got = None
            if got:
                fam = out.setdefault(got[0].lower(), [got[0], None, None, None, None])
                fam[1 + got[1]] = fam[1 + got[1]] or path
    for fam in out.values():
        some = fam[1] or next(p for p in fam[1:] if p)
        fam[1:] = [p or some for p in fam[1:]]
    _FONTS = out
    try:
        os.makedirs(RUN_FILES, exist_ok=True)
        tmp = '%s.%d' % (FONTS_FILE, os.getpid())
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'stamp': stamp, 'fonts': out}, f)
        os.replace(tmp, FONTS_FILE)               # several windows may start at once
    except OSError:
        pass
    return out


def font_names():
    """the fontNames: every family on this computer, a name a line"""
    return '\n'.join(sorted((f[0] for f in all_fonts().values()), key=str.lower))


def windows_scale():
    """Windows' display scaling (Settings > Display > Scale: 125% -> 1.25). LiveCode on Windows draws at it;
    WSLg draws our window at one pixel a unit (measured 26 Nov: monitor 1920x1080, window DPI 1.0), so
    without our own scale a Python window is smaller than the same stack in LiveCode"""
    if not hasattr(windows_scale, 'v'):
        windows_scale.v = 1.0
        try:
            import subprocess
            out = subprocess.run(['reg.exe', 'query', r'HKCU\Control Panel\Desktop\WindowMetrics', '/v', 'AppliedDPI'],
                                 capture_output=True, text=True, timeout=10, cwd='/mnt/c').stdout
            dpi = int(out.split('REG_DWORD')[1].split()[0], 16)
            if 72 <= dpi <= 480:
                windows_scale.v = dpi / 96
        except Exception:
            pass
    return windows_scale.v


def _read_json(path):
    try:
        import json
        with open(path) as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def remembered_windows():
    """run_files/windows.json: stack name (lower case) -> {"scale", "left", "top", "width", "height"}"""
    return _read_json(WINDOWS_FILE)


def remember_window(key, **values):
    """keep these values for the stack's window (the others stay); XTALK_NO_REMEMBER=1: nothing is kept"""
    if os.environ.get('XTALK_NO_REMEMBER'):
        return
    import json
    saved = remembered_windows()
    rec = saved.get(str(key).lower())
    rec = dict(rec) if isinstance(rec, dict) else {}
    rec.update(values)
    saved[str(key).lower()] = rec
    try:
        os.makedirs(RUN_FILES, exist_ok=True)
        tmp = WINDOWS_FILE + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(saved, f, indent=1, sort_keys=True)
        os.replace(tmp, WINDOWS_FILE)
    except OSError:
        pass


def remembered_scales():
    """stack name -> scale: windows.json, over the older window_scale.json"""
    out = dict(_read_json(SCALE_FILE))
    for k, rec in remembered_windows().items():
        if isinstance(rec, dict) and 'scale' in rec:
            out[k] = rec['scale']
    return out


def window_scale(stack_name):
    """the scale a real window opens at: XTALK_SCALE, else the one remembered for this stack (Ctrl + / -),
    else the one remembered for every stack ('*'), else Windows' own scaling"""
    try:
        return max(SCALE_MIN, min(SCALE_MAX, float(os.environ['XTALK_SCALE'])))
    except (KeyError, ValueError):
        pass
    saved = remembered_scales()
    for k in (str(stack_name).lower(), '*'):
        try:
            return max(SCALE_MIN, min(SCALE_MAX, float(saved[k])))
        except (KeyError, ValueError, TypeError):
            pass
    return windows_scale()


def remember_scale(stack_name, s):
    remember_window(stack_name, scale=s)


_RGB = {}            # colour text -> (red, green, blue)


def colour(v, default=None):
    """a LiveCode colour (r,g,b text, [r,g,b], name or #hex) -> rl.Color, or default"""
    if isinstance(default, tuple):
        default = rl.Color(*default)         # raylib's named colours (BLACK) are plain tuples
    if v is None or v == '':
        return default
    if isinstance(v, (list, tuple)):
        rgb = v
    elif v in _RGB:
        rgb = _RGB[v]
    else:
        t = str(v).strip().lower()
        if t.startswith('#') and len(t) == 7:
            rgb = (int(t[1:3], 16), int(t[3:5], 16), int(t[5:7], 16))
        elif ',' in t:
            rgb = [int(float(x)) for x in t.split(',')[:3]]
        else:
            rgb = NAMES.get(t.replace(' ', ''))
            if rgb is None:
                return default
        if len(_RGB) < 5000:
            _RGB[v] = rgb
    return rl.Color(int(rgb[0]), int(rgb[1]), int(rgb[2]), 255)


class View:
    def __init__(self, rt, hidden=False, pos=OPEN_AT, scale=1.0, show_after_open=False, rules=None, key=None):
        """scale: our own scaleFactor (owner 26 Nov, x1-00: \"so I can read it\"). Everything is drawn that much
        bigger with sharp text; the scripts never see it (rects, the mouseLoc, the screenRect stay in units).
        rules: the window rules of docs/WINDOW_RULES.md (place, fit, resize, closeStackRequest, remembered place
        and size); on for a real window, off for a hidden one (checks keep their old, fixed window) unless asked.
        key: the name its place and size are remembered under (default: the name of the stack shown first)"""
        self.rt = rt
        st = rt.default_stack
        w, h = st.size if st.size else (st.width, st.height)
        self.base_size = (int(w), int(h))
        self.scale = max(SCALE_MIN, min(SCALE_MAX, float(scale)))
        self.on_scale = None           # called with the new scale after Ctrl + / - / 0 (open_stack remembers it)
        rl.set_trace_log_level(rl.LOG_WARNING)
        # show_after_open (owner 27 Nov: "poor application presentation"): the window stays hidden while the
        # stack's open messages run (the Library's Play makes the game's stack and sets its size then), and
        # appears once, at its final size and place; a dialog or menu during opening shows it at once
        self.pos = tuple(pos)          # where it opens (screen units) when no place is remembered
        self.unshown = bool(show_after_open) and not hidden
        self.rules = (not hidden) if rules is None else bool(rules)
        self.remember = self.rules and not hidden
        self.key = key
        self.esc_frees = False         # play mode: Escape frees the mouse and keys (and again takes them back)
        self.placed = False            # the rules placed it (at reveal, or at once for a window shown at once)
        self.place = tuple(pos)        # its place now, screen units (the stack's topLeft)
        self.place_px = None           # the same in pixels (floats: a dragged window's place does not drift)
        self.reported, self.quiet = None, 0    # where the window system last said it is; frames to not listen
        self.limits_px = None          # (min w, min h, max w, max h, resizable) as last given to the window
        self.gripping = None           # dragging the lower-right grip: (mouse at the start, size at the start)
        self.close_asked = self.close_done = 0   # close-box clicks seen / answered with closeStackRequest
        self.force_close = False       # a second click while the first was not answered yet: it closes
        flags = 0
        if hidden or self.unshown:
            flags |= rl.FLAG_WINDOW_HIDDEN
        if self.rules and self.resizable():
            flags |= rl.FLAG_WINDOW_RESIZABLE
        if flags:
            rl.set_config_flags(flags)
        rl.init_window(*self.scaled_size(), st.props.get('title') or st.name)
        self.last_px = self.scaled_size()      # the size we last gave the window (a different one = the owner's drag)
        if not hidden and not self.unshown and not self.rules:
            rl.set_window_position(int(pos[0] * self.scale), int(pos[1] * self.scale))
        elif not hidden and not self.unshown:  # shown at once (the xt3d play window): at its place now, so it does
            ws = windows_scale()               # not sit elsewhere while the engine loads; fitted at its first frame
            rl.set_window_position(int(pos[0] * ws), int(pos[1] * ws))
        rl.set_exit_key(0)
        rl.set_target_fps(60)
        try:                           # xt3d scripts draw with this window; their CloseWindow must not close it
            from ..xt3d import helpers as xt3d_helpers
            xt3d_helpers.HOST['view'] = self
        except ImportError:
            pass
        self.fonts = {}
        self.errors_saved = 0          # save_errors()
        self.line_strips = {}          # id(graphic) -> (its points, thickness, corners): draw_lines()
        self.marker_runs = {}          # markerPoints text -> its lines: draw_markers()
        self.symbol_fonts = {}         # letter height -> (font, the signs in it): symbols()
        self.boxes = {}                # texture id -> font_box, the fonts other than Segoe UI
        self.pictures = {}             # id(image) -> (its Picture, the frame, the texture)
        self.textures = {}
        self.icons = {}                # (stack, icon value) -> the image it names
        self.pixels = {}               # id(image) -> (its imageData text, texture): pictures set by script
        self.menu = None               # a menu being shown: {'items', 'x', 'y', 'pick', 'opened', 'done'}
        self.dialog = None             # an answer/ask being shown
        self.down_on = None
        self.panel = True
        rt.measure = lambda o, s, st=None: self.measure(o, s, None, st)   # the layout measures with the real fonts
        rt.measure_key = 'font'
        rt.on_clipboard_get = lambda: rl.get_clipboard_text() or ''
        rt.on_clipboard_set = lambda t: rl.set_clipboard_text(t)
        self.clip = None               # the group a control is being cut to: draw_clipped()
        self.cursor_hidden = False
        self.captured, self.vmouse, self.last_real = False, (0, 0), (0, 0)
        self.warped = None             # where the scripts last put the mouse while lockCursor was true (mouse look)
        # soft grab (WSL): raylib's disable_cursor needs the pointer warped back each frame, which WSLg does not
        # allow; instead the movement of the real pointer is counted (no grab; XTALK_HARD_GRAB=1 for the old way)
        self.soft_grab = 'microsoft' in platform.release().lower() and not os.environ.get('XTALK_HARD_GRAB')
        self.other_down = {}           # right / middle button: the object it went down on
        self.look = {'right presses': 0, 'grabs': 0, 'moved x': 0, 'moved y': 0, 'frames grabbed': 0, 'recentre failed': 0}
        try:                           # soft grab: the pointer's movement times this (owner 25 Nov: not sensitive enough)
            self.look_speed = float(os.environ.get('XTALK_LOOK_SPEED', '2'))
        except ValueError:
            self.look_speed = 2.0
        self.settle = 0                # frames to wait after moving the pointer back (WSL moves it late)
        self.recentre = True           # soft grab: put the hidden pointer back in the middle each frame (off if WSL refuses)
        self.on_close = None           # play mode: called the moment the close box is clicked (it ends the program)
        self.freed = False
        if not hidden:                 # a hidden (test) window never moves the real mouse
            rt.window_pos = tuple(pos)
            rt.on_warp = self.warp
        imgui.create_context()
        imgui.get_io().set_ini_filename('')
        imgui.backends.opengl3_init('#version 330')
        self.imgui_scale = 1.0
        self.scale_imgui()
        from .effects import Effects
        self.fx = Effects(self)        # graphic effects (glow, shadow: x1-09); nothing is made for a stack without
        self.fx_origin = None          # drawing an object's shape for its effect: the texture's corner, in units
        self.fx_ready = False          # the effect textures were made this frame (the idle picture makes them first)

    # ------------------------------------------------------------ scale
    def scaled_size(self):
        return int(round(self.base_size[0] * self.scale)), int(round(self.base_size[1] * self.scale))

    def scale_imgui(self):
        """menus, dialogs and the runtime panel grow with the window (ImGui draws its font at the size, sharp)"""
        style = imgui.get_style()
        if not hasattr(self, 'imgui_base'):    # its sizes at scale 1: scaling step on step rounds them away
            self.imgui_base = {}
            for k in dir(style):
                if k.startswith('_') or k in ('font_scale_main', 'font_scale_dpi', 'mouse_cursor_scale', 'alpha'):
                    continue
                v = getattr(style, k, None)
                if isinstance(v, float):
                    self.imgui_base[k] = v
                elif isinstance(v, imgui.ImVec2):
                    self.imgui_base[k] = imgui.ImVec2(v.x, v.y)
        for k, v in self.imgui_base.items():
            setattr(style, k, imgui.ImVec2(v.x, v.y) if isinstance(v, imgui.ImVec2) else v)
        style.scale_all_sizes(self.scale)
        style.font_scale_main = self.scale
        self.imgui_scale = self.scale

    def set_scale(self, s):
        """Ctrl + / Ctrl - / Ctrl 0: the window and everything in it bigger or smaller"""
        s = round(max(SCALE_MIN, min(SCALE_MAX, s)), 2)
        if s == self.scale:
            return
        self.scale = s
        for k in [k for k in self.fonts if len(k) == 3]:   # bigger letter sets made for the old scale
            rl.unload_font(self.fonts.pop(k))
        self.limits_px = None                  # the min and max sizes are in units: new pixels
        self.apply_limits()
        self.last_px = self.scaled_size()
        rl.set_window_size(*self.last_px)
        self.scale_imgui()
        self.cache_dirty = True
        self.wake()
        if self.on_scale is not None:
            self.on_scale(s)

    # ------------------------------------------------------------ the window rules (docs/WINDOW_RULES.md)
    def stack_num(self, p, default):
        try:
            return int(float(self.prop(self.rt.default_stack, p)))
        except (TypeError, ValueError):
            return default

    def resizable(self):
        """the owner may resize it: the stack's resizable (LiveCode's default true); never a play window"""
        return str(self.prop(self.rt.default_stack, 'resizable')).lower() != 'false' and not self.esc_frees

    def min_max(self):
        """the stack's minWidth, minHeight, maxWidth, maxHeight in units (LiveCode's defaults 32 and 65535)"""
        return (max(1, self.stack_num('minwidth', 32)), max(1, self.stack_num('minheight', 32)),
                self.stack_num('maxwidth', 65535), self.stack_num('maxheight', 65535))

    def apply_limits(self):
        """the window system gets the stack's min/max size (at the scale) and whether it may be resized;
        given again only when they change (the Library sets resizable false in its openStack)"""
        a, b, c, d = self.min_max()
        s = self.scale
        want = (int(round(a * s)), int(round(b * s)), int(round(c * s)), int(round(d * s)), self.resizable())
        if want == self.limits_px:
            return
        self.limits_px = want
        (rl.set_window_state if want[4] else rl.clear_window_state)(rl.FLAG_WINDOW_RESIZABLE)
        rl.set_window_min_size(want[0], want[1])
        rl.set_window_max_size(min(want[2], 16384), min(want[3], 16384))

    def clamp_units(self, w, h):
        a, b, c, d = self.min_max()
        return max(a, min(c, int(w))), max(b, min(d, int(h)))

    def screen_px(self):
        """the monitor in pixels (1920x1080 here); a hidden check: the same, fixed"""
        try:
            m = rl.get_current_monitor()
            w, h = rl.get_monitor_width(m), rl.get_monitor_height(m)
            if w > 0 and h > 0:
                return w, h
        except Exception:
            pass
        return 1920, 1080

    def resize_units(self, w, h, by_owner=False):
        """the stack and the window to w x h units (top-left kept), resizeStack to its card. by_owner: he
        dragged the window to that size (it is that size already, unless the min/max size held it)"""
        st = self.rt.default_stack
        held = self.clamp_units(w, h) != (int(w), int(h))
        w, h = self.clamp_units(w, h)
        old = list(st.rect)
        st.rect = [old[0], old[1], old[0] + w, old[1] + h]
        self.base_size = (w, h)
        if held or not by_owner:               # his drag at 1.25: 1003 px is 802 units is 1002 px; left as he made it
            self.last_px = self.scaled_size()
            rl.set_window_size(*self.last_px)
        self.cache_dirty = True
        self.wake()
        self.rt.host.stack_resized(st, old)

    def fit(self, left, top):
        """a place (screen units) where the whole window is on the screen, clear of the taskbar: moved left/up
        first; a stack still too big that may be resized is made smaller (not under its minimum)"""
        ws = windows_scale()
        sw, sh = self.screen_px()
        bottom = sh - TASKBAR * ws
        w, h = self.scaled_size()
        x, y = left * ws, top * ws
        x = max(0, min(x, sw - w))
        y = max(TITLE_BAR, min(y, bottom - h))
        if self.resizable() and (x + w > sw or y + h > bottom):
            nw = min(self.base_size[0], int((sw - x) / self.scale))
            nh = min(self.base_size[1], int((bottom - y) / self.scale))
            self.resize_units(nw, nh)
        return x / ws, y / ws

    def place_window(self, show=False):
        """the rules' opening: its remembered place and size (else 200,32 and its own size), fitted to the
        screen; show: it was hidden while the stack opened, it appears there now (show_after_open)"""
        st = self.rt.default_stack
        if self.key is None:
            self.key = st.name
        rec = remembered_windows().get(str(self.key).lower()) if self.remember else None
        left, top = self.pos
        if isinstance(rec, dict):
            try:
                left, top = float(rec['left']), float(rec['top'])
            except (KeyError, TypeError, ValueError):
                pass
            try:
                if self.resizable():
                    w, h = int(rec['width']), int(rec['height'])
                    if (w, h) != self.base_size:
                        self.resize_units(w, h)
            except (KeyError, TypeError, ValueError):
                pass
        self.apply_limits()
        left, top = self.fit(left, top)
        self.move_to(left, top)
        self.placed = True
        self.shown_stack = st
        if not show:
            return
        x, y = int(self.place_px[0]), int(self.place_px[1])
        rl.clear_window_state(rl.FLAG_WINDOW_HIDDEN)
        # the window system places a window as it is shown (owner 27 Nov: it landed near 800,300): put it at
        # its place again once it is on screen, until it is there (a few tries, ~0.2 s at most)
        for _ in range(20):
            rl.poll_input_events()
            rl.set_window_position(x, y)
            q = rl.get_window_position()
            if abs(int(q.x) - x) <= 1 and abs(int(q.y) - y) <= 40:
                break
            time.sleep(0.01)
        self.reported, self.quiet = None, 10
        if os.environ.get('XTALK_DEBUG_PLACE'):
            q = rl.get_window_position()
            print('placed at', int(q.x), int(q.y), 'wanted', x, y, flush=True)

    def move_to(self, left, top):
        """the window to left,top (screen units); the stack's rect says so (scripts read where it is)"""
        ws = windows_scale()
        self.place_px = (left * ws, top * ws)
        self.set_place(left, top)
        rl.set_window_position(int(self.place_px[0]), int(self.place_px[1]))
        self.reported, self.quiet = None, 10   # the window system moves it late: its next reports are ours

    def set_place(self, left, top):
        st = self.rt.default_stack
        left, top = int(round(left)), int(round(top))
        self.place = (left, top)
        w, h = st.width, st.height
        st.rect = [left, top, left + w, top + h]
        self.rt.window_pos = self.place

    def follow_window(self):
        """each frame, a placed window: the owner moved it (its stack's topLeft follows) or resized it
        (the stack's size follows, held to its min/max size, resizeStack); a script moved the stack (the
        window follows); another stack shown in the window takes the window's place"""
        st = self.rt.default_stack
        if st is not getattr(self, 'shown_stack', None):
            self.shown_stack = st
            self.limits_px = None
            self.set_place(*self.place)
        elif (st.rect[0], st.rect[1]) != self.place:
            self.move_to(st.rect[0], st.rect[1])
        self.apply_limits()
        q = rl.get_window_position()
        q = (q.x, q.y)
        if self.quiet > 0:
            self.quiet -= 1
            self.reported = q
        elif self.reported is None:
            self.reported = q
        elif q != self.reported:
            ws = windows_scale()
            self.place_px = (self.place_px[0] + q[0] - self.reported[0], self.place_px[1] + q[1] - self.reported[1])
            self.reported = q
            self.set_place(self.place_px[0] / ws, self.place_px[1] / ws)
        px = (rl.get_screen_width(), rl.get_screen_height())
        if px != self.last_px and px[0] > 0 and px[1] > 0:
            self.last_px = px
            units = (int(round(px[0] / self.scale)), int(round(px[1] / self.scale)))
            if units != self.base_size:
                self.resize_units(*units, by_owner=True)

    def grip_on(self):
        return (self.rules and self.placed and not self.captured and not self.esc_frees and self.menu is None
                and self.dialog is None and self.limits_px is not None and self.limits_px[4])

    def in_grip(self, m):
        w, h = rl.get_screen_width(), rl.get_screen_height()
        return m.x >= w - GRIP and m.y >= h - GRIP

    def grip(self):
        """the lower-right corner: a drag there resizes the window (whatever the window system's frame does).
        True while it has the mouse (the card gets no mouseDown for it)"""
        m = rl.get_mouse_position()
        if self.gripping is not None:
            if not rl.is_mouse_button_down(0):
                self.gripping = None
                return True
            (mx, my), (w0, h0) = self.gripping
            w = int(round((w0 + m.x - mx) / self.scale))
            h = int(round((h0 + m.y - my) / self.scale))
            if self.clamp_units(w, h) != self.base_size:
                self.resize_units(w, h)
            return True
        if rl.is_mouse_button_pressed(0) and self.grip_on() and self.in_grip(m):
            self.gripping = ((m.x, m.y), self.last_px)
            return True
        return False

    def draw_grip(self):
        """three short lines in the lower-right corner, as Windows draws its size grip"""
        w, h = rl.get_screen_width(), rl.get_screen_height()
        col = rl.Color(128, 128, 128, 200)
        for i in (4, 8, 12):
            rl.draw_line_ex(rl.Vector2(w - i, h - 1), rl.Vector2(w - 1, h - i), 1.5, col)

    def close_request(self):
        """the close box: closeStackRequest to the shown stack's card (LIB_ALPHA rule 12b: its handler sets
        destroyStack and closes the mainStack). Passed, or no handler: the stack closes. Not passed and not
        closed by the handler: the window stays (as in LiveCode)"""
        rt = self.rt
        st = rt.default_stack
        self.save_window()
        if hasattr(rt, 'log_clicks'):
            rt.log_clicks.append('close box')
        took = rt.handled(st.current, 'closeStackRequest') if st.current is not None else False
        if rt.closed or took:
            return
        rt.host.close_stack_obj(st)

    def save_window(self):
        """remember its place (and its size, for a stack that may be resized) for the next opening"""
        if not (self.remember and self.placed):
            return
        rec = {'left': self.place[0], 'top': self.place[1]}
        if self.resizable():
            rec['width'], rec['height'] = self.base_size
        remember_window(self.key, **rec)

    def mouse_units(self):
        """the real pointer in the window -> the card's units"""
        m = rl.get_mouse_position()
        return m.x / self.scale, m.y / self.scale

    def scissor(self, x, y, w, h):
        """clip to a card rect (scissors work in real pixels: the scale's matrix does not reach them)"""
        s = self.scale
        if self.clip is not None:               # inside a group that cuts off (draw_clipped): the room both leave
            l, t, r, b = self.clip
            x1, y1 = min(x + w, r), min(y + h, b)
            x, y = max(x, l), max(y, t)
            w, h = x1 - x, y1 - y
        if self.off is not None:                # inside a floating window: its corner
            x, y = x + self.off[0], y + self.off[1]
        if self.fx_origin is not None:          # inside an effect's shape texture: from its corner
            x, y = x - self.fx_origin[0], y - self.fx_origin[1]
        if s == 1:
            rl.begin_scissor_mode(int(x), int(y), max(0, int(w)), max(0, int(h)))
            return
        x0, y0 = math.floor(x * s), math.floor(y * s)     # edges rounded outward: truncating the top and the
        x1, y1 = math.ceil((x + w) * s), math.ceil((y + h) * s)   # height cut the last row's descenders
        rl.begin_scissor_mode(x0, y0, max(0, x1 - x0), max(0, y1 - y0))

    # ------------------------------------------------------------ helpers
    def capture(self):
        """set the cursor to none + set the lockCursor to true (Raycasting_101's mouse look): the window grabs
        the mouse (raylib disable_cursor: hidden, endless movement) and the scripts see a virtual mouseLoc that
        `set the screenMouseLoc` can put back in the middle. Under WSL a program may not move the real pointer,
        so this is the only way a mouse-look game works. The cursor back / lockCursor false lets it go."""
        rt = self.rt
        hide = str(rt.props.get('cursor', '')).lower() in ('none', '0')      # the constant none is 0
        locked = str(rt.props.get('lockcursor', '')).lower() == 'true'
        if not locked:
            self.warped = None
        # mouse look is lockCursor + either cursor none (Raycasting_101) or the mouse put back by script each
        # frame (uDead: lockCursor, then set the screenMouseLoc to the centre); Escape in play mode lets it go
        want = locked and (hide or self.warped is not None) and not self.freed and not self.game_paused()
        if want and not self.captured:
            m = rl.get_mouse_position()
            self.last_real = (m.x, m.y)
            self.vmouse = self.warped if self.warped is not None else self.mouse_units()   # no jump on the first frame
            if not self.soft_grab:
                rl.disable_cursor()
            else:
                rl.hide_cursor()              # hidden while it looks; put back in the middle each frame (below)
                self.cursor_hidden = True
                self.settle = 0
            self.captured = True
            self.look['grabs'] += 1
        elif not want and self.captured:
            if not self.soft_grab:
                rl.enable_cursor()
            else:
                rl.show_cursor()
            self.captured = False
            self.cursor_hidden = False
        hide = hide and not self.freed and not self.game_paused()
        if not self.captured and hide != self.cursor_hidden:
            (rl.hide_cursor if hide else rl.show_cursor)()
            self.cursor_hidden = hide

    def game_paused(self):
        """the game is paused (the global bPaused, the pause screen up): the mouse is the player's, never grabbed"""
        return str(self.rt.G.get('bpaused', '')).lower() == 'true'

    def warp(self, x, y):
        """set the screenMouseLoc: x,y on the screen -> inside this window. While the mouse is grabbed the
        virtual mouse moves (always works); otherwise the real pointer is asked to move (WSL may ignore it)"""
        wx, wy = self.rt.window_pos
        if str(self.rt.props.get('lockcursor', '')).lower() == 'true':
            self.warped = (x - wx, y - wy)
            if not self.captured and not self.freed:
                self.capture()                # the grab starts now: the next read in this frame sees the warp
        if self.captured or self.freed:       # freed (Escape in play mode): the real pointer is his alone
            self.vmouse = (x - wx, y - wy)
            self.rt.mouse = (int(x - wx), int(y - wy))   # the mouseLoc changes at once (as in LiveCode)
            return
        rl.set_mouse_position(int((x - wx) * self.scale), int((y - wy) * self.scale))

    def font(self, o, size, st=None, drawn=1.0):
        """the font for o's text, or for a styled run st (its face and bold/italic over the field's). Its letters
        are made at twice the size, enough to stay sharp up to a scale of 1.5; drawn bigger than that, a bigger
        set is made for drawing (measuring keeps the first, so the text wraps the same at every scale)"""
        m = o.steady()
        k = (id(self), size, drawn, st)
        f = m.get(k)
        if f is None:
            f = m[k] = self._font(o, size, st, drawn)
        return f

    def _font(self, o, size, st, drawn):
        face = (st[1] if st and st[1] else None) or self.prop(o, 'textfont') or self.inherit(o, 'textFont') or ''
        flags = st[0] if st and st[0] else styled.flags_of(self.prop(o, 'textstyle') or self.inherit(o, 'textStyle') or '')
        face = str(face).lower().strip()
        which = ('bold' in flags) + 2 * ('italic' in flags)
        fam = FAMILIES.get(ALIASES.get(face, face))
        if fam is None and face in all_fonts():
            f = all_fonts()[face][1 + which]          # any other font of this computer: its whole path
        else:
            f = (fam or FAMILIES['segoe ui'])[which] + '.ttf'
        made = size * 2 if drawn <= 1.5 else int(math.ceil(size * 2 * drawn / 1.5))
        key = (f, size) if made == size * 2 else (f, size, made)
        if key not in self.fonts:
            path = next((os.path.join(d, f) for d in FONT_DIRS if os.path.exists(os.path.join(d, f))), None)
            if path is None and f != 'segoeui.ttf':
                path = next((os.path.join(d, x) for d in FONT_DIRS for x in ('segoeui.ttf', 'DejaVuSans.ttf')
                             if os.path.exists(os.path.join(d, x))), None)
            if path:
                cps = rl.ffi.new('int[]', CODEPOINTS)          # curly quotes, accents, the euro...
                rl.set_trace_log_level(rl.LOG_ERROR)   # a face lacks a few of the asked letters (Segoe: 11 of 375):
                self.fonts[key] = rl.load_font_ex(path, made, rl.ffi.cast('int *', cps), len(CODEPOINTS))
                rl.set_trace_log_level(rl.LOG_WARNING)  # raylib warns once per missing letter; they draw as a box
                if not os.path.basename(path).startswith('segoeui'):      # Segoe UI: 4/3, the box everything is laid out in
                    try:
                        self.boxes[self.fonts[key].texture.id] = font_box(path)
                    except (OSError, struct.error, KeyError):
                        pass
            else:
                self.fonts[key] = rl.get_font_default()
            rl.set_texture_filter(self.fonts[key].texture, rl.TEXTURE_FILTER_BILINEAR)
        return self.fonts[key]

    def inherit(self, o, key):
        return self.rt.inherit(o, key)

    SEGOE_UP = 1.079              # Segoe UI's ascent

    def size(self, o):
        try:
            return int(float(self.inherit(o, 'textSize') or 12))
        except ValueError:
            return 12

    SYMBOL_FILES = ('seguisym.ttf', 'DejaVuSans.ttf')

    def pieces(self, s):
        """s cut into (piece, is it signs the usual letters do not hold: stars, blocks, chess men...)"""
        out = []
        for ch in s:
            odd = ord(ch) > 383 and ord(ch) not in CODEPOINT_SET
            if out and out[-1][1] == odd:
                out[-1][0].append(ch)
            else:
                out.append(([ch], odd))
        return [(''.join(p), odd) for p, odd in out]

    def symbols(self, s, size):
        """the font for signs Arial and the others lack, as Windows takes them from Segoe UI Symbol (Comfy Games' stars,
        ISSUES 0086): made with the signs seen so far, made again when a new one comes. None: no such font here"""
        made = int(math.ceil(size * 2 * max(1.0, self.scale / 1.5)))
        f, have = self.symbol_fonts.get(made, (None, frozenset()))
        if not set(s) <= have:
            path = next((os.path.join(d, n) for n in self.SYMBOL_FILES for d in FONT_DIRS if os.path.exists(os.path.join(d, n))), None)
            if path is None:
                return None
            if f is not None:
                rl.rl_draw_render_batch_active()       # what was drawn with the old set goes out first
                rl.unload_font(f)
            have = have | set(s)
            cps = [63] + sorted(ord(c) for c in have)
            rl.set_trace_log_level(rl.LOG_ERROR)
            f = rl.load_font_ex(path, made, rl.ffi.cast('int *', rl.ffi.new('int[]', cps)), len(cps))
            rl.set_trace_log_level(rl.LOG_WARNING)
            rl.set_texture_filter(f.texture, rl.TEXTURE_FILTER_BILINEAR)
            self.symbol_fonts[made] = (f, have)
        return f

    def text(self, o, s, x, y, col, size=None, st=None):
        size = (st[2] if st and st[2] else None) or size or self.size(o)
        if not s.isascii() and any(odd for _, odd in self.pieces(s)):
            for p, odd in self.pieces(s):
                f = self.symbols(p, size) if odd else None
                if f is not None:
                    rl.draw_text_ex(f, p, rl.Vector2(x, y), size * 4 / 3, 0, col)
                    x += rl.measure_text_ex(f, p, size * 4 / 3, 0).x
                else:
                    self.plain_text(o, p, x, y, col, size, st)
                    x += self.plain_measure(o, p, size, st)
            return
        self.plain_text(o, s, x, y, col, size, st)

    def plain_text(self, o, s, x, y, col, size, st):
        f = self.font(o, size, st, self.scale)
        fm = self.font(o, size, st)
        px = size * 4 / 3
        if fm.texture.id in self.boxes:    # another font: its own height, on the line Segoe UI's letters stand on
            up, whole = self.boxes[fm.texture.id]
            px = size * whole
            y += (self.SEGOE_UP - up) * size
        if f is fm:
            rl.draw_text_ex(f, s, rl.Vector2(x, y), px, 0, col)
            return
        # scale over 1.5: the bigger letters, each placed where the measuring set puts it (its advances are
        # whole numbers at a smaller size: placed by the big set, a bold word ran into the next space)
        k = px / fm.baseSize
        for ch in s:
            cp = ord(ch)
            if ch not in ' \t':
                rl.draw_text_codepoint(f, cp, rl.Vector2(x, y), px, col)
            i = rl.get_glyph_index(fm, cp)
            g = fm.glyphs[i]
            x += (g.advanceX or (fm.recs[i].width + g.offsetX)) * k

    def measure(self, o, s, size=None, st=None):
        size = (st[2] if st and st[2] else None) or size or self.size(o)
        if not s.isascii() and any(odd for _, odd in self.pieces(s)):
            w = 0
            for p, odd in self.pieces(s):
                f = self.symbols(p, size) if odd else None
                w += rl.measure_text_ex(f, p, size * 4 / 3, 0).x if f is not None else self.plain_measure(o, p, size, st)
            return w
        return self.plain_measure(o, s, size, st)

    def plain_measure(self, o, s, size, st):
        f = self.font(o, size, st)
        return rl.measure_text_ex(f, s, size * (self.boxes[f.texture.id][1] if f.texture.id in self.boxes else 4 / 3), 0).x

    # raylib key -> LiveCode key code (as rawKeyDown and the keysDown give them; letters lower case; from memory,
    # not measured: these need a real keyboard)
    KEYCODES = ([(getattr(rl, 'KEY_%s' % c), ord(c.lower())) for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ']
                + [(getattr(rl, 'KEY_%s' % w), ord(d)) for w, d in zip(['ZERO', 'ONE', 'TWO', 'THREE', 'FOUR', 'FIVE',
                                                                         'SIX', 'SEVEN', 'EIGHT', 'NINE'], '0123456789')]
                + [(rl.KEY_SPACE, 32), (rl.KEY_LEFT, 65361), (rl.KEY_UP, 65362), (rl.KEY_RIGHT, 65363),
                   (rl.KEY_DOWN, 65364), (rl.KEY_LEFT_SHIFT, 65505), (rl.KEY_RIGHT_SHIFT, 65506),
                   (rl.KEY_LEFT_CONTROL, 65507), (rl.KEY_RIGHT_CONTROL, 65508), (rl.KEY_LEFT_ALT, 65513),
                   (rl.KEY_ENTER, 65293), (rl.KEY_ESCAPE, 65307), (rl.KEY_TAB, 65289), (rl.KEY_BACKSPACE, 65288),
                   (rl.KEY_GRAVE, 96)]
                + [(rl.KEY_F1 + n, 65470 + n) for n in range(12)])

    def prop(self, o, p):
        return self.rt.host.obj_prop(o, p.lower())

    def on(self, o, p):
        return self.prop(o, p) == 'true'

    # ------------------------------------------------------------ drawing
    def draw_card(self):
        st = self.rt.default_stack
        card = st.current
        fx = self.fx.refresh()             # the objects with a glow / shadow (none: nothing more is done)
        if fx and not self.fx_ready:
            self.fx.prepare()              # their textures, before the scale matrix (a texture pass resets it)
        self.fx_ready = False
        bg = colour(self.inherit(card, 'backgroundColor'), rl.Color(240, 240, 240, 255))
        rl.clear_background(bg)
        scaled = self.scale != 1
        if scaled:                         # one matrix: every object drawn in units, shown at the scale
            rl.rl_draw_render_batch_active()
            rl.rl_push_matrix()
            rl.rl_scalef(self.scale, self.scale, 1)
        if not fx:
            for o in card.flat():
                if o.type == 'group' or not self.rt._shown(o):
                    continue
                if o.parent.type == 'group' and self.group_clip(o):
                    self.draw_clipped(o)
                    continue
                getattr(self, 'draw_' + o.type, self.draw_other)(o)
        else:
            from .effects import UNDER, OVER
            for o in card.flat():
                if o.type == 'group' or not self.rt._shown(o):
                    continue
                has = id(o) in fx
                if not has and o.parent.type == 'group' and self.group_clip(o):
                    self.draw_clipped(o)
                    continue
                if has:
                    self.fx.draw(o, UNDER)
                getattr(self, 'draw_' + o.type, self.draw_other)(o)
                if has:
                    self.fx.draw(o, OVER)
        if scaled:
            rl.rl_draw_render_batch_active()
            rl.rl_pop_matrix()
        for f in self.rt.float_shown() if self.rt.floats else ():
            self.draw_float(f)
        if self.esc_frees:
            self.draw_escape_label()
        elif self.grip_on():
            self.draw_grip()

    off = None                  # where the floating window now being drawn is (draw_float)

    def draw_float(self, st):
        """a floating window (`palette stack X`): its card over ours, under a title bar with a close box"""
        rt, s = self.rt, self.scale
        x, y = st.float_at
        w, h, bar = st.width, st.height, rt.FLOAT_BAR
        rl.rl_draw_render_batch_active()
        rl.rl_push_matrix()
        rl.rl_scalef(s, s, 1)
        rl.draw_rectangle(int(x) - 1, int(y) - bar - 1, int(w) + 2, int(h) + bar + 2, rl.Color(110, 116, 130, 255))
        rl.draw_rectangle(int(x), int(y) - bar, int(w), bar, rl.Color(52, 58, 72, 255))
        rl.draw_rectangle(int(x), int(y), int(w), int(h), colour(self.inherit(st.current, 'backgroundColor'), rl.Color(240, 240, 240, 255)))
        rl.rl_translatef(x, y, 0)
        self.off = (x, y)
        try:
            title = str(self.prop(st, 'title') or st.name)
            white = rl.Color(225, 228, 235, 255)
            self.text(st.current, title, 8, -bar + 4, white, 12)
            c = w - bar / 2
            for d in (-1, 1):
                rl.draw_line_ex(rl.Vector2(c - 4, -bar / 2 - 4 * d), rl.Vector2(c + 4, -bar / 2 + 4 * d), 1.5, white)
            for o in st.current.flat():
                if o.type == 'group' or not rt._shown(o):
                    continue
                if o.parent.type == 'group' and self.group_clip(o):
                    self.draw_clipped(o)
                else:
                    getattr(self, 'draw_' + o.type, self.draw_other)(o)
        finally:
            self.off = None
            rl.rl_draw_render_batch_active()
            rl.rl_pop_matrix()

    def group_clip(self, o):
        """the room (left, top, right, bottom) a control in a group with lockLoc true may be drawn in, or None when it
        is all inside: a group shows nothing outside its rect. Not for groups without lockLoc: theirs grows with
        what is in them, which ours does not do yet (ISSUES 0093). A control with a graphic effect is not cut"""
        clip, g = None, o.parent
        while g is not None and g.type == 'group':
            if self.prop(g, 'lockLoc') == 'true':
                r = g.rect
                clip = tuple(r) if clip is None else (max(clip[0], r[0]), max(clip[1], r[1]), min(clip[2], r[2]), min(clip[3], r[3]))
            g = g.parent
        r = o.rect
        if clip is None or (r[0] >= clip[0] and r[1] >= clip[1] and r[2] <= clip[2] and r[3] <= clip[3]):
            return None
        return clip

    def draw_clipped(self, o):
        l, t, r, b = self.clip = self.group_clip(o)
        try:
            if r > l and b > t:
                self.scissor(l, t, r - l, b - t)
                getattr(self, 'draw_' + o.type, self.draw_other)(o)
                rl.end_scissor_mode()
        finally:
            self.clip = None

    def fronts_take(self, code):
        """play mode: Escape (or another key the View keeps) goes first to the front scripts only, as rawKeyDown
        reaches them first in LiveCode. True when one took it (did not pass it): GameNotes closing its box,
        whatever has the focus (a click on the card had taken it from the box, and Escape then freed the mouse
        instead, leaving the box up and the game paused: g1-02). Passed by them all: the View's, the game never
        sees it."""
        rt = self.rt
        fronts = [rt.ctx[id(x)] for x in rt.fronts if id(x) in rt.ctx]
        if not any('rawkeydown' in c.handlers for c in fronts):
            return False
        rt.engine_contexts = lambda o, f=fronts: f        # for this one message, the path is the front scripts
        try:
            return rt.handled(rt.default_stack.current, 'rawKeyDown', [str(code)])
        finally:
            del rt.engine_contexts

    def draw_escape_label(self):
        """play mode: a corner line that says whether the game has the mouse and keys"""
        if self.freed:
            t, bg = 'FREE: mouse and keys are yours.  Esc = back to the game', rl.Color(150, 30, 30, 230)
        else:
            t, bg = 'Esc = free the mouse', rl.Color(0, 0, 0, 140)
        w = rl.measure_text(t, 10)
        rl.draw_rectangle(rl.get_screen_width() - w - 12, 2, w + 10, 16, bg)
        rl.draw_text(t, rl.get_screen_width() - w - 7, 5, 10, rl.Color(255, 255, 255, 255))

    def rect(self, o):
        l, t, r, b = o.rect
        return rl.Rectangle(l, t, r - l, b - t)

    @staticmethod
    def fill_polygon(pts, fill):
        """fill a polygon (closed for you), even-odd like within(): one horizontal line per pixel row"""
        if len(pts) < 3:
            return
        edges = list(zip(pts, pts[1:] + pts[:1]))
        top, bottom = min(p[1] for p in pts), max(p[1] for p in pts)
        for y in range(int(top), int(bottom) + 1):
            yc = y + 0.5
            xs = sorted(x1 + (yc - y1) * (x2 - x1) / (y2 - y1) for (x1, y1), (x2, y2) in edges
                        if (y1 <= yc < y2) or (y2 <= yc < y1))
            for a, b in zip(xs[0::2], xs[1::2]):
                xa, xb = int(round(a)), int(round(b))
                if xb > xa:
                    rl.draw_rectangle(xa, y, xb - xa, 1, fill)

    def dash_pattern(self, o):
        """the dashes of a graphic ("2,5,10,20": 2 drawn, 5 left out, 10 drawn, 20 left out, again); empty or
        not numbers: a solid line"""
        t = str(self.prop(o, 'dashes') or '').strip()
        if not t:
            return None
        try:
            d = [float(x) for x in t.split(',') if x.strip()]
        except ValueError:
            return None
        if len(d) % 2:
            d = d + d                              # an odd list: on and off swap the second time round
        return d if d and sum(d) > 0 and all(x >= 0 for x in d) else None

    @staticmethod
    def draw_dashed(run, dashes, lw, col):
        """one stroke (connected points) drawn with a dash pattern; the pattern runs on over the corners
        (Thrmnlra's missile trails: Term.Path ... "2,5,10,20")"""
        i, left, on = 0, dashes[0], True
        for (x0, y0), (x1, y1) in zip(run, run[1:]):
            seg = math.hypot(x1 - x0, y1 - y0)
            pos = 0.0
            while pos < seg:
                step = min(left, seg - pos)
                if on and step > 0:
                    a, b = pos / seg, (pos + step) / seg
                    rl.draw_line_ex(rl.Vector2(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a),
                                    rl.Vector2(x0 + (x1 - x0) * b, y0 + (y1 - y0) * b), lw, col)
                pos += step
                left -= step
                if left <= 0:
                    i = (i + 1) % len(dashes)
                    left, on = dashes[i], not on

    def draw_lines(self, o, pts, lw, col):
        """many lines of one graphic in a single call (ISSUES 0104: the Face Studio's 3,500 small lines, one call each,
        took 16 ms of every frame). The corners are the ones DrawLineEx makes; they are kept until the graphic gets
        other points (always a new list, never changed in place) or another thickness"""
        c = self.line_strips.get(id(o))
        if c is None or c[0] is not pts or c[1] != lw:
            f = array('f')
            for a, b in zip(pts, pts[1:]):
                if a is None or b is None:
                    continue
                x0, y0, x1, y1 = a[0], a[1], b[0], b[1]
                dx, dy = x1 - x0, y1 - y0
                n = math.sqrt(dx * dx + dy * dy)
                if n <= 0:
                    continue
                k = lw / (2 * n)
                rx, ry = -k * dy, k * dx
                q = (x0 - rx, y0 - ry, x0 + rx, y0 + ry, x1 - rx, y1 - ry, x1 + rx, y1 + ry)
                if f:
                    f.extend(q[:2])                # its first and the last one's last corner twice: nothing is drawn
                f.extend(q + q[6:])                # between two lines, and every line starts at an even corner (its front)
            if len(self.line_strips) > 2000:       # graphics come and go in a game
                self.line_strips.clear()
            c = self.line_strips[id(o)] = (pts, lw, len(f) // 2, rl.ffi.cast('Vector2 *', rl.ffi.from_buffer(f)) if f else None, f)
        if c[2]:
            rl.draw_triangle_strip(c[3], c[2], col)

    def draw_markers(self, o, pts):
        """markerDrawn: the shape in markerPoints (offsets; an empty line lifts the pen) at every point of the graphic, its lines
        in the borderColor, markerLineSize thick, filled with the hiliteColor when markerFilled (LIB_SCREENS' snow, 23 Dec)"""
        text = str(self.prop(o, 'markerPoints') or '')
        runs = self.marker_runs.get(text)
        if runs is None:
            runs = [[]]
            for ln in text.replace(' / ', '\n').split('\n'):
                try:
                    x, y = [float(v) for v in ln.split(',')[:2]]
                    runs[-1].append((x, y))
                except ValueError:
                    runs.append([])
            runs = [r for r in runs if r]
            if len(self.marker_runs) > 200:
                self.marker_runs.clear()
            self.marker_runs[text] = runs
        try:
            lw = float(self.prop(o, 'markerLineSize') or 1)
        except ValueError:
            lw = 1.0
        line = colour(self.inherit(o, 'borderColor'), rl.BLACK)
        fill = colour(self.inherit(o, 'hiliteColor'), rl.BLACK) if self.on(o, 'markerFilled') else None
        for p in pts:
            if p is None:
                continue
            for r in runs:
                at = [(p[0] + x, p[1] + y) for x, y in r]
                if fill is not None and len(at) > 2:
                    self.fill_polygon(at, fill)
                if lw > 0:
                    for a, b in zip(at, at[1:]):
                        rl.draw_line_ex(a, b, lw, line)

    def draw_graphic(self, o):
        style = self.prop(o, 'style') or 'rectangle'
        fill = colour(self.inherit(o, 'backgroundColor'), rl.Color(240, 240, 240, 255))
        line = colour(self.inherit(o, 'foregroundColor'), rl.BLACK)
        ls = self.prop(o, 'lineSize')
        try:
            ls = 1.0 if ls is None or ls == '' else float(ls)
        except ValueError:
            ls = 1.0
        lw = max(1, int(ls))
        if ls <= 0:                               # lineSize 0: no border at all (LiveCode, measured 28 Nov)
            line = rl.Color(line.r, line.g, line.b, 0)
        if getattr(self, 'fx_origin', None) is None:
            # blendLevel: the graphic (and its effects, effects.blend_alpha) drawn translucent; not in an effect's
            # shape texture, whose alpha is the shape itself
            from .effects import blend_alpha
            fa = blend_alpha(self, o)
            if fa < 1.0:
                fill = rl.Color(fill.r, fill.g, fill.b, int(round(fill.a * fa)))
                line = rl.Color(line.r, line.g, line.b, int(round(line.a * fa)))
        filled = self.on(o, 'filled') or self.on(o, 'opaque')
        rc = self.rect(o)
        if style in ('rectangle', 'roundrect'):
            if style == 'roundrect':
                # roundRadius is the corner's diameter, held to half the width / height; default 15 (measured 26 Nov:
                # LiveCode's corners are ellipses min(r/2, w/2) x min(r/2, h/2); raylib's are circles of the smaller)
                try:
                    rr = float(self.prop(o, 'roundRadius') or 15)
                except ValueError:
                    rr = 15.0
                rnd = min(1.0, max(0.0, rr) / max(1, min(rc.width, rc.height)))
                if filled:
                    rl.draw_rectangle_rounded(rc, rnd, 8, fill)
                rl.draw_rectangle_rounded_lines_ex(rc, rnd, 8, lw, line)
            else:
                if filled:
                    rl.draw_rectangle_rec(rc, fill)
                rl.draw_rectangle_lines_ex(rc, lw, line)
        elif style == 'oval':
            cx, cy = rc.x + rc.width / 2, rc.y + rc.height / 2
            if filled:
                rl.draw_ellipse(int(cx), int(cy), rc.width / 2, rc.height / 2, fill)
            rl.draw_ellipse_lines(int(cx), int(cy), rc.width / 2, rc.height / 2, line)
        elif style in ('line', 'polygon', 'curve'):
            pts = o.points                        # no points: nothing to draw (ISSUES 0064, 0034: a glowing line
            if pts is None and style == 'line' and o.node.get('rect'):     # across the card); a harvested line without
                pts = [[o.rect[0], o.rect[1]], [o.rect[2], o.rect[3]]]     # its points: corner to corner
            pts = pts or []
            if style == 'polygon' and filled:
                self.fill_polygon([p for p in pts if p is not None], fill)
            run = []
            dashes = self.dash_pattern(o)
            whole = not dashes and len(pts) > 8
            if whole:
                self.draw_lines(o, pts, lw, line)
            for p in () if whole else pts + [None]:
                if p is None:
                    if dashes:
                        self.draw_dashed(run, dashes, lw, line)
                    else:
                        for a, b in zip(run, run[1:]):
                            rl.draw_line_ex(rl.Vector2(*a), rl.Vector2(*b), lw, line)
                    run = []
                else:
                    run.append(p)
            if pts and self.on(o, 'markerDrawn'):
                self.draw_markers(o, pts)
        elif style == 'regular':                  # the same corners as within() and LiveCode (angle turns them)
            pts = self.rt.host.regular(o)
            if filled:
                cx, cy = (o.rect[0] + o.rect[2]) // 2, (o.rect[1] + o.rect[3]) // 2
                for a, b in zip(pts, pts[1:]):        # clockwise on screen: raylib wants counter-clockwise
                    rl.draw_triangle(rl.Vector2(cx, cy), rl.Vector2(*b), rl.Vector2(*a), fill)
            for a, b in zip(pts, pts[1:]):
                rl.draw_line_ex(rl.Vector2(*a), rl.Vector2(*b), lw, line)
        if self.on(o, 'showName'):
            s = self.prop(o, 'label') or o.name
            self.text(o, s, rc.x + (rc.width - self.measure(o, s)) / 2, rc.y + (rc.height - self.size(o) * 4 / 3) / 2,
                      colour(self.inherit(o, 'foregroundColor'), rl.BLACK))

    def draw_tabs(self, o):
        """a tabbed button: a frame under a strip of tabs, the picked one lit and open to the frame"""
        rc = self.rect(o)
        fg = colour(self.inherit(o, 'foregroundColor'), rl.BLACK)
        line = colour(self.inherit(o, 'borderColor'), rl.Color(173, 173, 173, 255))
        light = lambda c: c.r * 0.3 + c.g * 0.59 + c.b * 0.11
        if light(fg) < 100 and light(colour(self.inherit(o.card, 'backgroundColor'), rl.WHITE)) < 100:
            fg = rl.Color(235, 235, 235, 255)     # black words on a dark card: Windows gives its tabs a light face of their own
        boxes, h = self.rt.tab_boxes(o)
        try:
            at = int(float(self.prop(o, 'menuhistory') or 1))
        except ValueError:
            at = 1
        dx = rc.x - o.rect[0]
        body = rl.Rectangle(rc.x, rc.y + h, rc.width, rc.height - h)
        if self.on(o, 'opaque') and self.own_back(o):
            rl.draw_rectangle_rec(body, colour(self.own_back(o), rl.BLANK))
        rl.draw_rectangle_lines_ex(body, 1, line)
        for i, (s, a, b) in enumerate(boxes, 1):
            r = rl.Rectangle(a + dx, rc.y, b - a + 1, h + 1)
            if i == at:
                rl.draw_rectangle_rec(r, rl.fade(colour(self.inherit(o, 'hiliteColor'), rl.Color(0, 120, 215, 255)), 0.55))
            rl.draw_rectangle_lines_ex(r, 1, line)
            self.text(o, s, r.x + 8, rc.y + 4, fg if i == at else rl.fade(fg, 0.75))

    def draw_button(self, o):
        if self.rt.is_tabs(o):
            self.draw_tabs(o)
            return
        style = self.prop(o, 'style') or 'standard'
        rc = self.rect(o)
        lit = self.on(o, 'hilited') or (self.down_on is o and rl.is_mouse_button_down(0))
        fg = colour(self.inherit(o, 'foregroundColor'), rl.BLACK)
        label = (self.prop(o, 'label') or o.name) if self.on(o, 'showName') else ''
        if style in ('checkbox', 'radiobutton'):
            bx = rl.Rectangle(rc.x + 2, rc.y + (rc.height - 13) / 2, 13, 13)
            if style == 'checkbox':
                rl.draw_rectangle_rec(bx, rl.WHITE)
                rl.draw_rectangle_lines_ex(bx, 1, rl.DARKGRAY)
                if self.on(o, 'hilited'):
                    rl.draw_line_ex(rl.Vector2(bx.x + 3, bx.y + 7), rl.Vector2(bx.x + 6, bx.y + 10), 2, rl.BLACK)
                    rl.draw_line_ex(rl.Vector2(bx.x + 6, bx.y + 10), rl.Vector2(bx.x + 11, bx.y + 3), 2, rl.BLACK)
            else:
                c = rl.Vector2(bx.x + 6.5, bx.y + 6.5)
                rl.draw_circle_v(c, 6.5, rl.WHITE)
                rl.draw_circle_lines_v(c, 6.5, rl.DARKGRAY)
                if self.on(o, 'hilited'):
                    rl.draw_circle_v(c, 3.5, rl.BLACK)
            self.text(o, label, rc.x + 20, rc.y + (rc.height - self.size(o) * 4 / 3) / 2, fg)
            return
        if style != 'transparent':
            plain = rl.Color(32, 32, 32, 255) if self.dark(o) else rl.Color(225, 225, 225, 255)
            base = colour(self.own_back(o) if style == 'standard' else self.inherit(o, 'backgroundColor'), plain)
            if lit:
                base = colour(self.inherit(o, 'hiliteColor'), rl.Color(204, 228, 247, 255))
            rnd = 0.3 if style == 'roundrect' else 0.08 if style == 'standard' else 0
            if self.on(o, 'opaque') or style == 'standard':
                rl.draw_rectangle_rounded(rc, rnd, 6, base) if rnd else rl.draw_rectangle_rec(rc, base)
            if self.on(o, 'showBorder'):
                bc = colour(self.inherit(o, 'borderColor'), rl.Color(173, 173, 173, 255))
                rl.draw_rectangle_rounded_lines_ex(rc, rnd, 6, 1, bc) if rnd else rl.draw_rectangle_lines_ex(rc, self.edge(o), bc)
        if self.draw_icon(o, rc):
            label = ''                     # icon and name together: the name is not drawn yet
        tw = self.measure(o, label)
        al = self.prop(o, 'textAlign') or 'center'
        x = rc.x + (rc.width - tw) / 2 if al == 'center' else rc.x + 4 if al == 'left' else rc.x + rc.width - tw - 4
        self.text(o, label, x, rc.y + (rc.height - self.size(o) * 4 / 3) / 2, fg)

    def dark(self, o):
        return getattr(o.stack, 'theme', '') == 'oxt-dark'

    def own_back(self, o):
        """the backgroundColor set on the object itself, or None. A field and a standard button do not take the stack's,
        card's or group's: without their own they have the theme's (pixels measured 22 Dec in 9.6.3 and OXT-Beyond)"""
        return next((o.props[k] for k in o.props.keys_for('backgroundcolor') if o.props[k] not in (None, '')), None)

    def set_colour(self, o, p):
        """a colour set by hand on the object or on what holds it (group, card, stack), or None: not the engine's own"""
        while o is not None:
            v = next((o.props[k] for k in o.props.keys_for(p) if o.props[k] not in (None, '')), None)
            if v:
                return v
            o = o.stack if o.type == 'card' else getattr(o, 'parent', None)
        return None

    def edge(self, o):
        """how thick a shown border is drawn: its borderWidth on a flat object (measured 24 Dec 2026, OXT-Beyond on
        Windows: 2, inside the rect), 1 for the theme's own frame (threeD true)"""
        return self.rt.border_width(o) if not self.on(o, 'threeD') else 1

    def draw_field(self, o):
        rc = self.rect(o)
        if self.on(o, 'opaque'):
            rl.draw_rectangle_rec(rc, colour(self.own_back(o), rl.Color(32, 32, 32, 255) if self.dark(o) else rl.WHITE))
        if self.on(o, 'showBorder'):
            rl.draw_rectangle_lines_ex(rc, self.edge(o), colour(self.inherit(o, 'borderColor'), rl.Color(130, 135, 144, 255)))
        rt = self.rt
        size, lh, m, scroll, sbw = rt.field_metrics(o)    # one rule for drawing and for clicks
        rows = rt.field_rows(o)
        hl = set(rt.host.hilited_lines(o))
        lit_bg, lit_fg = rl.Color(0, 120, 215, 255), rl.WHITE
        own = self.set_colour(o, 'hilitecolor') if hl else None
        if own:                            # a hiliteColor set by a script: its words take the field's back colour (24 Dec)
            lit_bg, lit_fg = colour(own, lit_bg), colour(self.own_back(o), rl.Color(32, 32, 32, 255) if self.dark(o) else rl.WHITE)
        e = self.edge(o) if self.on(o, 'showBorder') else 1
        self.scissor(rc.x + e, rc.y + e, rc.width - 2 * e - sbw, rc.height - 2 * e)
        fg = colour(self.inherit(o, 'foregroundColor'), rl.BLACK)
        if rt.focused is o and rt.editable(o):     # a focused list field shows its hilite, no caret
            self.draw_selection(o, rc, rows, lh, m, scroll)
        pl, pt, pr, _ = rt.field_pads(o)
        x0 = rc.x + pl
        y = rc.y + pt - scroll
        for n, a, b in rows:
            if y > rc.y + rc.height:
                break
            if y + lh >= rc.y:
                lit = n in hl
                if lit:
                    rl.draw_rectangle(int(rc.x + 1), int(y), int(rc.width - 2 - sbw), int(lh), lit_bg)
                x = x0 + self.row_shift(o, rc, a, b, m, sbw)
                for i, j, st, img in rt.field_pieces(o, a, b):
                    if img is not None:
                        self.draw_char_image(img, x, y + lh, st[2] or size)
                        x += img.width
                        continue
                    piece = o.text[i:j]
                    if '\t' in piece:              # the words between the tabs, each at its place
                        k = i
                        for word in piece.split('\t'):
                            if word:
                                self.text(o, word, x0 + self.row_shift(o, rc, a, b, m, sbw) + rt.text_width(o, a, k), y + (st[5] or 0)
                                          + (lh - 2 - (st[2] or size) * 4 / 3) / 2, lit_fg if lit else colour(st[3]) if st[3] else fg, size, st)
                            k += len(word) + 1
                        x = x0 + self.row_shift(o, rc, a, b, m, sbw) + rt.text_width(o, a, j)
                        continue
                    w = self.measure(o, piece, size, st)
                    if st[4] and not lit:
                        rl.draw_rectangle(int(x), int(y), int(w + 0.5), int(lh), colour(st[4]))
                    link = 'link' in st[0]     # a link: its own colour, else the linkColor; underlined (measured)
                    col = lit_fg if lit else (colour(st[3]) if st[3] else colour(self.inherit(o, 'linkColor') or styled.LINK_COLOUR) if link else fg)
                    rsize = st[2] or size
                    ty = y + (st[5] or 0) + (lh - 2 - rsize * 4 / 3) / 2          # pixels measured 24 Dec, sizes 9 and 11
                    self.text(o, piece, x, ty, col, size, st)
                    if 'underline' in st[0] or link:
                        rl.draw_line(int(x), int(ty + rsize * 4 / 3), int(x + w), int(ty + rsize * 4 / 3), col)
                    if 'strikeout' in st[0]:
                        rl.draw_line(int(x), int(ty + rsize * 2 / 3 + 1), int(x + w), int(ty + rsize * 2 / 3 + 1), col)
                    x += w
            y += lh
        rl.end_scissor_mode()
        if sbw:
            tr = rl.Rectangle(rc.x + rc.width - sbw - e, rc.y + e, sbw, rc.height - 2 * e)
            rl.draw_rectangle_rec(tr, rl.Color(23, 23, 23, 255) if self.dark(o) else rl.Color(240, 240, 240, 255))
            total = max(1, len(rows) * lh + pt + rt.field_pads(o)[3])
            if total > rc.height:
                th = max(12, tr.height * rc.height / total)
                ty = tr.y + (tr.height - th) * min(1, scroll / max(1, total - rc.height))
                rl.draw_rectangle_rec(rl.Rectangle(tr.x + 3, ty, sbw - 6, th), rl.Color(193, 193, 193, 255))

    def draw_char_image(self, img, x, bottom, size):
        """a char's imageSource: its picture in the image's own size, its foot 5 pixels over the line's bottom (4 in
        size 9), cut off at the field's edge, not at the line's. Measured 12 Dec, Consolas 9 to 14 with a fixed line
        height; with fixedLineHeight false LiveCode makes the line taller, which we do not yet"""
        tex = self.texture(img)
        if tex is None:
            return
        w, h = img.width, img.height
        rl.draw_texture_pro(tex, rl.Rectangle(0, 0, tex.width, tex.height),
                            rl.Rectangle(int(x), int(bottom) - (4 if size <= 9 else 5) - h, w, h), rl.Vector2(0, 0), 0, rl.WHITE)

    def row_shift(self, o, rc, a, b, m, sbw):
        """a field row's start under textAlign: center / right move it into the room left over (left: 0)"""
        al = (self.prop(o, 'textAlign') or 'left').lower()
        if al not in ('center', 'right'):
            return 0
        pl, _, pr, _ = self.rt.field_pads(o)
        room = rc.width - pl - pr - sbw - self.rt.text_width(o, a, b)
        if room <= 0:
            return 0
        return room / 2 if al == 'center' else room

    def draw_selection(self, o, rc, rows, lh, m, scroll):
        """the focused field: its selection (blue) or a blinking caret, row by row as drawn"""
        rt = self.rt
        n = len(o.text)
        s, e = sorted(max(0, min(n, v)) for v in rt.sel)
        pl, pt, _, _ = rt.field_pads(o)
        y0 = rc.y + pt - scroll
        caret_row = rt.row_of(o, s) if s == e else -1
        sbw = rt.field_metrics(o)[4]
        for r, (ln, a, b) in enumerate(rows):
            y = y0 + r * lh
            x0 = rc.x + pl + self.row_shift(o, rc, a, b, m, sbw)
            if s != e and s <= b and e >= a:
                ls, le = max(s, a), min(e, b)
                xa = x0 + rt.text_width(o, a, ls)
                xb = x0 + rt.text_width(o, a, le) + (4 if e > b else 0)
                if xb > xa:
                    rl.draw_rectangle(int(xa), int(y), int(xb - xa), int(lh), rl.Color(173, 214, 255, 255))
            if r == caret_row and (rl.get_time() % 1.0) < 0.6:
                xc = x0 + rt.text_width(o, a, s)
                rl.draw_line(int(xc), int(y + 1), int(xc), int(y + lh - 1), rl.BLACK)

    def draw_scale(self, o, rc, f, label):
        """a slider (style scale) as Windows draws it: a line 3 high in the middle, a blue thumb 13 x 20 that ends in a
        point; what is behind it shows through (pixels measured 24 Dec 2026, OXT-Beyond on Windows)"""
        line, edge, blue = rl.Color(231, 234, 234, 255), rl.Color(214, 214, 214, 255), rl.Color(0, 120, 215, 255)
        top = rc.y + (14 if label is not None else 0)
        if rc.width >= rc.height:
            h = min(20, rc.y + rc.height - top)
            my = int(top + (rc.y + rc.height - top) / 2)
            rl.draw_rectangle(int(rc.x), my, int(rc.width), 3, edge)
            rl.draw_rectangle(int(rc.x) + 1, my + 1, int(rc.width) - 2, 1, line)
            x, y = int(rc.x + f * (rc.width - 13)), int(my - h / 2)
            k = min(4, int(h / 4))
            rl.draw_rectangle(x, y, 13, int(h) - k, blue)
            rl.draw_triangle(rl.Vector2(x, y + int(h) - k), rl.Vector2(x + 6.5, y + int(h)), rl.Vector2(x + 13, y + int(h) - k), blue)
            if label is not None:
                self.text(o, label, x + 6 - self.measure(o, label, 11) / 2, rc.y, colour(self.inherit(o, 'foregroundColor'), rl.BLACK), 11)
        else:
            w = min(20, rc.width)
            mx = int(rc.x + w / 2)
            rl.draw_rectangle(mx, int(rc.y), 3, int(rc.height), edge)
            rl.draw_rectangle(mx + 1, int(rc.y) + 1, 1, int(rc.height) - 2, line)
            x, y = int(mx - w / 2), int(rc.y + f * (rc.height - 13))
            k = min(4, int(w / 4))
            rl.draw_rectangle(x, y, int(w) - k, 13, blue)
            rl.draw_triangle(rl.Vector2(x + int(w) - k, y), rl.Vector2(x + int(w) - k, y + 13), rl.Vector2(x + int(w), y + 6.5), blue)
            if label is not None:
                self.text(o, label, rc.x + rc.width + 2, y, colour(self.inherit(o, 'foregroundColor'), rl.BLACK), 11)

    def draw_scrollbar(self, o):
        rc = self.rect(o)
        scale = (self.prop(o, 'style') or '').lower() == 'scale'
        if not scale:
            rl.draw_rectangle_rec(rc, rl.Color(230, 230, 230, 255))
            rl.draw_rectangle_lines_ex(rc, 1, rl.Color(180, 180, 180, 255))
        try:
            a = float(self.prop(o, 'startValue') or 0)
            b = float(self.prop(o, 'endValue') or 65535)
            v = float(self.prop(o, 'thumbPosition') or 0)
        except ValueError:
            return
        f = 0 if b == a else max(0.0, min(1.0, (v - a) / (b - a)))
        show = self.on(o, 'showValue')
        label = ('%d' % v) if v == int(v) else ('%.2f' % v)
        if scale:
            self.draw_scale(o, rc, f, label if show else None)
            return
        if rc.width >= rc.height:
            x = rc.x + f * (rc.width - 12)
            top = rc.y + (14 if show else 2)
            rl.draw_rectangle_rec(rl.Rectangle(x, top, 12, rc.height - (top - rc.y) - 2), rl.Color(120, 120, 120, 255))
            if show:                                  # the value above the thumb
                self.text(o, label, x + 6 - self.measure(o, label, 11) / 2, rc.y, rl.BLACK, 11)
        else:
            y = rc.y + f * (rc.height - 12)
            rl.draw_rectangle_rec(rl.Rectangle(rc.x + 2, y, rc.width - 4, 12), rl.Color(120, 120, 120, 255))
            if show:
                self.text(o, label, rc.x + rc.width + 2, y, rl.BLACK, 11)

    def pixel_texture(self, o):
        """an image whose imageData a script set: a texture of those pixels, made again only when the text
        changes (an xt3d view sets a new frame every tick). Text that does not fit the rect is not drawn."""
        data = o.imagedata
        w, h = int(o.rect[2] - o.rect[0]), int(o.rect[3] - o.rect[1])
        old = self.pixels.get(id(o))
        if old is not None and old[0] is data:
            return old[1]
        if w <= 0 or h <= 0 or len(data) != w * h * 4:
            return old[1] if old is not None else None
        src = data.encode('latin-1', 'replace')
        rgba = bytearray(w * h * 4)
        rgba[0::4], rgba[1::4], rgba[2::4] = src[1::4], src[2::4], src[3::4]
        alpha = getattr(o, 'alphadata', None)
        rgba[3::4] = alpha.encode('latin-1', 'replace') if alpha is not None and len(alpha) == w * h else b'\xff' * (w * h)
        tex = old[1] if old is not None and old[1].width == w and old[1].height == h else None
        if tex is None:
            if old is not None:
                rl.unload_texture(old[1])
            img = rl.gen_image_color(w, h, rl.BLACK)
            tex = rl.load_texture_from_image(img)
            rl.unload_image(img)
        rl.update_texture(tex, rl.ffi.cast('void *', rl.ffi.from_buffer(rgba)))
        self.pixels[id(o)] = (data, tex)
        return tex

    PICTURES_KEPT = 200

    def picture_texture(self, o, pic):
        """an image's own picture (runtime.picture): a GIF's frame of the moment, or a still whose file bytes a script put in"""
        k = self.rt.image_frame(o, pic)
        c = self.pictures.get(id(o))
        if c is not None and c[0] is pic and c[1] == k:
            return c[2]
        tex = c[2] if c is not None else None
        if pic.kind == 'gif':
            if tex is None or (tex.width, tex.height, tex.format) != (pic.width, pic.height, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8):
                if tex is not None:               # (a still's texture may have fewer bytes a pixel)
                    rl.unload_texture(tex)
                img = rl.gen_image_color(pic.width, pic.height, rl.BLANK)
                tex = rl.load_texture_from_image(img)
                rl.unload_image(img)
            px = pic.frame(k)
            rl.update_texture(tex, rl.ffi.cast('void *', rl.ffi.from_buffer(px)))
        else:
            if tex is not None:
                rl.unload_texture(tex)
            tex, kind = None, {'png': '.png', 'jpg': '.jpg', 'bmp': '.bmp'}[pic.kind]
            img = rl.load_image_from_memory(kind, pic.data, len(pic.data))
            if img.width > 0 and img.height > 0:
                tex = rl.load_texture_from_image(img)
            rl.unload_image(img)
        if c is None and len(self.pictures) >= self.PICTURES_KEPT:     # images long gone or on other cards
            here = {id(x) for x in o.card.flat()} if o.card is not None else set()
            for old in [x for x in self.pictures if x not in here]:
                gone = self.pictures.pop(old)[2]
                if gone is not None:
                    rl.unload_texture(gone)
        self.pictures[id(o)] = (pic, k, tex)
        return tex

    def playing(self):
        """the frames the moving pictures of the shown card are on (empty: nothing plays): the window looks at it while idle"""
        rt, out = self.rt, []
        card = rt.default_stack.current
        for o in card.flat() if card is not None else ():
            if o.type == 'image' and rt._shown(o):
                pic = rt.picture(o)
                if pic is not None and pic.frames > 1 and rt.plays(o, pic) != 0:
                    out.append((id(o), rt.image_frame(o, pic)))
        return out

    def texture(self, o):
        if getattr(o, 'imagedata', None) is not None:
            return self.pixel_texture(o)
        pic = self.rt.picture(o) if o.type == 'image' else None
        if pic is not None and (o.text or pic.kind == 'gif'):
            return self.picture_texture(o, pic)
        if getattr(o, 'own_text', False):         # its text was emptied: no picture
            return None
        fn = str(self.prop(o, 'fileName') or '')
        if fn:                                    # set the fileName of image: the picture comes from that file
            full = self.rt.host.real_path(fn)
            if not os.path.isabs(full):
                full = os.path.join(self.rt.host.default_folder, full)
            if full not in self.textures:
                if len(self.textures) > 64:       # an image viewer goes through many files: keep the cache small
                    for k in [k for k in self.textures if k != full][:32]:
                        rl.unload_texture(self.textures.pop(k))
                self.textures[full] = rl.load_texture(full) if os.path.isfile(full) else None
            if self.textures[full] is not None and self.textures[full].id:
                return self.textures[full]
            return None
        path = o.node.get('asset')
        if not path:
            return None
        full = os.path.join(o.stack.folder, path)
        if full not in self.textures and os.path.exists(full):
            self.textures[full] = rl.load_texture(full)
        return self.textures.get(full)

    def icon_image(self, o):
        """the image a button's icon names (an id, or a name): this stack first, then the others"""
        v = str(self.prop(o, 'icon') or '').strip()
        if v in ('', '0') or self.prop(o, 'showIcon') in (False, 'false'):
            return None
        key = (id(o.stack), v)
        if key not in self.icons:
            found = None
            for st in [o.stack] + [s for s in self.rt.harvest.stacks if s is not o.stack]:
                for card in st.children:
                    for c in card.flat():
                        if c.type == 'image' and (str(c.props.get('id', getattr(c, 'id', ''))) == v or c.name == v):
                            found = c
                            break
                    if found:
                        break
                if found:
                    break
            self.icons[key] = found
        return self.icons[key]

    def draw_icon(self, o, rc):
        img = self.icon_image(o)
        tex = self.texture(img) if img is not None else None
        if tex is None:
            return False
        x, y = rc.x + (rc.width - tex.width) / 2, rc.y + (rc.height - tex.height) / 2
        rl.draw_texture(tex, int(x), int(y), rl.WHITE)
        return True

    def draw_image(self, o):
        rc = self.rect(o)
        dt = o.direct_tex if o.pixels_from is not None else None
        if dt is not None and self.scale > 1:     # a scaled window: the 2x frame xt3d made before shrinking it,
            dt = getattr(o, 'direct_big', None) or dt   # so the 3D is drawn sharp at the window's size (g1-03)
        if dt is not None:                        # an xt3d frame still on the graphics card: drawn as it is
            rl.draw_texture_pro(dt, rl.Rectangle(0, 0, dt.width, -dt.height), rc, rl.Vector2(0, 0), 0, rl.WHITE)
            return                                # (a render texture is upside down: the source is flipped)
        tex = self.texture(o)
        from .effects import blend_alpha
        tint = rl.Color(255, 255, 255, int(round(255 * blend_alpha(self, o))))     # blendLevel (ISSUES 0034)
        a = to_num(self.prop(o, 'angle') or 0) % 360
        un = getattr(o, 'unturned', None)
        if tex is not None and a and un:          # turned by a script: counterclockwise about the centre (measured)
            w, h = un[2] - un[0], un[3] - un[1]
            cx, cy = rc.x + rc.width / 2.0, rc.y + rc.height / 2.0
            rl.draw_texture_pro(tex, rl.Rectangle(0, 0, tex.width, tex.height), rl.Rectangle(cx, cy, w, h),
                                rl.Vector2(w / 2.0, h / 2.0), -a, tint)
        elif tex is not None:
            rl.draw_texture_pro(tex, rl.Rectangle(0, 0, tex.width, tex.height), rc, rl.Vector2(0, 0), 0, tint)
        elif o.node.get('asset') and not getattr(o, 'own_text', False):      # its file is missing (an empty image shows nothing)
            rl.draw_rectangle_lines_ex(rc, 1, rl.Color(200, 200, 200, 255))

    def draw_other(self, o):
        rl.draw_rectangle_lines_ex(self.rect(o), 1, rl.Color(200, 200, 200, 255))

    # ------------------------------------------------------------ the runtime panel (ImGui)
    def draw_panel(self):
        rl.rl_draw_render_batch_active()
        imgui.backends.opengl3_new_frame()
        io = imgui.get_io()
        io.display_size = imgui.ImVec2(rl.get_screen_width(), rl.get_screen_height())
        io.delta_time = max(rl.get_frame_time(), 1 / 1000)
        m = rl.get_mouse_position()
        io.add_mouse_pos_event(m.x, m.y)
        io.add_mouse_button_event(0, rl.is_mouse_button_down(0))
        imgui.new_frame()
        rt = self.rt
        if self.dialog is not None:
            self.feed_keys(io)
        if self.panel and (rt.errors or rt.load_errors):
            imgui.set_next_window_size(imgui.ImVec2(360 * self.scale, 120 * self.scale), imgui.Cond_.first_use_ever)
            where = '   saved in ' + self.rt.error_log if getattr(self.rt, 'error_log', None) else ''
            imgui.begin('Script errors, for Claude  (F2 hides)' + where + '###runtime')
            for msg, obj, err in rt.errors[-8:]:
                imgui.text_colored(imgui.ImVec4(1, 0.4, 0.4, 1), '%s in %s: %s' % (msg, obj, err))
            for a in rt.answers[-5:]:
                imgui.text('dialog: ' + a)
            for obj, err in rt.load_errors[:5]:
                imgui.text_colored(imgui.ImVec4(1, 0.7, 0.3, 1), 'does not compile: %s %s' % (obj, err))
            imgui.end()
        if self.menu is not None:
            self.draw_menu()                     # last, and focused: always in front of the panel
        if self.dialog is not None:
            self.draw_dialog()
        imgui.render()
        imgui.backends.opengl3_render_draw_data(imgui.get_draw_data())
        return io.want_capture_mouse

    # ------------------------------------------------------------ the loop
    def follow_scale_props(self):
        """a script set the stack's scaleFactor or fullScreen (LIB_SCREENS' ... > Options, 29 Nov 2026): the
        window follows. scaleFactor multiplies the window's own scale (Windows' and the owner's Ctrl + / -);
        fullScreen true: the largest scale that fits the screen (3:2 kept), no title bar, in the middle;
        false: the scale and place from before. Never remembered as the owner's scale."""
        st = self.rt.default_stack
        sf, fs = str(self.prop(st, 'scalefactor') or '1'), str(self.prop(st, 'fullscreen') or 'false').lower()
        if (sf, fs) == getattr(self, 'scale_props', ('1', 'false')):
            return
        old_sf, old_fs = getattr(self, 'scale_props', ('1', 'false'))
        self.scale_props = (sf, fs)
        quiet, self.on_scale = self.on_scale, None
        try:
            if fs == 'true' and old_fs != 'true':
                self.before_full = (self.scale, self.place)
                w, h = self.base_size
                sw, sh = self.screen_px()
                fit = min(sw / max(1, w), sh / max(1, h))
                self.set_scale_exact(fit)
                rl.set_window_state(rl.FLAG_WINDOW_UNDECORATED)
                ws = windows_scale()
                self.move_to((sw - w * fit) / 2 / ws, (sh - h * fit) / 2 / ws)
            elif fs != 'true' and old_fs == 'true':
                rl.clear_window_state(rl.FLAG_WINDOW_UNDECORATED)
                scale, place = getattr(self, 'before_full', (self.scale, self.place))
                self.set_scale_exact(scale)
                self.move_to(*place)
            if fs != 'true' and sf != old_sf:
                try:
                    new, old = float(sf), float(old_sf)
                except ValueError:
                    return
                if new > 0 and old > 0:
                    self.set_scale(self.scale / old * new)
        finally:
            self.on_scale = quiet

    def set_scale_exact(self, s):
        """the window to scale s with no rounding or limits (full screen fits the screen exactly)"""
        if s <= 0 or s == self.scale:
            return
        self.scale = s
        for k in [k for k in self.fonts if len(k) == 3]:
            rl.unload_font(self.fonts.pop(k))
        self.limits_px = None
        self.apply_limits()
        self.last_px = self.scaled_size()
        rl.set_window_size(*self.last_px)
        self.scale_imgui()
        self.cache_dirty = True
        self.wake()

    def follow_stack_size(self):
        """a script set the stack's size (the Library: set the width of me to 960): the window follows"""
        self.follow_scale_props()
        st = self.rt.default_stack
        try:
            w, h = int(st.width), int(st.height)
        except (TypeError, ValueError):
            return
        if w > 0 and h > 0 and (w, h) != self.base_size:
            self.base_size = (w, h)
            self.last_px = self.scaled_size()
            rl.set_window_size(*self.last_px)
            self.cache_dirty = True
        if self.placed:
            self.follow_window()
        elif self.rules and not self.unshown:  # shown at once (the xt3d play window, a check): placed at its
            self.place_window()                # first frame, once its tool has said what it is (esc_frees)

    def frame(self):
        rt = self.rt
        busy = False
        self.follow_stack_size()
        rl.begin_drawing()
        if self.idling and rt.focused is None:    # nothing happening: the last picture of the card, not a redraw
            self.draw_cached_card()               # (a focused field keeps drawing: its caret blinks)
        else:
            self.draw_card()
        busy = self.draw_panel()
        rl.end_drawing()
        self.after_frame()
        esc_mine = self.esc_frees and rt.focused is None   # play mode: Escape is the View's, not the game's
        if esc_mine and rl.is_key_pressed(rl.KEY_ESCAPE):  # (typing in a field, e.g. GameNotes: the script's)
            if self.fronts_take(65307):           # a front script took it first (GameNotes closing its box)
                if hasattr(rt, 'log_clicks'):
                    rt.log_clicks.append('key escape (taken by a front script)')
            elif not self.freed and rt.raw_key(65307):   # the game took it: its pause (LIB_SCREENS, 29 Nov 2026:
                if hasattr(rt, 'log_clicks'):             # the xt3d bench pauses on Escape); while paused the mouse
                    rt.log_clicks.append('key escape (the game\'s pause)')   # is not grabbed (capture)
                self.capture()
            else:
                self.freed = not self.freed
                if hasattr(rt, 'log_clicks'):
                    rt.log_clicks.append('key escape (%s)' % ('mouse and keys freed' if self.freed else 'back to the game'))
                self.capture()
        if self.freed:                            # the game gets no mouse moves, clicks or keys; it plays on
            rt.keys_down, rt.held_codes, rt.buttons_down = set(), list(rt.test_keys), set()
            rt.mouse_move(int(self.vmouse[0]), int(self.vmouse[1]))   # where the game last put it: no turning
            if rl.is_key_pressed(rl.KEY_F2):
                self.panel = not self.panel
            rt.tick(min(rl.get_frame_time() * 1000, 100), budget=0.02)
            return
        self.capture()                            # a grab the scripts asked for last frame starts before they read
        if self.captured:                         # a mouse-look game: only the movement counts (see capture())
            d, m = rl.get_mouse_delta(), rl.get_mouse_position()
            dx, dy = (0, 0) if self.soft_grab else (d.x, d.y)
            if dx == 0 and dy == 0:               # WSL may give no movement for a grabbed mouse: use the pointer
                dx, dy = m.x - self.last_real[0], m.y - self.last_real[1]
            if self.soft_grab:
                if self.settle > 0:               # just moved back: measure from where the pointer really is
                    self.settle -= 1
                    dx = dy = 0
                    if self.settle == 0:          # did it get there? three refusals in a row: stop asking
                        w, h = rl.get_screen_width(), rl.get_screen_height()
                        if abs(m.x - w // 2) > w // 3 or abs(m.y - h // 2) > h // 3:
                            self.look['recentre failed'] += 1
                            self.refused = getattr(self, 'refused', 0) + 1
                            if self.refused >= 3:
                                self.recentre = False
                        else:
                            self.refused = 0
                dx, dy = max(-40, min(40, dx)), max(-40, min(40, dy))     # one bad reading can't spin the view
                dx, dy = dx * self.look_speed, dy * self.look_speed
            self.look['frames grabbed'] += 1
            self.look['moved x'] += abs(dx)
            self.look['moved y'] += abs(dy)
            self.last_real = (m.x, m.y)
            if self.soft_grab and self.recentre and self.settle == 0:   # near the edge: back to the middle
                w, h = rl.get_screen_width(), rl.get_screen_height()
                e = min(w, h) // 6
                if not (e < m.x < w - e and e < m.y < h - e):
                    rl.set_mouse_position(w // 2, h // 2)
                    self.settle = 2
                    self.look['moved back'] = self.look.get('moved back', 0) + 1
            self.vmouse = (self.vmouse[0] + dx, self.vmouse[1] + dy)
            x, y = int(self.vmouse[0]), int(self.vmouse[1])
        else:
            mx, my = self.mouse_units()
            x, y = int(mx), int(my)
        rt.buttons_down = {b for b, k in (('2', 2), ('3', 1)) if rl.is_mouse_button_down(k)}   # mouse(3) = right
        if rl.is_mouse_button_pressed(1):
            self.look['right presses'] += 1
        if not busy and not self.captured and self.grip():   # the lower-right corner: resizing, not a click
            busy = True
        rt.mouse_move(x, y)
        if not busy:
            if rl.is_mouse_button_pressed(0):
                self.down_on = rt.mouse_down(x, y)
            if rl.is_mouse_button_released(0):
                rt.mouse_up(x, y, down_on=self.down_on)
                self.down_on = None
            for k, b in ((1, 3), (2, 2)):          # right = mouseDown 3, middle = 2 (Priority Tube's bubble menu)
                if rl.is_mouse_button_pressed(k):
                    self.other_down[b] = rt.mouse_down(x, y, b)
                if rl.is_mouse_button_released(k):
                    rt.mouse_up(x, y, b, down_on=self.other_down.pop(b, None))
        held = set()
        for key, name in ((rl.KEY_LEFT_SHIFT, 'shiftkey'), (rl.KEY_RIGHT_SHIFT, 'shiftkey'), (rl.KEY_LEFT_ALT, 'optionkey'),
                          (rl.KEY_LEFT_CONTROL, 'controlkey'), (rl.KEY_RIGHT_CONTROL, 'controlkey')):
            if rl.is_key_down(key):
                held.add(name)
        rt.keys_down = held | ({'altkey'} if 'optionkey' in held else set())
        rt.held_codes = [code for key, code in self.KEYCODES if rl.is_key_down(key)
                         and not (code == 65307 and esc_mine)] + list(rt.test_keys)   # the keysDown
                                                   # (test_keys: keys a check tool holds down, tools/xt3d_game_check.py)
        taken = set()                              # rawKeyDown not passed: LiveCode sends no keyDown for it
        for key, code in self.KEYCODES:            # rawKeyDown (Raycasting_101: Esc / ` free the mouse)
            if rl.is_key_pressed(key):
                if code == 65307:
                    if esc_mine:                  # play mode: Escape belongs to the View (above)
                        continue
                    if hasattr(rt, 'log_clicks'):
                        rt.log_clicks.append('key escape')
                if rt.press_code(code) and code < 128:
                    taken.add(code)
        self.capture()
        if rl.is_key_pressed(rl.KEY_F2):
            self.panel = not self.panel
        if 'controlkey' in held:                  # Ctrl + / Ctrl - / Ctrl 0: our scaleFactor (x1-00)
            if rl.is_key_pressed(rl.KEY_EQUAL) or rl.is_key_pressed(rl.KEY_KP_ADD):
                self.set_scale(self.scale + SCALE_STEP)
            elif rl.is_key_pressed(rl.KEY_MINUS) or rl.is_key_pressed(rl.KEY_KP_SUBTRACT):
                self.set_scale(self.scale - SCALE_STEP)
            elif rl.is_key_pressed(rl.KEY_ZERO) or rl.is_key_pressed(rl.KEY_KP_0):
                self.set_scale(windows_scale())
        ch = rl.get_char_pressed()
        while ch:
            if ch < 128 and ord(chr(ch).lower()) in taken:   # its rawKeyDown was taken (GameNotes' `: the
                taken.discard(ord(chr(ch).lower()))           # box opens, no ` typed into it)
            elif 'controlkey' not in held:        # Control + a letter is a command key (below), not typing
                rt.key(chr(ch))
            ch = rl.get_char_pressed()
        if 'controlkey' in held:
            for k in range(rl.KEY_A, rl.KEY_Z + 1):
                if rl.is_key_pressed(k):
                    rt.control_key(chr(ord('a') + k - rl.KEY_A))
        for k, name in self.SPECIAL_KEYS:
            if rl.is_key_pressed(k) or rl.is_key_pressed_repeat(k):
                rt.special_key(name)
        wheel = rl.get_mouse_wheel_move()
        if wheel and not busy:
            rt.wheel_at(x, y, wheel)
        rt.tick(min(rl.get_frame_time() * 1000, 100), budget=0.02)   # at most 20 ms of messages a frame

    def draw_menu(self):
        """the menu as a borderless window at x,y; submenus are ImGui menus. A click outside closes it,
        once the mouse has been up (the click that opened it does not count)"""
        m = self.menu
        if not imgui.is_mouse_down(0):
            m['armed'] = True
        # all of it inside the window (the owner, 20 Dec: the ... menu opened 80% past the right edge): moved left / up as far as it
        # must, scrolled when taller than the window. Its size is known once it was laid out (a first frame, not shown)
        sw, sh = rl.get_screen_width(), rl.get_screen_height()
        w, h = m.get('size', (0, 0))
        x, y = max(0, min(m['x'] * self.scale, sw - w)), max(0, min(m['y'] * self.scale, sh - h))
        imgui.set_next_window_pos(imgui.ImVec2(x, y), imgui.Cond_.always)
        imgui.set_next_window_size_constraints(imgui.ImVec2(0, 0), imgui.ImVec2(sw, sh))
        if not m.get('focused'):                 # focus once: focusing every frame closes any open submenu
            imgui.set_next_window_focus()
            m['focused'] = True
        flags = (imgui.WindowFlags_.no_title_bar | imgui.WindowFlags_.always_auto_resize | imgui.WindowFlags_.no_move
                 | imgui.WindowFlags_.no_saved_settings | imgui.WindowFlags_.no_collapse)
        imgui.push_style_var(imgui.StyleVar_.alpha, 1.0 if m.get('laid', 0) > 1 else 0.0)
        imgui.begin('##xtmenu', None, flags)
        self.menu_level(m['items'], 0)
        size = imgui.get_window_size()
        m['size'], m['rect'] = (size.x, size.y), (x, y, x + size.x, y + size.y)
        m['laid'] = m.get('laid', 0) + 1
        imgui.end()
        imgui.pop_style_var()
        if m.get('armed') and imgui.is_mouse_clicked(0) and not imgui.get_io().want_capture_mouse:
            m['done'] = True                     # a click outside the menu: closed, no pick
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            m['done'] = True

    def menu_level(self, items, depth):
        """draw the items of one menu level; an item with deeper items after it opens them as a submenu"""
        m, i = self.menu, 0
        while i < len(items):
            label, pick, enabled, d = items[i]
            j = i + 1
            while j < len(items) and items[j][3] > depth:
                j += 1
            kids = items[i + 1:j]
            if label == '-':
                imgui.separator()
            elif kids:
                opened = imgui.begin_menu(label + '##%d' % i, enabled)
                self.item_at(pick)
                if opened:
                    self.menu_level(kids, depth + 1)
                    imgui.end_menu()
            elif imgui.menu_item(label + '##%d' % i, '', False, enabled)[0]:
                m['pick'] = pick
            if label != '-' and not kids:
                self.item_at(pick)
            i = j

    def item_at(self, pick):
        """where the menu item just drawn is, in window pixels (the checks look at it and click there)"""
        a, b = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        self.menu.setdefault('at', {})[pick] = (a.x, a.y, b.x, b.y)

    def reveal(self):
        """show a window kept hidden while its stack opened (show_after_open), at its size and place now"""
        if not self.unshown:
            return
        self.follow_stack_size()
        self.unshown = False
        st = self.rt.default_stack
        rl.set_window_title(str(st.props.get('title') or st.name))
        if self.rules:
            self.place_window(show=True)
            return
        x, y = int(self.pos[0] * self.scale), int(self.pos[1] * self.scale)
        rl.set_window_position(x, y)
        rl.clear_window_state(rl.FLAG_WINDOW_HIDDEN)

    def menu_frames(self, items, x, y):
        """a script shows a menu: draw until a pick or the menu closes (the handler waits)"""
        self.reveal()
        self.wake()
        self.menu = {'items': items, 'x': x, 'y': y, 'pick': None, 'done': False}
        try:
            while not self.should_close() and self.menu['pick'] is None and not self.menu['done']:
                rl.begin_drawing()
                self.draw_card()
                self.draw_panel()
                rl.end_drawing()
                self.after_frame()
            return self.menu['pick']
        finally:
            self.menu = None
            # the click on the menu was taken inside this loop: if the button is up now, the release the
            # runtime waited for will never come (it would eat the next click's mouseUp)
            if not rl.is_mouse_button_down(0):
                self.rt.swallow_up = False
                self.rt.button_down = False
                self.rt.pressed = None
                self.down_on = None

    KEYS = None
    SPECIAL_KEYS = [(rl.KEY_BACKSPACE, 'backspace'), (rl.KEY_DELETE, 'delete'), (rl.KEY_ENTER, 'return'),
                    (rl.KEY_KP_ENTER, 'enter'), (rl.KEY_LEFT, 'left'), (rl.KEY_RIGHT, 'right'), (rl.KEY_UP, 'up'),
                    (rl.KEY_DOWN, 'down'), (rl.KEY_TAB, 'tab'), (rl.KEY_HOME, 'home'), (rl.KEY_END, 'end')]

    def feed_keys(self, io):
        """typing goes to ImGui while a dialog is up (characters, and the keys a text box needs)"""
        if View.KEYS is None:
            View.KEYS = [(rl.KEY_BACKSPACE, imgui.Key.backspace), (rl.KEY_DELETE, imgui.Key.delete),
                         (rl.KEY_ENTER, imgui.Key.enter), (rl.KEY_KP_ENTER, imgui.Key.keypad_enter),
                         (rl.KEY_ESCAPE, imgui.Key.escape), (rl.KEY_LEFT, imgui.Key.left_arrow),
                         (rl.KEY_RIGHT, imgui.Key.right_arrow), (rl.KEY_HOME, imgui.Key.home),
                         (rl.KEY_END, imgui.Key.end), (rl.KEY_TAB, imgui.Key.tab),
                         (rl.KEY_LEFT_CONTROL, imgui.Key.left_ctrl), (rl.KEY_LEFT_SHIFT, imgui.Key.left_shift),
                         (rl.KEY_A, imgui.Key.a), (rl.KEY_C, imgui.Key.c), (rl.KEY_V, imgui.Key.v), (rl.KEY_X, imgui.Key.x)]
        for rk, ik in View.KEYS:
            io.add_key_event(ik, rl.is_key_down(rk))
        io.add_key_event(imgui.Key.mod_ctrl, rl.is_key_down(rl.KEY_LEFT_CONTROL) or rl.is_key_down(rl.KEY_RIGHT_CONTROL))
        io.add_key_event(imgui.Key.mod_shift, rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT))
        ch = rl.get_char_pressed()
        while ch:
            io.add_input_character(ch)
            ch = rl.get_char_pressed()

    def draw_dialog(self):
        """answer: the prompt and its buttons (the last is the default: Return); ask: a text box, OK, Cancel
        (Escape); file/folder: a path in the stack's files folder"""
        d = self.dialog
        imgui.set_next_window_pos(imgui.ImVec2(rl.get_screen_width() / 2, rl.get_screen_height() / 3),
                                  imgui.Cond_.always, imgui.ImVec2(0.5, 0.5))
        imgui.set_next_window_focus()
        flags = (imgui.WindowFlags_.no_collapse | imgui.WindowFlags_.always_auto_resize | imgui.WindowFlags_.no_move
                 | imgui.WindowFlags_.no_saved_settings)
        imgui.begin((d['title'] or ' ') + '##xtdialog', None, flags)
        if d['icon']:
            col = {'error': (1, 0.4, 0.4, 1), 'warning': (1, 0.8, 0.3, 1)}.get(d['icon'], (0.5, 0.8, 1, 1))
            imgui.text_colored(imgui.ImVec4(*col), d['icon'].upper())
        imgui.push_text_wrap_pos(420 * self.scale)
        imgui.text_unformatted(d['prompt'])
        imgui.pop_text_wrap_pos()
        if d['typing']:
            if not d['focused']:
                imgui.set_keyboard_focus_here()
                d['focused'] = True
            fl = imgui.InputTextFlags_.password if d['sub'] == 'password' else 0
            imgui.set_next_item_width(380 * self.scale)
            _, d['text'] = imgui.input_text('##xtinput', d['text'], fl)
            if d['sub'] in ('file', 'files', 'folder', 'folders'):
                self.draw_browser(d)
        for i, b in enumerate(d['buttons']):
            if i:
                imgui.same_line()
            if imgui.button(b + '##b%d' % i):
                d['done'] = b
        imgui.end()
        if d['done'] is None and (imgui.is_key_pressed(imgui.Key.enter) or imgui.is_key_pressed(imgui.Key.keypad_enter)):
            d['done'] = d['buttons'][-1]
        if d['done'] is None and d['typing'] and imgui.is_key_pressed(imgui.Key.escape):
            d['done'] = 'Cancel'

    def draw_browser(self, d):
        """answer folder / file: the folders (and files) where the path points; a click goes in or picks"""
        here = d['text'].rstrip('/') or '/'
        if not os.path.isdir(here):
            here = os.path.dirname(here) or '/'
        try:
            names = sorted(os.listdir(here), key=str.lower)
        except OSError:
            names = []
        dirs = [n for n in names if not n.startswith('.') and os.path.isdir(os.path.join(here, n))]
        files = [] if d['sub'].startswith('folder') else [n for n in names if os.path.isfile(os.path.join(here, n))]
        imgui.begin_child('##xtbrowse', imgui.ImVec2(380 * self.scale, 260 * self.scale), imgui.ChildFlags_.borders)
        if imgui.selectable('..##up', False)[0]:
            d['text'] = (os.path.dirname(here) or '/') + '/'
        for n in dirs:
            if imgui.selectable('[%s]##d%s' % (n, n), False)[0]:
                d['text'] = os.path.join(here, n) + '/'
        for n in files:
            if imgui.selectable(n + '##f' + n, d['text'] == os.path.join(here, n))[0]:
                d['text'] = os.path.join(here, n)
        imgui.end_child()

    def dialog_frames(self, kind, sub, icon, prompt, extra, title):
        """a script shows answer/ask: draw until a button is clicked (the handler waits) -> (it, the result)"""
        self.reveal()
        self.wake()
        typing = kind == 'ask' or sub in ('file', 'files', 'folder', 'folders')
        text = ''
        if kind == 'ask' and extra and not sub:
            text = extra[0]
        if sub in ('file', 'files', 'folder', 'folders'):
            text = self.rt.host.folders['documents'] + '/'
            if extra and self.rt.real_folders:       # answer folder "..." with "<where to start>"
                start = self.rt.host.real_path(extra[0])
                if os.path.isdir(start):
                    text = start.rstrip('/') + '/'
        buttons = (extra or ['OK']) if (kind == 'answer' and not sub) else ['Cancel', 'OK']
        self.dialog = {'kind': kind, 'sub': sub, 'icon': icon, 'prompt': prompt, 'title': title, 'typing': typing,
                       'text': text, 'buttons': buttons, 'done': None, 'focused': False}
        try:
            while not self.should_close() and self.dialog['done'] is None:
                rl.begin_drawing()
                self.draw_card()
                self.draw_panel()
                rl.end_drawing()
                self.after_frame()
            done, text = self.dialog['done'], self.dialog['text']
        finally:
            self.dialog = None
        if done is None:                          # the window closed while the dialog was up
            return '', 'cancel'
        if kind == 'answer' and not sub:
            return done, ''
        if done == 'Cancel':
            return '', 'cancel'
        if sub in ('file', 'files', 'folder', 'folders'):
            if self.rt.real_folders:                  # a real folder: the real path (real_app also writes there)
                return (text.rstrip('/') if sub.startswith('folder') else text) or '/', ''
            return self.rt.host.sandboxed(text), ''
        return text, ''

    def wait_frames(self, ms):
        """a script waits: keep drawing (no clicks or timers, as LiveCode's wait without messages)"""
        self.wake()
        end = rl.get_time() + ms / 1000.0
        while rl.get_time() < end and not self.should_close():
            rl.begin_drawing()
            self.draw_card()
            self.draw_panel()
            rl.end_drawing()
            self.after_frame()

    def save_errors(self):
        """the owner's own window: every script error goes to rt.error_log at once, with what was clicked before it (his
        question of 23 Dec: does the panel write a file somewhere you can read?)"""
        rt = self.rt
        n = len(rt.errors)
        if n < self.errors_saved:
            self.errors_saved = 0
        if n > self.errors_saved:
            new, self.errors_saved = rt.errors[self.errors_saved:n], n
            try:
                with open(rt.error_log, 'a', encoding='utf-8') as f:
                    for msg, obj, err in new:
                        f.write('%s  %s: %s in %s: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), rt.default_stack.name, msg, obj, err))
                    f.write('      before it: %s\n' % ', '.join(getattr(rt, 'log_clicks', [])[-6:]))
            except OSError:
                pass

    def after_frame(self):
        """after every drawn frame (the main loop, waits, menus, dialogs): a close-box click in play mode ends
        the program at once, whatever the scripts are doing (the owner, 25 Nov: the close box is absolute).
        With the window rules a click is counted here, once a frame (raylib says it for one frame only), and
        answered with closeStackRequest by the main loop (run) once the scripts are back there; a second
        click before that closes for sure (a script that never gets back)"""
        if getattr(self.rt, 'error_log', None):
            self.save_errors()
        if self.on_close is not None or not self.rules:
            self.should_close()
            return
        if rl.window_should_close():
            if self.close_asked > self.close_done:
                self.force_close = True
            self.close_asked += 1

    def should_close(self):
        """the close box was clicked; in play mode (on_close) the program ends here and never returns.
        With the window rules: only when the window must end now (closed by a script, or a second click)"""
        if self.on_close is None and self.rules:
            return self.force_close or self.rt.closed
        c = rl.window_should_close()
        if c and self.on_close is not None:
            self.save_window()
            cb, self.on_close = self.on_close, None
            cb()
        return c

    idling = False
    was_playing = ()
    sleeping = False
    card_cache = None

    def wake(self):
        """a wait, menu or dialog loop starts: frames must keep coming even with no input"""
        if self.sleeping:
            self.sleeping = False
            rl.disable_event_waiting()

    def draw_cached_card(self):
        """the card from a picture made once when the window went idle (and again if the window's size changed)"""
        w, h = rl.get_screen_width(), rl.get_screen_height()
        c = self.card_cache
        if c is None or (c.texture.width, c.texture.height) != (w, h) or self.cache_dirty:
            if c is None or (c.texture.width, c.texture.height) != (w, h):
                if c is not None:
                    rl.unload_render_texture(c)
                c = self.card_cache = rl.load_render_texture(w, h)
            if self.fx.refresh():                 # effect textures first: no texture pass inside another
                self.fx.prepare()
                self.fx_ready = True
            rl.end_drawing()                      # drawing into the picture happens outside the window's frame
            rl.begin_texture_mode(c)
            rl.clear_background(rl.BLANK)
            self.draw_card()
            rl.end_texture_mode()
            rl.begin_drawing()
            self.cache_dirty = False
        rl.rl_set_blend_factors(1, 0, 0x8006)     # copied as it is (GL ONE, ZERO, ADD): blending it again would
        rl.begin_blend_mode(rl.BLEND_CUSTOM)      # darken soft edges, whose alpha the picture keeps
        rl.draw_texture_rec(c.texture, rl.Rectangle(0, 0, w, -h), rl.Vector2(0, 0), rl.WHITE)
        rl.end_blend_mode()

    IDLE_AFTER = 0.5          # seconds with nothing happening before the window slows down
    PLAY_FPS = 30             # idle, but a GIF plays: looked at this often, drawn again only when its frame changes
    IDLE_FPS = 10             # frames a second while idle: a click or key is seen within 0.1 s, then back to 60

    def active(self):
        """did anything happen this frame that wants smooth drawing: the mouse moved, a button or key, the
        wheel, a script changed an object, a `send ... in` due soon, a mouse-look game"""
        rt = self.rt
        changed, rt.changed = getattr(rt, 'changed', False), False
        if changed or self.captured or rt.held_codes or rt.keys_down or rt.button_down:
            return True
        d = rl.get_mouse_delta()
        if d.x or d.y or rl.get_mouse_wheel_move() or rl.get_key_pressed() or rl.is_window_resized():
            return True
        if any(rl.is_mouse_button_down(b) for b in (0, 1, 2)):
            return True
        return bool(rt.timers) and rt.timers[0][0] - rt.clock < 250

    def run(self):
        self.rt.on_wait = self.wait_frames
        self.rt.on_menu = self.menu_frames
        self.rt.on_dialog = self.dialog_frames
        self.rt.open()
        if not self.rt.closed:
            self.reveal()
        last_active, fps = time.perf_counter(), 60
        while not self.should_close() and not self.rt.closed:
            self.frame()
            if self.close_asked > self.close_done:    # the close box (window rules): closeStackRequest
                self.close_done = self.close_asked
                self.close_request()
                if self.rt.closed:
                    break
            now = time.perf_counter()
            if self.active():
                last_active = now
            busy = now - last_active < self.IDLE_AFTER
            playing = [] if busy else self.playing()
            want = 60 if busy else self.PLAY_FPS if playing else self.IDLE_FPS
            if playing != self.was_playing:
                self.was_playing = playing
                self.cache_dirty = True           # a GIF went on: one fresh picture of the card
            if want != fps:                       # nothing happening: fewer frames (owner 26 Nov: CPU while idle)
                fps = want
                rl.set_target_fps(fps)
                self.idling = fps != 60
                self.cache_dirty = True           # going idle: one fresh picture; back to work: drawn each frame
            # idle with no `send ... in` waiting: sleep until the mouse, a key, the close box or the window
            # system wakes it (nothing else can make a script run); else the frames go on
            sleep = self.idling and not playing and not self.rt.timers and not self.cache_dirty and self.rt.focused is None   # (a caret blinks)
            if sleep != self.sleeping:
                self.sleeping = sleep
                (rl.enable_event_waiting if sleep else rl.disable_event_waiting)()
        self.save_window()
        self.rt.close_stack()
        self.close()

    def snapshot(self, path, frames=2):
        self.follow_stack_size()
        for _ in range(frames):
            rl.begin_drawing()
            self.draw_card()
            self.draw_panel()
            if _ == frames - 1:
                img = rl.load_image_from_screen()
                rl.export_image(img, path)
                rl.unload_image(img)
            rl.end_drawing()

    def close(self):
        self.fx.close()
        imgui.backends.opengl3_shutdown()
        imgui.destroy_context()
        rl.close_window()
