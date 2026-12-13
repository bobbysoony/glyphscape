"""People, drawn from a pose skeleton so one drawing gives every pose, size and outfit.

Units: a standing person is ~100 tall (feet at y=100). Side view faces right (+x); mirror the sprite for left.
"""
import math
from hdlib import Pic, bez, ragged, ellipse_pts

STEEL, STEEL_D, MAIL = '#bcc4d0', '#7a8290', '#868e9c'
GOLD, LEATHER, LEATHER_D = '#e0b050', '#7a4c2a', '#4a2c18'
SKIN = '#d8a07a'
HAIR = {'young': '#4e2e18', 'grey': '#8e8a84', 'old': '#e2e0da', 'blond': '#c8a050', 'black': '#2a2420', 'red': '#9a4420'}

# outfits: what each body part is made of
KITS = {
    'commander': dict(body='plate', cape='#b4262a', cape_in='#5c1216', trim=GOLD, tabard=None, plume=None),
    'knight':    dict(body='plate', cape=None, tabard='#2a4a9a', trim=GOLD),
    'squire':    dict(body='mail', cape=None, tabard='#8a6a3a', trim=None),
    'guard':     dict(body='mail', cape=None, tabard='#9a2a2a', trim=None, helm='kettle'),
    'peasant':   dict(body='cloth', tunic='#7a6a48', legs='#5a4a36', hood=None),
    'pilgrim':   dict(body='cloth', tunic='#5a4e44', legs='#3e362e', hood='#5a4e44', robe=True),
    'hunter':    dict(body='cloth', tunic='#3e5a2e', legs='#4a3a28', hood='#2e4a24'),
    'merchant':  dict(body='cloth', tunic='#6a2a5a', legs='#3a2a2a', hat='#3a2a4a', robe=True),
    'messenger': dict(body='cloth', tunic='#2a5a7a', legs='#3a3028', hood='#1e4a66'),
    'goblin':    dict(body='cloth', tunic='#5a4426', legs='#3a3020', skin='#6a8a3a'),
}


def arm_kw(spec=.6):
    return dict(vol=2.2, amb=.4, spec=spec, rim=.3, mat='plate')


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def frame(o, u, v):
    """Local frame: point(a along u, b along v)."""
    return lambda a, b: (o[0] + u[0] * a + v[0] * b, o[1] + u[1] * a + v[1] * b)


def norm(x, y):
    L = math.hypot(x, y) or 1
    return x / L, y / L


# ---------------- side view ----------------

# Profile of the foreground watcher, shared between the hill and the log.
# All distances in design units, relative to the ear. The closer poses leave
# about 18–26 rows for a face. Align the eyelid and mouth with cell centres
# so averaging two neighbouring rows cannot erase the expression.
def portrait(p, c, age, turned=False):
    cx, cy = c
    scale = .87 if turned else .91
    def point(x, y):
        return cx+scale*x, cy+scale*y
    def plane(col, pts, mat='skin'):
        p.poly([point(x, y) for x, y in pts], col, mat=mat, line=False, amb=.89, vol=.6, rim=0)
    def stroke(col, pts, w):
        p.path([point(x, y) for x, y in pts], w*scale, col, mat='hair', line=False, amb=.92)
    def snap(y):
        dy = (102 if turned else 104) / p.rows
        return ((math.floor((cy+y*scale)/dy)+.5)*dy-cy)/scale

    ink, hair, gold = {
        'young': ('#251d24', '#51342c', '#ab7450'),
        'grey':  ('#2d2730', '#796359', '#dac7ac'),
        'old':   ('#4a4344', '#b4ab9e', '#fff4d7'),
        'blond': ('#513328', '#b37536', '#ffce73'),
    }[age]
    p.limb(point(-1, 3),point(-1.9, 9),3.5,3.6,'#8d503d',mat='skin',vol=2)
    if not turned:
        # The same wool collar is visible over his gorget when he sits.
        for j in (6.6,8.7,10.6):
            stroke('#6e302c',[(-8,j-2.1),(-4,j+1),(1,j+.5),(3,j-.8)],2.7)
            stroke('#c27153',[(-8,j-2.7),(-4,j),(.5,j-.4),(2.9,j-1.5)],.58)
    plane('#bc7052',[(-5,-4),(1,-6),(5.6,-5),(6.4,-2),(6,-1),
                      (8,2),(6.4,2.5),(6.7,4),(6.3,4.6),(6.5,6),
                      (5.3,7.5),(1,7),(-3,5),(-6,1)])
    plane('#f1b480',[(.5,-4),(5.6,-5),(6.4,-2),(6,-1),(8,2),(6.3,2.2),
                      (6.6,4),(4,3.6),(4,3),(1,1),(2,-1)])
    plane('#ffe6ad',[(4,-5),(5.6,-5),(6.4,-2.4),(5.4,-2.4)])
    plane('#995039',[(1,-1),(4,.1),(6,0),(4.3,1.1),(1,1.7)])
    plane('#ffd098',[(.9,.6),(4.7,0),(5.2,1.3),(3,2.1)])
    plane('#a86349',[(5.5,-.8),(5,1.9),(6.6,2.4),(6.1,.4)])
    stroke('#ffe6b0',[(6,-.7),(7.9,1.9)],.55)
    stroke('#662d22',[(5.4,2),(6,2.2),(7,2.1)],.56)
    if age in ('grey','old'):
        stroke('#8a5040',[(5,1.9),(3.7,2.9),(3.3,4.1)],.42)
        stroke('#964a33',[(3.3,-3.7),(5.6,-3.9)],.39)

    # Windblown crown, nape and individual curling locks framing the ear.
    plane(ink,[(-7,5),(-6,2),(-8.8,4),(-7,0),(-8,-3),(-6,-6),
               (-3,-8.4),(2,-8.7),(5.9,-6.8),(6.5,-5),(4.3,-5.2),
               (2,-4),(.6,-1),(-1,0),(-1.5,4),(-3,7),(-4,5),(-6,7)],'hair')
    for j in range(6):
        q = j*.81
        x = 5.3-q
        stroke(hair,bez([(x,-6+q*.35),(2,-9+q),(-4-q*.4,-8+q),(-7.9,-3+q*1.68)],8),1.25)
        stroke(gold,bez([(x,-6.4+q*.35),(-1,-10.1+q),(-6,-6.8+q*1.5),(-8.7,-2+q*1.72)],8),.36 if j>1 else .66)
    # Locks behind the ear, curling free at the end.
    for j in range(5):
        x, y = -6+j, 4.2 + (j%3)*.78
        stroke(hair,bez([(x+1,-3),(x-2.2,2),(x+.2,y-1),(x-1.7,y+.5)],8),1.25)
        stroke(ink,bez([(x+.1,-1.6),(x-1.5,.7),(x+.5,y-1),(x-1,y)],8),.62)
        stroke(gold,[(x-1,1.4),(x-.8,2.7),(x-1,y-.6)],.38)
    stroke(hair,[(5.4,-5.8),(2.4,-5.1),(.6,-2.4),(.6,.4)],1.5)
    stroke(gold,[(4.1,-5.8),(1.5,-5.1),(.3,-3.1)],.52)
    ear = -.7 if not turned else .45
    plane('#ec9d66',[(ear-1,-1.7),(ear+.42,-1.5),(ear+.7,1),(ear,2),(ear-1,1),(ear-1.5,-.6)])
    stroke('#7d3f31',[(ear-.8,0),(ear-.7,-.82),(ear,-.6),(ear-.2,.8)],.65)

    # Beard grows longer and greyer. Keep a distinct opening at the lips.
    length = dict(young=.4, grey=1.1, old=2.4, blond=0)[age]
    if age != 'blond':
        plane(ink,[(ear+.5,-.5),(1.8,2),(3.5,3.5),(6.4,3),(6.7,5),
                   (6,7.6+length),(4,8.1+length),(.4,6.7),(-1,3)],'hair')
        for i in range(6):
            x = .3+i*.94
            y = 5.4 + i*.31 + length
            stroke(hair,[(x,3.7+i*.28),(x+.35,y-.8),(x+.76,y-.33*(i%2))],1)
            if i%2:
                stroke(gold,[(x+.2,y-1.3),(x+.6,y-.24)],.46)
        stroke(hair,[(3.4,3.8),(5,3),(6.5,3.4)],.87)
    mouth = snap(4.1)
    stroke('#c65c42',[(3.5,mouth),(5.4,mouth-.5),(6.6,mouth-.4)],1.1)
    stroke('#f3a57b',[(4.4,mouth+.85),(6.4,mouth+.85)],1.12)
    stroke('#261621',[(3.2,mouth+.3),(4.7,mouth),(6.55,mouth)],.83)
    y = snap(-.76)
    stroke('#6e3729',[(1.6,y-.39),(3.3,y-.72),(5,y-.47)],1.45)
    stroke('#231b20',[(1.65,y-1.5),(3.3,y-1.87),(5.65,y-1.3)],.97)
    stroke('#fff5d6',[(2.9,y),(4.84,y)],.9)
    stroke('#111724',[(4.6,y-.4),(4.5,y+.36)],1)


