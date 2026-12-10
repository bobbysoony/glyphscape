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
W, H = 544, 153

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


def person_rows(y):
    """How tall a standing person is (in rows) at screen row y: the depth rule the wallpaper sizes travellers by."""
    return max(3.0, min(10.0, 4.4 + (y - 94) * .1))


def house_rows(y):
    """Buildings were laid out with a gentler rule (keeps the village from crowding the lanes)."""
    return max(3.0, min(9.0, 4 + (y - 94) * .07))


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

    # ---------- the village, spread along its lanes (Haneef: less clutter, gaps between houses) ----------
    import buildings as B
    roads = eng['roads']
    def on(ri, t):
        pts = roads[ri]
        return pts[min(len(pts) - 1, int(t * (len(pts) - 1)))]
    stamp_keys = {}
    chimneys = []
    B.SMOKE = False
    from hdlib import CW, CH, SS
    MIRROR = str.maketrans('/\\()[]{}<>', '\\/)(][}{><')
    def stamp(pic, bx, by, flip=False):
        spr = pic.ascii()
        h = len(spr.rows); w = max(len(r) for r in spr.rows)
        x0, y0 = int(bx - w / 2), int(by - h + 1)
        for ux, uy in getattr(pic, 'chimneys', []):    # where the live smoke comes out
            cx = -spr.left + ux * pic.ppu / (CW * SS)
            chimneys.append([round(x0 + (w - 1 - cx if flip else cx)), round(y0 - spr.top + uy * pic.ppu / (CH * SS)) - 1])
        rows, ks_, lit_ = spr.rows, spr.keys, spr.lit
        if flip:   # turn the house round, so the street doesn't all face one way
            rows = [r.ljust(w)[::-1].translate(MIRROR) for r in rows]
            ks_ = [k.ljust(w)[::-1] for k in ks_]
            lit_ = [g.ljust(w)[::-1] for g in lit_]
        for r, (row, ks, lt) in enumerate(zip(rows, ks_, lit_)):
            for c, g in enumerate(row):
                x, y = x0 + c, y0 + r
                if g == ' ' or not (0 <= x < W and 0 <= y < H): continue
                col = spr.pal[ks[c]]
                v = [u / 255 for u in hexrgb(col)]
                lit = c < len(lt) and lt[c] == '1'                         # windows light up at night
                q = rgbhex([round(u * 255 / 6) * 6 for u in v])           # merge near-identical colours
                if (q, lit) not in stamp_keys:
                    stamp_keys[(q, lit)] = len(keys)
                    if lit: keys.append({'n': q, 'd': '#3a3a42', 'c': 'L'})
                    else: keys.append({'n': rgbhex([u * 255 * n for u, n in zip(v, NIGHT)]), 'd': q, 'c': 'b'})
                glyph[y][x] = g; key[y][x] = stamp_keys[(q, lit)]
    def house(fn, ri, t, dx, dy, scale, flip):
        x, y = on(ri, t)
        stamp(fn(round(house_rows(y + dy) * scale)), x + dx, y + dy, flip)
    # Haneef: the village was cluttered and every house faced the same way. So: fewer buildings, each with
    # open ground around it, set back from the lanes on alternating sides, and about half turned round.
    buildings = [   # road, how far along it, cells sideways, rows from the lane (negative = behind it), size, turned round
        (B.inn, 4, .12, -12, -3, 2.6, False), (B.market_cross, 4, .8, 9, -1, 1.2, False),
        (B.blacksmith, 5, .45, -14, -2, 2.0, True),
        (B.church, 9, .3, 0, -5, 3.4, False), (B.timber_house, 9, .62, 0, -3, 2.2, True), (B.stone_house, 9, .92, -4, -3, 2.1, False),
        (B.cottage, 10, .22, 0, -3, 2.0, True), (B.timber_house, 10, .52, 0, -3, 2.2, False),
        (B.cottage, 6, .55, 16, 0, 2.0, False), (B.farmhouse, 13, .5, -6, -3, 2.0, True),
    ]
    for fn, ri, t, dx, dy, sc, flip in sorted(buildings, key=lambda b: on(b[1], b[2])[1] + b[4]):
        house(fn, ri, t, dx, dy, sc, flip)
    eng['chimneys'] = chimneys
    eng['mill'] = on(10, 1.0)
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
