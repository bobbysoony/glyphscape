"""The march town, stepped keep and three outlying farmsteads.

All footprints and roads share 720 x 203 layout coordinates. Architecture
stays put across resolutions; the last pass snaps trim to whole glyphs.
"""
import math
import random
import numpy as np

import paint_world as p
from paint_world import cells, gx, gy, hexc, poly, ellipse, stands, ENG

INK = '#182431'
PAPER = '#b0a186'
LEAD = '#4d5763'
STONE = '#766f65'
BRICK = '#77513e'
BANNER = ('#933f2e', '#c59659')
# Each gate is set into a stretch of the curtain wall. The same thresholds
# finish the traffic splines, even as the walls turn uphill at either end.
WEST_GATE, MAIN_GATE, EAST_GATE = (369,79), (500,81), (550,76)
WEST_CORNER, EAST_CORNER = (351,77), (567,73)


def box(x0, y0, x1, y1, mat, tone, mark=0, tex=0):
    cells(gx(x0), gy(y0), max(gx(x0)+1, gx(x1)), max(gy(y0)+1, gy(y1)), mat, tone, mark, tex)


def light(x, y, height=1):
    box(x, y, x+1, y+height, 'window', '#2b3032', '|')
    ENG['windows'] += 1


def lantern(x, y):
    box(x, y, x+1, y+1, 'lantern', '#a16d31', 'o')
    ENG['lamps'].append([gx(x), gy(y), round(3.5*p.FX, 1)])


@stands(lambda x, y, *args, **kw: y)
def home(x, y, w, h, rise, roof, face, gable, chimney):
    """An irregular bay, ridge and half-timbered return in oblique view."""
    eave = y-h
    summit = eave-rise
    hip = w*(.42 if gable else .20)
    front = x+hip
    end = x+2*hip
    box(x, eave, x+w, y, 'plaster', face, tex=.13)
    box(x, y-1, x+w, y, 'stone', '#39373a', '_')
    box(x+hip*2, eave, x+w, y, 'stone', hexc(face)*.64, tex=.18)
    # Bargeboards and the deep shadow at the side of the roof.
    box(x, eave, x+w, eave+.5, 'wood', INK, '-')
    poly([(x-.6, eave), (front, summit), (end+.6, eave)], 'plaster', face, tex=.12)
    poly([(x-.7, eave+.15), (front, summit-.4), (front+.9, summit),
          (x+.5, eave+.4)], 'wood', INK, '/')
    poly([(front, summit-.3), (x+w-hip, summit-.3), (x+w+.9, eave),
          (end, eave)], 'slate' if roof != '#9b7759' else 'thatch', roof, tex=.19)
    poly([(front-.4, summit), (front+.4, summit), (end+.6, eave),
          (end-.5, eave)], 'wood', INK, '\\')
    box(front, summit, x+w-hip, summit+.35, 'tile', hexc(roof)*1.5, '_')
    if chimney:
        box(x+w*.7, summit-1.1, x+w*.7+1, summit+1.5, 'stone', '#434343', '|')
        ENG['chimneys'].append([gx(x+w*.7), gy(summit-1.1)])
    for px in (x, end, x+w-.7):
        box(px, eave, px+.4, y, 'timber', '#352d2a', '|')
    if h >= 4:
        box(x, eave+h*.56, x+w, eave+h*.56+.4, 'wood', '#47352e', '=')
    for wx in range(1, int(w)-1, 3):
        light(x+wx, eave+1)
    if rise >= 2.8:
        light(front-.4, eave-1.4)
    box(front-.45, y-max(1,h*.42), front+.8, y, 'dark', INK, '[')


@stands(lambda x, y, *args, **kw: y)
def tower(x, y, w, h, flag=False, keep=False):
    lo, hi = x-w/2, x+w/2
    top = y-h
    box(lo, top, hi, y, 'stone', STONE, tex=.19)
    box(lo, top, lo+1, y, 'wall', '#a59a82', '|')
    box(hi-w*.34, top, hi, y, 'stone', '#3e4348', tex=.14)
    box(hi-.5, top, hi+.25, y, 'dark', INK, '|')
    box(lo-.6, top+.8, hi+.6, top+1.5, 'stone', '#302e31', '=')
    box(lo-.6, top, hi+.6, top+.8, 'stone', '#928472', '_')
    p.battlements(gx(lo-.6), gx(hi+.6), gy(top)-1, 'stone', STONE)
    for k in range(2, int(h)-1, 3):
        for dx in ([.17, .38, .56, .8] if keep else [.4]):
            light(lo+w*dx, top+k, 1.35)
    if flag:
        p.pole(gx(x), gy(top)-1, max(2, gy(2.7)), *BANNER)
    ENG['torches'].append([gx(lo+1), gy(top+2), round(2.9*p.FX, 1)])


