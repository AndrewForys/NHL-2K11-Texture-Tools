#!/usr/bin/env python3
"""Export / import a CMPR texture at a known position inside an .iff (for files whose layout the survey can't solve,
such as rink_<team>.iff). Positions come from find_cmpr_png.py (section number and byte offset).

Usage:
  python tex_region.py export FILE.iff SECTION OFFSET:WxH:MIPS=OUT.png [OFFSET:WxH:MIPS=OUT.png ...]
  python tex_region.py import ORIG.iff NEW.iff SECTION OFFSET:WxH:MIPS=IN.png [OFFSET:WxH:MIPS=IN.png ...]

  SECTION  section number inside the .iff (find_cmpr_png prints it)
  OFFSET   byte offset inside that section, e.g. 0x6bb80
  WxH      texture size, e.g. 256x256        MIPS  number of mip levels (9 for the rink ad textures)
  import   re-encodes the PNG (must be exactly WxH) with freshly generated mips and writes it over the old data;
           every other byte, and every section that doesn't change, is kept exactly as it was.
Rink ad textures (identical in every rink_<team>.iff):   0x6bb80:256x256:9    0x94640:128x256:9
Needs iff2k.py and cmpr.py in the same folder, plus numpy and Pillow."""
import os, struct, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import numpy as np
from PIL import Image
import cmpr
ns = cmpr._iff2k()                                   # loads iff2k.py (old or new version) without running its main()
parse, sections, compress, decompress_strict = ns['parse'], ns['sections'], ns['compress'], ns['decompress_strict']

def spec(s):
    pos, png = s.split('=', 1)
    off, size, mips = pos.split(':'); w, h = size.lower().split('x')
    return int(off, 0), int(w), int(h), int(mips), png

def encode_chain(img, w, h, mips):
    out = bytearray()
    for i in range(mips):
        sw, sh = max(1, w >> i), max(1, h >> i)
        lv = img if (sw, sh) == img.size else img.resize((sw, sh), Image.BOX)
        out += cmpr.encode_cmpr(np.asarray(lv.convert('RGBA'), dtype=np.uint8), sw, sh)
    return bytes(out)

def main():
    a = sys.argv[1:]
    if len(a) < 4 or a[0] not in ('export', 'import'): sys.exit(__doc__)
    mode = a[0]
    if mode == 'export':
        path, sec, jobs = a[1], int(a[2]), [spec(s) for s in a[3:]]
        secs = sections(open(path, 'rb').read())
        raw = secs[sec][3]
        for off, w, h, mips, png in jobs:
            n = cmpr.level_bytes(14, w, h)
            if off + cmpr.tex_bytes(14, w, h, mips) > len(raw): sys.exit(f'{off:#x}: {w}x{h} with {mips} mips runs past the end of section {sec} ({len(raw):#x} bytes)')
            Image.fromarray(cmpr.decode_texture(14, raw[off:off + n], w, h), 'RGBA').save(png)
            print(f'{png}: {w}x{h} from section {sec} offset {off:#x}')
        return
    orig, newp, sec, jobs = a[1], a[2], int(a[3]), [spec(s) for s in a[4:]]
    d = open(orig, 'rb').read(); hsz, fsz, recs = parse(d); secs = sections(d)
    raws = [bytearray(s[3]) for s in secs]; raw = raws[sec]
    for off, w, h, mips, png in jobs:
        img = Image.open(png).convert('RGBA')
        if img.size != (w, h): sys.exit(f'{png} is {img.size[0]}x{img.size[1]}; this texture needs {w}x{h}')
        n = cmpr.tex_bytes(14, w, h, mips)
        if off + n > len(raw): sys.exit(f'{off:#x}: {w}x{h} with {mips} mips runs past the end of section {sec} ({len(raw):#x} bytes)')
        enc = encode_chain(img, w, h, mips); assert len(enc) == n
        raw[off:off + n] = enc
        print(f'{off:#x} <- {png} ({n:,} bytes)')
    hdr = bytearray(d[:hsz]); body = bytearray(); pos = hsz
    for i, r in enumerate(recs):
        magic, dsz, csz, sid, par = struct.unpack('>IIIII', d[r['off']:r['off'] + 20])
        origsec = d[r['off']:r['off'] + r['len']]
        if bytes(raws[i]) == secs[i][3]:
            sec_bytes = origsec                                       # unchanged section: original bytes, exactly
        else:
            comp = compress(bytes(raws[i]), par)
            assert decompress_strict(comp, len(raws[i]), par) == bytes(raws[i])
            sec_bytes = struct.pack('>IIIII', magic, len(raws[i]), len(comp) + 20, sid, par) + comp
        struct.pack_into('>I', hdr, r['rec_off'] + 20, pos); struct.pack_into('>I', hdr, r['rec_off'] + 24, len(sec_bytes))
        body += sec_bytes; pos += len(sec_bytes)
    struct.pack_into('>I', hdr, 8, pos)
    open(newp, 'wb').write(bytes(hdr) + bytes(body))
    print(f"wrote {newp}: {pos:,} bytes (original {len(d):,}, {'+' if pos > len(d) else ''}{pos - len(d):,})")

if __name__ == '__main__':
    main()
