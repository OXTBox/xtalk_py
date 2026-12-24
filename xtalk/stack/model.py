"""The objects of a stack, loaded from an XTJSON harvest (LIB_XTJSON/docs/HARVEST_FORMAT.md).

Plain Python, no GUI. A property is looked up as the harvest says: the object's own props, then the
manifest's typeDefaults for its type, then empty. Geometry lives in `rect` only.
"""
import json, math, os
from .styled import from_html
from ..values import XtArray

CONTROL_TYPES = ('button', 'field', 'graphic', 'image', 'group', 'scrollbar', 'player', 'widget')
# LiveCode 9.6.3's own defaults per object type (a new button's showName is true...), as every harvest records
# them (all 14 harvests the same, 28 Nov). Used when a harvest has none: a script-only stack made into a harvest
# (tools/run_example_xt.py, xtalk/session.py), else its buttons created by script drew without their names.
LIVECODE_TYPE_DEFAULTS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'type_defaults.json'),
                                        encoding='utf-8'))


def num_text(v):
    """a JSON number as xTalk shows it"""
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def to_xtalk(v):
    """a harvested value -> xTalk text, or an array (dict) for custom arrays"""
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return num_text(v)
    if isinstance(v, list):
        if all(isinstance(x, (int, float, str)) and not isinstance(x, bool) for x in v):
            return ','.join(num_text(x) if not isinstance(x, str) else x for x in v)
        return XtArray({str(i + 1): to_xtalk(x) for i, x in enumerate(v)})
    if isinstance(v, dict):
        return XtArray({str(k): to_xtalk(x) for k, x in v.items()})
    return str(v)


def regular_points(rect, sides, angle):
    """a regular graphic's corners (measured 26 Nov, LIVECODE_FACTS): vertex k at angle + k*360/sides degrees,
    clockwise on screen from straight right; centre (l+r) div 2, (t+b) div 2; radii width div 2 - 1 and
    height div 2 - 1; each offset from the centre rounded half toward the centre (110.5 -> 111, 129.5 -> 129);
    the first repeated at the end"""
    l, t, r, b = rect
    cx, cy = (l + r) // 2, (t + b) // 2
    rx, ry = (r - l) // 2 - 1, (b - t) // 2 - 1
    n = max(3, int(sides))
    def near(v):
        v = round(v, 6)
        return int(math.copysign(math.ceil(abs(v) - 0.5), v))
    pts = []
    for k in range(n):
        a = math.radians(angle + k * 360.0 / n)
        pts.append([cx + near(rx * math.cos(a)), cy + near(ry * math.sin(a))])
    return pts + [pts[0]]


# OXT-Beyond's dark theme, asked of OXT-Beyond 25 Nov (a new stack, button, field: effective colours)
OXT_DARK = {'foregroundColor': '255,255,255', 'backgroundColor': '32,32,32', 'hiliteColor': '0,120,215'}


CHANGES = [0]          # counts every change of any property: what is remembered about properties holds while it stands still


class Props(dict):
    """an object's properties (harvest names, any case) with an index: keys_for(canonical name) -> the keys
    that mean it, in order, so a lookup is one step, not a walk over every property (a frame asks often)"""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._idx = None
        CHANGES[0] += 1

    def keys_for(self, cp):
        idx = self._idx
        if idx is None:
            from .host import canon
            idx = {}
            for k in self:
                idx.setdefault(canon(k), []).append(k)
            self._idx = idx
        return idx.get(cp, ())

    def __setitem__(self, k, v):
        if k not in self:
            self._idx = None
        elif type(v) is str and v == self[k]:
            return                                # the same text again: nothing changes (a list may have changed in place)
        CHANGES[0] += 1
        super().__setitem__(k, v)

    def __delitem__(self, k):
        self._idx = None
        CHANGES[0] += 1
        super().__delitem__(k)

    def pop(self, *a):
        self._idx = None
        CHANGES[0] += 1
        return super().pop(*a)

    def popitem(self):
        self._idx = None
        CHANGES[0] += 1
        return super().popitem()

    def clear(self):
        self._idx = None
        CHANGES[0] += 1
        super().clear()

    def update(self, *a, **kw):
        self._idx = None
        CHANGES[0] += 1
        super().update(*a, **kw)

    def setdefault(self, k, v=None):
        if k not in self:
            self._idx = None
            CHANGES[0] += 1
        return super().setdefault(k, v)