@stands(lambda x, y, *args, **kw: y)
def gate(x, y, large=False):
    h = 7 if large else 5
    box(x-6, y-h, x+6, y, 'wall', '#766b5d', tex=.11)
    p.battlements(gx(x-5), gx(x+5), gy(y-h)-1)
    for sign in (-1, 1):
        tower(x+5*sign, y, 4, h+1, flag=large and sign == -1)
        lantern(x+sign*3.5, y-3)
    for inset, mat, col in [(0, 'stone', PAPER), (.8, 'dark', '#181d28')]:
        ellipse(x, y-2, 3-inset, 2.2-inset*.5, mat, col)
        box(x-3+inset, y-2, x+3-inset, y, mat, col)
    box(x-1.4, y-.7, x+1.4, y, 'track', '#99856a', '-')


def wall_path(points, height, tone):
    # Follow changes of grade so wall towers are grounded at every turn.
    xs, ys = zip(*points)
    for u in range(gx(xs[0]), gx(xs[-1])):
        y = float(np.interp(u/p.FX, xs, ys))
        p.FOOT[0] = y
        v, top = gy(y), gy(y-height)
        cells(u, top, u+1, v, 'wall', tone, tex=.17)
        cells(u, v-1, u+1, v, 'wall', '#383a3d', '_')
        cells(u, top, u+1, top+1, 'wall', '#938671', '=')
        if u % 5 == 2 and v-top >= 3:
            cells(u, top+1, u+1, top+2, 'window', '#302f2a', '|')
            ENG['windows'] += 1
        if u % 3:
            cells(u, top-1, u+1, top, 'stone', '#80786d')
        ENG['wall'].append([u, top-1])
    p.FOOT[0] = 0


def keep(r):
    # Leave the existing switchback visible through the rocky outcrop.
    region = np.s_[int(p.P(0,47)[1]):int(p.P(0,72)[1]), int(p.P(520,0)[0]):int(p.P(672,0)[0])]
    road = np.isin(p.mid[region], [p.MAT['road'], p.MAT['track']])
    planes = (p.mid, p.rgb, p.hnt, p.foot)
    saved = [plane[region][road].copy() for plane in planes]
    poly([(531,63),(547,56),(560,51),(589,48),(625,49),(650,55),(666,63),
          (645,66),(604,64),(569,68)], 'crag', '#555f51', tex=.25, tn=p.N_MID,
         shade=('#71735d', '#333d43', (1,.5)))
    for i in range(110):
        x, y = r.uniform(556,647), r.uniform(52,63)
        poly([(x,y),(x-r.uniform(1,5),y+2.6),(x+1,y+.35)],
             'crag', r.choice(['#343b41','#7b7763','#545c50']), '/')
    # Low pollarded trees soften the edge of the scarp.
    shrub = random.Random(837)
    for i in range(48):
        x = shrub.uniform(541,659)
        y = 63 + 2*math.sin((x-520)/10) + shrub.uniform(-1.5,1.5)
        p.tree(x,y,shrub.uniform(1.5,4.3),seed=340+i)
    for plane, old in zip(planes, saved):
        plane[region][road] = old
    wall_path([(557,51),(604,49),(630,51)], 5, '#5c5a54')
    tower(596,50,16,11,True,True)
    tower(579,50,7,8)
    tower(605,50,5,9)
    wall_path([(555,52),(581,51),(611,52),(634,52)], 3.5, '#665f58')
    tower(558,52,6,6)
    tower(575,51,5,5)
    tower(588,51,5,6)
    tower(631,52,7,8,True)
    gate(614,52)
    ENG['castle'] = [gx(596), gy(39)]


def chapel():
    home(471,68,18,6,4,LEAD,'#978f80',False,False)
    tower(470,68,6,11)
    poly([(467,56),(470,49),(470,56)],'slate','#83887f','/')
    poly([(470,56),(470,49),(473,56)],'slate','#343c48','\\')
    box(470,48,470.3,50,'wood','#b69e67','+')


