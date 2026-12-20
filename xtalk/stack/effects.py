"""LiveCode's graphic effects in the Python window: outerGlow, innerGlow, dropShadow, innerShadow, colorOverlay
(x1-09, docs/SHADERS.md). Needs .venv (raylib). The shaders are LIB_SHADERS/shaders/*.fs.

Per object with an effect, at the window's scale:
  1. its shape: the object drawn alone into a texture, padded by the effect's size (+ distance, + line width);
  2. grown (grow.fs: by LiveCode's spread, the inner effects as well), then blurred
     (blur.fs, across then down): the sizes LiveCode 9.6.3 draws, measured 28 Nov 2026 (fx_size below);
  3. drawn: dropShadow and outerGlow UNDER the object (glow.fs), colorOverlay, innerShadow, innerGlow OVER it
     (glow.fs / inner.fs). LiveCode's order: shadow, glow, object, overlay, inner shadow, inner glow.
The textures are made again only when the object changes (rect, points, text, props, scale).
A stack with no effects costs one number compare a frame (rt.fx_version, View.draw_card).
"""
import math, os
import pyray as rl
from .host import EFFECTS, FX_DEFAULTS, effect_of

SHADER_DIR = os.environ.get('XTALK_SHADERS') or os.path.expanduser('~/projects/LIB_SHADERS/shaders')
UNDER = ('dropshadow', 'outerglow')
OVER = ('coloroverlay', 'innershadow', 'innerglow')
# what an effect draws when a key is not set: LiveCode's own (measured 28 Nov, LIVECODE_FACTS "Graphic effects")
DEFAULTS = FX_DEFAULTS


def fx_size(d, scale):
    """(grow, sigma) in pixels for an effect, as LiveCode 9.6.3 draws it (measured 28 Nov 2026 with the xt3d bench:
    26 probe cells, LIVECODE_FACTS "Graphic effects"; a glow's mean error about 0.2 of a level in 255): with a
    spread the shape first grows by 1.1 * size * spread - 2 pixels; then a gaussian blur of sigma
    max(1, 0.95 * (size / 3 + 0.4)) * (1 - spread) ^ 0.75 (spread as 0..1; none at spread 255).
    The filter (box3pass, gaussian...) and range change nothing in LiveCode."""
    size = max(0.0, num(d, 'size'))
    sp = max(0.0, min(255.0, num(d, 'spread'))) / 255.0
    grow = max(0.0, 1.1 * size * sp - 2.0) if sp > 0 else 0.0
    sigma = 0.0 if size <= 0 or sp >= 1.0 else max(1.0, 0.95 * (size / 3.0 + 0.4)) * (1.0 - sp) ** 0.75
    return grow * scale, sigma * scale


def blend_alpha(view, o):
    """1 - blendLevel / 100: a graphic and its effects drawn as one translucent layer"""
    try:
        bl = float(view.prop(o, 'blendLevel') or 0)
    except ValueError:
        bl = 0.0
    return 1.0 - max(0.0, min(100.0, bl)) / 100.0


def num(d, k, default=None):
    v = next((v for x, v in d.items() if x.lower() == k), None)
    try:
        return float(v)
    except (TypeError, ValueError):
        return float(DEFAULTS[k] if default is None else default)


def rgba(d, view):
    from .view import colour
    c = colour(next((v for x, v in d.items() if x.lower() == 'color'), None) or DEFAULTS['color'], rl.BLACK)
    op = max(0.0, min(255.0, num(d, 'opacity'))) / 255.0
    return (c.r / 255.0, c.g / 255.0, c.b / 255.0, op)