def head_side(p, c, age, beard=True, helm=None, hood=None, hat=None, skin=SKIN):
    cx, cy = c
    hair = HAIR[age]
    SKIN = skin
    p.limb((cx - .5, cy + 5), (cx - 1.8, cy + 11), 3.3, 3.8, SKIN, mat='skin', vol=2, rim=.3)
    face = [(cx - 6.6, cy - 1.5)] + bez([(cx - 6, cy - 7.5), (cx + 1, cy - 9.6), (cx + 5.6, cy - 4.4)], 10) + [
        (cx + 5.9, cy - 2.6), (cx + 5.5, cy - 1.6), (cx + 7.6, cy + 2.2), (cx + 6.9, cy + 2.8), (cx + 6, cy + 2.9),
        (cx + 6.3, cy + 3.9), (cx + 5.8, cy + 4.6), (cx + 6, cy + 5.6), (cx + 4.6, cy + 7.6), (cx + 1, cy + 8.2),
        (cx - 2.4, cy + 6.4), (cx - 5.6, cy + 4)]
    p.poly(face, SKIN, mat='skin', vol=3.5, rim=.35)
    p.ellipse(cx - 1.3, cy + .6, 1.3, 2, '#b47c5a', mat='skin', vol=1, rim=.4)                    # ear
    p.poly([(cx + 2.4, cy - 1.6), (cx + 4.4, cy - 1.9), (cx + 4, cy - .9), (cx + 2.6, cy - 1)], '#2a1810', mat='hair', vol=.4, line=False)  # eye
    p.poly([(cx + 1.8, cy - 3.4), (cx + 5.6, cy - 3.6), (cx + 5.5, cy - 2.6), (cx + 2, cy - 2.5)], hair, mat='hair', vol=.5, rim=0, line=False)  # brow
    if helm == 'kettle':
        p.poly(bez([(cx - 9, cy - 2), (cx - 6, cy - 12), (cx + 6, cy - 12), (cx + 9, cy - 2)], 12), STEEL_D, mat='plate', spec=.6, vol=3)
        p.poly([(cx - 11, cy - 3.5), (cx + 11, cy - 3.5), (cx + 9, cy - 1.5), (cx - 9, cy - 1.5)], STEEL, mat='plate', spec=.6, vol=1)
        return
    if hood:
        p.poly(bez([(cx + 6.5, cy - 1), (cx + 5, cy - 12), (cx - 9, cy - 9)], 10) + bez([(cx - 9, cy - 9), (cx - 10, cy + 4), (cx - 6, cy + 12)], 8) +
               [(cx + 4, cy + 11), (cx + 1, cy + 7), (cx - 2, cy), (cx + 1, cy - 5)], hood, mat='cloth', tex='cloth', vol=3, rim=.3)
        return
    p.poly(bez([(cx + 5.4, cy - 4.8), (cx + 3, cy - 10.4), (cx - 6.5, cy - 9.2)], 10) +
           bez([(cx - 6.5, cy - 9.2), (cx - 10, cy - 2), (cx - 7, cy + 7.5)], 10) +
           [(cx - 4.2, cy + 6.2), (cx - 3.4, cy + 1.6), (cx - 1.4, cy - 1.8), (cx + 1.4, cy - 4.8)], hair,
           mat='hair', vol=2.5, tex='fur', tscale=.6, tamt=.9, rim=.3)
    for i in range(4):   # strands swept back
        p.path(bez([(cx + 3 - i * 2.4, cy - 8.4 + i * .5), (cx - 2 - i * 2.2, cy - 8 + i * 1.6), (cx - 6 - i * 1.2, cy - 3 + i * 2.5)], 6), .45,
               '#000000', alpha=.35, mat='hair', line=False)
    if hat:
        p.poly([(cx - 10, cy - 6), (cx + 9, cy - 6), (cx + 7, cy - 8), (cx + 3, cy - 14), (cx - 5, cy - 14), (cx - 8, cy - 8)], hat, mat='cloth', vol=3)
    if beard:
        bl = {'young': 2.6, 'grey': 4.2, 'old': 6.2, 'blond': 0, 'black': 3, 'red': 3}[age]
        if bl:
            p.poly([(cx - 2, cy + .8), (cx - .6, cy + 3.6), (cx + 3.4, cy + 4.1), (cx + 6, cy + 3.4), (cx + 6.4, cy + 5.6),
                    (cx + 4.6, cy + 5.4 + bl), (cx + 1.2, cy + 5.8 + bl), (cx - 1.6, cy + 4.6)], hair, mat='hair', vol=1.6, tex='fur', tscale=.5, rim=.3)
            p.path([(cx + 4.4, cy + 4), (cx + 6.4, cy + 3.8)], .5, '#7a3a2e', mat='skin', line=False)   # mouth


