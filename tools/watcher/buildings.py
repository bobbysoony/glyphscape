"""Buildings in the valley, seen from the hill: gable end toward us, one side going back to the right.
Units: ~55 per metre (same as people: a person is 100)."""
import math, random
from hdlib import Pic, bez, ragged, mix, ellipse_pts

PLASTER, PLASTER_D = '#dccfae', '#9a8e74'
BEAM = '#4a3220'
STONE, STONE_D = '#9a948a', '#5e5a54'
THATCH, TILE, SLATE = '#b89654', '#a84a36', '#5e6676'
LIT, DARK_WIN = '#ffc860', '#2a2420'
WOOD, WOOD_D = '#7a5430', '#4a3018'
SK = .38    # how much the receding side rises per unit of depth


def _roof_mat(col):
    return {'thatch': ('thatch', 'fur', 1.0), 'tile': ('stone', 'stone', .7), 'slate': ('stone', 'stone', .6)}[col]


def window(p, x, y, w, h, lit=True, cross=True, arch=False):
    pts = [(x, y + h), (x, y + (w / 2 if arch else 0))] + (bez([(x, y + w / 2), (x + w / 2, y - w * .2), (x + w, y + w / 2)], 8) if arch else [(x + w, y)]) + [(x + w, y + h)]
    p.poly(pts, LIT if lit else DARK_WIN, mat='glow' if lit else 'solid', vol=1, amb=.9 if lit else .5, line=True)
    if cross:
        p.path([(x + w / 2, y), (x + w / 2, y + h)], .9, BEAM, mat='wood', line=False)
        p.path([(x, y + h * .5), (x + w, y + h * .5)], .9, BEAM, mat='wood', line=False)


def door(p, x, y, w, h, col=WOOD_D):
    p.poly([(x, y + h), (x, y + w * .5)] + bez([(x, y + w * .5), (x + w / 2, y - w * .1), (x + w, y + w * .5)], 8) + [(x + w, y + h)], col, mat='wood', tex='wood', tscale=.8, vol=2)
    p.ellipse(x + w * .78, y + h * .55, .9, .9, '#c8a050', mat='gold', vol=.5, line=False)


SMOKE = True   # drawn smoke for the catalogue sheets; the wallpaper bakes without it and smokes live


def chimney(p, x, y, h, smoke=None, seed=1):
    p.poly([(x, y), (x + 9, y), (x + 9, y - h), (x, y - h)], STONE_D, mat='stone', tex='stone', tscale=1.6, vol=3)
    p.__dict__.setdefault('chimneys', []).append((x + 4.5, y - h))
    if SMOKE if smoke is None else smoke:
        rnd = random.Random(seed)
        for k in range(5):
            p.ellipse(x + 4 + k * 5 + rnd.uniform(-2, 2), y - h - 6 - k * 8, 4 + k * 1.5, 3 + k, '#8a8a92', mat='cloth', vol=3, alpha=.55 - k * .08, line=False)


