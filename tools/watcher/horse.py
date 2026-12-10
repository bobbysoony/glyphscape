"""Warhorse, side view facing right. Units: ground at y=120, withers ~87 above it (a knight is 100 tall)."""
import math
from hdlib import Pic, bez, ragged
from figure import GOLD, LEATHER, LEATHER_D, STEEL

COATS = {   # body, mane/tail, lower legs, muzzle
    'bay':      ('#8a5230', '#1e1612', '#2a1e18', '#4a3226'),
    'black':    ('#4a4240', '#1e1a1a', '#262222', '#5a504c'),
    'grey':     ('#a8a6a2', '#d8d6d0', '#6e6c68', '#5a5856'),
    'chestnut': ('#a85a2a', '#d0a060', '#7a4422', '#6a3a24'),
    'white':    ('#dcd8d0', '#eeece6', '#b8b4ac', '#8a7e78'),
    'dun':      ('#b8925a', '#2a2018', '#3a2a1e', '#5a4632'),
}


def leg(p, pts, radii, coat, lower, dark=False):
    """pts: shoulder/hip, elbow/stifle, knee/hock, fetlock, hoof."""
    amb = .28 if dark else .42
    p.tube(pts[:2], radii[:2], coat, mat='fur', vol=6, amb=amb, tex='fur', tscale=.8, rim=.3, line=dark)
    p.tube(pts[1:3], radii[1:3], coat, mat='fur', vol=3, amb=amb, tex='fur', tscale=.8, rim=.3)
    p.tube(pts[2:4], radii[2:4], lower, mat='fur', vol=2.4, amb=amb, rim=.3)
    f, h = pts[3], pts[4]
    p.limb(f, (h[0] + .5, h[1] - 3), 3.2, 2.6, lower, mat='fur', vol=2, amb=amb)
    p.poly([(h[0] - 3.4, h[1] - 4), (h[0] + 3, h[1] - 4.4), (h[0] + 4.8, h[1]), (h[0] - 3.6, h[1])], '#24201c', mat='leather', vol=1.5, amb=amb)
    p.poly(ragged([(f[0] - 3.6, f[1] - 1), (f[0] - 4.4, f[1] + 4), (h[0] - 3, h[1] - 3.4)], .8, int(f[0]), 1.2) + [(h[0] + 3, h[1] - 4), (f[0] + 2, f[1])],
           lower, mat='hair', vol=1.2, amb=amb, alpha=.9, line=False)   # fetlock feathers


