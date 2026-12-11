"""Bake the still scene for The Watcher into art/watcher/base.json.

    python tools/watcher/bake_base.py [preview.png]

1. scene_base.py draws the land, castle and roads (night colours, one key per material).
2. Each key also gets a day colour and a class, so the wallpaper can light it for any hour and season.
3. The village buildings are stamped in, spread out along the lanes (drawn with the sprite pipeline).
4. Gaps between glyphs on the land take their nearest neighbour's key, so the wallpaper can fill
   the background behind them by day without painting the sky.
"""
import json, math, os, subprocess, sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
OUT = HERE.parent.parent / 'art' / 'watcher'
W, H = int(os.environ.get("WW", 720)), int(os.environ.get("WH", 203))   # grid size; 1920x1080 at 720 columns gives 1:2 cells

# Day colour and class for every night key in scene_base.py.
# Classes: g grass, t trees, c crops, r road, s stone, m mountain, n mountain snow, w water,
# L window light, f flag/banner cloth, d wood, x fire, k dark (doors, unlit windows)
DAY = {
    'h': ('#71839f', 'm'), 'H': ('#8b9cb8', 'm'), 'G': ('#c4cfe2', 'n'),
    'u': ('#6a7c8a', 'm'), 'U': ('#81919e', 'm'), 'v': ('#97a7bd', 'm'), 'V': ('#a8b6ca', 'm'),
    'Z': ('#f2f6ff', 'n'), 'z': ('#c2cde2', 'n'),
    'F': ('#41693d', 't'), 'f': ('#4b7748', 't'),
    'π': ('#244a24', 't'), 'ρ': ('#2f5e2c', 't'), 'σ': ('#4b863d', 't'), 'A': ('#4a7f35', 't'), 'B': ('#6aa34a', 't'), 't': ('#356a30', 't'),
    'n': ('#2f4c22', 'g'), 'N': ('#3f5d2e', 'g'), 'g': ('#5f8a42', 'g'), 'O': ('#8aab5a', 'g'),
    'p': ('#628f45', 'g'), 'P': ('#75a453', 'g'), 'Q': ('#82b05a', 'g'),
    'd': ('#9a8862', 'r'), 'D': ('#c6b28a', 'r'), 'o': ('#e0d0a6', 'r'),
    '8': ('#bfa452', 'c'), '9': ('#d6ba62', 'c'),
    's': ('#7a7974', 's'), 'T': ('#a3a198', 's'), 'k': ('#8b8a8c', 's'), 'K': ('#a3a2a3', 's'), 'j': ('#d6d4d0', 's'),
    'w': ('#8c897f', 's'), 'W': ('#b3afa4', 's'), 'e': ('#4a4242', 'k'),
    '4': ('#5a6070', 's'), '5': ('#8a93a6', 's'), '6': ('#e6e9f0', 's'),
    'ν': ('#4b88c6', 'w'), 'κ': ('#2c5b92', 'w'),
    'y': ('#3c3a40', 'L'), 'Y': ('#4a4850', 'L'),
    '0': ('#ff9a3c', 'x'), '1': ('#ffd46a', 'x'), '7': ('#ffb060', 'x'), 'x': ('#a04a1c', 'x'),
    'r': ('#cf3f38', 'f'), 'R': ('#efc744', 'f'), '2': ('#8a2a28', 'f'), '3': ('#c63f39', 'f'),
    'q': ('#6a4426', 'd'), 'C': ('#8a5a32', 'd'), 'J': ('#cfa060', 'd'), 'X': ('#9a7448', 'd'),
    'i': ('#5a4028', 'd'), 'I': ('#7a5834', 'd'), 'β': ('#7a5038', 'd'), 'λ': ('#cfa888', 'd'),
    'E': ('#7a5450', 'd'), 'Ω': ('#2a2a2a', 'k'),
    'a': ('#ffffff', 'k'), 'b': ('#ffffff', 'k'), 'c': ('#ffffff', 'k'), 'S': ('#ffffff', 'k'),   # sky keys, unused with ENGINE=1
    'M': ('#ffffff', 'k'), 'm': ('#ffffff', 'k'), 'l': ('#ffffff', 'k'), 'L': ('#ffffff', 'k'),
}
NIGHT = (.42, .47, .7)   # stamped sprites have no designed night colour: moonlight is dim and blue


def hexrgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def rgbhex(c): return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in c)


SX, SY = W / 544, H / 153   # the layout was tuned on a 544x153 grid; everything in cells scales from it


