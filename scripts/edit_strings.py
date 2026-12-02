#!/usr/bin/env python3
"""Rename in-game text inside an NHL 2K11 .iff (e.g. roster.iff / droster.iff jersey names).

Usage: python3 edit_strings.py IN.iff OUT.iff "OLD=NEW" ["OLD2=NEW2" ...]
  OLD must match a whole UTF-16BE string in the file (exactly one place), NEW must be the same length or shorter
  (the string pool is packed, so a longer string would overwrite its neighbour). The leftover space is zero-filled.
Then the file is recompressed. Needs iff2k.py in the same folder.
"""
import os, struct, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'iff2k.py')).read().replace("\nmain()\n", "\n")
exec(src)

inp, outp, *edits = sys.argv[1:]
d = open(inp, 'rb').read()
hsz, fsz, recs = parse(d)
secs = sections(d)
raws = [bytearray(s[3]) for s in secs]
for e in edits:
    old, new = e.split('=', 1)
    if len(new) > len(old): sys.exit(f"'{new}' is longer than '{old}' ({len(new)} > {len(old)}); shorten it")
    needle = b'\0\0' + old.encode('utf-16-be') + b'\0\0'
    found = [(k, i + 2) for k, r in enumerate(raws) for i in range(len(r)) if r.startswith(needle, i)] if len(raws) < 3 else []
    if len(found) != 1: sys.exit(f"'{old}' matched {len(found)} places (need exactly 1)")
    k, i = found[0]
    slot = len(old) * 2
    raws[k][i:i + slot] = new.encode('utf-16-be').ljust(slot, b'\0')
    print(f"sec{k} +{i:#x}: '{old}' -> '{new}'")

hdr = bytearray(d[:hsz]); body = bytearray(); pos = hsz
for k, r in enumerate(recs):
    magic, dsz, csz, sid, par = struct.unpack('>IIIII', d[r['off']:r['off'] + 20])
    origsec = d[r['off']:r['off'] + r['len']]
    if bytes(raws[k]) == secs[k][3]:
        sec = origsec                                           # unchanged section: keep the original bytes exactly
    else:
        comp = compress(bytes(raws[k]), par)
        assert decompress_strict(comp, len(raws[k]), par) == bytes(raws[k])
        sec = struct.pack('>IIIII', magic, len(raws[k]), len(comp) + 20, sid, par) + comp
    struct.pack_into('>I', hdr, r['rec_off'] + 20, pos)
    struct.pack_into('>I', hdr, r['rec_off'] + 24, len(sec))
    body += sec; pos += len(sec)
struct.pack_into('>I', hdr, 8, pos)
open(outp, 'wb').write(bytes(hdr) + bytes(body))
print(f"wrote {outp}: {pos:,} bytes (original {len(d):,})")
