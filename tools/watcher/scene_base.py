# The Watcher: the still parts of the scene (land, castle, walls, roads), as night colours.
# Positions are written in a 240x67 "design" grid and scaled, so the layout stays easy to read.
#   GW=544 GH=153 ACTORS=0 ENGINE=1 python scene_base.py out.json [preview.png]
# ENGINE=1 leaves out everything the wallpaper draws live (sky, moon, clouds, flags' cloth, gate
# traffic, firelight) and adds an "engine" block: road paths, flag poles and key spots, in cells.
import math, random, json, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import os
W, H = int(os.environ.get('GW', 384)), int(os.environ.get('GH', 108))
KX, KY = W / 240, H / 67
rnd = random.Random(5)
ch = [[' '] * W for _ in range(H)]
fg = [[' '] * W for _ in range(H)]
PAL = {}
SHOW_OLD = os.environ.get('ACTORS', '1') == '1'   # ACTORS=0: leave out the old placeholder knight, horse, fire and village (new sprites go there)
ENGINE = os.environ.get('ENGINE', '0') == '1'
ROADS, FLAGS = [], []
SKIP = False
def put(x, y, c, k):
    if SKIP: return
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H: ch[y][x] = c; fg[y][x] = k
def X(v): return v * KX
def Y(v): return v * KY
for k, v in {
  'a': '#25335e', 'b': '#45599a', 'c': '#8aa0d8', 'S': '#e8eeff',
  'M': '#fff3cf', 'm': '#d8cfa6', 'G': '#4a5684',
  'l': '#232c4a', 'L': '#36416a',
  'u': '#1c2644', 'U': '#253256', 'v': '#33446e', 'V': '#4c6094', 'Z': '#aab8dc', 'z': '#7486b4', 'λ': '#b08a6a', 'κ': '#1e3866', 'ν': '#4a72aa', 'μ': '#dcdcd4', 'π': '#0f2418', 'ρ': '#1c3a26', 'σ': '#2e5a38',
  'h': '#1a2440', 'H': '#2c3a62', 'F': '#14261e', 'f': '#1f3a2a',          # far hills, forests
  'k': '#1e2438', 'K': '#2e3856', 'j': '#8a9ac8',
  'y': '#ffc85a', 'Y': '#ffe9a0', 'r': '#c8463e', 'R': '#e8c04a',
  'w': '#353c58', 'W': '#6a76a0', 'e': '#2e2834', 'E': '#5a4040',
  'p': '#203a28', 'P': '#2e5034', 'Q': '#3c6842', 'c2': None,
  'd': '#7a6c50', 'D': '#b8a67e', 'o': '#e0d0a4',                           # roads: edge, body, highlight
  'n': '#0e1610', 'N': '#1a2a1c', 'g': '#38583a', 'O': '#5a7a4a',
  's': '#3a3e48', 'T': '#666c7a',
  't': '#1f3a24', 'A': '#2f5a34', 'B': '#4a7e48', 'I': '#5a4028', 'i': '#3a2a1c',
  '0': '#ff9a3c', '1': '#ffd46a', '7': '#ffb060', 'x': '#a04a1c', 'X': '#7a5a3a',
  'q': '#4a2e18', 'C': '#6e4626', 'J': '#c08a50', 'Ω': '#141414', 'β': '#5a3a2a',
  '2': '#6a1e20', '3': '#b03a34', '4': '#3a4254', '5': '#5e6880', '6': '#c8d2ea',
  '8': '#7a6a42', '9': '#a08c50',                                          # fields
}.items():
    if v: PAL[k] = v
# keys must be one character
PAL = {k: v for k, v in PAL.items() if len(k) == 1}

def inpoly(px, py, pts):
    inside = False
    for i in range(len(pts)):
        (x1, y1), (x2, y2) = pts[i], pts[i - 1]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1: inside = not inside
    return inside
def solid(shapes, ox, oy, sc, mats, light=(1, -1)):
    """Supersampled silhouette -> dense fill with outline glyphs and a lit rim.
    Shapes are in units (1u = 1 design col, 2u = 1 design row) around design point (ox, oy), scaled by sc.
    mats: material -> (dark, mid, lit, fill chars, 'round' | 'straight')."""
    sc_x, sc_y = sc * KX, sc * KY
    pts = [q for _, kind, p in shapes for q in (p if kind == 'p' else [(p[0] - p[2], p[1] - p[3]), (p[0] + p[2], p[1] + p[3])])]
    x0 = int(X(ox) + min(q[0] for q in pts) * sc_x) - 1; x1 = int(X(ox) + max(q[0] for q in pts) * sc_x) + 2
    y0 = int(Y(oy) + min(q[1] for q in pts) * sc_y / 2) - 1; y1 = int(Y(oy) + max(q[1] for q in pts) * sc_y / 2) + 2
    SX, SY = 3, 6; mat = {}
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            hits = {}
            for sy in range(SY):
                for sx in range(SX):
                    ux = (x + (sx + .5) / SX - X(ox)) / sc_x; uy = ((y + (sy + .5) / SY - Y(oy)) * 2) / sc_y
                    for m_, kind, p in reversed(shapes):
                        if (kind == 'e' and ((ux - p[0]) / p[2]) ** 2 + ((uy - p[1]) / p[3]) ** 2 < 1) or (kind == 'p' and inpoly(ux, uy, p)):
                            hits[m_] = hits.get(m_, 0) + 1; break
            if sum(hits.values()) >= SX * SY * .42: mat[(x, y)] = max(hits, key=hits.get)
    for (x, y), m_ in mat.items():
        dark, mid, lit, fill, side = mats[m_]
        Lo, Ro, Uo, Do = (x - 1, y) not in mat, (x + 1, y) not in mat, (x, y - 1) not in mat, (x, y + 1) not in mat
        diff = lambda dx, dy: mat.get((x + dx, y + dy)) not in (None, m_)
        litside = (Ro and light[0] > 0) or (Lo and light[0] < 0) or Uo
        if Uo and Lo and not Ro: g = '/'
        elif Uo and Ro and not Lo: g = '\\'
        elif Lo and not Ro: g = '(' if side == 'round' else '|'
        elif Ro and not Lo: g = ')' if side == 'round' else '|'
        elif Uo: g = '_' if side == 'straight' else rnd.choice(fill)
        else: g = rnd.choice(fill)
        k = lit if litside else (mid if (Lo or Ro or Do or diff(0, -1) or rnd.random() < .3) else dark)
        put(x, y, g, k)
    return mat
