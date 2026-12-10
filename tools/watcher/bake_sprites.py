"""Bake every moving thing in The Watcher into art/watcher/sprites.json.

    python tools/watcher/bake_sprites.py [only-this-name ...]

Each sprite is drawn once as shapes and rendered at several sizes, so the wallpaper can pick the
size that matches how far away it is (u = how tall a standing person is there, in rows).
Output: { name: [ { u, frames: [ {w, h, ax, ay, rows, keys, pal, emit} ] }, ... ] }   (emit: rows with 'x' on glowing cells)
ax/ay is the anchor cell (bottom centre of the drawing): frames of one animation line up on it.
"""
import json, sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
OUT = HERE.parent.parent / 'art' / 'watcher' / 'sprites.json'

PH = (0, .25, .5, .75)                     # walk cycle phases
ROAD = (3, 4, 5, 6, 7, 8, 10)              # person heights along the roads, far to near
HILL = (22, 27, 32, 38, 44)                # the knight on his hill, from the tree to the fire
AGES = ('young', 'grey', 'old', 'blond')   # the knight's looks over the years; blond is his successor


def specs():
    """(name, sizes, height of a 100-unit person in canvas units per row, frames as (function, args, kwargs))."""
    S = []
    def add(name, sizes, k, frames):
        S.append((name, sizes, k, frames))
    # the knight and his camp
    for a in AGES:
        beard = a != 'blond'
        add(f'knight-walk-{a}', HILL, 1.04, [('figure.person_side', (('walk', ph),), dict(age=a, sword='sheathed', sweep=30, beard=beard)) for ph in PH])
        add(f'knight-stand-{a}', (44,), 1.04, [('figure.person_side', ('STAND',), dict(age=a, beard=beard))])
        add(f'knight-sit-{a}', (44,), 1.04, [('figure.person_side', ('SIT',), dict(age=a, sword='sheathed', sweep=12, seat=(14, 62, 82), beard=beard))])
        add(f'knight-ride-{a}', (22,), 1.66, [('camp.riding', ('chestnut', a), dict(pose='walk', phase=ph)) for ph in PH])
    add('warhorse', (22,), 1.26, [('horse.horse', ('stand',), dict(coat='chestnut')), ('horse.horse', ('graze',), dict(coat='chestnut'))])
    add('campfire', (44,), .27, [('camp.campfire', (f,), {}) for f in range(6)] + [('camp.embers', (), {})])
    add('helmet', (44,), .09, [('camp.helmet', (), {})])
    # road traffic
    for kit, extra, age in (('peasant', None, 'young'), ('pilgrim', 'staff', 'grey'), ('hunter', 'bow', 'young'),
                            ('merchant', None, 'black'), ('guard', 'torch', 'black'), ('messenger', None, 'red')):
        add(f'walker-{kit}', ROAD, 1.08, [('travellers.people', (kit,), dict(pose=('walk', ph), extra=extra, age=age)) for ph in PH])
    for name, coat, age, kit, tack, banner in (('squire', 'dun', 'blond', 'squire', 'plain', None), ('knight', 'grey', 'black', 'knight', 'war', None),
                                               ('knight-green', 'chestnut', 'red', 'knight-green', 'war', None), ('knight-purple', 'white', 'young', 'knight-purple', 'war', None),
                                               ('commander', 'black', 'grey', 'commander', 'war', None), ('banner', 'bay', 'young', 'knight', 'war', '#b4262a')):
        add(f'rider-{name}', ROAD, 1.66, [('camp.riding', (coat, age), dict(kit=kit, tack=tack, banner=banner, pose='walk', phase=ph)) for ph in PH])
    add('rider-messenger', ROAD, 1.66, [('camp.riding', ('chestnut', 'young'), dict(kit='messenger', tack='plain', pose='gallop', phase=ph)) for ph in (0, .5)])
    for i, (cover, load, coat) in enumerate((('#d8ccaa', None, 'dun'), ('#9a3a2a', None, 'bay'), (None, 'barrels', 'grey'))):
        add(f'wagon-{i}', ROAD, 1.9, [('travellers.wagon_team', (), dict(cover=cover, load=load, coat=coat, phase=ph, seed=2 + i)) for ph in (.25, .75)])
    add('caravan', ROAD, 1.9, [('travellers.caravan', (), dict(phase=ph)) for ph in (.25, .75)])
    add('mule', ROAD, 1.3, [('travellers.mule', (), dict(phase=ph)) for ph in (.25, .75)])
    add('patrol', ROAD, 1.12, [('travellers.patrol', (), {})])
    add('goblins', ROAD, .62, [('travellers.goblins', (), dict(n=3, seed=s)) for s in (9, 10)])
    add('fight', ROAD, 1.08, [('travellers.fight', (), {})])
    add('trader-camp', ROAD, .9, [('travellers.trader_camp', (), {})])
    add('windmill', (24,), 1.0, [('buildings.windmill_post', (), dict(ang=a)) for a in range(0, 90, 15)])
    # sky
    for c in ('red', 'green', 'black', 'gold'):
        add(f'dragon-{c}', (10, 15, 22), 1.0, [('dragon.dragon', (f,), dict(colour=c)) for f in ('up', 'mid', 'down', 'mid')] +
            [('dragon.dragon', ('mid',), dict(colour=c, fire=True))])
    add('wyvern', (8, 12, 16), 1.0, [('dragon.dragon', (f,), dict(wyvern=True)) for f in ('up', 'mid', 'down', 'mid')])
    from travellers import FIREWORK_COLOURS
    for c in FIREWORK_COLOURS:
        add(f'fw-{c}', (10, 14), 1.0, [('travellers.firework', (c, 'peony', st), dict(seed=17 + len(c))) for st in (1, 2)])
    for kind, c in (('ring', 'blue'), ('willow', 'gold'), ('crackle', 'white'), ('multi', 'red')):
        add(f'fw-{kind}', (10, 14), 1.0, [('travellers.firework', (c, kind, st), {}) for st in (1, 2)])
    return S