def person_rows(y):
    """How tall a standing person is (in rows) at screen row y: the depth rule the wallpaper sizes travellers by."""
    return max(3.0, min(10.0, 4.4 + (y / SY - 94) * .1)) * SY


def house_rows(y):
    """Buildings use a gentler rule, so the village doesn't crowd its lanes."""
    return max(3.0, min(9.0, 4 + (y / SY - 94) * .07)) * SY


def run_scene():
    env = dict(os.environ, GW=str(W), GH=str(H), ACTORS='0', ENGINE='1')
    tmp = HERE / '_base_raw.json'
    subprocess.run([sys.executable, str(HERE / 'scene_base.py'), str(tmp)], env=env, check=True)
    d = json.loads(tmp.read_text(encoding='utf-8'))
    tmp.unlink()
    return d


def main(preview=None):
    d = run_scene()
    eng = d['engine']
    keys = [{'n': '#000000', 'd': '#000000', 'c': 'sky'}]           # 0 = sky
    kidx = {}
    for k, night in d['palette'].items():
        day, cls = DAY.get(k, (night, 'k'))   # keys the scene doesn't use
        kidx[k] = len(keys)
        keys.append({'n': night, 'd': day, 'c': cls})
    glyph = [list(r.ljust(W)) for r in d['chars']]
    key = [[kidx.get(k, 0) if c != ' ' else -1 for c, k in zip(glyph[y], d['fg'][y].ljust(W))] for y in range(H)]

    # ---------- the village: small houses lining the lanes, never on them ----------
    import buildings as B
    roads = eng['roads']
    CLS = [keys[k]['c'] if k > 0 else None for k in range(len(keys))]
    def cls_at(x, y):
        k = key[y][x]
        return CLS[k] if k > 0 else ('land' if y > eng['horizon'] + 2 else None)
    road_cells = {(x, y) for y in range(H) for x in range(W) if cls_at(x, y) == 'r'}
    near_road = {(x + dx, y + dy) for x, y in road_cells for dx in (-2, -1, 0, 1, 2) for dy in (-1, 0, 1)}
    taken = set()          # buildings and lamps so far, with a little space kept round each
    stamp_keys = {}
    chimneys = []
    B.SMOKE = False
    from hdlib import CW, CH, SS
    MIRROR = str.maketrans('/\\()[]{}<>', '\\/)(][}{><')
    def key_for(col, lit, cls=None):
        v = [u / 255 for u in hexrgb(col)]
        q = rgbhex([round(u * 255 / 6) * 6 for u in v])           # merge near-identical colours
        if (q, lit, cls) not in stamp_keys:
            stamp_keys[(q, lit, cls)] = len(keys)
            if cls: keys.append({'n': rgbhex([u * 255 * n for u, n in zip(v, NIGHT)]), 'd': q, 'c': cls})
            elif lit: keys.append({'n': q, 'd': '#3a3a42', 'c': 'L'})
            else: keys.append({'n': rgbhex([u * 255 * n for u, n in zip(v, NIGHT)]), 'd': q, 'c': 'b'})
            CLS.append(keys[-1]['c'])
        return stamp_keys[(q, lit, cls)]
    def render(pic, flip):
        spr = pic.ascii()
        w = max(len(r) for r in spr.rows)
        rows, ks_, lit_ = spr.rows, spr.keys, spr.lit
        if flip:   # turn the house round, so the street doesn't all face one way
            rows = [r.ljust(w)[::-1].translate(MIRROR) for r in rows]
            ks_ = [k.ljust(w)[::-1] for k in ks_]
            lit_ = [g.ljust(w)[::-1] for g in lit_]
        return spr, w, rows, ks_, lit_
    def cells_of(rows, w, bx, by):
        x0, y0 = int(bx - w / 2), int(by - len(rows) + 1)
        return [(x0 + c, y0 + r) for r, row in enumerate(rows) for c, g in enumerate(row) if g != ' ']
    def fits(cells, margin):
        for x, y in cells:
            if not (0 <= x < W and 0 <= y < H) or (x, y) in near_road or (x, y) in taken: return False
            if cls_at(x, y) not in ('g', 'c', 'land'): return False
        return True
    def claim(cells, mx, my):
        taken.update((x + dx, y + dy) for x, y in cells for dx in range(-mx, mx + 1) for dy in range(-my, my + 1))
    def stamp(pic, bx, by, flip, render_=None):
        spr, w, rows, ks_, lit_ = render_ or render(pic, flip)
        x0, y0 = int(bx - w / 2), int(by - len(rows) + 1)
        for ux, uy in getattr(pic, 'chimneys', []):    # where the live smoke comes out
            cx = -spr.left + ux * pic.ppu / (CW * SS)
            chimneys.append([round(x0 + (w - 1 - cx if flip else cx)), round(y0 - spr.top + uy * pic.ppu / (CH * SS)) - 1])
        for r, (row, ks, lt) in enumerate(zip(rows, ks_, lit_)):
            for c, g in enumerate(row):
                x, y = x0 + c, y0 + r
                if g == ' ' or not (0 <= x < W and 0 <= y < H): continue
                glyph[y][x] = g; key[y][x] = key_for(spr.pal[ks[c]], c < len(lt) and lt[c] == '1')
    def place(fn, ri, t, side, scale, flip):
        """Find the nearest free spot to a point on a road, on the given side of it, and stamp the building there."""
        pts = roads[ri]
        cache = {}
        for d in range(0, int(30 * SY)):
            for dt in (0, .03, -.03, .06, -.06, .1, -.1, .15, -.15):
                tt = min(1, max(0, t + dt))
                rx, ry = pts[min(len(pts) - 1, int(tt * (len(pts) - 1)))]
                size = max(3, round(house_rows(ry) * scale))
                if size not in cache:
                    pic = fn(size); cache[size] = (pic, render(pic, flip))
                pic, rend = cache[size]
                _, w, rows, _, _ = rend
                h = len(rows)
                bx, by = {'n': (rx, ry - 2 - d), 's': (rx, ry + 2 + d + h), 'w': (rx - w / 2 - 3 - d * 2, ry + h / 3), 'e': (rx + w / 2 + 3 + d * 2, ry + h / 3)}[side]
                cells = cells_of(rows, w, bx, by)
                if fits(cells, 1):
                    claim(cells, round(3 * SX), round(1 * SY))
                    return (by, pic, bx, flip, rend)
        print('no room for', fn.__name__, 'on road', ri, 'last try at', round(bx), round(by), 'blocked by',
              sorted({'edge' if not (0 <= x < W and 0 <= y < H) else 'road' if (x, y) in near_road else 'taken' if (x, y) in taken else cls_at(x, y)
                      for x, y in cells if not (0 <= x < W and 0 <= y < H) or (x, y) in near_road or (x, y) in taken or cls_at(x, y) not in ('g', 'c', 'land')}))
    # Haneef: houses sat on the roads. Now each one is smaller and placed on free grass beside its lane,
    # with space round it: (building, road, how far along it, side of the road, size, turned round).
    # Roads: 4 gate road, 5 market to village, 6 south road, 9 lane east, 10 lane west to the mill, 13 valley road.
    village = [
        (B.church, 10, .82, 'n', 2.1, False), (B.inn, 3, .3, 's', 1.7, False), (B.blacksmith, 5, .62, 'e', 1.5, True),
        (B.well, 10, .04, 's', .9, False), (B.market_cross, 3, .03, 'n', .9, False),
        (B.cottage, 10, .2, 'n', 1.35, True), (B.timber_house, 10, .42, 'n', 1.45, False), (B.cottage, 10, .66, 'n', 1.3, False),
        (B.stone_house, 10, .3, 's', 1.35, True), (B.cottage, 10, .6, 's', 1.3, False),
        (B.timber_house, 9, .25, 'n', 1.45, True), (B.stone_house, 9, .8, 'n', 1.35, False),
        (B.cottage, 9, .3, 's', 1.3, True), (B.timber_house, 9, .85, 's', 1.4, False),
        (B.farmhouse, 12, .85, 's', 1.35, False), (B.cottage, 4, .5, 'w', 1.2, False), (B.stone_house, 5, .3, 'w', 1.3, True),
    ]
    mx, my = eng['mill']                                     # keep the windmill's ground clear
    taken.update((x, y) for x in range(round(mx - 26 * SX), round(mx - 2 * SX)) for y in range(round(my - 30 * SY), round(my)))
    placed = [p for p in (place(*v) for v in village) if p]
    for by, pic, bx, flip, rend in sorted(placed, key=lambda p: p[0]):     # back to front
        stamp(pic, bx, by, flip, rend)

    # ---------- lampposts along the roads, torches on the castle walls ----------
    hz = eng['horizon']
    post = key_for('#5a4028', False, 'd'); cap = key_for('#3a3a40', False, 'k')
    lantern = len(keys); keys.append({'n': '#ffcc70', 'd': '#6a6458', 'c': 'l'}); CLS.append('l')
    flame = len(keys); keys.append({'n': '#ffa040', 'd': '#ffb050', 'c': 'l'}); CLS.append('l')
    lamps, torches = [], []
    def road_w(y): return 1 + max(0, y - hz) / (H - hz) * 4.5 * eng['kx']
    for ri, pts in enumerate(roads):
        if ri in (0, 7) or not pts: continue                     # not on the mountain track or the far pass
        run, side = 0.0, 1 if ri % 2 else -1
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            run += math.hypot(x1 - x0, y1 - y0)
            u = person_rows(y1)
            if y1 < hz + 3 * SY or run < 6 * u: continue
            hgt = max(3, round(u * 1.35))
            # the foot goes on the first free grass just off the road, on this side of it (behind or in front)
            fx, fy = round(x1), round(y1)
            while (fx, fy) in near_road and abs(fy - y1) < 12 * SY: fy += side
            fy += side
            col = [(fx, fy - k) for k in range(hgt)]
            if not (0 <= fx < W and 0 <= fy - hgt and fy < H) or (fx, fy) in near_road or cls_at(fx, fy) not in ('g', 'c', 'land'): continue
            if any((x, y) in taken or cls_at(x, y) not in ('g', 'c', 'land', 'r') or (side < 0 and (x, y) in road_cells) for x, y in col): continue
            run, side = 0.0, -side
            claim(col, 1, 1)
            for k, (x, y) in enumerate(col):
                top = hgt - 1 - k
                if top == 0: glyph[y][x], key[y][x] = '^', cap
                elif top == 1:
                    glyph[y][x], key[y][x] = 'O' if hgt > 5 else 'o', lantern
                    if hgt > 6:
                        for dx, g in ((-1, '['), (1, ']')):
                            glyph[y][x + dx], key[y][x + dx] = g, cap
                else: glyph[y][x], key[y][x] = '|' if k else '_' if hgt > 7 else '|', post
            lamps.append([fx, fy - hgt + 2, round(u * 2.8, 1)])
    for i, (x, top) in enumerate(eng['wall']):
        if i % round(9 * SX) == 4 and 0 <= top + 1 < H:
            glyph[top + 1][x], key[top + 1][x] = '*', flame
            torches.append([x, top + 1, round(6 * SX, 1)])
    gx, gy = eng['gate']
    for dx in (-3, 3):
        x, y = round(gx + dx * SX), round(gy - 2 * SY)
        if 0 <= y < H: glyph[y][x], key[y][x] = '*', flame; torches.append([x, y, round(9 * SX, 1)])
    eng['lamps'], eng['torches'] = lamps, torches
    print(len(placed), 'buildings,', len(lamps), 'lamps,', len(torches), 'torches')
    eng['chimneys'] = chimneys
    eng['personRows'] = [round(person_rows(y), 3) for y in range(H)]

    # ---------- the sky stops at the first glyph in each column; gaps below take the nearest key ----------
    q = deque()
    for x in range(W):
        y = 0
        while y < H and key[y][x] == -1:
            key[y][x] = 0; y += 1
    for y in range(H):
        for x in range(W):
            if key[y][x] > 0: q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < W and 0 <= ny < H and key[ny][nx] == -1:
                key[ny][nx] = key[y][x]; q.append((nx, ny))

    OUT.mkdir(parents=True, exist_ok=True)
    out = {'cols': W, 'rows': H, 'keys': keys, 'glyphs': [''.join(r) for r in glyph],
           'cells': [k for r in key for k in r], 'engine': eng}
    (OUT / 'base.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('base.json:', len(keys), 'keys,', (OUT / 'base.json').stat().st_size // 1024, 'KB')
    if preview:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype(os.environ.get('GLYPH_FONT', '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf'), 6)
        for mode in ('n', 'd'):
            img = Image.new('RGB', (1920, 1080), '#05070f'); dr = ImageDraw.Draw(img)
            for y in range(H):
                for x in range(W):
                    if glyph[y][x] != ' ': dr.text((x * 1920 / W, y * 1080 / H), glyph[y][x], font=font, fill=keys[key[y][x]][mode])
            img.save(preview.replace('.png', f'-{mode}.png'))


if __name__ == '__main__':
    main(*sys.argv[1:2])