def lerp_pts(pts, x):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if x1 <= x <= x2: return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return pts[-1][1]
def bez(pts, t):
    while len(pts) > 1: pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(pts, pts[1:])]
    return pts[0]

HZ = 36   # horizon row (design)
# ---------- sky ----------
SKIP = ENGINE
for y in range(int(Y(HZ))):
    for x in range(W):
        r = rnd.random()
        if r < .02: put(x, y, rnd.choice('.·'), 'a' if y > Y(22) else 'b')
        elif r < .025: put(x, y, rnd.choice('+*'), 'c')
        elif r < .0262: put(x, y, '*', 'S')
MX, MY, MR = X(150), Y(6), 4.5 * KY       # moon, low behind the castle
for y in range(H):
    for x in range(W):
        d = math.hypot((x - MX) / 2, y - MY)
        if d < MR:
            crater = math.sin(x * .45) * math.sin(y * .9) > .55 or math.hypot(x - MX + 14, y - MY + 4) < 3
            put(x, y, 'O' if d > MR - 1 else ('o' if crater else '@'), 'm' if crater or d > MR - 1 else 'M')
        elif d < MR + 4 and ch[y][x] == ' ' and rnd.random() < .4: put(x, y, '.', 'G')
for (cx0, cy0, w) in [(28, 5, 26), (98, 4, 30), (130, 24, 18), (228, 28, 14), (62, 14, 14), (240, 9, 18)]:
    for y in range(int(Y(cy0 - 2.2)), int(Y(cy0 + 2.2))):
        for x in range(int(X(cx0 - w)), int(X(cx0 + w))):
            v = 1 - ((x - X(cx0)) / X(w)) ** 2 - ((y - Y(cy0)) / Y(2.2)) ** 2 + rnd.uniform(-.15, .15)
            if v > .05: put(x, y, '~' if v < .45 else ('=' if v < .75 else '#'), 'l' if v < .45 else 'L')

SKIP = False
# ---------- mountains ----------
def range_layer(pts, top_snow, base, kdark, kmid, klit, jag=.6, snowline=None, snow=('Z', 'z'), density=.7):
    for x in range(W):
        dx = x / KX
        t = Y(lerp_pts(pts, dx)) + math.sin(x * 1.3) * jag + math.sin(x * .37) * jag
        tl, tr = Y(lerp_pts(pts, max(0, dx - .5))), Y(lerp_pts(pts, dx + .5))
        lit = tr > tl
        snow_k = snow
        for y in range(max(0, int(t)), int(Y(base))):
            snowy = snowline is not None and y < Y(snowline) + math.sin(x * .3) * 1.5 and y - t < Y(5)
            if y == int(t): c, k = ('/' if tr < tl else '\\'), (snow_k[0] if snowy else klit)
            elif snowy: c, k = rnd.choice('%#^*='), snow_k[0] if lit else snow_k[1]
            else:
                c = rnd.choice('/\\:;' if lit else ':;. ') if rnd.random() < density else ' '
                k = kmid if lit else kdark
            put(x, y, c, k)
# faint far range, then the main range: low and hazy, so the castle stands clearly in front
range_layer([(-1, 24), (20, 21), (35, 18), (75, 16), (95, 19), (120, 17), (150, 15), (175, 17), (210, 14), (241, 19)], 0, 30, 'h', 'h', 'H', jag=.6, snowline=18.5, snow=('G', 'H'), density=.3)
range_layer([(-1, 30), (14, 27), (26, 24.5), (38, 21.5), (48, 18), (53, 16.5), (57, 17.5), (62, 20), (70, 19.5), (80, 22.5), (92, 24.5), (104, 23), (116, 25),
             (128, 23), (140, 20), (147, 22), (156, 19), (166, 22.5), (176, 21), (190, 23.5), (200, 18.5), (212, 22), (222, 19.5), (232, 23), (241, 25)],
            0, 33, 'u', 'U', 'v', snowline=22.5, density=.5)
# far hills with forest
for x in range(W):
    t2 = Y(33.5 - 1.4 * math.sin(x / KX * .05 + 1) - .8 * math.sin(x / KX * .17))
    for y in range(int(t2), int(Y(HZ)) + 1):
        forest = math.sin(x * .07) + math.sin(x * .023 + 2) > .4
        put(x, y, ('^' if forest else '_') if y == int(t2) else rnd.choice('%&8' if forest else ':;.'), ('F' if forest else 'H') if y == int(t2) else ('f' if forest else 'h'))

# ---------- plains ----------
y0 = int(Y(HZ))
for y in range(y0, H):
    depth = (y - y0) / (H - y0)
    for x in range(W):
        c = ' ' if rnd.random() > .28 + depth * .6 else rnd.choice(",.'`" if depth < .4 else ",;'\"")
        put(x, y, c, 'Q' if depth > .5 and rnd.random() < .3 else 'P' if depth > .25 and rnd.random() < .5 else 'p')
