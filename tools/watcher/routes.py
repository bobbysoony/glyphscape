"""The crossing. One set of centre lines for drawing, traffic and stopping wagons.

Coordinates in the painter's 720 by 203 design space. The splines pass through
every control point, including the two abutments and the crown of each bridge.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

import paint_world as p
from outpost import WEST_GATE, MAIN_GATE, EAST_GATE


def curve(nodes):
    """Cardinal spline with short tangents at the turns of a lane."""
    points = []
    for k, (a, b) in enumerate(zip(nodes, nodes[1:])):
        before = nodes[max(0, k - 1)]
        after = nodes[min(len(nodes) - 1, k + 2)]
        n = max(2, math.ceil(math.hypot(a[0]-b[0], 2*(a[1]-b[1])) / 2))
        for step in range(n):
            t = step / n
            s = t*t*(3-2*t)
            points.append(tuple(
                a[i]*(1-s) + b[i]*s + .32*t*(1-t)*(
                    (1-t)*(b[i]-before[i]) - t*(after[i]-a[i]))
                for i in (0, 1)))
    return points + [nodes[-1]]


def point(x, y):
    return [round(x*p.FX, 1), round(y*p.FY, 1)]


def river():
    spine = curve([(157, 49), (169, 55), (158, 62), (203, 66), (225, 69),
                   (241, 75), (273, 80), (302, 81), (314, 80), (309, 85),
                   (287, 90), (306, 94), (368, 99), (391, 107), (434, 110),
                   (462, 115), (487, 119), (543, 121), (578, 130), (644, 137), (739, 152)])
    def radius(y):
        return max(1.8, 1.5 + (y-49)*.205)
    p.band(spine, radius, 'bank', '#625e4e', pad=2.1, tex=.23)
    p.band(spine, radius, 'bank', '#343f44', pad=1.3, tex=.12)
    mask = p._band_mask(spine, radius)
    # Use broken glints, with the scene's water animation on top.
    strip = np.clip((np.arange(p.IH)/p.PY/p.FY - 48)/114, 0, 1).astype('f')
    hue = p.hexc('#94aebf') + strip[:, None, None]*(p.hexc('#405876')-p.hexc('#94aebf'))
    p._apply(0, p.IH, 0, p.IW, mask, 'water', hue*(.85 + p.N_MID[..., None]*.24), '~')
    glints = mask & (p.N_FINE > .75)
    p.rgb[glints] *= 1.45
    p.hnt[glints] = ord('-')


def bridge(lane, left, right, arches):
    """Sandstone arch rings, a dark soffit and a lantern at each abutment."""
    # Draw the deck under the actual feet of the travellers. The far parapet
    # is one course higher than the roadway, the near face falls to the river.
    xs, ys = zip(*[xy for xy in lane if left <= xy[0] <= right])
    span = (right-left) / arches
    rise = span * .23
    waterline = p.gy(max(ys) + rise + 1)
    for i in range(p.gx(left), p.gx(right)+1):
        x = i/p.FX
        t = (x-left) / span % 1
        deck = p.gy(float(np.interp(x, xs, ys)))
        gap = math.sqrt(max(0, 1 - ((t-.5)/.41)**2))
        spring = max(deck+3, waterline-round(p.FY*rise*gap))
        # The middle of each span is in deep shade. The arch lip and the
        # cutwaters stay warm, with a broken reflection at their feet.
        p.cells(i, spring, i+1, waterline, 'dark', '#17212b', ':')
        if gap > 0:
            p.cells(i, spring, i+1, spring+1, 'stone', '#493327', '_')
            p.cells(i, waterline, i+1, waterline+1, 'water', '#244151', '~')
        else:
            p.cells(i, waterline, i+1, waterline+1, 'stone', '#855538', '=')
            p.cells(i, waterline+1, i+1, waterline+2, 'water', '#855f44', '-')
        for j in range(deck+1, spring):
            mark = ':' if (i+j*2)%4 == 0 else '='
            col = '#c7905c' if t < .92 else '#86502c'
            if j == spring-1 and gap:
                mark = '/' if t < .43 else '\\' if t > .57 else '#'
                col = '#ffdb94' if i%3 else '#e7b162'
            p.cells(i, j, i+1, j+1, 'stone', col, mark, tex=.12)
        p.cells(i, deck-1, i+1, deck, 'wall', '#754324', '|' if i%5==1 else '_')
        p.cells(i, deck, i+1, deck+1, 'track', '#edcb89', '-')
        p.cells(i, deck+1, i+1, deck+2, 'stone', '#f4c27d', '=')
    for x in (left, right):
        i, j = p.gx(x), p.gy(float(np.interp(x, xs, ys)))
        p.cells(i-1, j-2, i+2, j, 'stone', '#c18c55', '#')
        p.cells(i, j-4, i+1, j-2, 'wood', '#583829', '|')
        p.cells(i, j-4, i+1, j-3, 'lantern', '#d89c4e', '*')
        p.ENG['lamps'].append([i, j-4, round(4*p.FX, 1)])


def paint():
    river()
    e = p.ENG
    origin, gate, mill, keep = (584, 206), MAIN_GATE, (240, 60), (614, 52)
    west, ford, square, cross = (134, 77), (243, 69), (370, 85), (500, 88)
    croft, north, south = (342, 126), (425, 125), (420, 149)
    stop, east, spur, turn = (548, 101), (568, 93), (618, 86), (678, 67)
    site = (530, 99)
    roads = {}

    # Each named segment ends at a junction or a real destination. Keep the
    # narrow verge darker than the paired tyre marks where the lane widens.
    tracks = Image.new('L', (p.IW, p.IH))
    d = ImageDraw.Draw(tracks)
    def lane(name, nodes, scale=1):
        samples = curve(nodes)
        roads[name] = samples
        p.ROADN[name] = len(e['roads'])
        e['roads'].append([point(*xy) for xy in samples])
        for x,y in p._smooth(samples,.62):
            radius = max(1.45, (.40 + y*.023)*scale)
            u, v = p.P(x, y)
            a, b = radius*p.FX*p.PX, radius*.26*p.FY*p.PY
            d.ellipse([u-a, v-b, u+a, v+b], fill=1)
        if scale < .85:
            return
        for side in (-1, 1):
            rut = []
            for j, (x, y) in enumerate(samples):
                x0, y0 = samples[max(j-1,0)]
                x1, y1 = samples[min(j+1,len(samples)-1)]
                dx, dy = x1-x0, (y1-y0)*3.85
                length = math.hypot(dx, dy) or 1
                off = side * (.40+y*.023)*scale*.53/length
                rut.append(p.P(x - off*dy, y + off*dx*.26))
            d.line(rut, fill=2, width=max(1, round(p.FX*1.6)))

    lane('west', [(-4, 70), (58, 62), (91, 65), west])
    lane('ford', [west, (178, 72), (204, 73), (217, 70), (225, 68.5), (233, 70), ford])
    lane('valley', [ford, (251, 66), (218, 63), (189, 60), (187, 45), (152, 38), (106, 34)], .82)
    lane('mill', [(218, 63), mill], .66)
    lane('bridge', [ford, (258, 72), (286, 75), (295, 78), (313, 76.5), (332, 78), square])
    lane('westGate', [square, WEST_GATE])
    lane('wall', [square, (391, 85), (437, 84), (485, 85), cross])
    lane('gate', [cross, gate])
    lane('gateLane', [east, (543, 89), (515, 89), cross])
    lane('westFarm', [west, (155, 83), (221, 91), (246, 96), (280, 111), croft])
    lane('common', [croft, (357, 137), (382, 143), south])
    lane('south', [origin, (567, 187), (529, 175), (502, 167), (439, 155), south], 1.15)
    lane('byre', [south, (418, 142), (419, 132), north])
    lane('croft', [croft, (359, 130), (383, 128), north], .84)
    lane('stoneBridge', [north, (439, 116), (450, 113), (463, 112), (481, 113), (487, 112), (499, 106), (531, 104), stop])
    lane('camp', [stop, (556, 98), east])
    lane('east', [east, (592, 89), spur])
    lane('eastFarm', [spur, (638, 96), (660, 101)], .72)
    lane('bypass', [spur, (663, 81), (672, 77), turn])
    lane('keep', [turn, (643, 71), (603, 72), (597, 65), (621, 56), keep], .81)
    lane('eastGate', [(603, 72), (578, 77), (559, 80), (551, 79), EAST_GATE])
    lane('uplands', [turn, (691, 62), (676, 54), (687, 47), (725, 43)], .75)
    mat = np.asarray(tracks)
    p._apply(0, p.IH, 0, p.IW, mat == 1, 'road', '#b7a383', tex=.21, tn=p.N_MID)
    p._apply(0, p.IH, 0, p.IW, mat == 2, 'track', '#d7c29c', tex=.2)
    bridge(roads['ford'], 217, 233, 1)
    bridge(roads['bridge'], 295, 332, 3)
    bridge(roads['stoneBridge'], 439, 487, 3)

    e.update(preciseRoads=True, gate=[p.gx(gate[0]), p.gy(gate[1])], mill=point(*mill),
             castleGate=point(*keep), valley=p.ROADN['valley'],
             pasture=[point(375, 132), point(396, 137)],
             personRows=[round(max(1.4, (y/p.FY-36)*.061)*p.FY, 3) for y in range(p.H)])
    def chain(*segments):
        return [point(*xy) for segment in segments for xy in segment[:-1]] + [point(*segments[-1][-1])]
    fork = (499, 106)
    approach = roads['stoneBridge'][:roads['stoneBridge'].index(fork)+1]
    entrance = curve([fork, (519, 101), site])
    departure = curve([site, (540, 100), stop])
    e['wayside'] = dict(site=point(*site),
        inbound=chain(roads['south'], roads['byre'], approach, entrance),
        outbound=chain(departure, roads['camp'], roads['gateLane'], roads['gate']))
    e['folk'] = [[p.ROADN[name], a, b, 'walker-'+role, seconds] for name, a, b, role, seconds in (
        ('valley', .06, .24, 'peasant', 64), ('wall', .11, .46, 'merchant', 88),
        ('wall', .72, .99, 'peasant', 65), ('croft', .19, .62, 'peasant', 74),
        ('gateLane', .63, .97, 'hunter', 83), ('eastFarm', .42, .86, 'peasant', 80),
        ('eastGate', .1, .86, 'guard', 96), ('bridge', .53, .94, 'merchant', 92))]
