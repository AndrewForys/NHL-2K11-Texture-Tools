#!/usr/bin/env python3
"""Put edited PNG textures back into an NHL 2K11 jersey .iff.

Usage:
  python3 tex_import.py ORIG.iff NEW.iff 0=image0.png [1=image1.png]
  python3 tex_import.py ORIG.iff --list            # show the texture layout of a file

Texture numbers (as written by render_iff.py: _tex0, _tex1):
  base file      : tex0 = 1024x1024 CMPR, 11 mip levels
  frontend / main: tex0 = 1024x1024 CMPR (6 mips), tex1 = 1024x1024 CMPR (6 mips)
  main file only : an extra 131,072-byte block after tex1 is copied through untouched.
  any other file : if every texture in it is CMPR (ice_<team>_playoffs / _finals are one 256x1024, 11 mips),
                   the sizes and mip counts are read from the file's own display list.
Images must be exactly the size --list shows. Mip levels are regenerated from your image (box filter).
Needs iff2k.py and cmpr.py in the same folder, plus numpy and Pillow.
"""
import os, struct, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
# load iff2k's functions; works with the old iff2k.py (bare main() at the end) and the new one (if __name__ == '__main__': guard)
exec(open(os.path.join(here, 'iff2k.py')).read().replace("\nmain()\n", "\n").replace("\nif __name__ == '__main__':\n    main()", "\n"))
import numpy as np
from PIL import Image
from cmpr import encode_cmpr, level_size, survey as cmpr_survey, FMT

def levels_bytes(w, h, n):
    return sum(level_size(max(1, w >> i), max(1, h >> i)) for i in range(n))

def layout(n, data):
    """list of (offset, width, height, mips) for the texture section of length n, or None."""
    if n == levels_bytes(1024, 1024, 11): return [(0, 1024, 1024, 11)]
    t = levels_bytes(1024, 1024, 6)
    if n == 2 * t: return [(0, 1024, 1024, 6), (t, 1024, 1024, 6)]
    if n == 2 * t + 131072: return [(0, 1024, 1024, 6), (t, 1024, 1024, 6)]
    # any other file (ice, ...): take the textures from the display list; only CMPR can be re-encoded
    res = cmpr_survey(data)
    if res['textures'] and len(res['raw']) == n and all(f == 14 for f, *_ in res['textures']):
        return [(off, w, h, m) for f, w, h, m, off in res['textures']]
    return None

def encode_chain(img, w, h, mips):
    out = bytearray()
    for i in range(mips):
        s, t = max(1, w >> i), max(1, h >> i)
        lv = img if (s, t) == img.size else img.resize((s, t), Image.BOX)
        out += encode_cmpr(np.asarray(lv.convert('RGBA'), dtype=np.uint8), s, t)
    return bytes(out)

orig, *rest = sys.argv[1:]
d = open(orig, 'rb').read()
hsz, fsz, recs = parse(d)
secs = sections(d)
k = max(range(len(secs)), key=lambda i: len(secs[i][3]))
raw = bytearray(secs[k][3]); lay = layout(len(raw), d)
if lay is None:
    others = [FMT[f][0] for f, *_ in cmpr_survey(d)['textures'] if f != 14]
    sys.exit(f"unsupported texture section size {len(raw):,}" + (f" (contains {', '.join(others)} textures; only CMPR can be imported)" if others else "") + "; not changed")
if rest == ['--list']:
    for i, (o, w, h, m) in enumerate(lay): print(f"tex{i}: offset {o:#x}, {w}x{h}, {m} mips, {levels_bytes(w, h, m):,} bytes")
    tot = sum(levels_bytes(w, h, m) for _, w, h, m in lay)
    if len(raw) > tot: print(f"extra block: {len(raw) - tot:,} bytes (kept as is)")
    sys.exit()
newp, *jobs = rest
for j in jobs:
    i, png = j.split('=', 1); i = int(i)
    o, w, h, m = lay[i]
    img = Image.open(png).convert('RGBA')
    if img.size != (w, h): sys.exit(f"{png} is {img.size[0]}x{img.size[1]}; tex{i} needs {w}x{h}")
    enc = encode_chain(img, w, h, m); assert len(enc) == levels_bytes(w, h, m)
    raw[o:o + len(enc)] = enc
    print(f"tex{i} <- {png} ({len(enc):,} bytes)")

raws = [bytearray(s[3]) for s in secs]; raws[k] = raw
hdr = bytearray(d[:hsz]); body = bytearray(); pos = hsz
for i, r in enumerate(recs):
    magic, dsz, csz, sid, par = struct.unpack('>IIIII', d[r['off']:r['off'] + 20])
    origsec = d[r['off']:r['off'] + r['len']]
    if bytes(raws[i]) == secs[i][3]:
        sec = origsec                                           # unchanged section: keep the original bytes exactly
    else:
        comp = compress(bytes(raws[i]), par)
        assert decompress_strict(comp, len(raws[i]), par) == bytes(raws[i])
        sec = struct.pack('>IIIII', magic, len(raws[i]), len(comp) + 20, sid, par) + comp
    struct.pack_into('>I', hdr, r['rec_off'] + 20, pos); struct.pack_into('>I', hdr, r['rec_off'] + 24, len(sec))
    body += sec; pos += len(sec)
struct.pack_into('>I', hdr, 8, pos)
open(newp, 'wb').write(bytes(hdr) + bytes(body))
print(f"wrote {newp}: {pos:,} bytes (original {len(d):,}, {'+' if pos > len(d) else ''}{pos - len(d):,})")
