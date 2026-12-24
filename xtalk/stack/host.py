"""StackHost: the interpreter's host for real stack objects (the in-memory one is xtalk/host.py).

The interpreter names objects with text (`graphic "Box1" of stack "X"`, `button id 1004 of card id 1002
of stack "X"`, `field 1`); this host finds the object, reads and sets its properties, and runs the
engine's commands (show, hide, send, dispatch, go, answer...). Rules measured in LiveCode are in
docs/LIVECODE_FACTS.md ("Objects and messages").
"""
import math, os, re, subprocess, sys
from ..host import Host
from ..values import TargetName, XtError, to_num, to_text
from ..parser import tokenize, ORDINALS
from .model import CHANGES, CONTROL_TYPES, to_xtalk, Obj, Props, regular_points
from . import styled

TYPE = {'button': 'button', 'btn': 'button', 'field': 'field', 'fld': 'field', 'graphic': 'graphic',
        'grc': 'graphic', 'image': 'image', 'img': 'image', 'group': 'group', 'grp': 'group',
        'scrollbar': 'scrollbar', 'scrollbars': 'scrollbar', 'player': 'player', 'widget': 'widget',
        'control': 'control', 'card': 'card', 'cd': 'card', 'stack': 'stack', 'background': 'group',
        'bkgnd': 'group', 'bg': 'group', 'buttons': 'button', 'fields': 'field', 'graphics': 'graphic',
        'images': 'image', 'groups': 'group', 'controls': 'control', 'cards': 'card', 'players': 'player'}
EFFECTS = {'outerglow': 'outerGlow', 'innerglow': 'innerGlow', 'dropshadow': 'dropShadow',   # graphic effects:
           'innershadow': 'innerShadow', 'coloroverlay': 'colorOverlay'}       # an array each (docs/SHADERS.md)


# measured in LiveCode 9.6.3, 28 Nov (docs/LIVECODE_FACTS.md, "Graphic effects"): each effect's keys, and what
# LiveCode fills in when a script sets one key of an object with no such effect
_FX_GLOW = ('size', 'color', 'filter', 'opacity', 'spread', 'blendmode', 'range')
_FX_SHADOW = ('size', 'color', 'filter', 'opacity', 'spread', 'blendmode', 'angle', 'distance')
FX_KEYS = {'outerglow': _FX_GLOW, 'innerglow': _FX_GLOW + ('source',), 'innershadow': _FX_SHADOW,
           'dropshadow': _FX_SHADOW + ('knockout',), 'coloroverlay': ('color', 'opacity', 'blendmode')}
FX_DEFAULTS = {'size': 5, 'color': '0,0,0', 'filter': 'box3pass', 'opacity': 191, 'spread': 0,
               'blendmode': 'normal', 'range': 255, 'angle': 60, 'distance': 5, 'knockout': 'true', 'source': 'edge'}
_FX_CHOICES = {'filter': ('gaussian', 'box1pass', 'box2pass', 'box3pass'), 'source': ('edge', 'center'),
               'knockout': ('true', 'false'),
               'blendmode': ('normal', 'multiply', 'screen', 'overlay', 'darken', 'lighten', 'colordodge',
                             'colorburn', 'hardlight', 'softlight', 'difference', 'exclusion', 'hue',
                             'saturation', 'color', 'luminosity')}


def fx_value(p, key, value):
    """one effect key's value as LiveCode stores it: numbers rounded half up, below 0 -> 0, size/opacity/spread/
    range at most 255, angle 360 -> 0; colour as r,g,b; words lower case. A bad value: an error, as in LiveCode"""
    if key in ('size', 'opacity', 'spread', 'range', 'distance', 'angle'):
        try:
            n = float(to_num(value))
        except (XtError, ValueError, TypeError):
            raise XtError("set: can't set property %s[%s]" % (EFFECTS[p], key))
        n = max(0, int(math.floor(n + 0.5)))
        if key == 'angle':
            n %= 360
        elif key != 'distance':
            n = min(255, n)
        return n
    if key == 'color':
        from .styled import parse_colour
        c = parse_colour(to_text(value))
        if c is None:
            raise XtError("set: can't set property %s[color]" % EFFECTS[p])
        return '%d,%d,%d' % c
    t = to_text(value).strip().lower()
    if t not in _FX_CHOICES.get(key, ()):
        raise XtError("set: can't set property %s[%s]" % (EFFECTS[p], key))
    return t


def effect_of(o, p):
    """o's effect p (canonical, lower case) as its array (a dict), or None"""
    for k in o.props.keys_for(p):
        v = o.props[k]
        if isinstance(v, dict) and v:
            return v
    return None


GEOMETRY = {'rect', 'rectangle', 'left', 'top', 'right', 'bottom', 'width', 'height', 'loc', 'location',
            'topleft', 'topright', 'bottomleft', 'bottomright'}
SYNONYM = {'backcolor': 'backgroundcolor', 'forecolor': 'foregroundcolor', 'hilitecolor': 'hilitecolor',
           'bordercolor': 'bordercolor', 'hilited': 'hilite', 'vis': 'visible', 'textcolor': 'foregroundcolor'}


_CANON = {}


def canon(p):
    """one name for LiveCode's synonyms (backColor = backgroundColor...); remembered (a frame asks millions of times)"""
    c = _CANON.get(p)
    if c is None:
        q = p.lower()
        c = _CANON[p] = SYNONYM.get(q, q)
    return c


COMMANDS_QUIET = {'lock', 'unlock', 'beep', 'flushevents', 'set'}


def _in_polygon(x, y, pts):
    """even-odd rule"""
    inside = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _near_polyline(x, y, pts, d):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] or pts):
        dx, dy = x2 - x1, y2 - y1
        k = 0 if dx == dy == 0 else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        if (x - x1 - k * dx) ** 2 + (y - y1 - k * dy) ** 2 <= d * d:
            return True
    return False


_SCRIPT_PYTHON = []


def windows_env():
    """Windows' own settings (SystemRoot, USERPROFILE...), names in lower case: cmd.exe's `set`, asked once"""
    if not hasattr(windows_env, 'v'):
        windows_env.v = {}
        try:
            r = subprocess.run(['cmd.exe', '/d', '/c', 'set'], cwd='/mnt/c', capture_output=True, timeout=20)
            for line in r.stdout.decode('utf-8', 'replace').splitlines():
                k, eq, v = line.rstrip('\r').partition('=')
                if eq and k:
                    windows_env.v[k.lower()] = v
        except (OSError, subprocess.TimeoutExpired):
            pass
    return windows_env.v


def script_python():
    """the Python that shell() starts scripts with: XTALK_SCRIPT_PYTHON, else this one if it has Tkinter
    (TKInter-izer's programs are Tk windows), else a Windows Python (WSL has none with Tkinter today)"""
    if os.environ.get('XTALK_SCRIPT_PYTHON'):
        return os.environ['XTALK_SCRIPT_PYTHON']
    if not _SCRIPT_PYTHON:
        import glob, importlib.util
        found = sys.executable
        if importlib.util.find_spec('tkinter') is None:
            for pat in ('/mnt/c/Users/*/AppData/Local/python/pythoncore-*/python.exe',
                        '/mnt/c/Users/*/AppData/Local/Programs/Python/Python3*/python.exe',
                        '/mnt/c/Program Files/Python3*/python.exe'):
                hits = sorted(glob.glob(pat))
                if hits:
                    found = hits[-1]
                    break
        _SCRIPT_PYTHON.append(found)
    return _SCRIPT_PYTHON[0]


def ints(text, n):
    parts = [p for p in str(text).split(',')]
    if len(parts) != n:
        raise XtError('set: bad value %r' % text)
    return [int(math.floor(to_num(p) + 0.5)) for p in parts]


class SentMessage(str):
    """what `send "Name a, b"` sends: the name, with the values the sender had for a and b"""
    def __new__(cls, name, args):
        m = super().__new__(cls, name)
        m.args = args
        return m