def house(p, x, g, w, h, d, rh, wall='plaster', roof='thatch', timber=False, seed=1):
    """Front gable wall from x to x+w standing on g; the side recedes d to the right. rh: roof height."""
    wall_c = {'plaster': PLASTER, 'stone': STONE, 'wood': WOOD}[wall]
    wtex = {'plaster': ('noise', 1.5), 'stone': ('stone', 1.6), 'wood': ('wood', .8)}[wall]
    rcol = {'thatch': THATCH, 'tile': TILE, 'slate': SLATE}[roof]
    rmat, rtex, rts = _roof_mat(roof)
    top = g - h
    ov = 5
    # side wall (in shade)
    p.poly([(x + w, g), (x + w + d, g - d * SK), (x + w + d, top - d * SK), (x + w, top)], mix(wall_c, '#202430', .45),
           mat='stone' if wall == 'stone' else 'wood' if wall == 'wood' else 'solid', tex=wtex[0], tscale=wtex[1], vol=3, amb=.6)
    # front wall with its gable
    p.poly([(x, g), (x, top), (x + w / 2, top - rh), (x + w, top), (x + w, g)], wall_c,
           mat='stone' if wall == 'stone' else 'wood' if wall == 'wood' else 'solid', tex=wtex[0], tscale=wtex[1], vol=4, amb=.55)
    if timber:
        for xx in (x + 1, x + w / 3, x + 2 * w / 3, x + w - 1):
            p.path([(xx, g), (xx, top)], 2, BEAM, mat='wood', line=False)
        for yy in (g - 1, top + h / 2, top + 1):
            p.path([(x, yy), (x + w, yy)], 2, BEAM, mat='wood', line=False)
        p.path([(x + 1, top + h / 2), (x + w / 3, top + 1)], 1.6, BEAM, mat='wood', line=False)
        p.path([(x + w - 1, top + h / 2), (x + 2 * w / 3, top + 1)], 1.6, BEAM, mat='wood', line=False)
        p.path([(x + w / 2, top), (x + w / 2, top - rh + 3)], 1.6, BEAM, mat='wood', line=False)
    # roof over the side: ridge from the gable peak back by d
    peak = (x + w / 2, top - rh)
    roof_pts = [(peak[0] - 1, peak[1] - 1), (peak[0] + d - 1, peak[1] - d * SK - 1), (x + w + d + ov, top - d * SK + ov * .6), (x + w + ov, top + ov * .6)]
    p.poly(roof_pts, rcol, mat=rmat, tex=rtex, tscale=rts, vol=6, amb=.55)
    if roof != 'thatch':
        for k in range(1, 6):   # rows of tiles / slates
            t = k / 6
            a = (peak[0] + (x + w + ov - peak[0]) * t, peak[1] + (top + ov * .6 - peak[1]) * t)
            p.path([a, (a[0] + d, a[1] - d * SK)], .6, '#000000', alpha=.3, mat=rmat, line=False)
    # barge boards along the gable
    p.path([(x - ov * .6, top + ov * .5), peak, (x + w + ov, top + ov * .6)], 1.6 if roof == 'thatch' else 1.2,
           THATCH if roof == 'thatch' else BEAM, mat=rmat if roof == 'thatch' else 'wood', vol=1.5)
    return peak


def cottage(rows, seed=1):
    p = Pic(130, 110, rows, seed)
    pk = house(p, 20, 104, 44, 34, 52, 26, 'plaster', 'thatch', seed=seed)
    window(p, 26, 80, 8, 8); door(p, 40, 76, 10, 28); window(p, 54, 80, 7, 8, lit=False)
    chimney(p, 84, 60, 16, seed=seed)
    p.poly([(14, 104), (120, 104), (120, 106), (14, 106)], '#3a5a2a', mat='leaf', vol=1, line=False)
    return p


def timber_house(rows, seed=2):
    p = Pic(130, 150, rows, seed)
    pk = house(p, 20, 144, 48, 70, 46, 30, 'plaster', 'tile', timber=True, seed=seed)
    for wx, wy in ((26, 84), (52, 84), (26, 112)):
        window(p, wx, wy, 8, 10, lit=wx != 52)
    door(p, 48, 116, 11, 28)
    p.poly([(20, 106), (68, 106), (72, 110), (16, 110)], BEAM, mat='wood', vol=1)      # jettied upper floor
    chimney(p, 90, 62, 18, seed=seed)
    return p


def stone_house(rows, seed=3):
    p = Pic(130, 130, rows, seed)
    house(p, 20, 124, 46, 52, 44, 24, 'stone', 'slate', seed=seed)
    window(p, 27, 86, 8, 12, arch=True); window(p, 51, 86, 8, 12, arch=True, lit=False)
    door(p, 38, 96, 11, 28)
    chimney(p, 86, 66, 16, smoke=False)
    return p


def longhouse(rows, seed=4):
    p = Pic(200, 100, rows, seed)
    house(p, 16, 94, 34, 22, 140, 30, 'wood', 'thatch', seed=seed)
    door(p, 27, 72, 11, 22)
    for k in range(3):
        p.ellipse(80 + k * 32, 60 - k * 12, 3, 2, '#8a8a92', mat='cloth', alpha=.5, vol=2, line=False)   # smoke from roof holes
    return p


def haystack(p, x, g, s=1.0):
    p.poly(bez([(x - 12 * s, g), (x - 12 * s, g - 18 * s), (x, g - 28 * s), (x + 12 * s, g - 18 * s), (x + 12 * s, g)], 16), '#c8a850', mat='thatch', tex='fur', tscale=.8, vol=8)


def farmhouse(rows, seed=5):
    p = Pic(260, 120, rows, seed)
    house(p, 120, 112, 60, 40, 60, 34, 'wood', 'thatch', seed=seed + 1)                    # barn behind
    p.poly([(136, 112), (164, 112), (164, 84), (136, 84)], '#3a2414', mat='wood', vol=2)     # barn doors
    p.path([(136, 84), (164, 112)], 1.2, WOOD, mat='wood', line=False)
    p.path([(164, 84), (136, 112)], 1.2, WOOD, mat='wood', line=False)
    house(p, 20, 114, 46, 36, 40, 26, 'plaster', 'thatch', timber=True, seed=seed)
    window(p, 26, 88, 8, 8); door(p, 42, 86, 10, 28)
    chimney(p, 80, 68, 14, seed=seed)
    haystack(p, 222, 116); haystack(p, 244, 114, .8)
    for k in range(9):
        p.path([(8 + k * 12, 116), (8 + k * 12, 104)], 1.4, WOOD, mat='wood')
    p.path([(6, 108), (106, 108)], 1, WOOD, mat='wood')
    return p


