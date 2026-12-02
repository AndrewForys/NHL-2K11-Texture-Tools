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
