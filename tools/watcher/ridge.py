"""The near ridge, using the painter's 720 by 203 design space.

The walkable surface runs a few steps behind the lip. Only the oak has its
own depth, everything else here is closer to the viewer than all road traffic.
"""
import math
import random

import numpy as np

import paint_world as p

# The camp and the horse are on shelves of the same hill. This line also
# drives the height of the knight's feet throughout the walk.
PATH = [(0, 87), (21, 90), (73, 92), (99, 102), (120, 125), (141, 149),
        (162, 167), (183, 180), (229, 176), (295, 174), (350, 180),
        (420, 205), (720, 290)]
LIP = [(0, 84), (43, 87), (80, 88), (117, 96), (135, 103), (143, 117),
       (163, 155), (175, 168), (203, 169), (235, 168), (267, 167),
       (281, 163), (326, 164), (355, 166), (371, 171), (381, 178),
       (412, 185), (433, 186), (444, 194), (475, 202), (488, 209)]


def height(x, profile):
    return np.interp(x, *zip(*profile))


def limb(pts, widths, col, mark='/'):
    """A tapering branch, measured perpendicular to its growth."""
    for (x0, y0), (x1, y1), a, b in zip(pts, pts[1:], widths, widths[1:]):
        dx, dy = x1 - x0, (y1 - y0) * 2
        d = max(.01, math.hypot(dx, dy))
        u, v = -dy / d, dx / (2 * d)
        p.poly([(x0 - u*a, y0 - v*a), (x0 + u*a, y0 + v*a),
                (x1 + u*b, y1 + v*b), (x1 - u*b, y1 - v*b)],
               'wood', col, hint=mark, tex=.28)
        p.ellipse(x0, y0, a, a / 2, 'wood', col, hint=mark, tex=.24)


@p.stands(lambda: 90)
def oak():
    r = random.Random(4571)
    # A fork, a broken spur and a long horizontal limb leaning over the saddle.
    shadow, bark = '#1c2222', '#563d29'
    limb([(19, 89), (10, 79), (9, 68), (-2, 48), (-9, 20)],
         [11, 10, 13, 8, 1], shadow, '|')
    limb([(7, 72), (24, 60), (32, 55), (53, 53), (66, 47), (83, 46),
          (101, 43), (117, 45)], [10, 8, 6, 4, 4, 3, 2, .4], shadow)
    limb([(7, 89), (8, 73), (18, 62), (39, 43), (46, 29)],
         [8, 6, 5, 4, .6], bark)
    limb([(16, 90), (16, 70), (25, 61), (45, 55), (60, 52)],
         [3.8, 1.7, 2, 2, .5], '#806040')
    for x in [-14, 1, 27, 39, 51]:
        limb([(12, 83), (x * .7, 89), (x, 93)], [4.5, 2.4, .3], bark)
    # Bare lower twigs, irregularly turning towards the wind.
    for i in range(5):
        x, y = r.uniform(63, 85), r.uniform(45, 49)
        for j in range(r.randint(6, 11)):
            a, b = x + r.uniform(3, 9), y + r.uniform(-1.6, 2.2) + i*.35
            limb([(x, y), (a, b)], [max(.6, 2 - .19*j), .55], shadow)
            if r.random() < .34:
                limb([(x, y), (x + 4, y - 2)], [.9, .3], shadow)
            x, y = a, b
    # Boughs carry flattened, overlapping clumps with broken contours.
    for i, (x, y, rx, ry) in enumerate([
            (45, 39, 44, 9), (86, 38, 35, 8), (115, 43, 39, 5),
            (100, 31, 34, 5), (63, 29, 28, 6), (23, 23, 26, 6),
            (12, 38, 34, 12), (-2, 47, 19, 6)]):
        limb([(16, 58), (x*.56, y + 12), (x, y)], [3, 2, .4], shadow)
        for j in range(22):
            a, rad = r.uniform(0, math.tau), r.random() ** .6
            cx = x + math.cos(a)*rx*rad
            cy = y + math.sin(a)*ry*rad - .02*(cx-x)
            level = .35 + (y-cy)/ry * .44 + r.uniform(-.17,.14)
            colour = p.mixc('#102a24', '#829638', max(.02, level))
            p.ellipse(cx, cy, r.uniform(5,11), r.uniform(1.4,3.5),
                      'crown', colour, tex=.37)
            p.ellipse(cx-1.6,cy-1.4,r.uniform(2,5),r.uniform(.7,1.6),
                      'crown',colour*r.uniform(1.22,1.62),tex=.39)
            for k in range(10):
                p.ellipse(cx + r.gauss(3, 7), cy + r.gauss(-.3, 2.1),
                          r.uniform(.5, 2), r.uniform(.3, .9),
                          'crown', colour * r.uniform(.65,1.8),
                          hint=r.choice(",';:o*"), tex=.24)


