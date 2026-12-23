"""The bridge's hand-written helpers (xt3d_shim.c and the tail of xt3d.lcb), by hand, in the same order.

Each one does what its C twin does, including what it gives back with no window or a bad handle;
tests/test_xt3d.py checks them against the real bridge. Not the same yet:
- raylib's log lines (xt3d_SetTraceLogFile, xt3d_TraceLogCapture) are formatted by the C library's own vsnprintf
  through cffi (round 12): where no C library can be opened, a line keeps its raw text (%s left in).
- xt3d_RenderTextureImageData / AlphaData give the bytes as text (one char a byte), as LiveCode's
  imageData is; step 4 (where the 3D view draws) will likely draw the texture straight instead.
"""
import os, re, struct
from . import generated, mouse
from . import rl, ffi, ready, CLOSED, numstr, I, F, B, C, S, P, PW, R, W, MX, XtError   # noqa: F401
from .tables import TABLES, T_Image, T_Texture, T_RenderTexture, T_Font, T_Mesh, T_Shader, T_Material, T_Model, \
    T_ModelAnimation, T_Camera3D, T_Camera2D, T_Music

VERSION = '0.2.0'
G9 = '%.9g'


def _pad(a, k):
    return a + ('',) * (k - len(a))


def xt3d_Version(*a):
    return 'xt3d %s / raylib %s' % (VERSION, R(rl.RAYLIB_VERSION) if not isinstance(rl.RAYLIB_VERSION, str)
                                     else rl.RAYLIB_VERSION)


# ---- the window. In the stack runtime the stack's own window is raylib's window (HOST['view'] set by the
# view): a script's InitWindow / InitHidden find it ready and do nothing, as the shim does, and its
# CloseWindow must not close the stack, so it does nothing there either.
HOST = {'view': None}


def xt3d_CloseWindow(*a):
    if not ready():
        return ''
    if HOST['view'] is not None:    # the stack's window: closed for the script only (CLOSED, x1-04)
        CLOSED[0] = True
        return ''
    rl.CloseWindow()
    mouse.reset()
    return ''


def xt3d_IsWindowReady(*a):
    return 'true' if ready() else 'false'


def xt3d_InitWindow(*a):
    a = _pad(a, 3)
    if CLOSED[0] or rl.IsWindowReady():   # open again after a script's CloseWindow: the same window
        CLOSED[0] = False
        return ''
    rl.InitWindow(I(a[0]), I(a[1]), S(a[2]))
    return ''


def xt3d_InitHidden(*a):
    a = _pad(a, 3)
    if CLOSED[0] or rl.IsWindowReady():   # a second InitWindow would orphan every GPU resource
        CLOSED[0] = False
        return ''
    rl.SetConfigFlags(rl.FLAG_WINDOW_HIDDEN)
    rl.InitWindow(I(a[0]), I(a[1]), S(a[2]))
    return ''


# ---- cameras
def _cam3(a):
    return ((F(a[0]), F(a[1]), F(a[2])), (F(a[3]), F(a[4]), F(a[5])), (F(a[6]), F(a[7]), F(a[8])), F(a[9]), I(a[10]))


def xt3d_CameraCreate(*a):
    return str(T_Camera3D.new(_cam3(_pad(a, 11))))


def xt3d_CameraSet(*a):
    a = _pad(a, 12)
    h = I(a[0])
    if T_Camera3D.valid(h):
        p = T_Camera3D.get(h)
        p[0] = _cam3(a[1:])
    return ''


def xt3d_CameraGet(*a):
    c = T_Camera3D.get(I(_pad(a, 1)[0]))
    return ','.join([G9 % v for v in (c.position.x, c.position.y, c.position.z, c.target.x, c.target.y, c.target.z,
                                      c.up.x, c.up.y, c.up.z, c.fovy)] + ['%d' % c.projection])


def xt3d_CameraFree(*a):
    T_Camera3D.free(I(_pad(a, 1)[0]))
    return ''


def _cam2(a):
    return ((F(a[0]), F(a[1])), (F(a[2]), F(a[3])), F(a[4]), F(a[5]))


def xt3d_Camera2DCreate(*a):
    return str(T_Camera2D.new(_cam2(_pad(a, 6))))


def xt3d_Camera2DSet(*a):
    a = _pad(a, 7)
    h = I(a[0])
    if T_Camera2D.valid(h):
        T_Camera2D.get(h)[0] = _cam2(a[1:])
    return ''


def xt3d_Camera2DFree(*a):
    T_Camera2D.free(I(_pad(a, 1)[0]))
    return ''


# ---- struct fields
def xt3d_ImageInfo(*a):
    i = T_Image.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d,%d' % (i.width, i.height, i.mipmaps, i.format)


def xt3d_TextureInfo(*a):
    t = T_Texture.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d,%d,%d' % (t.id, t.width, t.height, t.mipmaps, t.format)


def xt3d_RenderTextureGetTexture(*a):
    return str(T_Texture.new(T_RenderTexture.get(I(_pad(a, 1)[0])).texture))


def xt3d_ModelInfo(*a):
    m = T_Model.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d' % (m.meshCount, m.materialCount, m.skeleton.boneCount)


def xt3d_ModelGetMesh(*a):
    a = _pad(a, 2)
    m = T_Model.get(I(a[0]))
    k = I(a[1])
    if k < 0 or k >= m.meshCount:
        return '0'
    return str(T_Mesh.new(m.meshes[k]))


def xt3d_ModelSetTransform(*a):
    a = _pad(a, 17)
    T_Model.get(I(a[0])).transform = MX(*[F(x) for x in a[1:17]])
    return ''


def xt3d_ModelGetTransform(*a):
    r = T_Model.get(I(_pad(a, 1)[0])).transform
    return ','.join(G9 % getattr(r, 'm%d' % i) for i in range(16))


def _model_material(model, material):
    m = T_Model.get(model)
    if material < 0 or material >= m.materialCount or m.materials == ffi.NULL:
        return None
    return m.materials + material


def xt3d_ModelSetMaterialTexture(*a):
    a = _pad(a, 4)
    mat = _model_material(I(a[0]), I(a[1]))
    if mat is not None and mat.maps != ffi.NULL:
        rl.SetMaterialTexture(mat, I(a[2]), T_Texture.get(I(a[3]))[0])
    return ''


def _map_color(mat, a):
    k = I(a[0])
    if mat is not None and mat.maps != ffi.NULL and 0 <= k <= rl.MATERIAL_MAP_BRDF:
        mat.maps[k].color = (C(a[1]), C(a[2]), C(a[3]), C(a[4]))


def xt3d_ModelSetMaterialColor(*a):
    a = _pad(a, 7)
    _map_color(_model_material(I(a[0]), I(a[1])), a[2:])
    return ''


def xt3d_ModelSetMaterialShader(*a):
    a = _pad(a, 3)
    mat = _model_material(I(a[0]), I(a[1]))
    if mat is not None:
        mat.shader = T_Shader.get(I(a[2]))[0]
    return ''


def xt3d_MaterialSetColor(*a):
    a = _pad(a, 6)
    _map_color(T_Material.get(I(a[0])), a[1:])
    return ''


def xt3d_MaterialSetShader(*a):
    a = _pad(a, 2)
    T_Material.get(I(a[0])).shader = T_Shader.get(I(a[1]))[0]
    return ''


# ---- animation sets: handles of one set are consecutive
ANIMSETS = {}                       # first handle -> (the raylib array, count)
MAX_ANIMSETS = 256


def xt3d_LoadModelAnimations(*a):
    n = ffi.new('int *')
    anims = rl.LoadModelAnimations(P(_pad(a, 1)[0]), n)
    count = n[0]
    if anims == ffi.NULL or count <= 0:
        return '0,0'
    if len(ANIMSETS) >= MAX_ANIMSETS:
        rl.UnloadModelAnimations(anims, count)
        return '0,0'
    t = T_ModelAnimation
    first = 1
    while any(t.valid(first + k) for k in range(count)):
        first += 1
    while len(t.slots) < first + count:
        t.slots.append(None)
    for k in range(count):
        # the table points into raylib's array (the shim copies the structs; the arrays inside are shared)
        t.slots[first + k] = anims + k
    ANIMSETS[first] = (anims, count)
    return '%d,%d' % (first, count)


def xt3d_UnloadModelAnimations(*a):
    first = I(_pad(a, 1)[0])
    s = ANIMSETS.pop(first, None)
    if s is not None:
        for k in range(s[1]):
            T_ModelAnimation.free(first + k)
        rl.UnloadModelAnimations(s[0], s[1])
    return ''


def xt3d_ModelAnimationInfo(*a):
    m = T_ModelAnimation.get(I(_pad(a, 1)[0]))
    name = ffi.string(m.name, 32).decode('latin-1')
    return '%s,%d,%d' % (name, m.boneCount, m.keyframeCount)


# ---- shader uniforms
def xt3d_SetShaderValueFloats(*a):
    a = _pad(a, 7)
    if not ready():
        return ''
    v = ffi.new('float[4]', [F(x) for x in a[3:7]])
    count = min(max(I(a[2]), 1), 4)
    rl.SetShaderValue(T_Shader.get(I(a[0]))[0], I(a[1]), v, rl.SHADER_UNIFORM_FLOAT + count - 1)
    return ''


def xt3d_SetShaderValueInt(*a):
    a = _pad(a, 3)
    if not ready():
        return ''
    v = ffi.new('int *', I(a[2]))
    rl.SetShaderValue(T_Shader.get(I(a[0]))[0], I(a[1]), v, rl.SHADER_UNIFORM_INT)
    return ''


def xt3d_SetShaderValueV(*a):
    """a uniform array from a number list; uniformType = raylib's ShaderUniformDataType (0..12)"""
    a = _pad(a, 4)
    if not ready():
        return ''
    kind = I(a[2])
    if kind < 0 or kind > 12:
        return ''
    comps = 1 if kind == 12 else kind % 4 + 1
    from ..values import to_text
    f = _floats(to_text(a[3]))
    count = len(f) // comps
    if count > 0:
        f = f[:count * comps]
        v = ffi.new('float[]', f) if kind <= 3 else ffi.new('int[]', [int(x) for x in f])
        rl.SetShaderValueV(T_Shader.get(I(a[0]))[0], I(a[1]), v, kind, count)
    return ''


def xt3d_ShaderSetLocation(*a):
    """shader.locs[locIndex] = location; the default shader (shared by all drawing) is left alone"""
    a = _pad(a, 3)
    if not ready():
        return ''
    s = T_Shader.get(I(a[0]))
    k = I(a[1])
    if s.locs == ffi.NULL or k < 0 or k >= 32:
        return ''
    if s.locs == rl.rlGetShaderLocsDefault():
        return ''
    s.locs[k] = I(a[2])
    return ''


# ---- rlgl immediate mode: the two calls LCB cannot pass as raylib has them
def xt3d_rlMultMatrixf(*a):
    """16 numbers m0..m15 in raylib's field order (rlgl reads matf[k] as mk)"""
    a = _pad(a, 16)
    if not ready():
        return ''
    rl.rlMultMatrixf(ffi.new('float[16]', [F(x) for x in a[:16]]))
    return ''