class StackHost(Host):
    def __init__(self, rt):
        super().__init__()
        self.rt = rt
        self.real_files = True
        self.gone = set()            # files `delete file` took away in a sandboxed run: delete_file
        self.not_saved = []          # stacks a script asked to save: Python writes no stack files (save)
        self.folders = {}            # specialFolderPath name (lower) -> folder, set by the runtime
        try:                         # xt3d calls that open files take the script's paths (C:/xt3d/...) as LiveCode
            from .. import xt3d      # does: read where they are, written where this runtime writes (x1-04)
            xt3d.PATHS['read'] = self.real_path
            xt3d.PATHS['write'] = self.xt3d_write_path
            xt3d.CLOSED[0] = False   # a new stack: no script has closed its xt3d window
        except ImportError:          # no raylib in this Python: no xt3d calls either
            pass

    # ------------------------------------------------------------ names
    def stack_ref(self, st):
        """how a long id / long name names a stack: `stack "Name"`; a script-only stack loaded from a file by
        its path, as `the filename` gives it (measured 27 Nov: `stack "C:/.../lidSO.livecodescript"`, its cards
        and controls too). LiveCode does the same for any main stack with a file (a saved stack); here only the
        script-only ones, so the harvest's own stack keeps its name."""
        fn = getattr(st, 'filename', '')
        if fn and st is not self.rt.harvest.main and getattr(st, 'mainstack', None) is st:
            return 'stack "%s"' % fn
        return 'stack "%s"' % st.name

    def long_id(self, o):
        if o.type == 'stack':
            return self.stack_ref(o)
        if o.type == 'card':
            return 'card id %d of %s' % (o.id, self.stack_ref(o.stack))
        out = '%s id %d' % (o.type, o.id)
        p = o.parent
        while p is not None and p.type == 'group':
            out += ' of group id %d' % p.id
            p = p.parent
        return out + ' of card id %d of %s' % (o.card.id if o.card else 0, self.stack_ref(o.stack))

    def name_of(self, o, form=''):
        if form == 'short':
            return o.name if o.name else ('%s id %d' % (o.type, o.id))
        if o.type == 'stack':
            return self.stack_ref(o) if form == 'long' else 'stack "%s"' % o.name
        base = '%s "%s"' % (o.type, o.name) if o.name else '%s id %d' % (o.type, o.id)
        if form == 'long':
            if o.type == 'card':
                return base + ' of %s' % self.stack_ref(o.stack)
            return base + ' of card id %d of %s' % (o.card.id if o.card else 0, self.stack_ref(o.stack))
        return base

    @property
    def current(self):
        """what `this card` / `this stack` name (the interpreter asks for it)"""
        st = self.rt.work_stack
        return {'card': self.long_id(st.current), 'stack': self.long_id(st), 'background': self.long_id(st.current)}

    @current.setter
    def current(self, v):
        pass

    # ------------------------------------------------------------ finding objects
    TEMPLATES = {'templategraphic': 'graphic', 'templatebutton': 'button', 'templatefield': 'field',
                 'templateimage': 'image', 'templatescrollbar': 'scrollbar', 'templategroup': 'group',
                 'templateplayer': 'player', 'templatecard': 'card', 'templatestack': 'stack'}
    TEMPLATE_RECT = [-1, -1, 127, 31]          # measured 25 Nov: width 40 on the template gave 43,-1,83,31

    def template(self, typ):
        """the templateGraphic (Button...): an object whose settings the next create copies"""
        t = self.rt.templates.get(typ)         # one for the whole program, whatever stack a script works in
        if t is None:
            t = Obj(typ, {'type': typ, 'rect': list(self.TEMPLATE_RECT)}, self.rt.work_stack, None)
            self.rt.templates[typ] = t
        return t

    def resolve(self, desc, must=True):
        if type(desc) is TargetName and desc.obj.stack.ids.get(desc.obj.id) is desc.obj:
            return desc.obj
        d = desc.strip()
        if d.lower().replace('the ', '') in self.TEMPLATES:
            return self.template(self.TEMPLATES[d.lower().replace('the ', '')])
        if not d:
            if must:
                raise XtError('no such object')
            return None
        try:
            toks = [t for t in tokenize(d) if t[0] not in ('nl', 'eof')]
        except XtError:
            toks = []
        segs, cur = [], []
        for t in toks:
            if t[0] == 'id' and t[1].lower() == 'of':
                segs.append(cur)
                cur = []
            else:
                cur.append(t)
        segs.append(cur)
        try:
            o = self._walk(list(reversed(segs)))
        except (XtError, IndexError, ValueError):
            o = None
        if o is None and must:
            raise XtError('no such object: %s' % desc)
        return o

    def _walk(self, segs):
        rt = self.rt
        stack, card, group = None, None, None
        target = None
        for seg in segs:
            if not seg:
                return None
            ordinal = None
            if seg[0][0] == 'id' and seg[0][1].lower() in ORDINALS and len(seg) > 1:
                ordinal = seg[0][1].lower()
                seg = seg[1:]
            if seg[0][0] == 'id' and seg[0][1].lower() == 'this':
                seg = seg[1:]
                kind = TYPE.get(seg[0][1].lower())
                st = stack or rt.work_stack
                target = st if kind == 'stack' else st.current
                if kind == 'stack':
                    stack = target
                else:
                    card = target
                continue
            kind = TYPE.get(seg[0][1].lower()) if seg[0][0] == 'id' else None
            if kind is None:
                return None
            rest = seg[1:]
            how, val = None, None
            if ordinal:
                how, val = 'ord', ordinal
            elif rest and rest[0][0] == 'id' and rest[0][1].lower() == 'id':
                how, val = 'id', int(float(rest[1][1]))
            elif rest and rest[0][0] == 'str':
                how, val = 'name', rest[0][1]
            elif rest and rest[0][0] == 'num':
                how, val = 'num', int(float(rest[0][1]))
            elif rest:
                how, val = 'name', ' '.join(t[1] for t in rest)
            else:
                return None
            if kind == 'stack':
                stack = self._find_stack(how, val)
                target = stack
                if stack is None:
                    return None
                continue
            st = stack or (card.stack if card else rt.work_stack)
            if kind == 'card':
                card = self._pick(st.children, how, val)
                target = card
                if card is None:
                    return None
                continue
            holder = group if group is not None else (card or st.current)
            if how == 'name':
                target = holder.named(kind, val)
            elif how == 'id':
                o = st.ids.get(val)
                target = o if o is not None and o.type in CONTROL_TYPES and (kind == 'control' or o.type == kind) else None
            else:
                target = self._pick([o for o in holder.flat() if kind == 'control' or o.type == kind], how, val)
            if target is None:
                return None
            if target.type == 'group':
                group = target
        return target

    def library(self, desc):
        """the stack of `start using stack X`: one in memory by name, else a script-only stack file"""
        o = self.resolve(desc, must=False)
        if o is not None and o.type == 'stack':
            return o
        m = re.match(r'\s*stack\s+"(.*)"\s*$', desc, re.S)
        path = self.real_path(m.group(1)) if m else ''
        if path and os.path.isfile(path):
            return self.rt.script_stack(path)
        raise XtError("start using: can't find stack %s" % desc)

    def _find_stack(self, how, val):
        if how == 'name':
            if '/' in val.replace('\\', '/'):      # a stack's long id by its file (a script-only stack): no new read
                f = val.replace('\\', '/').lower()
                for s in self.rt.harvest.stacks:
                    if (getattr(s, 'filename', '') or '').replace('\\', '/').lower() == f:
                        return s
            v = val.replace('\\', '/').split('/')[-1]
            for s in self.rt.harvest.stacks:
                if s.name.lower() in (val.lower(), v.lower()) or os.path.basename(s.node.get('file', '')).lower() == v.lower():
                    return s
            if '/' in val.replace('\\', '/'):        # stack "<path of a file>": LiveCode opens the file into memory
                path = self.real_path(val)
                if path and os.path.isfile(path) and path.lower().endswith(('.livecodescript', '.livecode')):
                    return self.rt.script_stack(path)
            return None
        return self._pick(self.rt.harvest.stacks, how, val)

    @staticmethod
    def _pick(objs, how, val):
        if how == 'id':
            return next((o for o in objs if o.id == val), None)
        if how == 'num':
            return objs[val - 1] if 1 <= val <= len(objs) else None
        if how == 'ord':
            if not objs:
                return None
            n = ORDINALS[val]
            if val == 'last':
                return objs[-1]
            if val == 'middle':
                return objs[(len(objs) + 1) // 2 - 1]
            if val == 'any':
                return objs[0]
            return objs[n - 1] if 1 <= n <= len(objs) else None
        v = val.lower()
        return next((o for o in objs if o.name.lower() == v), None)

    def select(self, desc, mode, s, e):
        """select ... of field F: the focus goes there with the caret / selection; select empty: no focus"""
        rt = self.rt
        if desc is None:
            rt.set_focus(None)
            return
        o = self.resolve(desc)
        if o.type != 'field':
            return
        if self.obj_prop(o, 'listbehavior') == 'true' and mode not in ('before', 'after') and (s, e) != (0, 0):
            a = o.text.count('\n', 0, s) + 1       # select line 3 of a list field hilites it (measured 22 Dec; a script's
            b = a + o.text.count('\n', s, max(s, e - 1))      # choice sends no selectionChanged)
            o.props['hilitedLines'] = ','.join(str(n) for n in range(a, b + 1))
            rt.changed = True
            return
        if rt.focused is not o:
            rt.set_focus(o)
        if (s, e) == (0, 0):                   # "text of field": the whole text
            s, e = 0, len(o.text)
        rt.sel = (e, e) if mode == 'after' else (s, s) if mode == 'before' else (s, e)
        rt.changed = True

    def create(self, typ, name, invisible, group):
        """create (measured 25 Nov): a new object with the next id of the stack, on top of the current card
        (or in the group); 128x32 centred on the card unless the template's rect was changed; the template's
        settings copied; no name unless given. A new card is gone to. Returns the long id (into it)."""
        rt = self.rt
        rt.paths_changed()
        rt.fx_version = getattr(rt, 'fx_version', 0) + 1     # the template may carry an effect
        if typ == 'stack':
            return self.create_stack(name, invisible)
        # in the stack of the card or group named; with none named, in the defaultStack (measured 20 Dec)
        parent = self.resolve(group) if group and typ != 'card' else None
        st = parent.stack if parent is not None else rt.work_stack
        new_id = max([st.id] + list(st.ids.keys())) + 1
        t = rt.templates.get(typ)
        if typ == 'card':
            o = Obj('card', {'type': 'card', 'name': name, 'id': new_id}, st, st)
            o.number = len(st.children) + 1
            st.ids[new_id] = o
            st.children.append(o)
            rt.go_card(o)
            return self.name_of(o, 'long')
        if parent is None:
            parent = st.current
        if parent.type not in ('card', 'group'):
            raise XtError("create: can't create in %s" % self.name_of(parent))
        card = parent if parent.type == 'card' else parent.card or st.current
        node = {'type': typ, 'name': name, 'id': new_id, 'layer': len(card.flat()) + 1}
        o = Obj(typ, node, st, parent)
        if t is not None:
            o.props = Props(t.props)
            o.custom = dict(t.custom)
            o.text, o.points = t.text, (list(t.points) if t.points else None)
        if t is not None and t.rect != self.TEMPLATE_RECT:
            o.rect = list(t.rect)
        else:
            w, h = card.width, card.height
            cx, cy = w // 2, h // 2
            o.rect = [cx - 64, cy - 16, cx + 64, cy + 16]
        if invisible:
            o.props['visible'] = 'false'
        st.ids[new_id] = o
        parent.children.append(o)
        if parent.type == 'group':
            parent.changed_inside()
        if typ == 'group' and (t is None or t.rect == self.TEMPLATE_RECT):
            o.changed_inside()                 # empty: as big as its margins
        rt.changed = True
        return self.long_id(o)                 # by its ids, the groups it is in too (measured 20 Dec)

    def relayer(self, card):
        for k, c in enumerate(card.flat(), 1):
            c.layer = k

    def group(self, descs):
        """group A and B...: a new group of controls that sit on one card (measured 23 Dec, both engines the same).
        The controls keep the order they are listed in; the group's rect is theirs and a margin of 4 all round (the
        templateGroup is not used); it goes on top of the card, or just under the topmost group when that one is on top
        and has controls in it. Its long id is left in `it`; `the result` is empty"""
        rt = self.rt
        objs = []
        for d in descs:
            o = self.resolve(d)
            if o not in objs:
                objs.append(o)
        if not objs:
            return ''                          # `group` alone groups what is selected in the IDE: nothing here
        card = objs[0].parent
        if any(o.type in ('stack', 'card') or o.parent is not card for o in objs) or card.type != 'card':
            raise XtError("group: can't group that (the controls must be on one card, in no group)")
        st = card.stack
        rt.paths_changed()
        rt.fx_version = getattr(rt, 'fx_version', 0) + 1
        new_id = max([st.id] + list(st.ids.keys())) + 1
        g = Obj('group', {'type': 'group', 'name': '', 'id': new_id, 'layer': 0}, st, card)
        g.props['margins'] = '4'
        g.rect = [min(o.rect[0] for o in objs) - 4, min(o.rect[1] for o in objs) - 4,
                  max(o.rect[2] for o in objs) + 4, max(o.rect[3] for o in objs) + 4]
        for o in objs:
            card.children.remove(o)
            o.parent = g
            g.children.append(o)
        top = card.children[-1] if card.children else None
        under = top is not None and top.type == 'group' and len(top.children) > 0
        card.children.insert(len(card.children) - (1 if under else 0), g)
        st.ids[new_id] = g
        self.relayer(card)
        rt.changed = True
        self.cmd_it = self.long_id(g)
        return ''

    def ungroup(self, desc):
        """ungroup G: its controls take its place on the card, in their order; the group is gone (measured 23 Dec)"""
        rt = self.rt
        g = self.resolve(desc)
        if g.type != 'group':
            raise XtError('ungroup: not a group')
        holder = g.parent
        rt.paths_changed()
        rt.fx_version = getattr(rt, 'fx_version', 0) + 1
        i = holder.children.index(g)
        kids = list(g.children)
        holder.children.remove(g)
        for k, o in enumerate(kids):
            o.parent = holder
            holder.children.insert(i + k, o)
        g.children = []
        g.stack.ids.pop(g.id, None)
        rt.ctx.pop(id(g), None)
        self.relayer(g.card if g.card is not None else holder)
        rt.changed = True
        return ''

    def save(self, desc):
        """save stack X [as path]: Python can not write a stack file (its format belongs to the xTalk engines), so the file
        is NEVER touched, neither the stack's own nor the one named: what is there stays whole. The result says so in the
        engine's words for a file it can not write (measured 23 Dec), so a script that looks knows it is not saved"""
        o = self.resolve(desc)
        if o.type != 'stack':
            raise XtError('save: not a stack')
        if o.stack.name not in self.not_saved:
            self.not_saved.append(o.stack.name)
            if getattr(self.rt, 'real_app', False):
                print('not saved (Python writes no stack files): stack "%s"' % o.stack.name, flush=True)
        return "can't open stack file"

    def create_stack(self, name, invisible):
        """create [invisible] stack "X" (measured 27 Nov, LIVECODE_FACTS): a main stack of its own with one card
        (no name, id 1002), rect 32,32,288,288, no filename; it is open at once (in the openStacks; a later
        `go stack` sends no open messages) but not shown; the defaultStack does not change. it = stack "X" """
        from .model import Stack
        rt = self.rt
        name = name or 'Untitled 1'
        node = {'type': 'stack', 'name': name, 'id': 1001, 'role': 'main', 'rect': [32, 32, 288, 288],
                'cards': [{'type': 'card', 'name': '', 'id': 1002, 'number': 1, 'controls': []}]}
        from .model import LIVECODE_TYPE_DEFAULTS
        st = Stack(node, rt.harvest.folder, (rt.harvest.manifest.get('typeDefaults') if isinstance(rt.harvest.manifest, dict)
                                             else None) or LIVECODE_TYPE_DEFAULTS)
        st.mainstack = st
        st.filename = ''
        st.made = True                         # by a script: destroyStack frees it, also once it has a fileName
        st.props['visible'] = 'false' if invisible else 'true'
        rt.harvest.stacks.append(st)
        rt.opened.add(id(st))
        rt.names_changed()
        return 'stack "%s"' % name

    def delete_obj(self, desc):
        """delete graphic "x": it goes; anything pointing at it lets go"""
        rt = self.rt
        rt.paths_changed()
        o = self.resolve(desc)
        if o.type == 'stack' and o is not rt.harvest.main:
            # a stack made by create stack, loaded from its file, or a substack (ISSUES 0066). Measured 20 Dec in both
            # engines: an open one gets closeCard and closeStack, then deleteStack, all to its card; its pending messages
            # go; the defaultStack is the stack before it again
            if id(o) in rt.opened:
                if o is rt.first_stack and o is not rt.default_stack:
                    rt.first_stack = rt.default_stack
                rt.leave_stack(o, closing=True)
            if o.current is not None:
                rt.engine_message(o.current, 'deleteStack')
            rt.forget_stack(o)
            return
        if o.type == 'stack':
            raise XtError("delete: can't delete the program's own stack")
        holder = o.stack if o.type == 'card' else o.parent
        if holder is None or o not in holder.children:
            raise XtError("delete: can't delete that")
        if o.type == 'card' and len(holder.children) == 1:
            raise XtError("delete: can't delete the last card")
        holder.children.remove(o)
        if holder.type == 'group':
            holder.changed_inside()
        gone = {id(x) for x in [o] + o.flat()}
        for x in [o] + o.flat():
            o.stack.ids.pop(x.id, None)
            rt.ctx.pop(id(x), None)
        if rt.focused is not None and id(rt.focused) in gone:
            rt.focused = None
        for attr in ('hover', 'pressed', 'thumb_drag', 'scroll_drag', 'sel_drag'):
            if getattr(rt, attr, None) is not None and id(getattr(rt, attr)) in gone:
                setattr(rt, attr, None)
        if rt.grabbed is not None and id(rt.grabbed[0]) in gone:
            rt.grabbed = None                   # a grab ends, no message (Dictionary, grab)
        if o.type == 'card' and o.stack.current is o:
            rt.go_card(o.stack.children[0])
        rt.changed = True

    def dialog(self, kind, sub, icon, prompt, extra, title):
        """answer / ask: the window shows it (rt.on_dialog); with no window, rt.dialog_answers gives the
        replies in order (None = Cancel); with none left, answer takes its default button, ask its default text"""
        rt = self.rt
        rt.answers.append(('%s %s' % (kind, sub)).strip() + ': ' + prompt)
        if rt.on_dialog is not None:
            return rt.on_dialog(kind, sub, icon, prompt, extra, title)
        if rt.dialog_answers:
            v = rt.dialog_answers.pop(0)
            if v is None:
                return '', ('' if kind == 'answer' and not sub else 'cancel')
            if sub in ('file', 'files', 'folder', 'folders') and not rt.real_folders:
                v = self.sandboxed(v if v.startswith('/') else os.path.join(self.folders['documents'], v))
            return v, ''
        return super().dialog(kind, sub, icon, prompt, extra, title)

    def shell(self, command):
        """shell(): a .py file inside the stack's files folder starts with Python, as its own program, and the
        stack goes on (LiveCode's shell waits; TKInter-izer's scripts, 25 Nov). Any other command: in a real
        window it runs through Windows cmd.exe (owner 26 Nov, windows_shell); in tests and surveys it is refused.
        Which Python: XTALK_SCRIPT_PYTHON if set (one with Tkinter, say), else the one running this."""
        path = command.strip().strip('"').replace('\\', '/')
        full = self.sandboxed(path)
        m = self.SELF_START.match(str(command))
        if m and self.own_file(m.group(1)):        # start "" "<this program>" -game "<folder>": a second copy
            return self.self_launch([x or y for x, y in re.findall(r'"([^"]*)"|(\S+)', m.group(2))])
        if not path.lower().endswith('.py') or full != os.path.abspath(path) or not os.path.isfile(full):
            if getattr(self.rt, 'real_app', False) and self.rt.start_programs:
                return self.windows_shell(command)
            raise XtError('shell: only a .py file in the stack\'s files folder is started (owner, 25 Nov): %s' % command)
        if not self.rt.start_programs:
            self.rt.not_started.append(full)
            return ''
        python = script_python()
        target = full
        if python.lower().endswith('.exe'):          # Windows Python: it wants a Windows path
            target = subprocess.run(['wslpath', '-w', full], capture_output=True, text=True).stdout.strip() or full
        log = open(os.path.splitext(full)[0] + '.log', 'w', encoding='utf-8')
        p = subprocess.Popen([python, target], cwd=os.path.dirname(full), stdin=subprocess.DEVNULL,
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.rt.started.append(p)
        return ''

    def windows_shell(self, command):
        """shell() in a real window (owner, 26 Nov: "fully functional file system interaction"): the command
        runs the way LiveCode runs it on Windows, through cmd.exe /c, and its output comes back (it waits;
        `start ...` returns at once). From WSL: cmd.exe starts in C:\\ (a Linux folder would make it complain)."""
        # %NAME% filled in here, as cmd.exe /c would (the command reaches cmd.exe inside a variable, and cmd
        # fills in a variable once: %SystemRoot% in LIB_MENU's Explorer recipe stayed as it was, owner 26 Nov)
        env = windows_env()
        command = re.sub(r'%([^%\s]+)%', lambda m: env.get(m.group(1).lower(), m.group(0)), str(command))
        c = command.strip()                    # cmd.exe /c takes the first and the last quote off a line that starts with one and
        if c.startswith('"') and c.count('"') > 2:       # holds more than two; out of a variable it does not, so here
            i = c.rfind('"')                   # (Comfy Games' Make a new one did nothing, 23 Dec)
            command = c[1:i] + c[i + 1:]
        print('shell (cmd.exe):', command, flush=True)    # the window's log says what went to Windows
        try:
            # handed over in a variable: as an argument, WSL turns each " into \" and eats a backslash of \\wsl$
            env = dict(os.environ, XT_CMD=str(command),
                       WSLENV=(os.environ.get('WSLENV', '') + ':XT_CMD').strip(':'))
            r = subprocess.run(['cmd.exe', '/d', '/c', '%XT_CMD%'], cwd='/mnt/c', stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=120, env=env)
        except (OSError, subprocess.TimeoutExpired) as e:
            return str(e)
        out = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')
        return out

    def within(self, desc, point):
        """within(object, point): the same rule as a click (measured 22 Dec, every style and lineSize)"""
        x, y = ints(point, 2)
        return 'true' if self.hit(self.resolve(desc), x, y) else 'false'

    def hit(self, o, x, y):
        """is the point on the object? (what a click, controlAtLoc and within() ask; ISSUES 0058, measured 22 Dec in
        9.6.3 and OXT-Beyond.) A filled graphic: its shape. Unfilled: only its line; a label or a blendLevel changes
        nothing. Anything but a graphic: its rect. (A regular graphic is not measured: as a polygon.)"""
        l, t, r, b = o.rect
        inside = l <= x < r and t <= y < b
        if o.type != 'graphic':
            return inside
        style = self.obj_prop(o, 'style')
        filled = self.obj_prop(o, 'filled') == 'true'
        try:
            ls = int(to_num(self.obj_prop(o, 'linesize')))
        except XtError:
            ls = 1
        if style in ('polygon', 'curve', 'line', 'freehand', 'regular'):
            pts = [q for q in (self.regular(o) if style == 'regular' else o.points or []) if q is not None]
            if not pts:
                return inside                      # no points yet: the whole rect, filled or not
            g = 1 + ls // 2 if ls > 0 else 0       # the line reaches this far round the points
            if not (min(p[0] for p in pts) - g <= x < max(p[0] for p in pts) + g
                    and min(p[1] for p in pts) - g <= y < max(p[1] for p in pts) + g):
                return False
            if filled and len(pts) > 2 and _in_polygon(x, y, pts):
                return True
            return _near_polyline(x, y, pts, math.sqrt(15 + (ls // 2) ** 2))
        if not inside:
            return False
        if style == 'oval':
            rx, ry = (r - l) / 2, (b - t) / 2
            cx, cy = l + rx, t + ry
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 >= 1:
                return False
            ix, iy = rx - ls - 1, ry - ls - 1      # the hole in the ring sits one pixel right and down
            return filled or ix <= 0 or iy <= 0 or ((x - cx - 1) / ix) ** 2 + ((y - cy - 1) / iy) ** 2 >= 1
        return filled or min(x - l, r - 1 - x, y - t, b - 1 - y) < ls

    def control_at_loc(self, point):
        """the controlAtLoc of "x,y": control N of the card (measured 22 Dec); empty on the card itself"""
        x, y = ints(point, 2)
        o = self.rt.control_at(x, y, self.rt.work_stack.current)
        return 'control %d' % (o.card.flat().index(o) + 1) if o is not None else ''      # among all controls, not its own kind

    def regular(self, o):
        """the corners of a regular graphic, turned by its angle"""
        try:
            n, a = to_num(self.obj_prop(o, 'polysides') or 4), to_num(self.obj_prop(o, 'angle') or 0)
        except XtError:
            n, a = 4, 0
        return regular_points(o.rect, n, a)

    def exists(self, desc):
        m = re.match(r'\s*(file|folder|directory)\s+"(.*)"\s*$', desc, re.S | re.I)
        if m:                                  # there is a file "x" / a folder "x": looked at, never changed
            path = self.real_path(m.group(2))
            if not os.path.isabs(path):
                path = os.path.join(self.default_folder, path)
            test = os.path.isfile if m.group(1).lower() == 'file' else os.path.isdir
            # a file this run wrote lives in the sandbox copy (as read_url sees it): there is a file then too
            wp = self.write_path(path)
            return test(wp) or (os.path.abspath(wp) not in self.gone and test(path))
        return self.resolve(desc, must=False) is not None

    def count(self, kind, parent):
        k = TYPE.get(kind.lower(), kind.rstrip('s'))
        if k == 'card':
            st = self.resolve(parent) if parent else self.rt.work_stack
            return len(st.children)
        where = self.resolve(parent) if parent else self.rt.work_stack.current
        if where.type == 'stack':
            where = where.current
        return sum(1 for o in where.flat() if k == 'control' or o.type == k)

    # ------------------------------------------------------------ properties
    def get_prop(self, desc, prop, key=None):
        p = prop.lower()
        if not desc:
            return self.global_prop(p)
        o = self.resolve(desc)
        if key is not None and p in EFFECTS:   # the outerGlow["size"] of X: the harvested glow's own value
            d = effect_of(o, p) or {}
            return to_text(next((v for k, v in d.items() if k.lower() == key.lower()), ''))
        if key is not None:
            s = next((v for k, v in o.sets.items() if k.lower() == p), None)
            if isinstance(s, dict):
                return next((v for k, v in s.items() if k.lower() == key.lower()), '')
            arr = next((v for k, v in o.custom.items() if k.lower() == p), None)
            return arr.get(key, '') if isinstance(arr, dict) else ''
        if p in ('imagedata', 'alphadata') and o.type == 'image' and getattr(o, p, None) is not None:
            return getattr(o, p)
        if p in ('filename', 'effective filename') and o.type == 'stack':
            st = o if p == 'filename' else o.mainstack or o
            return getattr(st, 'filename', '')
        if p == 'mode' and o.type == 'stack':          # 1 open (hidden too), 0 closed (measured 20 Dec), 4 a palette (24 Dec)
            if o in self.rt.floats:
                return '4'
            return '1' if id(o) in self.rt.opened else '0'
        if p.startswith('effective '):         # the effective backgroundColor of button 1: its own, else its group's, card's, stack's
            q = canon(p[10:])                  # (measured 24 Dec, both engines)
            if q.startswith('text') or q.endswith('color'):
                v = self.rt.inherit(o, q)
                if v is None or v == '':
                    v = {'textsize': '12', 'textstyle': 'plain', 'linkcolor': '0,0,239'}.get(q, '')
                    if q == 'textheight':
                        v = str(int(to_num(self.rt.inherit(o, 'textSize') or 12) * 4 / 3))
                return v if isinstance(v, str) else to_xtalk(v)
        r = self.obj_prop(o, p)
        return r

    def mouse_button(self, n):
        """mouse(n): 1 left, 2 middle, 3 right -> down / up (the window sets rt.buttons_down)"""
        n = str(n).strip()
        if n in ('', '1'):
            return 'down' if self.rt.button_down else 'up'
        return 'down' if n in getattr(self.rt, 'buttons_down', ()) else 'up'

    def global_prop(self, p):
        rt = self.rt
        if p in self.TEMPLATES:            # the templateGraphic: names itself, resolve() finds it
            return p
        if p == 'focusedobject':
            return self.name_of(rt.focused, 'long') if rt.focused is not None else ''
        if p in ('selection', 'selectedtext'):
            if rt.focused is None:
                return ''
            s, e = sorted(rt.sel)
            return rt.focused.text[s:e]
        if p == 'target':
            if rt.target is None:
                return ''
            if rt.target.type != 'stack':          # `the long id of the target` is the very object, also when another one has
                t = TargetName(self.name_of(rt.target))      # its name (an overlay's line 1 and the menu's) or a script made
                t.obj = rt.target                            # another stack the defaultStack (measured 23 Dec, both engines)
                return t
            return self.name_of(rt.target)
        if p in ('selectedline', 'selectedchunk', 'selectedfield'):    # where the caret or the selection is (measured 23 Dec)
            f = rt.focused
            if f is None:
                return ''
            if p == 'selectedline':
                hl = self.obj_prop(f, 'selectedline') if self.obj_prop(f, 'listbehavior') == 'true' else None
                if hl is not None:
                    return hl
            n = next((i for i, c in enumerate([c for c in f.card.flat() if c.type == 'field'], 1) if c is f), 0)
            s, e = sorted(rt.sel)
            if p == 'selectedfield':
                return 'field %d' % n
            if p == 'selectedchunk':
                return 'char %d to %d of field %d' % (s + 1, e, n)
            a = f.text.count('\n', 0, s) + 1
            b = a + f.text.count('\n', s, max(s, e - 1))
            return 'line %d of field %d' % (a, n) if a == b else 'line %d to %d of field %d' % (a, b, n)
        if p == 'topstack':                    # stack "Name" (measured 25 Nov)
            return 'stack "%s"' % rt.default_stack.name
        if p == 'defaultstack':                # stack "Name" (measured 25 Nov, twice: the short name of it is the
            return 'stack "%s"' % rt.work_stack.name     # name; the short name of a bare name is an error)
        if p == 'screenmouseloc':              # the mouseLoc on the screen: the stack's top left + the mouseLoc
            r = getattr(rt.default_stack, 'rect', None) or [0, 0, 0, 0]
            return '%d,%d' % (int(r[0]) + rt.mouse[0], int(r[1]) + rt.mouse[1])
        if p == 'mousestack':                  # the stack under the mouse: ours (one window; outside it: empty)
            if rt.float_on is not None:
                return rt.float_on.name
            w, h = rt.default_stack.width, rt.default_stack.height
            x, y = rt.mouse
            if rt.floats and rt.float_under(x, y) is not None:
                return rt.float_under(x, y)[0].name
            return rt.default_stack.name if 0 <= x < int(w or 0) and 0 <= y < int(h or 0) else ''
        if p in ('files', 'folders', 'detailed files', 'detailed folders'):   # of the defaultFolder
            return self.list_dir(p.split()[-1], detailed=p.startswith('detailed'))
        if p in ('clickloc', 'clickh', 'clickv', 'clickfield', 'clickline', 'clicktext', 'clickchunk'):
            if rt.last_click is None:
                return ''
            x, y, f, line, s, e = rt.last_click
            if p == 'clickloc':
                return '%d,%d' % (x, y)
            if p in ('clickh', 'clickv'):
                return str(int(x if p == 'clickh' else y))
            if f is None or f.card is None:
                return ''
            if p == 'clicktext':
                return f.text[s:e] if line else ''
            n = next((i for i, c in enumerate([c for c in f.card.flat() if c.type == 'field'], 1) if c is f), 0)
            if p == 'clickfield':
                return 'field %d' % n
            if p == 'clickline':
                return 'line %d of field %d' % (line, n) if line else ''
            return 'char %d to %d of field %d' % (s + 1, e, n) if e > s else ''
        if p == 'mouseloc':
            return '%d,%d' % rt.mouse
        if p in ('mouseh', 'mousev'):
            return str(rt.mouse[0 if p == 'mouseh' else 1])
        if p == 'mouse':                   # the mouse / mouse(1): up or down
            return 'down' if rt.button_down else 'up'
        if p in ('screenpixelscale', 'screenpixelscales'):   # WSLg draws our window unscaled: one unit, one pixel
            return '1'
        if p in ('screenrect', 'screenrects'):  # the screenRects: one line a monitor (his one screen)
            return '0,0,1536,864'
        if p == 'windowboundingrect':          # the screen without the taskbar (Game Player, Entity Editor: Canyon's error
            return '0,0,1536,816'              # of 20 Dec). A guess, not measured: a taskbar 48 high
        if p == 'screenloc':                   # the middle of the screenRect (the xt3d bench centres itself, x1-04)
            return '768,432'
        if p == 'fontnames':                   # one a line: the faces the window can draw, under the names scripts ask
            return rt.font_names()             # for (any other name is drawn with Segoe UI, as LiveCode draws its default)
        if p == 'version':                     # the engine whose behaviour this runtime copies (measured 20 Dec)
            return '9.6.3'
        if p == 'environment':                 # we run stacks the way a standalone does
            return 'standalone application'
        if p == 'loadedextensions':            # xt3d (the raylib bridge) when its Python twin is installed
            from ..interp import EXTERNALS
            return 'org.xtalk.raylibxtalk' if 'xt3d_version' in EXTERNALS else ''   # was org.xtalk.xtbridge until 28 Nov
        if p in ('frontscripts', 'backscripts'):
            return '\n'.join(self.long_id(o) for o in (rt.fronts if p == 'frontscripts' else rt.backs))
        if p == 'stacksinuse':
            return '\n'.join(st.name for st in rt.using)
        if p == 'mainstacks':
            return '\n'.join([rt.harvest.main.name] + [x.name for x in rt.harvest.stacks if x is not rt.harvest.main
                                                         and getattr(x, 'mainstack', None) is x and id(x) in rt.opened])
        if p == 'openstacks':                  # the shown stack first, then the other open ones
            shown = [rt.default_stack] + [x for x in reversed(rt.shown_before) if x is not rt.default_stack]
            rest = [x for x in rt.harvest.stacks if id(x) in rt.opened and x not in shown]
            return '\n'.join(x.name for x in shown + rest if id(x) in rt.opened or x is rt.default_stack)
        if p == 'clipboard':                   # what is on it: text, or empty (measured 26 Nov)
            return 'text' if rt.get_clipboard() != '' else 'empty'
        if p == 'relayergroupedcontrols':      # false as the engine starts (measured 20 Dec)
            return rt.props.get('relayergroupedcontrols', 'false')
        if p == 'navigationarrows':
            return rt.props.get('navigationarrows', 'true')
        if p == 'tool':
            return getattr(rt, 'tool', 'browse tool')
        if p in ('defaultfolder', 'folder'):
            return rt.host.default_folder
        if p in ('files', 'folders'):
            return self.list_dir(p)
        if p == 'keysdown':
            return ','.join(str(c) for c in rt.held_codes)
        if p == 'lockmessages':
            return rt.props.get('lockmessages', 'false')
        if p == 'pendingmessages':
            return rt.pending_messages()
        if p in ('optionkey', 'shiftkey', 'commandkey', 'controlkey', 'altkey', 'capslockkey'):
            return 'down' if p in rt.keys_down else 'up'
        return ''

    def on_global_prop(self, name, v):
        """set the screenMouseLoc: the window moves the real mouse there (a game keeps it inside)"""
        rt = self.rt
        if name == 'defaultstack':            # read back as stack "Name" whatever form it was set with (measured:
            v = str(v)                        # the getter gives stack "X"); a name we don't know stays as given
            nm = v[7:-1] if v.startswith('stack "') and v.endswith('"') else v
            st = rt.harvest.stack(nm)
            rt.props.pop('defaultstack', None)     # read back from the stack itself (global_prop)
            if st is not None:
                rt.script_default = st         # what `this stack` and a name without "of" mean from here on
            return
        if name in ('defaultfolder', 'folder'):           # set the defaultFolder: where files() / folders() look
            p = self.real_path(v)
            if os.path.isdir(p):
                self.default_folder = p
                return
            return "can't open directory"     # measured 27 Nov (the folder stays as it was)
        if name == 'screenmouseloc' and rt.on_warp is not None:
            try:
                x, y = (int(round(to_num(p))) for p in str(v).split(',')[:2])
            except (XtError, ValueError):
                return
            rt.on_warp(x, y)

    def get_global_key(self, p, key):
        """the clipboardData["text"] (text only here; unicode the same; styles/rtf/html: empty)"""
        if p.lower() == 'clipboarddata' and key.lower() in ('text', 'unicode'):
            return self.rt.get_clipboard()
        return ''

    def set_global_key(self, p, key, v):
        if p.lower() == 'clipboarddata' and key.lower() in ('text', 'unicode'):
            self.rt.set_clipboard(v)

    def hilited_lines(self, o):
        v = o.props.get('hilitedLines', '')
        if isinstance(v, (list, tuple)):
            return [int(x) for x in v]
        return [int(x) for x in str(v).split(',') if x.strip().isdigit()]

    def field_formatted(self, o, p):
        """the formattedHeight / formattedWidth of a field. Measured 26 Nov (Segoe UI): height = rows x line
        height - 8 + top margin + bottom margin (sizes 11-14, 1-4 lines, margins 0/4/12/"4,6,8,10"); width = the
        widest row + left + right margins"""
        rt = self.rt
        ml, mt, mr, mb = rt.field_margins(o)
        rows = rt.field_rows(o)
        if p == 'formattedheight':
            size = rt.field_metrics(o)[0]
            return str(max(0, len(rows) * rt.line_height(o, size) - 8 + mt + mb))
        return str(int(round(max((rt.text_width(o, a, b) for _, a, b in rows), default=0))) + ml + mr)

    # looked up for every object of every frame, and nothing but its properties and the defaults decide them
    STEADY = frozenset("""style opaque showborder margins vscrollbar scrollbarwidth fixedlineheight textfont textstyle textsize
        textalign textheight visible filled linesize disabled listbehavior locktext dontwrap traversalon blendlevel threed
        showname menumode borderwidth tabstops lockloc""".split())

    def obj_prop(self, o, p):
        if p in self.STEADY:
            m = o.steady()
            v = m.get(p)
            if v is None:
                v = m[p] = self._obj_prop(o, p)
            return v
        return self._obj_prop(o, p)

    def _obj_prop(self, o, p):
        if p in ('behavior', 'parentscript'):
            return self.rt.behavior_text(o)
        if p == 'enabled':                     # the other side of disabled (measured 23 Dec)
            return 'false' if str(self.obj_prop(o, 'disabled')).lower() == 'true' else 'true'
        r = o.rect
        if p in ('hilitedline', 'hilitedlines'):
            return ','.join(str(n) for n in self.hilited_lines(o))
        if p == 'selectedline':        # line 3 of field 2 (word 2 = the line)
            hl = self.hilited_lines(o)
            if not hl:
                return ''
            n = next((i for i, c in enumerate([c for c in o.card.flat() if c.type == 'field'], 1) if c is o), 0)
            return 'line %d of field %d' % (hl[0], n) if len(hl) == 1 else 'line %d to %d of field %d' % (hl[0], hl[-1], n)
        if p == 'hilitedtext' and o.type == 'field':       # the hilited lines' words (measured 24 Dec)
            lines = o.text.split('\n')
            return '\n'.join(lines[n - 1] for n in self.hilited_lines(o) if 0 < n <= len(lines))
        if p == 'selectedtext' and self.rt.focused is o and self.obj_prop(o, 'listbehavior') != 'true':
            s, e = sorted(self.rt.sel)
            return o.text[s:e]
        if p == 'selectedtext':
            lines = o.text.split('\n')
            return '\n'.join(lines[n - 1] for n in self.hilited_lines(o) if 0 < n <= len(lines))
        if p in ('rect', 'rectangle'):
            return '%d,%d,%d,%d' % tuple(r)
        if p == 'left':
            return str(r[0])
        if p == 'top':
            return str(r[1])
        if p == 'right':
            return str(r[2])
        if p == 'bottom':
            return str(r[3])
        if p == 'width':
            return str(o.width)
        if p == 'height':
            return str(o.height)
        if p in ('loc', 'location'):
            return '%d,%d' % o.loc
        if p == 'topleft':
            return '%d,%d' % (r[0], r[1])
        if p == 'bottomright':
            return '%d,%d' % (r[2], r[3])
        if p == 'topright':
            return '%d,%d' % (r[2], r[1])
        if p == 'bottomleft':
            return '%d,%d' % (r[0], r[3])
        if p == 'name':
            return self.name_of(o)
        if p in ('short name', 'abbreviated name', 'abbrev name'):
            return self.name_of(o, 'short')
        if p == 'long name':
            return self.name_of(o, 'long')
        if p in ('id', 'short id', 'abbreviated id', 'abbrev id'):
            return str(o.id)
        if p == 'long id':
            return self.long_id(o)
        if p == 'number':
            if o.type == 'card':
                return str(o.stack.children.index(o) + 1)
            if o.card is not None:             # among the controls of its own kind, groups' too (measured 23 Dec, both engines)
                n = next((i for i, c in enumerate((c for c in o.card.flat() if c.type == o.type), 1) if c is o), 0)
                if n:
                    return str(n)
            return str(o.layer)
        if p == 'layer':
            return str(o.layer)
        if p in ('text', 'menuitems'):
            return o.text
        if o.type == 'image' and p in ('framecount', 'currentframe', 'repeatcount', 'formattedwidth', 'formattedheight'):
            pic = self.rt.picture(o)
            if p == 'currentframe':
                return str(self.rt.image_frame(o, pic))
            if p == 'repeatcount':
                return str(self.rt.plays(o, pic))
            if p == 'framecount':              # a still has 0
                return str(pic.frames if pic is not None and pic.frames > 1 else 0)
            if pic is not None:
                return str(pic.width if p == 'formattedwidth' else pic.height)
        if p in ('formattedwidth', 'formattedheight') and o.type == 'button':    # its words and its margins (measured
            w, h = self.text_size(o, self.obj_prop(o, 'label') or o.name)        # 20 Dec: every style the same)
            try:
                m = [int(float(x)) for x in str(self.obj_prop(o, 'margins') or 4).split(',')]
            except ValueError:
                m = [4]
            m = m * 4 if len(m) < 4 else m
            return str(w + m[0] + m[2] if p == 'formattedwidth' else h + m[1] + m[3])
        if p in ('backgroundpixel', 'foregroundpixel'):    # the colour as one number, red highest (as Windows; the Linux
            c = styled.parse_colour(next((o.props[k] for k in o.props.keys_for(canon(p[:10] + 'Color'))), ''))   # servers give blue highest)
            return str(c[0] * 65536 + c[1] * 256 + c[2]) if c else '0'
        if p == 'htmltext':
            return styled.to_html(o.text, o.styles)
        if p in ('formattedheight', 'formattedwidth') and o.type == 'field':
            return self.field_formatted(o, p)
        if p == 'owner':
            return self.name_of(o.parent) if o.parent is not None else ''
        if p == 'long owner':                  # of a card: stack "S"; of a control: card id 1002 of stack "S" (measured 23 Dec)
            return self.name_of(o.parent, 'long') if o.parent is not None else ''
        if p == 'script':
            return o.script
        if p == 'mainstack':
            return o.stack.mainstack.name
        if p in ('points', 'relativepoints'):
            if o.points is None:
                return ''
            m = self.line_margin(o)
            dx, dy = (o.rect[0] + m, o.rect[1] + m) if p == 'relativepoints' else (0, 0)
            return '\n'.join('' if q is None else '%d,%d' % (q[0] - dx, q[1] - dy) for q in o.points)
        if p == 'customkeys':                  # the keys of the active property set (measured 25 Nov)
            return '\n'.join(self.custom_of(o))
        if p == 'custompropertyset':
            return getattr(o, 'cps', '')
        if p == 'custompropertysets':
            return '\n'.join(o.sets)
        cp = canon(p)
        for k in o.props.keys_for(cp):
            v = o.props[k]
            return to_xtalk(v) if not isinstance(v, str) else v
        k, v = o.stack.default(o.type, p if p != 'hilite' else 'hilited')
        if k is not None:
            return to_xtalk(v) if not isinstance(v, str) else v
        for k, v in self.custom_of(o).items():
            if k.lower() == p:
                return v
        return ''

    def custom_of(self, o, create=False):
        """the custom properties a plain read or write uses: the active customPropertySet, else the object's own"""
        cps = getattr(o, 'cps', '')
        if not cps:
            return o.custom
        k = next((k for k in o.sets if k.lower() == cps.lower()), None)
        if k is None or not isinstance(o.sets[k], dict):
            if not create:
                return {}
            k = cps
            o.sets[k] = {}
        return o.sets[k]

    def set_history(self, o, value):
        """set the menuHistory of a menu button (measured 23 Dec, both engines the same): past the last line it is the last;
        when it changes the button gets menuPick at once, with the new line and, on tabs, option menus and comboboxes, the
        old one; none while messages are locked"""
        lines = (o.text or '').split('\n')
        num = lambda v: int(float(v)) if re.match(r'^\s*-?\d+(\.\d*)?\s*$', str(v)) else 1
        old = num(self.obj_prop(o, 'menuhistory') or 1)
        new = max(1, min(num(value), len(lines)))
        for k in list(o.props.keys_for('menuhistory')):
            del o.props[k]
        o.props['menuHistory'] = str(new)
        mode = str(self.obj_prop(o, 'menumode')).lower()
        if mode == 'option':
            o.props['label'] = lines[new - 1]
        self.rt.changed = True
        if new != old:
            was = lines[old - 1] if 0 < old <= len(lines) else ''
            keep = self.rt.target
            self.rt.engine_message(o, 'menuPick', [lines[new - 1], was if mode in ('tabbed', 'option', 'combobox') else ''])
            self.rt.target = keep

    MOVES_IN_GROUP = frozenset(GEOMETRY | {'points', 'relativepoints', 'linesize', 'visible', 'vis', 'margins', 'showborder',
                                           'borderwidth', 'lockloc', 'text', 'filename', 'angle', 'style'})

    @staticmethod
    def in_group(o):
        """what a group must know of a control in it: its place, and whether it is shown; None: it is in no group"""
        if o.type in ('card', 'stack') or o.parent is None or o.parent.type != 'group':
            return None
        return tuple(o.rect), str(next((o.props[k] for k in o.props.keys_for('visible')), 'true')).lower()

    def set_prop(self, desc, prop, value, key=None):
        if desc and key is None and prop.lower() == 'menuhistory':
            o = self.resolve(desc)
            if o.type == 'button' and str(self.obj_prop(o, 'style')).lower() == 'menu':
                self.set_history(o, value)
                return None
        p = prop.lower()
        o = old = None
        if desc and key is None and p in self.MOVES_IN_GROUP:      # a group's rect fits its controls (model.GroupObj)
            o = self.resolve(desc)
            if o.type == 'group' and p == 'lockloc':
                o.rect                         # locked as it is now
            old = self.in_group(o)
        r = self._set_prop(desc, prop, value, key)
        if old is not None and self.in_group(o) != old:
            o.parent.changed_inside()
        elif o is not None and o.type == 'group' and p in ('margins', 'showborder', 'borderwidth'):
            o.changed_inside()
        if p in ('filled', 'opaque') and desc and key is None:
            o = self.resolve(desc)             # one and the same setting on a graphic (measured 22 Dec)
            if o.type == 'graphic':
                self._set_prop(desc, 'opaque' if p == 'filled' else 'filled', value)
        if desc and key is None and p in ('text', 'menuhistory'):
            o = self.resolve(desc)
            if p == 'text' and o.type == 'button' and str(self.obj_prop(o, 'style')).lower() == 'menu':
                for k in list(o.props.keys_for('menuhistory')):    # new lines: the first is the picked one, in every kind
                    del o.props[k]                                 # of menu, and no menuPick (measured 23 Dec)
                o.props['menuHistory'] = '1'
            # an option menu shows its chosen line as its label (measured 27 Nov:
            if o.type == 'button' and str(self.obj_prop(o, 'menumode')).lower() == 'option':   # set the text =
                lines = (o.text or '').split('\n')    # line 1 and menuHistory 1; set the menuHistory to 2 = line 2)
                if p == 'text':
                    o.props['menuHistory'] = '1'
                try:
                    n = int(float(o.props.get('menuHistory', '1') or 1))
                except ValueError:
                    n = 1
                if 1 <= n <= len(lines):
                    o.props['label'] = lines[n - 1]
        return r

    @staticmethod
    def scroll_home(o):
        if o.type == 'field':
            for k in ('vScroll', 'hScroll'):
                if k in o.props:
                    o.props[k] = '0'

    def _set_prop(self, desc, prop, value, key=None):
        p = prop.lower()
        if not desc:
            return
        o = self.resolve(desc)
        self.rt.changed = True
        if p == 'enabled' and key is None:
            p, prop, value = 'disabled', 'disabled', 'false' if str(value).strip().lower() == 'true' else 'true'
        if p == 'linesize' and key is None and o.type == 'graphic' and o.points and str(value) != str(self.obj_prop(o, 'linesize')):
            self._set_prop_of(o, desc, p, prop, value, key)
            if str(self.obj_prop(o, 'style')).lower() in ('line', 'polygon', 'curve'):
                self.fit_points(o)
            return
        r = self._set_prop_of(o, desc, p, prop, value, key)
        if o.type == 'field' and p in ('rect', 'rectangle', 'height', 'textheight', 'textsize', 'bottomright', 'top', 'bottom') \
                and 'vScroll' in o.props:
            self.rt.clamp_scroll(o)            # a taller field: its text can not stay scrolled past the end (measured 24 Dec)
        return r

    def _set_prop_of(self, o, desc, p, prop, value, key):
        if p in EFFECTS:
            self.set_effect(o, p, value, key)
            return
        if key is not None:
            s = next((k for k in o.sets if k.lower() == p), None)
            if s is not None and isinstance(o.sets[s], dict):
                o.sets[s][key] = value
                return
            s = next((k for k in o.custom if k.lower() == p), prop)
            arr = o.custom.get(s)
            if not isinstance(arr, dict):
                arr = {}
                o.custom[s] = arr
            arr[key] = value
            return
        if p == 'custompropertyset':
            o.cps = str(value)
            CHANGES[0] += 1
            return
        if p in ('filename', 'effective filename') and o.type == 'stack':
            # the file a stack would be saved in; it need not exist. Its long id follows (measured 22 Dec in OXT-Beyond,
            # LIVECODE_FACTS): how the games bench's tests put a made stack in the bench's folder (tg-06)
            o.filename = str(value)
            self.rt.names_changed()
            return
        if p in ('imagedata', 'alphadata') and o.type == 'image':
            # the picture's pixels as text (4 bytes a pixel: unused, r, g, b; rows from the top); the window
            # makes a texture of it when it draws (an xt3d frame each tick: xt3d_RenderTextureImageData)
            setattr(o, p, value if isinstance(value, str) else str(value))
            return
        if p == 'script':
            return self.rt.set_script(o, str(value))   # its compile errors: the result (empty when it compiles)
        if p in ('behavior', 'parentscript'):
            self.rt.set_behavior(o, value if isinstance(value, str) else to_text(value))
            return
        if p in ('backgroundbehavior', 'sharedbehavior'):
            self.rt.paths_changed()
            o.props['backgroundBehavior' if p == 'backgroundbehavior' else 'sharedBehavior'] = str(value).lower()
            return
        if p == 'style':                       # set the style to "Line": stored as line (measured 25 Nov)
            value = str(value).lower()
        if p == 'angle':                       # 390 reads back 30, -30 reads 330 (measured 26 Nov)
            a = to_num(value) % 360
            value = str(int(a)) if a == int(a) else str(a)
            if o.type == 'image':
                self.turn_image(o, a)          # before the angle is stored: it reads the old one
            o.custom.pop(next((k for k in o.custom if k.lower() == 'angle'), None), None)
            o.props[next((k for k in o.props if k.lower() == 'angle'), 'angle')] = value
            return
        if p in ('hilitedline', 'hilitedlines'):
            o.props['hilitedLines'] = ','.join(x.strip() for x in str(value).split(',') if x.strip().isdigit())
            return
        if p in GEOMETRY:
            old = list(o.rect)
            self.set_geometry(o, p, value)
            if o.type == 'group':              # what is in it goes along with its topLeft, keeping its size (measured 24 Dec)
                new = o.rect
                self.rt.move_inside(o, new[0] - old[0], new[1] - old[1])
                return
            self.move_points(o, old)
            if o.type == 'image' and not to_num(o.props.get('angle', 0) or 0) % 360:
                o.unturned = None              # moved/resized while not turned: the next turn starts from here
            elif o.type == 'image' and getattr(o, 'unturned', None):
                self.move_turned(o, old)
            elif o.type == 'stack':            # a new size: resizeStack new w,h,old w,h to its card, at once
                self.stack_resized(o, old)     # (measured 27 Nov: width/height/rect, not loc; docs/WINDOW_RULES.md)
            return
        if p in ('points', 'relativepoints'):
            self.set_points(o, value, p == 'relativepoints')
            return
        if p == 'layer' and o.type not in ('card', 'stack') and o.parent is not None:
            self.set_layer(o, value)
            return
        if p == 'name':
            o.name = value
            return
        if o.type == 'image' and p in ('text', 'filename', 'repeatcount', 'currentframe'):
            self.set_picture(o, p, value)
            return
        if p in ('text', 'menuitems'):
            o.text = value
            o.styles = None                    # put into a field: its styles go (measured 26 Nov), its pictures too
            o.image_sources = {}               # (measured 12 Dec)
            self.scroll_home(o)                # a whole new text shows from its top (measured 24 Dec, both engines)
            return
        if p == 'htmltext':
            o.text, o.styles = styled.from_html(value)
            o.image_sources = {}
            self.scroll_home(o)
            return
        if p == 'vscroll' and o.type == 'field':
            try:
                o.props['vScroll'] = str(int(float(value)))
            except ValueError:
                raise XtError('set: vScroll is not a number')
            self.rt.clamp_scroll(o)            # never past the text's end (measured 24 Dec)
            return
        cp = canon(p)
        for k in o.props.keys_for(cp):
            o.props[k] = value
            return
        p = cp                                 # textColor / foreColor / backColor: stored as the real property
        if p in ('hilite', 'hilited'):
            p = 'hilited'
        if p == 'vis':
            p = 'visible'
        k, _ = o.stack.default(o.type, p)
        if k is not None or p in ('label', 'visible', 'hilited', 'backgroundcolor', 'foregroundcolor', 'textsize',
                                  'textfont', 'textstyle', 'textheight', 'bordercolor', 'blendlevel', 'icon', 'style',
                                  'hilitecolor', 'linkcolor', 'tabstops'):
            o.props[k or {'backgroundcolor': 'backgroundColor', 'foregroundcolor': 'foregroundColor',
                          'hilited': 'hilited', 'textsize': 'textSize', 'textfont': 'textFont',
                          'textstyle': 'textStyle', 'textheight': 'textHeight', 'bordercolor': 'borderColor',
                          'blendlevel': 'blendLevel', 'hilitecolor': 'hiliteColor', 'linkcolor': 'linkColor', 'tabstops': 'tabStops'}.get(p, prop)] = value
            return
        d = self.custom_of(o, create=True)
        ck = next((k for k in d if k.lower() == p), prop)
        d[ck] = value
        if p in self.STEADY:                   # a stack without type defaults keeps even these here: remembered answers go
            CHANGES[0] += 1

    # ------------------------------------------------------------ styled text (styled.py)
    def put_text(self, desc, v, mode):
        """put after / before a field, or a chunk put ('keep': v is the new whole text): the styles of the
        text that did not change stay; new text takes the style before it (measured 26 Nov)"""
        o = self.resolve(desc)
        old = o.text
        if mode == 'sort':
            self.scroll_home(o)                # measured 24 Dec, both engines
            last = getattr(self, 'last_sort', None)
            if last and last[0] == old and (o.styles is not None or o.image_sources):
                _, spans, order, d = last
                st, srcs, at = [], {}, 0
                for n, i in enumerate(order):
                    s, e = spans[i]
                    if n:
                        st += [o.styles[s - 1] if s else styled.PLAIN] * len(d) if o.styles is not None else []
                        at += len(d)
                    st += o.styles[s:e] if o.styles is not None else []
                    srcs.update({k - s + at: x for k, x in o.image_sources.items() if s <= k < e})   # the pictures
                    at += e - s                # go with their lines (measured 12 Dec)
                o.text, o.styles, o.image_sources = v, st if o.styles is not None else None, srcs
                self.rt.changed = True
                return
            mode = 'keep'
        if mode == 'after':
            s, e, new = len(old), len(old), v
        elif mode == 'before':
            s, e, new = 0, 0, v
        else:                                  # the changed middle: what is left after the common ends
            s = 0
            while s < len(old) and s < len(v) and old[s] == v[s]:
                s += 1
            k = 0
            while k < len(old) - s and k < len(v) - s and old[-1 - k] == v[-1 - k]:
                k += 1
            e, new = len(old) - k, v[s:len(v) - k]
        self.replace_text(o, s, e, new)

    def replace_text(self, o, s, e, new):
        o.styles = styled.replace(o.styles, s, e, len(new))
        if o.image_sources:                    # a picture moves with its char (measured 12 Dec); the changed part
            d = len(new) - (e - s)             # loses its own
            o.image_sources = {(i if i < s else i + d): v for i, v in o.image_sources.items() if i < s or i >= e}
        o.text = o.text[:s] + new + o.text[e:]
        self.rt.changed = True
        if o.type == 'field' and 'vScroll' in o.props:
            self.rt.clamp_scroll(o)            # a chunk put keeps the scroll, unless the text grew too short for it

    def set_chunk_prop(self, desc, s, e, prop, value):
        o = self.resolve(desc)
        p = prop.lower()
        if p in ('text', 'htmltext'):
            if p == 'htmltext':
                t, st = styled.from_html(value)
                self.replace_text(o, s, e, t)
                if st is not None or o.styles is not None:
                    o.styles = (o.styles or [styled.PLAIN] * len(o.text))
                    o.styles[s:s + len(t)] = st or [styled.PLAIN] * len(t)
            else:
                self.replace_text(o, s, e, value)
            return
        if p == 'imagesource':                 # a picture in place of a char (BitEditor's glyph list, ISSUES 0049):
            srcs = dict(o.image_sources)       # kept by char offset; a new dict, so the field is laid out again
            for i in range(s, max(e, s + 1)):
                if value in ('', None):
                    srcs.pop(i, None)
                else:
                    srcs[i] = str(value)
            o.image_sources = srcs
            self.rt.changed = True
            return
        if p in styled.SLOT:
            o.styles = styled.set_range(o.styles, len(o.text), s, e, p, value)
            self.rt.changed = True
            return
        raise XtError("set: can't set %s of a chunk" % prop)     # only style names come here (interp.CHUNK_PROPS)

    def get_chunk_prop(self, desc, s, e, prop):
        o = self.resolve(desc)
        p = prop.lower()
        if p == 'text':
            return o.text[s:e]
        if p == 'htmltext':
            return styled.to_html(o.text[s:e], o.styles[s:e] if o.styles else None)
        eff = p.startswith('effective ')
        q = p[len('effective '):] if eff else p
        if q == 'imagesource':
            return o.image_sources.get(s, '')
        if q in styled.SLOT:
            v = styled.get_range(o.styles, o.text, s, e, q)
            if v == '' and eff:                # the effective textFont of word 2: the field's
                v = self.rt.inherit(o, q) or ''
                v = to_xtalk(v) if not isinstance(v, str) else v
            return v
        return self.obj_prop(o, p)

    def set_picture(self, o, p, value):
        """an image's text (its file's bytes), fileName, repeatCount, currentFrame. Measured 20 Dec in both engines: a new
        picture keeps the repeatCount a script set and the frame, if it has that many; not locked, the image takes the
        picture's size about its middle"""
        rt = self.rt
        now = rt.image_frame(o)
        if p in ('text', 'filename'):
            o.own_text = p == 'text'           # (an empty text too: the picture it had is gone)
            o.text = value if p == 'text' else ''
            o.props['fileName'] = '' if p == 'text' else value
            o.imagedata = None
            o.play = (now, rt.clock)
            pic = rt.picture(o)
            if pic is not None and str(self.obj_prop(o, 'lockloc')).lower() != 'true':
                cx, cy = (o.rect[0] + o.rect[2]) // 2, (o.rect[1] + o.rect[3]) // 2
                l, t = cx - pic.width // 2, cy - pic.height // 2
                o.rect = [l, t, l + pic.width, t + pic.height]
                o.unturned = None
            return
        if p == 'repeatcount':
            o.props['repeatCount'] = str(value)
        else:
            pic = rt.picture(o)
            try:
                now = max(1, min(pic.frames if pic is not None else 1, int(to_num(value))))
            except XtError:
                return
        o.play = (now, rt.clock)

    def text_size(self, o, text):
        """(width, height) of one line of text in o's font: measureText, the formattedWidth of a button"""
        try:
            size = int(float(self.rt.inherit(o, 'textSize') or 12))
        except ValueError:
            size = 12
        face = str(self.rt.inherit(o, 'textFont') or 'segoe ui').strip().lower()
        tall = 1.48 if face.startswith('segoe ui') else 1.35       # measured 20 Dec on Windows: Segoe UI 18, 36, 53 at 12, 24, 36;
        return int(round(self.rt.measure(o, text))), int(round(size * tall))      # six others 16 to 19, 31 to 33, 47 to 51

    def measure_text(self, text, desc, mode=''):
        """measureText(text, object [, "size" / "width"]): as wide as it would be there"""
        w, h = self.text_size(self.resolve(desc), text)
        return '%d,%d' % (w, h) if mode.lower() == 'size' else str(w)

    def set_layer(self, o, value):
        """set the layer to top / bottom / N (measured 26 Nov: N past the top = top; the others close up).
        A control in a group moves among the group's controls only."""
        self.rt.paths_changed()                # a group moved among the card's groups: background order
        sib = o.parent.children
        flat = o.card.flat() if o.card is not None else sib
        v = str(value).strip().lower()
        if v == 'top' and o.parent.type == 'group' and str(self.global_prop('relayergroupedcontrols')).lower() == 'true':
            sib.remove(o)                      # out of its group, on top of the card (measured 20 Dec, both engines)
            o.parent, sib = o.card, o.card.children
            sib.append(o)
        sib.remove(o)
        if v == 'top':
            i = len(sib)
        elif v == 'bottom':
            i = 0
        else:
            n = ints(v, 1)[0]
            first = next((k for k, c in enumerate(flat, 1) if c.parent is o.parent), 1)
            i = max(0, min(len(sib), n - first))
        sib.insert(i, o)
        for k, c in enumerate(o.card.flat() if o.card is not None else sib, 1):
            c.layer = k
        self.rt.changed = True

    def move_turned(self, o, old):
        """a turned image moved (loc, left, rect...): its picture goes along; a new size is ignored (measured 25 Nov:
        set the width while turned leaves rect and formattedWidth as they were)"""
        if [o.rect[2] - o.rect[0], o.rect[3] - o.rect[1]] != [old[2] - old[0], old[3] - old[1]]:
            o.rect = list(old)
            return
        un = o.unturned
        w, h = un[2] - un[0], un[3] - un[1]
        cx, cy = (o.rect[0] + o.rect[2]) / 2.0, (o.rect[1] + o.rect[3]) / 2.0
        L, T = int(math.floor(cx - w / 2.0 + 0.5)), int(math.floor(cy - h / 2.0 + 0.5))
        o.unturned = [L, T, L + w, T + h]

    def turn_image(self, o, a):
        """an image's angle turns it counterclockwise about its centre; its rect becomes the box around the
        turned picture, ceil(w|cos| + h|sin|) wide; angle 0 gives the first rect back (measured 25 Nov)"""
        un = getattr(o, 'unturned', None)
        if un is None:
            if to_num(o.props.get('angle', 0) or 0) % 360 != 0:
                return                         # harvested already turned: the picture is drawn as exported
            un = o.unturned = list(o.rect)
        w, h = un[2] - un[0], un[3] - un[1]
        if a == 0:
            o.rect = list(un)
            return
        r = math.radians(a)
        W = math.ceil(w * abs(math.cos(r)) + h * abs(math.sin(r)))
        H = math.ceil(w * abs(math.sin(r)) + h * abs(math.cos(r)))
        cx, cy = (un[0] + un[2]) / 2.0, (un[1] + un[3]) / 2.0
        L, T = math.floor(cx - W / 2.0), math.floor(cy - H / 2.0)
        o.rect = [L, T, L + W, T + H]

    def line_margin(self, o):
        """how far the rect of a line, polygon or curve reaches past its points on every side: half its lineSize and one
        more pixel, nothing for lineSize 0 (measured 23 Dec for 0 to 16, both engines the same; an arrow reaches further:
        not done)"""
        try:
            n = int(float(self.obj_prop(o, 'linesize') or 0))
        except ValueError:
            n = 1
        return n // 2 + 1 if n > 0 else 0

    def fit_points(self, o):
        """the rect follows the points and the line's thickness"""
        real = [q for q in o.points or [] if q is not None]
        if real:
            m = self.line_margin(o)
            xs, ys = [q[0] for q in real], [q[1] for q in real]
            r = [min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m]
            for i in (0, 1) if str(self.obj_prop(o, 'style')).lower() == 'polygon' else ():
                if r[i + 2] - r[i] < 8:        # a polygon is never thinner than 8, round its middle (measured 24 Dec)
                    r[i] = (r[i] + r[i + 2] + 1) // 2 - 4
                    r[i + 2] = r[i] + 8
            o.rect = r

    def set_points(self, o, value, relative):
        m = self.line_margin(o) if relative else 0
        dx, dy = (o.rect[0] + m, o.rect[1] + m) if relative else (0, 0)
        pts = []
        for line in str(value).split('\n'):
            if line.strip() == '':
                if pts and pts[-1] is not None:      # none before the first point, and several are one (measured 24 Dec)
                    pts.append(None)
                continue
            nums = [int(math.floor(v + 0.5)) if v >= 0 else -int(math.floor(0.5 - v)) for v in map(to_num, line.split(','))]
            for k in range(0, len(nums) - 1, 2):      # "x,y,x,y..." on one line: pairs (measured 25 Nov)
                pts.append([nums[k] + dx, nums[k + 1] + dy])
            if len(nums) % 2:                         # an odd number left over: a break (an empty line)
                pts.append(None)
        while pts and pts[-1] is None:
            pts.pop()
        if pts and re.search(r'\n[ \t]*\n[ \t]*$', str(value)):      # an empty line at the end stays, once: the points
            pts.append(None)                                     # end with a return (measured 24 Dec, both engines)
        o.points = pts
        self.fit_points(o)

    def move_points(self, o, old):
        """a moved or resized line/polygon graphic takes its points along (scaled to the new size)"""
        if not o.points or old == o.rect:
            return
        m = self.line_margin(o)                # the points fill the rect less the line's margin (measured 23 Dec)
        ow, oh = old[2] - old[0] - 2 * m, old[3] - old[1] - 2 * m
        nw, nh = o.rect[2] - o.rect[0] - 2 * m, o.rect[3] - o.rect[1] - 2 * m
        sx = nw / ow if ow > 0 else 1
        sy = nh / oh if oh > 0 else 1
        o.points = [None if q is None else [int(round(o.rect[0] + m + (q[0] - old[0] - m) * sx)),
                                            int(round(o.rect[1] + m + (q[1] - old[1] - m) * sy))] for q in o.points]

    def corner_stays(self, o):
        """a control with its lockLoc true keeps its topLeft when its width or height is set, any other its centre
        (measured 23 Dec for every kind of control, both engines the same)"""
        return o.type not in ('stack', 'card') and str(self.obj_prop(o, 'lockloc')).lower() == 'true'

    def set_geometry(self, o, p, value):
        """LiveCode's rules (LIVECODE_FACTS): width/height keep the centre; left/top... move"""
        l, t, r, b = o.rect
        w, h = r - l, b - t
        cx, cy = o.loc
        if p in ('rect', 'rectangle'):
            o.rect = ints(value, 4)
        elif p == 'width':
            w = ints(value, 1)[0]
            if not self.corner_stays(o):
                l = math.floor(cx - w / 2)
            o.rect = [l, t, l + w, b]
        elif p == 'height':
            h = ints(value, 1)[0]
            if not self.corner_stays(o):
                t = math.floor(cy - h / 2)
            o.rect = [l, t, r, t + h]
        elif p == 'left':
            v = ints(value, 1)[0]
            o.rect = [v, t, v + w, b]
        elif p == 'top':
            v = ints(value, 1)[0]
            o.rect = [l, v, r, v + h]
        elif p == 'right':
            v = ints(value, 1)[0]
            o.rect = [v - w, t, v, b]
        elif p == 'bottom':
            v = ints(value, 1)[0]
            o.rect = [l, v - h, r, v]
        elif p in ('loc', 'location'):
            x, y = ints(value, 2)
            l, t = x - w // 2, y - h // 2      # odd sizes: 71 wide at 300 -> left 265 (measured 25 Nov)
            o.rect = [l, t, l + w, t + h]
        elif p == 'topleft':
            x, y = ints(value, 2)
            o.rect = [x, y, x + w, y + h]
        elif p == 'bottomright':
            x, y = ints(value, 2)
            o.rect = [x - w, y - h, x, y]
        elif p == 'topright':
            x, y = ints(value, 2)
            o.rect = [x - w, y, x, y + h]
        elif p == 'bottomleft':
            x, y = ints(value, 2)
            o.rect = [x, y - h, x + w, y]

    # ------------------------------------------------------------ commands
    def object_with_script(self, text):
        """the object whose script is text (`insert script of X into front` hands us X's script, not X)"""
        rt = self.rt
        cands = list(rt.fronts) + list(rt.backs) + list(rt.using) + list(rt.harvest.stacks)
        for st in list(rt.harvest.stacks):
            cands += st.children + [c for card in st.children for c in card.flat()]
        for o in cands:
            try:
                if self.get_prop(self.long_id(o), 'script') == text:
                    return o
            except Exception:                  # noqa: BLE001 - an object with no script
                continue
        return None

    def command(self, name, parts):
        rt = self.rt
        self.log.append((name, parts))
        es = [v for k, v in parts if k == 'e']
        words = [v for k, v in parts if k == 'w']
        if name in ('show', 'hide'):
            if es:
                o = self.resolve(es[0])
                if o.type == 'stack':          # one window: hide this stack = show the one before it
                    o.props['visible'] = 'true' if name == 'show' else 'false'
                    if o in rt.floats:         # a floating window: seen or not, it stays open
                        rt.changed = True
                    elif name == 'hide':
                        rt.leave_stack(o, closing=False)
                    elif o is rt.script_default and o is not rt.default_stack and id(o) in rt.opened:
                        rt.shown_before.append(rt.default_stack)      # a script went to it while it was hidden: now it shows
                        rt.default_stack, rt.changed = o, True
                    return ''
                was = self.in_group(o)
                o.props['visible'] = 'true' if name == 'show' else 'false'
                if was is not None and self.in_group(o) != was:
                    o.parent.changed_inside()
                rt.changed = True
            return ''
        if name in ('lock', 'unlock') and [str(w).lower() for w in es + words] == ['messages']:   # a bare word: its own name
            rt.props['lockmessages'] = 'true' if name == 'lock' else 'false'
            return ''
        if name == 'palette' and es:           # palette stack X: a floating window (runtime.float_stack)
            o = self.resolve(es[0])
            rt.float_stack(o if o.type == 'stack' else o.stack)
            return ''
        if name in COMMANDS_QUIET:
            return ''
        if name in ('insert', 'remove') and len(es) == 2 and es[1].strip().lower() in ('front', 'back'):
            o = self.object_with_script(es[0])     # insert script of stack "X" into front: the script came as text
            if o is None:
                raise XtError('%s script: no object has that script' % name)
            (rt.insert_script if name == 'insert' else rt.remove_script)(o, es[1].strip().lower())
            return ''
        if name in ('start', 'stop') and words[:1] == ['using'] and es:   # start using stack "x" (a name or a file)
            st = self.library(es[0])
            if name == 'start':
                rt.start_using(st)
            else:
                rt.stop_using(st)
            return ''
        if name in ('start', 'stop') and (words[:1] == ['player'] or (es and es[0].strip().lower().startswith('player'))):
            # start / stop player X: no sound here. Measured 22 Dec (OXT-Beyond and 9.6.3 headless, a player with no
            # media or a missing file): no error, the paused and the currentTime stay as they were (LIB_AUDIO, t89)
            if es:
                self.resolve(es[0])            # a player that is not there is still an error
            return ''
        if name == 'create' and words[:1] == ['folder'] and es:
            os.makedirs(self.write_path(self._path(es[0])), exist_ok=True)    # create folder (sandbox in tests)
            return ''
        if name == 'focus':                    # focus on field "F" / focus on nothing
            if not es or es[0].strip().lower() in ('nothing', ''):
                rt.set_focus(None)
            else:
                o = self.resolve(es[0])
                rt.set_focus(o if rt.editable(o) else None)
            return ''
        if name == 'select':
            return ''
        if name == 'type' and es:              # type "abc": the keys, one after the other, to the field with the caret
            for ch in to_text(es[0]).replace('\r', '\n').replace('\x08', '\b'):
                rt.type_char(ch)
            return ''
        if name in ('copy', 'cut', 'paste') and not es:   # the selected text of the focused field
            rt.edit_action(name)
            return ''
        if name == 'reset':                  # reset the templateGraphic: back to the plain one
            if es and es[0].lower().replace('the ', '') in self.TEMPLATES:
                rt.templates.pop(self.TEMPLATES[es[0].lower().replace('the ', '')], None)
            return ''
        if name in ('enable', 'disable'):
            if es:
                self.resolve(es[0]).props['disabled'] = 'true' if name == 'disable' else 'false'
                rt.changed = True
            return ''
        if name in ('open', 'close', 'write', 'read') and any(e.startswith('\x00') for e in es):
            return self.file_command(name, es, words)
        if name == 'open' and es:              # open stack "about": shown in the one window (first time: its open messages)
            o = self.resolve(es[0])
            if o.type == 'stack':
                rt.go_card(o.current)
                return ''
        if name == 'close':
            o = self.resolve(es[0], must=False) if es else rt.default_stack
            if o is None:                      # a stack that is not here (close stack "Message box", an IDE
                return ''                      # window): nothing to close, the game goes on
            return self.close_stack_obj(o)
        if name == 'wait':
            rt.wait(self.wait_ms(parts), messages=('w', 'messages') in parts or
                    any(k == 'e' and to_text(v).lower() == 'messages' for k, v in parts[1:]))
            return ''
        if name == 'put':
            return ''
        if name in ('send', 'dispatch'):
            return self.send(name, parts)
        if name == 'delete' and es:            # delete it: parser.st_delete
            self.delete_obj(es[0])
            return ''
        if name == 'group':
            return self.group(es)
        if name == 'ungroup' and es:
            return self.ungroup(es[0])
        if name == 'save' and es:
            if words[:1] != ['as'] and not getattr(self.resolve(es[0]).stack, 'filename', ''):
                return 'stack does not have a filename'
            return self.save(es[0])
        if name == 'choose':                   # choose browse tool / choose "pointer tool": noted only (the
            t = ' '.join([v for k, v in parts]).strip().lower()   # runtime has no editing tools)
            if t and not t.endswith('tool'):
                t = t.replace('tool ', '').strip() + ' tool'   # choose tool "browse"
            rt.tool = t or 'browse tool'
            return ''
        if name == 'cancel':
            if es:
                rt.cancel(es[0])
            return ''
        if name == 'go':
            return self.go(' '.join(v for k, v in parts))
        if name == 'click':                    # click at x,y (in the shown stack): a press and a release there
            if es and any(k == 'w' and v == 'at' for k, v in parts):
                rt.click(ints(es[0] if len(es) < 2 else es[0] + "," + es[1], 2))
            return ''
        if name == 'popup':
            if es:
                o = self.resolve(es[0])
                if len(es) > 2:                # popup btn at tX, tY: the point as two expressions (lib_console's Tab)
                    x, y = ints(es[1] + ',' + es[2], 2)
                else:
                    x, y = ints(es[1], 2) if len(es) > 1 else rt.mouse
                rt.show_menu(o, x, y)
            return ''
        if name == 'grab':
            if es:
                rt.grab(self.resolve(es[0]))
            return ''
        if name == 'launch':
            return self.launch(es, words)
        if name == 'accept':                   # accept connections on port N with message M (LIB_MCP's dev server,
            return 'no sockets in the Python runtime'   # the xt3d bench): not built; the result says so, the
                                               # script goes on as when LiveCode cannot listen there (x1-04)
        if name == 'quit':                     # the program ends: the shown stack closes, the window goes
            rt.close_stack()
            rt.closed = True
            rt.quitting = True
            return ''
        raise XtError("can't find handler %s" % name)

    def set_effect(self, o, p, value, key=None):
        """set the outerGlow["size"] of X to 5 (one key; the others stay), set the outerGlow of X to tArray,
        set the outerGlow of X to empty (gone). The window redraws it (rt.fx_version)"""
        name = next(iter(o.props.keys_for(p)), EFFECTS[p])
        d = dict(effect_of(o, p) or {})
        keys = FX_KEYS[p]
        if key is not None:
            k = str(key).lower()
            if k not in keys:                  # outerGlow["angle"]: LiveCode stops with an error
                raise XtError("set: can't set property %s[%s]" % (EFFECTS[p], key))
            if not d:                          # the first key set: LiveCode fills in the rest
                d = {x: FX_DEFAULTS[x] for x in keys}
            k = next((x for x in d if x.lower() == k), k)
            d[k] = fx_value(p, k.lower(), value)
        elif isinstance(value, dict) and value:
            given = {str(k).lower(): v for k, v in value.items()}
            d = {x: fx_value(p, x, given[x]) if x in given else FX_DEFAULTS[x] for x in keys}   # others dropped
        else:
            d = {}                             # set ... to empty: no effect
        if d:
            o.props[name] = d
        elif name in o.props:
            del o.props[name]
        self.rt.fx_version = getattr(self.rt, 'fx_version', 0) + 1

    def stack_resized(self, st, old):
        """the stack's size changed (a script, or the owner dragging the window: View.user_resize):
        resizeStack newWidth, newHeight, oldWidth, oldHeight to its current card"""
        ow, oh = old[2] - old[0], old[3] - old[1]
        nw, nh = st.width, st.height
        if (nw, nh) == (ow, oh) or st.current is None:
            return
        self.rt.changed = True
        if self.rt.messages_locked():
            return
        self.rt.dispatch(st.current, 'resizeStack', [str(nw), str(nh), str(ow), str(oh)])

    def close_stack_obj(self, o):
        """close stack X; also the close box once closeStackRequest was passed (View.close_request)"""
        rt = self.rt
        if o.type == 'stack' and o is not rt.first_stack:
            rt.leave_stack(o, closing=True)    # a substack closes: back to the stack shown before it
            self.destroyed(o)
            return ''
        if o.type == 'stack' and o is not rt.default_stack and any(
                id(x) in rt.opened for x in [rt.default_stack] if x is not o):
            # the first stack closes while another one is shown (the Library's second copy closes itself
            # once the game's window is up): it closes, the window goes on with the shown stack
            rt.leave_stack(o, closing=True)
            rt.shown_before = [x for x in rt.shown_before if x is not o]
            rt.first_stack = rt.default_stack
            self.destroyed(o)
            return ''
        rt.close_stack()
        rt.closed = True               # close stack / close this stack: the window ends
        return ''

    def file_command(self, name, es, words):
        """open file / write to file / close file (x1-04: the xt3d bench's check log). Measured 27 Nov: open with no
        mode = update (writes over the start), for write empties the file, for append adds at the end; a missing
        folder = "can't open that file"; write to a file not open = "file is not open for write", close =
        "file is not open". The file is written at every write (a check log survives a crash), where every write of
        this runtime goes (write_path: his real file in his window, the sandbox in checks)."""
        ref = next(e for e in es if e.startswith('\x00'))[1:]
        real = self._path(ref)
        files = self.__dict__.setdefault('open_files', {})
        key = os.path.abspath(real)
        if name == 'open':
            mode = next((w for w in words if w in ('read', 'write', 'append', 'update')), 'update')
            wp = self.write_path(real)
            src = wp if os.path.exists(wp) or os.path.abspath(wp) in self.gone else real
            if mode == 'read':
                if not os.path.isfile(src):
                    return "can't open that file"
                text = open(src, 'rb').read().decode('latin-1' if ref.startswith('binfile:') else 'utf-8', 'replace')
            else:
                if not os.path.isdir(os.path.dirname(real) or '.'):
                    return "can't open that file"
                text = '' if mode == 'write' or not os.path.isfile(src) else \
                    open(src, encoding='utf-8', errors='replace').read()
                os.makedirs(os.path.dirname(wp) or '.', exist_ok=True)
                open(wp, 'w', encoding='utf-8').write(text)
            files[key] = {'mode': mode, 'pos': len(text) if mode == 'append' else 0, 'text': text, 'wp': wp}
            return ''
        f = files.get(key)
        if name == 'close':
            if f is None:
                return 'file is not open'
            del files[key]
            return ''
        if name == 'write':
            if f is None or f['mode'] == 'read':
                return 'file is not open for write'
            data = es[0]
            t, pos = f['text'], f['pos']
            f['text'] = t[:pos] + data + t[pos + len(data):]
            f['pos'] = pos + len(data)
            open(f['wp'], 'w', encoding='utf-8').write(f['text'])
            return ''
        raise XtError('read from file: not built in Python yet (it would set `it`)')

    def destroyed(self, st):
        """a closed stack with destroyStack true (and not the harvest's own): gone from memory"""
        rt = self.rt
        if st is rt.harvest.main or str(self.obj_prop(st, 'destroystack')).lower() != 'true':
            return
        if st in rt.harvest.stacks and getattr(st, 'mainstack', None) is st and (
                not st.filename or getattr(st, 'made', False)):
            rt.forget_stack(st)

    @staticmethod
    def win_path(p):
        """a path as Windows' start wants it: back slashes (//wsl$/... -> \\\\wsl$\\...)"""
        return str(p).replace('/', '\\')

    def own_file(self, path):
        """is path this program itself (the stack's own file, as a standalone's exe)?"""
        me = getattr(self.rt.harvest.main, 'filename', '') or ''
        norm = lambda x: str(x).replace('\\', '/').strip().strip('"').lower()
        return bool(me) and norm(path) == norm(me)

    def launch(self, es, words):
        """launch document X / launch url X (Windows opens it: Explorer for a folder), launch X with Y (program Y
        opens X). A real window only (owner 26 Nov: real apps); in checks it is recorded, not started.
        Launching this program itself ("a second copy", the Library's Play) goes to rt.on_self_launch."""
        rt = self.rt
        if es and str(es[0]).lower() in ('document', 'url') and len(es) > 1:
            what, prog = str(es[1]), None
        elif es and 'with' in words and len(es) > 1:
            what, prog = str(es[0]), str(es[1])
        elif es:
            what, prog = None, str(es[0])          # launch "program.exe"
        else:
            return ''
        if prog is not None and self.own_file(prog):
            return self.self_launch([what] if what is not None else [])
        cmd = 'start "" ' + ('"%s" ' % self.win_path(prog) if prog else '') + ('"%s"' % self.win_path(what) if what else '')
        if not (getattr(rt, 'real_app', False) and rt.start_programs):
            rt.not_started.append('launch: ' + cmd)
            return ''
        self.windows_shell(cmd)
        return ''

    def self_launch(self, args):
        """a second copy of this program with these arguments (a standalone starting itself again)"""
        rt = self.rt
        if getattr(rt, 'on_self_launch', None) is None or not rt.start_programs:
            rt.not_started.append('this program again: %s' % ' '.join(args))
            return ''
        print('second copy:', args, flush=True)
        rt.on_self_launch(list(args))
        return ''

    SELF_START = re.compile(r'^\s*start\s+""\s+"([^"]+)"\s*(.*)$', re.I)

    def send(self, name, parts):
        rt = self.rt
        i, function = 0, False
        if (name == 'dispatch' and len(parts) > 1 and parts[0][0] == 'e' and parts[1][0] == 'e'
                and to_text(parts[0][1]).lower() == 'function'):
            i, function = 1, True              # dispatch function "f" to X with ...: its value is the result
        msg = to_text(parts[i][1]) if len(parts) > i and parts[i][0] == 'e' else ''
        if name == 'send' and len(parts) > 1 and parts[1] == ('w', '#args'):    # parser.send_parts: the sender's values
            end = parts.index(('w', '#end'))
            msg = SentMessage(msg, [v for _, v in parts[2:end]])
            parts = parts[:1] + parts[end + 1:]
        i, target, delay, args = i + 1, None, None, []
        while i < len(parts):
            k, v = parts[i]
            if (k, v) == ('w', 'to') and i + 1 < len(parts):
                target = self.resolve(to_text(parts[i + 1][1]))
                i += 2
            elif (k, v) == ('w', 'in') and i + 1 < len(parts):
                n = to_num(parts[i + 1][1])
                unit = parts[i + 2][1] if i + 2 < len(parts) and parts[i + 2][0] == 'w' else 'ticks'
                delay = n * {'milliseconds': 1, 'millisecond': 1, 'seconds': 1000, 'second': 1000,
                             'ticks': 1000 / 60, 'tick': 1000 / 60}.get(unit, 1)
                i += 3
            elif (k, v) == ('w', 'with'):
                args = [vv for kk, vv in parts[i + 1:] if kk == 'e']
                break
            else:
                i += 1
        if target is None:
            target = rt.running_obj() or rt.default_stack.current
        if name == 'dispatch':
            r = rt.dispatch(target, msg, args, 'function' if function else 'command', raises=True)
            self.cmd_it = rt.dispatched        # it = handled / unhandled / passed (the interpreter puts it)
            self.cmd_keep = rt.dispatched == 'unhandled'   # the result stays what it was (both engines, 20 Dec)
            return r if isinstance(r, (str, dict)) else ''   # an array too: dispatch function (both engines, 19 Dec)
        if delay is not None:
            return str(rt.after(delay, target, msg))
        rt.send_text(target, msg)
        return ''

    @staticmethod
    def wait_ms(parts):
        """wait N [ticks|milliseconds|seconds] (ticks when no unit); wait until/while: 0 here"""
        if parts and parts[0] in (('w', 'until'), ('w', 'while')):
            return 0
        try:
            n = to_num(parts[0][1]) if parts else 0
        except XtError:
            return 0
        unit = next((v for k, v in parts[1:] if k == 'w' and v != 'with'), 'ticks')
        return n * {'milliseconds': 1, 'millisecond': 1, 'seconds': 1000, 'second': 1000}.get(unit, 1000 / 60)

    def go(self, text):
        rt = self.rt
        t = re.sub(r'^\s*to\s+', '', text.strip(), flags=re.I)
        st = rt.default_stack
        low = t.lower()
        m = re.match(r'invisible\s+', low)
        if m:                                  # go invisible stack "X": open, the defaultStack, not shown (measured 20 Dec)
            o = self.resolve(t[m.end():])
            st = o if o.type == 'stack' else o.stack
            st.props['visible'] = 'false'
            rt.go_hidden(st, st.current if o is st else o)
            return
        if low.startswith('next'):
            i = st.children.index(st.current)
            card = st.children[(i + 1) % len(st.children)]
        elif low.startswith(('prev', 'previous', 'back')):
            i = st.children.index(st.current)
            card = st.children[i - 1]
        elif low.startswith('first card'):
            card = st.children[0]
        elif low.startswith('last card'):
            card = st.children[-1]
        else:
            card = self.resolve(t)
            if card.type == 'stack':           # go_card makes it the default stack (after its same-card check)
                card = card.current
        rt.go_card(card)
        return ''

    # ------------------------------------------------------------ files
    @staticmethod
    def user_home():
        """the user's home: under WSL the Windows profile (/mnt/c/Users/<name>), else ~"""
        prof = os.environ.get('USERPROFILE', '')
        if not prof and os.path.isdir('/mnt/c/Users'):
            try:
                import subprocess
                prof = subprocess.run(['cmd.exe', '/c', 'echo %USERPROFILE%'], capture_output=True, text=True,
                                      stdin=subprocess.DEVNULL, timeout=5, cwd='/mnt/c').stdout.strip()
            except (OSError, subprocess.SubprocessError):
                prof = ''
        p = StackHost.real_path(prof) if prof else ''
        return p if p and os.path.isdir(p) else os.path.expanduser('~')

    @staticmethod
    def real_path(p):
        """a path as a script gives it -> one this Python can open: C:/x or C:\\x -> /mnt/c/x under WSL"""
        p = str(p).replace('\\', '/')
        m = re.match(r'(?i)^//(?:wsl\$|wsl\.localhost)/[^/]+(/.*)$', p)   # //wsl$/Ubuntu/home/... (his Windows
        if m:                                                            # LiveCode's name for a WSL file)
            return m.group(1)
        m = re.match(r'^([A-Za-z]):/(.*)$', p)
        if m and os.path.isdir('/mnt/%s' % m.group(1).lower()):
            return '/mnt/%s/%s' % (m.group(1).lower(), m.group(2))
        return p

    def list_dir(self, kind, path=None, detailed=False):
        """files() / folders(): the names in the defaultFolder (or path), one a line; folders() starts with ..
        detailed (the detailed files, measured 3 Dec 2026 on Windows): urlEncoded name, size (a folder: 0), resource
        size (empty), creation, modified, accessed (seconds), backup, owner, group (empty), 777, file type (empty);
        the detailed folders: .. alone on the first line"""
        d = self.real_path(path) if path else self.default_folder
        try:
            names = sorted(os.listdir(d), key=str.lower)
        except OSError:
            return ''
        if kind == 'files':
            names = [n for n in names if os.path.isfile(os.path.join(d, n))]
        else:
            names = ['..'] + [n for n in names if os.path.isdir(os.path.join(d, n))]
        if not detailed:
            return '\n'.join(names)
        from ..interp import url_encode
        out = []
        for n in names:
            if n == '..':                      # the parent folder: its name only (measured)
                out.append(n)
                continue
            try:
                st = os.stat(os.path.join(d, n))
            except OSError:
                continue
            size = st.st_size if kind == 'files' else 0
            out.append('%s,%d,,%d,%d,%d,,,,777,' % (url_encode(n), size, int(st.st_mtime), int(st.st_mtime),
                                                     int(st.st_atime)))
        return '\n'.join(out)

    def xt3d_write_path(self, p):
        """where an xt3d call (ExportImage, RenderTextureExport...) writes p: its folder made first when it is the
        sandbox's own (raylib does not make folders: a relative name in a hidden check failed, x1-16)"""
        out = self.write_path(self.real_path(p))
        if not getattr(self.rt, 'real_app', False):
            os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
        return out

    def write_path(self, p):
        """where a write to p goes: p itself in the owner's own window (rt.real_app), else the sandbox copy"""
        if getattr(self.rt, 'real_app', False):
            return os.path.abspath(self.real_path(p))
        return self.sandboxed(p)

    def sandboxed(self, p):
        home = os.path.abspath(getattr(self, 'sandbox_root', None) or self.folders.get('home', 'run_files'))
        # under Linux V:/x is no path of this machine; under Windows it is one, and may well be the sandbox itself
        # (the recorded GIF went to elsewhere/V_/..., not where the example said: 22 Dec)
        drive = re.match(r'^[A-Za-z]:[/\\]', p)
        full = os.path.abspath(p) if (os.name == 'nt' if drive else not re.match(r'^[a-z]+:', p)) else None
        if full is not None:
            at, root = os.path.normcase(full), os.path.normcase(home)
            if at == root or at.startswith(root + os.sep):
                return full
        safe = re.sub(r'[^A-Za-z0-9._/-]', '_', p.lstrip('/'))
        safe = '/'.join(x for x in safe.split('/') if x not in ('', '.', '..'))
        return os.path.join(home, 'elsewhere', safe or 'unnamed')

    def special_folder(self, name):
        name = name.lower()
        if name == 'engine' and not self.folders.get('engine'):   # a program sits beside its files (the environment here is
            f = str(getattr(self.rt.harvest.main, 'filename', '') or '').replace('\\', '/')     # a standalone's): so does the
            return f.rpartition('/')[0]                            # stack when nothing else is said (open_stack.py --engine)
        return self.folders.get(name, '')

    def _path(self, ref):
        low = ref.lower()
        path = ref[5:] if low.startswith('file:') else ref[8:] if low.startswith('binfile:') else ref
        return self.real_path(path)

    @staticmethod
    def _kind(kind, ref):
        """URL ("binfile:" & x): the kind is in the text"""
        return 'binfile' if ref.lower().startswith('binfile:') else 'file' if ref.lower().startswith('file:') else kind

    def read_url(self, kind, ref):
        kind = self._kind(kind, ref)
        p = self._path(ref)
        sp = self.write_path(p)                # written here before: the sandbox copy is the file now (copy on
        if os.path.exists(sp):                 # write), so `put x after URL "file:..."` adds instead of replacing
            p = sp
        elif os.path.abspath(sp) in self.gone:
            return ''                          # this run deleted it
        if not os.path.exists(p):
            return ''
        if kind == 'binfile':                  # one char a byte (measured 25 Nov: a 6-byte UTF-8 file is 6 long)
            return open(p, 'rb').read().decode('latin-1')
        # file: is UTF-8 text here; LiveCode gives one char a byte there too (also 6): NOT the same yet
        return open(p, encoding='utf-8', errors='replace').read()

    def delete_file(self, path):
        """delete file "x" (10 Dec, LIB_CONFIG's Config.Clear): in the owner's own window the file goes, as in
        LiveCode. In tests and surveys only the sandbox's copy is removed; a real file of that name stays where it
        is, and this run no longer sees it (self.gone) until it writes it again"""
        p = self.real_path(path)
        if not os.path.isabs(p):
            p = os.path.join(self.default_folder, p)
        wp = self.write_path(p)
        if os.path.isfile(wp):
            os.remove(wp)
        if not getattr(self.rt, 'real_app', False):
            self.gone.add(os.path.abspath(wp))

    def write_url(self, kind, ref, text):
        """a real window writes the real file (owner 26 Nov: "as if they are real apps"); tests and surveys
        write in the sandbox (run_files): any other path is redirected under run_files/elsewhere/"""
        kind = self._kind(kind, ref)
        asked = self._path(ref)
        p = self.write_path(asked)
        d = os.path.dirname(p)
        asked = os.path.dirname(asked if os.path.isabs(asked) else os.path.join(self.default_folder, asked))
        if d and not os.path.isdir(d) and not os.path.isdir(asked):
            return "can't open file"           # no such folder: the result says so, nothing is made (measured 20 Dec)
        if d:
            os.makedirs(d, exist_ok=True)
        if kind == 'binfile':                  # one char a byte back to the byte
            open(p, 'wb').write(text.encode('latin-1', 'replace'))
            return
        open(p, 'w', encoding='utf-8').write(text)
