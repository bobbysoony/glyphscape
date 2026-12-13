"""Road traffic, creatures and fireworks."""
import math, random
from hdlib import Pic, bez, ragged, ellipse_pts
from figure import person_side, walk, STAND, KITS, GOLD, LEATHER, LEATHER_D, STEEL, STEEL_D
from horse import horse
from camp import riding, campfire

WOOD, WOOD_D = '#7a5430', '#4a3018'
KITS['knight-green'] = dict(KITS['knight'], tabard='#2a7a3a')
KITS['knight-purple'] = dict(KITS['knight'], tabard='#6a2a8a')


def wheel(p, cx, cy, r, spokes=6, phase=0):
    p.ellipse(cx, cy, r, r, WOOD_D, mat='wood', vol=1.5, rim=.2)
    p.clear([ellipse_pts(cx, cy, r * .78, r * .78)])
    for k in range(spokes):
        a = (k + 13*phase) * math.pi / spokes
        p.line((cx - r * .8 * math.cos(a), cy - r * .8 * math.sin(a)), (cx + r * .8 * math.cos(a), cy + r * .8 * math.sin(a)), .9, WOOD, mat='wood', line=False)
    p.ellipse(cx, cy, r * .2, r * .2, '#3a3a40', mat='plate', vol=.5, spec=.5)


def wagon(p, x, y, cover='#d8ccaa', load=None, seed=1, k=2.2, phase=0):
    """Wagon box with its front at x, wheels standing on y (ground). k: size (1 unit ~ 1.8 cm at k=1)."""
    W = lambda dx, dy: (x + dx * k, y + dy * k)
    p.poly([W(-70, -30), W(0, -30), W(0, -14), W(-70, -14)], WOOD, mat='wood', tex='wood', tscale=1.2, vol=5)
    for r in range(4):
        p.path([W(-70, -26 + r * 4), W(0, -26 + r * 4)], .6, '#000000', alpha=.3, mat='wood', line=False)
    p.path([W(-2, -20), W(14, -24)], 2.4, WOOD_D, mat='wood')                  # shaft to the horse
    if cover:
        arc = bez([W(-68, -30), W(-72, -66), W(-35, -74), W(2, -66), W(-2, -30)], 20)
        p.poly(arc, cover, mat='cloth', tex='cloth', tscale=3, vol=18, amb=.5)
        for r in range(4):
            xx = -60 + r * 18
            p.path(bez([W(xx, -31), W(xx - 2, -62), W(xx + 2, -72)], 6), 1.4, '#000000', alpha=.25, mat='cloth', line=False)
    if load == 'barrels':
        for r in range(3):
            bx = -58 + r * 22
            p.poly([W(bx - 9, -30), W(bx - 10, -44), W(bx - 8, -56), W(bx + 8, -56), W(bx + 10, -44), W(bx + 9, -30)], '#8a5a2a', mat='wood', tex='wood', tscale=1.2, vol=10)
            for by in (-34, -52):
                p.path([W(bx - 9.5, by), W(bx + 9.5, by)], 2, '#4a4448', mat='plate', spec=.4, line=False)
    wheel(p, *W(-56, -10), 10 * k, phase=phase)
    wheel(p, *W(-14, -10), 10 * k, phase=phase)


def wagon_team(rows, cover='#d8ccaa', load=None, coat='dun', driver='peasant', seed=2, phase=.25):
    p = Pic(380, 190, rows, seed)
    G, x = 184, 170
    wagon(p, x, G, cover, load, seed, phase=phase)
    horse(rows, 'walk', coat=coat, tack='harness', phase=phase, pic=p, ox=x + 8, oy=G - 120)
    hip = (x - 14, G - 72)
    J = {k: (a * .95 + hip[0] - 46, b * .95 + hip[1] - 57) for k, (a, b) in dict(STAND, hip=(48, 60), hip2=(47, 60), kn=(64, 60), an=(66, 80), toe=(74, 82),
                                                                                kn2=(62, 60), an2=(64, 80), toe2=(72, 82), el=(58, 40), ha=(70, 46), el2=(60, 39), ha2=(71, 45)).items()}
    person_side(rows, J, driver, 'young', sword=None, sweep=0, pic=p, beard=True)
    return p


def caravan(rows, seed=4, phase=.25):
    p = Pic(1000, 190, rows, seed)
    G = 184
    for i, (cover, load, coat) in enumerate((('#c8b48a', None, 'dun'), ('#9a3a2a', None, 'bay'), (None, 'barrels', 'grey'))):
        x = 170 + i * 330
        wagon(p, x, G, cover, load, seed + i)
        horse(rows, 'walk', coat=coat, tack='harness', phase=phase + i * .3, pic=p, ox=x + 8, oy=G - 120)
    return p


