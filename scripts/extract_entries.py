#!/usr/bin/env python3
"""Extract archive entries from 0A/0B into separate files, named from the CSV.

Usage: python extract_entries.py nhl2k11_table.csv 0A 0B OUTDIR NAME [NAME ...]
NAME is an entry name from the CSV (".iff" optional) or an 8-digit CRC. Use '-' for 0B if you only have 0A.
NAME may contain wildcards (* ? [..]), matched against the name without ".iff", e.g.  "uniform*_cgy_away"  gets a jersey's
main, base and frontend files. Quote it so your shell doesn't expand it.
"""
import csv, fnmatch, os, sys
csv_path, a_path, b_path, outdir, *names = sys.argv[1:]
A_SIZE = 0x7FF00000
rows = list(csv.DictReader(open(csv_path)))
os.makedirs(outdir, exist_ok=True)
def read(off, size):
    out = b''
    if off < A_SIZE:
        with open(a_path, 'rb') as f: f.seek(off); out = f.read(min(size, A_SIZE - off))
    if len(out) < size and b_path != '-':
        with open(b_path, 'rb') as f: f.seek(max(0, off - A_SIZE)); out += f.read(size - len(out))
    return out
todo = []
for n in names:
    key = n.lower(); key2 = key if key.endswith('.iff') else key + '.iff'
    if any(c in key for c in '*?['):
        pat = key[:-4] if key.endswith('.iff') else key
        hit = [r for r in rows if r['name'] and fnmatch.fnmatchcase(r['name'].lower()[:-4], pat)]
        if not hit: print(f"{n}: no entries match")
        todo += hit; continue
    hit = [r for r in rows if r['name'].lower() in (key, key2) or r['crc32'] == key]
    if not hit: print(f"{n}: not in table"); continue
    todo.append(hit[0])
seen = set()
for r in todo:
    if r['crc32'] in seen: continue
    seen.add(r['crc32'])
    data = read(int(r['archive_offset'], 16), int(r['size']))
    fn = os.path.join(outdir, r['name'] or (r['crc32'] + '.bin'))
    open(fn, 'wb').write(data)
    print(f"{fn}: {len(data):,} bytes" + ("" if len(data) == int(r['size']) else "  (SHORT READ - check your 0A/0B)"))