def horse(rows, pose='stand', coat='bay', tack='war', phase=0.0, seed=11, pic=None, ox=0, oy=0):
    body, mane, lower, muzzle = COATS[coat]
    p = pic or Pic(190, 126, rows, seed)
    X = lambda x: x + ox
    Y = lambda y: y + oy
    T = lambda pts: [(X(x), Y(y)) for x, y in pts]
    s = math.sin(phase * 2 * math.pi)

    # --- legs: (near/far fore, near/far hind) ---
    def fore(sw, raise_=0):
        sh = (128, 64); el = (126 + sw * 4, 82)
        kn = (128 + sw * 9, 99 - raise_ * 4)
        fe = (kn[0] + sw * 4 + raise_ * 6, 113 - raise_ * 9)
        ho = (fe[0] + 1 + raise_ * 3, 120 - raise_ * 10)
        return [sh, el, kn, fe, ho]

    def hind(sw, raise_=0):
        hp = (54, 58); st = (62 + sw * 4, 80)
        hk = (46 + sw * 8, 98 - raise_ * 4)
        fe = (hk[0] + 3 + sw * 3 - raise_ * 3, 113 - raise_ * 8)
        ho = (fe[0] + 1.5, 120 - raise_ * 9)
        return [hp, st, hk, fe, ho]

    if pose in ('stand', 'graze'):
        legs = dict(ff=fore(-.3), hf=hind(.3), fn=fore(.15), hn=hind(-.2))
    elif pose == 'walk':
        legs = dict(ff=fore(-s, max(0, -s)), hf=hind(s, max(0, s)), fn=fore(s, max(0, s)), hn=hind(-s, max(0, -s)))
    else:   # gallop: phase 0 = stretched out, .5 = gathered under
        st = math.cos(phase * 2 * math.pi)
        legs = dict(ff=fore(1.6 * st + .2, .8 if st > 0 else .2), fn=fore(1.2 * st - .3, 1 if st > 0 else .6),
                    hf=hind(-1.4 * st, .9 if st < 0 else .3), hn=hind(-1.0 * st + .4, .7))
    R_F = [8, 5.4, 3.6, 2.8, 2.8]
    R_H = [12, 7.4, 3.8, 2.8, 2.8]
    leg(p, T(legs['ff']), R_F, body, lower, dark=True)
    leg(p, T(legs['hf']), R_H, body, lower, dark=True)

    # --- tail, flowing back (wind from the right) ---
    tail_base = (38, 46)
    tw = 6 + s * 2 if pose != 'gallop' else 14
    for i in range(6):
        k = i / 5
        if pose == 'gallop':
            pts = bez([tail_base, (26, 44 + k * 3), (14, 48 + k * 5), (4 + k * 3, 58 + k * 6)], 14)
        else:
            pts = bez([tail_base, (24 - tw * .6, 58 + k * 6), (20 - tw - k * 3, 84 + k * 4), (24 - tw * 1.3 + k * 6, 104 + k * 6)], 14)
        p.path(T(pts), 3.2 - k * .8, mane, mat='hair', vol=2, amb=.45, tex='fur', tscale=.5)

    # --- body barrel ---
    barrel = bez([(122, 38), (100, 46), (76, 44), (56, 38), (38, 45)], 18) + bez([(38, 45), (30, 58), (40, 74)], 8) + \
        bez([(40, 74), (64, 80), (94, 82), (120, 78)], 14) + bez([(120, 78), (142, 74), (148, 58), (138, 44)], 12)
    p.poly(T(barrel), body, mat='fur', vol=14, amb=.4, spec=.15, tex='fur', tscale=1, rim=.3)
    p.ellipse(X(54), Y(60), 16, 15, body, mat='fur', vol=10, amb=.45, spec=.2, alpha=.8, line=False)        # hindquarter muscle
    p.ellipse(X(130), Y(60), 12, 15, body, mat='fur', vol=8, amb=.45, spec=.2, alpha=.8, rot=-15, line=False)  # shoulder muscle
    p.path(T(bez([(66, 74), (90, 77), (116, 74)], 10)), 1.2, '#000000', alpha=.25, mat='fur', line=False)    # belly line

    # --- neck and head ---
    graze = pose == 'graze'
    if graze:
        neck = [(130, 52), (146, 66), (158, 84), (164, 98)]
        nr = [16, 12, 9, 8]
        hx, hy, ang = 166, 98, 78
    else:
        lift = -4 if pose == 'gallop' else 0
        neck = [(128, 52), (140, 36 + lift), (150, 22 + lift), (158, 13 + lift)]
        nr = [18, 13, 10, 8.5]
        hx, hy, ang = 160, 12 + lift, 62 if pose != 'gallop' else 45
    p.tube(T(neck), nr, body, mat='fur', vol=9, amb=.42, spec=.15, tex='fur', rim=.3)
    a = math.radians(ang)
    u = (math.cos(a), math.sin(a)); v = (-u[1], u[0])
    H = lambda al, be: (X(hx + u[0] * al + v[0] * be), Y(hy + u[1] * al + v[1] * be))
    headp = [H(-4, -6), H(4, -7), H(16, -5.5), H(28, -4.5), H(33, -2.5), H(34.5, 1.5), H(33, 5), H(28, 5.2), H(22, 6), H(12, 10.5), H(2, 10), H(-4, 5)]
    p.poly(headp, body, mat='fur', vol=6, amb=.42, spec=.2, rim=.35)
    p.ellipse(*H(5, 4), 7, 6.5, body, mat='fur', vol=4, amb=.45, spec=.25, alpha=.8, line=False)             # cheek
    p.poly([H(24, -4.6), H(33, -2.5), H(34.5, 1.5), H(33, 5), H(27, 5.2), H(25, 1)], muzzle, mat='skin', vol=3, rim=.3)
    p.ellipse(*H(31, -.6), 1.2, .9, '#100c0a', mat='hair', vol=.3, line=False)                               # nostril
    p.ellipse(*H(7, -3.4), 1.6, 1.2, '#100c0a', mat='hair', vol=.4, line=False)                              # eye
    p.ellipse(*H(7.3, -3.8), .5, .4, '#ffffff', mat='glow', vol=.2, alpha=.8, line=False)
    p.poly([H(-3, -5), H(-9, -9.5), H(-4.5, -4)], body, mat='fur', vol=1.5, rim=.35)                         # ears
    p.poly([H(-1, -6), H(-6, -11), H(-.5, -5.4)], body, mat='fur', vol=1.5, rim=.35)
    # mane along the crest, falling to the left (downwind), and the forelock
    crest = [(neck[i][0] - nr[i] * .55, neck[i][1] - nr[i] * .75) for i in range(len(neck))][::-1]
    for i in range(7):
        k = i / 6
        c = bez(crest, 8)[min(8, int(k * 8))]
        tip = (c[0] - 9 - k * 4 - (6 if pose == 'gallop' else 0), c[1] + 10 + k * 3)
        p.path(T(bez([c, (c[0] - 5, c[1] + 2), tip], 8)), 6 - k * 1.5, mane, mat='hair', vol=2, amb=.45, tex='fur', tscale=.4)
    p.path([H(-3, -6), H(1, -9), H(5, -7)], 2, mane, mat='hair', vol=1)

    # --- tack ---
    if tack:
        bridle = '#3a2416'
        p.path([H(1, -6.5), H(3, 9.5)], .9, bridle, mat='leather')                     # cheekpiece
        p.path([H(23, -4.8), H(23, 5.8)], .9, bridle, mat='leather')                   # noseband
        p.path([H(1, -6.5), H(6, -6.8)], .8, bridle, mat='leather')
        p.ellipse(*H(23, 3), 1, 1, STEEL, mat='plate', spec=.9, vol=.6)                # bit ring
        saddle_x = 100
        if tack == 'harness':   # draught horse: a padded collar and traces back to the wagon instead of a saddle
            p.tube(T([(132, 34), (140, 50), (138, 70)]), [5, 5, 5], '#5a3a22', mat='leather', vol=4)
            p.path(T([(136, 58), (60, 60), (20, 64)]), 1.2, LEATHER_D, mat='leather')
            p.path(T(bez([(132, 44), (148, 34), (156, 26)], 8)) + [H(23, 3)], .8, bridle, mat='leather')
            leg(p, T(legs['hn']), R_H, body, lower)
            leg(p, T(legs['fn']), R_F, body, lower)
            return p
        p.path(T(bez([(saddle_x + 8, 44), (134, 40), (146, 34)], 8)) + [H(23, 3)], .8, bridle, mat='leather')   # rein
        if tack == 'war':
            cloth = [(saddle_x - 26, 44), (saddle_x + 18, 44), (saddle_x + 21, 68), (saddle_x - 30, 70)]
            p.poly(T(ragged(cloth[:2], .3, 1) + ragged(cloth[1:3], .3, 2) + ragged([cloth[2], cloth[3]], 1.2, seed, 2.5) + [cloth[3]]),
                   '#a8242a', mat='cloth', tex='cloth', tscale=2, vol=6, amb=.5)
            p.path(T([(saddle_x - 29, 69), (saddle_x + 21, 67)]), 1.4, GOLD, mat='gold', spec=.4)
            for k in range(5):
                cx = saddle_x - 22 + k * 10
                p.poly(T([(cx, 52), (cx + 3, 56), (cx, 60), (cx - 3, 56)]), GOLD, mat='gold', vol=.8, alpha=.8, line=False)
            # peytral (chest strap) with gold plates
            p.path(T(bez([(saddle_x + 18, 50), (136, 58), (141, 60)], 8)), 2, LEATHER_D, mat='leather')
            for k in range(3):
                q = bez([(saddle_x + 18, 50), (136, 58), (141, 60)], 8)[2 + k * 3]
                p.ellipse(X(q[0]), Y(q[1]), 1.6, 1.6, GOLD, mat='gold', spec=.8, vol=.8)
        # saddle
        p.poly(T(bez([(saddle_x - 18, 37), (saddle_x - 14, 46), (saddle_x, 48), (saddle_x + 12, 44), (saddle_x + 15, 34)], 12) +
                 [(saddle_x + 10, 39), (saddle_x - 2, 41), (saddle_x - 13, 39)]), LEATHER, mat='leather', vol=4, spec=.3, rim=.35)
        p.path(T([(saddle_x - 2, 47), (saddle_x - 2, 66)]), 1.2, LEATHER_D, mat='leather')        # stirrup leather
        p.poly(T([(saddle_x - 5, 66), (saddle_x + 1, 66), (saddle_x + 1.5, 70), (saddle_x - 5.5, 70)]), STEEL, mat='plate', spec=.9, vol=1)
        p.path(T([(saddle_x + 7, 46), (saddle_x + 9, 80)]), 1.6, LEATHER_D, mat='leather')         # girth

    leg(p, T(legs['hn']), R_H, body, lower)
    leg(p, T(legs['fn']), R_F, body, lower)
    return p
