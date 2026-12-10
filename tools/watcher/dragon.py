"""Dragons and the wyvern, flying, facing right. Wing frames: 'up', 'mid', 'down'."""
import math
from hdlib import Pic, bez, ragged

COLOURS = {   # body, belly, membrane, horn/claw, spikes, eye
    'red':   ('#a8301c', '#dca468', '#c4482a', '#ece0c4', '#5a140e', '#ffd040'),
    'green': ('#3e7a34', '#c8c47a', '#5a9a44', '#e4dcc0', '#1e3a1a', '#ff9a20'),
    'black': ('#4a4656', '#7a6a7a', '#6a5a7e', '#c8c0b4', '#22202a', '#c040ff'),
    'gold':  ('#c89a32', '#f0dc9a', '#e0b048', '#fff4d8', '#6a4a14', '#ff5020'),
    'wyvern': ('#6a7258', '#b4a882', '#8a7a5a', '#e0d4b4', '#2e3424', '#ffe060'),
}


def spikes(p, path, n, size, col, every=1, up=True):
    pts = bez(path, n * 2)
    for i in range(1, len(pts) - 1, 2 * every):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
        tx, ty = x1 - x0, y1 - y0
        L = math.hypot(tx, ty) or 1
        nx, ny = ty / L, -tx / L
        if (ny > 0) == up:
            nx, ny = -nx, -ny
        s = size * (1 - .5 * i / len(pts))
        mx, my = pts[i]
        p.poly([(mx - tx * .3, my - ty * .3), (mx + nx * s - tx * .35, my + ny * s - ty * .35), (mx + tx * .3, my + ty * .3)], col,
               mat='scales', vol=1, spec=.4, rim=.3, line=False)


def wing(p, shoulder, frame, col_bone, col_mem, near=True, span=1.0, seed=1):
    sx, sy = shoulder
    if frame == 'up':
        el, wr = (sx - 14, sy - 34), (sx + 6, sy - 66)
        tips = [(sx - 34, sy - 82), (sx - 62, sy - 58), (sx - 78, sy - 28), (sx - 70, sy + 2)]
    elif frame == 'mid':
        el, wr = (sx - 6, sy - 22), (sx + 30, sy - 34)
        tips = [(sx - 8, sy - 72), (sx - 48, sy - 58), (sx - 74, sy - 30), (sx - 66, sy + 4)]
    else:   # down: the downstroke, wings below the body
        el, wr = (sx + 6, sy + 22), (sx + 18, sy + 54)
        tips = [(sx - 10, sy + 86), (sx - 40, sy + 78), (sx - 60, sy + 52), (sx - 56, sy + 18)]
    k = span
    el = (sx + (el[0] - sx) * k, sy + (el[1] - sy) * k)
    wr = (sx + (wr[0] - sx) * k, sy + (wr[1] - sy) * k)
    tips = [(sx + (x - sx) * k, sy + (y - sy) * k) for x, y in tips]
    root = (sx - 44 * k, sy - 2)
    # membrane: wrist -> each finger tip, scalloped (sagging) between tips -> back to the body
    mem = [shoulder, el, wr]
    prev = wr
    for t in tips:
        mx, my = (prev[0] + t[0]) / 2, (prev[1] + t[1]) / 2
        cx, cy = (sx + wr[0]) / 2 - 10, (sy + wr[1]) / 2 + 6      # sag toward the body
        sag = (mx + (cx - mx) * .28, my + (cy - my) * .28)
        mem += bez([prev, sag, t], 8)[1:]
        prev = t
    mx, my = (prev[0] + root[0]) / 2, (prev[1] + root[1]) / 2
    mem += bez([prev, (mx + 6, my - 4 if frame != 'down' else my - 8), root], 8)[1:]
    amb = .5 if near else .3
    p.poly(mem, col_mem, mat='wing', vol=10, amb=amb, rim=.35, tex='noise', tscale=3, tamt=.4)
    for t in tips:      # finger bones and the veins they carry
        p.path(bez([wr, ((wr[0] + t[0]) / 2 + 3, (wr[1] + t[1]) / 2 + 2), t], 10), 1.6 * k, col_bone, mat='scales', vol=1.4, amb=amb, rim=0, line=False)
    p.limb(shoulder, el, 4.5 * k, 3.4 * k, col_bone, mat='scales', vol=3, amb=amb, tex='scales', tscale=1.2)
    p.limb(el, wr, 3.4 * k, 2.4 * k, col_bone, mat='scales', vol=2.4, amb=amb)
    p.poly([(wr[0] - 1, wr[1] + 1), (wr[0] + 5 * k, wr[1] - 5 * k), (wr[0] + 2, wr[1] + 2)], '#e8dcc4', mat='blade', vol=.6)   # wrist claw


