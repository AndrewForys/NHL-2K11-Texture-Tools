#!/usr/bin/env python3
"""Render the CMPR textures in a jersey .iff to PNG (best-effort guess from section size).

Usage: python3 render_iff.py [--auto] FILE.iff [FILE2.iff ...]
  --auto  handle any texture file, not just jerseys: width, height, format (CMPR, RGB5A3, IA8, I4, ...) and the number
          of textures are read from the file's GX display list (see survey_iff.py) instead of assuming 1024x1024 CMPR.
          Use it for logos, ice, arena, goalie gear etc. Output names and the stdout line are the same as without it.
Writes FILE_tex0.png, FILE_tex1.png ... one directory ABOVE each input
(e.g. export/iff_files/x.iff -> export/x_tex0.png).

Machine-readable result: for every input file one tab-separated line is printed on STDOUT:
    <file><TAB><number of PNGs written><TAB><png path 1><TAB><png path 2> ...
Human-readable progress goes to STDERR, so a wrapper can read stdout only
(subprocess.run(..., capture_output=True, text=True).stdout).
Needs iff2k.py, cmpr.py (same folder) and Pillow (pip install pillow).
"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
exec(open(os.path.join(here, 'iff2k.py')).read().replace("\nmain()\n", "\n"))
from cmpr import decode_cmpr
from PIL import Image

def log(*a): print(*a, file=sys.stderr)

AUTO = '--auto' in sys.argv
args = [a for a in sys.argv[1:] if a != '--auto']
if AUTO:
    import survey_iff                       # same folder; decodes any GX format with numpy

def dim_for(n):
    for w in (1024, 512, 256, 128, 64):
        if n >= w * w // 2: return w
    return 0

for path in args:
    written = []
    try:
        d = open(path, 'rb').read()
        if AUTO:
            res = survey_iff.survey(d)
            parent = os.path.dirname(os.path.dirname(os.path.abspath(path)))
            base = os.path.join(parent, os.path.splitext(os.path.basename(path))[0])
            log(f"{path}: layout {res['how']}")
            if not res['textures']: log('  no texture found')
            for k, (f, w, h, m, off) in enumerate(res['textures']):
                out = f"{base}_tex{k}.png"; survey_iff.to_image(res, k).save(out); written.append(out)
                log(f"  wrote {out} ({w}x{h} {survey_iff.FMT[f][0]})")
            print('\t'.join([path, str(len(written)), *written])); continue
        secs = sections(d)
        raw = max((s[3] for s in secs), key=len)          # the big texture section
        parent = os.path.dirname(os.path.dirname(os.path.abspath(path)))
        base = os.path.join(parent, os.path.splitext(os.path.basename(path))[0])
        log(f"{path}: texture section {len(raw):,} bytes")
        offs = [0]
        if len(raw) >= 698880 + 524288: offs.append(698880)   # second 1024 texture (6 mips each)
        for k, o in enumerate(offs):
            w = dim_for(len(raw) - o)
            if not w: log('  too small to render'); continue
            img = Image.frombytes('RGBA', (w, w), decode_cmpr(raw[o:o + w * w // 2], w, w))
            out = f"{base}_tex{k}.png"; img.save(out); written.append(out); log(f"  wrote {out} ({w}x{w})")
    except Exception as e:
        log(f"{path}: could not render ({e})")
    print('\t'.join([path, str(len(written)), *written]))