def mule(rows, phase=.75):
    p = Pic(260, 130, rows, 9)
    horse(rows, 'walk', coat='dun', tack='plain', phase=phase, pic=p, ox=40)
    for bx, col in ((100, '#8a6a3a'), (128, '#6a4a2a')):    # packs
        p.poly([(bx, 30), (bx + 24, 30), (bx + 22, 60), (bx + 2, 60)], col, mat='cloth', tex='cloth', vol=6)
        p.path([(bx + 2, 40), (bx + 22, 40)], 1, LEATHER_D, mat='leather', line=False)
    person_side(rows, dict(walk(phase - .75)), 'merchant', 'grey', sword=None, sweep=0, pic=p, ox=-34, beard=True)
    return p


def people(rows, kit, pose=None, extra=None, age='young', beard=True, seed=3):
    p = Pic(80, 108, rows, seed)
    J = {k: (x + 10, y) for k, (x, y) in (pose or walk(0)).items()}
    if extra == 'staff':
        p.path([(J['ha'][0], J['ha'][1] - 30), (J['ha'][0] + 4, 100)], 1.4, WOOD, mat='wood')
    if extra == 'bow':
        p.path(bez([(J['sh2'][0] - 8, J['sh2'][1] - 10), (J['sh2'][0] - 15, J['sh2'][1] + 14), (J['sh2'][0] - 6, J['sh2'][1] + 36)], 10), 1.3, WOOD_D, mat='wood')
        p.path([(J['sh2'][0] - 8, J['sh2'][1] - 10), (J['sh2'][0] - 6, J['sh2'][1] + 36)], .4, '#d8d0b0', mat='solid', line=False)
    person_side(rows, J, kit, age, sword='sheathed' if kit in ('guard', 'squire') else None, sweep=0, pic=p, beard=beard)
    if extra == 'torch':
        hx, hy = J['ha'][0] + 10, J['ha'][1]
        p.path([(hx, hy + 2), (hx + 4, hy - 16)], 1.5, WOOD, mat='wood')
        p.poly([(hx + 1, hy - 15), (hx + 4, hy - 30), (hx + 8, hy - 16)], '#ff9a2a', mat='fire', vol=2, amb=.9)
        p.glow(hx + 4, hy - 20, 10, '#ffb040', .6)
    if extra == 'hare':
        p.ellipse(J['ha'][0] + 12, J['ha'][1] + 12, 3, 7, '#8a7a62', mat='fur', vol=2)
    return p


def marcher(rows, phase=0):
    p = Pic(100, 112, rows, 6)
    j = walk(phase)
    x, y = j['ha']
    j['spear'] = ((x + 4, y - 46), (x + 2, y + 30))
    person_side(rows, j, 'guard', 'black', sword='sheathed', sweep=0, pic=p)
    return p


def patrol(rows):
    p = Pic(200, 112, rows, 6)
    for i, ph in enumerate((0, .33, .66)):
        J = dict(walk(ph)); J['spear'] = ((J['ha'][0] + 4, J['ha'][1] - 46), (J['ha'][0] + 2, J['ha'][1] + 30))
        person_side(rows, J, 'guard', ['black', 'young', 'red'][i], sword='sheathed', sweep=0, pic=p, ox=i * 52)
    return p


def goblin(p, ox, oy, seed, weapon='club', flip=1, phase=0):
    """Small, hunched, green, all ears and teeth."""
    rnd = random.Random(seed)
    S = lambda x, y: (ox + x * flip, oy + y)
    skin, rag = '#6a8a3a', rnd.choice(['#5a4426', '#4a3a2a', '#6a3a2a'])
    stride = 7 * math.cos(phase * math.tau)
    lift = 5 * math.sin(phase * math.tau)
    p.limb(S(-4, 40), S(-4 - stride, 56 + min(0, lift)), 3, 2.4, skin, mat='skin', vol=2)
    p.limb(S(4, 40), S(4 + stride, 56 - max(0, lift)), 3, 2.4, skin, mat='skin', vol=2)
    p.poly([S(-9, 22), S(9, 20), S(11, 44), S(-11, 44)], rag, mat='cloth', tex='cloth', vol=5)   # hunched body in rags
    p.poly(ragged([S(-11, 44), S(11, 44)], 1.5, seed, 2) + [S(10, 40), S(-10, 40)], rag, mat='cloth', vol=2)
    p.ellipse(*S(6, 12), 8, 8, skin, mat='skin', vol=5)                                        # big head, pushed forward
    p.poly([S(0, 8), S(-14, 2), S(-2, 13)], skin, mat='skin', vol=1.5)                           # ears
    p.poly([S(10, 7), S(22, -2), S(12, 12)], skin, mat='skin', vol=1.5)
    p.ellipse(*S(10, 10), 1.4, 1, '#ffd020', mat='glow', vol=.4, line=False)                     # yellow eyes
    p.poly([S(8, 16), S(15, 15), S(14, 17), S(8, 18)], '#2a1a10', mat='solid', vol=.3, line=False)
    p.poly([S(10, 16), S(11, 18.5), S(12, 16)], '#f0e8d0', mat='blade', vol=.2, line=False)
    p.limb(S(4, 24), S(14, 32), 2.6, 2.2, skin, mat='skin', vol=2)
    if weapon == 'club':
        p.limb(S(14, 32), S(22, 10), 1.6, 3.6, WOOD, mat='wood', tex='wood', vol=2)
    else:
        p.path([S(14, 32), S(30, 6)], 1.2, WOOD, mat='wood')
        p.poly([S(29, 8), S(34, -2), S(31, 9)], STEEL, mat='blade', spec=.8)


