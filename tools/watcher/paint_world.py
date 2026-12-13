"""The Watcher's still world, painted and then turned into coloured ASCII.

    from paint_world import paint; world = paint()      # used by bake_base.py

The world is painted back to front on a canvas of PX x PY pixels per text cell: every pixel gets a
day colour, a material (grass, wheat, plaster, roof tile, ...) and sometimes a glyph hint (timber
beams, windows, furrows). Each cell then takes its main material, that material's average colour,
and a glyph: the hint if there is one, a line glyph that follows the outline where the material
meets the sky or something else, or else a glyph from the material's ramp (sparse in shadow, dense
where it's lit). The wallpaper relights every cell by its material's class for the hour and season.

Layout is written for a 720x203 grid (1920x1080 at 720 columns) and scales to other sizes.
From the back: snowy mountains, wooded foothills, a castle on a crag, a walled market town on a
river with a church and a stone bridge, a watermill and a windmill, strip fields with hedgerows,
farmsteads along the roads, and the knight's hill with its old oak in front.
"""
import functools, math, os, random
import numpy as np
from PIL import Image, ImageDraw

W, H = int(os.environ.get('WW', 720)), int(os.environ.get('WH', 203))
FX, FY = W / 720, H / 203
PX, PY = 4, 8                 # canvas pixels per cell
IW, IH = W * PX, H * PY
HZ = 62.0                     # where the land meets the mountains (design rows)
rnd = random.Random(11)
nrng = np.random.default_rng(11)

# ---------- materials: class (how the wallpaper lights it), interior glyph ramp (dark -> lit), outline style ----------
# Classes: g grass, t trees, c crops, e bare earth, r road, s stone, m mountain rock, n snow, w water, b building,
# o roof, d wood, L window (lit at night), k dark, f cloth, l lantern
MAT = {}
INFO = [None]
def _m(name, cls, ramp, edge='straight', group='thing'):
    MAT[name] = len(INFO)
    INFO.append(dict(name=name, cls=cls, ramp=ramp, edge=edge, group=group))
for args in [
    ('peak', 'm', ";=+*#", 'straight'), ('rock', 'm', ".:;=+#", 'straight'), ('snow', 'n', "=+*#%@", 'straight'),
    ('foothill', 't', ".:;o%&", 'round', 'ground'), ('forest', 't', ".:*o%&@", 'round'), ('crown', 't', ".:*o%&@8", 'round'),
    ('meadow', 'g', ".,'\";:", 'soft', 'ground'), ('grass', 'g', ".,`'\";%", 'soft', 'ground'), ('hillgrass', 'g', ".,`'\";%#", 'soft', 'ground'),
    ('wheat', 'c', ".:;\"%#", 'soft', 'ground'), ('barley', 'c', ".:;\"%#", 'soft', 'ground'), ('greens', 'c', ".,;:%&", 'soft', 'ground'),
    ('hay', 'c', ".,'\";", 'soft', 'ground'), ('plough', 'e', ".-=~=", 'soft', 'ground'), ('orchard', 't', ".:o%&@", 'round'),
    ('road', 'r', ".,:;", 'soft', 'ground'), ('track', 'r', ".,:", 'soft', 'ground'), ('water', 'w', ".-~=~", 'soft', 'ground'),
    ('bank', 'e', ".,:;", 'soft', 'ground'), ('crag', 's', ".:;/%#", 'straight'), ('cliff', 's', ".:|/%#", 'straight'),
    ('stone', 's', ":=#%", 'straight'), ('wall', 's', ":=#%", 'straight'), ('plaster', 'b', ":=%#@M", 'straight'),
    ('timber', 'd', "|", 'straight'), ('wood', 'd', ".:=#%", 'straight'), ('tile', 'o', ".-=~#%", 'straight'),
    ('thatch', 'o', ".,;\"%#", 'straight'), ('slate', 'o', ".-=#%", 'straight'), ('window', 'L', "#", 'straight'),
    ('dark', 'k', ".:", 'straight'), ('cloth', 'f', "#%", 'straight'), ('lantern', 'l', "o", 'straight'),
    ('flower', 'g', "*", 'soft', 'ground'), ('rockfg', 's', ".:;%#@", 'round'),
]:
    _m(*args)

rgb = np.zeros((IH, IW, 3), np.float32)
mid = np.zeros((IH, IW), np.uint8)
hnt = np.zeros((IH, IW), np.uint8)       # ord(glyph) of a hint, 0 = none
foot = np.zeros((IH, IW), np.float32)    # design row where the thing painted here stands (0 = lying on the ground)
FOOT = [0.0]                             # ... for whatever is being painted right now


def stands(foot_of):
    """Paint everything the function draws as standing at the row foot_of(*args) gives, so travellers behind it pass behind it."""
    def deco(f):
        @functools.wraps(f)
        def g(*a, **k):
            old = FOOT[0]; FOOT[0] = foot_of(*a, **k)
            try:
                return f(*a, **k)
            finally:
                FOOT[0] = old
        return g
    return deco


def P(x, y):
    return x * FX * PX, y * FY * PY