def cape_side(p, kit, sh, hip, ground, sweep, seed, wind=1.0):
    """Cape hanging from the shoulders and blown back (to the left) by the wind."""
    if not kit.get('cape'):
        return
    x, y = sh[0] - 3, sh[1] - 2
    by = ground - 6
    sw = sweep * wind
    outer = bez([(x + 3, y), (x - sw * .35, y + 6), (x - sw * .85, y + 26), (x - sw, by - 26)], 18)
    hem = ragged(bez([(x - sw, by - 26), (x - sw * .85, by - 2), (x - sw * .3, by + 4), (x + 4, by - 4)], 18), 2.4, seed, 2.4)
    inner = [(x + 5, hip[1]), (x + 5, y + 14)]
    p.poly(outer + hem + inner, kit['cape_in'], mat='cloth', vol=7, amb=.5, rim=.2, tex='cloth', tscale=2.6)
    face = bez([(x + 3, y), (x - sw * .32, y + 7), (x - sw * .8, y + 27), (x - sw * .94, by - 26)], 18)
    face += ragged(bez([(x - sw * .94, by - 26), (x - sw * .78, by - 7), (x - sw * .32, by - 3), (x + 2, by - 10)], 16), 2.2, seed + 3, 2.4)
    face += [(x + 1, y + 28), (x + 3, y + 8)]
    p.poly(face, kit['cape'], mat='cloth', vol=7, amb=.55, rim=.25, tex='cloth', tscale=2.6)
    # folds: long darker and lighter streaks following the flow
    for i, t in enumerate((.25, .45, .62, .8)):
        a0 = lerp((x + 1, y + 6), (x - sw * .3, y + 7), t)
        a1 = lerp((x + 1, by - 12), (x - sw * .9, by - 22), t)
        mid = lerp(a0, a1, .5)
        p.path(bez([a0, (mid[0] - 2 + i, mid[1]), a1], 10), 1.6, kit['cape_in'], alpha=.55, mat='cloth', line=False)
        p.path(bez([(a0[0] - 1.4, a0[1]), (mid[0] - 3.4 + i, mid[1]), (a1[0] - 1.6, a1[1])], 10), 1.0, '#ffffff', alpha=.12, mat='cloth', line=False)
    # torn holes show the dark lining
    for hx, hy, r in ((.55, .78, 1.6), (.7, .9, 1.2), (.35, .92, 1.0)):
        p.ellipse(x - sw * hx, y + (by - y) * hy, r * 1.3, r, kit['cape_in'], vol=.5, mat='cloth', rot=20, line=False)
    p.path(outer, .9, kit['trim'], mat='gold', spec=.4)
    # faded emblem: a gold sun
    ex, ey = x - sw * .55, y + (by - y) * .42
    p.ellipse(ex, ey, 3, 3, kit['trim'], mat='gold', vol=1.5, alpha=.75)
    for k in range(8):
        a = k * math.pi / 4
        p.poly([(ex + 3.4 * math.cos(a - .3), ey + 3.4 * math.sin(a - .3)), (ex + 6 * math.cos(a), ey + 6 * math.sin(a)),
                (ex + 3.4 * math.cos(a + .3), ey + 3.4 * math.sin(a + .3))], kit['trim'], mat='gold', vol=.8, alpha=.7, line=False)