def blacksmith(rows, seed=6):
    p = Pic(170, 110, rows, seed)
    house(p, 20, 104, 50, 40, 40, 22, 'stone', 'slate', seed=seed)
    p.poly([(26, 104), (26, 74), (62, 74), (62, 104)], '#1a1410', mat='solid', vol=2)        # open front
    p.glow(40, 92, 14, '#ff7a2a', .9)                                                         # forge
    p.poly([(32, 104), (32, 92), (48, 92), (48, 104)], STONE_D, mat='stone', tex='stone', vol=2)
    p.poly([(36, 92), (40, 84), (44, 92)], '#ffb040', mat='fire', vol=1, amb=.9)
    p.poly([(52, 98), (66, 98), (64, 101), (58, 101), (58, 104), (56, 104), (56, 101), (52, 101)], '#3a3a44', mat='plate', spec=.8, vol=1)   # anvil
    chimney(p, 84, 60, 20, seed=seed)
    p.poly([(110, 104), (150, 104), (150, 96), (110, 96)], WOOD, mat='wood', tex='wood', vol=2)   # woodpile
    for k in range(6):
        p.ellipse(114 + k * 6.5, 96, 3, 3, '#a07a4a', mat='wood', vol=1)
    return p


def inn(rows, seed=7):
    p = Pic(160, 170, rows, seed)
    house(p, 20, 164, 64, 84, 56, 36, 'plaster', 'tile', timber=True, seed=seed)
    for wx, wy in ((26, 92), (44, 92), (66, 92), (26, 126), (68, 126)):
        window(p, wx, wy, 9, 11, lit=(wx + wy) % 3 != 0)
    door(p, 44, 132, 14, 32)
    p.path([(84, 110), (100, 110)], 1.4, WOOD_D, mat='wood')                                 # sign bracket
    p.poly([(91, 112), (103, 112), (103, 124), (91, 124)], '#8a2a22', mat='wood', vol=2)     # sign
    p.ellipse(97, 118, 3, 3, '#e0b050', mat='gold', vol=1, line=False)
    chimney(p, 104, 76, 22, seed=seed)
    chimney(p, 124, 70, 16, seed=seed + 1)
    p.glow(51, 150, 12, '#ffb050', .4)
    return p


def church(rows, seed=8):
    p = Pic(200, 230, rows, seed)
    house(p, 70, 224, 50, 60, 90, 34, 'stone', 'slate', seed=seed)                          # nave
    window(p, 86, 176, 18, 18, cross=False, arch=True)                                       # rose / west window
    p.ellipse(95, 186, 5, 5, '#ff9a50', mat='glow', vol=1, line=False)
    door(p, 88, 196, 14, 28)
    # tower and spire
    p.poly([(20, 224), (20, 100), (56, 100), (56, 224)], STONE, mat='stone', tex='stone', tscale=1.6, vol=6)
    p.poly([(56, 224), (68, 218), (68, 96), (56, 100)], mix(STONE, '#202430', .45), mat='stone', tex='stone', tscale=1.6, vol=3)
    for k in range(5):
        p.poly([(18 + k * 9, 100), (24 + k * 9, 100), (24 + k * 9, 94), (18 + k * 9, 94)], STONE, mat='stone', vol=1)   # battlements
    p.poly([(22, 94), (66, 94), (44, 8)], SLATE, mat='stone', tex='stone', tscale=.8, vol=8, amb=.5)
    p.path([(44, 8), (44, -6)], 1.2, '#c8a050', mat='gold')
    p.path([(38, -1), (50, -1)], 1.2, '#c8a050', mat='gold')
    window(p, 32, 118, 12, 18, lit=False, cross=False, arch=True)                             # belfry
    p.ellipse(38, 130, 3.4, 3.4, '#c8a050', mat='gold', spec=.8, vol=1, line=False)           # bell
    for gx in (130, 146, 162):
        p.poly([(gx - 3, 226), (gx - 3, 216), (gx, 212), (gx + 3, 216), (gx + 3, 226)], '#7a766e', mat='stone', vol=1)   # gravestones
    return p