# farm fields: strip fields around the town and the village, hedges at the edges
CROPS = [('=', '8'), ('|', 'A'), ('/', '9'), ('.', 'P')]
def field(poly, strip_dir=(1, .25), strips=6):
    P = [(X(a), Y(b)) for a, b in poly]
    xs, ys = [p[0] for p in P], [p[1] for p in P]
    proj = lambda x, y: x * strip_dir[1] - y * strip_dir[0] * 2
    pr = [proj(*p) for p in P]; lo, hi = min(pr), max(pr)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        for x in range(int(min(xs)), int(max(xs)) + 1):
            if not inpoly(x + .5, y + .5, P): continue
            edge = not all(inpoly(x + .5 + dx, y + .5 + dy, P) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if edge: put(x, y, rnd.choice('%&'), 'P'); continue
            c, k = CROPS[int((proj(x, y) - lo) / (hi - lo + 1e-9) * strips) % len(CROPS)]
            put(x, y, c if (x + y) % 2 == 0 or c == '=' else ' ', k)
for poly, d, n in [
    ([(152, 41.4), (178, 42.4), (180, 44.3), (150, 43.6)], (0, 1), 5),
    ([(190, 42.4), (213, 41.2), (218, 43.4), (190, 44.3)], (0, 1), 5),
    ([(150, 45.8), (181, 46.2), (187, 51.2), (146, 50.4)], (1, .1), 7),
    ([(193, 46.2), (230, 45.8), (233, 51), (198, 51.6)], (1, -.1), 7),
    ([(160, 52.6), (194, 53.4), (197, 56.4), (156, 55.8)], (0, 1), 4),
    ([(211, 52.6), (238, 51.8), (240, 56.4), (213, 57)], (1, .2), 6),
    ([(213, 60.6), (241, 61.2), (241, 67), (217, 67)], (1, -.3), 6),
    ([(112, 40.4), (140, 42.4), (146, 44.4), (116, 43.2)], (0, 1), 4),
    ([(196, 38.6), (210, 38.2), (212, 40.2), (199, 40.6)], (0, 1), 3),
]: field(poly, d, n)
for (wx, wy, wr) in [(106, 38.4, 5), (228, 38.6, 6), (140, 47.4, 4), (170, 61, 7), (236, 64, 4), (124, 44.6, 3)]:
    for y in range(int(Y(wy - wr / 2.4)), int(Y(wy + wr / 2.4)) + 1):
        for x in range(int(X(wx - wr)), int(X(wx + wr)) + 1):
            v = 1 - ((x - X(wx)) / X(wr)) ** 2 - ((y - Y(wy)) / Y(wr / 2.4)) ** 2 + rnd.uniform(-.3, .1)
            if v > 0: put(x, y, rnd.choice('&%@8'), 'B' if (x - X(wx)) > 0 and y < Y(wy) else 'A')

# ---------- pine forests ----------
def forest(poly):
    """Dense mixed woodland: a bumpy canopy line, broadleaf crowns and pines, lit tops, dark depths."""
    P = [(X(a), Y(b)) for a, b in poly]
    for y in range(int(min(p[1] for p in P)) - 2, int(max(p[1] for p in P)) + 1):
        for x in range(int(min(p[0] for p in P)), int(max(p[0] for p in P)) + 1):
            bump = 1.4 * math.sin(x * .9) + 1.1 * math.sin(x * .37 + 1) + .8 * math.sin(x * 2.3)
            if not inpoly(x + .5, y + .5 + max(0, bump), P): continue
            above = inpoly(x + .5, y - .5 + max(0, bump), P)
            pine = math.sin(x * .21) > .4
            r = rnd.random()
            if not above:
                put(x, y, ('^' if pine else rnd.choice('(@)&')), 'B' if r < .5 else 'σ')
            else:
                d = rnd.random()
                put(x, y, rnd.choice('A^|' if pine else '@&%8#'), 'σ' if d < .18 else 'A' if d < .38 else 'ρ' if d < .75 else 'π')
forest([(0, 31.8), (10, 30.8), (24, 31), (40, 32), (44, 35.6), (30, 36.4), (14, 37.6), (0, 38.8)])
forest([(52, 35.4), (70, 34), (88, 34.6), (102, 33.8), (116, 34.4), (115, 38), (102, 39.8), (86, 41), (70, 40.6), (56, 39.2)])
forest([(120, 33.6), (136, 33.2), (142, 35.6), (126, 36.2)])
forest([(222, 34.2), (240, 33.8), (240, 37.6), (226, 37.2)])

# ---------- roads: clear edges, body, perspective width ----------
def road(pts, wmax=4.5, wmin=1.0, path=None, n=2000):
    if path is None:
        path = []; ROADS.append(path)
    for i in range(n):
        x, y = bez([(X(a), Y(b)) for a, b in pts], i / (n - 1))
        if i % 10 == 0 or i == n - 1: path.append((round(x, 1), round(y, 1)))
        w = wmin + max(0, (y - Y(HZ))) / (H - Y(HZ)) * wmax * KX
        for dx in range(int(-w - 1), int(w) + 2):
            ad = abs(dx)
            if ad > w + .5: continue
            if ad >= w - .5: put(x + dx, y, '.', 'd')                       # verge
            else: put(x + dx, y, '=', 'o' if ad < w * .3 and rnd.random() < .3 else 'D')
GATE = (184, 37.6)
MARKET = (185, 46.6)          # crossroads below the town, on the high road
VIL = (204, 56.4)             # village on the south road
roads = [
  [(98, 37.1), (112, 39.6), (130, 41.6)], [(130, 41.6), (150, 44.4), MARKET],      # high road west, fading into the far valley
  [MARKET, (212, 44.6), (241, 42.6)],                                               # high road east
  [(186, 42.4), (185.5, 44), MARKET],                                             # gate road
  [MARKET, (189, 50), VIL], [VIL, (206, 61), (208, 67.5)],                          # south road through the village
  [(130, 41.6), (124, 38.6), (118, 36.4)],                                          # north-west pass
  [(214, 44.2), (224, 41.4), (232, 40.6), (241, 40.2)],                             # branch off the high road, east past the woods and out
  [VIL, (222, 58), (241, 59.6)],                                                    # village lane east
  [VIL, (180, 58), (156, 57.2)],                                                    # lane west to the mill
  [(70, 41.8), (56, 40.6), (48, 37.6), (49, 34)],                                    # valley road, up through the gap between the forests
  [(70, 41.8), (104, 47), (124, 54), (140, 57.4)], [(140, 57.4), (178, 59.8), (200, 64.6)],   # ... along the foot of the cliff to the south road
  [(118, 41), (130, 44), (131, 53.8)],                                               # link from the high road
]
# ...then climbing the mountain's flank and curling round it, out of sight
road([(49, 34), (46, 31.4), (34, 30.2), (20, 29.6), (8, 29.4), (-2, 29.2)], wmin=.7)   # along the mountain's flank and off the left edge
for r in roads: road(r)
# Haneef: every road should join up. These ends stopped a few cells short of the road they meet,
# so each gets a short stretch of road to the nearest point on it (and its path is extended to match).
for a, end, b in [(9, -1, 12), (12, -1, 5), (13, 0, 0), (13, -1, 11)]:   # indices into roads (the engine list has the flank road first, so +1 there)
    p = bez(roads[a], 1 if end else 0)
    q = min((bez(roads[b], i / 399) for i in range(400)), key=lambda q: math.hypot(q[0] - p[0], q[1] - p[1]))
    ext = []
    road([p, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), q], path=ext, n=200)
    if end: ROADS[a + 1] += ext[1:]                       # ROADS[0] is the flank road, so roads[a] is ROADS[a + 1]
    else: ROADS[a + 1][:0] = ext[::-1][:-1]