TREE = [0]             # counts every change of what is in what, its order and its names


class Kids(list):
    """the children of a stack, card or group: every change is counted (TREE)"""


def _counted(m):
    def f(self, *a, **kw):
        TREE[0] += 1
        return m(self, *a, **kw)
    return f


for _m in ('append', 'extend', 'insert', 'remove', 'pop', 'clear', 'sort', 'reverse', '__setitem__', '__delitem__', '__iadd__'):
    setattr(Kids, _m, _counted(getattr(list, _m)))


class Obj:
    """a stack, card or control"""

    @property
    def children(self):
        return self._children

    @children.setter
    def children(self, v):
        TREE[0] += 1
        self._children = Kids(v)

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, v):
        TREE[0] += 1
        self._name = v

    _tree = (-1, None, None)

    def tree(self):
        """(TREE, the controls in layer order, {(type or 'control', lower-case name): the first so named})"""
        t = self._tree
        if t[0] != TREE[0]:
            out = []
            for c in self._children:
                out.append(c)
                if c.type == 'group':
                    out.extend(c.tree()[1])
            t = self._tree = (TREE[0], out, {})
        return t

    def named(self, kind, name):
        """the first control of that type ('control': any) and name, as LiveCode finds it (None: none)"""
        t = self.tree()
        k = (kind, name.lower())
        if k not in t[2]:
            t[2][k] = next((o for o in t[1] if (kind == 'control' or o.type == kind) and str(o._name).lower() == k[1]), None)
        return t[2][k]

    def steady(self):
        """answers remembered about this object, forgotten at any change of any property, or of what is in what
        (a colour or font may come from the group, card or stack around it) (ISSUES 0046)"""
        m = self._memo
        if m[0] != CHANGES[0] or m[1] != TREE[0]:
            m = self._memo = (CHANGES[0], TREE[0], {})
        return m[2]

    def __init__(self, kind, node, stack=None, parent=None):
        self.type = kind
        if kind == 'group':
            self.__class__ = GroupObj           # its rect fits what is in it
        self.node = node
        self.name = node.get('name', '')
        self.id = int(node.get('id', 0))
        self.props = Props(node.get('props', {}))
        self.rect = [int(round(x)) for x in node.get('rect', [0, 0, 0, 0])]
        self.text = node.get('text', '')
        self.styles = None          # a field's styled text: one style per character (styled.py), None = plain
        self.image_sources = {}     # a field's pictures: char offset -> image id, drawn in place of the char
        if node.get('htmlText'):
            t, st = from_html(node['htmlText'])
            if t == self.text:
                self.styles = st
        self.points = node.get('points')
        self.custom, self.sets = {}, {}
        self.script = ''
        self.children = []          # cards of a stack; controls of a card or group (layer order)
        self.parent = parent        # stack of a card; card or group of a control
        self.stack = stack
        self.layer = node.get('layer', 0)

    # an image's pixels (imageData). Direct drawing (xt3d games, 26 Nov): the frame stays on the graphics
    # card (direct_tex, a raylib texture drawn as it is) and the text of its pixels is made only when someone
    # reads them (pixels_from: a function giving that text). Setting imageData ends direct drawing.
    _imagedata = None
    _memo = (-1, None)          # what was looked up since the last change of a property (steady)
    pixels_from = None
    direct_tex = None

    @property
    def imagedata(self):
        f = self.pixels_from
        if f is not None:
            self.pixels_from = None
            self._imagedata = f()
        return self._imagedata

    @imagedata.setter
    def imagedata(self, v):
        self.pixels_from = None
        self.direct_tex = None
        self._imagedata = v

    def __repr__(self):
        return '<%s %r id %d>' % (self.type, self.name, self.id)

    @property
    def rect(self):
        """a card fills its stack's window: 0,0,width,height (measured 25 Nov)"""
        if self.type == 'card' and self.stack is not None and self.stack is not self:
            r = self.stack.rect
            return [0, 0, r[2] - r[0], r[3] - r[1]]
        return self._rect

    @rect.setter
    def rect(self, v):
        self._rect = v

    # ---- where it sits
    @property
    def card(self):
        o = self
        while o is not None and o.type != 'card':
            o = o.parent
        return o

    def flat(self):
        """controls in layer order, a group's children right after the group"""
        return list(self.tree()[1])

    # ---- geometry
    @property
    def width(self):
        return self.rect[2] - self.rect[0]

    @property
    def height(self):
        return self.rect[3] - self.rect[1]

    @property
    def loc(self):
        return (math.trunc((self.rect[0] + self.rect[2]) / 2), math.trunc((self.rect[1] + self.rect[3]) / 2))


