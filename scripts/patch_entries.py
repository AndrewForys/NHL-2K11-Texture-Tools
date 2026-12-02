#!/usr/bin/env python3
"""Copy the contents of one NHL 2K11 archive entry over another, in place, inside 0A.

Usage:
  python patch_entries.py nhl2k11_table.csv 0A copy SRC DST [SRC DST ...]   # apply (dry-run first with --dry)
  python patch_entries.py nhl2k11_table.csv 0A undo                          # restore from patch_undo/

SRC is an entry name from the CSV (".iff" optional) or the path of a file on disk; DST is an entry name. Only entries entirely inside 0A are supported.
Rules: the new content must fit in the destination's slot (the gap to the next entry). The destination's
size field in the file table is updated to the new size. Everything overwritten is saved in ./patch_undo/
so 'undo' puts it back exactly. Work on the extracted copy of 0A, not your only copy.
"""
import csv, json, os, struct, sys

A_SIZE = 0x7FF00000
TABLE0 = 0xA8          # file table starts here: 16 bytes per entry (zero, size, crc, offset)
UNDO = 'patch_undo'

def load(csv_path):
    rows = list(csv.DictReader(open(csv_path)))
    for r in rows:
        r['off'] = int(r['archive_offset'], 16); r['sz'] = int(r['size']); r['idx'] = int(r['table_index'])
    srt = sorted(rows, key=lambda r: r['off'])
    for k, r in enumerate(srt):
        nxt = srt[k + 1]['off'] if k + 1 < len(srt) else A_SIZE
        r['slot'] = nxt - r['off']
    return rows

def by_name(rows, name):
    name = name.lower() if name.lower().endswith('.iff') else name.lower() + '.iff'
    hit = [r for r in rows if r['name'].lower() == name]
    if not hit: sys.exit(f"no entry named {name} in the CSV")
    r = hit[0]
    if r['off'] + r['slot'] > A_SIZE: sys.exit(f"{name} is not entirely inside 0A; not supported")
    return r

def check_0a(f, path):
    f.seek(0, 2)
    if f.tell() != A_SIZE: sys.exit(f"{path} is {f.tell():#x} bytes; expected {A_SIZE:#x} (is this really 0A?)")
    f.seek(0)
    if f.read(4) != bytes.fromhex('aa00b3bf'): sys.exit("0A magic not found; wrong file")

def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    if dry: a.remove('--dry')
    csv_path, a_path, cmd, *pairs = a
    rows = load(csv_path)
    if cmd == 'undo':
        man = json.load(open(f'{UNDO}/manifest.json'))
        with open(a_path, 'r+b') as f:
            check_0a(f, a_path)
            for m in reversed(man):
                f.seek(m['off']); f.write(open(f"{UNDO}/{m['file']}", 'rb').read())
                f.seek(TABLE0 + m['idx'] * 16 + 4); f.write(struct.pack('>I', m['old_size']))
        print(f"restored {len(man)} entries"); return
    if cmd != 'copy' or len(pairs) % 2 or not pairs: sys.exit(__doc__)
    plan = []
    for s, d in zip(pairs[::2], pairs[1::2]):
        S = dict(name=s, file=s, sz=os.path.getsize(s)) if os.path.isfile(s) else by_name(rows, s)
        D = by_name(rows, d)
        ok = S['sz'] <= D['slot']
        print(f"{S['name']} ({S['sz']:,} B) -> {D['name']} (slot {D['slot']:,} B, now {D['sz']:,} B): {'fits' if ok else 'DOES NOT FIT'}")
        if not ok: sys.exit("nothing written")
        plan.append((S, D))
    if dry: print("dry run only; nothing written"); return
    os.makedirs(UNDO, exist_ok=True)
    if os.path.exists(f'{UNDO}/manifest.json'): sys.exit(f"{UNDO}/manifest.json exists: run 'undo' first so the saved originals aren't lost")
    man = []
    with open(a_path, 'r+b') as f:
        check_0a(f, a_path)
        for n, (S, D) in enumerate(plan):
            # sanity: table entry must match the CSV
            f.seek(TABLE0 + D['idx'] * 16); z, sz, crc, off = struct.unpack('>IIII', f.read(16))
            if f'{crc:08x}' != D['crc32'] or off * 0x800 != D['off']: sys.exit(f"table entry for {D['name']} doesn't match the CSV; wrong 0A?")
            keep = max(D['sz'], S['sz'])
            f.seek(D['off']); old = f.read(keep)
            fn = f'undo_{n}.bin'; open(f'{UNDO}/{fn}', 'wb').write(old)
            man.append(dict(off=D['off'], idx=D['idx'], old_size=D['sz'], file=fn, name=D['name']))
        json.dump(man, open(f'{UNDO}/manifest.json', 'w'), indent=1)
        for S, D in plan:
            if 'file' in S: data = open(S['file'], 'rb').read()
            else: f.seek(S['off']); data = f.read(S['sz'])
            f.seek(D['off']); f.write(data)
            f.seek(TABLE0 + D['idx'] * 16 + 4); f.write(struct.pack('>I', S['sz']))
    print(f"patched {len(plan)} entries; originals saved in {UNDO}/")

main()