def torso_side(p, kit, neck, hip):
    u = norm(hip[0] - neck[0], hip[1] - neck[1]); v = (-u[1], u[0])
    if v[0] < 0:
        v = (-v[0], -v[1])
    L = math.hypot(hip[0] - neck[0], hip[1] - neck[1])
    F = frame(neck, (u[0] * L, u[1] * L), v)     # a: 0 neck .. 1 hip, b: units to the front
    body = kit['body']
    shell = bez([F(.02, -5.5), F(.02, 3), F(.12, 7.5), F(.32, 9.5), F(.6, 8), F(.86, 6.5), F(1, 6)], 16) + \
        bez([F(1, 6), F(1.06, -1), F(1, -8)], 6) + bez([F(1, -8), F(.6, -10), F(.3, -9.5), F(.08, -7)], 10)
    if body == 'plate':
        p.limb(F(.05, -1), F(-.1, .5), 5.5, 5, MAIL, mat='mail', tex='mail', tscale=.8, vol=2)       # mail collar
        p.poly(shell, STEEL, mat='plate', vol=8, amb=.36, spec=.75, rim=.35)
        p.path(bez([F(.08, 4), F(.35, 8.5), F(.6, 7.4)], 8), .5, '#ffffff', alpha=.35, mat='plate', line=False)   # ridge shine
        p.limb(F(0, -4.5), F(.02, 3.6), 2.2, 2.2, STEEL_D, **arm_kw())                                         # gorget
        if kit.get('tabard'):
            p.poly([F(.08, -6), F(.08, 6), F(.95, 5.2), F(1.35, 6.8), F(1.4, -8), F(.95, -8)], kit['tabard'], mat='cloth', tex='cloth', vol=5, rim=.3)
            p.path([F(.08, -6), F(.08, 6)], .8, kit.get('trim') or GOLD, mat='gold')
        # faulds: overlapping bands under the waist
        for i in range(3):
            a = .96 + i * .1
            p.poly([F(a, -8.6), F(a, 6.6 - i * .3), F(a + .13, 7 - i * .3), F(a + .13, -9.2)], STEEL if i % 2 == 0 else STEEL_D, **arm_kw(.5))
        p.path(bez([F(.92, -8.5), F(.95, -1), F(.92, 6.5)], 8), 2.2, LEATHER, mat='leather', rim=.2)          # belt
        p.ellipse(*F(.93, 6.3), 1.3, 1.1, GOLD, mat='gold', vol=.8, spec=.7, line=False)
    elif body == 'mail':
        p.poly(shell, MAIL, mat='mail', tex='mail', tscale=.8, vol=7, amb=.4)
        p.poly([F(.12, -7), F(.12, 7.6), F(1.45, 7.5), F(1.5, -9)], kit['tabard'], mat='cloth', tex='cloth', vol=5, rim=.3)
        p.path(bez([F(.92, -8.5), F(.95, -1), F(.92, 7)], 8), 2, LEATHER, mat='leather')
    else:
        t = kit['tunic']
        hem = 1.9 if kit.get('robe') else 1.45
        p.poly(shell + [F(hem, -10), F(hem, 9)], t, mat='cloth', tex='cloth', vol=7, amb=.42, rim=.3)
        p.path(bez([F(.9, -8.5), F(.93, -1), F(.9, 7)], 8), 1.6, LEATHER_D, mat='leather')
    return F


def leg_side(p, kit, hip, kn, an, toe, back=False):
    body = kit['body']
    dark = back
    if body == 'plate':
        c = STEEL_D if dark else STEEL
        p.limb(hip, kn, 5, 3.9, c, **arm_kw())                                   # cuisse
        p.limb(kn, an, 3.8, 2.8, c, **arm_kw())                                  # greave
        k2 = lerp(hip, kn, .45)
        p.poly([lerp(hip, kn, .05), (k2[0] + 5.6, k2[1]), (k2[0] + 4.6, k2[1] + 5), (k2[0] - 4.8, k2[1] + 4), (hip[0] - 5.4, hip[1] + 1)], c, **arm_kw())   # tasset
        p.ellipse(kn[0] + 1.6, kn[1], 3.8, 3.4, c, **arm_kw(.8))                 # poleyn
        p.poly([(kn[0] - 1.5, kn[1] - 3), (kn[0] - 5, kn[1] - 1), (kn[0] - 1.5, kn[1] + 2.5)], STEEL_D, **arm_kw())   # side wing
        p.poly([(an[0] - 3, an[1] - 1.5), (an[0] + 2, an[1] - 1.8), (toe[0] - 1, toe[1] - 3.2), (toe[0] + 1.5, toe[1] - .4),
                (toe[0] + 1, toe[1]), (an[0] - 3.4, toe[1])], c, **arm_kw())       # sabaton
        for i in range(3):
            q = lerp((an[0] + 2, an[1] - 1.8), (toe[0] - 1, toe[1] - 3.2), .3 + i * .22)
            p.path([q, (q[0] + .8, q[1] + 3)], .4, '#000000', alpha=.4, mat='plate', line=False)
    else:
        legs = kit.get('legs', '#5a4a36')
        if body == 'mail':
            legs = MAIL
        p.limb(hip, kn, 4.4, 3.3, legs, mat='mail' if body == 'mail' else 'cloth', tex='mail' if body == 'mail' else 'cloth', tscale=.8, vol=2.5, amb=.4 if not dark else .3)
        p.limb(kn, an, 3.3, 2.5, LEATHER if body != 'cloth' else legs, mat='leather', vol=2.2, amb=.4 if not dark else .3)
        p.poly([(an[0] - 3, an[1] - 1.5), (an[0] + 2, an[1] - 2), (toe[0] + 1, toe[1] - 1.6), (toe[0] + 1, toe[1]), (an[0] - 3.2, toe[1])],
               LEATHER_D, mat='leather', vol=1.5)


def arm_side(p, kit, sh, el, ha, back=False, grip=False):
    body = kit['body']
    if body == 'plate':
        c = STEEL_D if back else STEEL
        p.limb(sh, el, 3.4, 3.0, MAIL, mat='mail', tex='mail', tscale=.8, vol=2.4)
        p.limb(lerp(sh, el, .25), el, 3.3, 3.0, c, **arm_kw())                    # rerebrace
        p.limb(el, ha, 3.1, 2.5, c, **arm_kw())                                  # vambrace
        p.ellipse(el[0], el[1], 3.2, 3.2, c, **arm_kw(.8))                       # couter
        p.poly([(el[0] - 1, el[1] - 3), (el[0] - 4.6, el[1]), (el[0] - 1, el[1] + 3)], STEEL_D, **arm_kw())
        p.ellipse(ha[0], ha[1], 2.9 if grip else 2.6, 2.6, STEEL_D, **arm_kw(.7))  # gauntlet
    else:
        sleeve = MAIL if body == 'mail' else kit['tunic']
        p.limb(sh, el, 3.2, 2.8, sleeve, mat='mail' if body == 'mail' else 'cloth', tex='mail' if body == 'mail' else 'cloth', tscale=.8, vol=2.4, amb=.3 if back else .42)
        p.limb(el, ha, 2.8, 2.2, sleeve, mat='mail' if body == 'mail' else 'cloth', tex='cloth', vol=2.2, amb=.3 if back else .42)
        p.ellipse(ha[0], ha[1], 2.1, 2.1, LEATHER if body == 'mail' else kit.get('skin', SKIN), mat='skin', vol=1.2)