SKIP = not SHOW_OLD
# village: houses, a church and lit windows
vx, vy = X(VIL[0]), Y(VIL[1])
for (dx, dy) in [(-12, -3), (-7, -4), (-2, -3), (6, -4), (11, -3), (-10, 2), (-4, 3), (8, 2), (13, 3), (3, -5)]:
    x, y = int(vx + dx * KX * .9), int(vy + dy)
    put(x, y - 1, '/', 'E'); put(x + 1, y - 1, '"', 'E'); put(x + 2, y - 1, '\\', 'E')
    put(x, y, '|', 'e'); put(x + 1, y, '#' if rnd.random() < .6 else '_', 'y' if rnd.random() < .6 else 'e'); put(x + 2, y, '|', 'e')
cx_, cy_ = int(vx + 18), int(vy - 3)
for i, row in enumerate(["  +  ", " /^\\ ", " |#| ", "/___\\", "|[#]|"]):
    for j, c in enumerate(row):
        if c != ' ': put(cx_ + j, cy_ + i - 4, c, 'y' if c == '#' else ('R' if c == '+' else 'E'))
# windmill at the end of the west lane
mx, my = int(X(152)), int(Y(57.2))
for i, row in enumerate(["\\ /", " X ", "/#\\", "|_|"]):
    for j, c in enumerate(row):
        if c != ' ': put(mx + j, my + i - 3, c, 'y' if c == '#' else ('T' if i < 2 else 'e'))
# market cross and an inn at the crossroads
put(X(MARKET[0]) + 5, Y(MARKET[1]) - 1, '+', 'T'); put(X(MARKET[0]) + 5, Y(MARKET[1]), '|', 'T')
ix, iy = X(170), Y(45.6)
for i, row in enumerate(["  __/\\__ ", " /______\\", " |#|  |#|", " |_|[]|_|"]):
    for j, c in enumerate(row):
        if c != ' ': put(ix + j, iy + i - 3, c, 'y' if c == '#' else ('E' if i < 2 else 'e'))