def scout(rows, phase=0):
    p = Pic(56, 62, rows, 8)
    goblin(p, 26, 4, 8, phase=phase)
    return p


def goblins(rows, n=1, seed=8):
    p = Pic(40 + n * 34, 62, rows, seed)
    for i in range(n):
        goblin(p, 16 + i * 32, 4 + (i % 2) * 2, seed + i, 'club' if i % 2 == 0 else 'spear')
    return p


def fight(rows):
    p = Pic(150, 108, rows, 12)
    J = dict(STAND); J['el'] = (60, 30); J['ha'] = (64, 18); J['ha2'] = (40, 40)
    person_side(rows, J, 'guard', 'black', sword=None, sweep=0, pic=p, ox=-10)
    from figure import sword_side
    sword_side(p, (55, 22), (88, 0))
    for i in range(2):
        goblin(p, 92 + i * 26, 46 - i * 2, 20 + i, 'club' if i else 'spear', flip=-1)
    return p


def trader_camp(rows):
    p = Pic(220, 90, rows, 14)
    G = 86
    # striped tent
    for k in range(6):
        x0 = 20 + k * 12
        p.poly([(x0, G), (x0 + 12, G), (62, G - 60) if k >= 3 else (50, G - 60), (50, G - 60) if k < 3 else (62, G - 60)][:4], '#c83a2a' if k % 2 else '#e8dcc0', mat='cloth', vol=6, tex='cloth')
    p.poly([(44, G - 60), (68, G - 60), (56, G - 74)], '#c83a2a', mat='cloth', vol=3)
    p.path([(56, G - 74), (56, G - 84)], .8, WOOD, mat='wood')
    p.poly([(56, G - 84), (70, G - 81), (56, G - 78)], GOLD, mat='cloth', vol=1)
    p.poly([(48, G), (64, G), (56, G - 30)], '#2a1a14', mat='solid', vol=2)          # doorway
    # market stall with an awning and goods
    p.poly([(96, G - 46), (156, G - 46), (162, G - 36), (90, G - 36)], '#2a6a9a', mat='cloth', vol=3, tex='cloth')
    for x in (98, 154):
        p.path([(x, G - 40), (x, G)], 1.4, WOOD, mat='wood')
    p.poly([(94, G - 22), (158, G - 22), (158, G - 16), (94, G - 16)], WOOD, mat='wood', tex='wood', vol=2)
    for k in range(6):
        p.ellipse(102 + k * 9, G - 25, 3.4, 3, ['#d04a2a', '#e8b030', '#6a9a3a'][k % 3], mat='skin', vol=2)
    for k in range(2):
        p.poly([(110 + k * 24, G - 16), (126 + k * 24, G - 16), (124 + k * 24, G), (112 + k * 24, G)], '#8a5a2a', mat='wood', vol=3, tex='wood')
    # small fire in front
    for x, col in ((178, '#ff8a2a'), (182, '#ffd060')):
        p.poly([(x - 6, G - 2), (x, G - 20 + (x - 178) * 2), (x + 6, G - 2)], col, mat='fire', vol=2, amb=.9)
    p.limb((168, G - 1), (192, G - 3), 2, 2, WOOD_D, mat='wood')
    p.glow(180, G - 10, 16, '#ff9a40', .5)
    return p


