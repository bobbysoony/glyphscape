// Everything that moves in The Watcher: the knight and his camp, flags, smoke, the windmill,
// travellers on the roads, and the rare events (dragons, goblins, festivals and fireworks).
// Most of it is worked out from the time alone (seeded by the day or by a time slot), so it needs no
// saved state. Travellers are the exception: they keep a short list, so the roads never get crowded.
import * as W from './world.js';

const STAGE_DAYS = 30;          // world days per stage of the knight's life (young, grey, old, then a successor)
const KNIGHT_WALK_SEC = 16;     // real seconds for the walk between the fire and the tree
const RIDE_SEC = 14;            // real seconds to ride out of sight
const STEP = { walk: .8, horse: 1.4 };   // ground covered by one full stride cycle, in person-heights: legs move with the ground, no sliding
const CAP = { few: 3, normal: 5, busy: 9 };
const EVENTS = { off: 0, rare: .4, normal: 1, often: 3 };

// What travels the roads: sprite, speed in cells/s (for a person 6 rows tall), how common by day and by night
const TYPES = [
  ['walker-peasant', 2.2, 16, 0], ['walker-pilgrim', 1.8, 6, 1], ['walker-hunter', 2.4, 5, 0], ['walker-merchant', 2, 5, 0],
  ['walker-messenger', 2.8, 3, 0], ['walker-guard', 2.2, 0, 7], ['rider-squire', 3.6, 5, 0], ['rider-knight', 3.6, 5, 1],
  ['rider-knight-green', 3.6, 3, 0], ['rider-knight-purple', 3.6, 3, 0], ['rider-commander', 3.4, 2, 0], ['rider-messenger', 9, 4, 2],
  ['wagon-0', 2, 4, 0], ['wagon-1', 2, 3, 0], ['wagon-2', 2, 3, 0], ['caravan', 1.7, 3, 0], ['mule', 2, 5, 0], ['patrol', 2, 5, 4],
];