def sails(p, cx, cy, L, ang, frame=True):
    for k in range(4):
        a = math.radians(ang + k * 90)
        u = (math.cos(a), math.sin(a)); v = (-u[1], u[0])
        p.path([(cx, cy), (cx + u[0] * L, cy + u[1] * L)], 1.6, WOOD_D, mat='wood')
        q = [(cx + u[0] * L * .18 + v[0] * 1, cy + u[1] * L * .18 + v[1] * 1), (cx + u[0] * L + v[0] * 1, cy + u[1] * L + v[1] * 1),
             (cx + u[0] * L + v[0] * 9, cy + u[1] * L + v[1] * 9), (cx + u[0] * L * .18 + v[0] * 7, cy + u[1] * L * .18 + v[1] * 7)]
        p.poly(q, '#e0d4b4', mat='cloth', tex='cloth', vol=2, amb=.6, alpha=.9)
        for t in (.4, .6, .8):
            p.path([(cx + u[0] * L * t + v[0] * 1, cy + u[1] * L * t + v[1] * 1), (cx + u[0] * L * t + v[0] * 9, cy + u[1] * L * t + v[1] * 9)], .5, WOOD_D, mat='wood', line=False)
    p.ellipse(cx, cy, 3, 3, WOOD_D, mat='wood', vol=1)


def windmill_post(rows, ang=20, seed=9):
    """Wooden post mill: a box body on a trestle, the whole thing turns to the wind."""
    p = Pic(150, 170, rows, seed)
    for a, b in (((60, 166), (74, 120)), ((88, 166), (74, 120)), ((74, 166), (74, 116))):
        p.path([a, b], 3, WOOD_D, mat='wood')
    p.poly([(52, 120), (96, 120), (98, 62), (50, 62)], WOOD, mat='wood', tex='wood', tscale=.8, vol=6)
    p.poly(bez([(48, 64), (74, 42), (100, 64)], 10), '#5a3a22', mat='wood', vol=4)
    p.path([(64, 120), (40, 160)], 1.6, WOOD_D, mat='wood')                                    # tail pole
    window(p, 68, 84, 8, 10, lit=True)
    sails(p, 74, 70, 62, ang)
    return p


def windmill_tower(rows, ang=55, seed=10):
    """Stone tower mill with a turning cap."""
    p = Pic(150, 180, rows, seed)
    p.poly([(48, 176), (56, 70), (92, 70), (100, 176)], '#d0c4a4', mat='stone', tex='stone', tscale=1.4, vol=10)
    p.poly(bez([(52, 72), (74, 44), (96, 72)], 12), '#4a3a2e', mat='wood', vol=4)
    door(p, 66, 148, 14, 28)
    for wy in (100, 124):
        window(p, 70, wy, 8, 10, lit=wy == 124)
    p.path([(48, 140), (100, 140)], 2, WOOD_D, mat='wood')                                     # reefing stage
    sails(p, 74, 64, 66, ang)
    return p


def watermill(rows, seed=11):
    p = Pic(200, 130, rows, seed)
    # stream
    p.poly([(0, 118), (200, 108), (200, 130), (0, 130)], '#4a7aaa', mat='water', tex='noise', tscale=2, vol=2, amb=.6)
    house(p, 20, 112, 54, 46, 50, 28, 'stone', 'tile', seed=seed)
    window(p, 28, 80, 8, 10); door(p, 46, 84, 11, 28)
    # the wheel on the side, in the water
    cx, cy, R = 140, 98, 26
    p.ellipse(cx, cy, R, R, WOOD_D, mat='wood', vol=2)
    p.clear([ellipse_pts(cx, cy, R * .82, R * .82)])
    for k in range(10):
        a = k * math.pi / 5
        p.line((cx, cy), (cx + R * math.cos(a), cy + R * math.sin(a)), 1.2, WOOD, mat='wood', line=False)
        p.poly([(cx + R * math.cos(a), cy + R * math.sin(a)), (cx + (R + 5) * math.cos(a + .1), cy + (R + 5) * math.sin(a + .1)),
                (cx + (R + 5) * math.cos(a + .25), cy + (R + 5) * math.sin(a + .25))], WOOD, mat='wood', vol=1)
    p.ellipse(cx, cy, 4, 4, '#3a3a40', mat='plate', vol=1)
    for k in range(6):
        p.ellipse(cx - 20 + k * 8, 116, 3, 1.4, '#d8ecff', mat='glow', vol=.5, alpha=.8, line=False)   # splash
    return p