def slab(x, y, w, h, depth, r):
    """Broken slate with pale bedding planes and oblique joints."""
    n = max(6, round(w / 2))
    slope = r.uniform(-.4, .9)
    drift = r.uniform(-.36, .68) * depth
    ledge = [(x + w*i/n, y - i/n*h*slope + r.uniform(-.46,.46)
              - math.sin(i/n*math.pi)*h*.38) for i in range(n+1)]
    base = [(a + drift + r.uniform(-2,2), b + depth) for a,b in ledge]
    p.poly(ledge + base[::-1], 'cliff', '#25313d', tex=.22,
           shade=('#384553', '#101c2a', (1,1)))
    for i in range(1,n):
        a, b = ledge[i]
        f = r.uniform(.25,1)
        p.poly([(a,b), (a+r.uniform(.55,2.8), b), (a+drift*f, b+depth*f)],
               'cliff', r.choice(['#192730','#101922','#41505d']), hint='|', tex=.25)
    p.poly(ledge + [(x+w*.77,ledge[-1][1]-h*.56), (x+w*.32, y-h*.93)],
           'crag', '#78828a', hint='-', tex=.28,
           shade=('#465563', '#92928a', (.4,-1)))
    for i in range(n):
        a,b = ledge[i]
        if r.random() < .6:
            p.ellipse(a, b, r.uniform(.6,1.65), .32, 'crag', '#8a9290', hint='-')
    for j in range(int(depth/4)):
        u,v=r.choice(ledge)
        offset=r.uniform(1.2,depth)
        u += drift*offset/depth
        v += offset
        p.poly([(u-6,v+1),(u,v),(u+3,v-.3),(u+1,v+.4)],
               'cliff','#131e2b',hint='-')


@p.stands(lambda: 202)
def turf():
    r = random.Random(224)
    # Depth into the near face. A high dark shelf on the left, a ridge of
    # seedheads on the right catching the last light above the cut stone.
    for x0 in range(0, p.gx(482), 64):
        x1 = min(x0+64, p.gx(482))
        i, j = x0*p.PX, x1*p.PX
        x = np.arange(i,j) / (p.FX*p.PX)
        y = np.arange(p.IH, dtype=np.float32)[:,None] / (p.FY*p.PY)
        depth = y - height(x,LIP) + (p.N_MID[:,i:j]-.5)*1.1
        grain = p.N_FINE[:,i:j]*.2 + p.N_MID[:,i:j]*.38 + p.N_BIG[:,i:j]*.42
        bright = np.clip(.15 + .35*np.exp(-np.maximum(0,depth)*.07)
                         + (grain-.5)*.95, .02,1)
        rgb = p.mixc('#162824', '#8a9e47', bright[...,None])
        p._apply(0,p.IH,i,j,depth >= 0,'hillgrass',rgb)
    for x,y,w,h in [(422,190,40,4),(405,187,30,3),(365,182,46,7),
                     (328,172,44,7),(291,169,61,5),(324,176,39,5),
                     (291,191,55,5),(217,186,75,5),(143,204,116,6),
                     (25,196,68,7),(77,182,33,4)]:
        slab(x,y,w,h,32 if x>285 else 4,r)
    # Banks of bent grass. Each tapered blade carries a hint that lets the
    # existing gust pass bend its corresponding glyph.
    for i in range(820):
        x = r.uniform(0,352)
        y = height(x,LIP)
        if i > 245:
            y += r.uniform(0, min(203-y,18 if x>273 else 130))
        if x > 300 and i % 4: continue
        tall = r.uniform(1.3,6)
        k = r.uniform(.12,.71)
        for j in range(r.randint(3,7)):
            u,v = x+r.uniform(-3,3), y+r.uniform(-.7,.7)
            h = tall*r.uniform(.4,1.25)
            m = r.uniform(.28,1.2)
            colour = p.mixc('#102622','#c5ac51',k*r.uniform(.2,1.3))
            p.poly([(u,v),(u+1.15,v),(u+h*m+1,v-h*.75),(u+h*m*2,v-h),
                    (u+h*m,v-h*.7)],'hillgrass',colour,hint=r.choice("';,\""))
    # Small fire pit, retaining a visible ring even with the fire out.
    p.ellipse(229,176,14,2.25,'dark','#181c23')
    for i in range(13):
        a=i*math.tau/13
        x,y=229+12*math.cos(a),176+2*math.sin(a)
        p.ellipse(x,y,2.45,1,'rockfg','#434951',tex=.26)
        p.ellipse(x-.6,y-.5,1.8,.44,'rockfg','#968977',hint='-')


def paint():
    turf()
    oak()
    p.ENG['hill'] = [round(float(height(i/p.FX, PATH))*p.FY, 2) for i in range(p.W)]
    for name,x,y in [('stand',183,180),('fire',229,176),('tree',21,90),('horse',77,92)]:
        p.ENG[name] = [p.gx(x),p.gy(y)]