class Stack(Obj):
    def __init__(self, node, folder, defaults):
        super().__init__('stack', node)
        self.stack = self
        self.folder = folder
        self.defaults = defaults           # typeDefaults of the manifest
        self.effective = node.get('effective', {})
        self.role = node.get('role', 'main')
        self.size = node.get('size', [self.width, self.height])
        self.ids = {}
        self.current = None                # the card shown
        self._load_common(self, node)
        shared = []
        for cn in node.get('cards', []):
            card = Obj('card', cn, self, self)
            card.number = cn.get('number', len(self.children) + 1)
            self._load_common(card, cn)
            self.children.append(card)
            card.children = self._controls(cn.get('controls', []), card, shared)
        for slot, parent, ref in shared:   # a background group placed on several cards: the same object
            real = self.ids.get(ref.get('id'))
            if real is not None:
                parent.children[slot] = real
        self.current = self.children[0] if self.children else None

    def _controls(self, nodes, parent, shared):
        out = []
        for n in nodes:
            if n.get('sharedRef'):
                shared.append((len(out), parent, n))
                out.append(Obj(n.get('type', 'group'), n, self, parent))
                continue
            o = Obj(n.get('type', 'control'), n, self, parent)
            self._load_common(o, n)
            if o.type == 'group':
                o.children = self._controls(n.get('controls', []), o, shared)
            out.append(o)
        return out

    def _load_common(self, o, node):
        self.ids[o.id] = o
        cust = dict(node.get('custom', {}))
        sets = cust.pop('$sets', {})
        o.custom = {k: self._value(v) for k, v in cust.items()}
        o.sets = {k: {kk: self._value(vv) for kk, vv in v.items()} if isinstance(v, dict) else self._value(v)
                  for k, v in sets.items()}
        sc = node.get('script')
        if isinstance(sc, dict):
            if 'text' in sc:
                o.script = sc['text']
            elif sc.get('file'):
                p = os.path.join(self.folder, sc['file'])
                if os.path.exists(p):
                    o.script = open(p, encoding='utf-8', errors='replace').read()

    def _value(self, v):
        if isinstance(v, dict) and '$file' in v:
            if v.get('$binary'):
                return ''
            p = os.path.join(self.folder, v['$file'])
            return open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else ''
        return to_xtalk(v)

    # ---- properties
    def default(self, kind, prop):
        """(the harvest's key, value) of a type default, matched without case, or (None, None)"""
        low = self.__dict__.get('_low_defaults')
        if low is None:                    # the defaults never change after loading: one lower-case index
            low = self._low_defaults = {}
        idx = low.get(kind)
        if idx is None:
            idx = low[kind] = {}
            for k, v in self.defaults.get(kind, {}).items():
                idx.setdefault(k.lower(), (k, v))
        return idx.get(prop, (None, None))