def _noise(feature_px, seed):
    g = np.random.default_rng(seed).random((IH // feature_px + 3, IW // feature_px + 3)).astype(np.float32)
    im = Image.fromarray(g, 'F').resize((IW + 2 * feature_px, IH + 2 * feature_px), Image.BICUBIC)
    return np.clip(np.asarray(im)[feature_px:feature_px + IH, feature_px:feature_px + IW], 0, 1)


N_FINE, N_MID, N_BIG, N_HUGE = _noise(3, 1), _noise(12, 2), _noise(40, 3), _noise(160, 4)
FBM = N_HUGE * .4 + N_BIG * .3 + N_MID * .2 + N_FINE * .1


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def mixc(a, b, t):
    a, b = (hexc(a) if isinstance(a, str) else a), (hexc(b) if isinstance(b, str) else b)
    return a + (b - a) * t


def _apply(y0, y1, x0, x1, m, name, col, hint=0, tex=0.0, tn=None):
    """Paint material `name` where mask m (shape y1-y0, x1-x0) is set."""
    if not m.any():
        return
    c = col if isinstance(col, np.ndarray) and col.ndim == 3 else np.broadcast_to(hexc(col) if isinstance(col, str) else np.asarray(col, np.float32), m.shape + (3,))
    if tex:
        n = (tn if tn is not None else N_FINE)[y0:y1, x0:x1]
        c = c * (1 + tex * (n[..., None] - .5) * 2)
    rgb[y0:y1, x0:x1][m] = c[m]
    mid[y0:y1, x0:x1][m] = MAT[name]
    hnt[y0:y1, x0:x1][m] = ord(hint) if isinstance(hint, str) and hint else 0
    foot[y0:y1, x0:x1][m] = FOOT[0]


def _box(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(0, int(min(ys))), min(IH, int(math.ceil(max(ys))) + 1), max(0, int(min(xs))), min(IW, int(math.ceil(max(xs))) + 1)


def poly(pts, name, col, hint=0, tex=0.0, tn=None, shade=None):
    """Filled polygon (design coords). shade: (light_col, dark_col, direction) gradient across it."""
    Q = [P(x, y) for x, y in pts]
    y0, y1, x0, x1 = _box(Q)
    if y1 <= y0 or x1 <= x0:
        return
    im = Image.new('L', (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(im).polygon([(a - x0, b - y0) for a, b in Q], fill=255)
    m = np.asarray(im) > 127
    if shade:
        a, b, (dx, dy) = shade
        yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0].astype(np.float32)
        t = (xx * dx + yy * dy)
        t = (t - t.min()) / max(1e-6, t.max() - t.min())
        col = hexc(a)[None, None] + (hexc(b) - hexc(a))[None, None] * t[..., None]
    _apply(y0, y1, x0, x1, m, name, col, hint, tex, tn)


def ellipse(cx, cy, rx, ry, name, col, hint=0, tex=0.0):
    (ax, ay), (bx, by) = P(cx - rx, cy - ry), P(cx + rx, cy + ry)
    y0, y1, x0, x1 = max(0, int(ay)), min(IH, int(by) + 1), max(0, int(ax)), min(IW, int(bx) + 1)
    if y1 <= y0 or x1 <= x0:
        return
    im = Image.new('L', (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(im).ellipse([ax - x0, ay - y0, bx - x0, by - y0], fill=255)
    _apply(y0, y1, x0, x1, np.asarray(im) > 127, name, col, hint, tex)


def cells(x0, y0, x1, y1, name, col, hint=0, tex=0.0):
    """Whole cells [x0, x1) x [y0, y1) in grid cells (not design units): crisp windows, beams and merlons."""
    x0, x1, y0, y1 = max(0, int(x0)), min(W, int(x1)), max(0, int(y0)), min(H, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    _apply(y0 * PY, y1 * PY, x0 * PX, x1 * PX, np.ones(((y1 - y0) * PY, (x1 - x0) * PX), bool), name, col, hint, tex)


def gx(x): return round(x * FX)
def gy(y): return round(y * FY)


# ---------- depth ----------
def person_rows(y):
    """How tall a standing person is (in rows) at design row y: the scale everything is drawn to."""
    return max(1.2, (y - HZ) * .095) * FY


# ---------- the painting ----------
MILL = (103, 100)              # the windmill on its knoll (design units)
ENG = {'roads': [], 'flags': [], 'wall': [], 'lamps': [], 'torches': [], 'chimneys': [], 'windows': 0}
ROADN = {}


def mountains():
    """Two ranges: the far one pale and hazy, the near one greyer with deep snow. Faces lit from the left."""
    for (peaks, base, lit, shd, snow_l, snow_d, snowdepth, snowline, seed) in [
        ([(-20, 44), (40, 30), (95, 38), (150, 22), (205, 36), (262, 26), (330, 34), (395, 19), (470, 31), (540, 24), (600, 33), (660, 21), (740, 35)],
         HZ - 2, '#b0bdd4', '#8e9bb8', '#f4f7fc', '#c8d2e6', 14, 36, 21),
        ([(-20, 50), (30, 41), (80, 47), (120, 36), (162, 52), (185, 49), (230, 39), (290, 46), (345, 33), (410, 44), (455, 38), (520, 47), (600, 37), (690, 45), (740, 40)],
         HZ + 1, '#959fac', '#717c90', '#eef2f8', '#b6c0d4', 8, 44, 22),
    ]:
        prng = random.Random(seed)
        # silhouette: straight-ish ridges between peaks, roughened
        xs = np.arange(IW) / PX / FX
        pk = np.array(peaks, np.float32)
        top = np.interp(xs, pk[:, 0], pk[:, 1])
        rough = np.interp(xs, np.arange(0, 760, 3), [prng.uniform(-1.2, 1.2) for _ in range(0, 760, 3)])
        top = top + rough
        # facets: every peak, and many lower spurs in front of it, is a tent; a pixel shows the frontmost
        # tent that reaches down to it, lit if it's left of that tent's apex
        spurs = sorted([(x, y, prng.uniform(.55, .8)) for x, y in peaks] +
                       [(x, float(np.interp(x, xs, top)) + prng.uniform(2, 16), prng.uniform(.45, .9)) for x in [prng.uniform(-10, 730) for _ in range(46)]],
                       key=lambda p: p[1])
        y0, y1 = int(P(0, min(p[1] for p in peaks) - 2)[1]), int(P(0, base)[1])
        yy, xx = np.mgrid[y0:y1, 0:IW].astype(np.float32)
        dy_, dx_ = yy / PY / FY, xx / PX / FX
        inside = dy_ >= top[None, :]
        side = np.ones(inside.shape, bool); tent_d = dy_ - top[None, :]
        jag = (N_MID[y0:y1] - .5) * 3
        for rx, ry, sl in spurs:
            surf = ry + np.abs(dx_ - rx) * sl + jag
            cov = dy_ >= surf
            side = np.where(cov, dx_ + jag < rx, side)
            tent_d = np.where(cov, dy_ - surf, tent_d)
        best = np.abs(tent_d)
        line = snowline + (N_BIG[y0:y1] - .5) * 8 + np.where(side, 2.5, -1.5)      # more snow on the lit faces
        snowy = (dy_ < line) & (tent_d < snowdepth * (.5 + N_BIG[y0:y1]))
        col = np.where(side[..., None], hexc(lit), hexc(shd))
        col = col * (.92 + .16 * N_FINE[y0:y1, :, None])
        scol = np.where(side[..., None], hexc(snow_l), hexc(snow_d)) * (.95 + .08 * N_FINE[y0:y1, :, None])
        haze_t = np.clip((dy_ - (base - 14)) / 14, 0, 1)[..., None] * .35     # paler toward the foot
        col = col + (hexc('#b9c7da') - col) * haze_t
        m = inside
        out = np.where(snowy[..., None], scol, col)
        _apply(y0, y1, 0, IW, m & ~snowy, 'peak' if seed == 21 else 'rock', out)
        _apply(y0, y1, 0, IW, m & snowy, 'snow', out)
        # rock hints: the ridge lines themselves, as / and \
        edge = m & ~snowy & (best < .6)
        h = np.where(side, ord('/'), ord('\\')).astype(np.uint8)
        sub = hnt[y0:y1]; sub[edge] = h[edge]


def foothills():
    """Rolling wooded hills along the foot of the mountains, with a pass where the river comes out."""
    xs = np.arange(IW) / PX / FX
    for (pts, base, c1, c2, mat, seed) in [
        ([(-5, 57), (40, 54), (90, 58), (130, 55), (160, 61), (200, 62), (240, 56), (300, 58), (360, 55), (430, 58), (480, 54), (560, 57), (640, 53), (725, 56)], 72, '#4d6b5e', '#33493f', 'foothill', 31),
        ([(-5, 63), (50, 60), (110, 64), (150, 67), (175, 69), (215, 64), (260, 66), (330, 63), (400, 66), (470, 62), (530, 65), (600, 61), (725, 63)], 80, '#44613f', '#2c4229', 'forest', 32),
    ]:
        pk = np.array(pts, np.float32)
        top = np.interp(xs, pk[:, 0], pk[:, 1]) + (N_MID[0, :] - .5) * 1.5
        y0, y1 = int(P(0, pk[:, 1].min() - 2)[1]), int(P(0, base)[1])
        yy = np.mgrid[y0:y1, 0:IW][0].astype(np.float32) / PY / FY
        m = yy >= top[None, :]
        n = N_BIG[y0:y1]
        lit = n > .5
        col = np.where(lit[..., None], hexc(c1), hexc(c2)) * (.85 + .3 * N_FINE[y0:y1, :, None])
        col = col + (hexc('#9fb2c4') - col) * np.clip(.42 - (yy - top) * .02, 0, .42)[..., None]   # haze on the far ridges
        _apply(y0, y1, 0, IW, m, mat, col)
        # tree crowns along the skyline make it read as forest
        r = random.Random(seed)
        for x in np.arange(0, 720, 2.2):
            t = float(np.interp(x, pk[:, 0], pk[:, 1]))
            if r.random() < .8:
                ellipse(x + r.uniform(-.6, .6), t + .3, 1.3, .9, mat, mixc(c1, '#9fb2c4', .25) * r.uniform(.9, 1.1))


@stands(lambda x, y, *a, **k: y)
def tree(x, y, s, kind='oak', name='crown', lean=0.0, seed=0):
    """A branching silhouette with a clear bole below the lowest leaves."""
    r = random.Random(seed)
    tilt = lean + r.uniform(-.10, .10)*s
    trunk = max(.46, s*.055)
    fork = x + .52*tilt
    dark = '#32271f'
    if s >= 5:
        ellipse(x + s*.18, y, s*.61, s*.075, 'meadow', '#36472d', tex=.18)
    poly([(x-trunk*1.6,y),(x+trunk*1.4,y),(fork+trunk*.75,y-s*.37),
          (x+tilt,y-s*.82),(fork-trunk*.8,y-s*.37)],
         'wood',dark,'|',tex=.24)
    if kind == 'pine':
        for k in range(5):
            w = s*(.40-k*.075)
            yy = y - s*(.22 + k*.13)
            cx = x + tilt*(.3+k*.18)
            poly([(cx-w,yy), (cx,yy-s*.31),(cx+w,yy+.035*s),
                  (cx,yy-.045*s)],name,mixc('#163a2b','#548047',k/5),tex=.24)
        return

    # A narrow upright poplar breaks the rhythm of the broader, spreading oaks.
    if kind == 'poplar':
        clumps = [(-.09,.44,.13),(.10,.52,.14),(-.09,.66,.15),
                  (.08,.72,.15),(0,.88,.12)]
        shadow, light = '#17392a', '#a4b34d'
    else:
        clumps = [(-.42,.61,.27),(.37,.60,.22),(-.08,.61,.25),
                  (.23,.75,.25),(-.22,.77,.24),(-.02,.88,.21)]
        shadow, light = '#193f2b', r.choice(['#91ae44','#b8b455','#74a34e'])
    bunches = []
    for dx,dy,radius in clumps:
        cx = x + tilt*dy + s*(dx+r.uniform(-.055,.055))
        cy = y - s*(dy+r.uniform(-.04,.04))
        edge = fork + (cx-fork)*.72
        poly([(fork-trunk*.8,y-s*.28), (edge-trunk*.65,y-s*.47),
              (cx,cy), (edge+trunk*.65,y-s*.47),(fork+trunk*.8,y-s*.35)],
             'wood', dark, '/' if dx>0 else chr(92))
        bunches.append((cx,cy,radius*s,dy))
    for cx,cy,radius,dy in bunches:
        h = radius*(.99 if kind == 'poplar' else .56)
        ellipse(cx,cy,radius,h,name,shadow,tex=.18)
        for j in range(6):
            a = r.uniform(0,math.tau)
            u,v = math.cos(a),math.sin(a)
            level = min(.95,max(.06,.24+(dy-.6)*1.1 - .22*v - .14*u))
            ellipse(cx+radius*.64*u, cy+h*.64*v, radius*r.uniform(.42,.75),
                    h*r.uniform(.46,.74),name,mixc(shadow,light,level),tex=.22)
        ellipse(cx-radius*.38,cy-h*.6,radius*.57,h*.42,
                name,mixc(shadow,light,dy*.88),tex=.27)
    if kind == 'apple':
        for cx,cy,radius,dy in bunches:
            ellipse(cx,cy,.5,.3,name,'#c84a30')


def river():
    """From the pass, past the town and the bridge, then round below the knight's cliff toward us."""
    pts = [(176, 64), (180, 68), (172, 73), (186, 80), (214, 86), (226, 92), (230, 99), (240, 106), (270, 113), (300, 121),
           (330, 131), (360, 145), (392, 162), (420, 180), (440, 203), (446, 210)]
    def width(y): return 1.2 + (y - HZ) * .30
    band(pts, width, 'bank', '#6f6448', pad=1.6, tex=.3)
    yy0 = int(P(0, 60)[1])
    col = np.zeros((IH - yy0, IW, 3), np.float32)
    t = np.clip((np.arange(yy0, IH) / PY / FY - HZ) / (203 - HZ), 0, 1)[:, None, None]
    col[:] = hexc('#a7c4dd') + (hexc('#4f78a6') - hexc('#a7c4dd')) * t      # it mirrors the sky: pale far, deeper near
    ripple = N_FINE[yy0:] > .62
    col = np.where(ripple[..., None], col * 1.18, col)
    m = _band_mask(pts, width, yy0)
    _apply(yy0, IH, 0, IW, m, 'water', col)
    sub = hnt[yy0:]; sub[m & ripple] = ord('~')


def _smooth(pts, step=1.0):
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, (y1 - y0) * 2) / step))
        out += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n)]
    return out + [pts[-1]]


def _band_mask(pts, width, y0=0, pad=0.0):
    """A path drawn with a round brush whose width (in columns, each side) depends on the row: flat ellipses, so it lies on the ground."""
    im = Image.new('L', (IW, IH - y0), 0)
    d = ImageDraw.Draw(im)
    for x, y in _smooth(pts, .5):
        w = width(y) + pad
        (ax, ay), (bx, by) = P(x - w, y - w * .28), P(x + w, y + w * .28)
        d.ellipse([ax, ay - y0, bx, by - y0], fill=255)
    return np.asarray(im) > 127


def band(pts, width, name, col, pad=0.0, tex=0.0, hint=0):
    _apply(0, IH, 0, IW, _band_mask(pts, width, 0, pad), name, col, hint, tex)


def road(name, pts, width=1.0, mat='road', col='#b8a57c'):
    """A road: painted as a band whose width grows nearer the viewer, and kept as a path for travellers."""
    sm = _smooth(pts, 2.0)
    width_ = lambda y: (.5 + (y - HZ) * .06) * width
    band(pts, width_, mat, col, tex=.25)
    if width >= 1:          # wheel ruts on the nearer stretches
        for off in (-.35, .35):
            rut = [(x + width_(y) * off, y) for x, y in sm if y > 118]
            if len(rut) > 1:
                band(rut, lambda y: .25, mat, mixc(col, '#6a5a40', .4))
    ROADN[name] = len(ENG['roads'])
    ENG['roads'].append([[round(x * FX, 1), round(y * FY, 1)] for x, y in sm[::2] + [sm[-1]]])


def field(quad, kinds, n, along=True, seed=0):
    """A block of strip fields inside a quadrilateral (corners: back-left, back-right, front-right, front-left).
    along: strips run from back to front (furrows point away from us), else side to side."""
    r = random.Random(seed)
    (a, b, c, d) = quad
    lerp = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    cuts = sorted([0, 1] + [i / n + r.uniform(-.25, .25) / n for i in range(1, n)])
    for k in range(n):
        t0, t1 = cuts[k], cuts[k + 1]
        if along:
            q = [lerp(a, b, t0), lerp(a, b, t1), lerp(d, c, t1), lerp(d, c, t0)]
        else:
            q = [lerp(a, d, t0), lerp(b, c, t0), lerp(b, c, t1), lerp(a, d, t1)]
        kind = r.choice(kinds)
        # which way the furrows go on screen, for their glyph
        (x0, y0), (x1, y1) = (lerp(q[0], q[1], .5), lerp(q[3], q[2], .5)) if along else (lerp(q[0], q[3], .5), lerp(q[1], q[2], .5))
        ang = math.degrees(math.atan2((y1 - y0) * 2, x1 - x0)) % 180
        g = '-' if ang < 20 or ang > 160 else '\\' if ang < 70 else '|' if ang < 110 else '/'
        base = {'wheat': '#dbab43', 'barley': '#bc9a4b', 'greens': '#58853f', 'hay': '#a3aa50', 'plough': '#89603e', 'meadow': '#71934c', 'fallow': '#8a9a55'}[kind]
        fc = hexc(base) * r.uniform(.88, 1.1)
        mat = {'fallow': 'meadow'}.get(kind, kind)
        hint = g if kind in ('plough', 'greens') else ('"' if kind in ('wheat', 'barley') and r.random() < .5 else 0)
        poly(q, mat, fc, hint=hint, tex=.22, tn=N_MID if kind != 'plough' else N_FINE)
        if kind == 'hay' and r.random() < .8:         # haystacks
            for _ in range(r.randint(1, 3)):
                u, v = r.uniform(.2, .8), r.uniform(.2, .8)
                hx, hy = lerp(lerp(q[0], q[1], u), lerp(q[3], q[2], u), v)
                s = max(.8, person_rows(hy) / FY * .5)
                FOOT[0] = hy
                poly([(hx - s * 1.4, hy), (hx + s * 1.4, hy), (hx + s * .7, hy - s * .9), (hx, hy - s * 1.2), (hx - s * .7, hy - s * .9)], 'thatch', '#c8a858', tex=.3)
                FOOT[0] = 0.0


@stands(lambda pts, *a, **k: 0.0)
def hedge(pts, seed=0, trees=.25, saplings=None):
    """A hedgerow: a low dark band of bushes with the odd tree standing out of it."""
    r = random.Random(seed)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, (y1 - y0) * 2) / 1.2))
        for k in range(n):
            x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            s = max(1.3, (y-36)*.058)
            FOOT[0] = y
            if r.random() > .12:
                ellipse(x, y-s*.13, max(.76,s*.31), s*r.uniform(.10,.20),
                        'crown', mixc('#234125','#638538',r.random()),tex=.18)
            if r.random() < trees / max(1, n / 6) and not (abs(x - MILL[0]) < 18 and 0 < y - MILL[1] < 12):   # keep the windmill in view
                spec = (x, y, s*r.uniform(2.1,2.9), r.choice(['oak','oak','poplar']), r.randint(0,1<<30))
                if saplings is None:
                    tree(*spec[:4],seed=spec[4])
                else:
                    saplings.append(spec)


