#!/usr/bin/env python3
"""lc_dictionary_decode.py - read the LiveCode Dictionary's own database (x1-19, 28 Nov 2026).

    python3 -I tools/lc_dictionary_decode.py API.SQLITE OUT.json

The IDE's Dictionary reads Documentation/html_viewer/resources/data/api/api.sqlite:
  apis(api_id, api_name)                      1 livecode_script, 2 livecode_builder
  dictionary_data(api_id, library_name, entry_name, entry_type, entry_data)
LiveCode 9.6.3 has 3943 entries, OXT-Beyond 0.2.7 3349. entry_data is one LiveCode array, stored so:
  - every byte is shifted: add the FIRST byte (mod 256) to every byte; after that bytes 0-1 are a header
    (byte 1 is always 6) and the array starts at byte 2;
  - a value is a type byte, then: 0 / 7 empty; 1 false; 2 true; 6 / 8 a UTF-8 string with a 2-byte big-endian
    length (high bit set: 15 low bits + the next 2 bytes shifted up 15, for texts over 32 KB); 13 a keyed array
    (4-byte count, then key = 2-byte length + text, value); 12 a list (4-byte count, values with no keys).
Keys: 'display name', Type, Syntax (list), Synonyms (list), Summary, Description, Example, params, References,
Associations, Tags, Platforms, OS, Introduced, Edition, Security, Deprecated, Changes...
The decoded text is LiveCode's own documentation: keep OUT.json local (data/lc_dictionary/decoded/ is git-ignored).
"""
import json, sqlite3, struct, sys


def parse(b, i):
    t = b[i]
    i += 1
    if t in (0, 7):
        return '', i
    if t == 1:
        return False, i
    if t == 2:
        return True, i
    if t in (6, 8):
        n = struct.unpack('>H', b[i:i + 2])[0]
        i += 2
        if n & 0x8000:
            n = (n & 0x7fff) | (struct.unpack('>H', b[i:i + 2])[0] << 15)
            i += 2
        return b[i:i + n].decode('utf-8', 'replace'), i + n
    if t in (12, 13):
        n = struct.unpack('>I', b[i:i + 4])[0]
        i += 4
        if t == 12:
            out = []
            for _ in range(n):
                v, i = parse(b, i)
                out.append(v)
            return out, i
        out = {}
        for _ in range(n):
            k = struct.unpack('>H', b[i:i + 2])[0]
            i += 2
            key = b[i:i + k].decode('utf-8', 'replace')
            i += k
            v, i = parse(b, i)
            out[key] = v
        return out, i
    raise ValueError('type %d at %d' % (t, i - 1))


def decode(raw):
    """entry_data -> (the array, bytes left over: 0 when the whole entry was read)"""
    k = raw[0]
    b = bytes((x + k) % 256 for x in raw)
    v, i = parse(b, 2)
    return v, len(b) - i


def main(db, out_path):
    c = sqlite3.connect(db)
    c.text_factory = bytes
    out, bad = [], 0
    q = ('select a.api_name, library_name, entry_name, entry_type, entry_data '
         'from dictionary_data d join apis a using(api_id)')
    for api, lib, name, typ, data in c.execute(q):
        try:
            v, left = decode(data)
        except (ValueError, struct.error) as e:
            bad += 1
            print('cannot read', name, e, file=sys.stderr)
            continue
        if left:
            bad += 1
            print('bytes left over', name, left, file=sys.stderr)
        out.append(dict(api=api.decode(), library=lib.decode(), name=name.decode(), type=typ.decode(), data=v))
    json.dump(out, open(out_path, 'w'), indent=1, ensure_ascii=False)
    print('%d entries decoded, %d with problems -> %s' % (len(out), bad, out_path), file=sys.stderr)
    return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