def xt3d_rlVertexList(*a):
    """rlVertex2f / rlVertex3f for every 2 / 3 numbers of a list (between rlBegin and rlEnd)"""
    a = _pad(a, 2)
    if not ready():
        return ''
    dims = I(a[0])
    if dims not in (2, 3):
        return ''
    from ..values import to_text
    f = _floats(to_text(a[1]))
    if dims == 2:
        for i in range(len(f) // 2):
            rl.rlVertex2f(f[2 * i], f[2 * i + 1])
    else:
        for i in range(len(f) // 3):
            rl.rlVertex3f(f[3 * i], f[3 * i + 1], f[3 * i + 2])
    return ''


def xt3d_rlTexturedVertexList(*a):
    """rlTexCoord2f + rlVertex3f for every 5 numbers u,v,x,y,z of a list (between rlBegin and rlEnd)"""
    a = _pad(a, 1)
    if not ready():
        return ''
    from ..values import to_text
    f = _floats(to_text(a[0]))
    for i in range(len(f) // 5):
        rl.rlTexCoord2f(f[5 * i], f[5 * i + 1])
        rl.rlVertex3f(f[5 * i + 2], f[5 * i + 3], f[5 * i + 4])
    return ''


# ---- rlgl round 3 (x1-16, 30 Nov late night): framebuffers, texture slots, vertex buffers; the calls that take a data
# pointer, and the GL ids inside raylib's structs (twins of xt3d_shim.c)
def xt3d_rlLoadTexture(*a):
    """an empty GPU texture (no data); returns its GL id"""
    a = _pad(a, 4)
    if not ready():
        return '0'
    return str(rl.rlLoadTexture(ffi.NULL, I(a[0]), I(a[1]), I(a[2]), I(a[3])))


def xt3d_rlLoadTextureCubemap(*a):
    """an empty cubemap (6 faces of size x size); returns its GL id"""
    a = _pad(a, 3)
    if not ready():
        return '0'
    return str(rl.rlLoadTextureCubemap(ffi.NULL, I(a[0]), I(a[1]), I(a[2])))


def xt3d_rlSetUniform(*a):
    """locIndex, numbers, uniformType: a uniform of the enabled shader (count = numbers / components)"""
    a = _pad(a, 3)
    if not ready():
        return ''
    kind = I(a[2])
    if kind < 0 or kind > 12:
        return ''
    comps = 1 if kind == 12 else kind % 4 + 1
    from ..values import to_text
    f = _floats(to_text(a[1]))
    count = len(f) // comps
    if count > 0:
        f = f[:count * comps]
        v = ffi.new('float[]', f) if kind <= 3 else ffi.new('int[]', [int(x) for x in f])
        rl.rlSetUniform(I(a[0]), v, kind, count)
    return ''


def xt3d_rlLoadVertexBuffer(*a):
    """a vertex buffer of floats from a number list; returns its GL id"""
    a = _pad(a, 2)
    if not ready():
        return '0'
    from ..values import to_text
    f = _floats(to_text(a[0]))
    if not f:
        return '0'
    return str(rl.rlLoadVertexBuffer(ffi.new('float[]', f), len(f) * 4, B(a[1])))


def xt3d_ShaderGetId(*a):
    return str(T_Shader.get(I(_pad(a, 1)[0])).id)


def xt3d_RenderTextureFromIds(*a):
    """fboId, colorId, depthId, width, height -> a render texture handle (UnloadRenderTexture frees all three)"""
    a = _pad(a, 5)
    w, h = I(a[3]), I(a[4])
    t = ffi.new('RenderTexture2D *')
    t.id = I(a[0])
    t.texture.id, t.texture.width, t.texture.height, t.texture.mipmaps, t.texture.format = I(a[1]), w, h, 1, 7
    t.depth.id, t.depth.width, t.depth.height, t.depth.mipmaps, t.depth.format = I(a[2]), w, h, 1, 19
    return str(T_RenderTexture.new(t[0]))


def xt3d_RenderTextureGetDepth(*a):
    return str(T_Texture.new(T_RenderTexture.get(I(_pad(a, 1)[0])).depth))


def xt3d_TextureFromId(*a):
    """id, width, height, mipmaps, format -> a texture handle for that GL id (UnloadTexture on it deletes the GL texture)"""
    a = _pad(a, 5)
    t = ffi.new('Texture2D *')
    t.id, t.width, t.height, t.mipmaps, t.format = I(a[0]), I(a[1]), I(a[2]), I(a[3]), I(a[4])
    return str(T_Texture.new(t[0]))


def xt3d_MeshGetVaoId(*a):
    return str(T_Mesh.get(I(_pad(a, 1)[0])).vaoId)


def xt3d_MeshSetVboId(*a):
    """mesh.vboId[index] = id (0..6; 5 = texcoords2) so UnloadMesh frees that buffer"""
    a = _pad(a, 3)
    m = T_Mesh.get(I(a[0]))
    k = I(a[1])
    if m.vboId == ffi.NULL or k < 0 or k > 6:
        return ''
    m.vboId[k] = I(a[2])
    return ''


# ---- font fields
def xt3d_FontInfo(*a):
    f = T_Font.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d' % (f.baseSize, f.glyphCount, f.glyphPadding)


# ---- fonts with chosen characters (x1-16 round 4, 30 Nov late night; twins of xt3d_shim.c)
def _ints(text):
    f = _floats(text)
    return [int(x) for x in f]


def xt3d_LoadFontEx(*a):
    """fileName, fontSize, codepoints (number list; "" = the default 95 characters)"""
    a = _pad(a, 3)
    if not ready():
        return '0'
    from ..values import to_text
    cp = _ints(to_text(a[2]))
    arr = ffi.new('int[]', cp) if cp else ffi.NULL
    return str(T_Font.new(rl.LoadFontEx(P(a[0]), I(a[1]), arr, len(cp))))


def xt3d_LoadCodepoints(*a):
    """every codepoint of a UTF-8 text (bytes as LiveCode passes them) as a number list, cut at 8191 characters"""
    a = _pad(a, 1)
    n = ffi.new('int *')
    p = rl.LoadCodepoints(S(a[0]), n)
    out = ''
    for i in range(n[0]):
        item = ('%d' if i == 0 else ',%d') % p[i]
        if len(out) + len(item) >= 8192:
            break
        out += item
    rl.UnloadCodepoints(p)
    return out


def xt3d_LoadDroppedFiles(*a):
    """paths of the files dropped on the window since the last call, one a line ("" when none); clears the drop
    (x1-16 round 7, twin of xt3d_shim.c: stops at a whole line before 8192 bytes)"""
    if not ready() or not rl.IsFileDropped():
        return ''
    lst = rl.LoadDroppedFiles()
    out = ''
    for i in range(lst.count):
        path = ffi.string(lst.paths[i]).decode('utf-8', 'replace') if lst.paths[i] else ''
        item = path if i == 0 else '\n' + path
        if len((out + item).encode('utf-8')) >= 8192:
            break
        out += item
    rl.UnloadDroppedFiles(lst)
    return out


def xt3d_FontGlyph(*a):
    """font, index -> value,offsetX,offsetY,advanceX,recX,recY,recWidth,recHeight ("" outside the font)"""
    a = _pad(a, 2)
    f = T_Font.get(I(a[0]))
    k = I(a[1])
    if f.glyphs == ffi.NULL or f.recs == ffi.NULL or k < 0 or k >= f.glyphCount:
        return ''
    g, r = f.glyphs[k], f.recs[k]
    return '%d,%d,%d,%d,%s,%s,%s,%s' % (g.value, g.offsetX, g.offsetY, g.advanceX,
                                        numstr(r.x), numstr(r.y), numstr(r.width), numstr(r.height))


def xt3d_FontGetTexture(*a):
    return str(T_Texture.new(T_Font.get(I(_pad(a, 1)[0])).texture))


def xt3d_LoadFontAtlas(*a):
    """fileName, fontSize, codepoints, fontType, padding, packMethod: LoadFontData + GenImageFontAtlas"""
    a = _pad(a, 6)
    if not ready():
        return '0'
    from ..values import to_text
    size = ffi.new('int *')
    data = rl.LoadFileData(P(a[0]), size)
    if data == ffi.NULL:
        return '0'
    cp = _ints(to_text(a[2]))
    arr = ffi.new('int[]', cp) if cp else ffi.NULL
    fs = I(a[1])
    font = ffi.new('Font *')
    font.baseSize = fs
    count = ffi.new('int *', len(cp) if cp else 95)
    font.glyphs = rl.LoadFontData(data, size[0], fs, arr, len(cp), I(a[3]), count)
    font.glyphCount = count[0]
    rl.UnloadFileData(data)
    if font.glyphs == ffi.NULL:
        return '0'
    recs = ffi.new('Rectangle **')
    atlas = rl.GenImageFontAtlas(font.glyphs, recs, font.glyphCount, fs, I(a[4]), I(a[5]))
    font.recs = recs[0]
    font.texture = rl.LoadTextureFromImage(atlas)
    rl.UnloadImage(atlas)
    return str(T_Font.new(font[0]))


# ---- picking
def xt3d_GetRayCollisionModel(*a):
    a = _pad(a, 7)
    ray = ((F(a[0]), F(a[1]), F(a[2])), (F(a[3]), F(a[4]), F(a[5])))
    m = T_Model.get(I(a[6]))
    best = None
    for i in range(m.meshCount):
        c = rl.GetRayCollisionMesh(ray, m.meshes[i], m.transform)
        if c.hit and (best is None or c.distance < best.distance):
            best = c
    if best is None:
        return '0,0,0,0,0,0,0,0'
    return '%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g' % (best.hit, best.distance, best.point.x, best.point.y,
                                                      best.point.z, best.normal.x, best.normal.y, best.normal.z)


# ---- frames for LiveCode: imageData is 4 bytes a pixel (an unused byte, then r g b), rows from the top;
# alphaData one byte a pixel. Render textures come back from the GPU bottom row first.
FRAME = {'data': b'', 'alpha': b''}


def _grab(target):
    img = rl.LoadImageFromTexture(T_RenderTexture.get(target).texture)
    if img.data != ffi.NULL and img.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8:
        p = ffi.new('Image *', img)
        rl.ImageFormat(p, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        img = p[0]
    return img


def xt3d_RenderTextureExport(*a):
    a = _pad(a, 2)
    if not ready():
        return 'false'
    img = _grab(I(a[0]))
    if img.data == ffi.NULL:
        return 'false'
    p = ffi.new('Image *', img)
    rl.ImageFlipVertical(p)
    ok = rl.ExportImage(p[0], PW(a[1]))
    rl.UnloadImage(p[0])
    return 'true' if ok else 'false'


def _to_image_data(target):
    if not ready():
        FRAME['data'] = FRAME['alpha'] = b''
        return
    img = _grab(target)
    if img.data == ffi.NULL:
        FRAME['data'] = FRAME['alpha'] = b''
        return
    w, h = img.width, img.height
    src = bytes(ffi.buffer(img.data, w * h * 4))
    rl.UnloadImage(img)
    rows = [src[(h - 1 - y) * w * 4:(h - y) * w * 4] for y in range(h)]
    flat = b''.join(rows)
    out = bytearray(w * h * 4)
    out[1::4] = flat[0::4]
    out[2::4] = flat[1::4]
    out[3::4] = flat[2::4]
    FRAME['data'] = bytes(out)
    FRAME['alpha'] = flat[3::4]


def xt3d_RenderTextureToImageData(*a):
    _to_image_data(I(_pad(a, 1)[0]))
    return ''                       # a pointer in C: means nothing to a script


def xt3d_ImageDataSize(*a):
    return str(len(FRAME['data']))


def xt3d_AlphaDataSize(*a):
    return str(len(FRAME['data']) // 4)


def xt3d_RenderTextureToAlphaData(*a):
    if not FRAME['alpha']:
        _to_image_data(I(_pad(a, 1)[0]))
    return ''


def xt3d_RenderTextureImageData(*a):
    """the LCB handler: the frame's imageData (binary: one char a byte)"""
    _to_image_data(I(_pad(a, 1)[0]))
    return FRAME['data'].decode('latin-1')


def xt3d_RenderTextureAlphaData(*a):
    if not FRAME['alpha']:
        _to_image_data(I(_pad(a, 1)[0]))
    return FRAME['alpha'].decode('latin-1')


# ---- meshes from numbers: x,y,z per vertex; optional u,v per vertex; optional 0-based triangle indices.
# Numbers separated by anything (strtod skips what is not a number). Normals: smooth when indexed, flat
# otherwise. Indexed meshes at most 65535 vertices. 0 on bad input.
_FLOAT = re.compile(r'[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?')


def _floats(text):
    return [float(m.group()) for m in _FLOAT.finditer(text)]


def xt3d_MeshFromText(*a):
    a = _pad(a, 3)
    if not ready():
        return '0'
    from ..values import to_text
    vf, tf, xf = (_floats(to_text(x)) for x in a[:3])
    nv, nt, ni = len(vf) // 3, len(tf) // 2, len(xf)
    ok = nv >= 3 and (nt == 0 or nt == nv) and ni % 3 == 0 and (nv <= 65535 if ni > 0 else nv % 3 == 0)
    if ok and any(x < 0 or int(x) >= nv for x in xf):
        ok = False
    if not ok:
        return '0'
    vf32 = list(struct.unpack('%df' % (3 * nv), struct.pack('%df' % (3 * nv), *vf[:3 * nv])))   # floats, as C
    mesh = ffi.new('Mesh *')
    mesh.vertexCount = nv
    mesh.triangleCount = ni // 3 if ni else nv // 3
    mesh.vertices = ffi.cast('float *', rl.MemAlloc(4 * 3 * nv))
    mesh.normals = ffi.cast('float *', rl.MemAlloc(4 * 3 * nv))
    for i, v in enumerate(vf32):
        mesh.vertices[i] = v
    if nt:
        mesh.texcoords = ffi.cast('float *', rl.MemAlloc(4 * 2 * nv))
        for i in range(2 * nv):
            mesh.texcoords[i] = tf[i]
    idx = [int(x) & 0xFFFF for x in xf]
    if ni:
        mesh.indices = ffi.cast('unsigned short *', rl.MemAlloc(2 * ni))
        for i, x in enumerate(idx):
            mesh.indices[i] = x
    nrm = [0.0] * (3 * nv)
    for t in range(mesh.triangleCount):
        ia, ib, ic = (idx[t * 3], idx[t * 3 + 1], idx[t * 3 + 2]) if ni else (t * 3, t * 3 + 1, t * 3 + 2)
        pa, pb, pc = vf32[ia * 3:ia * 3 + 3], vf32[ib * 3:ib * 3 + 3], vf32[ic * 3:ic * 3 + 3]
        ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
        wx, wy, wz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
        nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
        for k in (ia, ib, ic):
            nrm[k * 3] += nx
            nrm[k * 3 + 1] += ny
            nrm[k * 3 + 2] += nz
    for i in range(nv):
        x, y, z = nrm[i * 3:i * 3 + 3]
        l2 = x * x + y * y + z * z
        if l2 > 0:
            inv = 1.0 / l2 ** 0.5
            mesh.normals[i * 3], mesh.normals[i * 3 + 1], mesh.normals[i * 3 + 2] = x * inv, y * inv, z * inv
        else:
            mesh.normals[i * 3], mesh.normals[i * 3 + 1], mesh.normals[i * 3 + 2] = x, 1.0, z
    rl.UploadMesh(mesh, False)
    return str(T_Mesh.new(mesh[0]))


def xt3d_MeshInfo(*a):
    m = T_Mesh.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d' % (m.vertexCount, m.triangleCount, 1 if m.indices != ffi.NULL else 0)


# ---- render state (rlgl): each change first draws what is waiting, so it applies only to what follows
def _gl(fn):
    def f(*a):
        if not ready():
            return ''
        rl.rlDrawRenderBatchActive()
        fn(_pad(a, 1)[0])
        return ''
    return f


xt3d_SetBackfaceCulling = _gl(lambda v: rl.rlEnableBackfaceCulling() if B(v) else rl.rlDisableBackfaceCulling())
xt3d_SetCullFace = _gl(lambda v: rl.rlSetCullFace(I(v)))
xt3d_SetWireMode = _gl(lambda v: rl.rlEnableWireMode() if B(v) else rl.rlDisableWireMode())
xt3d_SetDepthTest = _gl(lambda v: rl.rlEnableDepthTest() if B(v) else rl.rlDisableDepthTest())
xt3d_SetLineWidth = _gl(lambda v: rl.rlSetLineWidth(F(v)))


# ---- diagnostics: raylib's log, one callback for the file and the collector (as the shim, round 12)
LOG = {'file': None, 'cap': False, 'lines': [], 'dropped': 0, 'cb': None, 'libc': None}
_LOG_NAMES = ['ALL', 'TRACE', 'DEBUG', 'INFO', 'WARNING', 'ERROR', 'FATAL', 'NONE']


def _log_format(text, args):
    """raylib's printf-style text with its C va_list, formatted by the C library (raw text without one)"""
    if LOG['libc'] is None:
        LOG['libc'] = False
        try:
            import cffi
            f2 = cffi.FFI()
            f2.cdef('int vsnprintf(char *s, size_t n, const char *fmt, void *ap);')
            lib = f2.dlopen('ucrtbase' if os.name == 'nt' else None)
            lib.vsnprintf                      # noqa: B018  (a C library without it: raw text, not an error)
            LOG['libc'] = (f2, lib)
        except Exception:                      # noqa: BLE001  (no C library: raw text)
            pass
    raw = ffi.string(text).decode('utf-8', 'replace') if text != ffi.NULL else ''
    if not LOG['libc']:
        return raw
    f2, lib = LOG['libc']
    buf = f2.new('char[256]')
    lib.vsnprintf(buf, 256, f2.cast('char *', int(ffi.cast('uintptr_t', text))),
                  f2.cast('void *', int(ffi.cast('uintptr_t', args))))
    return f2.string(buf).decode('utf-8', 'replace')


def _log_line(level, text, args):
    line = _log_format(text, args)
    if LOG['cap']:
        if len(LOG['lines']) == 200:
            del LOG['lines'][0]
            LOG['dropped'] += 1
        LOG['lines'].append('%d\t%s' % (level, line.replace('\n', ' ').replace('\r', ' ')[:250]))
    if LOG['file']:
        LOG['file'].write('%s: %s\n' % (_LOG_NAMES[level] if 0 <= level <= 7 else '?', line))
        LOG['file'].flush()


def _log_install():
    if LOG['file'] or LOG['cap']:
        if LOG['cb'] is None:
            LOG['cb'] = ffi.callback('void(int, char *, void *)', _log_line)
        rl.SetTraceLogCallback(LOG['cb'])
    else:
        rl.SetTraceLogCallback(ffi.NULL)


def xt3d_SetTraceLogFile(*a):
    from ..values import to_text
    name = to_text(_pad(a, 1)[0])
    if LOG['file']:
        LOG['file'].close()
        LOG['file'] = None
    if not name:
        _log_install()
        return 'true'
    try:
        from . import PATHS                # his window: C:/xt3d/raylib_log.txt itself; checks: the sandbox (x1-04)
        if PATHS['write'] is not None:
            name = PATHS['write'](name)
            os.makedirs(os.path.dirname(name) or '.', exist_ok=True)
        LOG['file'] = open(name, 'w')
    except OSError:
        _log_install()
        return 'false'
    _log_install()
    return 'true'


def xt3d_TraceLogCapture(*a):
    LOG['cap'] = B(_pad(a, 1)[0])
    if not LOG['cap']:
        LOG['lines'], LOG['dropped'] = [], 0
    _log_install()
    return ''


def xt3d_TraceLogLines(*a):
    out = []
    if LOG['dropped']:
        out.append('-1\t%d lines dropped' % LOG['dropped'])
        LOG['dropped'] = 0
    n, size = 0, sum(len(x) + 1 for x in out)
    for line in LOG['lines']:
        if size + len(line) + 2 > 8192:
            break
        out.append(line)
        size += len(line) + 1
        n += 1
    del LOG['lines'][:n]
    return '\n'.join(out)


# ---- pixels in and out (round 5 of x1-16). Bytes are a binary string in a script (one char a byte, as
# LiveCode's Data reaches a script); the C side takes them as pointer + length, copies or uploads at once.
BYTES = {'len': 0}


def _bytes(x):
    from ..values import to_text
    return to_text(x).encode('latin-1', 'replace')


def xt3d_BytesLength(*a):
    return str(BYTES['len'])


def xt3d_LoadImageColors(*a):
    """image -> r,g,b,a bytes, 4 a pixel, top row first (the LCB handler's Data)"""
    im = T_Image.get(I(_pad(a, 1)[0]))
    BYTES['len'] = 0
    if im.data == ffi.NULL or im.width <= 0 or im.height <= 0:
        return ''
    c = rl.LoadImageColors(im[0])
    if c == ffi.NULL:
        return ''
    n = im.width * im.height * 4
    out = bytes(ffi.buffer(c, n))
    rl.UnloadImageColors(c)
    BYTES['len'] = n
    return out.decode('latin-1')


def xt3d_ImageFromBytes(*a):
    """width, height, format, bytes -> a new image (0 when too few bytes)"""
    a = _pad(a, 4)
    w, h, fmt = I(a[0]), I(a[1]), I(a[2])
    if w <= 0 or h <= 0:
        return '0'
    size = rl.GetPixelDataSize(w, h, fmt)
    data = _bytes(a[3])
    if size <= 0 or len(data) < size:
        return '0'
    p = rl.MemAlloc(size)
    if p == ffi.NULL:
        return '0'
    ffi.memmove(p, data[:size], size)
    return str(T_Image.new({'data': p, 'width': w, 'height': h, 'mipmaps': 1, 'format': fmt}))


def xt3d_UpdateTexture(*a):
    a = _pad(a, 2)
    if not ready():
        return ''
    t = T_Texture.get(I(a[0]))
    if not t.id:
        return ''
    size = rl.GetPixelDataSize(t.width, t.height, t.format)
    data = _bytes(a[1])
    if size <= 0 or len(data) < size:
        return ''
    rl.UpdateTexture(t[0], ffi.from_buffer(data))
    return ''


def _inside(t, x, y, w, h):
    return w > 0 and h > 0 and x >= 0 and y >= 0 and x + w <= t.width and y + h <= t.height


def xt3d_UpdateTextureRec(*a):
    a = _pad(a, 6)
    if not ready():
        return ''
    t = T_Texture.get(I(a[0]))
    x, y, w, h = I(a[1]), I(a[2]), I(a[3]), I(a[4])
    if not t.id or not _inside(t, x, y, w, h):
        return ''
    size = rl.GetPixelDataSize(w, h, t.format)
    data = _bytes(a[5])
    if size <= 0 or len(data) < size:
        return ''
    rl.UpdateTextureRec(t[0], (x, y, w, h), ffi.from_buffer(data))
    return ''


# LoadImageAnim images: the script's handle is a one-frame image (a copy of the first frame); every frame stays here,
# kept while that handle lives (the C keys on the handle's serial number; here the table's struct pointer object
# plays that part: a reused slot holds a new one). Stale entries are freed at the next LoadImageAnim / update.
ANIMS = {}   # handle -> (struct pointer object, frames Image, count)


def _anim_sweep():
    for h in list(ANIMS):
        p, frames, n = ANIMS[h]
        if not T_Image.valid(h) or T_Image.get(h) is not p:
            rl.UnloadImage(frames)
            del ANIMS[h]


def xt3d_LoadImageAnim(*a):
    n = ffi.new('int *')
    img = rl.LoadImageAnim(P(_pad(a, 1)[0]), n)
    if img.data == ffi.NULL:
        return '0,0'
    frames = max(1, n[0])
    size = rl.GetPixelDataSize(img.width, img.height, img.format)
    first = rl.MemAlloc(size) if size > 0 else ffi.NULL
    if first == ffi.NULL:
        rl.UnloadImage(img)
        return '0,0'
    ffi.memmove(first, img.data, size)
    h = T_Image.new({'data': first, 'width': img.width, 'height': img.height, 'mipmaps': 1, 'format': img.format})
    _anim_sweep()
    if len(ANIMS) >= 64:                  # the oldest gives its frames up (it stays a one-frame image)
        old = next(iter(ANIMS))
        rl.UnloadImage(ANIMS.pop(old)[1])
    ANIMS[h] = (T_Image.get(h), img, frames)
    return '%d,%d' % (h, frames)


def _upload(t, x, y, w, h, fmt, src):
    """src: a cdata pointer to an image's pixels in format fmt"""
    if fmt == t.format:
        rl.UpdateTextureRec(t[0], (x, y, w, h), src)
        return
    size = rl.GetPixelDataSize(w, h, fmt)
    p = rl.MemAlloc(size)
    if p == ffi.NULL:
        return
    ffi.memmove(p, src, size)
    tmp = ffi.new('Image *', {'data': p, 'width': w, 'height': h, 'mipmaps': 1, 'format': fmt})
    rl.ImageFormat(tmp, t.format)
    if tmp.format == t.format and tmp.data != ffi.NULL:
        rl.UpdateTextureRec(t[0], (x, y, w, h), tmp.data)
    rl.UnloadImage(tmp[0])


def xt3d_UpdateTextureFromImage(*a):
    a = _pad(a, 3)
    if not ready():
        return ''
    t, h = T_Texture.get(I(a[0])), I(a[1])
    frame = I(a[2])
    if not t.id:
        return ''
    _anim_sweep()
    if h in ANIMS:
        im, count = ANIMS[h][1], ANIMS[h][2]
    else:
        im, count = T_Image.get(h)[0], 1
    if im.data == ffi.NULL or im.width != t.width or im.height != t.height:
        return ''
    if frame < 0 or frame >= count:
        return ''
    size = rl.GetPixelDataSize(im.width, im.height, im.format)
    if size <= 0:
        return ''
    _upload(t, 0, 0, im.width, im.height, im.format, ffi.cast('unsigned char *', im.data) + frame * size)
    return ''


def xt3d_UpdateTextureRecFromImage(*a):
    a = _pad(a, 4)
    if not ready():
        return ''
    t, x, y = T_Texture.get(I(a[0])), I(a[1]), I(a[2])
    im = T_Image.get(I(a[3]))
    if not t.id or im.data == ffi.NULL or not _inside(t, x, y, im.width, im.height):
        return ''
    if rl.GetPixelDataSize(im.width, im.height, im.format) <= 0:
        return ''
    _upload(t, x, y, im.width, im.height, im.format, ffi.cast('unsigned char *', im.data))
    return ''


def xt3d_ImageKernelConvolution(*a):
    a = _pad(a, 2)
    im = T_Image.get(I(a[0]))
    if im.data == ffi.NULL:
        return ''
    from ..values import to_text
    k = _floats(to_text(a[1]))
    if k:
        rl.ImageKernelConvolution(im, ffi.new('float[]', k), len(k))
    return ''


def xt3d_ResultLength(*a):
    return '0'              # no result buffer here: text results come back whole


def xt3d_ResultByte(*a):
    return '0'


def xt3d_HandleCount(*a):
    from ..values import to_text
    t = TABLES.get(to_text(_pad(a, 1)[0]))
    return '-1' if t is None else str(t.count())


# ---- mesh arrays (round 6 of x1-16, 1 Dec). Read: a number list (ASCII, comma-joined; the C side returns it
# through the bytes path, as text a script reads). Build: arrays exactly as given, nothing worked out, uploaded.
_MESH_ARRAYS = {   # name: (field, numbers a vertex (0 = indices), kind)
    'vertices': ('vertices', 3, 'f'), 'texcoords': ('texcoords', 2, 'f'), 'texcoords2': ('texcoords2', 2, 'f'),
    'normals': ('normals', 3, 'f'), 'tangents': ('tangents', 4, 'f'), 'colors': ('colors', 4, 'b'),
    'indices': ('indices', 0, 'i')}


def xt3d_MeshGetArray(*a):
    """mesh, which -> one array as a number list ("" when the mesh has none)"""
    from ..values import to_text
    a = _pad(a, 2)
    m = T_Mesh.get(I(a[0]))
    BYTES['len'] = 0
    spec = _MESH_ARRAYS.get(to_text(a[1]))
    if spec is None:
        return ''
    field, per, kind = spec
    ptr = getattr(m, field)
    count = m.triangleCount * 3 if per == 0 else m.vertexCount * per
    if ptr == ffi.NULL or count <= 0:
        return ''
    vals = ffi.unpack(ptr, count)
    if kind == 'f':
        out = ','.join('%.9g' % v for v in vals)
    else:
        out = ','.join(str(int(v)) for v in vals)
    BYTES['len'] = len(out)
    return out


def xt3d_MeshFromArrays(*a):
    """vertices, texcoords, normals, colors, indices (number lists; all but vertices may be "") -> a mesh, 0 if bad"""
    a = _pad(a, 5)
    if not ready():
        return '0'
    from ..values import to_text
    vf, tf, nf, cf, xf = (_floats(to_text(x)) for x in a[:5])
    nv = len(vf) // 3
    ok = (nv >= 1 and len(vf) % 3 == 0 and len(tf) in (0, nv * 2) and len(nf) in (0, nv * 3)
          and len(cf) in (0, nv * 4) and len(xf) % 3 == 0 and (not xf or nv <= 65535))
    if ok and any(x < 0 or int(x) >= nv for x in xf):
        ok = False
    if not ok:
        return '0'
    mesh = ffi.new('Mesh *')
    mesh.vertexCount = nv
    mesh.triangleCount = len(xf) // 3 if xf else nv // 3

    def floats(vals):
        p = ffi.cast('float *', rl.MemAlloc(4 * len(vals)))
        ffi.memmove(p, struct.pack('%df' % len(vals), *vals), 4 * len(vals))
        return p
    mesh.vertices = floats(vf)
    if tf:
        mesh.texcoords = floats(tf)
    if nf:
        mesh.normals = floats(nf)
    if cf:
        p = ffi.cast('unsigned char *', rl.MemAlloc(len(cf)))
        ffi.memmove(p, bytes(0 if c <= 0 else 255 if c >= 255 else int(c) for c in cf), len(cf))
        mesh.colors = p
    if xf:
        p = ffi.cast('unsigned short *', rl.MemAlloc(2 * len(xf)))
        ffi.memmove(p, struct.pack('%dH' % len(xf), *(int(x) for x in xf)), 2 * len(xf))
        mesh.indices = p
    rl.UploadMesh(mesh, False)
    return str(T_Mesh.new(mesh[0]))

def xt3d_GetRayCollisionMeshTriangle(*a):
    """ray (6), mesh, transform m0..m15 -> hit,distance,px,py,pz,nx,ny,nz,triangle (0-based, -1 for none)"""
    a = _pad(a, 23)
    ray = ((F(a[0]), F(a[1]), F(a[2])), (F(a[3]), F(a[4]), F(a[5])))
    m = T_Mesh.get(I(a[6]))
    t = [F(x) for x in a[7:23]]
    best, tri = None, -1
    if m.vertices != ffi.NULL and m.vertexCount > 0:
        vs = ffi.unpack(m.vertices, m.vertexCount * 3)
        ix = ffi.unpack(m.indices, m.triangleCount * 3) if m.indices != ffi.NULL else None

        def tr(k):   # raymath's Vector3Transform
            x, y, z = vs[k * 3], vs[k * 3 + 1], vs[k * 3 + 2]
            return (t[0] * x + t[4] * y + t[8] * z + t[12], t[1] * x + t[5] * y + t[9] * z + t[13],
                    t[2] * x + t[6] * y + t[10] * z + t[14])
        for i in range(m.triangleCount):
            ka, kb, kc = (ix[i * 3], ix[i * 3 + 1], ix[i * 3 + 2]) if ix else (i * 3, i * 3 + 1, i * 3 + 2)
            if max(ka, kb, kc) >= m.vertexCount:
                continue
            h = rl.GetRayCollisionTriangle(ray, tr(ka), tr(kb), tr(kc))
            if h.hit and (best is None or best.distance > h.distance):
                best, tri = h, i
    if best is None:
        return '0,0,0,0,0,0,0,0,-1'
    return '%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d' % (best.hit, best.distance, best.point.x, best.point.y,
                                                         best.point.z, best.normal.x, best.normal.y, best.normal.z, tri)



# ---- round 8 of x1-16 (1 Dec): splines and strips from point lists, hashes and Base64, music looping,
# instanced drawing, material map values. Twins of the round-8 section of xt3d_shim.c.
def _points(x):
    from ..values import to_text
    f = _floats(to_text(x))
    n = len(f) // 2
    p = ffi.new('Vector2[]', max(n, 1))
    for i in range(n):
        p[i].x, p[i].y = f[2 * i], f[2 * i + 1]
    return p, n


def _spline(fn, least):
    def call(*a):
        a = _pad(a, 6)
        if not ready():
            return ''
        p, n = _points(a[0])
        if n >= least:
            fn(p, n, F(a[1]), (C(a[2]), C(a[3]), C(a[4]), C(a[5])))
        return ''
    return call


def _strip(fn, least):
    def call(*a):
        a = _pad(a, 5)
        if not ready():
            return ''
        p, n = _points(a[0])
        if n >= least:
            fn(p, n, (C(a[1]), C(a[2]), C(a[3]), C(a[4])))
        return ''
    return call


xt3d_DrawSplineLinear = _spline(rl.DrawSplineLinear, 2)
xt3d_DrawSplineBasis = _spline(rl.DrawSplineBasis, 4)
xt3d_DrawSplineCatmullRom = _spline(rl.DrawSplineCatmullRom, 4)
xt3d_DrawSplineBezierQuadratic = _spline(rl.DrawSplineBezierQuadratic, 3)
xt3d_DrawSplineBezierCubic = _spline(rl.DrawSplineBezierCubic, 4)
xt3d_DrawLineStrip = _strip(rl.DrawLineStrip, 2)
xt3d_DrawTriangleFan = _strip(rl.DrawTriangleFan, 3)
xt3d_DrawTriangleStrip = _strip(rl.DrawTriangleStrip, 3)


def _data(x):
    b = _bytes(x)
    return ffi.new('unsigned char[]', b or b'\0'), len(b)


def xt3d_ComputeCRC32(*a):
    p, n = _data(_pad(a, 1)[0])
    return str(rl.ComputeCRC32(p, n) & 0xFFFFFFFF)


def _hash_hex(fn, words, a):
    p, n = _data(_pad(a, 1)[0])
    w = fn(p, n)
    return '' if w == ffi.NULL else ''.join('%08X' % (w[i] & 0xFFFFFFFF) for i in range(words))


def xt3d_ComputeMD5(*a):
    return _hash_hex(rl.ComputeMD5, 4, a)


def xt3d_ComputeSHA1(*a):
    return _hash_hex(rl.ComputeSHA1, 5, a)


def xt3d_ComputeSHA256(*a):
    return _hash_hex(rl.ComputeSHA256, 8, a)


def xt3d_EncodeDataBase64(*a):
    """bytes -> Base64 text ("" past the shim's 8192-byte result)"""
    p, n = _data(_pad(a, 1)[0])
    size = ffi.new('int *')
    t = rl.EncodeDataBase64(p, n, size)
    if t == ffi.NULL:
        return ''
    out = ffi.string(t).decode('latin-1')
    rl.MemFree(t)
    return out if 0 < size[0] < 8192 else ''


def xt3d_DecodeDataBase64(*a):
    """Base64 text -> its bytes (as text, one char a byte)"""
    size = ffi.new('int *')
    BYTES['len'] = 0
    d = rl.DecodeDataBase64(S(_pad(a, 1)[0]), size)
    if d == ffi.NULL:
        return ''
    out = bytes(ffi.buffer(d, size[0])) if size[0] > 0 else b''
    rl.MemFree(d)
    BYTES['len'] = len(out)
    return out.decode('latin-1')


def xt3d_MusicSetLooping(*a):
    a = _pad(a, 2)
    m = T_Music.get(I(a[0]))
    if m.ctxData != ffi.NULL or m.stream.buffer != ffi.NULL:
        m.looping = B(a[1])
    return ''


def xt3d_MusicIsLooping(*a):
    return 'true' if T_Music.get(I(_pad(a, 1)[0])).looping else 'false'


def _map_value(mat, k, v):
    if mat is not None and mat.maps != ffi.NULL and 0 <= k <= rl.MATERIAL_MAP_BRDF:
        mat.maps[k].value = v


def xt3d_ModelSetMaterialValue(*a):
    a = _pad(a, 4)
    _map_value(_model_material(I(a[0]), I(a[1])), I(a[2]), F(a[3]))
    return ''


def xt3d_MaterialSetValue(*a):
    a = _pad(a, 3)
    _map_value(T_Material.get(I(a[0])), I(a[1]), F(a[2]))
    return ''


# transform sets for DrawMeshInstanced: handles 1..256 (the shim's own small table), 0 on bad input
_TRANSFORMS = {}
_MAX_TRANSFORMS = 256
_MFIELDS = ['m%d' % i for i in range(16)]


def xt3d_LoadTransforms(*a):
    from ..values import to_text
    f = _floats(to_text(_pad(a, 1)[0]))
    count = len(f) // 16
    h = next((k for k in range(1, _MAX_TRANSFORMS + 1) if k not in _TRANSFORMS), 0)
    if count <= 0 or not h:
        return '0'
    m = ffi.new('Matrix[]', count)
    for i in range(count):
        for j, name in enumerate(_MFIELDS):
            setattr(m[i], name, f[i * 16 + j])
    _TRANSFORMS[h] = (m, count)
    return str(h)


def xt3d_TransformsCount(*a):
    t = _TRANSFORMS.get(I(_pad(a, 1)[0]))
    return str(t[1] if t else 0)


def xt3d_UnloadTransforms(*a):
    _TRANSFORMS.pop(I(_pad(a, 1)[0]), None)
    return ''


def xt3d_DrawMeshInstanced(*a):
    a = _pad(a, 4)
    if not ready():
        return ''
    t = _TRANSFORMS.get(I(a[2]))
    if t is None:
        return ''
    mesh, mat = T_Mesh.get(I(a[0])), T_Material.get(I(a[1]))
    if (mesh.vaoId == 0 and mesh.vboId == ffi.NULL) or mat.maps == ffi.NULL:
        return ''
    n, k = t[1], I(a[3])
    if 0 < k < n:
        n = k
    rl.DrawMeshInstanced(mesh[0], mat[0], t[0], n)
    return ''




# ---- skeleton poses (round 9 of x1-16, 1 Dec). A pose is 10 numbers: translation x,y,z, rotation x,y,z,w,
# scale x,y,z. Lists of every bone go through the bytes path in C (BYTES['len'] set here the same way).
def _pose(t):
    return ','.join(G9 % v for v in (t.translation.x, t.translation.y, t.translation.z, t.rotation.x, t.rotation.y,
                                       t.rotation.z, t.rotation.w, t.scale.x, t.scale.y, t.scale.z))


def _anim_frame(anim, frame):
    """the frame's pose array (frame clamped), or None"""
    a = T_ModelAnimation.get(anim)
    if a.keyframePoses == ffi.NULL or a.keyframeCount <= 0 or a.boneCount == 0:
        return None, a
    frame = max(0, min(frame, a.keyframeCount - 1))
    return a.keyframePoses[frame], a


def xt3d_ModelBones(*a):
    """model -> a line a bone: name,parent"""
    m = T_Model.get(I(_pad(a, 1)[0]))
    BYTES['len'] = 0
    sk = m.skeleton
    if sk.bones == ffi.NULL or sk.boneCount == 0:
        return ''
    out = '\n'.join('%s,%d' % (ffi.string(sk.bones[i].name, 32).decode('latin-1'), sk.bones[i].parent)
                    for i in range(sk.boneCount))
    BYTES['len'] = len(out)
    return out


def xt3d_ModelBindPose(*a):
    a = _pad(a, 2)
    m = T_Model.get(I(a[0]))
    b = I(a[1])
    if m.skeleton.bindPose == ffi.NULL or b < 0 or b >= m.skeleton.boneCount:
        return ''
    return _pose(m.skeleton.bindPose[b])


def xt3d_ModelAnimationPose(*a):
    a = _pad(a, 3)
    p, an = _anim_frame(I(a[0]), I(a[1]))
    b = I(a[2])
    if p is None or b < 0 or b >= an.boneCount:
        return ''
    return _pose(p[b])


def xt3d_ModelAnimationPoses(*a):
    a = _pad(a, 2)
    p, an = _anim_frame(I(a[0]), I(a[1]))
    BYTES['len'] = 0
    if p is None:
        return ''
    out = '\n'.join(_pose(p[i]) for i in range(an.boneCount))
    BYTES['len'] = len(out)
    return out


def xt3d_ModelGetMaterial(*a):
    a = _pad(a, 2)
    mat = _model_material(I(a[0]), I(a[1]))
    if mat is None:
        return '0'
    return str(T_Material.new(mat[0]))


def xt3d_ModelSetBoneMatrix(*a):
    a = _pad(a, 18)
    m = T_Model.get(I(a[0]))
    b = I(a[1])
    if m.boneMatrices == ffi.NULL or b < 0 or b >= m.skeleton.boneCount:
        return ''
    m.boneMatrices[b] = MX(*[F(x) for x in a[2:18]])
    return ''


# ---- automation events (round 10 of x1-16, 1 Dec). raylib keeps a POINTER to the list it records into, so each
# list is kept in its own cdata here (never moved, kept alive). Handles 1..16 as the shim's table.
_AELISTS = {}
_AE = {'current': 0}
_MAX_AELISTS = 16


def xt3d_LoadAutomationEventList(*a):
    from ..values import to_text
    h = next((i for i in range(1, _MAX_AELISTS + 1) if i not in _AELISTS), 0)
    if not h:
        return '0'
    f = to_text(_pad(a, 1)[0])
    lst = rl.LoadAutomationEventList(f.encode() if f else ffi.NULL)
    if lst.events == ffi.NULL:
        return '0'
    p = ffi.new('AutomationEventList *', lst)
    if p.count > p.capacity:
        p.count = p.capacity
    _AELISTS[h] = p
    return str(h)


def _ae_none():
    rl.StopAutomationEventRecording()
    rl.SetAutomationEventList(ffi.NULL)
    _AE['current'] = 0


def xt3d_UnloadAutomationEventList(*a):
    h = I(_pad(a, 1)[0])
    p = _AELISTS.pop(h, None)
    if p is None:
        return ''
    if _AE['current'] == h:
        _ae_none()
    rl.UnloadAutomationEventList(p[0])
    return ''


def xt3d_ExportAutomationEventList(*a):
    a = _pad(a, 2)
    p = _AELISTS.get(I(a[0]))
    if p is None:
        return 'false'
    return 'true' if rl.ExportAutomationEventList(p[0], P(a[1])) else 'false'


def xt3d_SetAutomationEventList(*a):
    h = I(_pad(a, 1)[0])
    p = _AELISTS.get(h)
    if p is None:
        _ae_none()
        return ''
    rl.SetAutomationEventList(p)
    _AE['current'] = h
    return ''


def xt3d_StartAutomationEventRecording(*a):
    if _AE['current'] in _AELISTS:
        rl.StartAutomationEventRecording()
    return ''


def xt3d_StopAutomationEventRecording(*a):
    rl.StopAutomationEventRecording()
    return ''


def xt3d_AutomationEventCount(*a):
    p = _AELISTS.get(I(_pad(a, 1)[0]))
    return str(p.count) if p is not None else '0'


def xt3d_AutomationEventInfo(*a):
    a = _pad(a, 2)
    p = _AELISTS.get(I(a[0]))
    k = I(a[1])
    if p is None or k < 0 or k >= p.count:
        return ''
    e = p.events[k]
    return '%d,%d,%d,%d,%d,%d' % (e.frame, e.type, e.params[0], e.params[1], e.params[2], e.params[3])


def _ae_safe(e):
    t, q = e.type, e.params
    if t in (1, 2, 3, 4):
        return 0 <= q[0] < 512
    if t in (5, 6):
        return 0 <= q[0] < 8
    if t in (9, 10):
        return 0 <= q[0] < 4
    if t in (11, 12):
        return 0 <= q[0] < 4 and 0 <= q[1] < 32
    if t == 13:
        return 0 <= q[0] < 4 and 0 <= q[1] < 8
    if t in (14, 15, 16):
        return 0 <= q[0] < 8
    if t == 21:
        return q[0] > 0 and q[1] > 0
    return t in (7, 8, 17, 18, 19, 20, 22, 23)


def xt3d_PlayAutomationEvent(*a):
    a = _pad(a, 2)
    if not ready():
        return ''
    p = _AELISTS.get(I(a[0]))
    k = I(a[1])
    if p is None or k < 0 or k >= p.count or not _ae_safe(p.events[k]):
        return ''
    rl.PlayAutomationEvent(p.events[k])
    return ''


# ---- audio streams and sound made in C (round 11 of x1-16, 2 Dec). Samples cross as bytes in the stream's or
# wave's own sample size (8 unsigned, 16 signed, 32 float). The sound makers run on raylib's sound thread: here
# they are cffi callbacks (Python, holding the GIL while they run), in the shim they are C.
from .tables import T_Wave, T_AudioStream   # noqa: E402


def _f32(v):
    return struct.unpack('f', struct.pack('f', v))[0]


def _sb(size):
    return {8: 1, 16: 2, 32: 4}.get(size, 0)


def _num_list(vals):
    out = ','.join(G9 % _f32(v) for v in vals)
    BYTES['len'] = len(out)
    return out


def xt3d_UpdateAudioStream(*a):
    a = _pad(a, 3)
    s = T_AudioStream.get(I(a[0]))
    sb, n = _sb(s.sampleSize), I(a[2])
    data = _bytes(a[1])
    if s.buffer == ffi.NULL or not sb or n <= 0 or len(data) < n * sb * s.channels:
        return ''
    rl.UpdateAudioStream(s[0], ffi.from_buffer(data), n)
    return ''


def xt3d_AudioStreamInfo(*a):
    s = T_AudioStream.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d' % (s.sampleRate, s.sampleSize, s.channels)


def xt3d_WaveInfo(*a):
    w = T_Wave.get(I(_pad(a, 1)[0]))
    return '%d,%d,%d,%d' % (w.frameCount, w.sampleRate, w.sampleSize, w.channels)


def xt3d_WaveData(*a):
    w = T_Wave.get(I(_pad(a, 1)[0]))
    n = w.frameCount * _sb(w.sampleSize) * w.channels
    BYTES['len'] = 0
    if w.data == ffi.NULL or n <= 0:
        return ''
    BYTES['len'] = n
    return bytes(ffi.buffer(w.data, n)).decode('latin-1')


def xt3d_WaveFromData(*a):
    a = _pad(a, 5)
    data = _bytes(a[0])
    frames, rate, size, ch = I(a[1]), I(a[2]), I(a[3]), I(a[4])
    sb = _sb(size)
    if not sb or frames <= 0 or rate <= 0 or ch < 1 or ch > 8:
        return '0'
    n = frames * sb * ch
    if len(data) < n:
        return '0'
    p = rl.MemAlloc(n)
    if p == ffi.NULL:
        return '0'
    ffi.memmove(p, data[:n], n)
    return str(T_Wave.new({'frameCount': frames, 'sampleRate': rate, 'sampleSize': size, 'channels': ch, 'data': p}))


def xt3d_SamplesToData(*a):
    from ..values import to_text
    a = _pad(a, 2)
    vals = _floats(to_text(a[0]))
    sb = _sb(I(a[1]))
    BYTES['len'] = 0
    if not vals or not sb:
        return ''
    out = bytearray()
    for v in vals:
        v = _f32(v)
        if v != v:
            v = 0.0
        if sb == 4:
            out += struct.pack('<f', v)
            continue
        v = max(-1.0, min(1.0, v))
        if sb == 1:
            out.append(int(round(_f32(v * 127.0 + 128.0))) & 255)
        else:
            out += struct.pack('<h', int(round(_f32(v * 32767.0))))
    BYTES['len'] = len(out)
    return bytes(out).decode('latin-1')


def xt3d_DataToSamples(*a):
    a = _pad(a, 2)
    data = _bytes(a[0])
    sb = _sb(I(a[1]))
    BYTES['len'] = 0
    if not sb or len(data) < sb:
        return ''
    n = len(data) // sb
    if sb == 4:
        vals = struct.unpack('<%df' % n, data[:n * 4])
    elif sb == 2:
        vals = [_f32(_f32(x) / _f32(32767.0)) for x in struct.unpack('<%dh' % n, data[:n * 2])]
    else:
        vals = [_f32((x - 128) / _f32(127.0)) for x in data[:n]]
    return _num_list(vals)


def xt3d_FFTMagnitudes(*a):
    """the shim's Cooley-Tukey FFT (C works in floats; tiny last-digit differences are possible)"""
    import cmath
    from ..values import to_text
    vals = _floats(to_text(_pad(a, 1)[0]))
    n = len(vals)
    BYTES['len'] = 0
    if n < 2 or n > 8192 or n & (n - 1):
        return ''
    x = [complex(_f32(v), 0.0) for v in vals]
    j = 0
    for i in range(1, n - 1):
        bit = n >> 1
        while j >= bit:
            j -= bit
            bit >>= 1
        j += bit
        if i < j:
            x[i], x[j] = x[j], x[i]
    size = 2
    while size <= n:
        w = cmath.exp(-2j * cmath.pi / size)
        for i in range(0, n, size):
            c = 1 + 0j
            for k in range(size // 2):
                t = x[i + k + size // 2] * c
                x[i + k + size // 2] = x[i + k] - t
                x[i + k] = x[i + k] + t
                c *= w
        size <<= 1
    return _num_list(abs(x[k]) / n for k in range(n // 2))


_GEN = {'type': 0, 'newfreq': 440, 'freq': 440, 'index': 0, 'rate': 44100, 'size': 32, 'ch': 1,
        'stream': 0, 'p': None, 'history': [0.0] * 4096, 'pos': 0, 'cb': None}
_WAVES = {'sine': 0, 'square': 1, 'triangle': 2, 'sawtooth': 3}


def _gen_fill(out, frames):
    import math
    g = _GEN
    wl = max(2, g['rate'] // (g['freq'] or 440))
    t, ch, size, hist, pos = g['type'], g['ch'], g['size'], g['history'], g['pos']
    buf = ffi.cast({32: 'float *', 16: 'short *'}.get(size, 'unsigned char *'), out)
    for i in range(frames):
        x = g['index']
        if t == 1:
            v = 1.0 if x < wl // 2 else -1.0
        elif t == 2:
            h = max(1, wl // 2)
            v = (-1.0 + 2.0 * x / h) if x < wl // 2 else (1.0 - 2.0 * (x - wl // 2) / h)
        elif t == 3:
            v = -1.0 + 2.0 * x / wl
        else:
            v = math.sin(2.0 * math.pi * x / wl)
        for c in range(ch):
            buf[i * ch + c] = v if size == 32 else (int(v * 32000.0) if size == 16 else int(v * 127.0 + 128.0))
        hist[pos] = v
        pos = (pos + 1) % 4096
        g['index'] += 1
        if g['index'] >= wl:
            g['freq'] = g['newfreq']
            wl = max(2, g['rate'] // (g['freq'] or 440))
            g['index'] = 0
    g['pos'] = pos


def _gen_cb():
    if _GEN['cb'] is None:
        _GEN['cb'] = ffi.callback('void(void *, unsigned int)', _gen_fill)
    return _GEN['cb']


def xt3d_AudioStreamGenerator(*a):
    from ..values import to_text
    a = _pad(a, 3)
    if not rl.IsAudioDeviceReady():
        return ''
    h = I(a[0])
    t = _WAVES.get(to_text(a[1]), -1)
    f = max(20, min(12500, I(a[2])))
    s = T_AudioStream.get(h)
    g = _GEN
    same = g['stream'] and g['stream'] == h and g['p'] is s
    if g['stream'] and not same and T_AudioStream.get(g['stream']) is g['p']:
        rl.SetAudioStreamCallback(g['p'][0], ffi.NULL)
    if t < 0 or s.buffer == ffi.NULL or not _sb(s.sampleSize) or s.channels < 1:
        if same:
            rl.SetAudioStreamCallback(s[0], ffi.NULL)
        g['stream'], g['p'] = 0, None
        return ''
    g['type'], g['newfreq'] = t, f
    if not same:
        rl.SetAudioStreamCallback(s[0], ffi.NULL)
        g.update(rate=s.sampleRate or 44100, size=s.sampleSize, ch=s.channels, freq=f, index=0, pos=0,
                 history=[0.0] * 4096, stream=h, p=s)
        rl.SetAudioStreamCallback(s[0], _gen_cb())
    return ''


def xt3d_AudioStreamGeneratorSamples(*a):
    n = max(1, min(4096, I(_pad(a, 1)[0])))
    hist, pos = _GEN['history'], _GEN['pos']
    return _num_list(hist[(pos - n + i) % 4096] for i in range(n))


_LPF = [0.0, 0.0]
_DELAY = {'buf': None, 'r': 2, 'w': 0}


def _fx_lowpass(buffer, frames):
    k = (70.0 / 44100.0) / ((70.0 / 44100.0) + 0.1591549431)
    b = ffi.cast('float *', buffer)
    for i in range(0, frames * 2, 2):
        _LPF[0] += k * (b[i] - _LPF[0])
        _LPF[1] += k * (b[i + 1] - _LPF[1])
        b[i], b[i + 1] = _LPF[0], _LPF[1]


def _fx_delay(buffer, frames):
    d = _DELAY
    if d['buf'] is None:
        d['buf'] = [0.0] * (48000 * 2)
    buf, size = d['buf'], 48000 * 2
    b = ffi.cast('float *', buffer)
    for i in range(0, frames * 2, 2):
        l, r = buf[d['r']], buf[d['r'] + 1]
        d['r'] = (d['r'] + 2) % size
        b[i] = 0.5 * b[i] + 0.5 * l
        b[i + 1] = 0.5 * b[i + 1] + 0.5 * r
        buf[d['w']], buf[d['w'] + 1] = b[i], b[i + 1]
        d['w'] = (d['w'] + 2) % size


_FX = {}   # 'lowpass' / 'delay' -> [callback, music handle, music pointer]


def xt3d_MusicStreamEffect(*a):
    from ..values import to_text
    a = _pad(a, 3)
    if not rl.IsAudioDeviceReady():
        return ''
    e = to_text(a[1])
    if e not in ('lowpass', 'delay'):
        return ''
    fx = _FX.setdefault(e, [ffi.callback('void(void *, unsigned int)', _fx_lowpass if e == 'lowpass' else _fx_delay),
                            0, None])
    if fx[1]:
        old = T_Music.get(fx[1])
        if old is fx[2] and old.stream.buffer != ffi.NULL:
            rl.DetachAudioStreamProcessor(old.stream, fx[0])
        fx[1], fx[2] = 0, None
    m = T_Music.get(I(a[0]))
    if not B(a[2]) or m.stream.buffer == ffi.NULL:
        return ''
    rl.AttachAudioStreamProcessor(m.stream, fx[0])
    fx[1], fx[2] = I(a[0]), m
    return ''


_MIX = {'exp': 1.0, 'on': False, 'vol': [0.0] * 400, 'cb': None}


def _mixed(buffer, frames):
    if not frames:
        return
    b = ffi.cast('float *', buffer)
    e, avg = _MIX['exp'], 0.0
    for f in range(frames * 2):
        v = b[f]
        b[f] = abs(v) ** e * (-1.0 if v < 0 else 1.0)
        avg += abs(b[f]) / frames
    vol = _MIX['vol']
    del vol[0]
    vol.append(avg)


def xt3d_AudioMixedProcessor(*a):
    a = _pad(a, 2)
    on, e = B(a[0]), max(0.1, min(10.0, F(a[1])))
    if not rl.IsAudioDeviceReady():
        if not on:
            _MIX['exp'] = 1.0
        return ''
    _MIX['exp'] = e
    if _MIX['cb'] is None:
        _MIX['cb'] = ffi.callback('void(void *, unsigned int)', _mixed)
    if on and not _MIX['on']:
        _MIX['vol'] = [0.0] * 400
        rl.AttachAudioMixedProcessor(_MIX['cb'])
        _MIX['on'] = True
    elif not on and _MIX['on']:
        rl.DetachAudioMixedProcessor(_MIX['cb'])
        _MIX['on'] = False
    return ''


def xt3d_AudioMixedVolume(*a):
    return ','.join('%.4f' % v for v in _MIX['vol'])


# ---- round 12 of x1-16 (2 Dec): GIF recording, the VR simulator, shapes cut with the stencil buffer
# The shim encodes GIFs with msf_gif (C); here a small GIF writer of our own (numpy for the colours, LZW in Python):
# a 3-3-2 colour cube, so its colours are rougher than msf_gif's 16-bit dithering, and it is slow (a hidden run only).
_GIF = {'on': False, 'w': 0, 'h': 0, 'frames': []}


def _gif_lzw(idx):
    """LZW codes of 8-bit indices, packed into bytes (GIF: minimum code size 8, LSB first)"""
    clear, eoi = 256, 257
    out, acc, nbits = bytearray(), 0, 0
    size = 9

    def put(code):
        nonlocal acc, nbits
        acc |= code << nbits
        nbits += size
        while nbits >= 8:
            out.append(acc & 255)
            acc >>= 8
            nbits -= 8
    table, nxt = {}, 258
    put(clear)
    w = idx[0] if idx else 0
    for k in idx[1:]:
        key = (w << 8) | k
        c = table.get(key)
        if c is not None:
            w = c
            continue
        put(w)
        if nxt < 4096:
            table[key] = nxt
            nxt += 1
            if nxt > (1 << size) and size < 12:
                size += 1
        else:
            put(clear)
            table, nxt, size = {}, 258, 9
        w = k
    put(w)
    put(eoi)
    if nbits:
        out.append(acc & 255)
    return bytes(out)


def xt3d_GifBegin(*a):
    if not ready() or _GIF['on']:
        return 'false'
    w, h = rl.GetRenderWidth(), rl.GetRenderHeight()
    if w <= 0 or h <= 0:
        return 'false'
    _GIF.update(on=True, w=w, h=h, frames=[])
    return 'true'


def xt3d_GifFrame(*a):
    import numpy as np
    if not _GIF['on'] or not ready():
        return 'false'
    if rl.GetRenderWidth() != _GIF['w'] or rl.GetRenderHeight() != _GIF['h']:
        return 'false'
    cs = max(1, min(655, I(_pad(a, 1)[0])))
    rl.rlDrawRenderBatchActive()               # before EndDrawing: what raylib still has queued first (as the shim)
    im = rl.LoadImageFromScreen()
    try:
        if im.data == ffi.NULL or im.width != _GIF['w'] or im.height != _GIF['h']:
            return 'false'
        px = np.frombuffer(ffi.buffer(im.data, im.width * im.height * 4), dtype=np.uint8).reshape(-1, 4)
        idx = ((px[:, 0] >> 5) << 5) | ((px[:, 1] >> 5) << 2) | (px[:, 2] >> 6)
        _GIF['frames'].append((cs, _gif_lzw(idx.astype(np.uint8).tobytes())))
    finally:
        rl.UnloadImage(im)
    return 'true'


def xt3d_GifEnd(*a):
    from ..values import to_text
    if not _GIF['on']:
        return '-1'
    _GIF['on'] = False
    name = to_text(_pad(a, 1)[0])
    frames, _GIF['frames'] = _GIF['frames'], []
    if not name:
        return '0'
    w, h = _GIF['w'], _GIF['h']
    pal = bytearray()
    for i in range(256):                      # the 3-3-2 cube, each level spread over 0..255
        pal += bytes(((i >> 5) * 255 // 7, ((i >> 2) & 7) * 255 // 7, (i & 3) * 255 // 3))
    data = bytearray(b'GIF89a' + struct.pack('<HHBBB', w, h, 0xF7, 0, 0) + pal)
    data += b'\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00'          # loop for ever
    for cs, lzw in frames:
        data += b'\x21\xf9\x04\x04' + struct.pack('<H', cs) + b'\x00\x00'
        data += b'\x2c' + struct.pack('<HHHHB', 0, 0, w, h, 0) + b'\x08'
        for i in range(0, len(lzw), 255):
            chunk = lzw[i:i + 255]
            data += bytes((len(chunk),)) + chunk
        data += b'\x00'
    data += b'\x3b'
    try:
        from . import PATHS
        if PATHS['write'] is not None:
            name = PATHS['write'](name)
            os.makedirs(os.path.dirname(name) or '.', exist_ok=True)
        with open(name, 'wb') as f:
            f.write(data)
    except OSError:
        return '-1'
    return str(len(data))


_VR = {}


def xt3d_LoadVrStereoConfig(*a):
    a = _pad(a, 15)
    h = next((i for i in range(1, 9) if i not in _VR), 0)
    if not h:
        return '0'
    d = ffi.new('VrDeviceInfo *')
    d.hResolution, d.vResolution = I(a[0]), I(a[1])
    d.hScreenSize, d.vScreenSize, d.eyeToScreenDistance = F(a[2]), F(a[3]), F(a[4])
    d.lensSeparationDistance, d.interpupillaryDistance = F(a[5]), F(a[6])
    for i in range(4):
        d.lensDistortionValues[i] = F(a[7 + i])
        d.chromaAbCorrection[i] = F(a[11 + i])
    _VR[h] = rl.LoadVrStereoConfig(d[0])
    return str(h)


def xt3d_VrStereoConfigInfo(*a):
    c = _VR.get(I(_pad(a, 1)[0]))
    if c is None:
        return ''
    return ','.join('%.6g' % v for pair in (c.leftLensCenter, c.rightLensCenter, c.leftScreenCenter,
                                             c.rightScreenCenter, c.scale, c.scaleIn) for v in pair)


def xt3d_BeginVrStereoMode(*a):
    c = _VR.get(I(_pad(a, 1)[0]))
    if ready() and c is not None:
        rl.BeginVrStereoMode(c)
    return ''


def xt3d_UnloadVrStereoConfig(*a):
    c = _VR.pop(I(_pad(a, 1)[0]), None)
    if c is not None:
        rl.UnloadVrStereoConfig(c)
    return ''


# the shim's five OpenGL 1.1 calls, here through ctypes on the system OpenGL (probed 2 Dec in a hidden window)
_GL = {'lib': None, 'on': False}


def _gl():
    if _GL['lib'] is None:
        import ctypes, ctypes.util
        try:
            _GL['lib'] = ctypes.WinDLL('opengl32') if os.name == 'nt' else \
                ctypes.CDLL(ctypes.util.find_library('GL') or 'libGL.so.1')
        except OSError:
            _GL['lib'] = False
    return _GL['lib']


def xt3d_BeginStencilMask(*a):
    gl = _gl()
    if not ready() or not gl:
        return ''
    rl.rlDrawRenderBatchActive()
    gl.glClear(0x0400)
    gl.glEnable(0x0B90)
    gl.glStencilMask(0xFF)
    rl.rlColorMask(False, False, False, False)
    gl.glStencilFunc(0x0207, 1, 0xFF)
    gl.glStencilOp(0x1E01, 0x1E01, 0x1E01)
    _GL['on'] = True
    return ''


def xt3d_BeginStencilClip(*a):
    gl = _gl()
    if not ready() or not gl or not _GL['on']:
        return ''
    rl.rlDrawRenderBatchActive()
    rl.rlColorMask(True, True, True, True)
    gl.glStencilFunc(0x0202, 1, 0xFF)
    gl.glStencilOp(0x1E00, 0x1E00, 0x1E00)
    return ''


def xt3d_EndStencilClip(*a):
    gl = _gl()
    if not ready() or not gl or not _GL['on']:
        return ''
    rl.rlDrawRenderBatchActive()
    rl.rlColorMask(True, True, True, True)
    gl.glDisable(0x0B90)
    _GL['on'] = False
    return ''


# ---- round 13 (x1-16): plain OpenGL (others/raylib_opengl_interop) and compute shaders (shaders_rlgl_compute).
# pyray's raylib is an OpenGL 3.3 build like the bridge's: its rlLoadShaderBuffer... only log "SSBO not enabled".
# As in xt3d_shim.c the GL calls are fetched from the driver (glfwGetProcAddress, through the raylib module), once
# per context; compute needs a 4.3 window or the two ARB extensions (Mesa llvmpipe 4.5 and d3d12 4.6 both have it).
def xt3d_glEnable(*a):
    gl = _gl()
    if ready() and gl:
        gl.glEnable(I(_pad(a, 1)[0]) & 0xFFFFFFFF)
    return ''


def xt3d_glDisable(*a):
    gl = _gl()
    if ready() and gl:
        gl.glDisable(I(_pad(a, 1)[0]) & 0xFFFFFFFF)
    return ''


def xt3d_glDrawArrays(*a):
    a = _pad(a, 3)
    gl = _gl()
    first, count = I(a[1]), I(a[2])
    if ready() and gl and first >= 0 and count > 0:
        gl.glDrawArrays(I(a[0]) & 0xFFFFFFFF, first, count)
    return ''


def _gl_string(name):
    import ctypes
    gl = _gl()
    if not gl:
        return ''
    gl.glGetString.restype = ctypes.c_char_p
    v = gl.glGetString(name)
    return v.decode('latin-1') if v else ''


def xt3d_GLVersion(*a):
    if not ready():
        return ''
    return '\n'.join(_gl_string(n) for n in (0x1F02, 0x1F01, 0x8B8C))


_G43 = {'ctx': None, 'ok': False, 'f': {}}
_G43_SIGS = {   # name: (result, arguments) as ctypes type names
    'glCreateShader': ('c_uint', 'c_uint'), 'glShaderSource': (None, 'c_uint c_int c_void_p c_void_p'),
    'glCompileShader': (None, 'c_uint'), 'glGetShaderiv': (None, 'c_uint c_uint c_void_p'),
    'glGetShaderInfoLog': (None, 'c_uint c_int c_void_p c_char_p'), 'glDeleteShader': (None, 'c_uint'),
    'glCreateProgram': ('c_uint', ''), 'glAttachShader': (None, 'c_uint c_uint'), 'glLinkProgram': (None, 'c_uint'),
    'glGetProgramiv': (None, 'c_uint c_uint c_void_p'), 'glGetProgramInfoLog': (None, 'c_uint c_int c_void_p c_char_p'),
    'glDeleteProgram': (None, 'c_uint'), 'glGenBuffers': (None, 'c_int c_void_p'),
    'glBindBuffer': (None, 'c_uint c_uint'), 'glBufferData': (None, 'c_uint c_ssize_t c_void_p c_uint'),
    'glBufferSubData': (None, 'c_uint c_ssize_t c_ssize_t c_void_p'),
    'glGetBufferSubData': (None, 'c_uint c_ssize_t c_ssize_t c_void_p'), 'glDeleteBuffers': (None, 'c_int c_void_p'),
    'glBindBufferBase': (None, 'c_uint c_uint c_uint'), 'glDispatchCompute': (None, 'c_uint c_uint c_uint'),
    'glMemoryBarrier': (None, 'c_uint'), 'glGetStringi': ('c_char_p', 'c_uint c_uint'),
}


def _g43():
    """the compute functions for the current context, or None (no window, or no compute)"""
    import ctypes
    if not ready():
        return None
    ctx = rl.glfwGetCurrentContext()
    key = int(ffi.cast('uintptr_t', ctx))
    if key and key == _G43['ctx']:
        return _G43['f'] if _G43['ok'] else None
    _G43.update(ctx=key, ok=False, f={})
    if not key:
        return None
    maker = ctypes.WINFUNCTYPE if os.name == 'nt' else ctypes.CFUNCTYPE
    for name, (res, args) in _G43_SIGS.items():
        p = int(ffi.cast('uintptr_t', rl.glfwGetProcAddress(name.encode())))
        if not p:
            continue
        types = [getattr(ctypes, t) for t in args.split()]
        _G43['f'][name] = maker(getattr(ctypes, res) if res else None, *types)(p)
    f = _G43['f']
    ver = _gl_string(0x1F02)
    m = re.match(r'(\d+)\.(\d+)', ver)
    version = int(m.group(1)) * 10 + int(m.group(2)) if m else 0
    compute = version >= 43
    if not compute and 'glGetStringi' in f and _gl():
        n = ctypes.c_int(0)
        _gl().glGetIntegerv(0x821D, ctypes.byref(n))
        ext = {f['glGetStringi'](0x1F03, i) for i in range(n.value)}
        compute = b'GL_ARB_compute_shader' in ext and b'GL_ARB_shader_storage_buffer_object' in ext
    _G43['ok'] = compute and all(n in f for n in _G43_SIGS if n != 'glGetStringi')
    if not _G43['ok']:
        rl.TraceLog(rl.LOG_WARNING, b'XT3D: compute shaders need OpenGL 4.3 (or its compute extensions)')
    return f if _G43['ok'] else None


def xt3d_ComputeSupported(*a):
    return 'true' if _g43() else 'false'


def xt3d_rlLoadShader(*a):
    import ctypes
    from ..values import to_text
    a = _pad(a, 2)
    f = _g43()
    code = to_text(a[0])
    if not f or not code:
        return '0'
    sid = f['glCreateShader'](I(a[1]) & 0xFFFFFFFF)
    if not sid:
        return '0'
    src = ctypes.c_char_p(code.encode('utf-8'))
    f['glShaderSource'](sid, 1, ctypes.byref(src), None)
    f['glCompileShader'](sid)
    ok = ctypes.c_int(0)
    f['glGetShaderiv'](sid, 0x8B81, ctypes.byref(ok))
    if not ok.value:
        log = ctypes.create_string_buffer(1024)
        f['glGetShaderInfoLog'](sid, 1023, None, log)
        rl.TraceLog(rl.LOG_WARNING, b'SHADER: [ID %d] Failed to compile shader code: %s' % (sid, log.value.replace(b'%', b'%%')))
        f['glDeleteShader'](sid)
        return '0'
    return str(sid)


def xt3d_rlLoadShaderProgramCompute(*a):
    import ctypes
    f = _g43()
    cs = I(_pad(a, 1)[0])
    if not f or cs <= 0:
        return '0'
    prog = f['glCreateProgram']()
    if not prog:
        return '0'
    f['glAttachShader'](prog, cs)
    f['glLinkProgram'](prog)
    ok = ctypes.c_int(0)
    f['glGetProgramiv'](prog, 0x8B82, ctypes.byref(ok))
    if not ok.value:
        log = ctypes.create_string_buffer(1024)
        f['glGetProgramInfoLog'](prog, 1023, None, log)
        rl.TraceLog(rl.LOG_WARNING, b'SHADER: [ID %d] Failed to link compute program: %s' % (prog, log.value.replace(b'%', b'%%')))
        f['glDeleteProgram'](prog)
        return '0'
    return str(prog)


def xt3d_rlUnloadShader(*a):
    f = _g43()
    i = I(_pad(a, 1)[0])
    if f and i > 0:
        f['glDeleteShader'](i)
    return ''


def xt3d_rlUnloadShaderProgram(*a):
    f = _g43()
    i = I(_pad(a, 1)[0])
    if f and i > 0:
        f['glDeleteProgram'](i)
    return ''


def xt3d_rlComputeShaderDispatch(*a):
    a = _pad(a, 3)
    f = _g43()
    x, y, z = (I(v) & 0xFFFFFFFF for v in a[:3])
    if f and x and y and z:
        f['glDispatchCompute'](x, y, z)
        f['glMemoryBarrier'](0xFFFFFFFF)
    return ''


def xt3d_rlLoadShaderBuffer(*a):
    import ctypes
    a = _pad(a, 2)
    f = _g43()
    size, usage = I(a[0]), I(a[1])
    if not f or size <= 0 or size > 256 * 1024 * 1024:
        return '0'
    zero = ctypes.create_string_buffer(size)
    ssbo = ctypes.c_uint(0)
    f['glGenBuffers'](1, ctypes.byref(ssbo))
    f['glBindBuffer'](0x90D2, ssbo.value)
    f['glBufferData'](0x90D2, size, zero, usage & 0xFFFFFFFF if usage else 0x88EA)
    f['glBindBuffer'](0x90D2, 0)
    return str(ssbo.value)


def xt3d_rlUnloadShaderBuffer(*a):
    import ctypes
    f = _g43()
    i = I(_pad(a, 1)[0])
    if f and i > 0:
        f['glDeleteBuffers'](1, ctypes.byref(ctypes.c_uint(i)))
    return ''


def xt3d_rlUpdateShaderBufferUInts(*a):
    import ctypes
    from ..values import to_text
    a = _pad(a, 3)
    f = _g43()
    sid = I(a[0])
    if not f or sid <= 0:
        return '0'
    vals = [int(v) & 0xFFFFFFFF for v in _floats(to_text(a[1]))]
    if vals:
        buf = (ctypes.c_uint * len(vals))(*vals)
        f['glBindBuffer'](0x90D2, sid)
        f['glBufferSubData'](0x90D2, I(a[2]) & 0xFFFFFFFF, len(vals) * 4, buf)
        f['glBindBuffer'](0x90D2, 0)
    return str(len(vals))


def xt3d_rlReadShaderBufferUInts(*a):
    import ctypes
    a = _pad(a, 3)
    f = _g43()
    sid, n = I(a[0]), I(a[1])
    BYTES['len'] = 0
    if not f or sid <= 0 or n <= 0 or n > 4194304:
        return ''
    buf = (ctypes.c_uint * n)()
    f['glBindBuffer'](0x90D2, sid)
    f['glGetBufferSubData'](0x90D2, I(a[2]) & 0xFFFFFFFF, n * 4, buf)
    f['glBindBuffer'](0x90D2, 0)
    out = ','.join(str(v) for v in buf)
    BYTES['len'] = len(out)
    return out


def xt3d_rlBindShaderBuffer(*a):
    a = _pad(a, 2)
    f = _g43()
    if f:
        f['glBindBufferBase'](0x90D2, I(a[1]) & 0xFFFFFFFF, I(a[0]) & 0xFFFFFFFF)
    return ''


# ---- the mouse held by the window, under WSL (mouse.py, ISSUES 0089). A stack's own window (View) has its own soft grab.
def _soft():
    return mouse.SOFT and HOST['view'] is None


def xt3d_DisableCursor(*a):
    if ready():
        mouse.hold() if _soft() else rl.DisableCursor()
    return ''


def xt3d_EnableCursor(*a):
    if ready():
        mouse.let_go() if _soft() else rl.EnableCursor()
    return ''


def xt3d_EndDrawing(*a):
    if ready():
        rl.EndDrawing()
        if _soft():
            mouse.polled()
    return ''


def xt3d_PollInputEvents(*a):
    if ready():
        rl.PollInputEvents()
        if _soft():
            mouse.polled()
    return ''


def xt3d_UpdateCamera(*a):
    if not _soft():
        return generated.xt3d_UpdateCamera(*a)
    with mouse.steady():
        return generated.xt3d_UpdateCamera(*a)


def xt3d_SetTraceLogLevel(*a):
    r = generated.xt3d_SetTraceLogLevel(*a)
    mouse.LEVEL[0] = I(a[0])
    return r


def xt3d_GetMouseDelta(*a):
    if not _soft():
        return generated.xt3d_GetMouseDelta(*a)
    with mouse.steady():
        return generated.xt3d_GetMouseDelta(*a)


FUNCS = {k.lower(): v for k, v in list(globals().items()) if k.startswith('xt3d_') and callable(v)}