SKIP = False
# ---------- castle, pushed back onto the horizon ----------
CX0, CB = 186, 35.2
SC = .6
rock = [('r', 'p', [(-44, 0), (-38, -6), (-30, -9), (-18, -11), (-6, -13), (8, -12), (18, -9), (30, -7), (40, -3), (44, 0)])]
solid(rock, CX0, CB, SC, {'r': ('s', 's', 'T', '%#/:', 'round')})
def box(x0, x1, y0, y1): return ('k', 'p', [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
cs = [
  box(-34, -28, -6, -24), ('k', 'p', [(-34, -24), (-32, -27), (-31, -24), (-29.5, -28), (-28, -24)]),          # ruined old tower, broken top
  box(-27, -13, -10, -40), ('k', 'p', [(-28.5, -40), (-11.5, -40), (-20, -54)]),                                # great keep, squat cone
  ('k', 'e', (-13, -34, 2.2, 3)), ('k', 'p', [(-15, -36), (-11, -36), (-13, -42)]),                             # turret clinging to it
  box(-13, 6, -12, -28), ('k', 'p', [(-14, -28), (7, -28), (2, -38), (-9, -38)]),                               # great hall, hipped roof
  box(4, 9, -12, -52), ('k', 'p', [(3, -52), (10, -52), (8.5, -84)]),                                           # thin spire, needle leaning right
  ('k', 'p', [(9, -34), (16, -30), (16, -27), (9, -30)]),                                                       # flying buttress
  box(15, 25, -9, -30), ('k', 'e', (20, -30, 5.6, 6)), ('k', 'p', [(19.5, -36), (20.5, -36), (20, -40)]),      # domed tower
  box(27, 31, -7, -20), ('k', 'p', [(26, -20), (32, -20), (29, -26)]),                                          # watchtower
  box(-6, -2, -28, -44), ('k', 'p', [(-7, -44), (-1, -44), (-4, -50)]),                                         # bell tower
]
solid(cs, CX0, CB, SC, {'k': ('k', 'K', 'j', '#%&8', 'straight')})
def C(dx, dy): return X(CX0 + dx * SC), Y(CB + dy * SC / 2)
for dx in range(-27, -12, 2): put(*C(dx, -40.8), '"', 'K')
for (dx, dy) in [(-24, -16), (-20, -22), (-16, -30), (-22, -34), (-10, -18), (-6, -16), (-1, -20), (3, -16), (6.5, -30), (6.5, -42), (18, -16), (22, -22),
                 (20, -28), (29, -12), (-4, -36), (-31, -14), (-8, -24)]:
    put(*C(dx, dy), rnd.choice('#:'), 'y')
put(*C(-4, -40), 'o', 'R')                                  # bell
# more windows: rows of lit and dark windows on every tower, arrow slits, a rose window on the hall
wr = random.Random(41)
for xs, ys, kind in [((-24, -20, -16), (-14, -20, -26, -32), 'win'), ((-10, -6, -2, 2), (-16, -20), 'tall'),
                     ((6.5,), (-20, -26, -36, -46), 'slit'), ((17, 20, 23), (-14, -20, -26), 'win'), ((29,), (-10, -16), 'slit'),
                     ((-4,), (-32,), 'slit'), ((-32, -30), (-10, -16), 'dead')]:
    for dx in xs:
        for dy in ys:
            x, y = C(dx, dy)
            if kind == 'dead': put(x, y, wr.choice(':.'), 'e'); continue
            lit = wr.random() < .62
            put(x, y, {'win': '#', 'tall': '|', 'slit': ':'}[kind], ('y' if wr.random() < .7 else 'Y') if lit else 'e')
            if kind == 'tall': put(x, y - 1, '^' if lit else '.', 'y' if lit else 'e')
x, y = C(-3, -24); put(x - 1, y, '(', 'R'); put(x, y, '*', 'Y'); put(x + 1, y, ')', 'R')     # rose window
# flags on every tower top, streaming downwind (here: to the right)
def flag(x, y, n, k, k2):
    x, y = int(x), int(y)
    put(x, y - 1, '|', 'K'); put(x, y - 2, '|', 'K')
    if ENGINE: FLAGS.append([x, y - 2, n, PAL[k], PAL[k2]]); return     # the wallpaper flies it with the wind
    for i in range(n): put(x + 1 + i, y - 2, '>' if i == n - 1 else ('=' if i % 2 == 0 else '~'), k if i < n - 1 or n < 3 else k2)
    for i in range(n - 1): put(x + 1 + i, y - 1, '~' if i % 2 else '-', k2 if i == 0 else k)
for i, (dx, top, n) in enumerate([(8.5, 84, 4), (-20, 54, 4), (29, 26, 3), (20, 40, 3), (-4, 50, 3), (-13, 42, 2), (2, 38, 2), (-9, 38, 2)]):
    x, y = C(dx, -top); flag(x, y, n, 'r' if i % 2 == 0 else 'R', 'R' if i % 2 == 0 else 'r')
# a long war banner hanging down the keep
x, y = C(-20, -37)
for r in range(6):
    put(x, y + r, '#', '3'); put(x + 1, y + r, '#' if r != 2 else '+', '3' if r != 2 else 'R')
put(x, y + 6, '\\', '3'); put(x + 1, y + 6, '/', '3'); put(x - 1, y - 1, '=', 'R'); put(x + 2, y - 1, '=', 'R'); put(x, y - 1, '=', 'R'); put(x + 1, y - 1, '=', 'R')
# ---------- a tall curtain wall that hides the town, bastions, a moat and a drawbridge ----------
def wall_top(dx): return 35.2 + 2.6 * (1 - ((dx - 186) / 33) ** 2) + .3 * math.sin(dx * .3)
WH = 3.4                                         # wall height in design rows (~5.5 cells)
def wall_y(dx): return wall_top(dx) + WH         # foot of the wall
for x in range(int(X(153)), int(X(220))):
    dx = x / KX; t, b = int(Y(wall_top(dx))), int(Y(wall_y(dx)))
    put(x, t - 1, '[' if x % 3 == 0 else (']' if x % 3 == 1 else ' '), 'W')
    put(x, t, '=', 'W')
    for y in range(t + 1, b + 1):
        put(x, y, '|' if (x + (y // 2) * 3) % 6 == 0 else ('_' if y % 2 == 0 and x % 6 == 3 else '#'), 'w')
    for y in range(b + 1, b + 2): put(x, y, '~', 'ν' if (x + y) % 3 else 'κ')        # moat
def bastion(tx, kind, extra=3):
    x = int(X(tx)); t, b = int(Y(wall_top(tx))) - extra, int(Y(wall_y(tx)))
    w = 5
    for y in range(t, b + 1):
        for i in range(w + 1): put(x + i, y, '(' if i == 0 else (')' if i == w else ('#' if (y + i) % 4 else '%')), 'W' if i in (0, w) else 'w')
    if kind == 'cone':
        for i in range(3): put(x + i, t - 1 - i, '/', 'W'); put(x + w - i, t - 1 - i, '\\', 'W')
        put(x + 3, t - 4, '^', 'r')
    else:
        for i in range(0, w + 1, 2): put(x + i, t - 1, '[', 'W'); put(x + i + 1, t - 1, ']', 'W')
    put(x + 2, t + 2, '#', 'y'); put(x + 3, b - 2, ':', 'K')
for tx, kind in [(153, 'flat'), (164, 'cone'), (174, 'flat'), (198, 'flat'), (208, 'cone'), (218, 'flat')]: bastion(tx, kind)
# ---------- weathering: the wall has seen better days ----------
wr = random.Random(77)
for x in range(int(X(153)), int(X(220))):
    t = int(Y(wall_top(x / KX)))
    if wr.random() < .2: put(x, t - 1, ' ', 'W')                                   # merlons that fell off
    elif wr.random() < .06: put(x, t - 1, '.', 'T')
    if fg[t - 1][x] == ' ' and wr.random() < .5: put(x, t + 1, ':', 'e')           # rain stains below the gaps
for k in range(12):                                                               # cracks running down the stone
    x = wr.randint(int(X(155)), int(X(218))); t = int(Y(wall_top(x / KX))); b = int(Y(wall_y(x / KX)))
    y = t + 1 + wr.randint(0, 1); d = wr.choice((-1, 1))
    while y < b:
        put(x, y, '/' if d < 0 else '\\', 'e'); y += 1
        if wr.random() < .5: x += d
for k in range(70):                                                               # moss along the damp foot of the wall
    x = wr.randint(int(X(154)), int(X(219))); b = int(Y(wall_y(x / KX)))
    put(x, b - wr.randint(0, 2), wr.choice(',;"\''), wr.choice('gOP'))
for k in range(8):                                                                # ivy climbing up
    x = wr.randint(int(X(154)), int(X(219))); t = int(Y(wall_top(x / KX))); b = int(Y(wall_y(x / KX)))
    for y in range(t + wr.randint(1, 3), b + 1): put(x + wr.choice((0, 0, 1)), y, wr.choice('%&;}{'), wr.choice('PQg'))
# a breach right of the gate, patched with timber, rubble spilling into the moat
for x in range(int(X(191)), int(X(193.6))):
    t = int(Y(wall_top(x / KX))); depth = 2 + (1 if x % 3 == 1 else 0)
    for y in range(t - 1, t + depth): put(x, y, ' ', 'w')
    put(x, t + depth, wr.choice('^/\\'), 'W')
    put(x, t + depth + 1, '=', 'X')
    b = int(Y(wall_y(x / KX))); put(x, b + 1, wr.choice('o.%@'), 'T')
for x in (int(X(190.6)), int(X(193.8))): put(x, int(Y(wall_top(x / KX))) + 1, '|', 'X')    # props holding it up
# gatehouse with twin towers, portcullis and a lowered drawbridge over the moat
GATE = (186, wall_y(186))
gx, gb = int(X(186)) - 8, int(Y(wall_y(186)))
gt = gb - 10
for y in range(gt, gb + 1):
    for x in range(gx, gx + 17): put(x, y, '#' if (x + y) % 4 else '%', 'w')
for x in (gx, gx + 16): 
    for y in range(gt - 2, gb + 1): put(x, y, '|', 'W')
for x in range(gx, gx + 17, 2): put(x, gt - 1, '[', 'W'); put(x + 1, gt - 1, ']', 'W')
for side in (gx, gx + 12):
    for i in range(5): put(side + i, gt - 2, '[' if i % 2 == 0 else ']', 'W')
    put(side + 2, gt - 3, '^', 'r')
for y in range(gb - 5, gb + 1):                     # the arch
    half = 1 if y == gb - 5 else 2 if y == gb - 4 else 3
    for x in range(gx + 8 - half, gx + 9 + half): put(x, y, ' ', 'w')
    put(gx + 7 - half, y, '(' if y < gb - 2 else '|', 'W'); put(gx + 9 + half, y, ')' if y < gb - 2 else '|', 'W')
for x in range(gx + 6, gx + 11): put(x, gb - 4, '#', 'T')        # portcullis, raised
put(gx + 2, gb - 4, '*', 'y'); put(gx + 14, gb - 4, '*', 'y'); put(gx + 8, gt + 2, '#', 'y'); put(gx + 4, gt + 2, '#', 'y'); put(gx + 12, gt + 2, '#', 'y')
for bx in (gx + 3, gx + 13):                                       # banners either side of the arch
    for r in range(4): put(bx, gt + 2 + r, '#' if r != 1 else '+', '3' if r != 1 else 'R')
    put(bx, gt + 6, 'v', '3')
for i, bx in enumerate((gx + 2, gx + 14)): flag(bx, gt - 3, 3, 'R' if i else 'r', 'r' if i else 'R')
for x in range(gx + 5, gx + 12): put(x, gb + 1, '=', 'X')       # drawbridge
for tx in [157, 161, 169, 178, 194, 203, 212, 215]:              # guards on the wall walk
    x = int(X(tx)); t = int(Y(wall_top(tx)))
    put(x, t - 2, 'o', '5'); put(x, t - 1, 'A', '5'); put(x + 1, t - 2, '|', '6')
SKIP = ENGINE   # gate traffic is live in the wallpaper
for (px, py, k) in [(185.4, GATE[1] - .6, 'β'), (186.8, GATE[1] + 1.4, '3'), (184.8, GATE[1] + 3.2, '5'), (186.4, GATE[1] + 5, 'X')]:
    x, y = int(X(px)), int(Y(py)); put(x, y - 1, 'o', 'λ'); put(x, y, rnd.choice('AHX'), k)
x, y = int(X(183.6)), int(Y(GATE[1] + 4.2))                       # a cart
put(x - 3, y, '[', 'X'); put(x - 2, y, '#', 'J'); put(x - 1, y, ']', 'X'); put(x - 3, y + 1, 'o', 'β'); put(x - 1, y + 1, 'o', 'β')
SKIP = False

# ---------- the hill: higher at the back-left, a cliff on the right ----------
def ledge(dx):
    base = 50 + .6 * math.sin(dx * .2) if dx < 40 else 50 + (dx - 40) / 30 * 6 if dx < 70 else 56 + .6 * math.sin(dx * .15)
    return base if dx < 116 else base + (dx - 116) ** 1.6 * .9
for x in range(int(X(135))):
    dx = x / KX; top = Y(ledge(dx))
    for y in range(max(0, int(top)), H):
        cliff = dx > 112 and y - top < (dx - 108) * 2.5
        if y == int(top): put(x, y, rnd.choice('"\',`') if not cliff else '\\', 'O' if not cliff else 'T')
        elif cliff: put(x, y, rnd.choice('|/#%:'), 'T' if rnd.random() < .4 else 's')
        else:
            r = rnd.random()
            put(x, y, '#' if r < .2 else '%' if r < .4 else ';' if r < .65 else ',', 'g' if y - top < 3 else 'N' if y - top < 9 else 'n')
for (rx, ry, rw) in [(36, 60, 5), (112, 60, 5), (100, 64, 6), (50, 66, 4), (8, 55, 4)]:
    solid([('r', 'e', (0, 0, rw, 3.2))], rx, ry, 1, {'r': ('s', 's', 'T', '@%#', 'round')}, light=(1, -1))
for i in range(220):
    x = rnd.uniform(0, X(116)); y = Y(ledge(x / KX)) + rnd.uniform(0, 5)
    put(x, y - 1, rnd.choice('\\|/,'), 'O')

# ---------- tree, farther back on the hill ----------
TS = .7; TX, TY = 18, 50.6
solid([('o', 'p', [(-2.2, 0), (2.8, 0), (1.6, -24), (-1.1, -24)]), ('o', 'p', [(-1, -18), (0, -20), (-9, -30), (-10, -28)]),
       ('o', 'p', [(1, -17), (1.5, -19), (10, -28), (9, -30)]), ('o', 'p', [(-2.2, 0), (-5, .5), (-2, -2)]), ('o', 'p', [(2.8, 0), (6, .5), (2.5, -2)])],
      TX, TY, TS, {'o': ('i', 'i', 'I', '|][', 'straight')}, light=(1, -1))
for y in range(int(Y(TY - 22 * TS)), int(Y(TY - 6 * TS))):
    for x in range(int(X(TX - 20 * TS)), int(X(TX + 20 * TS))):
        dx, dy = x / KX, y / KY
        v = 1 - ((dx - TX - 1) / (17 * TS)) ** 2 - ((dy - (TY - 15 * TS)) / (7.5 * TS)) ** 2 + rnd.uniform(-.3, .15)
        v2 = 1 - ((dx - TX + 7 * TS) / (8 * TS)) ** 2 - ((dy - (TY - 10 * TS)) / (4.5 * TS)) ** 2 + rnd.uniform(-.3, .15)
        if max(v, v2) > 0 and (fg[y][x] not in 'iI' or rnd.random() < .5):
            put(x, y, rnd.choice('@&%#*8'), 'B' if dx > TX + 3 and dy < TY - 15 * TS else 'A' if dx > TX - 4 else 't')

SKIP = not SHOW_OLD
# ---------- horse, tied to the tree, facing it ----------
hs = [
  ('tail', 'p', [(2, -29), (-3, -22), (-4, -10), (-1, -7), (0, -12), (1, -20), (5, -27)]),
  ('legd', 'p', [(9, -18), (14, -18), (13, -9), (13, -2.5), (10, -2.5), (10, -9)]),
  ('legd', 'p', [(32, -18), (36.5, -18), (36, -2.5), (33, -2.5)]),
  ('leg', 'p', [(3, -20), (10, -18), (9, -9), (9.5, -2.5), (6, -2.5), (5.5, -10)]),
  ('leg', 'p', [(27.5, -18), (32, -18), (31.5, -2.5), (28, -2.5)]),
  ('hoof', 'p', [(5.5, -2.5), (10, -2.5), (10.5, 0), (5, 0)]), ('hoof', 'p', [(9.5, -2.5), (13.5, -2.5), (14, 0), (9, 0)]),
  ('hoof', 'p', [(27.5, -2.5), (32, -2.5), (32.5, 0), (27, 0)]), ('hoof', 'p', [(32.5, -2.5), (36.5, -2.5), (37, 0), (32, 0)]),
  ('body', 'e', (9, -24.5, 8.5, 9)), ('body', 'e', (20, -24, 13, 8.5)), ('body', 'e', (31, -25, 7, 9.5)),
  ('body', 'p', [(29, -33), (37, -20), (45, -36), (40, -42)]),
  ('body', 'e', (42.5, -39, 4.5, 4)),
  ('body', 'p', [(40, -42), (46, -36), (52, -24), (55, -23), (56, -27), (48, -41), (43, -43.5)]),   # head lowered, grazing
  ('body', 'p', [(41, -42), (44, -43), (42.5, -48)]),
  ('mane', 'p', [(28, -32), (31.5, -34.5), (41.5, -43.5), (38.5, -42.5)]),
  ('cloth', 'p', [(13, -32), (26, -32), (26.5, -20), (12.5, -20)]),
  ('trim', 'p', [(12.5, -21.5), (26.5, -21.5), (26.5, -20), (12.5, -20)]),
  ('saddle', 'e', (19.5, -33, 6.5, 2.4)),
]
HS, HX, HY = .62, 60, 52.4
hs = [(m_, k, (tuple((-p[0], p[1], p[2], p[3])) if k == 'e' else [(-a, b) for a, b in p])) for m_, k, p in hs]   # mirror: face left, toward the tree
solid(hs, HX, HY, HS, {'body': ('q', 'C', 'J', '%#&8@', 'round'), 'leg': ('C', 'C', 'J', '|#', 'straight'), 'legd': ('q', 'q', 'C', '|#', 'straight'),
      'hoof': ('Ω', 'Ω', 's', '#', 'straight'), 'tail': ('Ω', 'Ω', 'C', '}){', 'round'), 'mane': ('Ω', 'Ω', 'C', '{/(', 'round'),
      'cloth': ('2', '2', '3', '#%=', 'straight'), 'trim': ('R', 'R', 'Y', '~', 'straight'), 'saddle': ('β', 'β', 'X', '=', 'round')})
def U(ux, uy): return X(HX - ux * HS), Y(HY + uy * HS / 2)
put(*U(46, -38), 'o', 'S'); put(*U(54.5, -25), '.', 'Ω')
bx, by = U(53, -26); tx_, ty_ = X(TX + 1.5), Y(TY - 6)
for i in range(16): t = i / 15; put(bx + (tx_ - bx) * t, by + (ty_ - by) * t + 2 * math.sin(t * math.pi), '~', 'β')   # tether rope

SKIP = False
# ---------- campfire, nearer the camera ----------
FX, FY = X(84), Y(62.5)
fire = ["   )    ", "  ( ) ) ", " ) (^) (", " (/\\W/\\)", "  \\###/ ", "=oo#XX#oo="]
firec = ["   0    ", "  0 1 0 ", " 0 111 0", " 01111 0", "  x0x0x ", "XXXxxxXXX"]
SKIP = not SHOW_OLD
for i, (row, kr) in enumerate(zip(fire, firec)):
    for j, (c, k) in enumerate(zip(row, kr)):
        if c != ' ': put(FX + j, FY + i - 5, c, k if k in PAL else '0')
for (dx, dy) in [(3, -9), (5, -12), (2, -15), (6, -18)]: put(FX + dx, FY + dy, '.', '0')
SKIP = False
for y in range(int(FY - 9), int(FY + 7)) if not ENGINE else ():   # live firelight in the wallpaper
    for x in range(int(FX - 26), int(FX + 32)):
        d = math.hypot((x - FX - 4) / 2, y - FY)
        if d < 9 and 0 <= x < W and 0 <= y < H and fg[y][x] in 'nNgOtsT': fg[y][x] = '7' if d < 4.5 else 'X'
SKIP = not SHOW_OLD
# his old helmet, resting by the fire
solid([('h', 'e', (0, 0, 3, 2.6)), ('h', 'p', [(-3.4, 0), (3.4, 0), (3.4, 1), (-3.4, 1)])], 56, 65.4, 1, {'h': ('4', '5', '6', '@#', 'round')}, light=(1, -1))
put(X(56) - 1, Y(65.2), '=', 'Ω'); put(X(56), Y(65.2), '=', 'Ω')

SKIP = False
# ---------- wind: faint streaks showing which way it blows (left to right here) ----------
SKIP = ENGINE
wr = random.Random(3)
for i in range(70):
    x0, y0 = wr.uniform(0, W), wr.uniform(H * .08, H * .75)
    for j in range(wr.randint(3, 7)):
        x, y = int(x0 + j), int(y0 + j * .12)
        if 0 <= x < W and 0 <= y < H and ch[y][x] in ' .,`\'': put(x, y, '-' if j % 3 else '~', 'c' if j > 1 else 'b')

SKIP = not SHOW_OLD
# ---------- the knight: a commander in his prime, no helmet, standing by the fire ----------
KNIGHT = [
    "        _,~~~,_",
    "       /~~~~~~~\\",
    "      (~~~~~~~~~)",
    "      |~~~   o  \\",
    "      |~~       >",
    "       \\~   ,,,/",
    "        \\  ,,,/",
    "     ____)   (____",
    "    /   |\\___/|   \\",
    "   /   /#######\\   \\",
    "  /   /#########\\   \\",
    " /   |#####+#####|\\  \\",
    "|    |####/|\\####|| \\ \\",
    "|    |#####|#####||  \\ \\",
    "|    |###########||   \\ \\",
    "|    |===[##]====||    (@)",
    "|    |###########||     |",
    "|    |#####|#####||     |",
    "|   /|  |     |  |      |",
    "|  / |  |     |  |      |",
    "| /  |  |     |  |      |",
    "|/   |  |     |  |      |",
    "/    |  |     |  |      |",
    "     |  |     |  |      V",
    "     |  |     |  |",
    "    _|  |_   _|  |_",
    "   (_____)   (_____)",
]
def kcol(r, c, ch_):
    if r <= 6:
        if ch_ == '~': return 'C'
        if ch_ == 'o': return 'Ω'
        if ch_ == ',': return 'q'
        return 'C' if c <= 7 else 'λ'
    if r >= 25: return 'Ω'
    if c <= 4 or (r == 7 and c <= 8): return '2'
    if r <= 17:
        if ch_ == '#': return '3'
        if ch_ in '+[]': return 'R'
        if ch_ == '=': return 'β'
        if ch_ in '(@)' and c >= 22: return 'λ'
        return '6' if c >= 18 else '5'
    return '6' if c >= 22 else '5'
kx0, ky0 = int(X(62)), int(Y(67)) - len(KNIGHT)
for r, row in enumerate(KNIGHT):           # clear the grass behind him so he reads as one shape
    st = len(row) - len(row.lstrip()); en = len(row.rstrip())
    for c in range(st, en): put(kx0 + c, ky0 + r, ' ', 'n')
for r, row in enumerate(KNIGHT):
    for c, chr_ in enumerate(row):
        if chr_ != ' ': put(kx0 + c, ky0 + r, chr_, kcol(r, c, chr_))
# firelight on his right side
for r in range(len(KNIGHT)):
    for c in range(len(KNIGHT[r]) - 3, len(KNIGHT[r])):
        if KNIGHT[r][c] != ' ' and fg[ky0 + r][kx0 + c] in '56': fg[ky0 + r][kx0 + c] = '7'

SKIP = False
assert len(PAL) <= 84, len(PAL)
out = {"name": "The Watcher (base, night)", "bg": "#05070f", "palette": PAL,
       "chars": [''.join(r) for r in ch], "fg": [''.join(r) for r in fg]}
if ENGINE:
    out["engine"] = {
        "roads": ROADS, "flags": FLAGS, "kx": KX, "ky": KY, "horizon": Y(HZ),
        "gate": [X(186), Y(wall_y(186))], "market": [X(MARKET[0]), Y(MARKET[1])], "village": [X(VIL[0]), Y(VIL[1])],
        "fire": [FX, FY], "tree": [X(TX), Y(TY)], "mill": [X(156), Y(57.2)],
        "hill": [round(Y(ledge(x / KX)), 2) for x in range(int(X(135)))],     # top of the knight's hill, per column
        "wall": [[x, int(Y(wall_top(x / KX)))] for x in range(int(X(153)), int(X(220)))],
    }
json.dump(out, open(sys.argv[1], 'w'), indent=1 if not ENGINE else None, ensure_ascii=False)
if len(sys.argv) < 3: sys.exit()
CW, CH = 1920 / W, 1080 / H
font = ImageFont.truetype('/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf', max(4, round(CW * 1.65)))
img = Image.new('RGB', (1920, 1080), '#05070f'); dr = ImageDraw.Draw(img)
for y in range(H):
    for x in range(W):
        if ch[y][x] != ' ': dr.text((x * CW, y * CH), ch[y][x], font=font, fill=PAL[fg[y][x]])
glow = img.resize((W * 2, H * 3)).filter(ImageFilter.GaussianBlur(3)).resize(img.size)
ImageChops.screen(img, glow).save(sys.argv[2])
