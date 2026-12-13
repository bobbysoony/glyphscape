"""Bake the still scene for The Watcher into art/watcher/base.json.

    python tools/watcher/bake_base.py --all

1. plains.py paints the world using the primitives in paint_world.py
   and turns it into cells: a glyph, a day colour and a material class for each.
2. Each colour + class becomes a key with a day colour and a moonlit night colour, so the wallpaper
   can light it for any hour and season.
3. Torches go on the walls and gates; the engine block tells the wallpaper where the roads, flags,
   chimneys, lamps and the knight's camp are.
"""
import json, os, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
OUT = HERE.parent.parent / 'art' / 'watcher'
W, H = int(os.environ.get("WW", 960)), int(os.environ.get("WH", 270))
os.environ['WW'], os.environ['WH'] = str(W), str(H)
GRIDS = {(960, 270): 'base.json', (800, 225): 'base-high.json', (640, 180): 'base-medium.json',
         (1031, 291): 'base-300k.json', (1194, 335): 'base-400k.json'}
STEP = 6          # day colours are rounded to this, so near-identical cells share a key


def hexrgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def rgbhex(c): return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in c)


def night_of(c, cls):
    """Moonlight: dim and blue. Roads and snow stay a little brighter, so the paths show at night."""
    lum = c[0] * .3 + c[1] * .55 + c[2] * .15
    k = {'r': 1.27, 'n': 1.2, 'w': 1.09, 'L': .6, 'k': .7, 'g': 1.17, 't': 1.14, 'c': 1.16}.get(cls, 1)
    return [(c[0] * .33 + lum * .012) * k, (c[1] * .39 + lum * .028) * k, (c[2] * .51 + lum * .105) * k]


def main(preview=None):
    filename = GRIDS[W, H]
    import plains as PW
    world = PW.paint()
    eng = world['engine']
    glyph = [['M' if g == '@' else g for g in r] for r in world['glyph']]
    keys = [{'n': '#000000', 'd': '#000000', 'c': 'sky'}]           # 0 = sky
    kidx = {}
    def key_for(day, cls, night=None):
        q = rgbhex([round(v / STEP) * STEP for v in day])
        if (q, cls) not in kidx:
            kidx[(q, cls)] = len(keys)
            keys.append({'n': night or rgbhex(night_of(hexrgb(q), cls)), 'd': q, 'c': cls})
        return kidx[(q, cls)]
    key = [[0] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            m = world['mat'][y, x]
            if m:
                key[y][x] = key_for(world['col'][y, x], world['info'][m]['cls'])
    # lanterns and torches: steady warm light after dusk (the wallpaper tells them apart by colour)
    lantern = len(keys); keys.append({'n': '#ffcc70', 'd': '#6a6458', 'c': 'l'})
    flame = len(keys); keys.append({'n': '#ffa040', 'd': '#ffb050', 'c': 'l'})
    for y in range(H):
        for x in range(W):
            if keys[key[y][x]]['c'] == 'l': key[y][x] = lantern
    for x, y, _ in eng['torches']:
        if 0 <= y < H and 0 <= x < W: glyph[y][x], key[y][x] = '*', flame
    print(eng.pop('windows'), 'windows,', len(eng['chimneys']), 'chimneys,', len(eng['lamps']), 'lamps,', len(eng['torches']), 'torches,', len(eng['roads']), 'roads')

    # where each standing thing's foot is (grid row), as runs [first cell, length, row, ...]: a traveller
    # further back than that row passes behind it
    ft = [int(round(v)) for v in world['foot'].ravel()]
    foot = []
    i = 0
    while i < len(ft):
        j = i
        while j < len(ft) and ft[j] == ft[i]: j += 1
        if ft[i]: foot += [i, j - i, ft[i]]
        i = j

    OUT.mkdir(parents=True, exist_ok=True)
    out = {'cols': W, 'rows': H, 'keys': keys, 'glyphs': [''.join(r) for r in glyph],
           'cells': [k for r in key for k in r], 'foot': foot, 'engine': eng}
    (OUT / filename).write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(filename + ':', len(keys), 'keys,', (OUT / filename).stat().st_size // 1024, 'KB')
    if preview:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype(os.environ.get('GLYPH_FONT', '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf'), 8)
        for mode in ('n', 'd'):
            img = Image.new('RGB', (1920, 1080), '#05070f' if mode == 'n' else '#7fa7d6'); dr = ImageDraw.Draw(img)
            for y in range(H):
                for x in range(W):
                    if key[y][x]:
                        c = hexrgb(keys[key[y][x]][mode])
                        dr.rectangle([x * 1920 / W, y * 1080 / H, (x + 1) * 1920 / W, (y + 1) * 1080 / H], fill=tuple(int(v * (.34 if mode == 'd' else .05)) for v in c))
                        dr.text((x * 1920 / W, y * 1080 / H - 1), glyph[y][x], font=font, fill=c)
            img.save(preview.replace('.png', f'-{mode}.png'))


if __name__ == '__main__':
    if "--all" in sys.argv:
        import subprocess
        for cols, rows in GRIDS:
            subprocess.run([sys.executable, __file__], check=True,
                           env=dict(os.environ, WW=str(cols), WH=str(rows)))
    else:
        main(*sys.argv[1:2])