export function createActors({ sprites, pick, eng, cols, rows, gi, isSky, put, stamp }) {
  const G = c => gi.get(c);
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  // Positions were tuned on a 544x153 grid; sx/sy scale them to the grid the base was baked at
  const sx = cols / 544, sy = rows / 153;
  const at = (x, y) => [x * sx, y * sy];
  const fire = { x: eng.fire[0], y: eng.fire[1] };
  const FIRE_AT = [fire.x + sx, fire.y + 4 * sy];
  const SIT_AT = at(152, 152), STAND_AT = at(150, 152), HELM_AT = at(172, 151);
  const hillU = y => W.clamp(22 + (y / sy - 116) * (22 / 36), 22, 44) * sy;
  const ground = x => (eng.hill[Math.round(W.clamp(x, 0, eng.hill.length - 1))] ?? eng.tree[1]) + 1;
  // The tree: he sits with his back to the trunk, and his horse is tied to it a little further along
  const extent = f => f.cells.reduce((e, c) => [Math.min(e[0], c.dx), Math.max(e[1], c.dx), Math.min(e[2], c.dy)], [0, 0, 0]);
  const TRUNK = [eng.tree[0] + 6 * sx, eng.tree[1]];
  const restV = name => pick(sprites, name, hillU(TRUNK[1]));
  const restE = extent(restV('knight-rest-young').frames[0]);
  const TREE_AT = [TRUNK[0] - restE[0], ground(TRUNK[0] + 8 * sx)];
  const horseE = extent(pick(sprites, 'warhorse', 22 * sy).frames[0]);
  const HORSE_AT = [TREE_AT[0] + restE[1] + 4 * sx + horseE[1], 0];
  HORSE_AT[1] = TREE_AT[1] + sy;                           // on the same ground as the tree, so it reads as tied to it
  const graph = buildGraph(eng.roads, eng, cols, rows);
  const travellers = [];
  let nextSpawn = 0, sails = 0, lastT = 0, knight = null, settingsRef = null;

  // ---------- the knight's day ----------
  // A list of [world hour, what he's doing] for one day, seeded by the day so it is the same every time.
  function plan(day, rise, set, speed) {
    const walk = Math.min(.4, KNIGHT_WALK_SEC * speed / 3600), ride = Math.min(.3, RIDE_SEC * speed / 3600);
    const r = k => W.hash(day, k);
    const P = [[0, 'sit'], [rise - .3, 'stand']];
    let t = rise + .8 + r(1) * .8;
    P.push([t, 'to-tree'], [t += walk, 'tree']);
    t += .9 + r(2) * 1.6;      // a long sit under the tree, looking out over the valley
    if (r(3) < .4) {          // some days he rides out, and comes back in the afternoon
      P.push([t, 'ride-out'], [t += ride, 'away']);
      t = Math.min(set - 1.2, t + 3 + r(4) * 4);
      P.push([t, 'ride-in'], [t += ride, 'tree'], [t += .2, 'to-fire'], [t += walk, 'stand']);
    } else P.push([t, 'to-fire'], [t += walk, 'stand']);
    for (let h = Math.ceil(t + .5); h < set - .5; h += 1.5) {
      if (r(20 + h) < .22 && h + 2 * walk + 1.4 < set - .5) {   // some afternoons, another rest under the tree
        P.push([h, 'to-tree'], [h += walk, 'tree'], [h += .8 + r(30 + h) * .6, 'to-fire'], [h += walk, 'stand']);
        continue;
      }
      P.push([h, r(10 + h) < .5 ? 'sit' : 'stand']);
    }
    P.push([set - .4, 'sit']);
    return { P, walk, ride };
  }
  function knightNow(S) {
    const speed = W.CLOCKS[settingsRef.clock] ?? 1;
    // fixed-time clocks freeze the sun, but he still keeps to the real day
    const wt = W.CLOCKS[settingsRef.clock] ? S.wt : W.worldTime(Date.now(), 'real');
    const cal = W.CLOCKS[settingsRef.clock] ? S.cal : W.calendar(wt);
    const sun = W.sun(cal.hour, cal.doy);
    const { P, walk, ride } = plan(cal.day, sun.rise, sun.set, speed);
    let k = 0;
    while (k + 1 < P.length && P[k + 1][0] <= cal.hour) k++;
    const [start, act] = P[k];
    const p = W.clamp((cal.hour - start) / (act.startsWith('ride') ? ride : walk));
    const stage = Math.floor(cal.day / STAGE_DAYS), gen = Math.floor(stage / 3);
    const age = stage % 3 === 0 ? (gen % 2 ? 'blond' : 'young') : stage % 3 === 1 ? 'grey' : 'old';
    return { act, p, age, atCamp: act !== 'away' && act !== 'ride-out' && act !== 'ride-in' };
  }

  function drawCamp(S) {
    const k = knight;
    const v = name => pick(sprites, `knight-${name}-${k.age}`, 44 * sy);
    // his horse, tied to the tree (unless he's riding it)
    if (!k.act.startsWith('ride') && k.act !== 'away') {
      const hv = pick(sprites, 'warhorse', 22 * sy);
      const f = hv.frames[W.hash(Math.floor(S.T / 50), 3) < .6 ? 1 : 0];
      stamp(f, ...HORSE_AT, { flip: true });
      // the rope: from the bridle (the frontmost cell of the head) to the trunk, sagging a little
      let nose = null;
      for (const c of f.cells) if (c.dy < -f.h * .35 && (!nose || c.dx > nose.dx)) nose = c;
      if (nose) {
        const x0 = HORSE_AT[0] - nose.dx, y0 = HORSE_AT[1] + nose.dy + 1, x1 = TRUNK[0], y1 = TRUNK[1] - hillU(TRUNK[1]) * .78;   // tied to the trunk above his head
        const n = Math.ceil(Math.abs(x0 - x1));
        for (let i = 1; i < n; i++) {
          const t = i / n, sag = Math.sin(t * Math.PI) * 2 * sy;
          const y = W.lerp(y0, y1, t) + sag, dy = (y1 - y0) / n + Math.cos(t * Math.PI) * Math.PI * 2 * sy / n;
          put(W.lerp(x0, x1, t), y, G(dy > .45 ? '\\' : dy < -.45 ? '/' : '='), [196, 158, 104]);
        }
      }
    }
    if (k.act === 'sit') stamp(v('sit').frames[0], ...SIT_AT);
    else if (k.act === 'stand') stamp(v('stand').frames[0], ...STAND_AT);
    else if (k.act === 'tree') stamp(restV(`knight-rest-${k.age}`).frames[0], ...TREE_AT);
    else if (k.act === 'to-tree') walker(STAND_AT, TREE_AT, k.p, true);
    else if (k.act === 'to-fire') walker(TREE_AT, STAND_AT, k.p, false);
    else if (k.act === 'ride-out' || k.act === 'ride-in') {
      const p = k.act === 'ride-out' ? k.p : 1 - k.p, from = HORSE_AT[0], to = -60 * sx;
      const rv = pick(sprites, `knight-ride-${k.age}`, 22 * sy), d = Math.abs(from - to) * p;
      const f = Math.floor(d / (STEP.horse * rv.u) * rv.frames.length) % rv.frames.length;
      stamp(rv.frames[f], W.lerp(from, to, p), HORSE_AT[1], { flip: k.act === 'ride-out' });
    }
    function walker(a, b, p, left) {
      const x = W.lerp(a[0], b[0], p), y = W.lerp(a[1], b[1], p), u = hillU(y);
      const wv = pick(sprites, `knight-walk-${k.age}`, u);
      const d = Math.hypot(b[0] - a[0], (b[1] - a[1]) * 2) * p;    // ground covered so far, so his steps match it
      const f = p > 0 && p < 1 ? Math.floor(d / (STEP.walk * u) * wv.frames.length) % wv.frames.length : 0;
      stamp(wv.frames[f], x, y, { flip: left });
    }
    // the campfire: burning while he's in camp after dark, embers in the morning
    const fv = pick(sprites, 'campfire', 44 * sy);
    if (S.fireOn) stamp(fv.frames[Math.floor(S.T * 6) % 6], ...FIRE_AT, { glowAmt: .9 });
    else if (S.cal.hour < 12 && S.light < .95) stamp(fv.frames[6], ...FIRE_AT, { glowAmt: .4 });
    stamp(pick(sprites, 'helmet', 44 * sy).frames[0], ...HELM_AT);
    // smoke and sparks drift with the wind
    if (S.fireOn) {
      smoke(S, fire.x + sx, fire.y - 6 * sy, 1.6, 14, sy);
      for (let e = 0; e < 6; e++) {
        const born = Math.floor(S.T * 3 - e) / 3, a = S.T - born;
        const x = fire.x + (W.hash(born * 3, 1) - .5) * 8 * sx + S.wind.dir * S.wind.strength * a * 6 * sx, y = fire.y - (5 + a * 7) * sy;
        put(x, y, G(a < .6 ? '*' : '.'), [255, 170, 70].map(c => c * (1 - a / 2)), .6, false);
      }
    }
  }

  // A column of smoke: puffs born at a steady rate, rising and leaning downwind as they age
  function smoke(S, x0, y0, rate, life, k = 1) {
    const { dir, strength } = S.wind;
    const col = [0, 1, 2].map(j => W.lerp([70, 72, 80][j], [190, 190, 192][j], S.light));
    for (let e = 0; e < life * rate; e++) {
      const born = Math.floor(S.T * rate - e) / rate, a = S.T - born;
      if (a > life) continue;
      const lean = (dir * strength * a * a * .25 * k + Math.sin(born * 7 + a) * .6) * sx;
      const x = x0 + lean, y = y0 - a * 1.1 * k;
      const fade = 1 - a / life;
      put(x, y, G(a < life * .25 ? '(' : a < life * .5 ? '~' : a < life * .75 ? '-' : '.'), col.map(c => c * (.35 + .65 * fade)), 0, false);
    }
  }

  // ---------- flags: every one streams downwind ----------
  function drawFlags(S) {
    const { dir, strength } = S.wind;
    for (const [x, y, n, k1, k2] of eng.flags) {
      const c1 = hex(S.festival ? '#e8c04a' : k1), c2 = hex(S.festival ? '#3a5ab0' : k2);
      if (strength < .18) {   // no wind: it hangs down the pole
        for (let i = 0; i < n; i++) put(x + 1, y + i, G('|'), i % 2 ? c2 : c1);
        continue;
      }
      const L = n + Math.round(strength * 2) + (S.festival ? 2 : 0), wave = Math.floor(S.T * (3 + strength * 6));
      for (let i = 0; i < L; i++) {
        const last = i === L - 1;
        put(x + dir * (i + 1), y, G(last ? (dir > 0 ? '>' : '<') : (i + wave) % 2 ? '~' : '='), i < L - 1 ? c1 : c2);
        if (i < L - 1) put(x + dir * (i + 1), y + 1, G((i + wave) % 3 ? '-' : '~'), i ? c1 : c2);
      }
    }
    if (S.festival && S.light < .5) {   // lanterns along the walls
      for (const [x, t] of eng.wall) if (x % 6 === 0) put(x, t + 1, G('*'), [255, 150 + (x % 12) * 6, 60], .7, false);
    }
  }

  // ---------- the windmill turns with the wind; chimneys smoke when it's cold or dinner time ----------
  function drawVillage(S) {
    const mv = pick(sprites, 'windmill', 24 * sy);
    stamp(mv.frames[Math.floor(sails) % mv.frames.length], eng.mill[0] - 14 * sx, eng.mill[1] - 3 * sy);   // beside the end of its lane, off the road
    const h = S.cal.hour;
    if (h > 6 && h < 9 || h > 17 && h < 23 || S.seasonW[3] > .5) {
      eng.chimneys.forEach(([x, y], i) => { if (W.hash(i, S.cal.day) < .6) smoke(S, x, y, .8, 9, .7 * sy); });
    }
  }

  // ---------- village life: villagers pottering along their lanes by day, sheep in the pasture ----------
  const along = (pts, t) => {
    const f = W.clamp(t) * (pts.length - 1), j = Math.min(pts.length - 2, Math.floor(f)), q = f - j;
    return [W.lerp(pts[j][0], pts[j + 1][0], q), W.lerp(pts[j][1], pts[j + 1][1], q)];
  };
  // [road, from, to (fraction along it), who, seconds per round trip]
  const FOLK = [[10, .1, .35, 'walker-peasant', 64], [10, .45, .7, 'walker-merchant', 80], [9, .12, .4, 'walker-peasant', 72],
                [9, .5, .78, 'walker-hunter', 90], [5, .25, .55, 'walker-merchant', 70], [6, .08, .3, 'walker-peasant', 60],
                [3, .02, .02, 'walker-pilgrim', 1], [3, .035, .035, 'walker-peasant', 1], [4, .55, .85, 'walker-guard', 84]];
  function drawFolk(S) {
    if (S.light < .3 || S.wx.rain > .5) return;
    FOLK.forEach(([ri, t0, t1, name, P], k) => {
      const pts = eng.roads[ri];
      if (!pts || pts.length < 2) return;
      // out along the lane, a pause, back again, another pause
      const c = ((S.T / P + W.hash(k, 90)) % 1 + 1) % 1;
      const leg = c < .3 ? c / .3 : c < .5 ? 1 : c < .8 ? 1 - (c - .5) / .3 : 0;
      const moving = (c < .3 || (c >= .5 && c < .8)) && t1 !== t0;
      const [x, y] = along(pts, W.lerp(t0, t1, leg));
      const [xa] = along(pts, t0), [xb] = along(pts, t1);
      const u = eng.personRows[Math.round(W.clamp(y, 0, rows - 1))], v = pick(sprites, name, u);
      const L = Math.hypot(...[0, 1].map(j => along(pts, t1)[j] - along(pts, t0)[j]));
      const f = moving ? Math.floor(leg * L / (STEP.walk * v.u) * v.frames.length) % v.frames.length : 0;
      const goingB = c < .5;
      stamp(v.frames[f], x, y, { flip: t1 === t0 ? k % 2 === 0 : (goingB ? xb < xa : xa < xb) });
    });
  }
  // A small flock grazing behind the hill: each sheep ambles about its own spot, head down most of the time
  const PASTURE = [at(158, 114), at(216, 124)];
  function drawSheep(S) {
    if (S.wx.cover > .5) return;    // in the fold when there's snow on the ground
    const flock = [];
    for (let k = 0; k < 9; k++) {
      const hx = W.lerp(PASTURE[0][0], PASTURE[1][0], W.hash(k, 91)), hy = W.lerp(PASTURE[0][1], PASTURE[1][1], W.hash(k, 92));
      const wx = t => hx + W.noise1(t / 45 + k * 7, 93) * 9 * sx, wy = t => hy + W.noise1(t / 60 + k * 5, 94) * 2 * sy;
      const x = wx(S.T), y = wy(S.T), vx = wx(S.T + 2) - x;
      flock.push({ x, y, left: vx < 0, up: Math.abs(vx) > .35 * sx || W.hash(k, Math.floor(S.T / 7)) < .2 });
    }
    flock.sort((a, b) => a.y - b.y);
    for (const sh of flock) {
      const v = pick(sprites, 'sheep', eng.personRows[Math.round(sh.y)]);
      if (v) stamp(v.frames[sh.up ? 1 : 0], sh.x, sh.y, { flip: sh.left });
    }
  }

  // ---------- travellers ----------
  function spawn(S, T, warm = 0) {
    const night = S.light < .3;
    const festival = S.festival ? 1 : 0;
    const weights = TYPES.map(t => (night ? t[3] : t[2]) * (S.wx.rain > .5 ? .5 : 1));
    let r = Math.random() * weights.reduce((a, b) => a + b, 0), ti = 0;
    while ((r -= weights[ti]) > 0) ti++;
    const [name, speed] = TYPES[ti];
    const route = graph.route(Math.random, festival);
    if (!route) return;
    const tr = { name, speed: speed * (.85 + Math.random() * .3), route, d: warm * route.len, born: T };   // warm: start part-way along
    travellers.push(tr);
    if (name === 'rider-commander') travellers.push({ ...tr, name: 'rider-banner', d: tr.d - 14 * sx });
  }
  function drawTravellers(S, dt) {
    const cap = CAP[settingsRef.traffic] ?? 5;
    const festival = S.festival ? 3 : 0, night = S.light < .3 ? .5 : 1;
    if (S.T >= nextSpawn) {
      if (travellers.length < (cap + festival) * night) spawn(S, S.T);
      nextSpawn = S.T + 8 + Math.random() * 16 / (1 + festival * .3);
    }
    // back to front, so nearer ones cover farther ones
    const placed = [];
    for (let i = travellers.length - 1; i >= 0; i--) {
      const tr = travellers[i];
      const at = tr.route.at(Math.max(0, tr.d));
      if (!at) { travellers.splice(i, 1); continue; }
      const u = eng.personRows[Math.round(W.clamp(at.y, 0, rows - 1))];
      tr.d += dt * tr.speed * u / 6;
      if (tr.d < 0) continue;
      placed.push({ tr, at, u });
    }
    placed.sort((a, b) => a.at.y - b.at.y);
    for (const { tr, at, u } of placed) {
      const v = pick(sprites, tr.name, u);
      if (!v) continue;
      const step = /^(rider|wagon|caravan|mule)/.test(tr.name) ? STEP.horse : STEP.walk;
      const f = Math.floor(tr.d / (step * v.u) * v.frames.length) % v.frames.length;
      stamp(v.frames[f], at.x, at.y, { flip: at.dx < 0 });
    }
  }

  // ---------- rare events ----------
  function drawEvents(S) {
    const rate = EVENTS[settingsRef.events] ?? 1, show = settingsRef.show;   // show=dragon|goblins|fireworks: the preview page forces one
    const T = S.T;
    if (show === 'dragon') return dragon(S, Math.floor(T / 70) + (settingsRef.seed | 0), (T % 70) / 70);
    if (show === 'goblins') return goblins(S, T % 120);
    if (show === 'fireworks') return fireworks(S, 2);
    if (!rate) return;
    // dragons: a slot every 10 minutes, some of which have a dragon in them
    const slot = Math.floor(T / 600), t0 = slot * 600 + W.hash(slot, 1) * 400, age = T - t0;
    if (W.hash(slot, 2) < .08 * rate && age > 0 && age < 70) dragon(S, slot, age / 70);
    // goblins: very rare, a raid down the valley road that the guards beat back
    const gs = Math.floor(T / 1800), g0 = gs * 1800 + W.hash(gs, 3) * 1400, ga = T - g0;
    if (W.hash(gs, 4) < .12 * rate && ga > 0 && ga < 120) goblins(S, ga);
    // fireworks over the castle on festival nights (and lots at New Year's midnight)
    const ny = S.cal.month === 0 && S.cal.date === 1 && S.cal.hour < 1;
    if (S.festival && S.light < .25 && S.cal.hour > 19 || ny) fireworks(S, ny ? 3 : 1);
  }
  function dragon(S, slot, p) {
    const r = k => W.hash(slot, k);
    const wyvern = r(5) < .25;
    const colour = r(6) < .4 ? 'red' : r(6) < .7 ? 'green' : r(6) < .9 ? 'black' : 'gold';
    const kind = r(7) < .45 ? 'pass' : r(7) < .8 ? 'circle' : 'near';
    let x, y, u, dx;
    if (kind === 'pass') {          // high and far, straight across
      const l2r = r(8) < .5;
      x = W.lerp(l2r ? -40 * sx : cols + 40 * sx, l2r ? cols + 40 * sx : -40 * sx, p); y = (14 + r(9) * 26 + Math.sin(p * 9) * 2) * sy; u = wyvern ? 8 : 10; dx = l2r ? 1 : -1;
    } else if (kind === 'circle') { // circles the castle spires twice
      const a = p * Math.PI * 4 + r(10) * 6;
      x = (430 + Math.cos(a) * (p < .1 || p > .9 ? 140 : 60)) * sx; y = (30 + Math.sin(a) * 10 - (1 - Math.sin(p * Math.PI)) * 30) * sy; u = wyvern ? 12 : 15; dx = -Math.sin(a);
    } else {                        // swoops close over the valley and breathes fire
      x = W.lerp(cols + 60 * sx, -60 * sx, p); y = (20 + Math.sin(p * Math.PI) * 28) * sy; u = wyvern ? 16 : 22; dx = -1;
    }
    const v = pick(sprites, wyvern ? 'wyvern' : `dragon-${colour}`, u * sy);
    const breathing = kind === 'near' && p > .35 && p < .55 && !wyvern;
    const f = breathing ? 4 : Math.floor(S.T * 5) % 4;
    stamp(v.frames[f], x, y, { flip: dx < 0, glowAmt: .8 });
    S.dragon = { x, y };
  }
  function goblins(S, a) {
    const path = graph.byName.valley;
    if (!path) return;
    const fightAt = path.len * .55;
    let d = Math.min(a * 2.4 * sx, fightAt), name = 'goblins', flip = false;
    if (a * 2.4 * sx > fightAt && a < 85) name = 'fight';
    if (a >= 85) { d = fightAt - (a - 85) * 4 * sx; flip = true; }   // beaten, they run back
    const at = path.at(d);
    if (!at) return;
    const u = eng.personRows[Math.round(W.clamp(at.y, 0, rows - 1))];
    const v = pick(sprites, name, u);
    stamp(v.frames[Math.floor(a * 2) % v.frames.length], at.x, at.y, { flip: name === 'goblins' ? (at.dx < 0) !== flip : false });
  }
  const FW = ['fw-red', 'fw-gold', 'fw-green', 'fw-blue', 'fw-purple', 'fw-pink', 'fw-white', 'fw-teal', 'fw-ring', 'fw-crackle', 'fw-willow', 'fw-multi'];
  function fireworks(S, busy) {
    const T = S.T;
    for (let s = Math.floor(T / .9) - 4; s <= Math.floor(T / .9); s++) {
      if (W.hash(s, 20) > .35 * busy) continue;
      const a = T - s * .9 - W.hash(s, 21) * .5;
      if (a < 0 || a > 3.2) continue;
      const x = (370 + W.hash(s, 22) * 130) * sx, top = (12 + W.hash(s, 23) * 26) * sy, base = 78 * sy;
      if (a < 1) {                      // the rocket climbing, with a spark trail
        const y = W.lerp(base, top, Math.sqrt(a));
        put(x, y, G('|'), [255, 230, 170], .8, false);
        put(x, y + 1, G('.'), [255, 170, 80], .5, false);
        continue;
      }
      const v = pick(sprites, FW[Math.floor(W.hash(s, 24) * FW.length)], (W.hash(s, 25) < .5 ? 10 : 14) * sy);
      const fade = a < 2 ? 1 : 1 - (a - 2) / 1.2;
      stamp(v.frames[a < 2 ? 0 : 1], x, top + v.frames[0].ay / 2, { glowAmt: 1, fade });
    }
  }

  // birds and shooting stars: drawn before the clouds, so clouds pass in front
  function sky(S) {
    const T = S.T;
    if (S.light > .3 && S.wx.rain < .5) {
      const slot = Math.floor(T / 90), a = T - slot * 90;
      if (W.hash(slot, 30) < .5) {
        const l2r = W.hash(slot, 31) < .5, n = 5 + Math.floor(W.hash(slot, 32) * 5), y0 = (12 + W.hash(slot, 33) * 40) * sy;
        const x0 = l2r ? -10 + a * 7 * sx : cols + 10 - a * 7 * sx;
        const col = [0, 1, 2].map(j => [45, 48, 56][j] * (.6 + S.light * .4));
        for (let b = 0; b < n; b++) {
          const off = Math.ceil(b / 2) * (b % 2 ? 1 : -1);
          const x = x0 - (l2r ? 1 : -1) * Math.abs(off) * 3 * sx, y = y0 + (Math.abs(off) * 1.2 + off * .4) * sy;
          put(x, y, G(Math.floor(T * 4 + b) % 2 ? 'v' : '^'), col, 0, false);
        }
      }
    }
    if (S.light < .1 && S.wx.cloud < .5) {
      const slot = Math.floor(T / 40), a = T - slot * 40 - W.hash(slot, 40) * 30;
      if (W.hash(slot, 41) < .3 && a > 0 && a < 1) {
        const x0 = 40 + W.hash(slot, 42) * (cols - 80), y0 = (5 + W.hash(slot, 43) * 25) * sy, dx = W.hash(slot, 44) < .5 ? 1 : -1;
        for (let t = 0; t < 8; t++) {
          const x = x0 + dx * (a * 60 - t * 2) * sx, y = y0 + (a * 15 - t * .5) * sy;
          if (isSky(Math.round(x), Math.round(y))) put(x, y, G(t ? (dx > 0 ? '\\' : '/') : '*'), [255, 255, 240].map(c => c * (1 - t / 8)), .6, false);
        }
      }
    }
  }

  // fireflies over the hill on summer nights
  function ambient(S) {
    const T = S.T;
    if (S.seasonW[1] > .4 && S.light < .2 && S.wx.rain < .1) {
      for (let k = 0; k < 26; k++) {
        if (Math.sin(T * (1 + W.hash(k, 50)) + k * 3) < .2) continue;
        const x = (20 + W.hash(k, 51) * 280 + W.noise1(T / 6, k) * 12) * sx, y = (122 + W.hash(k, 52) * 28 + W.noise1(T / 5, k + 50) * 4) * sy;
        put(x, y, G('.'), [210, 255, 120], .8, false);
      }
    }
    windborne(S);
  }

  // Haneef: the old wind streaks read as white lines going by. Wind now shows in what it carries:
  // leaves (autumn), petals (spring), seeds and leaves (summer), snow dust (winter), tumbling downwind
  // in gusts, plus the grass and trees bending (scene.js) and the flags and smoke.
  const LEAF = ['.', ',', '`', "'", '~', ','].map(G);
  function windborne(S) {
    const { dir, strength } = S.wind, T = S.T;
    if (strength < .3 || S.wx.rain > .5) return;
    const [sp, su, au, wi] = S.seasonW;
    const snowy = S.wx.cover > .3;
    const N = Math.floor((strength - .3) * (au * 90 + sp * 50 + su * 30 + wi * (snowy ? 70 : 20)) * sx);
    const tint = [0, 1, 2].map(j => S.tint[j]);
    for (let k = 0; k < N; k++) {
      const life = 6 + W.hash(k, 70) * 6, cycle = Math.floor((T + W.hash(k, 71) * life) / life), a = (T + W.hash(k, 71) * life) / life - cycle;
      const seed = k * 31 + cycle;
      // each one is picked up somewhere upwind, carried across in a long arc, fluttering, then settles
      const x0 = W.hash(seed, 72) * cols * 1.2 - cols * .1, y0 = eng.horizon + 4 * sy + W.hash(seed, 73) * (rows - eng.horizon - 6 * sy);
      const run = (40 + W.hash(seed, 74) * 90) * sx * (.5 + strength);
      const x = x0 + dir * run * a + Math.sin(a * 9 + k) * 2 * sx;
      const y = y0 - Math.sin(a * Math.PI) * (6 + W.hash(seed, 75) * 14) * sy + Math.sin(a * 13 + k) * sy;
      const r = W.hash(seed, 76);
      const col = snowy && r < wi ? [235, 240, 250]
        : r < au ? (W.hash(seed, 77) < .5 ? [210, 120, 40] : W.hash(seed, 77) < .8 ? [220, 175, 60] : [170, 60, 30])
        : r < au + sp ? [245, 190, 215] : [150, 175, 80];
      const fade = Math.min(1, a * 6, (1 - a) * 6);
      put(x, y, LEAF[Math.floor(T * 6 + k) % LEAF.length], col.map((c, j) => c * fade * tint[j]), 0, false);
    }
  }

  return {
    setSettings(s) { settingsRef = s; },
    update(S) {
      const dt = lastT ? W.clamp(S.T - lastT, 0, 1) : 0;   // never negative, even when a preview jumps back in time
      lastT = S.T;
      sails += dt * S.wind.strength * 5;
      knight = knightNow(S);
      S.knight = knight;
      S.fireOn = knight.atCamp && (S.light < .55 || S.wx.snow > .3);
      S.dt = dt;
      if (!travellers.length && !nextSpawn) {   // first frame: start with a few already on the road
        const cap = CAP[settingsRef.traffic] ?? 5;
        for (let k = 0; k < Math.ceil(cap * .6); k++) spawn(S, S.T, Math.random() * .8);
        nextSpawn = S.T + 5;
      }
    },
    fireLight(S) {
      if (!S.fireOn) return null;
      const flick = .8 + .12 * Math.sin(S.T * 9) + .08 * Math.sin(S.T * 23);
      return { x: fire.x, y: fire.y - 3 * sy, r: 44 * sx, i: flick * (1 - S.light * .8) };
    },
    sky,
    draw(S) {
      S.dragon = null;
      drawFlags(S);
      drawVillage(S);
      drawSheep(S);
      drawFolk(S);
      drawTravellers(S, S.dt);
      drawEvents(S);
      drawCamp(S);
      ambient(S);
    },
    graph,
    travellers,
  };
}

