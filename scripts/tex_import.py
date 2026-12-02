#!/usr/bin/env python3
"""Put edited PNG textures back into an NHL 2K11 jersey .iff.

Usage:
  python3 tex_import.py ORIG.iff NEW.iff 0=image0.png [1=image1.png]
  python3 tex_import.py ORIG.iff --list            # show the texture layout of a file

Texture numbers (as written by render_iff.py: _tex0, _tex1):
  base file      : tex0 = 1024x1024 CMPR, 11 mip levels
  frontend / main: tex0 = 1024x1024 CMPR (6 mips), tex1 = 1024x1024 CMPR (6 mips)
  main file only : an extra 131,072-byte block after tex1 is copied through untouched.
Images must be 1024x1024. Mip levels are regenerated from your image (box filter).
Needs iff2k.py and cmpr.py in the same folder, plus numpy and Pillow.
"""
import os, struct, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
exec(open(os.path.join(here, 'iff2k.py')).read().replace("\nmain()\n", "\n"))
import numpy as np
from PIL import Image
from cmpr import encode_cmpr, level_size

def levels_bytes(w, n):
    return sum(level_size(max(1, w >> i), max(1, w >> i)) for i in range(n))

def layout(n):
    """list of (offset, width, mips) for the texture section of length n, or None."""
    if n == levels_bytes(1024, 11): return [(0, 1024, 11)]
    t = levels_bytes(1024, 6)
    if n == 2 * t: return [(0, 1024, 6), (t, 1024, 6)]
    if n == 2 * t + 131072: return [(0, 1024, 6), (t, 1024, 6)]
    return None

def encode_chain(img, w, mips):
    out = bytearray()
    for i in range(mips):
        s = max(1, w >> i)
        lv = img if s == img.width else img.resize((s, s), Image.BOX)
        out += encode_cmpr(np.asarray(lv.convert('RGBA'), dtype=np.uint8), s, s)
    return bytes(out)

orig, *rest = sys.argv[1:]
d = open(orig, 'rb').read()
hsz, fsz, recs = parse(d)
secs = sections(d)
k = max(range(len(secs)), key=lambda i: len(secs[i][3]))
raw = bytearray(secs[k][3]); lay = layout(len(raw))
if lay is None: sys.exit(f"unsupported texture section size {len(raw):,}; not changed")
if rest == ['--list']:
    for i, (o, w, m) in enumerate(lay): print(f"tex{i}: offset {o:#x}, {w}x{w}, {m} mips, {levels_bytes(w, m):,} bytes")
    if len(raw) > sum(levels_bytes(w, m) for _, w, m in lay): print(f"extra block: {len(raw) - sum(levels_bytes(w, m) for _, w, m in lay):,} bytes (kept as is)")
    sys.exit()
newp, *jobs = rest
for j in jobs:
    i, png = j.split('=', 1); i = int(i)
    o, w, m = lay[i]
    img = Image.open(png).convert('RGBA')
    if img.size != (w, w): sys.exit(f"{png} is {img.size}; tex{i} needs {w}x{w}")
    enc = encode_chain(img, w, m); assert len(enc) == levels_bytes(w, m)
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
