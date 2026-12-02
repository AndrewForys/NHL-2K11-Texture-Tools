#!/usr/bin/env python3
"""NHL 2K11 (Wii) .iff tool: unpack / repack the LZ-compressed sections.

  python3 iff2k.py info   FILE.iff
  python3 iff2k.py unpack FILE.iff OUTDIR      -> OUTDIR/sec0.bin, sec1.bin ... (decompressed) + layout.json
  python3 iff2k.py pack   FILE.iff OUTDIR NEW.iff   -> rebuild from OUTDIR/secN.bin (sizes may change)
Compression: flag byte (LSB first, 1=match). Literal = 1 byte. Match = 16-bit big-endian
x: length = (x>>B)+3, distance = x & (2^B-1), where B is the 'param' field (9..13) in the section sub-header.
"""
import struct, sys, os, json

def decompress(st, outsize, B=13):
    out = bytearray(); i = 0; n = len(st)
    while len(out) < outsize and i < n:
        fl = st[i]; i += 1
        for b in range(8):
            if len(out) >= outsize or i >= n: break
            if (fl >> b) & 1:
                x = (st[i] << 8) | st[i+1]; i += 2
                ln = (x >> B) + 3; d = x & ((1 << B) - 1)
                for _ in range(ln): out.append(out[-d])
            else:
                out.append(st[i]); i += 1
    return bytes(out)

def decompress_strict(st, outsize, B=13):
    """Like decompress, but refuses overlapping matches (distance < length): the game's own streams never use them."""
    out = bytearray(); i = 0; n = len(st)
    while len(out) < outsize and i < n:
        fl = st[i]; i += 1
        for b in range(8):
            if len(out) >= outsize or i >= n: break
            if (fl >> b) & 1:
                x = (st[i] << 8) | st[i+1]; i += 2
                ln = (x >> B) + 3; d = x & ((1 << B) - 1)
                assert d >= ln and d <= len(out), 'overlapping/invalid match'
                out += out[len(out) - d:len(out) - d + ln]
            else:
                out.append(st[i]); i += 1
    return bytes(out)

def compress(data, B=13, depth=256):
    """Optimal-parse LZ (cost model: literal 9 bits, match 17 bits). Smaller than the game's own encoder."""
    n = len(data); maxlen = (1 << (16 - B)) + 2; maxd = (1 << B) - 1
    INF = 1 << 60
    cost = [INF] * (n + 2); cost[0] = 0
    blen = [1] * (n + 2); bdist = [0] * (n + 2)
    chains = {}
    for i in range(n):
        c = cost[i]
        if c + 9 < cost[i + 1]:
            cost[i + 1] = c + 9; blen[i + 1] = 1
        if i + 3 <= n:
            key = data[i:i + 3]
            lst = chains.get(key)
            if lst is None:
                chains[key] = [i]
            else:
                bestl = 2; c17 = c + 17; tries = 0
                for p in reversed(lst):
                    d = i - p
                    if d > maxd or tries >= depth: break
                    if d <= bestl: continue             # the game's own streams never overlap: need distance >= length
                    tries += 1
                    if i + bestl >= n: break
                    if data[p + bestl] != data[i + bestl]: continue   # cannot beat the current best length
                    glim = min(maxlen, n - i)
                    lim = min(glim, d)                  # no overlapping matches (distance >= length)
                    if data[p:p + lim] == data[i:i + lim]: l = lim
                    else:
                        l = 3
                        while l < lim and data[p + l] == data[i + l]: l += 1
                    if l > bestl:
                        for k in range(bestl + 1, l + 1):
                            if c17 < cost[i + k]:
                                cost[i + k] = c17; blen[i + k] = k; bdist[i + k] = d
                        bestl = l
                        if l == glim: break
                lst.append(i)
                if len(lst) > 4 * depth: del lst[:2 * depth]
    items = []; i = n
    while i > 0:
        l = blen[i]; items.append((l, bdist[i] if l >= 3 else 0)); i -= l
    items.reverse()
    out = bytearray(); pos = 0; k = 0
    while k < len(items):
        flagpos = len(out); out.append(0)
        for bit in range(8):
            if k >= len(items): break
            l, d = items[k]; k += 1
            if l == 1:
                out.append(data[pos]); pos += 1
            else:
                x = ((l - 3) << B) | d
                out += bytes((x >> 8, x & 255)); out[flagpos] |= 1 << bit; pos += l
    return bytes(out)

def parse(d):
    magic, hsz, fsz = struct.unpack('>III', d[:12])
    recs = []
    o = 0x20
    while o + 32 <= hsz and struct.unpack('>I', d[o:o+4])[0] in (0xbb05a9c1, 0x411536d5):
        pid, pid2, al, dsz = struct.unpack('>IIII', d[o:o+16])
        sid, off, ln, z = struct.unpack('>IIII', d[o+16:o+32])
        recs.append(dict(pool=pid, align=al, dsize=dsz, secid=sid, off=off, len=ln, rec_off=o))
        o += 32
    return hsz, fsz, recs

def sections(d):
    hsz, fsz, recs = parse(d)
    res = []
    for r in recs:
        s = d[r['off']:r['off'] + r['len']]
        magic, dsz, csz, sid, par = struct.unpack('>IIIII', s[:20])
        assert magic == 0x0e4837c3, hex(magic)
        raw = decompress(s[20:], dsz, par)
        assert len(raw) == dsz, (len(raw), dsz)
        res.append((r, par, sid, raw))
    return res

def main():
    cmd = sys.argv[1]; d = open(sys.argv[2], 'rb').read()
    if cmd in ('info', 'unpack'):
        secs = sections(d)
        for k, (r, par, sid, raw) in enumerate(secs):
            print(f"sec{k}: pool={r['pool']:08x} dsize={len(raw):#x} secid={sid} param={par} file_off={r['off']:#x} complen={r['len']:#x}")
            if cmd == 'unpack':
                os.makedirs(sys.argv[3], exist_ok=True)
                open(os.path.join(sys.argv[3], f'sec{k}.bin'), 'wb').write(raw)
    elif cmd == 'pack':
        outdir, newp = sys.argv[3], sys.argv[4]
        hsz, fsz, recs = parse(d)
        hdr = bytearray(d[:hsz]); body = bytearray()
        pos = hsz
        # preserve original order/ordering and 16-byte-ish alignment padding found in the source
        for k, r in enumerate(recs):
            old = d[r['off']:r['off'] + 20]
            magic, dsz, csz, sid, par = struct.unpack('>IIIII', old)
            raw = open(os.path.join(outdir, f'sec{k}.bin'), 'rb').read()
            origsec = d[r['off']:r['off'] + r['len']]
            if decompress(origsec[20:], dsz, par) == raw:
                sec = origsec                                   # unchanged: keep the original bytes exactly
            else:
                comp = compress(raw, par)
                assert decompress_strict(comp, len(raw), par) == raw
                sec = struct.pack('>IIIII', magic, len(raw), len(comp) + 20, sid, par) + comp
            # sub-header csz = whole section length (stream + 20-byte sub-header), as in the originals
            struct.pack_into('>I', hdr, r['rec_off'] + 12, len(raw))      # pool record decompressed size
            struct.pack_into('>I', hdr, r['rec_off'] + 20, pos)           # section offset
            struct.pack_into('>I', hdr, r['rec_off'] + 24, len(sec))      # section length
            body += sec; pos += len(sec)
        struct.pack_into('>I', hdr, 8, pos)
        open(newp, 'wb').write(bytes(hdr) + bytes(body))
        print('wrote', newp, pos, 'bytes')
main()
