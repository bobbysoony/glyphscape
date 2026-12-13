// The Watcher: a living medieval valley. This file lights the still scene for the moment
// (time of day, season, weather, fog, firelight), draws the sky, then hands over to actors.js
// for everything that moves. One frame = fill the grid's buffers, then one GPU draw.
import { createGrid } from '../glgrid.js';
import { loadFont } from '../renderer.js';
import * as W from './world.js';
import { loadSprites, pick } from './sprites.js';
import { createActors } from './actors.js';

const CHARSET = [' ', ...Array.from({ length: 94 }, (_, i) => String.fromCharCode(33 + i)), '·'];
const CLS = { sky: 0, g: 1, t: 2, c: 3, r: 4, s: 5, m: 6, n: 7, w: 8, L: 9, f: 10, d: 11, x: 12, k: 13, b: 14, l: 15, e: 16, o: 17 };
const FPS = 30;
export const WATCHER_DEFAULTS = { quality: 'ultra', clock: 'real', weather: 'auto', season: 'auto', traffic: 'normal', events: 'normal', glow: true };
// Choices for each setting, as [value, label]. build.py has the same lists for Wallpaper Engine's panel.
export const WATCHER_OPTIONS = {
  quality: [['medium', 'Medium · 640×180'], ['high', 'High · 800×225'], ['ultra', 'Ultra · 960×270'],
            ['300k', '300K · 1031×291'], ['400k', '400K · 1194×335']],
  clock: [['real', 'Real time'], ['hour', '1 day = 1 hour'], ['ten', '1 day = 10 minutes'], ['two', '1 day = 2 minutes'],
          ['dawn', 'Always dawn'], ['day', 'Always day'], ['dusk', 'Always dusk'], ['night', 'Always night']],
  weather: [['auto', 'Changes by itself'], ['clear', 'Clear'], ['cloudy', 'Cloudy'], ['rain', 'Rain'], ['storm', 'Storm'], ['snow', 'Snow'], ['fog', 'Fog']],
  season: [['auto', 'From the date'], ['spring', 'Spring'], ['summer', 'Summer'], ['autumn', 'Autumn'], ['winter', 'Winter']],
  traffic: [['few', 'Quiet roads'], ['normal', 'Normal'], ['busy', 'Busy']],
  events: [['off', 'Off'], ['rare', 'Rare'], ['normal', 'Normal'], ['often', 'Often']],
};

const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const mix3 = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
// Sky colours from look-design.md: [top, horizon] for night, dawn, day, dusk
const SKY = { night: [hex('#05081a'), hex('#142040')], dawn: [hex('#475581'), hex('#ffb77b')], day: [hex('#356b9d'), hex('#d1ddce')], dusk: [hex('#27334d'), hex('#ce9073')] };
const CLOUD = { night: hex('#2a3352'), dawn: hex('#f5c9b0'), day: hex('#f4f7fb'), dusk: hex('#d98a7a'), storm: hex('#4a4e58') };
const SNOW = hex('#eef2fa');