def pauldron_side(p, kit, sh):
    if kit['body'] != 'plate':
        return
    for i, (dy, r) in enumerate([(0, 7.8), (2.8, 7), (5.4, 6), (7.6, 4.8)]):
        p.ellipse(sh[0] - .5 + i * .5, sh[1] - 2 + dy, r, r * .6, STEEL if i % 2 == 0 else STEEL_D, rot=-10, **arm_kw(.8))
    for k in range(3):
        p.ellipse(sh[0] - 4 + k * 3.5, sh[1] - 1.5 + k * .3, .6, .6, GOLD, mat='gold', vol=.4, line=False)   # rivets


def sword_side(p, top, tip, angle_pt=None):
    """Longsword from pommel `top` to point `tip`."""
    (x0, y0), (x1, y1) = top, tip
    u = norm(x1 - x0, y1 - y0); v = (-u[1], u[0])
    F = frame(top, u, v)
    L = math.hypot(x1 - x0, y1 - y0)
    p.ellipse(*F(1.2, 0), 1.7, 1.7, GOLD, mat='gold', vol=1, spec=.8)                    # pommel
    p.limb(F(2.4, 0), F(9.2, 0), .9, .9, LEATHER, mat='leather', vol=1, tex='wood', tscale=.5)   # grip
    p.poly([F(9.2, -6), F(8.8, -5.6), F(9.4, 0), F(8.8, 5.6), F(9.2, 6), F(10.6, 5.4), F(10.2, 0), F(10.6, -5.4)], GOLD, mat='gold', vol=1, spec=.7)  # crossguard
    p.poly([F(10.4, -1.1), F(10.4, 1.1), F(L - 4, .9), F(L, 0), F(L - 4, -.9)], '#d6dce6', mat='blade', vol=1.2, spec=1, rim=.2)
    p.path([F(11, 0), F(L * .7, 0)], .45, '#5a6270', mat='blade', line=False)              # fuller


def scabbard_side(p, belt, angle=60, length=44, empty=True):
    a = math.radians(angle)
    end = (belt[0] - math.cos(a) * length, belt[1] + math.sin(a) * length)
    p.limb(belt, end, 1.6, 1.2, LEATHER_D, mat='leather', vol=1.2)
    p.limb(lerp(belt, end, .93), end, 1.5, 1.2, GOLD, mat='gold', vol=1, spec=.6)
    if not empty:
        sword_side(p, (belt[0] + math.cos(a) * 11, belt[1] - math.sin(a) * 11), belt)


def person_side(rows, J, kit_name='commander', age='young', sword='planted', sweep=40, seed=3, w=100, h=104, ox=0, pic=None, beard=True, seat=None):
    kit = KITS[kit_name]
    p = pic or Pic(w, h, rows, seed)
    seated = J is SIT or J is REST
    if seat:
        log_seat(p, *seat)
    J = {k: (tuple((a + ox, b) for a, b in v) if k == 'spear' else (v[0] + ox, v[1])) for k, v in J.items()}
    cape_side(p, kit, J['sh'], J['hip'], J['ground'][1], sweep, seed)
    arm_side(p, kit, J['sh2'], J['el2'], J['ha2'], back=True, grip=sword == 'planted')
    leg_side(p, kit, J['hip2'], J['kn2'], J['an2'], J['toe2'], back=True)
    if sword in ('sheathed', 'planted') and kit['body'] in ('plate', 'mail'):
        scabbard_side(p, (J['hip'][0] - 3, J['hip'][1] - 6), empty=sword == 'planted')
    if kit['body'] != 'cloth' or not kit.get('robe'):
        leg_side(p, kit, J['hip'], J['kn'], J['an'], J['toe'])
    torso_side(p, kit, J['neck'], J['hip'])
    if kit['body'] == 'cloth' and kit.get('robe'):
        leg_side(p, kit, J['kn'], J['kn'], J['an'], J['toe'])
    if sword == 'planted':
        sword_side(p, J['pommel'], J['ground'])
    if 'spear' in J:
        p.path([J['spear'][0], J['spear'][1]], 1, '#6a4a2a', mat='wood')
        tip = J['spear'][0]
        p.poly([(tip[0] - 1.2, tip[1] + 1), (tip[0], tip[1] - 6), (tip[0] + 1.2, tip[1] + 1)], STEEL, mat='blade', spec=.9)
    arm_side(p, kit, J['sh'], J['el'], J['ha'], grip=sword == 'planted')
    pauldron_side(p, kit, J['sh'])
    if kit_name == 'commander' and seated:
        portrait(p, J['head'], age)
    else:
        head_side(p, J['head'], age, beard=beard, helm=kit.get('helm'), hood=kit.get('hood'), hat=kit.get('hat'), skin=kit.get('skin', SKIN))
    return p


# ---------------- poses (side view) ----------------
STAND = dict(head=(53, 10), neck=(51, 19), sh=(48, 23), sh2=(50, 22), hip=(50, 52), hip2=(47, 52),
             el=(54, 37), ha=(66, 41), el2=(57, 35), ha2=(65, 40),
             kn=(53, 74), an=(52, 94), toe=(62, 99), kn2=(47, 74), an2=(45, 94), toe2=(55, 99),
             pommel=(66, 37), ground=(66, 100))