class Effects:
    def __init__(self, view):
        self.view = view
        self.shaders = None            # name -> (shader, {uniform: location}); False: could not load
        self.cache = {}                # id(object) -> {'sig', 'pad', 'size', 'mask', 'tmp', 'blur': {effect: rt}}
        self.objs = {}                 # id -> object: the current card's objects with an effect
        self.seen = None               # (rt.fx_version, card) the list was made for
        self.ms = 0.0                  # time spent making textures (the last frame), for checks

    # ------------------------------------------------------------ which objects
    def refresh(self):
        """the objects of the shown card with an effect: looked for again only when an effect was set, an
        object made, or another card shown (one compare a frame otherwise)"""
        rt = self.view.rt
        card = rt.default_stack.current
        key = (getattr(rt, 'fx_version', 0), id(card))
        if key == self.seen:
            return self.objs
        self.seen = key
        objs = {}
        if card is not None:
            for o in card.flat():
                if any(effect_of(o, p) for p in EFFECTS):
                    objs[id(o)] = o
        for k in [k for k in self.cache if k not in objs]:
            self.forget(k)
        self.objs = objs
        return objs

    def forget(self, k):
        c = self.cache.pop(k, None)
        if c:
            for rt_ in [c['mask'], c['tmp'], c['grow']] + list(c['blur'].values()):
                rl.unload_render_texture(rt_)

    def close(self):
        for k in list(self.cache):
            self.forget(k)
        if self.shaders:
            for sh, _ in self.shaders.values():
                rl.unload_shader(sh)
        self.shaders = None

    # ------------------------------------------------------------ shaders
    def load(self):
        if self.shaders is not None:
            return bool(self.shaders)
        self.shaders = {}
        names = {'blur': ('texel', 'dir', 'sigma'), 'grow': ('texel', 'grow', 'erode'),
                 'glow': ('glowColor', 'mask', 'shift', 'knock'), 'inner': ('mask', 'shift', 'glowColor', 'center')}
        for n, uniforms in names.items():
            path = os.path.join(SHADER_DIR, n + '.fs')
            if not os.path.isfile(path):
                print('effects: no shader', path, '- graphic effects are not drawn', flush=True)
                self.shaders = False
                return False
            sh = rl.load_shader(rl.ffi.NULL, path)
            if not sh.id or not rl.is_shader_valid(sh):
                print('effects: shader did not compile', path, flush=True)
                self.shaders = False
                return False
            self.shaders[n] = (sh, {u: rl.get_shader_location(sh, u) for u in uniforms})
        return True

    def uniform(self, name, u, v):
        sh, loc = self.shaders[name]
        if isinstance(v, (int, float)):
            rl.set_shader_value(sh, loc[u], rl.ffi.new('float *', float(v)), rl.SHADER_UNIFORM_FLOAT)
        else:
            kind = {2: rl.SHADER_UNIFORM_VEC2, 4: rl.SHADER_UNIFORM_VEC4}[len(v)]
            rl.set_shader_value(sh, loc[u], rl.ffi.new('float[]', [float(x) for x in v]), kind)

    # ------------------------------------------------------------ the textures
    def effects(self, o):
        return {p: effect_of(o, p) for p in EFFECTS if effect_of(o, p)}

    def prepare(self):
        """before the card is drawn (outside its scale matrix: a texture pass resets it): make the shapes and
        blurs of the objects whose look changed"""
        objs = self.refresh()
        if not objs or not self.load():
            return
        import time
        t0 = time.perf_counter()
        for k, o in objs.items():
            if self.view.rt._shown(o):
                self.make(k, o)
        self.ms = (time.perf_counter() - t0) * 1000

    def sig(self, o, fx):
        """what the shape looks like, not where it is: a moving puck keeps its textures (only drawn elsewhere)"""
        v = self.view
        l, t, r, b = o.rect
        pts = None if not o.points else tuple(None if q is None else (q[0] - l, q[1] - t) for q in o.points)
        return (r - l, b - t, v.scale, repr(sorted(fx.items())), pts, o.text, str(o.props),
                id(getattr(o, 'imagedata', None)), self.holes(o))

    def holes(self, o):
        """a moving GIF with see-through parts has another outline in every frame: the frame it is on; else None"""
        rt = self.view.rt
        pic = rt.picture(o) if o.type == 'image' else None
        if pic is None or pic.frames < 2:
            return None
        if getattr(pic, 'holes', None) is None:
            pic.holes = min(pic.frame(1)[3::4], default=255) < 255
        return rt.image_frame(o, pic) if pic.holes else None

    def make(self, k, o):
        v = self.view
        fx = self.effects(o)
        s = self.sig(o, fx)
        c = self.cache.get(k)
        if c is not None and c['sig'] == s:
            return
        pad = 2
        for p, d in fx.items():
            extra = num(d, 'distance') if p in ('dropshadow', 'innershadow') else 0
            grow, sigma = fx_size(d, 1.0)            # how far it reaches: the grow, then three sigmas of blur
            pad = max(pad, math.ceil(grow + 3 * sigma) + extra + 2)
        try:
            pad += float(v.prop(o, 'lineSize') or 1)
        except ValueError:
            pad += 1
        l, t, r, b = o.rect
        ox, oy = l - pad, t - pad
        w = max(1, int(math.ceil((r - l + 2 * pad) * v.scale)))
        h = max(1, int(math.ceil((b - t + 2 * pad) * v.scale)))
        w, h = min(w, 4096), min(h, 4096)
        if c is None or c['size'] != (w, h):
            self.forget(k)
            c = {'mask': rl.load_render_texture(w, h), 'tmp': rl.load_render_texture(w, h),
                 'grow': rl.load_render_texture(w, h), 'blur': {}, 'size': (w, h)}
            for t in (c['mask'], c['tmp'], c['grow']):     # bilinear: a big blur samples between texels
                rl.set_texture_filter(t.texture, rl.TEXTURE_FILTER_BILINEAR)
            self.cache[k] = c
        c['sig'], c['pad'] = s, pad
        # 1. the shape
        rl.begin_texture_mode(c['mask'])
        rl.clear_background(rl.BLANK)
        rl.rl_push_matrix()
        rl.rl_scalef(v.scale, v.scale, 1)
        rl.rl_translatef(-ox, -oy, 0)
        v.fx_origin = (ox, oy)                   # fields clip with scissors in pixels: from this texture's corner
        try:
            getattr(v, 'draw_' + o.type, v.draw_other)(o)
        finally:
            v.fx_origin = None
        rl.rl_draw_render_batch_active()
        rl.rl_pop_matrix()
        rl.end_texture_mode()
        # 2. per effect: the shape grown, then blurred, each by LiveCode's measured sizes
        for p, d in fx.items():
            if p == 'coloroverlay':
                continue
            grow, sigma = fx_size(d, v.scale)
            dst = c['blur'].get(p)
            if dst is None:
                dst = c['blur'][p] = rl.load_render_texture(w, h)
                rl.set_texture_filter(dst.texture, rl.TEXTURE_FILTER_BILINEAR)
            # the inner effects too: spread GROWS the shape (their glow thins), measured 28 Nov (NeonArcade's paddle
            # glow, size 67 spread 47: 80 at the edge in LiveCode; shrinking it gave 210)
            self.grow(c['mask'], c['grow'], grow, False, w, h)
            self.blur(c['grow'], c['tmp'], sigma, (1, 0), w, h)
            self.blur(c['tmp'], dst, sigma, (0, 1), w, h)
        for p in [p for p in c['blur'] if p not in fx or p == 'coloroverlay']:
            rl.unload_render_texture(c['blur'].pop(p))

    def grow(self, src, dst, grow, erode, w, h):
        self.pass_('grow', src, dst, w, h, texel=(1.0 / w, 1.0 / h), grow=grow, erode=1.0 if erode else 0.0)

    def blur(self, src, dst, sigma, direction, w, h):
        self.pass_('blur', src, dst, w, h, texel=(1.0 / w, 1.0 / h), dir=direction, sigma=sigma)

    def pass_(self, name, src, dst, w, h, **uniforms):
        sh = self.shaders[name][0]
        rl.begin_texture_mode(dst)
        rl.clear_background(rl.BLANK)
        rl.begin_shader_mode(sh)
        for u, val in uniforms.items():
            self.uniform(name, u, val)
        rl.rl_set_blend_factors(1, 0, 0x8006)    # copied as it is (no blending with the cleared texture);
        rl.begin_blend_mode(rl.BLEND_CUSTOM)     # the factors first: BeginBlendMode takes them as they are
        rl.draw_texture_rec(src.texture, rl.Rectangle(0, 0, w, -h), rl.Vector2(0, 0), rl.WHITE)
        rl.end_blend_mode()
        rl.end_shader_mode()
        rl.end_texture_mode()

    # ------------------------------------------------------------ drawing (inside the card's scale matrix)
    def draw(self, o, which):
        """which = UNDER (before the object is drawn) or OVER (after)"""
        c = self.cache.get(id(o))
        if c is None or not self.shaders:
            return
        v = self.view
        fx = self.effects(o)
        w, h = c['size']
        ox, oy = o.rect[0] - c['pad'], o.rect[1] - c['pad']   # where it is now (the shape may have moved)
        fa = blend_alpha(v, o)
        for p in which:
            d = fx.get(p)
            if d is None:
                continue
            col = rgba(d, v)
            col = col[:3] + (col[3] * fa,)
            dx = dy = 0.0
            if p in ('dropshadow', 'innershadow'):
                a = math.radians(num(d, 'angle'))
                dist = num(d, 'distance')
                dx, dy = dist * math.cos(a), dist * math.sin(a)
            dest = rl.Rectangle(ox + dx if p == 'dropshadow' else ox, oy + dy if p == 'dropshadow' else oy,
                                w / v.scale, h / v.scale)
            if p in ('innerglow', 'innershadow'):
                name = 'inner'
                tex = c['blur'][p].texture
            else:
                name = 'glow'
                tex = (c['mask'] if p == 'coloroverlay' else c['blur'][p]).texture
            sh = self.shaders[name][0]
            rl.rl_draw_render_batch_active()
            rl.begin_shader_mode(sh)
            self.uniform(name, 'glowColor', col)
            if name == 'glow':
                # a translucent object: none of its glow / shadow under it (LiveCode draws them as one layer)
                rl.set_shader_value_texture(sh, self.shaders['glow'][1]['mask'], c['mask'].texture)
                self.uniform('glow', 'shift', (dx * v.scale / w, -dy * v.scale / h) if p == 'dropshadow' else (0.0, 0.0))
                self.uniform('glow', 'knock', 1.0 if fa < 1.0 and p in UNDER else 0.0)
            if name == 'inner':
                rl.set_shader_value_texture(sh, self.shaders['inner'][1]['mask'], c['mask'].texture)
                # the sampled texture is drawn upside down (source height negative): down in the card is -v
                self.uniform('inner', 'shift', (dx * v.scale / w, -dy * v.scale / h) if p == 'innershadow' else (0.0, 0.0))
                src = next((x for k, x in d.items() if k.lower() == 'source'), 'edge')
                self.uniform('inner', 'center', 1.0 if str(src).lower() == 'center' else 0.0)
            rl.draw_texture_pro(tex, rl.Rectangle(0, 0, w, -h), dest, rl.Vector2(0, 0), 0, rl.WHITE)
            rl.end_shader_mode()