export async function createWatcher({ root, canvas, quality = 'ultra', signal, assets }) {
  const file = quality !== 'ultra' && WATCHER_OPTIONS.quality.some(([id]) => id === quality) ? `base-${quality}.json` : 'base.json';
  const get = p => assets ? assets[p] : fetch(new URL(p, root), { cache: 'no-store', signal }).then(r => r.json());
  const [base, spriteJson] = await Promise.all([get(`art/watcher/${file}`), get('art/watcher/sprites.json'),
    document.fonts.check('10px "JetBrains Mono"') || loadFont(new URL('fonts/JetBrainsMono-Regular.woff2', root))]);
  if (signal?.aborted) throw signal.reason;
  const cols = base.cols, rows = base.rows, n = cols * rows, eng = base.engine;
  const grid = createGrid(canvas, cols, rows, CHARSET);
  const { glyph, fg, bg, glow } = grid.buf;
  const gi = grid.glyphIndex;
  const sprites = loadSprites(spriteJson, gi);

  // ---------- still data, per key and per cell ----------
  const K = base.keys.length;
  const NIGHT = new Float32Array(K * 3), DAY = new Float32Array(K * 3), KCLS = new Uint8Array(K), KC = new Float32Array(K * 3);
  base.keys.forEach((k, i) => { NIGHT.set(hex(k.n), i * 3); DAY.set(hex(k.d), i * 3); KCLS[i] = CLS[k.c] ?? CLS.k; });
  const G0 = new Uint8Array(n), KEY = new Uint16Array(base.cells), CL = new Uint8Array(n), HS = new Float32Array(n);
  const FT = new Uint16Array(n);   // grid row each standing thing's foot is on (0 = ground): travellers further back go behind it
  for (let k = 0, f = base.foot || []; k < f.length; k += 3) FT.fill(f[k + 2], f[k], f[k] + f[k + 1]);
  base.glyphs.forEach((row, y) => [...row].forEach((ch, x) => { G0[x + y * cols] = gi.get(ch) ?? 0; }));
  for (let i = 0; i < n; i++) { CL[i] = KCLS[KEY[i]]; HS[i] = W.hash(i, 99); }
  const SWAY = new Set([...",;'\"`"].map(c => gi.get(c)));
  const BEND = [gi.get('\\'), gi.get('/')];
  const skyRows = Math.ceil(eng.horizon) + 2;
  const isSky = (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && KEY[x + y * cols] === 0;
  const sx = cols / 544, sy = rows / 153;   // sizes below were tuned on a 544x153 grid

  // Haze across the floodplain separates the ridge from the caravan roads.
  // Bake distance and the valley shape once. Wind moves only the mist texture.
  const mist = new Float32Array(n), far = new Float32Array(n);
  for (let y = 0; y < rows; y++) {
    const v = y / rows;
    for (let x = 0; x < cols; x++) {
      const i = y * cols + x;
      if (FT[i] > rows * .96 || (x < .215*cols && FT[i] > .41*rows)) continue;
      far[i] = .42*(1-W.smooth(.135,.35,v)) + .105;
      if (CL[i] === CLS.r || CL[i] === CLS.e) far[i] *= .43;
      const u = x / cols;
      mist[i] = Math.min(1, W.smooth(.61,.94,v) + .8 * W.smooth(.43,.8,v)*(1-W.smooth(.3,.52,u)));
    }
  }
  // Lamp and torch light: where each one lights the ground, worked out once (they never move)
  const LAMP = new Float32Array(n), TORCH = new Float32Array(n);
  for (const [list, map] of [[eng.lamps || [], LAMP], [eng.torches || [], TORCH]]) for (const [lx, ly, r] of list) {
    for (let y = Math.max(0, Math.floor(ly - r)); y <= Math.min(rows - 1, ly + r); y++) for (let x = Math.max(0, Math.floor(lx - r * 2)); x <= Math.min(cols - 1, lx + r * 2); x++) {
      const d = Math.hypot((x - lx) / 2, y - ly) / r;
      if (d < 1) map[x + y * cols] = Math.min(1.2, map[x + y * cols] + (1 - d) * (1 - d));
    }
  }
  // Swaying trees: every row of canopy (plus a margin either side) can slide sideways with the wind.
  // How far depends on how high it is above the bottom of its tree, so tops sway most and trunks stay put.
  const SWH = new Float32Array(n), spans = [];
  for (let x = 0; x < cols; x++) {
    let depth = 0;
    for (let y = rows - 1; y >= 0; y--) {
      const i = x + y * cols;
      depth = CL[i] === CLS.t ? depth + 1 : 0;
      SWH[i] = Math.min(1.6, depth / (16 * sy));
    }
  }
  for (let y = 0; y < rows; y++) {
    let x0 = -1;
    for (let x = 0; x <= cols; x++) {
      const t = x < cols && CL[x + y * cols] === CLS.t;
      if (t && x0 < 0) x0 = x;
      if (!t && x0 >= 0) { spans.push([y, Math.max(0, x0 - 4), Math.min(cols - 1, x + 3)]); x0 = -1; }
    }
  }
  const rowG = new Uint8Array(cols + 16), rowF = new Float32Array((cols + 16) * 3), rowB = new Float32Array((cols + 16) * 3), rowW = new Float32Array((cols + 16) * 3), rowT = new Uint8Array(cols + 16);
  // Gusts: soft patches that roll downwind over the grass and fields (a per-column wave, broken up per row)
  const GUST = new Float32Array(cols * 2), ROWOFF = new Int16Array(rows);
  for (let y = 0; y < rows; y++) ROWOFF[y] = Math.round(W.noise1(y / (9 * sy), 81) * 17 * sx + y * .7 + 30*sx);

  // Cloud and fog noise: one tile, computed once, that wraps left to right; drifting is just an offset
  const TW = 512, TH = 64, tile = new Float32Array(TW * TH);
  for (let y = 0; y < TH; y++) for (let x = 0; x < TW; x++) {
    let v = 0, a = .5, f = 1 / 32;
    for (let o = 0; o < 4; o++, a *= .5, f *= 2) {
      const p = TW * f;   // sample on a loop so the tile wraps
      v += a * W.noise2((x * f) % p, y * f * 2.2, o) * (1 - (x * f % p) / p) + a * W.noise2((x * f) % p - p, y * f * 2.2, o) * ((x * f % p) / p);
    }
    tile[x + y * TW] = v / .94;
  }
  const tileAt = (x, y) => tile[(((Math.floor(x) % TW) + TW) % TW) + Math.min(TH - 1, Math.max(0, Math.floor(y))) * TW];
  // Stars: fixed in the sky, so the same ones come back every night
  const stars = [];
  for (let y = 0; y < skyRows; y++) for (let x = 0; x < cols; x++) {
    const h = W.hash(x, y * 31 + 5);
    if (h < .018) stars.push({ x, y, g: gi.get(h < .002 ? '*' : h < .005 ? '+' : h < .012 ? '.' : '·'), b: .35 + W.hash(x, y) * .65, tw: W.hash(y, x) * 6.28 });
  }

  const settings = { ...WATCHER_DEFAULTS, quality };
  const S = { cloudShift: 0, fogShift: 0, lastT: 0, wave: 0, breeze: 0 };
  // A short contact shadow on the lane follows each pair of feet and wheel.
  function shadow(at, radius) {
    const y = Math.round(at.y);
    if (y < 0 || y >= rows) return;
    for (let dx = -radius; dx <= radius; dx++) {
      const x = Math.round(at.x) + dx;
      if (x < 0 || x >= cols) continue;
      const i = y*cols+x;
      if (FT[i] || !KEY[i]) continue;
      const k = .62+.34*Math.abs(dx)/radius;
      for (let j=i*3;j<i*3+3;j++) { fg[j]*=k; bg[j]*=k; }
    }
  }
  const actors = createActors({ sprites, pick, eng, cols, rows, gi, isSky, put, stamp, shadow });
  actors.setSettings(settings);

  // ---------- lighting helpers used by everything that draws ----------
  // Firelight: warm, flickering, falls off with distance; matters most at night
  function lampAt(i) {
    return S.lampK ? LAMP[i] * S.lampK + TORCH[i] * S.torchK : 0;
  }
  function fireAt(x, y) {
    if (!S.fire) return 0;
    const dx = (x - S.fire.x) / 2, dy = y - S.fire.y;
    if (Math.abs(dx) > S.fire.r || Math.abs(dy) > S.fire.r) return 0;
    const d = Math.sqrt(dx * dx + dy * dy) / S.fire.r;
    return d >= 1 ? 0 : (1 - d) * (1 - d) * S.fire.i;
  }
  function fogAt(x, y) {
    if (S.fog <= 0) return 0;
    const h = eng.horizon;
    const band = W.smooth(h - 8 * sy, h + 13 * sy, y) * (1 - W.smooth(h + 38 * sy, h + 81 * sy, y)) * (y < h + 14 * sy ? 1 : .35 + .65 * W.smooth(110 * sx, 200 * sx, x));
    return band * S.fog * (.55 + .6 * tileAt(x * .7 / sx + S.fogShift, y * .5 / sy + 30));
  }
  // Shade a colour drawn at (x, y): ambient light, firelight, then fog. Writes into out.
  function shade(out, c, x, y) {
    const f = fireAt(x, y) + lampAt(x + y * cols) * .8;
    out[0] = c[0] * (S.tint[0] + f * 1.4) + f * 60;
    out[1] = c[1] * (S.tint[1] + f * .8) + f * 28;
    out[2] = c[2] * (S.tint[2] + f * .25) + f * 6;
    const q = fogAt(x, y);
    if (q > 0) for (let j = 0; j < 3; j++) out[j] += (S.fogCol[j] - out[j]) * Math.min(.9, q);
    return out;
  }
  const tmp = [0, 0, 0];
  // Put one glyph. lit: the colour gets shaded; emit: it glows and ignores the dark.
  function put(x, y, g, c, emit = 0, solid = true) {
    x = Math.round(x); y = Math.round(y);
    if (x < 0 || y < 0 || x >= cols || y >= rows) return;
    const i = x + y * cols, j = i * 3;
    const col = emit ? c : shade(tmp, c, x, y);
    glyph[i] = g;
    fg[j] = col[0]; fg[j + 1] = col[1]; fg[j + 2] = col[2];
    if (solid && !emit) { bg[j] = col[0] * S.bgK; bg[j + 1] = col[1] * S.bgK; bg[j + 2] = col[2] * S.bgK; }
    if (emit) { glow[j] += c[0] * emit; glow[j + 1] += c[1] * emit; glow[j + 2] += c[2] * emit; }
  }
  // Stamp a sprite frame with its anchor (bottom centre) on (x, y). skyOnly: hide it behind the land.
  // depth: the row the sprite stands on; anything standing nearer than that covers it
  function stamp(frame, x, y, { flip = false, skyOnly = false, glowAmt = .5, fade = 1, depth = 0 } = {}) {
    x = Math.round(x); y = Math.round(y);
    for (const c of frame.cells) {
      const cx = x + (flip ? -c.dx : c.dx), cy = y + c.dy;
      if (skyOnly && !isSky(cx, cy)) continue;
      if (depth && cx >= 0 && cx < cols && cy >= 0 && cy < rows && FT[cx + cy * cols] > depth + .5) continue;
      const col = fade < 1 ? c.col.map(v => v * fade) : c.col;
      put(cx, cy, flip ? c.gm : c.g, col, c.emit ? glowAmt * fade : 0);
    }
  }

  // ---------- the moment ----------
  function moment(realMs) {
    const T = realMs / 1000;
    const wt = W.worldTime(realMs, settings.clock);
    const cal = W.calendar(wt);
    const seasonW = settings.season === 'auto' ? W.seasonWeights(cal.doy) : [0, 1, 2, 3].map(i => i === ['spring', 'summer', 'autumn', 'winter'].indexOf(settings.season) ? 1 : 0);
    const sun = W.sun(cal.hour, cal.doy);
    const phase = W.moonPhase(wt), moon = W.moonArc(cal.hour, phase);
    const wx = W.weather(wt, seasonW, settings.weather);
    const wind = W.wind(T, wx.rain * .5 + wx.storm * .6);
    const dt = S.lastT ? W.clamp(T - S.lastT, 0, 1) : 0;
    S.lastT = T;
    // Integrate speed, not elapsed Unix time times today's speed. Both the
    // wave and the lean remain continuous through gusts and reversals.
    const target = wind.dir*wind.strength;
    S.breeze += (target-S.breeze)*(dt ? 1-Math.exp(-dt*1.8) : 1);
    S.wave += dt * S.breeze * 22;
    S.cloudShift += dt * wind.dir * (.6 + wind.strength * 3.2);
    S.fogShift += dt * wind.dir * (.3 + wind.strength);
    const full = 1 - Math.abs(phase - .5) * 2;                           // 1 at full moon
    const moonlight = moon ? moon.alt * full : 0;
    const light = sun.light * (1 - wx.cloud * .32 - wx.storm * .2);
    const golden = sun.golden * (1 - wx.cloud * .7);
    // ambient tint for sprites (keys have their own designed night colours)
    const nightTint = [.56 + moonlight * .12, .6 + moonlight * .12, .84 + moonlight * .1];
    const warm = [1 + golden * .24, 1 + golden * .03, 1 - golden * .18];
    Object.assign(S, {
      T, wt, cal, seasonW, sun, phase, moon, full, wx, wind, light, golden, moonlight,
      festival: W.festival(cal),
      lampK: 1 - W.smooth(.15, .5, light),
      torchK: (1 - W.smooth(.15, .5, light)) * (.82 + .1 * Math.sin(T * 9.3) + .08 * Math.sin(T * 23.1)),
      tint: [0, 1, 2].map(j => W.lerp(nightTint[j], 1, light) * warm[j]),
      warm, bgK: W.lerp(.46, .66, light),
      fog: Math.max(wx.fog, sun.morning && sun.light < .9 && W.hash(cal.day, 61) < .25 + seasonW[3] * .25 ? (1 - sun.light) * .9 : 0),
      fogCol: mix3([38, 46, 64], [205, 208, 212], light).map((v, j) => v * warm[j]),
    });
  }

  function keyColours() {
    const { light, warm, seasonW: [sp, su, au, wi], moonlight, wx } = S;
    const nightK = 1.17 + moonlight * .32;
    const dim = 1 - wx.storm * .15;
    for (let k = 0; k < K; k++) {
      const j = k * 3, cls = KCLS[k];
      let d0 = DAY[j], d1 = DAY[j + 1], d2 = DAY[j + 2];
      if (cls === CLS.g) {          // grass: fresh in spring, warm in summer, straw in autumn, dull in winter
        d0 *= sp * .95 + su * 1.06 + au * 1.18 + wi * .86; d1 *= sp * 1.1 + su + au * .9 + wi * .84; d2 *= sp * .9 + su * .82 + au * .55 + wi * .82;
      } else if (cls === CLS.t) {
        d0 *= sp * .95 + su + au + wi * .7; d1 *= sp * 1.08 + su + au + wi * .74; d2 *= sp * .95 + su * .9 + au + wi * .76;
      } else if (cls === CLS.c) {   // crops: green shoots, gold (each strip its own shade), stubble, bare
        const k = (d0 + d1 + d2) / 400, t = [[110 * k, 150 * k, 70 * k], [d0, d1, d2], [150 * k, 118 * k, 80 * k], [118 * k, 104 * k, 90 * k]];
        [d0, d1, d2] = [0, 1, 2].map(q => sp * t[0][q] + su * t[1][q] + au * t[2][q] + wi * t[3][q]);
      }
      for (let q = 0; q < 3; q++) {
        const dv = q === 0 ? d0 : q === 1 ? d1 : d2;
        KC[j + q] = W.lerp(NIGHT[j + q] * nightK, dv, light) * warm[q] * dim;
      }
    }
  }

  function skyPass() {
    const { light, golden, sun, wx } = S;
    const morning = sun.morning;
    const top0 = mix3(SKY.night[0], SKY.day[0], light), low0 = mix3(SKY.night[1], SKY.day[1], light);
    const gl = morning ? SKY.dawn : SKY.dusk;
    const top = mix3(top0, gl[0], golden * .7), low = mix3(low0, gl[1], golden * .95);
    const grey = (c, k) => { const l = (c[0] + c[1] + c[2]) / 3 * (1 - wx.storm * .45); return mix3(c, [l, l, l * 1.04], k); };
    const cloudCol = mix3(mix3(CLOUD.night, CLOUD.day, light), morning ? CLOUD.dawn : CLOUD.dusk, golden * .8);
    const stormy = mix3(cloudCol, CLOUD.storm.map(v => v * (.3 + light * .7)), wx.storm * .8 + wx.rain * .3);
    const h = eng.horizon;
    // sun and moon positions (rise on the left, set on the right)
    const sunXY = sun.s >= 0 ? [W.lerp(20 * sx, cols - 20 * sx, sun.s), h - 2 * sy - sun.alt * (h - 10 * sy) * 1.35] : null;
    const moonXY = S.moon ? [W.lerp(20 * sx, cols - 20 * sx, S.moon.s), h - 2 * sy - S.moon.alt * (h - 16 * sy)] : null;
    S.sunXY = sunXY; S.moonXY = moonXY;
    const cover = .72 - wx.cloud * .65;          // cloud threshold: lower = more cloud
    const veil = S.veil = W.smooth(.3, .9, wx.cloud);   // how much an overcast sky hides the sun and moon
    for (let y = 0; y < skyRows && y < rows; y++) {
      const t = Math.pow(y / h, 1.4);
      const row = grey(mix3(top, low, Math.min(1, t)), wx.cloud * .28);
      for (let x = 0; x < cols; x++) {
        const i = x + y * cols;
        if (KEY[i] !== 0) continue;
        const j = i * 3;
        let r = row[0], g = row[1], b = row[2];
        // halo around the sun and moon
        if (sunXY) { const d = Math.hypot((x - sunXY[0]) / 2, y - sunXY[1]); const k = Math.max(0, 1 - d / (40 * sy)) ** 2 * (.5 + golden) * (1 - veil * .8); r += 120 * k; g += 90 * k; b += 50 * k; }
        if (moonXY) { const d = Math.hypot((x - moonXY[0]) / 2, y - moonXY[1]); const k = Math.max(0, 1 - d / (26 * sy)) ** 2 * S.full * (1 - light) * (1 - veil); r += 30 * k; g += 36 * k; b += 50 * k; }
        const ink = HS[i] < .75 ? '.' : HS[i] < .91 ? '-' : ':';
        glyph[i] = gi.get(ink); fg[j] = r*.62; fg[j+1] = g*.63; fg[j+2] = b*.72;
        bg[j] = r; bg[j + 1] = g; bg[j + 2] = b; glow[j] = glow[j + 1] = glow[j + 2] = 0;
      }
    }
    // stars, when it's dark enough
    const starVis = (1 - light) ** 2 * (1 - wx.cloud * .8);
    if (starVis > .03) for (const s of stars) {
      if (KEY[s.x + s.y * cols] !== 0) continue;
      const v = s.b * starVis * (.7 + .3 * Math.sin(S.T * 1.7 + s.tw)) * 235;
      put(s.x, s.y, s.g, [v * .92, v * .95, v], .15, false);
    }
    if (moonXY) drawMoon(moonXY);
    if (sunXY) drawSun(sunXY);
    actors.sky(S);   // things behind the clouds: far birds, a far dragon
    // clouds
    for (let y = 0; y < skyRows && y < rows; y++) {
      const fadeLow = 1 - W.smooth(h - 10 * sy, h, y) * .5;
      for (let x = 0; x < cols; x++) {
        const i = x + y * cols;
        if (KEY[i] !== 0) continue;
        const d = (tileAt(x * .5 / sx + S.cloudShift, y * 2.2 / sy) * .7 + tileAt(x * .21 / sx - S.cloudShift * .4 + 200, y * 1.0 / sy + 18) * .3) * fadeLow;
        if (d < cover) continue;
        const k = Math.min(1, (d - cover) / .22), j = i * 3;
        const under = .68 + .28 * d;
        const c = stormy;
        const fleck = HS[i];
        glyph[i] = gi.get(fleck < .41 ? '.' : fleck < .7 ? ':' : fleck < .85 ? '/' : '-');
        fg[j] = c[0]*.72; fg[j + 1] = c[1]*.74; fg[j + 2] = c[2]*.78;
        const m = k * .85;
        bg[j] += (c[0] * .54 * under - bg[j]) * m; bg[j + 1] += (c[1] * .57 * under - bg[j + 1]) * m; bg[j + 2] += (c[2] * .63 * under - bg[j + 2]) * m;
        glow[j] *= 1 - k; glow[j + 1] *= 1 - k; glow[j + 2] *= 1 - k;
      }
    }
  }

  function drawMoon([mx, my]) {
    const R = 7.5 * sy, ph = S.phase, k = Math.cos(2 * Math.PI * ph), waxing = ph < .5;
    const day = S.light;
    for (let y = Math.floor(my - R); y <= my + R; y++) for (let x = Math.floor(mx - R * 2); x <= mx + R * 2; x++) {
      if (!isSky(x, y)) continue;
      const nx = (x - mx) / (R * 2), ny = (y - my) / R, d = Math.hypot(nx, ny);
      if (d > 1) continue;
      const edge = Math.sqrt(Math.max(0, 1 - ny * ny));
      const lit = (waxing ? nx : -nx) > k * edge;
      const crater = Math.sin(x * .45) * Math.sin(y * .9) > .55 || Math.hypot(x - mx + 6, (y - my + 2) * 2) < 3;
      const a = (1 - day * .75) * (1 - S.veil * .85);
      if (lit) put(x, y, gi.get(d > .88 ? 'O' : crater ? 'o' : '@'), (crater || d > .88 ? [216, 207, 166] : [255, 243, 207]).map(v => v * a), .35 * a, false);
      else put(x, y, gi.get(d > .88 ? '.' : ':'), [40, 46, 70].map(v => v * a), 0, false);   // earthshine on the dark part
    }
  }

  function drawSun([sx, sy]) {
    const R = 4.2 * rows / 153, g = S.golden;   // (sx, sy here are the sun's position)
    if (S.veil > .9) return;                    // lost behind the overcast
    const dim = 1 - S.veil * .75;
    const core = mix3([255, 246, 210], [255, 176, 90], g), rim = mix3([255, 226, 150], [255, 120, 60], g);
    for (let y = Math.floor(sy - R); y <= sy + R; y++) for (let x = Math.floor(sx - R * 2); x <= sx + R * 2; x++) {
      if (!isSky(x, y)) continue;
      const d = Math.hypot((x - sx) / 2, y - sy) / R;
      if (d > 1) continue;
      put(x, y, gi.get(d > .8 ? 'O' : '@'), (d > .8 ? rim : core).map(v => v * dim), .9 * dim, false);
    }
  }

  function landPass(first, last) {
    keyColours();
    const { T, wind, wx, seasonW, light } = S;
    const cover = wx.cover, au = seasonW[2], sp = seasonW[0], wi = seasonW[3];
    const lightOn = 1 - W.smooth(.25, .6, S.light);            // windows light up as it gets dark
    const hour = S.cal.hour, late = hour > 23 || hour < 5 ? .45 : hour < 7 ? .25 : 1;
    const bgK = S.bgK, str = wind.strength;
    const fogCol = S.fogCol;
    const snowC = [SNOW[0] * S.tint[0] * .8, SNOW[1] * S.tint[1] * .8, SNOW[2] * S.tint[2] * .85];
    // this frame's gust wave: broad soft patches moving downwind, faster in a strong wind
    const drift = S.wave * sx;
    for (let x = 0; x < GUST.length; x++) {
      const v = W.noise1((x - drift) / (55 * sx), 82) * .65 + W.noise1((x - drift * 1.4) / (17 * sx), 83) * .35;
      GUST[x] = (.52 + v * .48) * Math.abs(S.breeze);
    }
    const lampK = S.lampK, torchK = S.torchK;
    const air = mix3([25,44,69], [150,183,209], light);
    const haze = .39 + .22 * wx.cloud + .1 * (1 - light);
    const cool = .035 + .11 * (1-light) + .045 * wx.cloud;
    const veil = .12 + .16 * (1-light) + .15 * wx.cloud;
    for (let y = first, i = first*cols; y < last; y++) for (let x = 0; x < cols; x++, i++) {
      const k = KEY[i];
      if (k === 0) continue;
      const j = i * 3, kj = k * 3, cls = CL[i], h = HS[i];
      let bend = -1, r = KC[kj], g = KC[kj + 1], b = KC[kj + 2], gl = G0[i], e = 0, lp = 0;
      if (cls === CLS.g || cls === CLS.c) {
        const gu = GUST[x+ROWOFF[y]] * (1-cover);
        const sh = 1 + gu * .104;
        r *= sh; g *= sh; b *= sh;
        // Stagger the grass tips. Fade their ink into the cell background
        // as each blade switches shape, keeping the soil under it stable.
        if (cls === CLS.g && SWAY.has(gl) && cover < .3) {
          bend = gu - (.18 + .75*h);
          if (bend > 0) gl = BEND[S.breeze>0 ? 1 : 0];
        }
      }
      if (cls === CLS.g) {
        if (cover > 0) { const m = Math.min(1, cover * (.7 + .5 * h)); r += (snowC[0] - r) * m; g += (snowC[1] - g) * m; b += (snowC[2] - b) * m; }
      } else if (cls === CLS.t) {
        if (au > .05 && (y > eng.horizon*1.1 || FT[i] > rows*.4)) {   // autumn: each leaf cell turns its own colour
          const l = (r + g + b) / 3, c = h < .35 ? [2.1, 1.0, .35] : h < .7 ? [2, 1.55, .4] : h < .85 ? [1.7, .62, .3] : [1, 1, .8];
          r += (l * c[0] - r) * au * .85; g += (l * c[1] - g) * au * .85; b += (l * c[2] - b) * au * .85;
        }
        if (sp > .5 && h > .965 && (y > eng.horizon*1.1 || FT[i] > rows*.4)) { const l = (r + g + b) / 3; r = l * 2.4; g = l * 1.7; b = l * 2; }   // blossom
        const s = 1 + .038 * str * Math.sin(T * 1.4 + x*.08/sx + y*.13/sy);
        r *= s; g *= s; b *= s;
        if (h < cover * .55) { r += (snowC[0] - r) * .85; g += (snowC[1] - g) * .85; b += (snowC[2] - b) * .85; }
      } else if (cls === CLS.l) {
        // lamp lanterns and wall torches: steady warm light after dusk
        if (lampK > .02) {
          const c = r > g * 1.4 ? [255, 150, 60].map(v => v * torchK) : [255, 214, 130].map(v => v * lampK);
          r += (c[0] - r) * lampK; g += (c[1] - g) * lampK; b += (c[2] - b) * lampK; e = .8 * lampK;
        }
      } else if (cls === CLS.c || cls === CLS.r || cls === CLS.e) {
        if (cover > 0) { const m = Math.min(1, cover * (cls === CLS.c ? .8 + .4 * h : .5 + .4 * h)); r += (snowC[0] - r) * m; g += (snowC[1] - g) * m; b += (snowC[2] - b) * m; }
      } else if (cls === CLS.o) {   // snow settles on the roofs
        if (cover > .05 && h < cover * 1.1) { const m = Math.min(1, cover * 1.2); r += (snowC[0] - r) * m; g += (snowC[1] - g) * m; b += (snowC[2] - b) * m; }
      } else if (cls === CLS.m) {
        if (wi > .3 && h < (wi - .3) * .45) { r = snowC[0] * .85; g = snowC[1] * .87; b = snowC[2] * .9; }
      } else if (cls === CLS.w) {
        const ripple = Math.sin(T*1.55 + x*.06/sx + y*1.94/sy + h*1.7);
        const sheen = 1 + .32*W.smooth(.62,1,ripple);
        r *= sheen; g *= sheen; b *= sheen;
        if (ripple > .89 && h > .56) gl = gi.get('-');
      } else if (cls === CLS.L) {
        // lit windows: most at dusk, fewer late at night; each one switches on and off now and then
        const on = W.hash(i, Math.floor(T / 240 + h * 9)) < .72 * late;
        if (lightOn > .05 && on) {
          const f = (.85 + .15 * Math.sin(T * 7 + h * 30)) * lightOn;
          const c = h < .5 ? [255, 200, 90] : [255, 233, 160];
          r += (c[0] * f - r) * lightOn; g += (c[1] * f - g) * lightOn; b += (c[2] * f - b) * lightOn; e = .5 * lightOn;
        }
      }
      if (!e) {
        const f = fireAt(x, y);
        if (f > 0) { r = r * (1 + f * 1.4) + f * 60; g = g * (1 + f * .8) + f * 28; b = b * (1 + f * .25) + f * 6; }
        lp = lampK ? LAMP[i] * lampK + TORCH[i] * torchK : 0;
        if (lp > 0) { r = r * (1 + lp * 1.6) + lp * 120; g = g * (1 + lp * 1.1) + lp * 80; b = b * (1 + lp * .3) + lp * 22; }
        const q = fogAt(x, y);
        if (q > 0) { const m = Math.min(.92, q); r += (fogCol[0] - r) * m; g += (fogCol[1] - g) * m; b += (fogCol[2] - b) * m; }
      }
      if (!e) {
        const lum = .24*r + .62*g + .14*b;
        const colour = cls === CLS.t || cls === CLS.c || cls === CLS.g || cls === CLS.o ? .18 : .07;
        r += (r-lum)*colour;
        g += (g-lum)*colour;
        b += (b-lum)*colour;
        if (cls === CLS.w) { r *= .68; g *= 1.04; b *= 1.04; }
        r += (lum*.87-r)*cool;
        g += (lum*1.02-g)*cool;
        b += (lum*1.21-b)*cool;
        const m = mist[i];
        const airK = far[i] + (m ? m * haze * (.26 + .9 * tileAt(x*.43/sx+S.fogShift, y*1.14/sy-130)) : 0);
        const z = Math.min(.88, airK);
        r += (air[0]-r)*z;
        g += (air[1]-g)*z;
        b += (air[2]-b)*z;
        r *= 1 - .17 * veil;
        g += 9 * veil;
        b += 26 * veil;
        if (cls === CLS.r || cls === CLS.e) {
          r *= 1.17; g *= 1.08; b *= .96;
        }
      }
      glyph[i] = gl;
      fg[j] = r; fg[j + 1] = g; fg[j + 2] = b;
      const bk = cls === CLS.m && y < rows*.22 ? .78 : cover > 0 && (cls <= CLS.r || cls === CLS.e) ? Math.max(bgK, cover * .32) : bgK;   // snow lights up the ground between glyphs
      bg[j] = r * bk; bg[j + 1] = g * bk; bg[j + 2] = b * bk;
      if (Math.abs(bend) < .12) {
        const contrast = Math.abs(bend)/.12;
        fg[j] = bg[j]+(r-bg[j])*contrast;
        fg[j+1] = bg[j+1]+(g-bg[j+1])*contrast;
        fg[j+2] = bg[j+2]+(b-bg[j+2])*contrast;
      }
      glow[j] = r * e + lp * 46; glow[j + 1] = g * e + lp * 30; glow[j + 2] = b * e + lp * 8;   // lamplight blooms a little
    }
  }

  // Trees sway: each canopy row slides a cell or two downwind and back, more near the top of the tree
  function swayPass() {
    const { T, wind } = S, str = wind.strength;
    if (str < .12) return;
    for (const [y, x0, x1] of spans) {
      const base = x0 - 4;
      for (let x = x0 - 4; x <= x1 + 4; x++) {
        const xi = Math.min(cols - 1, Math.max(0, x)), i = xi + y * cols, j = i * 3, q = x - base, qj = q * 3;
        rowG[q] = glyph[i]; rowT[q] = CL[i] === CLS.t ? 1 : 0;
        rowF[qj] = fg[j]; rowF[qj + 1] = fg[j + 1]; rowF[qj + 2] = fg[j + 2];
        rowB[qj] = bg[j]; rowB[qj + 1] = bg[j + 1]; rowB[qj + 2] = bg[j + 2];
        rowW[qj] = glow[j]; rowW[qj + 1] = glow[j + 1]; rowW[qj + 2] = glow[j + 2];
      }
      for (let x = x0; x <= x1; x++) {
        const i = x + y * cols;
        let hgt = SWH[i];
        if (!hgt) for (let k = 1; k <= 4 && !hgt; k++) hgt = Math.max(x - k >= 0 ? SWH[i - k] : 0, x + k < cols ? SWH[i + k] : 0);
        if (!hgt) continue;
        const gust = GUST[(x + ROWOFF[y]) % GUST.length];
        const lean = S.breeze * (.74 + gust*.54) + Math.sin(T*1.33 + x*.03/sx)*str*.43;
        const d = W.clamp(Math.round(lean * hgt * 1.6 * sx), -4, 4);
        if (!d) continue;
        const q = x - base, qs = q - d;
        if (qs < 0 || qs >= rowG.length || (!rowT[q] && !rowT[qs])) continue;
        const j = i * 3, qj = qs * 3;
        glyph[i] = rowG[qs];
        fg[j] = rowF[qj]; fg[j + 1] = rowF[qj + 1]; fg[j + 2] = rowF[qj + 2];
        bg[j] = rowB[qj]; bg[j + 1] = rowB[qj + 1]; bg[j + 2] = rowB[qj + 2];
        glow[j] = rowW[qj]; glow[j + 1] = rowW[qj + 1]; glow[j + 2] = rowW[qj + 2];
      }
    }
  }

  // Rain, snow and lightning go over everything
  function weatherPass() {
    const { T, wx, wind } = S;
    const slant = wind.dir * (.15 + wind.strength * .6);
    if (wx.rain > .02) {
      const N = Math.floor(wx.rain * 900 * sx * sy), g = gi.get(Math.abs(slant) < .3 ? '|' : slant > 0 ? '\\' : '/');
      const c = mix3([60, 70, 95], [170, 185, 205], S.light);
      for (let k = 0; k < N; k++) {
        const sp = (38 + W.hash(k, 1) * 20) * sy, y0 = W.hash(k, 2) * rows * 1.3;
        const yy = (y0 + T * sp) % (rows * 1.3) - rows * .15;
        const xx = W.hash(k, 3) * cols + yy * slant * 2;
        put(((xx % cols) + cols) % cols, yy, g, c, 0, false);
      }
    }
    if (wx.snow > .02) {
      const N = Math.floor(wx.snow * 700 * sx * sy), c = mix3([150, 160, 185], [240, 244, 250], S.light);
      for (let k = 0; k < N; k++) {
        const sp = (3 + W.hash(k, 4) * 4) * sy, y0 = W.hash(k, 5) * rows;
        const yy = (y0 + T * sp) % rows;
        const xx = W.hash(k, 6) * cols + yy * slant * 3 + Math.sin(T * .8 + k) * 2 * sx;
        put(((xx % cols) + cols) % cols, yy, gi.get(W.hash(k, 7) < .3 ? '*' : '.'), c, 0, false);
      }
    }
    // lightning: a flash and a forked bolt, a few seconds apart in a storm
    if (wx.storm > .5) {
      const slot = Math.floor(T / 7), age = T - slot * 7 - W.hash(slot, 8) * 5;
      if (W.hash(slot, 9) < .55 && age > 0 && age < .35) {
        let x = (60 + W.hash(slot, 10) * (544 - 120)) * sx;
        for (let y = 0; y < eng.horizon + 5; y++) {
          x += (W.hash(slot, y) - .5) * 4 * sx;
          put(x, y, gi.get(W.hash(y, slot) < .5 ? '/' : '\\'), [235, 240, 255], 1.5, false);
        }
        for (let i = 0; i < n * 3; i++) bg[i] += 40 * (1 - age / .35);
      }
    }
  }

  // Terrain light and grass drift more slowly than characters. Spread that
  // work over three ticks, retaining only the clean land beneath the actors.
  // Exact previews, resizes, settings changes and time jumps refresh all rows.
  const layers = [glyph, fg, bg, glow].map(live => ({ live, saved: live.slice(), stride: live.length / rows }));
  let band = 0, refresh = true;
  function frame(realMs) {
    const full = refresh || !S.lastT || Math.abs(realMs/1000 - S.lastT) > .4;
    refresh = false;
    moment(realMs);
    actors.update(S);          // decides where everyone is, and whether the campfire burns (lights the land)
    S.fire = actors.fireLight(S);
    const a = full ? 0 : Math.floor(band*rows/3);
    const b = full ? rows : Math.floor((band+1)*rows/3);
    band = (band+1)%3;
    landPass(a, b);
    for (const { live, saved, stride } of layers) {
      saved.set(live.subarray(a*stride,b*stride),a*stride);
      if (!full) live.set(saved);
    }
    skyPass();
    swayPass();
    actors.draw(S);
    weatherPass();
    grid.draw();
  }

  // ---------- loop ----------
  let loop = 0, last = 0;
  function tick(now) {
    loop = requestAnimationFrame(tick);
    if (now - last < 1000 / FPS) return;
    last = now;
    frame(Date.now() + (settings.offsetMs || 0));
  }
  const resize = () => { refresh = true; grid.layout(); frame(Date.now() + (settings.offsetMs || 0)); };
  addEventListener('resize', resize);
  grid.layout();
  loop = requestAnimationFrame(tick);

  return {
    settings,
    apply(changed) { refresh = true; Object.assign(settings, changed); grid.setGlow(settings.glow ? 1 : .5); },   // fire and windows always glow a little
    frameAt(realMs) { S.lastT = 0; frame(realMs); },   // draw one exact moment (tests, screenshots)
    state: S,
    stop() { cancelAnimationFrame(loop); removeEventListener('resize', resize); },
  };
}