def oxt_look(source, name):
    """does OXT-Beyond's dark look belong to this stack? its file ending, data/oxt_stacks.txt, or XTALK_THEME"""
    theme = os.environ.get('XTALK_THEME', '').lower()
    if theme in ('dark', 'light'):
        return theme == 'dark'
    if source.lower().endswith('.oxtstack'):
        return True
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'oxt_stacks.txt'), encoding='utf-8') as f:
            return name.lower() in [x.strip().lower() for x in f if x.strip() and not x.startswith('#')]
    except OSError:
        return False


class GroupObj(Obj):
    """a group: its rect fits its visible controls again after one of them changed (measured 24 Dec 2026, 9.6.3 and OXT-Beyond
    the same; was ISSUES 0093): theirs, and out by the margins and by a shown border. Not with lockLoc true. Worked out only when
    somebody asks: a game moves hundreds of graphics of a group in one frame"""
    unfit = False

    @property
    def rect(self):
        if self.unfit:
            self.unfit = False
            self._fit()
        return self._rect

    @rect.setter
    def rect(self, v):
        self.unfit = False
        self._rect = v

    def own_prop(self, p, default):
        for k in self.props.keys_for(p):
            return str(self.props[k])
        for k, v in self.custom.items():       # a stack without type defaults keeps it there
            if k.lower() == p:
                return str(v)
        _, d = self.stack.default('group', p) if self.stack is not None else (None, None)
        return default if d is None or d == '' else str(d)

    def locked(self):
        return self.own_prop('lockloc', 'false').lower() == 'true'

    def changed_inside(self):
        """a control in it was made, moved, shown, hidden or deleted, or its own margins changed"""
        g = self
        while g is not None and g.type == 'group' and not g.locked():
            g.unfit = True
            g = g.parent

    def _fit(self):
        rs = [c.rect for c in self.children if str(next((c.props[k] for k in c.props.keys_for('visible')), 'true')).lower() != 'false']
        try:
            m = [int(float(x)) for x in self.own_prop('margins', '4').split(',')]
        except ValueError:
            m = [4]
        m = m * 4 if len(m) < 4 else m
        if self.own_prop('showborder', 'false').lower() == 'true':
            try:
                b = int(float(self.own_prop('borderwidth', '2')))
            except ValueError:
                b = 2
            m = [x + b for x in m]
        if rs:
            self._rect = [min(r[0] for r in rs) - m[0], min(r[1] for r in rs) - m[1], max(r[2] for r in rs) + m[2], max(r[3] for r in rs) + m[3]]
        elif not self.children:                # empty: only its margins, at the top left it has
            l, t = self._rect[:2]
            self._rect = [l, t, l + m[0] + m[2], t + m[1] + m[3]]


class Harvest:
    """a harvest folder: the mainstack and its substacks"""

    def __init__(self, folder):
        self.folder = folder
        self.manifest = json.load(open(os.path.join(folder, 'manifest.json'), encoding='utf-8'))
        defaults = self.manifest.get('typeDefaults') or LIVECODE_TYPE_DEFAULTS
        self.stacks = []
        for s in self.manifest.get('stacks', []):
            node = json.load(open(os.path.join(folder, s['file']), encoding='utf-8'))
            self.stacks.append(Stack(node, folder, defaults))
        self.main = next((s for s in self.stacks if s.role == 'main'), self.stacks[0] if self.stacks else None)
        for s in self.stacks:
            s.mainstack = self.main
        self.errors = self.manifest.get('errors', [])
        if oxt_look(str(self.manifest.get('sourceFile', '')), self.main.name if self.main else ''):
            for s in self.stacks:              # made in OXT-Beyond: its dark theme where the stack sets no colour
                s.effective.update(OXT_DARK)   # (the harvest ran in LiveCode 9.6.3: black on black)
                s.theme = 'oxt-dark'

    def stack(self, name):
        for s in self.stacks:
            if s.name.lower() == name.lower():
                return s
        return None