def render(job):
    name, u, k, fi, (fn, args, kw) = job
    import importlib, figure
    mod, f = fn.split('.')
    func = getattr(importlib.import_module(mod), f)
    # poses travel as names so the jobs can be pickled
    args = tuple(getattr(figure, a) if isinstance(a, str) and a in ('STAND', 'SIT') else
                 figure.walk(a[1]) if isinstance(a, tuple) and a[0] == 'walk' else a for a in args)
    kw = {a: figure.walk(v[1]) if isinstance(v, tuple) and v and v[0] == 'walk' else v for a, v in kw.items()}
    pic = func(max(2, round(u * k)), *args, **kw)
    spr = pic.ascii()
    # emit: which cells give off light (fire, torches, lit windows, fireworks): they glow and ignore the dark
    emit = [r.replace('1', 'x') if not name.startswith('fw-') else ''.join('x' if c != ' ' else ' ' for c in row) for r, row in zip(spr.lit, spr.rows)]
    return name, u, fi, dict(w=max(map(len, spr.rows)), h=len(spr.rows), ax=round(pic.cols / 2 - spr.left), ay=pic.rows - 1 - spr.top,
                             rows=spr.rows, keys=spr.keys, pal=spr.pal, emit=emit)


def main(only):
    jobs = [(name, u, k, fi, fr) for name, sizes, k, frames in specs() if not only or name in only
            for u in sizes for fi, fr in enumerate(frames)]
    print(len(jobs), 'frames to draw')
    done = json.loads(OUT.read_text(encoding='utf-8')) if only and OUT.exists() else {}
    for name in only: done.pop(name, None)
    with Pool() as pool:
        for i, (name, u, fi, frame) in enumerate(pool.imap_unordered(render, jobs, chunksize=2)):
            var = next((v for v in done.setdefault(name, []) if v['u'] == u), None)
            if not var:
                var = {'u': u, 'frames': []}; done[name].append(var)
            var['frames'] += [None] * (fi + 1 - len(var['frames']))
            var['frames'][fi] = frame
            if i % 50 == 0: print(i, name, u)
    for v in done.values(): v.sort(key=lambda x: x['u'])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(done, separators=(',', ':')), encoding='utf-8')
    print('sprites.json:', len(done), 'sprites,', OUT.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1:])