def birds(rows):
    p = Pic(90, 30, rows, 15)
    rnd = random.Random(3)
    for k in range(7):
        x, y, s = 8 + k * 11 + rnd.uniform(-3, 3), 8 + rnd.uniform(0, 16), rnd.uniform(.7, 1.2)
        up = k % 2
        p.path(bez([(x - 5 * s, y - (3 if up else -1) * s), (x - 2 * s, y - 1 * s), (x, y)], 6), 1.1, '#9aa0b0', mat='solid')
        p.path(bez([(x, y), (x + 2 * s, y - 1 * s), (x + 5 * s, y - (3 if up else -1) * s)], 6), 1.1, '#9aa0b0', mat='solid')
    return p


def fireflies(rows):
    p = Pic(80, 40, rows, 16)
    rnd = random.Random(5)
    for k in range(14):
        p.glow(rnd.uniform(4, 76), rnd.uniform(4, 36), rnd.uniform(1.8, 3.2), rnd.choice(['#e8ff80', '#c8f060', '#fff6a0']), .8)
    return p


FIREWORK_COLOURS = {'red': ('#ff4a3a', '#ffd0c0'), 'gold': ('#ffc040', '#fff4c0'), 'green': ('#5aff6a', '#e0ffd0'),
                    'blue': ('#4a8aff', '#d8e8ff'), 'purple': ('#c060ff', '#f0d8ff'), 'white': ('#e8eeff', '#ffffff'),
                    'pink': ('#ff70c0', '#ffe0f0'), 'teal': ('#40e8d8', '#d8fff8')}


def firework(rows, colour='red', kind='peony', stage=1, seed=17):
    """kind: peony (sphere), ring, willow (drooping gold trails), crackle (sparks), multi (two colours).
    stage: 0 rising, 1 open, 2 fading."""
    p = Pic(80, 80, rows, seed)
    rnd = random.Random(seed)
    cx, cy = 40, 36
    if stage == 0:
        p.path(bez([(40, 80), (41, 60), (40, 40)], 10), 1, '#ffd890', mat='glow', alpha=.7, line=False)
        p.glow(40, 38, 4, '#fff0c0', 1)
        return p
    col, hot = FIREWORK_COLOURS[colour]
    second = FIREWORK_COLOURS['gold'][0] if colour != 'gold' else FIREWORK_COLOURS['blue'][0]
    R = 30 if stage == 1 else 36
    fade = 1 if stage == 1 else .8
    n = 20
    for k in range(n):
        a = 2 * math.pi * k / n + rnd.uniform(-.06, .06)
        c = second if kind == 'multi' and k % 2 else col
        if kind == 'ring':
            p.glow(cx + R * math.cos(a), cy + R * .6 * math.sin(a), 4, c, 1.3 * fade)
            continue
        if kind == 'crackle':
            for j in range(3):
                r = R * rnd.uniform(.4, 1)
                p.glow(cx + r * math.cos(a), cy + r * math.sin(a), 2.4, hot if j == 0 else c, 1.2 * fade)
            continue
        droop = 14 if kind == 'willow' else 3
        end = (cx + R * math.cos(a), cy + R * math.sin(a) + droop * (1 if stage == 2 else .5))
        mid = (cx + R * .6 * math.cos(a), cy + R * .6 * math.sin(a))
        trail = bez([(cx + R * .3 * math.cos(a), cy + R * .3 * math.sin(a)), mid, end], 10)
        p.path(trail, .9, c, mat='glow', alpha=1, spec=.6, line=True)
        p.glow(end[0], end[1], 2.2, hot, fade)
    if stage == 1:
        p.glow(cx, cy, 3, hot, 1)
    return p


def sheep(rows, graze=False, seed=30, wool='#e4e0d4'):
    """A sheep side-on, facing right: woolly body, dark face and legs. graze: head down in the grass."""
    p = Pic(70, 50, rows, seed)
    for x in (16, 22, 44, 50):
        p.path([(x, 34), (x + (1 if x > 30 else -1), 48)], 2.4, '#2a2622', mat='solid')
    p.ellipse(33, 28, 21, 11, wool, mat='fur', tex='fur', tscale=.6, vol=6, rim=.4)
    for cx, cy in ((18, 22), (28, 19), (40, 19), (48, 23)):
        p.ellipse(cx, cy, 6, 5, wool, mat='fur', tex='fur', tscale=.6, vol=4)
    hx, hy = (57, 36) if graze else (58, 20)
    p.limb((50, 26), (hx, hy), 5, 4, wool, mat='fur', vol=3)
    p.ellipse(hx + 3, hy + (3 if graze else 1), 4.5, 3.6, '#2e2a26', rot=50 if graze else 20, mat='skin', vol=2)
    p.ellipse(hx - 1, hy - 2, 2, 1.2, '#2e2a26', mat='skin', vol=1)
    return p
