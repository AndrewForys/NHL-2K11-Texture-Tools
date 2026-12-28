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
  logo_<name>    : one 256x256 CI8 texture (9 mips) followed by its 512-byte palette. The image is converted to a
                   256-colour palette (RGB5A3, alpha kept in 8 steps) and the palette is rewritten. An image that
                   already has 256 colours or fewer (such as an exported logo you only retouched) is stored as is.
Images must be exactly the size --list shows. Mip levels are regenerated from your image (box filter).
Needs iff2k.py and cmpr.py in the same folder, plus numpy and Pillow.
"""
import os, struct, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
# load iff2k's functions; works with the old iff2k.py (bare main() at the end) and the new one (if __name__ == '__main__': guard)
exec(open(os.path.join(here, 'iff2k.py')).read().replace("\nmain()\n", "\n").replace("\nif __name__ == '__main__':\n    main()", "\n"))
import numpy as np
from PIL import Image
from cmpr import encode_cmpr, level_size, level_bytes, survey as cmpr_survey, FMT, _palette

def levels_bytes(w, h, n):
    return sum(level_size(max(1, w >> i), max(1, h >> i)) for i in range(n))

def ci8_bytes(w, h, n):
    return sum(level_bytes(9, max(1, w >> i), max(1, h >> i)) for i in range(n))

def layout(n, data):
    """list of (offset, width, height, mips, format) for the texture section of length n, or None.
    format is 14 (CMPR) or 9 (CI8, one texture plus its 512-byte palette)."""
    if n == levels_bytes(1024, 1024, 11): return [(0, 1024, 1024, 11, 14)]
    t = levels_bytes(1024, 1024, 6)
    if n == 2 * t: return [(0, 1024, 1024, 6, 14), (t, 1024, 1024, 6, 14)]
    if n == 2 * t + 131072: return [(0, 1024, 1024, 6, 14), (t, 1024, 1024, 6, 14)]
    # any other file (ice, logos ...): take the textures from the display list; CMPR, or a single CI8 with its palette
    res = cmpr_survey(data)
    if not res['textures'] or len(res['raw']) != n: return None
    if all(f == 14 for f, *_ in res['textures']):
        return [(off, w, h, m, 14) for f, w, h, m, off in res['textures']]
    if len(res['textures']) == 1 and res['textures'][0][0] == 9 and res.get('extra') == 512:
        f, w, h, m, off = res['textures'][0]
        return [(off, w, h, m, 9)]
    return None

def encode_chain(img, w, h, mips):
    out = bytearray()
    for i in range(mips):
        s, t = max(1, w >> i), max(1, h >> i)
        lv = img if (s, t) == img.size else img.resize((s, t), Image.BOX)
        out += encode_cmpr(np.asarray(lv.convert('RGBA'), dtype=np.uint8), s, t)
    return bytes(out)

def rgb5a3(rgba):
    """(n,4) uint8 RGBA -> (n,) uint16 RGB5A3 words (opaque colours use the 5-5-5 form, others 3-bit alpha + 4-4-4)."""
    r, g, b, a = (rgba[:, i].astype(np.int32) for i in range(4))
    opaque = a >= 0xF0
    o = 0x8000 | (((r * 31 + 127) // 255) << 10) | (((g * 31 + 127) // 255) << 5) | ((b * 31 + 127) // 255)
    t = (((a * 7 + 127) // 255) << 12) | (((r * 15 + 127) // 255) << 8) | (((g * 15 + 127) // 255) << 4) | ((b * 15 + 127) // 255)
    return np.where(opaque, o, t).astype('>u2')

def make_palette(img):
    """(palette bytes (512), (256,4) decoded RGBA of the palette) for the top-level image."""
    px = np.asarray(img.convert('RGBA'), dtype=np.uint8).reshape(-1, 4)
    words = np.unique(rgb5a3(px))
    if len(words) > 256:                                          # too many colours: reduce with PIL, then keep its palette
        q = img.convert('RGBA').quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        pal = np.frombuffer(bytes(q.getpalette('RGBA')[:1024]), np.uint8).reshape(-1, 4)
        words = np.unique(rgb5a3(pal))
    words = np.concatenate([words, np.full(256 - len(words), words[-1], '>u2')]).astype('>u2')
    data = words.tobytes()
    return data, _palette(data, 256, 'RGB5A3')

def ci8_level(img, s, t, deco):
    """One mip level as CI8 tile data (8x4 tiles) using the nearest colour in the decoded palette."""
    lv = img if (s, t) == img.size else img.resize((s, t), Image.BOX)
    px = np.asarray(lv.convert('RGBA'), dtype=np.int32).reshape(-1, 4)
    pal = deco.astype(np.int32)
    idx = np.empty(len(px), np.uint8)
    for i in range(0, len(px), 4096):
        c = px[i:i + 4096]
        d = ((c[:, None, :3] - pal[None, :, :3]) ** 2).sum(-1) + 3 * (c[:, None, 3] - pal[None, :, 3]) ** 2
        idx[i:i + 4096] = d.argmin(1)
    idx = idx.reshape(t, s)
    th, tw = -(-t // 4), -(-s // 8)
    idx = np.pad(idx, ((0, th * 4 - t), (0, tw * 8 - s)), mode='edge')
    return idx.reshape(th, 4, tw, 8).transpose(0, 2, 1, 3).tobytes()

def encode_ci8(img, w, h, mips):
    """-> (image data for all mip levels, 512-byte palette)"""
    pal, deco = make_palette(img)
    out = b''.join(ci8_level(img, max(1, w >> i), max(1, h >> i), deco) for i in range(mips))
    return out, pal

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
    for i, (o, w, h, m, f) in enumerate(lay):
        n = levels_bytes(w, h, m) if f == 14 else ci8_bytes(w, h, m)
        print(f"tex{i}: offset {o:#x}, {w}x{h} {FMT[f][0]}, {m} mips, {n:,} bytes" + (" + 512-byte palette" if f == 9 else ""))
    tot = sum((levels_bytes(w, h, m) if f == 14 else ci8_bytes(w, h, m) + 512) for _, w, h, m, f in lay)
    if len(raw) > tot: print(f"extra block: {len(raw) - tot:,} bytes (kept as is)")
    sys.exit()
newp, *jobs = rest
for j in jobs:
    i, png = j.split('=', 1); i = int(i)
    o, w, h, m, f = lay[i]
    img = Image.open(png).convert('RGBA')
    if img.size != (w, h): sys.exit(f"{png} is {img.size[0]}x{img.size[1]}; tex{i} needs {w}x{h}")
    if f == 14:
        enc = encode_chain(img, w, h, m); assert len(enc) == levels_bytes(w, h, m)
        raw[o:o + len(enc)] = enc
    else:
        enc, pal = encode_ci8(img, w, h, m); assert len(enc) == ci8_bytes(w, h, m) and len(pal) == 512
        raw[o:o + len(enc)] = enc
        raw[o + len(enc):o + len(enc) + 512] = pal
        enc = enc + pal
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