// ---------- the road network ----------
// Roads come from the scene script as point lists. Where one road's end touches another road's middle,
// that road is split, so the network has proper junctions. Every dead end is a way in or out:
// the screen edges, the far passes, the castle gate and the mill.
export function buildGraph(roadList, eng, cols, rows) {
  const sx = cols / 544, near = 3 * sx;
  const dist = (a, b) => Math.hypot(a[0] - b[0], (a[1] - b[1]) * 2);
  // roads are drawn wider nearer the camera, so a road can end a few cells short of the one it joins
  const reach = y => (5 + Math.max(0, y - eng.horizon) / (rows - eng.horizon) * 16) * sx;
  const roads = roadList.map(r => r.slice());
  const cuts = roads.map(() => new Set()), snaps = [];
  roads.forEach((ra, a) => [0, 1].forEach(last => {
    const end = last ? ra[ra.length - 1] : ra[0];
    let best = null;
    roads.forEach((rb, b) => { if (a !== b) rb.forEach((p, j) => { const d = dist(p, end); if (d < reach(end[1]) && (!best || d < best.d)) best = { b, j, d, p }; }); });
    if (!best) return;
    if (best.j > 2 && best.j < roads[best.b].length - 3) cuts[best.b].add(best.j);   // it meets the other road's middle: split there
    if (best.d > .01) snaps.push([a, last, best.p]);                                  // and reach the junction exactly
  }));
  for (const [a, last, p] of snaps) {
    if (last) roads[a].push(p);
    else { roads[a].unshift(p); cuts[a] = new Set([...cuts[a]].map(j => j + 1)); }
  }
  const segs = [];
  roads.forEach((r, i) => {
    const cs = [0, ...[...cuts[i]].sort((a, b) => a - b), r.length - 1];
    for (let k = 0; k + 1 < cs.length; k++) segs.push({ road: i, pts: r.slice(cs[k], cs[k + 1] + 1) });
  });
  // merge ends that touch into nodes
  const nodes = [];
  const node = p => {
    let n = nodes.findIndex(q => dist(q.p, p) < near);
    if (n < 0) { n = nodes.length; nodes.push({ p, edges: [] }); }
    return n;
  };
  segs.forEach((s, i) => {
    s.a = node(s.pts[0]); s.b = node(s.pts[s.pts.length - 1]);
    s.len = s.pts.reduce((L, p, j) => j ? L + Math.hypot(p[0] - s.pts[j - 1][0], p[1] - s.pts[j - 1][1]) : 0, 0);
    nodes[s.a].edges.push(i); nodes[s.b].edges.push(i);
  });
  const exits = nodes.map((n, i) => i).filter(i => nodes[i].edges.length === 1);
  const gate = exits.reduce((a, b) => dist(nodes[a].p, eng.gate) < dist(nodes[b].p, eng.gate) ? a : b);
  const mill = exits.find(i => dist(nodes[i].p, eng.mill) < 6 * sx) ?? -1;   // the mill lane joins the valley road, so it may not be a dead end

  function shortest(from, to) {
    const D = nodes.map(() => Infinity), prev = nodes.map(() => null), done = new Set();
    D[from] = 0;
    while (true) {
      let u = -1;
      nodes.forEach((_, i) => { if (!done.has(i) && D[i] < Infinity && (u < 0 || D[i] < D[u])) u = i; });
      if (u < 0 || u === to) break;
      done.add(u);
      for (const e of nodes[u].edges) {
        const s = segs[e], v = s.a === u ? s.b : s.a;
        if (D[u] + s.len < D[v]) { D[v] = D[u] + s.len; prev[v] = e; }
      }
    }
    if (D[to] === Infinity) return null;
    const pts = [];
    for (let v = to; v !== from;) {
      const s = segs[prev[v]];
      const p = s.b === v ? s.pts : [...s.pts].reverse();
      pts.unshift(...(pts.length ? p.slice(0, -1) : p));
      v = s.b === v ? s.a : s.b;
    }
    return path(pts);
  }
  function path(pts) {
    const acc = [0];
    for (let j = 1; j < pts.length; j++) acc.push(acc[j - 1] + Math.hypot(pts[j][0] - pts[j - 1][0], pts[j][1] - pts[j - 1][1]));
    const len = acc[acc.length - 1];
    return {
      len, pts,
      at(d) {       // position, and which way it's heading, d cells along the path (null once past the end)
        if (d > len) return null;
        let j = 1;
        while (j < acc.length - 1 && acc[j] < d) j++;
        const t = (d - acc[j - 1]) / ((acc[j] - acc[j - 1]) || 1);
        const [a, b] = [pts[j - 1], pts[j]];
        return { x: a[0] + (b[0] - a[0]) * t, y: a[1] + (b[1] - a[1]) * t, dx: b[0] - a[0] };
      },
    };
  }
  const cache = new Map();
  return {
    nodes, segs, exits, gate, mill,
    // a random trip between two ways in/out; the castle gate is the busiest end
    route(rnd, festival = 0) {
      const w = i => i === gate ? 4 + festival * 4 : i === mill ? 1 : 1.5;
      const pickExit = not => {
        const list = exits.filter(i => i !== not);
        let r = rnd() * list.reduce((a, i) => a + w(i), 0);
        for (const i of list) if ((r -= w(i)) <= 0) return i;
        return list[0];
      };
      const a = pickExit(-1), b = pickExit(a), key = a + '-' + b;
      if (!cache.has(key)) cache.set(key, shortest(a, b));
      return cache.get(key);
    },
    byName: { valley: path(roadList[11].slice().reverse().concat(roadList[12].slice(1))) },
  };
}