# ---------- buildings: drawn cell by cell so windows, beams and merlons stay crisp ----------
PLASTERS = ['#e3d8bc', '#d8c9a0', '#ead9b0', '#cfb98e', '#e0cfb4', '#d6c4a8']
ROOFS = [('tile', '#a4523a'), ('tile', '#b8653f'), ('tile', '#8e4632'), ('thatch', '#b0925a'), ('thatch', '#9c8250'), ('slate', '#646c7c')]


@stands(lambda x, yb, *a, **k: yb / FY)
def house(x, yb, w, wall_h, roof_h, r, gable_front=None, roof=None, wall='plaster', storeys=None, chimney=True, jetty=True):
    """A town house in grid cells: x left edge, yb ground row, w wide; wall_h + roof_h rows tall.
    Side-on houses show their long roof; gable-fronted ones show the steep triangle and the timber frame."""
    x, yb, w, wall_h, roof_h = int(x), int(yb), max(5, int(w)), max(2, int(wall_h)), max(2, int(roof_h))
    gable_front = r.random() < .45 if gable_front is None else gable_front
    roof = roof or r.choice(ROOFS)
    pc = hexc(r.choice(PLASTERS)) if wall == 'plaster' else hexc('#9e9686') * r.uniform(.9, 1.08)
    wt = yb - wall_h
    beam = hexc('#4a3424') * r.uniform(.8, 1.1)
    # walls, a touch darker at the bottom where the dirt splashes
    for yy in range(wt, yb):
        cells(x, yy, x + w, yy + 1, 'plaster' if wall == 'plaster' else 'stone', pc * (1 - .1 * (yy - wt) / max(1, wall_h)), tex=.12)
    if wall == 'plaster':
        cells(x, wt, x + 1, yb, 'timber', beam, '|'); cells(x + w - 1, wt, x + w, yb, 'timber', beam, '|')
        st = storeys or max(1, min(3, wall_h // 3))
        for k in range(1, st):            # floor beams, and a jettied upper floor
            fy = yb - round(wall_h * k / st)
            cells(x, fy, x + w, fy + 1, 'timber', beam, '=')
        for px_ in range(x + 3, x + w - 2, 4):
            if r.random() < .8:
                cells(px_, wt, px_ + 1, yb, 'timber', beam, '|')
        for k in range(st):               # windows on each floor, a door on the ground floor
            fy0 = yb - round(wall_h * (k + 1) / st); fy1 = yb - round(wall_h * k / st)
            mid_y = (fy0 + fy1) // 2
            for wx in range(x + 2, x + w - 2, 4):
                if k == 0 and wx == x + 2 + 4 * (((w - 4) // 4) // 2):
                    cells(wx, mid_y, wx + 1, fy1, 'dark', '#2a2018', '[')
                    cells(wx + 1, mid_y, wx + 2, fy1, 'dark', '#2a2018', ']')
                elif r.random() < .75:
                    cells(wx, mid_y, wx + 2, mid_y + 1, 'window', '#3a3430', '#')
                    ENG['windows'] += 1
    else:
        for wx in range(x + 2, x + w - 2, 5):
            cells(wx, wt + 1, wx + 1, wt + 2, 'window', '#3a3430', '#'); ENG['windows'] += 1
        cells(x + w // 2, yb - 2, x + w // 2 + 1, yb, 'dark', '#2a2018', '|')
    rm, rc = roof
    rc = hexc(rc) * r.uniform(.9, 1.1)
    lit, shd = rc * 1.15, rc * .72
    if gable_front:                    # steep triangle: two slopes, the left one lit
        cx = x + w / 2
        for yy in range(roof_h):
            half = (w / 2 + .6) * (yy + 1) / roof_h
            y_ = wt - roof_h + yy
            l0, l1 = int(round(cx - half)), int(round(cx + half))
            cells(l0, y_, int(cx), y_ + 1, rm, lit, '/')
            cells(int(cx), y_, l1, y_ + 1, rm, shd, '\\')
        if roof_h > 4 and w > 8:
            cells(int(cx) - 1, wt - roof_h // 2, int(cx) + 1, wt - roof_h // 2 + 1, 'window', '#3a3430', '#'); ENG['windows'] += 1
        ridge = (int(cx), wt - roof_h)
    else:                              # long roof seen side on: a sloping band with its ridge on top
        for yy in range(roof_h):
            y_ = wt - roof_h + yy
            inset = max(0, roof_h - 1 - yy) // 2
            c = lit * (.86 + .14 * yy / roof_h)
            cells(x - 1 + inset, y_, x + w + 1 - inset, y_ + 1, rm, c, '_' if yy == 0 and rm != 'thatch' else 0, tex=.15)
        cells(x - 1, wt - roof_h, x, wt, rm, shd, '/')
        cells(x + w, wt - roof_h, x + w + 1, wt, rm, shd, '\\')
        ridge = (x + w // 2, wt - roof_h)
    if chimney and r.random() < .7:
        chx = x + r.randint(2, max(2, w - 3))
        top = wt - roof_h if not gable_front else wt - roof_h + 2
        cells(chx, top, chx + 2, top + 2, 'stone', '#8a7e70', '#')
        ENG['chimneys'].append([chx + .5, top - 1.0])
    return ridge


def battlements(x0, x1, y, name='wall', col='#9a958c'):
    """One row of merlons: stone, gap, stone..."""
    for x in range(int(x0), int(x1)):
        if (x - int(x0)) % 3 != 2:
            cells(x, y, x + 1, y + 1, name, col, 'n' if (x - int(x0)) % 3 == 0 else 0)


@stands(lambda x, yb, *a, **k: yb / FY)
def tower(x, yb, w, h, roof='cone', rc='#5f6678', stone='#a39d92', flag=None, windows=2):
    """A round tower: lit on the left, shaded right, with arrow slits and a conical roof or battlements."""
    x, yb, w, h = int(x), int(yb), int(w), int(h)
    for k in range(w):
        t = k / max(1, w - 1)
        c = hexc(stone) * (1.12 - .4 * t ** 1.4)
        cells(x + k, yb - h, x + k + 1, yb, 'stone', c, '|' if k in (0, w - 1) else 0, tex=.15)
    for k in range(windows):
        wy = yb - h + 2 + k * max(2, (h - 3) // max(1, windows))
        if wy < yb - 1:
            cells(x + w // 2, wy, x + w // 2 + 1, wy + 1, 'window', '#2e2a2a', '|'); ENG['windows'] += 1
    if roof == 'cone':
        rh = max(3, round(w * .9))
        for yy in range(rh):
            half = (w / 2 + .8) * (yy + 1) / rh
            cx = x + w / 2
            cells(int(round(cx - half)), yb - h - rh + yy, int(cx), yb - h - rh + yy + 1, 'slate', hexc(rc) * 1.15, '/')
            cells(int(cx), yb - h - rh + yy, int(round(cx + half)), yb - h - rh + yy + 1, 'slate', hexc(rc) * .75, '\\')
        top = (x + w // 2, yb - h - rh)
    else:
        battlements(x - 1, x + w + 1, yb - h - 1, 'stone', stone)
        cells(x - 1, yb - h, x + w + 1, yb - h + 1, 'stone', hexc(stone) * .8, '=')
        top = (x + w // 2, yb - h - 1)
    if flag:
        pole(top[0], top[1], 4, *flag)
    return top


def pole(x, y, n, k1='#c8463e', k2='#e8c04a'):
    for k in range(n):
        cells(x, y - k - 1, x + 1, y - k, 'wood', '#5a4a3a', '|')
    ENG['flags'].append([int(x), int(y - n), 3 if n < 5 else 4, k1, k2])


def town_wall(cx, cy, rx, ry, a0, a1, height, gates=(), towers=8, front=True, step=.2):
    """The curtain wall round the town, as an ellipse arc seen from above; front arcs hide the house bases."""
    pts = []
    for k in range(int((a1 - a0) / step) + 1):
        a = math.radians(a0 + k * step)
        pts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry))
    prev = None
    for x, y in pts:
        X, Y = int(round(x * FX)), int(round(y * FY))
        if prev == X:
            continue
        prev = X
        if any(abs(x - gx_) < 5 for gx_ in gates):
            continue
        hgt = max(2, int(height))
        FOOT[0] = Y / FY
        lightk = 1.06 if not front else .95
        for yy in range(Y - hgt, Y):
            c = hexc('#a49e92') * (lightk - .14 * (yy - (Y - hgt)) / hgt)
            cells(X, yy, X + 1, yy + 1, 'wall', c, '=' if yy % 2 else 0, tex=.1)
        if X % 3 != 2:
            cells(X, Y - hgt - 1, X + 1, Y - hgt, 'wall', hexc('#a49e92') * lightk, 0)
        ENG['wall'].append([X, Y - hgt - 1])
    FOOT[0] = 0.0
    # towers at even spacing
    for k in range(towers):
        a = math.radians(a0 + (a1 - a0) * (k + .5) / towers)
        x, y = cx + math.cos(a) * rx, cy + math.sin(a) * ry
        if any(abs(x - gx_) < 10 for gx_ in gates):
            continue
        tower(gx(x) - 4, gy(y) + 1, 8, int(height + 5), 'cone', rc=random.Random(k).choice(['#5f6678', '#8e4632']))
        ENG['torches'].append([gx(x), gy(y) - int(height) - 2, round(6 * FX, 1)])


@stands(lambda x, yb, *a, **k: yb / FY)
def gatehouse(x, yb, h, flagcols=('#c8463e', '#e8c04a')):
    """Twin towers with an arched passage and a portcullis; lanterns either side of the arch."""
    x, yb = int(x), int(yb)
    tower(x - 9, yb, 7, h + 4, 'flat', flag=flagcols)
    tower(x + 3, yb, 7, h + 4, 'flat', flag=flagcols[::-1])
    for yy in range(yb - h - 1, yb):
        cells(x - 3, yy, x + 3, yy + 1, 'wall', hexc('#a49e92') * (1 - .1 * (yy - yb + h) / h), '=' if yy % 2 else 0)
    battlements(x - 3, x + 3, yb - h - 2)
    for yy in range(yb - h + 2, yb):
        cells(x - 2, yy, x + 2, yy + 1, 'dark', '#1e1a18', '#' if yy < yb - h + 4 else 0)
    cells(x - 2, yb - h + 1, x + 2, yb - h + 2, 'wall', '#8a857c', '_')
    for dx in (-4, 3):
        cells(x + dx, yb - h + 2, x + dx + 1, yb - h + 3, 'lantern', '#6a6458', 'o')
        ENG['lamps'].append([x + dx, yb - h + 2, round(5 * FX, 1)])


@stands(lambda x, yb: yb / FY)
def church(x, yb):
    """A stone church: long nave with a steep slate roof, buttresses, lancet windows, a west tower and spire."""
    x, yb = int(x), int(yb)
    nw, nh, rh = 34, 7, 6
    stone = hexc('#b3ab9a')
    for yy in range(yb - nh, yb):
        cells(x, yy, x + nw, yy + 1, 'stone', stone * (1.02 - .12 * (yy - yb + nh) / nh), '=' if yy % 3 == 0 else 0, tex=.12)
    for bx in range(x + 2, x + nw, 6):
        cells(bx, yb - nh + 1, bx + 1, yb, 'stone', stone * .78, '|')
        cells(bx + 3, yb - nh + 2, bx + 4, yb - 2, 'window', '#3a3440', '|'); ENG['windows'] += 1
    for yy in range(rh):
        inset = (rh - 1 - yy) // 2
        cells(x - 1 + inset, yb - nh - rh + yy, x + nw + 1 - inset, yb - nh - rh + yy + 1, 'slate', hexc('#5f6878') * (1.15 - .05 * yy), '_' if yy == 0 else '=' if yy % 2 else 0)
    # tower at the west end, with a tall spire
    tx, tw, th = x - 10, 10, 20
    for k in range(tw):
        cells(tx + k, yb - th, tx + k + 1, yb, 'stone', stone * (1.12 - .35 * k / tw), '|' if k in (0, tw - 1) else 0, tex=.12)
    for k, yy in enumerate(range(yb - th + 3, yb - 3, 5)):
        cells(tx + 4, yy, tx + 6, yy + 2, 'window', '#3a3440', '#'); ENG['windows'] += 1
    cells(tx + 4, yb - 3, tx + 6, yb, 'dark', '#221c18', '#')
    battlements(tx - 1, tx + tw + 1, yb - th - 1, 'stone', '#b3ab9a')
    sh = 16
    for yy in range(sh):
        half = (tw / 2 - .5) * (yy + 1) / sh
        cx = tx + tw / 2
        cells(int(round(cx - half)), yb - th - 1 - sh + yy, int(cx), yb - th - sh + yy, 'slate', hexc('#6a7384') * 1.15, '/')
        cells(int(cx), yb - th - 1 - sh + yy, max(int(cx) + 1, int(round(cx + half))), yb - th - sh + yy, 'slate', hexc('#6a7384') * .75, '\\')
    cells(int(tx + tw / 2), yb - th - sh - 3, int(tx + tw / 2) + 1, yb - th - sh - 1, 'wood', '#c8a050', '+')


@stands(lambda cx, base: base - 21)
def castle(cx, base):
    """A stone castle on a crag above the town: curtain wall with round towers, a square keep, banners."""
    # the crag: grey-brown rock, darker in its clefts, grass on the ledges
    crag = [(cx - 110, base + 6), (cx - 92, base - 6), (cx - 78, base - 12), (cx - 60, base - 18), (cx - 42, base - 21), (cx + 40, base - 22),
            (cx + 62, base - 18), (cx + 84, base - 12), (cx + 100, base - 4), (cx + 118, base + 6)]
    poly(crag, 'crag', '#8a8070', tex=.35, tn=N_MID, shade=('#9e9482', '#5e564a', (1, .3)))
    r = random.Random(5)
    for _ in range(90):        # clefts and ledges
        x, y = r.uniform(cx - 95, cx + 100), r.uniform(base - 18, base + 4)
        if r.random() < .5:
            poly([(x, y), (x + r.uniform(-3, 3), y + r.uniform(2, 5)), (x + .8, y + .3)], 'crag', '#4e463c', hint=r.choice('/\\|'))
        else:
            ellipse(x, y, r.uniform(1.5, 4), r.uniform(.4, .8), 'grass', mixc('#5a7a3e', '#3e5a2e', r.random()), tex=.3)
    for _ in range(26):        # trees clinging to the lower slopes
        x = r.uniform(cx - 105, cx + 110); y = base + r.uniform(-4, 6)
        tree(x, y, person_rows(y) * r.uniform(2.5, 3.5), r.choice(['oak', 'pine']), seed=r.randint(0, 99999))
    # curtain wall (back), keep, then curtain wall (front) with towers
    top = base - 21
    gx0, gx1 = gx(cx - 64), gx(cx + 66)
    wall_y = gy(top) - 1
    for X in range(gx0, gx1):
        for yy in range(wall_y - 6, wall_y):
            cells(X, yy, X + 1, yy + 1, 'wall', hexc('#9b958a') * (1.0 - .1 * (yy - wall_y + 6) / 6), '=' if (yy + X) % 5 == 0 else 0, tex=.1)
        ENG['wall'].append([X, wall_y - 8])
    battlements(gx0, gx1, wall_y - 7, 'wall', '#aaa498')
    # the keep: a tall square tower with corner turrets
    kx, kw, kh = gx(cx - 8), 24, 22
    for k in range(kw):
        c = hexc('#aaa294') * (1.12 - .42 * (k / kw) ** 1.3)
        cells(kx + k, wall_y - kh, kx + k + 1, wall_y - 2, 'stone', c, '|' if k in (0, kw - 1) else 0, tex=.15)
    for yy in range(wall_y - kh + 4, wall_y - 4, 6):
        for wx in (kx + 5, kx + 12, kx + 19):
            cells(wx, yy, wx + 2, yy + 2, 'window', '#2e2a2a', '#'); ENG['windows'] += 1
    battlements(kx - 1, kx + kw + 1, wall_y - kh - 1, 'stone', '#b2aa9c')
    for tx in (kx - 2, kx + kw - 3):
        tower(tx, wall_y - kh, 5, 3, 'flat', stone='#aaa294')
    pole(kx + kw // 2, wall_y - kh - 1, 7, '#b4262a', '#e8c04a')
    # great hall roof beside the keep, chapel on the other side
    for yy in range(6):
        cells(kx + kw + 2 + (5 - yy) // 2, wall_y - 12 + yy, kx + kw + 30 - (5 - yy) // 2, wall_y - 11 + yy, 'tile', hexc('#8e4a36') * (1.1 - .05 * yy), '_' if yy == 0 else 0)
    for yy in range(wall_y - 6, wall_y - 2):
        cells(kx + kw + 2, yy, kx + kw + 30, yy + 1, 'stone', hexc('#a49c8e'), 0)
    for wx in range(kx + kw + 4, kx + kw + 28, 5):
        cells(wx, wall_y - 5, wx + 1, wall_y - 3, 'window', '#2e2a2a', '|'); ENG['windows'] += 1
    for yy in range(5):
        cells(kx - 24 + (4 - yy) // 2, wall_y - 10 + yy, kx - 4 - (4 - yy) // 2, wall_y - 9 + yy, 'slate', hexc('#5f6878') * (1.1 - .05 * yy), '_' if yy == 0 else 0)
    # front towers
    for X, h_, fl in ((gx0 - 4, 16, ('#c8463e', '#e8c04a')), (gx(cx - 20), 13, None), (gx(cx + 30), 13, None), (gx1 - 4, 17, ('#e8c04a', '#c8463e'))):
        tower(X, wall_y + 1, 9, h_, 'cone' if fl is None else 'flat', rc='#5a6070', flag=fl)
        ENG['torches'].append([X + 4, wall_y - h_ + 2, round(7 * FX, 1)])
    ENG['castle'] = [gx(cx), gy(top - 20)]
    # gatehouse on the left, where the road comes up
    gxp, gyp = gx0 + 10, wall_y + 1
    for yy in range(gyp - 9, gyp):
        cells(gxp - 4, yy, gxp + 4, yy + 1, 'wall', '#a8a296', '=' if yy % 2 else 0)
    battlements(gxp - 5, gxp + 5, gyp - 10, 'wall')
    for yy in range(gyp - 5, gyp):
        cells(gxp - 2, yy, gxp + 2, yy + 1, 'dark', '#1e1a18', '#' if yy < gyp - 3 else 0)
    ENG['torches'] += [[gxp - 4, gyp - 7, round(7 * FX, 1)], [gxp + 4, gyp - 7, round(7 * FX, 1)]]
    for dx in (-4, 3):
        cells(gxp + dx, gyp - 7, gxp + dx + 1, gyp - 6, 'lantern', '#6a6458', 'o')
    return (gxp / FX, gyp / FY)


def bridge(x0, x1, y):
    """A stone bridge of three arches, with low parapets."""
    X0, X1, Y = gx(x0), gx(x1), gy(y)
    for X in range(X0, X1):
        for yy in range(Y - 2, Y + 3):
            cells(X, yy, X + 1, yy + 1, 'stone', hexc('#a8a092') * (1.05 - .12 * (yy - Y + 2) / 4), '=' if yy == Y - 1 else 0, tex=.12)
        cells(X, Y - 3, X + 1, Y - 2, 'stone', '#b8b0a2', '_' if X % 2 else 0)
    span = (X1 - X0) / 3
    for k in range(3):
        a0 = X0 + span * k + 1.5; a1 = X0 + span * (k + 1) - 1.5
        for X in range(int(a0), int(a1)):
            u = (X - a0) / max(1, a1 - a0)
            depth = int(round(2.5 * math.sin(math.pi * u))) + 1
            cells(X, Y + 3 - depth, X + 1, Y + 3, 'water', '#3a5878', '(' if X == int(a0) else ')' if X == int(a1) - 1 else 0)
    for dx in (0, X1 - X0 - 1):
        cells(X0 + dx, Y - 5, X0 + dx + 1, Y - 3, 'wood', '#4a3a2a', '|')
        cells(X0 + dx, Y - 6, X0 + dx + 1, Y - 5, 'lantern', '#6a6458', 'o')
        ENG['lamps'].append([X0 + dx, Y - 6, round(5 * FX, 1)])


@stands(lambda x, yb: yb)
def watermill(x, yb):
    r = random.Random(3)
    house(x, yb, 16, 6, 5, r, gable_front=False, roof=('thatch', '#a08850'), wall='stone', chimney=False)
    X, Y = gx(x) + 16, gy(yb)
    for yy in range(-5, 2):          # the wheel, on the river side
        for xx in range(0, 7):
            d = math.hypot((xx - 3) / 1.8, yy + 1.5)
            if 1.4 < d < 3.4:
                cells(X + xx, Y + yy, X + xx + 1, Y + yy + 1, 'wood', '#6a4a2c' if d > 2.4 else '#4a3420', '#' if d > 2.4 else '+')


@stands(lambda x, yb, *a, **k: (gy(yb) + 3) / FY)
def farmstead(x, yb, r, flip=False):
    """A farmhouse with a barn, a haystack and a fence: the sparse houses along the roads."""
    s = person_rows(yb)
    w = round(s * 5.5); wall_h = round(s * 1.7); roof_h = round(s * 1.6)
    house(x, yb, w, wall_h, roof_h, r, gable_front=False, roof=r.choice([('thatch', '#a88c54'), ('tile', '#9a4e36')]))
    bx = x - round(s * 5) if flip else x + w + 3
    house(bx, yb + 1, round(s * 4), round(s * 1.5), round(s * 1.4), r, gable_front=True, roof=('thatch', '#9a8250'), wall='stone', chimney=False)
    hx = (bx - 4) if flip else bx + round(s * 4) + 4
    poly([(hx - s, yb + 1), (hx + s, yb + 1), (hx + s * .55, yb - s * .8), (hx, yb - s * 1.15), (hx - s * .55, yb - s * .8)], 'thatch', '#c8a858', tex=.3)
    fy = gy(yb) + 2
    for X in range(gx(x) - 3, gx(x) + w + 2):
        cells(X, fy, X + 1, fy + 1, 'wood', '#6a5034', '+' if X % 4 == 0 else '-')


@stands(lambda x, y, *a, **k: y)
def rock(x, y, s, r):
    """A boulder half sunk in the grass: lit top left, dark underside, a crack or two."""
    pts = [(x + math.cos(a) * s * 3 * r.uniform(.75, 1.1), y + math.sin(a) * s * 1.7 * r.uniform(.8, 1.1)) for a in np.linspace(math.pi, 2 * math.pi, 9)]
    pts = [(x - s * 3.1, y + s * .3)] + pts + [(x + s * 3.1, y + s * .3)]
    poly(pts, 'rockfg', '#8a857a', tex=.25, shade=('#b2ac9e', '#4e4a44', (1, 1.6)))
    for _ in range(2):
        cx = x + r.uniform(-s * 1.5, s * 1.5)
        poly([(cx, y - s * .6), (cx + .6, y - s * .6), (cx + r.uniform(-1.5, 1.5), y + s * .2)], 'rockfg', '#3e3a36', hint=r.choice('/\\'))
    for k in range(int(s * 2)):    # grass growing up round its foot
        gx_ = x + r.uniform(-s * 3, s * 3)
        ellipse(gx_, y + s * .3, r.uniform(.8, 2), .4, 'hillgrass', '#4f7a34', hint=r.choice(",'\"`"))


def knight_hill():
    """The knight's hill: same outline as before (his camp, tree and horse are placed on it), now with
    longer grass, wildflowers, rocks and a cliff on its valley side."""
    def ledge(dx):
        base = 50 + .6 * math.sin(dx * .2) if dx < 40 else 50 + (dx - 40) / 30 * 6 if dx < 70 else 56 + .6 * math.sin(dx * .15)
        return base if dx < 116 else base + (dx - 116) ** 1.6 * .9
    KX, KY = 720 / 240, 203 / 67
    xs = np.arange(int(135 * KX) * PX * FX) / PX / FX
    top = np.array([ledge(x / KX) * KY for x in xs], np.float32)
    x1 = len(xs)
    yy = np.mgrid[0:IH, 0:x1][0].astype(np.float32) / PY / FY
    depth = yy - top[None, :]
    m = depth >= 0
    t = np.clip(depth / 40, 0, 1)
    col = hexc('#7aa64e') + (hexc('#2f4a26') - hexc('#7aa64e')) * t[..., None]
    col = col * (.82 + .36 * N_MID[:, :x1, None]) * (.9 + .2 * N_FINE[:, :x1, None])
    col = np.where((depth < 1.2)[..., None], col * 1.25, col)          # the sunlit lip of the hill
    _apply(0, IH, 0, x1, m, 'hillgrass', col)
    sub = hnt[:, :x1]; lip = m & (depth < .9)
    sub[lip] = np.where(N_FINE[:, :x1][lip] > .5, ord("'"), ord(','))
    r = random.Random(9)
    for _ in range(260):           # wildflowers in the grass
        x = r.uniform(0, 340); y = ledge(x / 3) * KY + r.uniform(2, 50)
        ellipse(x, y, .5, .3, 'flower', r.choice(['#f2e8a0', '#e8a0c8', '#f4f4f0', '#c0a0e8', '#f0c040']))
    for (rx, ry, rw) in [(36 * 3, 60 * KY, 5), (112 * 3, 60.5 * KY, 5), (100 * 3, 64 * KY, 6), (50 * 3, 66 * KY, 4), (8 * 3, 55.5 * KY, 4)]:
        rock(rx, ry, rw, r)
    ENG['hill'] = [round(ledge(x / FX / KX) * KY * FY, 2) for x in range(int(135 * KX * FX))]
    return ledge, KX, KY


@stands(lambda TX, TY: TY)
def oak(TX, TY):
    """The knight's old oak: thick trunk, two big limbs, a broad crown in clumps."""
    poly([(TX - 3.5, TY + 1), (TX + 4.5, TY + 1), (TX + 2.5, TY - 18), (TX - 1.5, TY - 18)], 'wood', '#5a4230', tex=.3, shade=('#6e5238', '#3e2c1e', (1, 0)))
    for pts in ([(TX - 1, TY - 14), (TX + 1, TY - 16), (TX - 16, TY - 28), (TX - 18, TY - 26)], [(TX + 1, TY - 13), (TX + 2.5, TY - 15), (TX + 18, TY - 27), (TX + 16, TY - 29)],
                [(TX - 3.5, TY + 1), (TX - 8, TY + 2), (TX - 3, TY - 2)], [(TX + 4.5, TY + 1), (TX + 9, TY + 2), (TX + 4, TY - 2)]):
        poly(pts, 'wood', '#4e3826', tex=.3)
    r = random.Random(14)
    for k in range(150):
        a = r.uniform(0, math.tau); d = r.uniform(0, 1) ** .6
        x, y = TX + 1 + math.cos(a) * 34 * d, TY - 32 + math.sin(a) * 11 * d
        up = (TY - 32 - y) / 11 - (x - TX) / 34 * .6
        c = mixc('#1f3a1c', '#3c6a2e', min(1, max(0, .5 + up))) if up < .3 else mixc('#3c6a2e', '#6a9e48', min(1, (up - .3) * 1.4))
        ellipse(x, y, r.uniform(2.5, 5), r.uniform(1, 2), 'crown', c * r.uniform(.92, 1.08), tex=.25)


def paint():
    """Paint the world; returns the canvas plus the engine block (roads, flags, walls, lamps...)."""
    # sky stays empty (material 0): the wallpaper draws it live
    mountains()
    foothills()
    # the valley floor: meadows, darker nearer, with long soft undulations
    y0 = int(P(0, 64)[1])
    yy = np.mgrid[y0:IH, 0:IW][0].astype(np.float32) / PY / FY
    t = np.clip((yy - 64) / 140, 0, 1)
    col = hexc('#93ad68') + (hexc('#5a8a3c') - hexc('#93ad68')) * t[..., None]
    col = col * (.86 + .28 * N_BIG[y0:, :, None]) * (.94 + .12 * N_FINE[y0:, :, None])
    col = col + (hexc('#a9bcc6') - col) * np.clip(.35 - (yy - 64) * .02, 0, .35)[..., None]
    _apply(y0, IH, 0, IW, mid[y0:] == 0, 'meadow', col)
    # far fields up the valley, beyond the river
    field([(60, 72), (150, 71), (165, 80), (40, 82)], ['wheat', 'greens', 'plough', 'barley', 'fallow'], 7, along=False, seed=1)
    field([(205, 68), (262, 68), (268, 74), (196, 75)], ['wheat', 'plough', 'greens', 'hay'], 5, along=False, seed=2)
    field([(608, 66), (700, 65), (712, 74), (620, 76)], ['wheat', 'greens', 'fallow', 'plough'], 6, along=True, seed=3)
    for x in range(0, 720, 7):     # woods dotted along the far fields
        if random.Random(x).random() < .3:
            y = 66 + random.Random(x + 1).uniform(0, 12)
            if not (170 < x < 280) and not (420 < x < 700 and y > 70):
                tree(x, y, person_rows(y) * 3.2, 'oak', seed=x)
    river()
    # fields: left of the river (above the knight's hill) and in front of the town
    field([(0, 90), (95, 88), (110, 104), (0, 108)], ['wheat', 'greens', 'plough', 'barley', 'hay'], 6, along=True, seed=11)
    field([(110, 88), (190, 84), (205, 96), (120, 101)], ['wheat', 'plough', 'barley', 'fallow'], 5, along=False, seed=12)
    field([(0, 112), (90, 109), (110, 124), (0, 130)], ['greens', 'wheat', 'plough', 'hay', 'barley'], 7, along=True, seed=13)
    field([(120, 108), (215, 104), (232, 116), (150, 125)], ['wheat', 'hay', 'plough', 'greens'], 5, along=False, seed=14)
    field([(300, 112), (420, 112), (470, 132), (330, 130)], ['wheat', 'plough', 'barley', 'greens', 'hay'], 8, along=True, seed=15)
    field([(345, 138), (480, 136), (520, 162), (380, 166)], ['wheat', 'greens', 'plough', 'barley', 'hay'], 9, along=True, seed=16)
    field([(405, 172), (540, 168), (575, 203), (430, 210)], ['wheat', 'plough', 'greens', 'barley'], 7, along=True, seed=17)
    field([(580, 136), (720, 132), (720, 150), (600, 156)], ['greens', 'hay', 'wheat', 'plough'], 6, along=True, seed=19)
    # roads (painted under the hedges and buildings)
    road('west', [(-4, 118), (40, 116), (90, 111), (140, 106), (190, 103), (218, 100)], 1.0)
    road('bridge', [(218, 100), (232, 99), (248, 98), (262, 96)], .9)
    road('valley', [(190, 103), (176, 96), (160, 88), (150, 80), (160, 73), (172, 67), (178, 63)], .8, 'track', '#b0a07e')
    road('south', [(600, 205), (590, 186), (560, 168), (530, 150), (500, 138), (470, 126), (440, 116), (424, 110)], 1.1)
    road('east', [(724, 112), (680, 108), (640, 104), (600, 101), (556, 98), (524, 96)], 1.0)
    road('castle', [(600, 101), (596, 94), (580, 88), (556, 84), (528, 80), (512, 79), (500, 77)], .8, 'track', '#b4a482')
    road('mill', [(90, 111), (96, 106), (100, 101)], .7, 'track', '#b0a07e')
    road('link', [(500, 138), (522, 128), (544, 117), (570, 107), (600, 101)], .8, 'track', '#b0a07e')
    road('farm', [(530, 150), (580, 148), (626, 147)], .7, 'track', '#b0a07e')
    road('riverside', [(470, 126), (430, 122), (390, 118), (360, 116), (330, 116), (290, 112), (262, 106), (244, 99)], .8, 'track', '#b0a07e')
    field([(0, 134), (100, 131), (150, 140), (0, 152)], ['wheat', 'plough', 'greens', 'barley'], 6, along=True, seed=20)
    # the common pasture by the river: a dry-stone wall round it (the sheep graze here), a pond, a copse
    wall_pts = [(226, 122), (262, 117), (288, 118), (294, 130), (286, 144), (240, 147), (226, 122)]
    for (x0, y0), (x1, y1) in zip(wall_pts, wall_pts[1:]):
        band([(x0, y0), (x1, y1)], lambda y: .45, 'stone', '#9a948a', hint='=')
    ellipse(262, 136, 8, 2, 'bank', '#6f6448'); ellipse(262, 136, 7, 1.6, 'water', '#6f93b8', hint='~')
    r = random.Random(41)
    for k in range(16):
        x, y = r.uniform(160, 225), r.uniform(128, 146)
        tree(x, y, person_rows(y) * r.uniform(2.6, 3.8), r.choice(['oak', 'oak', 'pine']), seed=r.randint(0, 99999))
    # a tournament ground by the east road: lists, striped tents and pennants
    FOOT[0] = 127.0
    for X in range(gx(592), gx(656)):
        cells(X, gy(127), X + 1, gy(127) + 1, 'wood', '#7a5a38', '=' if X % 3 else '+')
    for k, (tx_, c1, c2) in enumerate(((598, '#c8463e', '#f0e6d0'), (614, '#3a6ab0', '#f0e6d0'), (630, '#e8c04a', '#7a2a6a'), (646, '#2f7a4a', '#f0e6d0'))):
        X, Y, hw, th = gx(tx_), gy(121 + (k % 2) * 2), 5, 8
        FOOT[0] = Y / FY
        for yy in range(th):
            half = max(1, round(hw * (yy + 1) / th))
            for xx in range(X - half, X + half + 1):
                cells(xx, Y - th + yy, xx + 1, Y - th + yy + 1, 'cloth', c1 if (xx - X) % 2 == 0 else c2, '/' if xx < X else '\\' if xx > X else '|')
        cells(X, Y - th - 2, X + 1, Y - th, 'wood', '#5a4a3a', '|')
        ENG['flags'].append([X, Y - th - 2, 2, c1, c2])
    FOOT[0] = 0.0
    # hedgerows between the field blocks
    hedge([(0, 109), (95, 107), (112, 106), (200, 102)], 1, .5)
    hedge([(95, 88), (110, 104)], 2); hedge([(110, 124), (150, 125), (232, 116)], 3)
    hedge([(330, 131), (470, 133)], 4, .4); hedge([(380, 167), (520, 164)], 5, .3)
    hedge([(560, 131), (660, 127)], 6, .4); hedge([(600, 157), (720, 151)], 7, .3)
    hedge([(0, 131), (110, 126)], 8, .4)
    # the castle on its crag, behind and above the town
    castle_gate = castle(560, 80)
    # the town: back wall, houses back to front, front wall with the gates
    TX, TY, RX, RY = 392, 90, 132, 17
    town_wall(TX, TY, RX, RY, 190, 350, 5, gates=(), towers=5, front=False)
    r = random.Random(77)
    rows_ = [76, 80, 84, 88, 92, 96, 100, 104]
    church_done = False
    for yb in rows_:
        half = RX * math.sqrt(max(0, 1 - ((yb - TY) / (RY + 2)) ** 2)) - 6
        s = person_rows(yb)
        x = TX - half
        while x < TX + half - 8:
            if not church_done and yb == 84 and x > TX - 40:
                church(x + 12, yb); church_done = True; x += 50; continue
            if yb == 96 and abs(x - 418) < 22:        # the market square, open in the middle
                x += 6; continue
            w = r.randint(round(s * 4), round(s * 6.5))
            wall_h = r.randint(round(s * 1.6), round(s * 2.6))
            roof_h = r.randint(round(s * 1.4), round(s * 2.2))
            house(gx(x) / 1, gy(yb), w, wall_h, roof_h, r)
            x += w + r.choice([0, 1, 1, 2])
    # market square: a stone cross and a couple of stalls with bright awnings
    mx, my = gx(418), gy(98)
    for yy in range(my - 5, my):
        cells(mx, yy, mx + 1, yy + 1, 'stone', '#b0a898', '|')
    cells(mx - 1, my - 4, mx + 2, my - 3, 'stone', '#b0a898', '+')
    for sx_, c in ((mx - 12, '#c8463e'), (mx + 6, '#3a6ab0'), (mx - 4, '#e8c04a')):
        cells(sx_, my - 3, sx_ + 5, my - 2, 'cloth', c, '=' if sx_ % 2 else '~')
        cells(sx_, my - 2, sx_ + 1, my, 'wood', '#5a4430', '|'); cells(sx_ + 4, my - 2, sx_ + 5, my, 'wood', '#5a4430', '|')
    ENG['lamps'].append([mx, my - 4, round(6 * FX, 1)])
    town_wall(TX, TY + 1, RX, RY, 0, 180, 8, gates=(TX + 26, TX - 128, TX + 128), towers=6, front=True)
    gatehouse(gx(TX + 30), gy(TY + RY + 2), 7)
    ENG['gate'] = [gx(424) * 1.0, gy(TY + RY + 3) * 1.0]
    # side gates: plain arches where the bridge road and the east road come in
    for gx_, gy_ in ((262, 96), (524, 96)):
        X, Y = gx(gx_), gy(gy_)
        FOOT[0] = Y / FY
        for yy in range(Y - 9, Y):
            cells(X - 4, yy, X + 4, yy + 1, 'wall', '#a8a296', '=' if yy % 2 else 0)
        battlements(X - 5, X + 5, Y - 10)
        for dx in (-4, 3):
            cells(X + dx, Y - 6, X + dx + 1, Y - 5, 'lantern', '#6a6458', 'o')
            ENG['lamps'].append([X + dx, Y - 6, round(5 * FX, 1)])
        for yy in range(Y - 5, Y):
            cells(X - 2, yy, X + 2, yy + 1, 'dark', '#1e1a18', '#' if yy < Y - 3 else 0)
        ENG['torches'].append([X, Y - 8, round(7 * FX, 1)])
    FOOT[0] = 0.0
    bridge(216, 250, 100)
    watermill(196, 112)
    # the windmill's knoll (the sails are a live sprite) and farmsteads along the roads
    ellipse(MILL[0] - 1, MILL[1] + 1, 12, 3, 'grass', '#7aa650', tex=.3)
    ENG['windmill'] = [gx(MILL[0]) * 1.0, gy(MILL[1]) * 1.0]
    ENG['mill'] = [gx(100) * 1.0, gy(101) * 1.0]
    r = random.Random(21)
    farmstead(626, 145, r)
    farmstead(40, 113, r)
    farmstead(640, 101, r, flip=True)
    farmstead(470, 139, r, flip=True)
    farmstead(120, 78, r)
    # orchard by the south road, big trees framing the right-hand side
    for k in range(14):
        x, y = 620 + (k % 5) * 18 + (k // 5) * 6, 165 + (k // 5) * 12
        tree(x, y, person_rows(y) * 2.4, 'apple', seed=100 + k)
    for x, y, s, kd in ((690, 200, 70, 'oak'), (712, 150, 40, 'poplar'), (660, 205, 40, 'oak')):
        tree(x, y, s, kd, seed=x)
    # the knight's hill and his oak, in front of everything
    ledge, KX, KY = knight_hill()
    TXo, TYo = 18 * KX, 50.6 * KY
    oak(TXo, TYo)
    ENG.update({'horizon': HZ * FY, 'kx': 3.0 * FX, 'ky': KY * FY,
                'tree': [round(TXo * FX, 1), round(TYo * FY, 2)], 'fire': [round(84 * KX * FX, 1), round(62.5 * KY * FY, 2)],
                'castleGate': [round(castle_gate[0] * FX, 1), round(castle_gate[1] * FY, 1)],
                'valley': ROADN['valley'], 'pasture': [[gx(234), gy(124)], [gx(284), gy(142)]],
                'personRows': [round(person_rows(y / FY), 3) for y in range(H)]})
    # villagers pottering along their lanes by day: [road, from, to (fraction along it), who, seconds per round trip]
    ENG['folk'] = [[ROADN['west'], .55, .85, 'walker-peasant', 70], [ROADN['south'], .55, .8, 'walker-merchant', 80],
                   [ROADN['riverside'], .1, .6, 'walker-peasant', 90], [ROADN['farm'], .2, .9, 'walker-peasant', 64],
                   [ROADN['east'], .3, .7, 'walker-hunter', 84], [ROADN['bridge'], .1, .9, 'walker-merchant', 60],
                   [ROADN['mill'], .1, .9, 'walker-peasant', 72], [ROADN['castle'], .2, .8, 'walker-guard', 96]]
    return to_ascii()


# ---------- painting -> cells ----------
EDGE = {'straight': {'up': '_', 'down': '-', 'side': '|', 'l': '|', 'r': '|'},
        'round': {'up': '^', 'down': '-', 'l': '(', 'r': ')'},
        'soft': {'up': '.', 'down': '-', 'l': '|', 'r': '|'}}


def to_ascii():
    Hc, Wc = H, W
    m = mid.reshape(Hc, PY, Wc, PX).transpose(0, 2, 1, 3).reshape(Hc, Wc, PY * PX)
    nm = len(INFO)
    counts = np.zeros((Hc, Wc, nm), np.int16)
    for k in range(nm):
        counts[..., k] = (m == k).sum(-1)
    land = counts[..., 1:].sum(-1)
    M = counts[..., 1:].argmax(-1) + 1
    cover = np.take_along_axis(counts, M[..., None], -1)[..., 0] / (PX * PY)
    # colour: average of the main material's pixels
    c = rgb.reshape(Hc, PY, Wc, PX, 3).transpose(0, 2, 1, 3, 4).reshape(Hc, Wc, PY * PX, 3)
    sel = (m == M[..., None])
    col = (c * sel[..., None]).sum(2) / np.maximum(sel.sum(2), 1)[..., None]
    # second material in the cell, for outlines
    counts2 = counts.copy()
    np.put_along_axis(counts2, M[..., None], -1, -1)
    M2 = counts2.argmax(-1)
    # hints
    h = hnt.reshape(Hc, PY, Wc, PX).transpose(0, 2, 1, 3).reshape(Hc, Wc, PY * PX)
    hsel = np.where(sel, h, 0)
    glyph = np.full((Hc, Wc), ' ', '<U1')
    lum = col @ np.array([.3, .55, .15])
    rng = np.random.default_rng(5)
    jit = rng.random((Hc, Wc))
    # where the main material sits in the cell (for outline direction)
    yy, xx = np.meshgrid(np.arange(PY), np.arange(PX), indexing='ij')
    yy, xx = yy.ravel() - (PY - 1) / 2, xx.ravel() - (PX - 1) / 2
    fy = (sel * yy).sum(-1) / np.maximum(sel.sum(-1), 1)
    fx = (sel * xx).sum(-1) / np.maximum(sel.sum(-1), 1)
    for k in range(1, nm):
        info = INFO[k]
        here = (M == k) & (land > PX * PY * .22)
        if not here.any():
            continue
        L = lum[here]
        lo, hi = np.percentile(L, 5), np.percentile(L, 95)
        ramp = info['ramp']
        lvl = np.clip((L - lo) / max(1, hi - lo) + (jit[here] - .5) * .35, 0, .999)
        glyph[here] = np.array(list(ramp))[(lvl * len(ramp)).astype(int)]
    # hints win where most of the main material's pixels carry one
    hv = hsel.reshape(-1, PX * PY)
    flat_sel = sel.reshape(-1, PX * PY)
    for i in np.nonzero((hv > 0).sum(1) * 2 > flat_sel.sum(1))[0]:
        vals = hv[i][hv[i] > 0]
        glyph.flat[i] = chr(np.bincount(vals).argmax())
    # outlines: against the sky always; for buildings and trees, also against the ground
    grp = np.array(['sky'] + [i['group'] for i in INFO[1:]])
    clsa = np.array(['sky'] + [i['cls'] for i in INFO[1:]])
    other = M2
    mixed = (cover < .82) & (land > PX * PY * .22)
    against = (other == 0) & (land < PX * PY * .97) | ((grp[M] == 'thing') & (clsa[other] != clsa[M]) & (counts2.max(-1) > 4))
    no_hint = (hv > 0).sum(1).reshape(Hc, Wc) * 2 <= flat_sel.sum(1).reshape(Hc, Wc)
    edge = mixed & against & no_hint
    style = np.array(['straight'] + [i['edge'] for i in INFO[1:]])[M]
    ang = np.degrees(np.arctan2(fy, fx * 2))        # where the material is, from the cell centre (rows count double)
    for i in np.nonzero(edge.ravel())[0]:
        st = style.flat[i]; a = ang.flat[i]; cv = cover.flat[i]
        if abs(fy.flat[i]) < .05 and abs(fx.flat[i]) < .05:
            continue
        if 60 <= a <= 120:                         # material below the line: a top edge
            g = EDGE[st]['up'] if cv < .6 else None
        elif -120 <= a <= -60:
            g = EDGE[st]['down'] if cv < .6 else None
        elif -30 <= a <= 30:                       # material on the right
            g = EDGE[st]['l']
        elif a >= 150 or a <= -150:
            g = EDGE[st]['r']
        elif 30 < a < 60 or -150 < a < -120:        # below-right or above-left: a rising edge
            g = '/'
        else:
            g = '\\'
        if g:
            glyph.flat[i] = g
    sky = land <= PX * PY * .22
    glyph[sky] = ' '
    M = np.where(sky, 0, M)
    f = foot.reshape(Hc, PY, Wc, PX).transpose(0, 2, 1, 3).reshape(Hc, Wc, PY * PX)
    ft = np.where(sky, 0, np.where(sel, f, 0).max(-1) * FY)        # in grid rows; only the cell's main material counts
    return {'glyph': glyph, 'mat': M, 'col': col, 'info': INFO, 'engine': ENG, 'foot': ft}


if __name__ == '__main__':      # python paint_world.py painting.png: the raw painting, before it becomes ASCII
    import sys
    paint()
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((1920, 1080)).save(sys.argv[1] if len(sys.argv) > 1 else 'painting.png')