def dragon(rows, frame='mid', colour='red', fire=False, wyvern=False, seed=3):
    body, belly, mem, horn, spike, eye = COLOURS['wyvern' if wyvern else colour]
    p = Pic(330, 190, rows, seed)
    ox, oy = 0, 92
    P = lambda x, y: (x + ox, y + oy)
    sl = .8 if wyvern else 1.0                      # wyverns are slimmer
    sh = P(158, -6)
    wing(p, (sh[0] - 6, sh[1] - 4), frame, spike, mem, near=False, span=.92 * (1.1 if wyvern else 1), seed=seed)
    # tail: long and tapering, with a spade (dragon) or a barb (wyvern)
    tail = [P(104, 6), P(78, 16), P(52, 18), P(30, 10), P(14, -4), P(2, -16)]
    if wyvern:
        tail = [P(104, 6), P(80, 18), P(54, 26), P(30, 24), P(12, 14), P(-2, 6)]
    tr = [13 * sl, 10 * sl, 7.5 * sl, 5 * sl, 3.2 * sl, 1.6]
    p.tube(tail, tr, body, mat='scales', vol=6, amb=.42, spec=.25, tex='scales', tscale=1.1, rim=.3)
    end = tail[-1]
    if wyvern:
        p.poly([(end[0] + 2, end[1] - 1), (end[0] - 10, end[1] - 6), (end[0] - 5, end[1] + 1), (end[0] - 9, end[1] + 6)], horn, mat='blade', vol=1, spec=.6)
    else:
        p.poly([(end[0] + 2, end[1] + 1), (end[0] - 6, end[1] - 8), (end[0] - 12, end[1] - 4), (end[0] - 8, end[1] + 3), (end[0] - 2, end[1] + 3)], spike, mat='scales', vol=2)
    spikes(p, [tail[0], tail[2], tail[4]], 9, 4.5 * sl, spike)
    # hind leg, tucked back in flight
    p.limb(P(112, 12), P(100, 30), 9 * sl, 5.5 * sl, body, mat='scales', vol=5, tex='scales', tscale=1, amb=.38)
    p.limb(P(100, 30), P(88, 34), 4.5 * sl, 3.4 * sl, body, mat='scales', vol=3, amb=.38)
    for k in range(3):
        p.poly([P(88, 32 + k * 1.6), P(80 - k, 36 + k * 1.5), P(86, 35 + k * 1.6)], horn, mat='blade', vol=.6, spec=.6, line=False)
    # body
    torso = [P(108, 4), P(130, 0), P(152, -4), P(166, -10)]
    p.tube(torso, [14 * sl, 17 * sl, 18 * sl, 15 * sl], body, mat='scales', vol=12, amb=.4, spec=.3, tex='scales', tscale=1.2, rim=.3)
    p.tube([P(110, 14), P(132, 13), P(154, 8), P(166, 2)], [5 * sl, 8 * sl, 9 * sl, 7 * sl], belly, mat='scales', vol=5, amb=.5, rim=.2, line=False)
    for i in range(7):
        x = 114 + i * 7.5
        p.path([P(x, 4), P(x + 1.5, 20 * sl)], .5, '#000000', alpha=.3, mat='scales', line=False)    # belly plates
    # neck: an S-curve up to the head
    nk = [P(164, -10), P(178, -22), P(188, -38), P(200, -46), P(214, -46)]
    nr = [13 * sl, 10 * sl, 8.5 * sl, 7.5 * sl, 7 * sl]
    if fire:
        nk = [P(164, -10), P(180, -18), P(194, -26), P(208, -28), P(222, -26)]
    p.tube(nk, nr, body, mat='scales', vol=8, amb=.42, spec=.3, tex='scales', tscale=1, rim=.3)
    p.tube([(x + 2, y + 5) for x, y in nk[:-1]], [r * .45 for r in nr[:-1]], belly, mat='scales', vol=3, amb=.5, line=False)
    spikes(p, [torso[0], torso[2], nk[1], nk[2], nk[3]], 12, 5.5 * sl, spike)
    # foreleg (dragons only)
    if not wyvern:
        p.limb(P(158, 6), P(168, 20), 6, 4, body, mat='scales', vol=4, tex='scales', tscale=1, amb=.4)
        p.limb(P(168, 20), P(176, 24), 3.6, 2.6, body, mat='scales', vol=2.5)
        for k in range(3):
            p.poly([P(176, 22 + k * 1.4), P(183, 25 + k * 1.6), P(177, 25 + k * 1.4)], horn, mat='blade', vol=.6, line=False)
    # head
    HS = 1.35
    hx, hy = nk[-1]
    jaw = 6 if fire else 1.5
    skull = [(hx - 6 * HS, hy - 7 * HS), (hx + 6 * HS, hy - 9 * HS), (hx + 18 * HS, hy - 6 * HS), (hx + 26 * HS, hy - 3 * HS), (hx + 30 * HS, hy), (hx + 28 * HS, hy + 2 * HS),
             (hx + 14 * HS, hy + 2.5 * HS), (hx + 2 * HS, hy + 5 * HS), (hx - 6 * HS, hy + 4 * HS)]
    lower = [(hx + 2 * HS, hy + 3 * HS), (hx + 14 * HS, hy + 3 * HS + jaw * .6), (hx + 26 * HS, hy + 3 * HS + jaw), (hx + 24 * HS, hy + 6 * HS + jaw), (hx + 10 * HS, hy + 7 * HS + jaw * .4), (hx - 2 * HS, hy + 7 * HS)]
    if fire:
        p.poly([(hx + 6 * HS, hy + 2 * HS), (hx + 28 * HS, hy + 1 * HS), (hx + 26 * HS, hy + 3 * HS + jaw), (hx + 6 * HS, hy + 5 * HS)], '#5a0a06', mat='fire', vol=1, line=False)   # mouth
    p.poly(lower, body, mat='scales', vol=4, amb=.4, rim=.35)
    p.poly(skull, body, mat='scales', vol=6, amb=.45, spec=.35, rim=.35, tex='scales', tscale=.8)
    for k in range(5):   # teeth
        x = hx + 10 * HS + k * 3.4
        p.poly([(x, hy + 2.2 * HS), (x + 1, hy + 4.4 * HS), (x + 1.8, hy + 2.2 * HS)], '#fff8e8', mat='blade', vol=.4, line=False)
    # horns swept back, a cheek frill and a row of small spikes
    p.tube([(hx - 2 * HS, hy - 7 * HS), (hx - 12 * HS, hy - 14 * HS), (hx - 19 * HS, hy - 14 * HS)], [2.6, 1.6, .5], horn, mat='blade', vol=1.5, spec=.5)
    p.tube([(hx + 2 * HS, hy - 8 * HS), (hx - 6 * HS, hy - 18 * HS), (hx - 11 * HS, hy - 19 * HS)], [2.2, 1.3, .4], horn, mat='blade', vol=1.5, spec=.5)
    if wyvern:
        p.poly([(hx - 2 * HS, hy - 8 * HS), (hx + 10 * HS, hy - 9 * HS), (hx + 2 * HS, hy - 20 * HS), (hx - 8 * HS, hy - 22 * HS)], mem, mat='wing', vol=2)   # crest
    p.poly([(hx - 4 * HS, hy), (hx - 13 * HS, hy + 2 * HS), (hx - 10 * HS, hy + 7 * HS), (hx - 3 * HS, hy + 6 * HS)], spike, mat='scales', vol=1.5)
    p.ellipse(hx + 11 * HS, hy - 4.2 * HS, 2, 1.2, eye, mat='glow', vol=.5, spec=.8, line=False)
    p.ellipse(hx + 11.4 * HS, hy - 4.2 * HS, .5, 1, '#100808', mat='solid', vol=.3, line=False)
    p.ellipse(hx + 27 * HS, hy - 1.6 * HS, .9, .6, '#140808', mat='solid', vol=.3, line=False)    # nostril
    if fire:
        mx, my = hx + 30 * HS, hy + 3 * HS
        for col, w, L in (('#c8281a', 15, 96), ('#ff7a1a', 10, 86), ('#ffd050', 5.5, 70), ('#fff6c0', 2.4, 44)):
            pts = ragged([(mx, my - 1.5)] + bez([(mx, my - 1.5), (mx + L * .5, my - w), (mx + L, my - w * .4)], 10)[1:], 1.2, int(L), 3)
            pts += ragged(bez([(mx + L, my + w * .6), (mx + L * .5, my + w * 1.1), (mx, my + 2)], 10), 1.2, int(L) + 1, 3)
            p.poly(pts, col, mat='fire', vol=4, amb=.85, spec=.3, rim=0, line=col == '#c8281a')
        for k in range(5):
            p.ellipse(mx + 30 + k * 7, my - 12 + (k * 13) % 22, .8, .8, '#ffcc60', mat='glow', vol=.3, line=False)
    wing(p, sh, frame, spike, mem, near=True, span=1.1 if wyvern else 1, seed=seed + 1)
    return p