def town(r):
    # Terraces are deliberately staggered. Early rows are farthest uphill.
    wall_path([WEST_CORNER,(400,68),(458,62),(530,62),EAST_CORNER], 3, '#585859')
    for i,(y,lo,hi) in enumerate([(62,431,531),(65,403,542),(68,390,550),
                                  (71,375,555),(74,366,552),(77,367,529)]):
        x = lo+r.random()*3
        while x+7 < hi:
            w = r.choice([7,8,10,10,12,14])
            if not (i>2 and 475 < x+w*.5 < 504):
                home(x,y+r.uniform(-.85,.55),w,r.uniform(3,4.7),r.uniform(2,4.1),
                     r.choice([LEAD,'#394456','#554d47','#3e4c59',BRICK]),
                     r.choice(['#9a8e78','#99866b','#7c796e','#a69d83']),
                     r.random()<.39,r.random()<.12)
            x += w+r.choice([0,0,1,2])
        if i==2:
            chapel()
    # Open cross and small covered stalls immediately behind the gate.
    box(477,69,503,76,'bank','#77695c',tex=.22)
    for x, c in ((478,BRICK),(486,LEAD),(497,'#968160')):
        box(x,70,x+6,72,'cloth',c,'=')
        for dx in (0,5):
            box(x+dx,72,x+dx+.5,74,'wood',INK,'|')
    box(493,68,494,74,'stone',PAPER,'|')
    box(492,69,495,70,'stone',PAPER,'+')
    lantern(493,68)
    wall_path([WEST_CORNER,WEST_GATE,(405,80),(456,80),MAIN_GATE,
               (532,78),EAST_GATE,EAST_CORNER],4,'#746550')
    for x,y in ((385,79.5),(413,80),(437,80),(462,80),(523,79),(536,77.5)):
        tower(x,y,5,6)
    for x,y in (WEST_CORNER,EAST_CORNER):
        tower(x,y,7,7)
    for threshold in (WEST_GATE,MAIN_GATE,EAST_GATE):
        gate(*threshold,large=threshold==MAIN_GATE)


def countryside():
    # The miller's post mill is a separate animated sprite.
    ENG['windmill'] = [gx(240), gy(60)]
    home(247,60,10,2,2,'#806856','#9b917d',False,False)
    # A grain mill over the bank with the wheel in the shallows.
    home(280,94,17,4,3,'#806856','#938c7a',False,False)
    ellipse(298.5,93,4,2.25,'wood','#282f31')
    for i in range(14):
        a = i*math.tau/14
        box(298+3.6*math.cos(a),92.6+1.85*math.sin(a),
            299+3.6*math.cos(a),93.3+1.85*math.sin(a),'wood','#94806a','+')
    box(298,92.5,299,93.5,'stone','#8f8878','*')
    for bx,by,sgn in [(364,124,1),(656,98,-1)]:
        home(bx-8,by,16,4,3.6,'#9b7759','#b4a387',False,True)
        barn_y=by+.6 if sgn>0 else by-6
        home(bx+sgn*19-6,barn_y,12,3,3,'#897059','#8d856f',False,False)
        x=bx+sgn*31
        poly([(x-4,barn_y),(x-2,barn_y-3),(x,barn_y-4),(x+2,barn_y-3),(x+4,barn_y)],
             'thatch','#a98a54',tex=.3)
        for j in range(16):
            X=gx(bx+sgn*(10+j))
            cells(X,gy(barn_y+1),X+1,gy(barn_y+1)+1,'wood','#483930','+' if j%4==0 else '-')
    # The tilt yard, outside the eastern approach, with weathered guild cloth.
    box(637,112,679,115,'plough','#756450',tex=.22)
    for x,c in [(643,BRICK),(656,LEAD),(669,'#836e45')]:
        poly([(x-6,113),(x,109),(x+6,113)],'cloth',c,'/')
        poly([(x,109),(x+2,113),(x+6,113)],'cloth','#b4a68c','\\')
        p.pole(gx(x),gy(109),2,c,'#c4b88b')
    for X in range(gx(635),gx(681)):
        cells(X,gy(115),X+1,gy(115)+1,'wood','#453832','+' if X%5==0 else '-')


def paint():
    r = random.Random(732)
    keep(r)
    town(r)
    countryside()