def well(rows, seed=12):
    p = Pic(70, 80, rows, seed)
    p.poly([(10, 76), (10, 52), (60, 52), (60, 76)], STONE, mat='stone', tex='stone', tscale=1.2, vol=6)
    p.ellipse(35, 52, 25, 5, '#1a1a1e', mat='solid', vol=1)
    for x in (14, 56):
        p.path([(x, 52), (x, 18)], 2.2, WOOD_D, mat='wood')
    p.poly([(4, 22), (35, 4), (66, 22), (60, 24), (35, 10), (10, 24)], THATCH, mat='thatch', tex='fur', vol=3)
    p.path([(14, 30), (56, 30)], 1.6, WOOD, mat='wood')
    p.path([(35, 30), (35, 44)], .5, '#c8c0a0', mat='solid', line=False)
    p.poly([(31, 44), (39, 44), (38, 50), (32, 50)], WOOD, mat='wood', vol=1)                  # bucket
    return p


def market_cross(rows, seed=13):
    p = Pic(80, 110, rows, seed)
    for k in range(3):
        w = 36 - k * 9
        p.poly([(40 - w, 106 - k * 7), (40 + w, 106 - k * 7), (40 + w, 99 - k * 7), (40 - w, 99 - k * 7)], STONE if k % 2 == 0 else STONE_D, mat='stone', tex='stone', vol=2)
    p.poly([(36, 85), (44, 85), (43, 20), (37, 20)], STONE, mat='stone', tex='stone', tscale=1, vol=4)
    p.poly([(26, 30), (54, 30), (54, 36), (26, 36)], STONE, mat='stone', vol=2)
    p.poly([(36, 20), (44, 20), (40, 10)], STONE, mat='stone', vol=2)
    return p


def watchtower(rows, seed=14):
    p = Pic(90, 170, rows, seed)
    for a, b in (((20, 166), (32, 60)), ((70, 166), (58, 60)), ((20, 166), (58, 112)), ((70, 166), (32, 112)), ((24, 140), (66, 140))):
        p.path([a, b], 3, WOOD_D, mat='wood')
    p.poly([(22, 60), (68, 60), (68, 40), (22, 40)], WOOD, mat='wood', tex='wood', tscale=.8, vol=4)
    for x in range(24, 68, 8):
        p.path([(x, 40), (x, 60)], .6, '#000000', alpha=.3, mat='wood', line=False)
    p.poly([(16, 40), (74, 40), (45, 14)], THATCH, mat='thatch', tex='fur', vol=4)
    p.glow(45, 48, 8, '#ffb040', .6)
    p.path([(45, 14), (45, 2)], 1, WOOD_D, mat='wood')
    p.poly([(45, 2), (58, 5), (45, 8)], '#b4262a', mat='cloth', vol=1)
    return p


def tents(rows, seed=15):
    p = Pic(200, 80, rows, seed)
    for i, (x, col, stripe) in enumerate(((10, '#e8dcc0', '#b4262a'), (76, '#d8ccaa', '#2a4a9a'), (140, '#e8dcc0', '#3a7a3a'))):
        w = 52
        for k in range(4):
            x0 = x + k * w / 4
            p.poly([(x0, 76), (x0 + w / 4, 76), (x + w / 2, 22)], col if k % 2 == 0 else stripe, mat='cloth', tex='cloth', vol=6)
        p.poly([(x + w / 2 - 6, 76), (x + w / 2 + 6, 76), (x + w / 2, 52)], '#1a1410', mat='solid', vol=1)
        p.path([(x + w / 2, 22), (x + w / 2, 10)], .8, WOOD_D, mat='wood')
        p.poly([(x + w / 2, 10), (x + w / 2 + 10, 13), (x + w / 2, 16)], stripe, mat='cloth', vol=1)
    return p


def fence_sign(rows, seed=16):
    p = Pic(160, 60, rows, seed)
    for k in range(10):
        p.path([(6 + k * 12, 58), (6 + k * 12, 36)], 1.8, WOOD, mat='wood', tex='wood')
    for y in (42, 50):
        p.path([(4, y), (116, y + 2)], 1.4, WOOD_D, mat='wood')
    p.path([(138, 58), (138, 8)], 2.2, WOOD_D, mat='wood')
    p.poly([(124, 12), (154, 12), (158, 17), (154, 22), (124, 22)], WOOD, mat='wood', tex='wood', vol=2)
    p.poly([(152, 26), (124, 26), (120, 31), (124, 36), (152, 36)], WOOD, mat='wood', tex='wood', vol=2)
    return p