def walk(phase):
    """Side-view walk: phase 0..1 (0 and .5 are the wide strides)."""
    s = math.cos(phase * 2 * math.pi)
    hip = (50, 52)
    J = dict(sh=(49, 23), sh2=(51, 22), hip=hip, hip2=(48, 52))
    low = 0
    for side, k in ((1, ''), (-1, '2')):
        sw = s * side
        tt = math.radians(24 * sw)
        ts = math.radians(24 * sw * .5 if sw > 0 else 24 * sw - 30 * (-sw))
        kn = (hip[0] + 22 * math.sin(tt), hip[1] + 22 * math.cos(tt))
        an = (kn[0] + 21 * math.sin(ts), kn[1] + 21 * math.cos(ts))
        J['kn' + k], J['an' + k], J['toe' + k] = kn, an, (an[0] + 9, an[1] + 5 - max(0, -sw) * 3)
        low = max(low, an[1] + 5)
        J['el' + k] = (49 - sw * 5, 37)
        J['ha' + k] = (51 - sw * 11, 48)
    dy = 100 - low
    J = {k: (x, y + dy) for k, (x, y) in J.items()}
    J['neck'] = (52, 19 + dy); J['head'] = (54.5, 10 + dy)
    J['ground'] = (60, 100)
    return J


SIT = dict(head=(56, 31.5), neck=(53, 39), sh=(50, 43), sh2=(53, 42), hip=(47, 70), hip2=(45, 70),
           el=(58, 59), ha=(69, 65), el2=(62, 56), ha2=(72, 63),
           kn=(69, 70), an=(62, 95), toe=(72, 100), kn2=(68, 67), an2=(74, 92), toe2=(84, 97),
           pommel=(0, 0), ground=(60, 100))


# Sitting on the ground with his back to a tree trunk: one leg stretched out, the other knee up, an arm resting on it
REST = dict(head=(34, 49), neck=(33, 58), sh=(31, 62), sh2=(33, 61), hip=(38, 93), hip2=(36, 93),
            el=(40, 78), ha=(55, 76), el2=(39, 80), ha2=(46, 95),
            kn=(58, 92), an=(80, 94), toe=(86, 88), kn2=(56, 72), an2=(64, 93), toe2=(73, 99),
            pommel=(0, 0), ground=(60, 100))


def log_seat(p, x0, x1, y):
    p.limb((x0, y), (x1, y), 6, 6, '#6a4626', mat='wood', tex='wood', tscale=.8, vol=5, rim=.35)
    p.ellipse(x1, y, 3.2, 6, '#a07a4a', mat='wood', vol=2, rim=.4)
    for r in (2.2, 1):
        p.ellipse(x1, y, r * .55, r, '#6a4626', mat='wood', vol=.5, alpha=.6, line=False)


# ---------------- back view (walking away) and front view (walking back) ----------------

def person_back(rows, kit_name='commander', age='young', phase=0.0, seed=4):
    kit = KITS[kit_name]
    p = Pic(60, 104, rows, seed)
    cx = 30
    s = math.sin(phase * 2 * math.pi)
    # legs under the cape
    for side in (-1, 1):
        lift = max(0, s * side) * 4
        x = cx + side * 5
        p.limb((x, 56), (x + side * .5, 76 - lift), 4.6, 3.8, STEEL_D, **arm_kw())
        p.limb((x + side * .5, 77 - lift), (x + side, 95 - lift), 3.6, 2.8, STEEL_D, **arm_kw())
        p.poly([(x + side - 3.5, 94 - lift), (x + side + 3.5, 94 - lift), (x + side + 3, 100 - lift), (x + side - 3, 100 - lift)], STEEL_D, **arm_kw())
    # arms at the sides
    for side in (-1, 1):
        swing = -s * side * 2
        p.limb((cx + side * 11, 25), (cx + side * 12.5, 40 + swing), 3.4, 3, STEEL, **arm_kw())
        p.limb((cx + side * 12.5, 40 + swing), (cx + side * 12, 52 + swing * 1.5), 3, 2.6, STEEL, **arm_kw())
        p.ellipse(cx + side * 12, 53 + swing * 1.5, 2.6, 2.6, STEEL_D, **arm_kw())
    # head (back): hair, ears
    p.limb((cx, 12), (cx, 20), 3.6, 4.2, SKIN, mat='skin', vol=2)
    p.ellipse(cx - 6.4, 10.5, 1.3, 2.1, '#b47c5a', mat='skin', vol=1)
    p.ellipse(cx + 6.4, 10.5, 1.3, 2.1, '#b47c5a', mat='skin', vol=1)
    p.poly(ellipse_pts(cx, 8.5, 6.6, 8, n=30, a0=180, a1=360) + [(cx + 6.4, 12), (cx + 4.5, 16.5), (cx, 17.5), (cx - 4.5, 16.5), (cx - 6.4, 12)],
           HAIR[age], mat='hair', tex='fur', tscale=.6, vol=3)
    # pauldrons
    for side in (-1, 1):
        for i, (dy, r) in enumerate([(0, 6.8), (2.6, 6), (5, 5)]):
            p.ellipse(cx + side * (10 + i * .3), 23 + dy, r, r * .62, STEEL if i % 2 == 0 else STEEL_D, rot=side * 12, **arm_kw(.8))
    # cape: covers the back, sways with the step and the wind
    sway = s * 2
    top = bez([(cx - 12, 22), (cx, 19), (cx + 12, 22)], 8)
    right = bez([(cx + 12, 22), (cx + 16, 50), (cx + 18 + sway, 86)], 12)
    hem = ragged(bez([(cx + 18 + sway, 86), (cx + 6, 90), (cx - 6, 88), (cx - 18 + sway, 85)], 16), 2.2, seed, 2.2)
    left = bez([(cx - 18 + sway, 85), (cx - 16, 50), (cx - 12, 22)], 12)
    p.poly(top + right + hem + left, kit['cape'], mat='cloth', tex='cloth', tscale=2.4, vol=9, amb=.5, rim=.25)
    for i, fx in enumerate((-10, -4, 3, 9)):
        p.path(bez([(cx + fx * .6, 24), (cx + fx * 1.1 + sway * .5, 55), (cx + fx * 1.35 + sway, 86)], 10), 1.4, kit['cape_in'], alpha=.6, mat='cloth', line=False)
    for hx, hy, r in ((-8, 80, 1.6), (6, 84, 1.1), (11, 72, 1.0)):
        p.ellipse(cx + hx + sway, hy, r * 1.2, r, kit['cape_in'], mat='cloth', vol=.5, line=False)
    p.path(top, 1.2, kit['trim'], mat='gold', spec=.5)
    ex, ey = cx, 46
    p.ellipse(ex, ey, 4, 4, kit['trim'], mat='gold', vol=1.5, alpha=.75)
    for k in range(8):
        a = k * math.pi / 4
        p.poly([(ex + 4.4 * math.cos(a - .3), ey + 4.4 * math.sin(a - .3)), (ex + 8 * math.cos(a), ey + 8 * math.sin(a)),
                (ex + 4.4 * math.cos(a + .3), ey + 4.4 * math.sin(a + .3))], kit['trim'], mat='gold', vol=.8, alpha=.7, line=False)
    return p


