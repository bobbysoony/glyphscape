"""Campfire, embers, the resting helmet, and the knight riding."""
import math, random
from hdlib import Pic, bez, ellipse_pts
from figure import person_side, STEEL, STEEL_D, GOLD, arm_kw, KITS
from horse import horse


def campfire(rows, frame=0, burnt=False, seed=21):
    p = Pic(60, 50, rows, seed)
    rnd = random.Random(seed + frame * 7)
    # ring of stones
    for k in range(9):
        a = math.pi * (k / 8)
        x, y = 30 - 24 * math.cos(a), 42 + 2.5 * math.sin(a) - (0 if k % 8 else 0)
        p.ellipse(x, y, 4.2, 3, ['#7a7672', '#5e5a56', '#8a8580'][k % 3], mat='stone', tex='noise', tscale=.8, vol=3)
    # crossed logs
    p.limb((12, 44), (44, 36), 2.8, 2.4, '#5a3a20', mat='wood', tex='wood', tscale=.6, vol=2.5)
    p.limb((16, 36), (48, 44), 2.8, 2.4, '#6a4626', mat='wood', tex='wood', tscale=.6, vol=2.5)
    p.ellipse(44, 36, 1.4, 2.4, '#b08050', mat='wood', vol=1)
    p.ellipse(16, 36, 1.4, 2.4, '#b08050', mat='wood', vol=1)
    # glowing coals
    for k in range(10):
        x = 18 + k * 2.6 + rnd.uniform(-1, 1)
        p.ellipse(x, 41 + rnd.uniform(-1, 1), 1.6, 1.1, '#ff6a20' if k % 2 else '#ffb040', mat='fire', vol=1, spec=.5, line=False)
    if burnt:
        for k in range(4):
            p.path(bez([(26 + k * 3, 34), (24 + k * 3 + rnd.uniform(-3, 3), 22), (28 + k * 2 + rnd.uniform(-4, 4), 8)], 8), 1.2, '#8a8a90', alpha=.5, mat='glow', line=False)
        return p
    # flames: outer red, orange, yellow core; tips wander per frame
    for layer, (col, w, h) in enumerate((('#d8401a', 13, 30), ('#ff8a2a', 9, 24), ('#ffd860', 5, 15))):
        tips = []
        n = 4 - layer
        for k in range(n):
            tx = 30 - w + (2 * w) * (k + .5) / n + rnd.uniform(-2.5, 2.5)
            tips.append((tx, 40 - h * rnd.uniform(.65, 1.0)))
        pts = [(30 - w, 40)]
        for i, (tx, ty) in enumerate(tips):
            pts += bez([pts[-1], (tx - 2, ty + 8), (tx, ty)], 6) + bez([(tx, ty), (tx + 2.5, ty + 9), (tx + 3, 40 - h * .3)], 6)
        pts += [(30 + w, 40)]
        p.poly(pts, col, mat='fire', vol=3, amb=.8, spec=.4, rim=0, line=layer == 0)
    for k in range(6):   # sparks
        p.ellipse(30 + rnd.uniform(-10, 10), rnd.uniform(2, 14), .6, .6, '#ffcc60', mat='glow', vol=.3, line=False)
    return p


def embers(rows, seed=22):
    return campfire(rows, burnt=True, seed=seed)


def helmet(rows):
    """His great helm, resting on the grass by the fire."""
    p = Pic(34, 34, rows, 5)
    body = bez([(5, 31), (4, 14), (8, 5), (17, 3), (26, 5), (30, 14), (29, 31)], 20)
    p.poly(body, STEEL, mat='plate', vol=8, spec=.9, amb=.35)
    p.path([(17, 4), (17, 31)], 1.4, GOLD, mat='gold', spec=.6)                                 # gold cross
    p.path([(5, 17), (29, 17)], 1.2, GOLD, mat='gold', spec=.6)
    p.poly([(6, 14.5), (15.5, 14.5), (15.5, 16.2), (6, 16.2)], '#0c0c10', mat='solid', vol=.5, line=False)   # eye slits
    p.poly([(18.5, 14.5), (28, 14.5), (28, 16.2), (18.5, 16.2)], '#0c0c10', mat='solid', vol=.5, line=False)
    for r in range(3):
        for c in range(3):
            p.ellipse(21 + c * 2.4, 21 + r * 2.4, .55, .55, '#0c0c10', mat='solid', vol=.3, line=False)   # breaths
    p.poly([(2, 31), (32, 31), (32, 33), (2, 33)], '#3a5a2a', mat='leaf', vol=1, line=False)          # grass under it
    return p


RIDE = dict(head=(102, -8), neck=(99, 1), sh=(96, 5), sh2=(98, 4), hip=(94, 33), hip2=(94, 33),
            el=(103, 18), ha=(114, 25), el2=(105, 17), ha2=(115, 24),
            kn=(108, 49), an=(103, 69), toe=(112, 72), kn2=(108, 49), an2=(103, 69), toe2=(112, 72),
            pommel=(0, 0), ground=(0, 50))


def riding(rows, coat='bay', age='young', pose='walk', phase=.25, kit='commander', tack='war', banner=None):
    oy = 40
    p = Pic(190, 166, rows, 31)
    horse(rows, pose, coat=coat, phase=phase, pic=p, oy=oy, tack=tack)
    J = {k: (x, y + oy) for k, (x, y) in RIDE.items()}
    J['ground'] = (0, 50 + oy)
    if banner:   # a banner on a pole, streaming back in the wind
        top = (J['ha'][0] + 4, J['ha'][1] - 56)
        p.path([(J['ha'][0] + 1, J['ha'][1] + 10), top], 1.3, '#5a3a20', mat='wood')
        p.poly([top, (top[0] - 30, top[1] + 3), (top[0] - 25, top[1] + 9), (top[0] - 31, top[1] + 15), (top[0], top[1] + 14)], banner, mat='cloth', tex='cloth', vol=4)
        p.ellipse(top[0] - 13, top[1] + 8, 3, 3, GOLD, mat='gold', vol=1)
    person_side(rows, J, kit, age, sword='sheathed', sweep=30 if KITS[kit].get('cape') else 0, pic=p,
                beard=kit not in ('squire', 'messenger'))
    return p
