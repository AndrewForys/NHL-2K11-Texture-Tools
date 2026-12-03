#!/usr/bin/env python3
"""Render the CMPR textures in a jersey .iff to PNG (best-effort guess from section size).
Usage: python3 render_iff.py FILE.iff [FILE2.iff ...]     -> writes FILE_tex0.png, FILE_tex1.png ... next to each input
Needs iff2k.py, cmpr.py (same folder) and Pillow (pip install pillow).
"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
exec(open(os.path.join(here, 'iff2k.py')).read().replace("\nmain()\n", "\n"))
from cmpr import decode_cmpr
from PIL import Image

def dim_for(n):
    for w in (1024, 512, 256, 128, 64):
        if n >= w * w // 2: return w
    return 0

for path in sys.argv[1:]:
    d = open(path, 'rb').read()
    secs = sections(d)
    raw = max((s[3] for s in secs), key=len)          # the big texture section
    base = os.path.splitext(path)[0]
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    output_base = os.path.join(output_dir, os.path.basename(base))
    print(f"{path}: texture section {len(raw):,} bytes")
    offs = [0]
    if len(raw) >= 698880 + 524288: offs.append(698880)   # second 1024 texture (6 mips each)
    for k, o in enumerate(offs):
        w = dim_for(len(raw) - o)
        if not w: print('  too small to render'); continue
        img = Image.frombytes('RGBA', (w, w), decode_cmpr(raw[o:o + w * w // 2], w, w))
        output_path = f"{output_base}_tex{k}.png"
        img.save(output_path); print(f"  wrote {output_path} ({w}x{w})")