def person_front(rows, kit_name='commander', age='young', phase=0.0, seed=5):
    kit = KITS[kit_name]
    p = Pic(64, 104, rows, seed)
    cx = 32
    s = math.sin(phase * 2 * math.pi)
    hair = HAIR[age]
    # cape behind, showing at the sides
    p.poly([(cx - 12, 22), (cx - 19 + s, 88), (cx - 10, 84), (cx + 10, 84), (cx + 19 + s, 88), (cx + 12, 22)], kit['cape_in'], mat='cloth', tex='cloth', vol=8, amb=.45)
    p.poly(ragged([(cx - 19 + s, 88), (cx - 14, 91), (cx - 10, 86)], 1.5, seed, 2) + ragged([(cx + 10, 86), (cx + 14, 91), (cx + 19 + s, 88)], 1.5, seed + 1, 2), kit['cape'], mat='cloth', vol=3)
    # legs
    for side in (-1, 1):
        lift = max(0, s * side) * 3
        x = cx + side * 5
        p.limb((x, 54), (x, 74 - lift), 5, 4, STEEL, **arm_kw())
        p.ellipse(x, 74 - lift, 3.8, 3.2, STEEL, **arm_kw(.9))
        p.limb((x, 76 - lift), (x, 94 - lift), 3.8, 3, STEEL, **arm_kw())
        p.poly([(x - 3.6, 93 - lift), (x + 3.6, 93 - lift), (x + 4.2, 100 - lift), (x - 4.2, 100 - lift)], STEEL_D, **arm_kw())
    # torso: breastplate, faulds, tassets
    p.limb((cx, 17), (cx, 21), 4, 4, MAIL, mat='mail', tex='mail', tscale=.8)
    shell = bez([(cx - 11, 22), (cx - 12, 34), (cx - 9, 48)], 8) + bez([(cx - 9, 48), (cx, 50), (cx + 9, 48)], 6) + bez([(cx + 9, 48), (cx + 12, 34), (cx + 11, 22)], 8) + bez([(cx + 11, 22), (cx, 19.5), (cx - 11, 22)], 6)
    p.poly(shell, STEEL, mat='plate', vol=8, spec=.8, amb=.36)
    p.path([(cx, 21), (cx, 47)], .6, '#ffffff', alpha=.4, mat='plate', line=False)              # ridge
    p.path(bez([(cx - 10.5, 23), (cx, 20.5), (cx + 10.5, 23)], 6), .8, GOLD, mat='gold')
    for i in range(3):
        y = 47 + i * 2.6
        p.poly([(cx - 10 - i * .5, y), (cx + 10 + i * .5, y), (cx + 10.5 + i * .5, y + 3), (cx - 10.5 - i * .5, y + 3)], STEEL if i % 2 == 0 else STEEL_D, **arm_kw(.5))
    p.path([(cx - 9.5, 46.5), (cx + 9.5, 46.5)], 2.2, LEATHER, mat='leather')
    p.ellipse(cx, 46.6, 1.6, 1.3, GOLD, mat='gold', spec=.7, vol=.8)
    for side in (-1, 1):
        p.poly([(cx + side * 1, 55), (cx + side * 10.5, 55), (cx + side * 10, 63), (cx + side * 1.5, 62)], STEEL_D, **arm_kw())
    # scabbard on his left hip (viewer's right)
    p.limb((cx + 10, 47), (cx + 15, 86), 1.5, 1.2, LEATHER_D, mat='leather')
    p.limb((cx + 10, 47), (cx + 8.6, 38), 1, 1, LEATHER, mat='leather')
    p.line((cx + 5.6, 37.5), (cx + 11.6, 38.5), 1.4, GOLD, mat='gold')
    # arms
    for side in (-1, 1):
        swing = s * side * 3
        p.limb((cx + side * 12, 25), (cx + side * 13.5, 39), 3.4, 3, STEEL, **arm_kw())
        p.ellipse(cx + side * 13.5, 39, 3, 3, STEEL, **arm_kw(.9))
        p.limb((cx + side * 13.5, 39), (cx + side * 13 + swing * .3, 51 + swing), 3, 2.6, STEEL, **arm_kw())
        p.ellipse(cx + side * 13 + swing * .3, 52 + swing, 2.6, 2.6, STEEL_D, **arm_kw())
        for i, (dy, r) in enumerate([(0, 6.8), (2.6, 6), (5, 5)]):
            p.ellipse(cx + side * (10.5 + i * .3), 23 + dy, r, r * .62, STEEL if i % 2 == 0 else STEEL_D, rot=side * 12, **arm_kw(.8))
    # head, face on
    p.limb((cx, 12), (cx, 19), 3.6, 4, SKIN, mat='skin', vol=2)
    p.ellipse(cx, 9, 6.2, 7.6, SKIN, mat='skin', vol=3.5)
    p.ellipse(cx - 6.3, 9.5, 1.2, 2, '#b47c5a', mat='skin', vol=1)
    p.ellipse(cx + 6.3, 9.5, 1.2, 2, '#b47c5a', mat='skin', vol=1)
    for side in (-1, 1):
        p.ellipse(cx + side * 2.6, 8.2, 1.2, .7, '#2a1810', mat='hair', vol=.3, line=False)
        p.poly([(cx + side * 1, 6.3), (cx + side * 4.4, 6), (cx + side * 4.4, 6.8), (cx + side * 1, 7)], hair, mat='hair', vol=.3, line=False)
    p.poly([(cx - .9, 8.5), (cx + .9, 8.5), (cx + 1.4, 12), (cx - 1.4, 12)], '#c08a66', mat='skin', vol=.8, line=False)   # nose
    p.poly(bez([(cx - 6.4, 7), (cx - 6.6, -1), (cx, -1.6)], 8) + bez([(cx, -1.6), (cx + 6.6, -1), (cx + 6.4, 7)], 8) + [(cx + 5, 3), (cx, 2.2), (cx - 5, 3)],
           hair, mat='hair', tex='fur', tscale=.6, vol=2.5)
    bl = {'young': 2.6, 'grey': 4.2, 'old': 6.2, 'blond': 0, 'black': 3, 'red': 3}[age]
    if bl:
        p.poly([(cx - 6, 10), (cx - 4.6, 15 + bl * .6), (cx, 16.5 + bl), (cx + 4.6, 15 + bl * .6), (cx + 6, 10), (cx + 3.5, 13), (cx + 2, 12.6), (cx - 2, 12.6), (cx - 3.5, 13)],
               hair, mat='hair', tex='fur', tscale=.5, vol=2)
        p.path([(cx - 1.8, 14.2), (cx + 1.8, 14.2)], .5, '#7a3a2e', mat='skin', line=False)
    return p


