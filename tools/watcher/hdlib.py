"""High-detail sprite pipeline: draw shaded vector shapes, then turn them into coloured ASCII.

Every sprite is drawn once in "design units" (square, y down) and can be rendered at any size,
so the same drawing gives the close-up knight and the small knight walking to the tree.

    pic = Pic(w_units, h_units, rows=48)          # rows = how tall the sprite is in text cells
    pic.poly(pts, '#b03a34', vol=4, rim=.4, tex='cloth')
    spr = pic.ascii()                             # -> Sprite(rows, colours, palette)
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_PATH = os.environ.get('GLYPH_FONT', '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf')   # any JetBrains Mono .ttf
CW, CH, SS = 8, 16, 2           # sheet cell size in px, supersample factor for drawing
LIGHT = np.array([-.55, -.65, .52])  # from upper left, toward the viewer
LIGHT = LIGHT / np.linalg.norm(LIGHT)

GLYPHS = ' ' + ''.join(chr(c) for c in range(33, 127))
KEYS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def _glyph_bank():
    font = ImageFont.truetype(FONT_PATH, 13)
    out = []
    for g in GLYPHS:
        im = Image.new('L', (CW, CH), 0)
        ImageDraw.Draw(im).text((0, 0), g, font=font, fill=255)
        a = np.asarray(im, dtype=np.float32) / 255
        out.append(a.reshape(8, 2, 4, 2).mean(axis=(1, 3)).ravel())   # 4x8 samples
    return np.array(out)


BANK = _glyph_bank()
# material -> glyph ramp, sparse (shadow) to dense (lit). Same idea as the scene's per-material glyph sets.
MATS = {
    'solid': ".:-=+*#%@",  'plate': ".:-=+*#%@",  'mail': ".:;o8&%@",  'cloth': ".:;=+*#%",
    'skin': ".:-=+oO0@",   'hair': ".`'\";~^*%", 'leather': ".:-=#%",   'gold': ".:+*#@",
    'blade': ".:!|I",      'scales': ".,:vwVWM",   'wing': ".:;~=+*",  'stone': ".:-=#%@",
    'wood': ".:-=#%",      'fire': ".,:;~^*%",   'glow': ".,:;*oO",  'thatch': ".,;\"/^%",
    'leaf': ".,;:*%&@",   'water': ".,-~=",    'fur': ".`'\";~*%@",
}
MAT_ID = {k: i for i, k in enumerate(MATS)}
EDGE_SET = "|/\\_-()'`,."


def _edge_bank():
    font = ImageFont.truetype(FONT_PATH, 13)
    out = []
    for g in EDGE_SET:
        im = Image.new('L', (CW, CH), 0)
        ImageDraw.Draw(im).text((0, 0), g, font=font, fill=255)
        im = im.filter(ImageFilter.GaussianBlur(1))
        v = np.asarray(im, np.float32).ravel()
        out.append(v / max(np.linalg.norm(v), 1e-6))
    return np.array(out)


EDGE_BANK = _edge_bank()
EDGE_IDX = np.array([GLYPHS.index(g) for g in EDGE_SET])


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255


def rgbhex(c):
    c = np.clip(np.round(np.asarray(c) * 255), 0, 255).astype(int)
    return '#%02x%02x%02x' % tuple(c)


def mix(a, b, t):
    return rgbhex(hexrgb(a) * (1 - t) + hexrgb(b) * t)


def bez(pts, n=24):
    """Points along a Bezier curve with any number of control points."""
    out = []
    for i in range(n + 1):
        t, p = i / n, [np.array(q, float) for q in pts]
        while len(p) > 1:
            p = [p[j] * (1 - t) + p[j + 1] * t for j in range(len(p) - 1)]
        out.append(tuple(p[0]))
    return out


def ragged(pts, amp, seed=1, step=2):
    """Roughen a polyline (torn cloth, broken stone): jitter points sideways."""
    rnd = random.Random(seed)
    out = []
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0); n = max(1, int(L / step))
        nx, ny = -(y1 - y0) / (L or 1), (x1 - x0) / (L or 1)
        for k in range(n):
            t = k / n; j = rnd.uniform(-amp, amp)
            out.append((x0 + (x1 - x0) * t + nx * j, y0 + (y1 - y0) * t + ny * j))
    out.append(pts[-1])
    return out


def ellipse_pts(cx, cy, rx, ry, rot=0, n=40, a0=0, a1=360):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        x, y = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


class Pic:
    def __init__(self, w_units, h_units, rows, seed=7):
        self.ppu = rows * CH * SS / h_units
        self.rows = rows
        self.cols = max(1, math.ceil(w_units * self.ppu / (CW * SS)))
        self.W, self.H = self.cols * CW * SS, rows * CH * SS
        self.base = np.zeros((self.H, self.W, 3), np.float32)   # flat colour of each part
        self.shade = np.zeros((self.H, self.W), np.float32)     # light * texture (becomes glyph density)
        self.a = np.zeros((self.H, self.W), np.float32)
        self.mat = np.zeros((self.H, self.W), np.uint8)
        self.edge = np.zeros((self.H, self.W), np.float32)     # outlines of the visible parts
        self.rnd = np.random.default_rng(seed)
        self._tex = {}

    # ---------- masks ----------
    def _mask(self, polys, pad):
        P = [[(x * self.ppu, y * self.ppu) for x, y in p] for p in polys]
        xs = [x for p in P for x, _ in p]; ys = [y for p in P for _, y in p]
        x0, y0 = int(max(0, min(xs) - pad)), int(max(0, min(ys) - pad))
        x1, y1 = int(min(self.W, max(xs) + pad + 1)), int(min(self.H, max(ys) + pad + 1))
        if x1 <= x0 or y1 <= y0:
            return None
        im = Image.new('L', (x1 - x0, y1 - y0), 0)
        d = ImageDraw.Draw(im)
        for p in P:
            if len(p) >= 3:
                d.polygon([(x - x0, y - y0) for x, y in p], fill=255)
        return x0, y0, im

    def _tex_field(self, kind, scale):
        key = (kind, scale)
        if key in self._tex:
            return self._tex[key]
        H, W = self.H, self.W
        s = scale * self.ppu
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        if kind == 'noise':
            small = self.rnd.random((max(2, int(H / s) + 2), max(2, int(W / s) + 2))).astype(np.float32)
            f = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
            f = .7 + .6 * f
        elif kind == 'mail':
            f = .72 + .28 * np.abs(np.sin(xx / s * math.pi + (np.floor(yy / s) % 2) * 1.57)) * np.abs(np.sin(yy / s * math.pi))
        elif kind == 'scales':
            row = np.floor(yy / s); xo = xx / s + (row % 2) * .5
            fx, fy = xo - np.floor(xo) - .5, yy / s - row
            f = .62 + .5 * np.clip(1 - (fx * fx * 2.2 + (fy - .15) ** 2), 0, 1)
        elif kind == 'cloth':
            small = self.rnd.random((max(2, int(H / s / 3) + 2), max(2, int(W / s) + 2))).astype(np.float32)
            f = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
            f = .72 + .5 * f
        elif kind == 'wood':
            f = .8 + .2 * np.sin(yy / s * 2.1 + np.sin(xx / (s * 6)) * 2)
        elif kind == 'stone':
            row = np.floor(yy / s); xo = xx / (s * 1.8) + (row % 2) * .5
            joint = (np.minimum(yy / s - row, 1 - (yy / s - row)) < .09) | (np.minimum(xo % 1, 1 - xo % 1) < .05)
            n = self.rnd.random((int(H / s) + 2, int(W / s) + 2)).astype(np.float32)
            f = .8 + .3 * n[row.astype(int).clip(0, n.shape[0] - 1), (xx / s).astype(int).clip(0, n.shape[1] - 1)]
            f = np.where(joint, .45, f)
        elif kind == 'fur':
            small = self.rnd.random((max(2, int(H / s) + 2), max(2, int(W / s / 4) + 2))).astype(np.float32)
            f = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
            f = .7 + .55 * f
        else:
            raise ValueError(kind)
        self._tex[key] = f.astype(np.float32)
        return self._tex[key]

    def fill(self, polys, col, vol=3.0, amb=.42, spec=0.0, rim=.25, tex=None, tscale=1.5, tamt=.55,
             grad=None, alpha=1.0, mat='solid', line=True):
        """Paint the union of polygons with volume shading.
        vol: how round it looks (units); rim: dark edge line; spec: shiny highlight (metal);
        tex: texture name; grad: (top_hex, bottom_hex) vertical colour blend instead of one colour."""
        sig = max(1.0, vol * self.ppu * .45)
        r = self._mask(polys, pad=int(sig * 2) + 2)
        if r is None:
            return
        x0, y0, im = r
        m = np.asarray(im, np.float32) / 255
        if m.max() == 0:
            return
        b = np.asarray(im.filter(ImageFilter.GaussianBlur(sig)), np.float32) / 255
        gy, gx = np.gradient(b)
        k = sig * 2.4
        nx, ny = np.clip(-gx * k, -1, 1), np.clip(-gy * k, -1, 1)
        nn = np.sqrt(nx * nx + ny * ny); sc = np.where(nn > .97, .97 / np.maximum(nn, 1e-6), 1)
        nx, ny = nx * sc, ny * sc
        nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
        lam = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]
        f = amb + (1 - amb) * np.clip(lam, 0, 1) / LIGHT[2] * .8 + spec * np.clip(lam, 0, 1) ** 14
        if rim:
            e = np.asarray(im.filter(ImageFilter.GaussianBlur(max(1, self.ppu * .35))), np.float32) / 255
            f = f * (1 - rim * np.clip((1 - e) * 2.2, 0, 1))
        h, w = m.shape
        if tex:
            t = self._tex_field(tex, tscale)[y0:y0 + h, x0:x0 + w]
            f = f * (1 + (t - 1) * tamt)
        if grad:
            c0, c1 = hexrgb(grad[0]), hexrgb(grad[1])
            ys = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
            base = c0 * (1 - ys) + c1 * ys
        else:
            base = hexrgb(col)[None, None, :]
        self._put(x0, y0, m * alpha, np.broadcast_to(base, (h, w, 3)), f, MAT_ID[mat], line and alpha > .5)

    def _put(self, x0, y0, m, base, f, mat, line=False):
        h, w = m.shape
        M = self.mat[y0:y0 + h, x0:x0 + w]; M[m > .5] = mat
        E = self.edge[y0:y0 + h, x0:x0 + w]
        inside = m > .5
        E[inside] = 0
        if line:
            im = Image.fromarray(inside.astype(np.uint8) * 255)
            core = np.asarray(im.filter(ImageFilter.MinFilter((3 * SS + 1) | 1)), bool)
            E[inside & ~core] = 1
        B = self.base[y0:y0 + h, x0:x0 + w]; S = self.shade[y0:y0 + h, x0:x0 + w]; A = self.a[y0:y0 + h, x0:x0 + w]
        B[:] = B * (1 - m[:, :, None]) + base * m[:, :, None]
        S[:] = S * (1 - m) + f * m
        A[:] = m + A * (1 - m)

    # ---------- shape helpers (all in design units) ----------
    def poly(self, pts, col, **kw):
        self.fill([pts], col, **kw)

    def ellipse(self, cx, cy, rx, ry, col, rot=0, **kw):
        self.fill([ellipse_pts(cx, cy, rx, ry, rot)], col, **kw)

    @staticmethod
    def capsule_pts(p1, p2, r1, r2, n=14):
        (x1, y1), (x2, y2) = p1, p2
        a = math.atan2(y2 - y1, x2 - x1)
        pts = []
        for i in range(n + 1):
            t = a + math.pi / 2 + math.pi * i / n
            pts.append((x1 + r1 * math.cos(t), y1 + r1 * math.sin(t)))
        for i in range(n + 1):
            t = a - math.pi / 2 + math.pi * i / n
            pts.append((x2 + r2 * math.cos(t), y2 + r2 * math.sin(t)))
        return pts

    def limb(self, p1, p2, r1, r2, col, **kw):
        self.fill([self.capsule_pts(p1, p2, r1, r2)], col, **kw)

    def tube(self, pts, radii, col, **kw):
        """A smooth tapering tube along a path (necks, tails, bodies)."""
        polys = [self.capsule_pts(pts[i], pts[i + 1], radii[i], radii[i + 1], n=10) for i in range(len(pts) - 1)]
        self.fill(polys, col, **kw)

    def line(self, p1, p2, w, col, **kw):
        kw.setdefault('vol', w); kw.setdefault('rim', 0)
        self.limb(p1, p2, w / 2, w / 2, col, **kw)

    def path(self, pts, w, col, **kw):
        kw.setdefault('vol', w); kw.setdefault('rim', 0)
        self.tube(pts, [w / 2] * len(pts), col, **kw)

    def glow(self, cx, cy, r, col, strength=1.0, mat='glow'):
        """Soft light (fire, fireworks, windows): coloured, fading out from the centre."""
        R = int(r * self.ppu)
        x0, y0 = int(cx * self.ppu) - R, int(cy * self.ppu) - R
        yy, xx = np.mgrid[0:2 * R + 1, 0:2 * R + 1].astype(np.float32)
        d = np.sqrt((xx - R) ** 2 + (yy - R) ** 2) / max(R, 1)
        g = np.clip(1 - d, 0, 1) ** 1.5
        xa, ya = max(0, x0), max(0, y0)
        xb, yb = min(self.W, x0 + 2 * R + 1), min(self.H, y0 + 2 * R + 1)
        if xb <= xa or yb <= ya:
            return
        g = g[ya - y0:yb - y0, xa - x0:xb - x0]
        self._put(xa, ya, np.clip(g * 1.6, 0, 1), np.broadcast_to(hexrgb(col), g.shape + (3,)), g * strength + .2, MAT_ID[mat])

    def clear(self, polys):
        """Cut holes (gaps between legs, broken stone)."""
        r = self._mask(polys, 1)
        if r is None:
            return
        x0, y0, im = r
        m = np.asarray(im, np.float32) / 255; h, w = m.shape
        self.a[y0:y0 + h, x0:x0 + w] *= 1 - m

    # ---------- to ASCII ----------
    def ascii(self, colours=24, min_cover=.16, lo=.12, hi=.95, bright=1.0, edges=True):
        """Fill cells get a glyph whose ink density follows the shading (dark = sparse, lit = dense);
        cells on an outline (silhouette or a colour boundary) get the line glyph that best follows it."""
        rows, cols, H, W = self.rows, self.cols, self.H, self.W
        hs, ws = CH * SS // 8, CW * SS // 4
        a, sh = self.a, self.shade
        def cells32(x):   # (H, W) -> (rows*cols, 32)
            return x.reshape(rows, 8, hs, cols, 4, ws).mean(axis=(2, 5)).transpose(0, 2, 1, 3).reshape(rows * cols, 32)
        A = cells32(a)
        cover = A.mean(1)
        S = cells32(a * sh)
        smean = S.sum(1) / np.maximum(A.sum(1), 1e-6)
        wsum = a.reshape(rows, CH * SS, cols, CW * SS).sum(axis=(1, 3)).ravel()
        base = (self.base * a[:, :, None]).reshape(rows, CH * SS, cols, CW * SS, 3).sum(axis=(1, 3)).reshape(-1, 3) / np.maximum(wsum, 1e-6)[:, None]
        col = np.clip(base * (.3 + .85 * np.clip(smean, 0, 1.8))[:, None] * bright + np.clip(smean - 1.05, 0, 1)[:, None] * .6, 0, 1)
        # fill: each cell takes its main material's glyph ramp, indexed by how lit it is
        mats = np.unique(self.mat[a > .5])
        counts = np.stack([((self.mat == m) & (a > .5)).reshape(rows, CH * SS, cols, CW * SS).sum(axis=(1, 3)).ravel() for m in mats], 1)
        dom = mats[counts.argmax(1)]
        lvl = np.clip((smean - lo) / (hi - lo), 0, .999)
        names = list(MATS)
        best = np.zeros(rows * cols, int)
        for m in mats:
            ramp = MATS[names[m]]; sel = dom == m
            best[sel] = [GLYPHS.index(ramp[int(v * len(ramp))]) for v in lvl[sel]]
        if edges:
            E = np.asarray(Image.fromarray((self.edge * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(SS)), np.float32) / 255
            Ec = E.reshape(rows, 16, SS, cols, 8, SS).mean(axis=(2, 5)).transpose(0, 2, 1, 3).reshape(rows * cols, 128)
            emass = Ec.mean(1)
            En = Ec / np.maximum(np.linalg.norm(Ec, axis=1, keepdims=True), 1e-6)
            ncc = En @ EDGE_BANK.T
            eb = ncc.argmax(1)
            use = (emass > .07) & (ncc.max(1) > .42) & (cover > min_cover * .6)
            best = np.where(use, EDGE_IDX[eb], best)
            col = np.where(use[:, None], np.clip(col * 1.15, 0, 1), col)
        best = np.where(cover < min_cover, 0, best)
        vis = best != 0
        pal, idx = _quantise(col[vis], colours)
        chars = np.array(list(GLYPHS))[best].reshape(rows, cols)
        keys = np.full(rows * cols, ' ', dtype='<U1')
        keys[np.where(vis)[0]] = np.array(list(KEYS))[idx]
        keys = keys.reshape(rows, cols)
        glowing = vis & np.isin(dom, [names.index('fire'), names.index('glow')])   # cells that give off light
        lit = np.where(glowing, '1', ' ').reshape(rows, cols)
        return Sprite(["".join(r).rstrip() for r in chars], ["".join(r).rstrip() for r in keys],
                      {KEYS[i]: rgbhex(p) for i, p in enumerate(pal)}, ["".join(r) for r in lit])


def _edges(base, a, thr=.5):
    """Outline pixels: where alpha crosses 0.5 or the flat colour changes between parts."""
    inside = a > .5
    E = np.zeros(a.shape, bool)
    for ax in (0, 1):
        d1 = np.abs(np.diff(base, axis=ax)).sum(2) > thr
        dA = np.diff(inside.astype(np.int8), axis=ax) != 0
        both = (d1 & np.minimum(np.take(inside, range(inside.shape[ax] - 1), axis=ax), np.take(inside, range(1, inside.shape[ax]), axis=ax))) | dA
        if ax == 0:
            E[:-1] |= both
        else:
            E[:, :-1] |= both
    im = Image.fromarray((E * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    return np.asarray(im, np.float32) / 255


def _quantise(cols, k):
    if len(cols) == 0:
        return np.zeros((0, 3)), np.zeros(0, int)
    im = Image.fromarray((np.clip(cols, 0, 1)[None] * 255).astype(np.uint8), 'RGB')
    q = im.quantize(colors=min(k, len(cols)), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    p = np.array(q.getpalette()[:3 * min(k, len(cols))], np.float32).reshape(-1, 3) / 255
    return p, np.asarray(q).ravel()


class Sprite:
    def __init__(self, rows, keys, pal, lit=None):
        lit = lit or [''] * len(rows)
        # trim empty margins (sprites are anchored by their bottom centre)
        used = [i for i, r in enumerate(rows) if r.strip()]
        self.top = self.left = 0   # how much was trimmed, so the bake can keep each frame's anchor
        if used:
            self.top = used[0]
            rows, keys, lit = rows[used[0]:used[-1] + 1], keys[used[0]:used[-1] + 1], lit[used[0]:used[-1] + 1]
            cut = self.left = min(len(r) - len(r.lstrip(' ')) for r in rows if r.strip())
            rows, keys, lit = [r[cut:] for r in rows], [k[cut:] for k in keys], [g[cut:].rstrip() for g in lit]
        self.rows, self.keys, self.pal, self.lit = rows, keys, pal, lit

    def text(self, sid, label):
        used = sorted({k for r in self.keys for k in r if k != ' '})
        rows = [r if r.strip() else '' for r in self.rows]
        assert not any(r.strip() in ('@end', 'rows:', 'colours:') for r in rows)
        return '\n'.join([f'@sprite {sid} | {label}',
                          'pal: ' + ' '.join(f'{k}={self.pal[k]}' for k in used),
                          'rows:', *rows, 'colours:', *self.keys, '@end', ''])


def sprite_file(path, header, entries):
    """entries: list of (id, label, Sprite)."""
    with open(path, 'w', encoding='utf-8') as f:
        f.write(header.rstrip() + '\n\n')
        for sid, label, spr in entries:
            f.write(spr.text(sid, label) + '\n')


def preview(pic, path, scale=.5):
    """Save the shaded drawing itself (before ASCII), to check shapes."""
    rgb = np.clip(pic.base * np.clip(pic.shade, 0, 1.6)[:, :, None] * pic.a[:, :, None], 0, 1)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    im.resize((int(pic.W * scale), int(pic.H * scale))).save(path)
