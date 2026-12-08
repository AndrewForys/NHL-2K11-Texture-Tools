"""GX CMPR (DXT1-like) texture decode/encode for NHL 2K11 Wii textures.
Layout: 8x8 tiles, each = four 4x4 blocks in order (0,0),(4,0),(0,4),(4,4); block = 2x RGB565 + 4 index bytes
(top two bits = leftmost pixel). c0>c1: 4-colour palette; c0<=c1: 3 colours + transparent (index 3)."""
import struct
import numpy as np

def rgb565(v):
    r = (v >> 11) & 31; g = (v >> 5) & 63; b = v & 31
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))

def decode_cmpr(data, w, h):
    """Returns RGBA bytes."""
    img = bytearray(w * h * 4); p = 0
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for sb in range(4):
                bx = tx + (sb & 1) * 4; by = ty + (sb >> 1) * 4
                c0, c1 = struct.unpack('>HH', data[p:p + 4]); idx = data[p + 4:p + 8]; p += 8
                a = rgb565(c0); b = rgb565(c1)
                if c0 > c1:
                    pal = [a + (255,), b + (255,), tuple((2 * a[i] + b[i]) // 3 for i in range(3)) + (255,), tuple((a[i] + 2 * b[i]) // 3 for i in range(3)) + (255,)]
                else:
                    pal = [a + (255,), b + (255,), tuple((a[i] + b[i]) // 2 for i in range(3)) + (255,), (0, 0, 0, 0)]
                for y in range(4):
                    row = idx[y]
                    for x in range(4):
                        c = pal[(row >> (6 - 2 * x)) & 3]; o = ((by + y) * w + bx + x) * 4
                        img[o:o + 4] = bytes(c)
    return bytes(img)

def _exp565(c0, c1=None):
    pass

def _to565(rgb):            # rgb: (...,3) float 0..255 -> uint16 565 value
    r = np.clip(np.rint(rgb[..., 0] / 255 * 31), 0, 31).astype(np.uint16)
    g = np.clip(np.rint(rgb[..., 1] / 255 * 63), 0, 63).astype(np.uint16)
    b = np.clip(np.rint(rgb[..., 2] / 255 * 31), 0, 31).astype(np.uint16)
    return (r << 11) | (g << 5) | b

def _from565(v):            # uint16 -> (...,3) int expanded like the decoder
    v = v.astype(np.int32)
    r = (v >> 11) & 31; g = (v >> 5) & 63; b = v & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1)

def encode_cmpr(rgba, w, h):
    """rgba: uint8 array (h,w,4) (w,h multiples of 4; padded up to 8 internally). Returns CMPR bytes."""
    H = max(8, (h + 7) // 8 * 8); W = max(8, (w + 7) // 8 * 8)
    if (H, W) != (h, w):
        rgba = np.pad(rgba, ((0, H - h), (0, W - w), (0, 0)), mode='edge')
    px = rgba.reshape(H // 4, 4, W // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4).astype(np.float64)
    N = px.shape[0]
    rgb = px[:, :, :3]; opaque = px[:, :, 3] >= 128          # (N,16)
    has_t = ~opaque.all(1)
    wgt = opaque.astype(np.float64)
    cnt = np.maximum(wgt.sum(1), 1)[:, None]
    mean = (rgb * wgt[..., None]).sum(1) / cnt
    cen = (rgb - mean[:, None, :]) * wgt[..., None]
    cov = np.einsum('nki,nkj->nij', cen, cen)
    cov += np.eye(3) * 1e-6
    _, vec = np.linalg.eigh(cov)
    axis = vec[:, :, -1]                                      # principal axis (N,3)
    proj = np.einsum('nki,ni->nk', rgb - mean[:, None, :], axis)
    big = 1e9
    pmin = np.where(opaque, proj, big).min(1); pmax = np.where(opaque, proj, -big).max(1)
    pmin = np.where(pmin > pmax, 0, pmin); pmax = np.where(pmin > pmax, 0, pmax)
    e0 = mean + axis * pmax[:, None]; e1 = mean + axis * pmin[:, None]
    c0 = _to565(e0); c1 = _to565(e1)
    # ordering: opaque blocks need c0 > c1 (4-colour mode); transparent blocks need c0 <= c1
    swap = np.where(has_t, c0 > c1, c0 < c1)
    c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
    # equal endpoints in an opaque block would select 3-colour mode: nudge c1 down by one step if possible
    eq = (c0 == c1) & ~has_t
    c1 = np.where(eq & (c1 > 0), c1 - 1, c1)
    c0 = np.where(eq & (c1 == 0) & (c0 == 0), 1, c0)
    p0 = _from565(c0); p1 = _from565(c1)
    four = (c0 > c1)
    pal = np.zeros((N, 4, 3), np.int32)
    pal[:, 0] = p0; pal[:, 1] = p1
    pal[:, 2] = np.where(four[:, None], (2 * p0 + p1) // 3, (p0 + p1) // 2)
    pal[:, 3] = np.where(four[:, None], (p0 + 2 * p1) // 3, 0)
    d = ((rgb[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)    # (N,16,4)
    d[:, :, 3] = np.where(four[:, None], d[:, :, 3], big)          # no 4th colour in 3-colour mode
    idx = d.argmin(2)
    idx = np.where(~opaque, 3, idx)                                 # transparent pixels -> index 3 (only in 3-colour blocks)
    idx = idx.reshape(N, 4, 4).astype(np.uint8)
    rows = (idx[:, :, 0] << 6) | (idx[:, :, 1] << 4) | (idx[:, :, 2] << 2) | idx[:, :, 3]   # (N,4)
    blk = np.zeros((N, 8), np.uint8)
    blk[:, 0] = c0 >> 8; blk[:, 1] = c0 & 255; blk[:, 2] = c1 >> 8; blk[:, 3] = c1 & 255
    blk[:, 4:8] = rows
    blk = blk.reshape(H // 4, W // 4, 8).reshape(H // 8, 2, W // 8, 2, 8).transpose(0, 2, 1, 3, 4)
    return blk.reshape(-1).tobytes()

def level_size(w, h):
    return max(1, (w + 7) // 8) * max(1, (h + 7) // 8) * 32


# =====================================================================================================
# Generic texture support (any GX format and size, layout taken from the .iff's display list)
# Used by render_iff.py --auto, survey_iff.py, and callable directly from a wrapper:
#     import cmpr;  pngs = cmpr.render_textures("export/iff_files/logo_buf.iff")
# =====================================================================================================
import itertools, math, os, sys

def _iff2k():
    """iff2k.py runs main() when imported, so load it the way the other scripts do (cached)."""
    global _IFF2K
    try: return _IFF2K
    except NameError: pass
    here = os.path.dirname(os.path.abspath(__file__)); ns = {'__name__': 'iff2k_lib'}
    exec(open(os.path.join(here, 'iff2k.py')).read().replace("\nmain()\n", "\n"), ns)
    _IFF2K = ns; return ns

# format id -> (name, tile width, tile height, bytes per tile)
FMT = {0: ('I4', 8, 8, 32), 1: ('I8', 8, 4, 32), 2: ('IA4', 8, 4, 32), 3: ('IA8', 4, 4, 32),
       4: ('RGB565', 4, 4, 32), 5: ('RGB5A3', 4, 4, 32), 6: ('RGBA8', 4, 4, 64),
       8: ('CI4', 8, 8, 32), 9: ('CI8', 8, 4, 32), 10: ('CI14', 4, 4, 32), 14: ('CMPR', 8, 8, 32)}
GUESS_ORDER = [14, 5, 6, 3, 4, 1, 2, 0]

def level_bytes(fmt, w, h):
    _, bw, bh, tb = FMT[fmt]
    return -(-w // bw) * -(-h // bh) * tb

def tex_bytes(fmt, w, h, mips):
    total = 0
    for _ in range(mips):
        total += level_bytes(fmt, w, h); w = max(1, w // 2); h = max(1, h // 2)
    return total

# ---------------------------------------------------------------- decoders (numpy, top level only)
def _tiles16(b, w, h, bw, bh):
    tw, th = -(-w // bw), -(-h // bh)
    return np.frombuffer(b[:tw * th * bw * bh * 2], '>u2').reshape(th, tw, bh, bw).transpose(0, 2, 1, 3).reshape(th * bh, tw * bw)

def _tiles8(b, w, h, bw, bh):
    tw, th = -(-w // bw), -(-h // bh)
    return np.frombuffer(b[:tw * th * bw * bh], np.uint8).reshape(th, tw, bh, bw).transpose(0, 2, 1, 3).reshape(th * bh, tw * bw)

def _x(v, bits):
    v = v.astype(np.uint32); m = (1 << bits) - 1
    return ((v << (8 - bits)) | (v >> (2 * bits - 8))).astype(np.uint8) if bits < 8 else v.astype(np.uint8)

def _palette(pal, n, pal_fmt):
    """Palette bytes (big-endian 16-bit entries) -> (n,4) RGBA. pal_fmt: 'RGB5A3' (default), 'RGB565' or 'IA8'."""
    a = np.frombuffer(pal[:n * 2].ljust(n * 2, b'\0'), '>u2').astype(np.uint32)
    if pal_fmt == 'RGB565':
        return np.stack([_x((a >> 11) & 31, 5), _x((a >> 5) & 63, 6), _x(a & 31, 5), np.full(a.shape, 255, np.uint8)], -1)
    if pal_fmt == 'IA8':
        i = (a & 255).astype(np.uint8); return np.stack([i, i, i, (a >> 8).astype(np.uint8)], -1)
    m = (a & 0x8000) != 0                                   # RGB5A3
    return np.stack([np.where(m, _x((a >> 10) & 31, 5), ((a >> 8) & 15) * 17), np.where(m, _x((a >> 5) & 31, 5), ((a >> 4) & 15) * 17),
                     np.where(m, _x(a & 31, 5), (a & 15) * 17), np.where(m, 255, ((a >> 12) & 7) * 255 // 7)], -1).astype(np.uint8)

def decode_texture(fmt, b, w, h, palette=None, pal_fmt='RGB5A3'):
    """Returns an RGBA uint8 array (h, w, 4) for the top mip level.
    CI4/CI8 textures need their palette (the bytes stored after the texture data); without it they come out as gray indices."""
    name = FMT[fmt][0]
    if name == 'CMPR':
        tw, th = -(-w // 8), -(-h // 8)
        a = np.frombuffer(b[:tw * th * 32], np.uint8).reshape(th, tw, 4, 8).astype(np.uint32)
        c0 = (a[..., 0] << 8) | a[..., 1]; c1 = (a[..., 2] << 8) | a[..., 3]
        def rgb(c):
            return np.stack([_x((c >> 11) & 31, 5), _x((c >> 5) & 63, 6), _x(c & 31, 5)], -1).astype(np.int32)
        p0, p1 = rgb(c0), rgb(c1)
        four = (c0 > c1)[..., None]
        p2 = np.where(four, (2 * p0 + p1) // 3, (p0 + p1) // 2)
        p3 = np.where(four, (p0 + 2 * p1) // 3, 0)
        pal = np.stack([p0, p1, p2, p3], -2)                              # th,tw,4sub,4col,3
        alpha = np.full(pal.shape[:-1] + (1,), 255, np.int32)
        alpha[..., 3, 0] = np.where(four[..., 0], 255, 0)
        pal = np.concatenate([pal, alpha], -1)                            # th,tw,4sub,4col,4
        rows = a[..., 4:8]                                                # th,tw,4sub,4row
        idx = np.stack([(rows >> (6 - 2 * x)) & 3 for x in range(4)], -1) # th,tw,4sub,4row,4x
        sel = idx.reshape(th, tw, 4, 16, 1).astype(np.int64).repeat(4, -1)
        px = np.take_along_axis(pal, sel, axis=3)                         # th,tw,4sub,16px,4ch
        px = px.reshape(th, tw, 2, 2, 4, 4, 4)                            # sy,sx,row,x,ch
        px = px.transpose(0, 2, 4, 1, 3, 5, 6).reshape(th * 8, tw * 8, 4)
        return px[:h, :w].astype(np.uint8)
    if name == 'RGB5A3':
        a = _tiles16(b, w, h, 4, 4).astype(np.uint32); m = (a & 0x8000) != 0
        o = np.zeros(a.shape + (4,), np.uint8)
        o[..., 0] = np.where(m, _x((a >> 10) & 31, 5), ((a >> 8) & 15) * 17)
        o[..., 1] = np.where(m, _x((a >> 5) & 31, 5), ((a >> 4) & 15) * 17)
        o[..., 2] = np.where(m, _x(a & 31, 5), (a & 15) * 17)
        o[..., 3] = np.where(m, 255, ((a >> 12) & 7) * 255 // 7)
        return o[:h, :w]
    if name == 'RGB565':
        a = _tiles16(b, w, h, 4, 4).astype(np.uint32)
        o = np.stack([_x((a >> 11) & 31, 5), _x((a >> 5) & 63, 6), _x(a & 31, 5), np.full(a.shape, 255, np.uint8)], -1)
        return o[:h, :w]
    if name == 'IA8':
        a = _tiles16(b, w, h, 4, 4); i = (a & 255).astype(np.uint8); al = (a >> 8).astype(np.uint8)
        return np.stack([i, i, i, al], -1)[:h, :w]
    if name == 'CI8' and palette:
        i = _tiles8(b, w, h, 8, 4); return _palette(palette, 256, pal_fmt)[i][:h, :w]
    if name == 'CI4' and palette:
        tw, th = -(-w // 8), -(-h // 8)
        a = np.frombuffer(b[:tw * th * 32], np.uint8).reshape(th, tw, 8, 4)
        i = np.stack([a >> 4, a & 15], -1).reshape(th, tw, 8, 8).transpose(0, 2, 1, 3).reshape(th * 8, tw * 8)
        return _palette(palette, 16, pal_fmt)[i][:h, :w]
    if name in ('I8', 'CI8'):
        i = _tiles8(b, w, h, 8, 4); return np.stack([i, i, i, np.full(i.shape, 255, np.uint8) if name == 'CI8' else i], -1)[:h, :w]
    if name == 'IA4':
        a = _tiles8(b, w, h, 8, 4); i = _x(a & 15, 4); al = _x(a >> 4, 4)
        return np.stack([i, i, i, al], -1)[:h, :w]
    if name in ('I4', 'CI4'):
        tw, th = -(-w // 8), -(-h // 8)
        a = np.frombuffer(b[:tw * th * 32], np.uint8).reshape(th, tw, 8, 4)
        n = np.stack([a >> 4, a & 15], -1).reshape(th, tw, 8, 8)
        i = _x(n.transpose(0, 2, 1, 3).reshape(th * 8, tw * 8), 4)
        return np.stack([i, i, i, np.full(i.shape, 255, np.uint8) if name == 'CI4' else i], -1)[:h, :w]
    if name == 'RGBA8':
        tw, th = -(-w // 4), -(-h // 4)
        a = np.frombuffer(b[:tw * th * 64], np.uint8).reshape(th, tw, 2, 16, 2)   # AR block, GB block
        A, R = a[:, :, 0, :, 0], a[:, :, 0, :, 1]; G, B = a[:, :, 1, :, 0], a[:, :, 1, :, 1]
        o = np.stack([R, G, B, A], -1).reshape(th, tw, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(th * 4, tw * 4, 4)
        return o[:h, :w]
    raise ValueError(f'cannot decode format {name}')

# ---------------------------------------------------------------- layout detection
def bp_specs(small):
    """TX_SETIMAGE0 writes in a display list -> [(fmt, w, h, mips)]."""
    mode1 = {}; specs = []
    for i in range(len(small) - 4):
        if small[i] != 0x61: continue
        reg = small[i + 1]; v = struct.unpack('>I', small[i + 1:i + 5])[0] & 0xFFFFFF
        if 0x84 <= reg <= 0x87 or 0xA4 <= reg <= 0xA7:
            mode1[reg & 3 | (4 if reg >= 0xA0 else 0)] = v
        elif 0x88 <= reg <= 0x8B or 0xA8 <= reg <= 0xAB:
            m = reg & 3 | (4 if reg >= 0xA0 else 0)
            w = (v & 0x3FF) + 1; h = ((v >> 10) & 0x3FF) + 1; fmt = (v >> 20) & 15
            if fmt not in FMT or w < 4 or h < 4: continue
            mips = (((mode1.get(m, 0) >> 8) & 0xFF) >> 4) + 1
            spec = (fmt, w, h, mips)
            if not specs or specs[-1] != spec: specs.append(spec)
    return specs

def solve_layout(specs, n):
    """Find repeat counts so the specs fill n bytes (the section may be padded by < 64 bytes)."""
    if not specs or len(specs) > 4: return None
    best = None
    for ks in itertools.product(range(1, 4), repeat=len(specs)):
        tot = sum(k * tex_bytes(f, w, h, m) for k, (f, w, h, m) in zip(ks, specs))
        if 0 <= n - tot < 64 and (best is None or sum(ks) < sum(best)): best = ks
    if best is None: return None
    return [s for k, s in zip(best, specs) for _ in range(k)]

def guess_layout(n):
    pows = [2 ** k for k in range(3, 12)]
    for fmt in GUESS_ORDER:
        for w in pows:
            for h in pows:
                if w // h > 4 or h // w > 4: continue
                for mips in range(1, int(math.log2(max(w, h))) + 2):
                    if 0 <= n - tex_bytes(fmt, w, h, mips) < 64: return [(fmt, w, h, mips)]
    return None

def survey(data):
    """-> dict(sections=[...sizes], textures=[(fmt,w,h,mips,offset)], how='bp'|'guess'|'none')"""
    try:
        secs = _iff2k()['sections'](data)
    except Exception as e:
        return dict(sections=[], textures=[], how='none', note=f'not an iff ({e})')
    sizes = [len(s[3]) for s in secs]
    if not secs: return dict(sections=sizes, textures=[], how='none', note='no sections')
    # Which section holds the texture data? Usually the pool 0x411536d5 one, and usually the biggest, but a file with a big
    # model/display-list section (zamboni_<team>) has a smaller texture section. Try each candidate against the
    # display-list textures found in the other sections and keep the first that fits; fall back to the biggest one.
    cands = sorted(range(len(secs)), key=lambda i: (secs[i][0].get('pool') != 0x411536d5, -sizes[i]))
    lay = None; how = 'none'; extra = 0
    for big in cands:
        raw = secs[big][3]
        specs = []
        for i, s in enumerate(secs):
            if i != big: specs += bp_specs(s[3])
        lay = solve_layout(specs, len(raw)); how = 'bp'; extra = 0
        if lay is None and specs and sum(tex_bytes(*sp) for sp in specs) <= len(raw):
            lay = list(specs); how = 'bp+extra'                # display list fits but leaves unexplained bytes at the end
            extra = len(raw) - sum(tex_bytes(*sp) for sp in specs)
        if lay is not None: break
    if lay is None:
        big = max(range(len(secs)), key=lambda i: sizes[i]); raw = secs[big][3]
        specs = []
        for i, s in enumerate(secs):
            if i != big: specs += bp_specs(s[3])
        if len(raw) >= 16384:                                  # tiny sections are data, not images: a guess would be noise
            lay = guess_layout(len(raw)); how = 'guess'
    if lay is None or len(raw) < 512: return dict(sections=sizes, textures=[], how='none', raw=raw, specs=specs)
    tex = []; off = 0
    for f, w, h, m in lay:
        tex.append((f, w, h, m, off)); off += tex_bytes(f, w, h, m)
    pal = raw[off:off + extra] if extra and any(FMT[f][0] in ('CI4', 'CI8') for f, *_ in lay) else None   # palette follows the textures
    return dict(sections=sizes, textures=tex, how=how, raw=raw, specs=specs, extra=extra, palette=pal)


def render_textures(iff_path, out_dir=None):
    """Decode every texture in one .iff to PNG and return the list of PNG paths written.

    The textures' formats and sizes come from the file's display list (any GX format, any size, mip levels skipped),
    so this works for jerseys and for non-jersey files (logos, ice, helmets, goalie gear, faces ...).
    Files are named <iff name>_tex0.png, _tex1.png ... in out_dir (default: the folder ABOVE the .iff, like render_iff.py).
    Returns [] if no texture could be found. Raises OSError if the file can't be read."""
    from PIL import Image
    iff_path = os.path.abspath(iff_path)
    res = survey(open(iff_path, 'rb').read())
    if not res['textures']: return []
    out_dir = os.path.abspath(out_dir) if out_dir else os.path.dirname(os.path.dirname(iff_path))
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(iff_path))[0]
    written = []
    for k, (f, w, h, m, off) in enumerate(res['textures']):
        img = Image.fromarray(decode_texture(f, res['raw'][off:off + level_bytes(f, w, h)], w, h, res.get('palette')), 'RGBA')
        path = os.path.join(out_dir, f"{stem}_tex{k}.png"); img.save(path); written.append(path)
    return written
