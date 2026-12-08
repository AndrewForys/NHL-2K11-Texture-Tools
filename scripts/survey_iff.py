#!/usr/bin/env python3
"""Survey the textures inside NHL 2K11 .iff files: find each texture's format and size, optionally render PNGs.

Usage:
  python survey_iff.py files   OUTDIR FILE.iff [FILE2.iff ...] [--png] [--sheet]
  python survey_iff.py archive CSV 0A 0B OUTDIR PATTERN [PATTERN ...] [--png] [--sheet] [--maxsize BYTES]

  files    works on .iff files you already extracted.
  archive  reads entries straight from 0A/0B (use '-' for 0B). PATTERN matches the entry name without ".iff"
           (wildcards * ? [..] allowed, e.g. "logo_*"), or an 8-digit CRC. Use "*" for everything,
           including the unnamed entries (they are listed by CRC). Quote patterns.
  --png    write every texture's top level to OUTDIR/<name>_texN.png
  --sheet  write contact sheets OUTDIR/sheet_000.png, ... (thumbnails labeled with the name and texture number)
  --maxsize skip entries larger than this (default 20,000,000)

Always writes OUTDIR/survey.csv: one row per entry with the sections, the textures found
("1024x1024 CMPR 6mip; 256x256 RGB5A3 1mip") and how the layout was determined:
  bp        read from the GX display list in the file (reliable)
  bp+extra  the display list's textures fit but bytes are left over at the end (see extra_bytes)
  guess  no display list match; size/format guessed from the section length (check the PNG by eye)
  none   no texture-sized section found, or nothing matched (not an image file, or an unknown layout)

How it works: the small section of an .iff is a GX display list. Its BP register writes (0x88-0x8B / 0xA8-0xAB =
TX_SETIMAGE0, 0x84-0x87 / 0xA4-0xA7 = TX_SETMODE1) give each texture's width, height, format and mip count. The big
section holds the texture data back to back. Needs iff2k.py and cmpr.py in the same folder, plus numpy and Pillow.
"""
import csv, fnmatch, itertools, math, os, struct, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import numpy as np
from cmpr import FMT, decode_texture as decode, level_bytes, tex_bytes, survey
from PIL import Image, ImageDraw

def describe_specs(res):
    return '; '.join(f"{w}x{h} {FMT[f][0]} {m}mip" for f, w, h, m in res.get('specs', []))

def describe(res):
    return '; '.join(f"{w}x{h} {FMT[f][0]} {m}mip" for f, w, h, m, _ in res['textures'])

# ---------------------------------------------------------------- driver
def to_image(res, k):
    f, w, h, m, off = res['textures'][k]
    return Image.fromarray(decode(f, res['raw'][off:off + level_bytes(f, w, h)], w, h, res.get('palette')), 'RGBA')

def flat(im):
    bg = Image.new('RGBA', im.size, (110, 110, 110, 255)); bg.alpha_composite(im); return bg.convert('RGB')

class Sheet:
    def __init__(self, outdir, cols=8, rows=6, tile=128):
        self.outdir, self.cols, self.rows, self.tile, self.items, self.n = outdir, cols, rows, tile, [], 0
    def add(self, label, im):
        self.items.append((label, flat(im)));
        if len(self.items) == self.cols * self.rows: self.flush()
    def flush(self):
        if not self.items: return
        t = self.tile; sheet = Image.new('RGB', (self.cols * t, self.rows * (t + 14)), (30, 30, 30)); d = ImageDraw.Draw(sheet)
        for i, (label, im) in enumerate(self.items):
            x, y = (i % self.cols) * t, (i // self.cols) * (t + 14)
            r = min(t / im.width, t / im.height); th = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))))
            sheet.paste(th, (x, y)); d.text((x + 2, y + t + 1), label[:t // 6], fill=(230, 230, 230))
        sheet.save(os.path.join(self.outdir, f'sheet_{self.n:03d}.png')); self.n += 1; self.items = []

def run(entries, outdir, png, sheet_on):
    os.makedirs(outdir, exist_ok=True)
    sheet = Sheet(outdir) if sheet_on else None
    out = csv.writer(open(os.path.join(outdir, 'survey.csv'), 'w', newline=''), lineterminator='\n')
    out.writerow(['name', 'crc32', 'size', 'sections', 'layout', 'textures', 'extra_bytes', 'display_list_says', 'note'])
    for name, crc, data in entries:
        res = survey(data); note = res.get('note', '')
        label = name or crc
        if res['how'] == 'none' and res.get('specs'): note = note or f"display list lists {len(res['specs'])} texture(s) that do not fit the data"
        out.writerow([name, crc, len(data), '/'.join(map(str, res['sections'])), res['how'], describe(res), res.get('extra', ''), describe_specs(res), note])
        print(f"{label}: {res['how']}  {describe(res) or note or '-'}" + (f"  (+{res['extra']} B unexplained)" if res.get('extra') else '') +
              (f"  [display list: {describe_specs(res)}]" if res['how'] in ('none', 'guess') and res.get('specs') else ''))
        for k in range(len(res['textures'])):
            try:
                if png or sheet:
                    im = to_image(res, k)
                    if png: im.save(os.path.join(outdir, f"{os.path.splitext(label)[0]}_tex{k}.png"))
                    if sheet: sheet.add(f"{os.path.splitext(label)[0]}#{k}", im)
            except Exception as e:
                print(f"  tex{k}: could not render ({e})")
    if sheet: sheet.flush()

def main_cli():
    a = sys.argv[1:]
    flags = {x for x in a if x in ('--png', '--sheet')}
    maxsize = 20_000_000
    if '--maxsize' in a:
        i = a.index('--maxsize'); maxsize = int(a[i + 1]); del a[i:i + 2]
    a = [x for x in a if x not in ('--png', '--sheet')]
    if len(a) < 3 or a[0] not in ('files', 'archive'): print(__doc__); sys.exit(1)
    png, sheet = '--png' in flags, '--sheet' in flags
    if a[0] == 'files':
        outdir, files = a[1], a[2:]
        run(((os.path.basename(f), '', open(f, 'rb').read()) for f in files), outdir, png, sheet); return
    csv_path, a_path, b_path, outdir, *pats = a[1:]
    A_SIZE = 0x7FF00000
    rows = list(csv.DictReader(open(csv_path)))
    def read(off, size):
        o = b''
        if off < A_SIZE:
            with open(a_path, 'rb') as f: f.seek(off); o = f.read(min(size, A_SIZE - off))
        if len(o) < size and b_path != '-':
            with open(b_path, 'rb') as f: f.seek(max(0, off - A_SIZE)); o += f.read(size - len(o))
        return o
    def gen():
        seen = set()
        for r in rows:
            if r['crc32'] in seen or int(r['size']) > maxsize: continue
            nm = r['name'][:-4].lower() if r['name'].lower().endswith('.iff') else r['name'].lower()
            if any(fnmatch.fnmatchcase(nm if nm else r['crc32'], p.lower().removesuffix('.iff')) or r['crc32'] == p.lower() for p in pats):
                seen.add(r['crc32'])
                yield r['name'], r['crc32'], read(int(r['archive_offset'], 16), int(r['size']))
    run(gen(), outdir, png, sheet)

if __name__ == '__main__':
    main_cli()