def lookout(rows, age='young'):
    """Watch on the ridge. The wool mantle below the collar is drawn by the wind simulation."""
    p = Pic(44, 102, rows, 19)
    iron, steel, dark = '#4c6077', '#96a6b9', '#26364b'
    brass, hide = '#bd9267', '#694935'
    edge = '#cee1e9'
    # Greaves, gaiters and articulated sabatons. Weight on his right foot.
    for side in (-1, 1):
        x = 22 + side*6
        a = x + 1.7*side
        s = -1.8 if side > 0 else 0
        p.limb((x, 50), (x, 73+s), 5, 4, dark, mat='mail', vol=3, tex='mail')
        p.limb((x, 72+s), (a, 95+s), 3.8, 2.6, iron, **arm_kw(.23))
        p.line((x-2, 76+s), (a-1.8, 92+s), .65, steel, mat='plate')
        p.ellipse(x, 73+s, 4, 3.7, steel, **arm_kw(.4))
        p.ellipse(x+side*3, 73+s, 1.2, 3, iron, **arm_kw(.5))
        for y in (76, 79, 88, 93):
            t = (y-72)/22
            q = x+(a-x)*t
            p.line((q-3.4+t, y+s), (q+3.4-t, y+s-.45), 1.3, hide, mat='leather')
            p.ellipse(q+side*(3-t), y+s, .65, .6, brass, mat='gold')
        p.poly([(a-3,93+s),(a+3,93+s),(a+6+side,97+s),(a+6+side,99+s),
                (a-4,100+s),(a-4,96+s)],dark,vol=1.2)
        p.line((a-3.6,99+s), (a+5+side,98+s), .65, hide)
        p.line((a-2.6,95+s), (a+3,95+s), .7, steel, mat='plate')
    p.poly(ragged([(10,44),(34,43),(36,68),(31,66),(24,69),(15,66),(8,70),(10,46)],.65,7,1),
           dark, tex='mail', mat='mail')
    p.poly([(9,22),(34,20),(31,48),(13,48)],iron,**arm_kw())
    for i in range(4):
        y=47+i*2.8
        p.poly([(11-i*.5,y),(33+i*.5,y-1),(34+i*.5,y+2),(10-i*.5,y+3)],iron,**arm_kw(.22))
        p.line((13,y+3),(34,y+1.9),.45,steel,mat='plate')
    p.line((12,48),(33,46),3,hide,mat='leather')
    p.ellipse(31,46,1.4,1.3,brass,mat='gold')
    for side in (-1,1):
        x = 22+side*12
        a = x+side*2
        p.limb((x,21),(a,40),3.4,2.9,dark,mat='mail',tex='mail',tscale=.8)
        p.limb((a,39),(a+.4,51),3.15,2,iron,**arm_kw(.35))
        p.line((a-2,42),(a-1.5,49),.5,steel)
        p.ellipse(a,39,3.8,3.1,iron,**arm_kw(.4))
        p.line((a-2.6,49),(a+3,48),1.2,hide)
        p.ellipse(a+.3,53,2.8,3.5,dark,**arm_kw(.25))
        for i in range(4):
            p.line((a-1.8+i*1.25,53),(a-1.6+i*1.25,56-i*.3),.9,iron)
        # Each lamella overlaps the one below, with a rolled pale lip.
        for i in reversed(range(4)):
            y = 23+2.55*i
            q = x+.52*i*side
            w = 5.75-.5*i
            pts = bez([(q-w,y),(q-w+.8,y-9+i*2),(q+w-2,y-9+i*2),(q+w,y)],15)
            rim = bez([(q+w,y),(q,y-2),(q-w,y+.6)],9)
            p.poly(pts+rim,iron if i else steel,vol=3.2,mat='plate',spec=.4,amb=.32)
            p.path(rim,.55,edge,mat='plate')
            for k in (-1,1):
                p.ellipse(q+k*(w-1.5),y-1.3,.45,.45,brass,mat='gold')
    # Offset the scarf so that the cheek and lips stay above its top fold.
    portrait(p, (24, 8.25), age, turned=True)
    for y in [16.3,18.2,20]:
        p.path(bez([(14,y-1.9),(20,y+3),(28,y-.55)],10),2.4,'#5c302c',mat='cloth',vol=1)
        p.path(bez([(14,y-2.4),(20,y+2),(28,y-1.1)],10),.45,'#bf7963',mat='cloth')
    return p
