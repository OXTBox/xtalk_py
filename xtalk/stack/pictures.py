"""pictures.py - an image's own picture from its file bytes (s1-19, 20 Dec 2026): how big it is, how many frames, how long each
shows, and a GIF's frames as pixels. Standard library only: the runtime answers the formattedWidth, the frameCount and the
currentFrame with no window too; the window (view.py) makes the textures.

GIFs are read here, not by raylib: its reader closes the whole program on some optimized GIFs (LIB_SYSTEM ISSUES 0061), and gives
no frame times. One frame is worked out when it is first shown; each is kept packed (zlib), so a long GIF stays small in memory."""
import struct, zlib


class Picture:
    """kind ('gif', 'png', 'jpg', 'bmp'), width, height, frames (1 for a still), delays (milliseconds a frame)"""

    def __init__(self, data):
        self.data, self.kind, self.width, self.height = data, '', 0, 0
        self.delays, self._blocks, self._kept = [0], [], []
        self._canvas = self._before = None
        try:
            self._read(data)
        except (struct.error, IndexError, ValueError):
            if not self._blocks:
                self.kind = ''

    @property
    def frames(self):
        return len(self.delays)

    def _read(self, d):
        if d[:6] in (b'GIF87a', b'GIF89a'):
            self.kind = 'gif'
            self._gif(d)
        elif d[:8] == b'\x89PNG\r\n\x1a\n':
            self.kind = 'png'
            self.width, self.height = struct.unpack('>II', d[16:24])
        elif d[:2] == b'BM':
            self.kind = 'bmp'
            self.width, self.height = struct.unpack('<ii', d[18:26])
            self.height = abs(self.height)
        elif d[:2] == b'\xff\xd8':
            i = 2
            while i + 9 < len(d):
                if d[i] != 0xFF:
                    i += 1
                    continue
                m = d[i + 1]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    self.kind = 'jpg'
                    self.height, self.width = struct.unpack('>HH', d[i + 5:i + 9])
                    return
                i += 2 if m in (0xFF, 0x01) or 0xD0 <= m <= 0xD9 else 2 + struct.unpack('>H', d[i + 2:i + 4])[0]

    # ---------------------------------------------------------------- GIF
    def _gif(self, d):
        """the blocks of every frame: (left, top, width, height, interlaced, colours, transparent, disposal, bits, data)"""
        self.width, self.height, flags = struct.unpack('<HHB', d[6:11])
        i = 13
        table = None
        if flags & 0x80:
            n = 3 << ((flags & 7) + 1)
            table, i = d[i:i + n], i + n
        delay, clear, dispose, delays = 0, None, 0, []
        try:
            while d[i] != 0x3B:
                if d[i] == 0x21:
                    if d[i + 1] == 0xF9:
                        f = d[i + 3]
                        delay = struct.unpack('<H', d[i + 4:i + 6])[0] * 10
                        dispose, clear = (f >> 2) & 7, d[i + 6] if f & 1 else None
                    i += 2
                    while d[i]:
                        i += d[i] + 1
                    i += 1
                elif d[i] == 0x2C:
                    l, t, w, h, f = struct.unpack('<HHHHB', d[i + 1:i + 10])
                    i += 10
                    colours = table
                    if f & 0x80:
                        n = 3 << ((f & 7) + 1)
                        colours, i = d[i:i + n], i + n
                    bits, i = d[i], i + 1
                    parts = []
                    while d[i]:
                        parts.append(d[i + 1:i + 1 + d[i]])
                        i += d[i] + 1
                    i += 1
                    self._blocks.append((l, t, w, h, bool(f & 0x40), colours, clear, dispose, bits, b''.join(parts)))
                    delays.append(delay if delay > 10 else 100)      # 0 or 10 ms: what viewers make of it
                    delay, clear, dispose = 0, None, 0
                else:
                    break
        finally:                                  # a cut off file: the frames before the cut
            if delays:
                self.delays = delays

    @staticmethod
    def unpack(bits, data, want):
        """GIF's LZW: the colour numbers of a frame (want of them)"""
        clear, end = 1 << bits, (1 << bits) + 1
        base = [bytes((k,)) for k in range(clear)] + [b'', b'']
        table, size, limit = list(base), bits + 1, 1 << (bits + 1)
        out, got, old = [], 0, None
        acc = n = 0
        for byte in data:
            acc |= byte << n
            n += 8
            while n >= size:
                code = acc & (limit - 1)
                acc >>= size
                n -= size
                if code == clear:
                    table, size, limit, old = list(base), bits + 1, 1 << (bits + 1), None
                    continue
                if code == end:
                    n = -1 << 30
                    break
                if old is None:
                    if code >= clear:
                        n = -1 << 30
                        break
                    s = table[code]
                else:
                    if code < len(table):
                        s = table[code]
                    elif code == len(table):
                        s = old + old[:1]
                    else:
                        n = -1 << 30              # a broken file: what came so far
                        break
                    if len(table) < 4096:
                        table.append(old + s[:1])
                        if len(table) == limit and size < 12:
                            size += 1
                            limit <<= 1
                out.append(s)
                got += len(s)
                old = s
            if n < 0 or got >= want:
                break
        return b''.join(out)[:want].ljust(want, b'\0')

    def _draw(self, k):
        """frame k (0 = the first) onto the canvas, as GIF builds a frame on the one before it"""
        W, H = self.width, self.height
        if k == 0:
            self._canvas = bytearray(W * H * 4)
        else:
            l, t, w, h, dispose = self._blocks[k - 1][:4] + (self._blocks[k - 1][7],)
            if dispose == 2:                      # the last frame's place is cleared
                gap = bytes(max(0, min(W, l + w) - l) * 4)
                for y in range(t, min(H, t + h)):
                    self._canvas[(y * W + l) * 4:(y * W + l) * 4 + len(gap)] = gap
            elif dispose == 3 and self._before is not None:
                self._canvas = bytearray(self._before)
        l, t, w, h, laced, colours, clear, dispose, bits, data = self._blocks[k]
        if dispose == 3:
            self._before = bytes(self._canvas)
        if not colours or not w or not h or not 1 <= bits <= 11:
            return
        px = self.unpack(bits, data, w * h)
        n = len(colours) // 3
        order = range(h)
        if laced:
            order = [y for a, b in ((0, 8), (4, 8), (2, 4), (1, 2)) for y in range(a, h, b)]
        ch = [bytes(colours[3 * c + j] if c < n else 0 for c in range(256)) for j in range(3)]
        see = bytes(0 if c == clear else 255 for c in range(256))
        wide = min(w, W - l)
        for row, y in enumerate(order):
            if t + y >= H or wide <= 0:
                continue
            line = px[row * w:row * w + wide]
            at = ((t + y) * W + l) * 4
            rgba = bytearray(wide * 4)
            rgba[0::4], rgba[1::4], rgba[2::4] = (line.translate(c) for c in ch)
            alpha = rgba[3::4] = line.translate(see)
            if clear is not None and 0 in alpha:  # see-through: what is under it stays
                mask = int.from_bytes(b''.join(bytes((a,)) * 4 for a in alpha) if wide < 64 else
                                      bytes(b for b4 in zip(alpha, alpha, alpha, alpha) for b in b4), 'big')
                under = int.from_bytes(self._canvas[at:at + wide * 4], 'big')
                rgba = ((int.from_bytes(rgba, 'big') & mask) | (under & ~mask)).to_bytes(wide * 4, 'big')
            self._canvas[at:at + wide * 4] = rgba

    def frame(self, k):
        """the pixels of frame k (1 = the first) of a GIF: r, g, b, a a pixel, rows from the top"""
        k = max(1, min(self.frames, k))
        while len(self._kept) < k:
            self._draw(len(self._kept))
            self._kept.append(zlib.compress(bytes(self._canvas), 1))
        return zlib.decompress(self._kept[k - 1])


def frame_at(pic, start, elapsed, plays):
    """the frame (1 = the first) a picture shows elapsed ms after it began playing at frame start: round and round, or plays
    times (above 0) and then the last one stays (measured 20 Dec)"""
    n = pic.frames
    if n < 2:
        return 1
    k, total, left = max(1, min(n, start)) - 1, sum(pic.delays), elapsed
    gone = sum(pic.delays[:k]) + left
    if plays > 0 and gone >= total * plays:
        return n
    gone %= total
    for k, d in enumerate(pic.delays):
        if gone < d:
            return k + 1
        gone -= d
    return n


def next_change(pic, start, elapsed, plays):
    """ms until another frame shows; None: never"""
    n = pic.frames
    if n < 2 or (plays > 0 and sum(pic.delays[:max(1, min(n, start)) - 1]) + elapsed >= sum(pic.delays) * plays):
        return None
    gone = (sum(pic.delays[:max(1, min(n, start)) - 1]) + elapsed) % sum(pic.delays)
    for d in pic.delays:
        if gone < d:
            return d - gone
        gone -= d
    return 0
