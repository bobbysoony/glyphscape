// The world's state at a moment: clock, sun, moon, season, weather, wind, festivals.
// Everything here is a pure function of time (plus a seed), so any moment can be rebuilt exactly:
// the wallpaper never stores anything, and a test can ask "what does 3 AM on 1 January look like?".

// ---------- seeded randomness ----------
// hash(a, b) -> 0..1, the same every time for the same inputs
export function hash(a, b = 0) {
  let h = Math.imul(a | 0, 0x27d4eb2d) ^ Math.imul(b | 0, 0x165667b1) ^ 0x5bd1e995;
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39);
  return ((h ^ (h >>> 15)) >>> 0) / 4294967296;
}
// Smooth 1D value noise, -1..1
export function noise1(x, seed = 0) {
  const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
  return (hash(i, seed) * (1 - u) + hash(i + 1, seed) * u) * 2 - 1;
}
// Smooth 2D value noise, 0..1
export function noise2(x, y, seed = 0) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hash(xi + yi * 7919, seed), b = hash(xi + 1 + yi * 7919, seed);
  const c = hash(xi + (yi + 1) * 7919, seed), d = hash(xi + 1 + (yi + 1) * 7919, seed);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
export const lerp = (a, b, t) => a + (b - a) * t;

const DAY_MS = 86400000;
export const CLOCKS = { real: 1, hour: 24, ten: 144, two: 720 };   // world days per real day
const FIXED = { dawn: 6.4, day: 12.5, dusk: 18.6, night: 23.5 };

// World time in ms. Fast clocks run the whole calendar faster too, so seasons and the knight's years go by.
export function worldTime(realMs, clock) {
  const tz = new Date(realMs).getTimezoneOffset() * 60000;
  if (FIXED[clock] !== undefined) return Math.floor((realMs - tz) / DAY_MS) * DAY_MS + FIXED[clock] * 3600000;
  return (realMs - tz) * (CLOCKS[clock] ?? 1);
}

// ---------- calendar ----------
export function calendar(wt) {
  const day = Math.floor(wt / DAY_MS);                      // world day number (local)
  const hour = (wt - day * DAY_MS) / 3600000;
  const d = new Date(day * DAY_MS);
  const year = d.getUTCFullYear(), month = d.getUTCMonth(), date = d.getUTCDate();
  const doy = (Date.UTC(year, month, date) - Date.UTC(year, 0, 1)) / DAY_MS;
  return { day, hour, year, month, date, doy };
}

// 0 spring, 1 summer, 2 autumn, 3 winter, with a soft blend between neighbours.
// Returns weights for each season (they add up to 1).
export function seasonWeights(doy) {
  const centres = [105, 196, 288, 15];       // mid April, mid July, mid October, mid January
  const w = centres.map(c => {
    let d = Math.abs(doy - c); d = Math.min(d, 365 - d);
    return clamp(1 - (d - 30) / 32);           // full for a month either side, then a month to fade
  });
  const s = w.reduce((a, b) => a + b, 0) || 1;
  return w.map(v => v / s);
}

// ---------- sun and moon ----------
// Day length follows a London-ish year: ~8 h in December, ~16.5 h in June.
export function sun(hour, doy) {
  const len = 12 + 4.3 * Math.cos(2 * Math.PI * (doy - 172) / 365.25);
  const noon = doy > 88 && doy < 300 ? 13 : 12;   // clocks go forward in summer, so the sun peaks an hour later
  const rise = noon - len / 2, set = noon + len / 2;
  const peak = .45 + .4 * (len - 8) / 8.5;
  let alt, s;
  if (hour >= rise && hour <= set) { s = (hour - rise) / len; alt = Math.sin(Math.PI * s) * peak; }
  else {
    const n = ((hour - set) + 24) % 24 / (24 - len);
    s = -1; alt = -Math.sin(Math.PI * n) * .6;
  }
  // how much daylight there is: 0 deep night, 1 full day. Twilight is the stretch around the horizon.
  const light = smooth(-.14, .18, alt);
  // dawn/dusk glow: strongest with the sun just at the horizon
  const golden = clamp(1 - Math.abs(alt + .02) / .16) * (light > 0 ? 1 : 0);
  return { alt, s, rise, set, light, golden, morning: hour < noon };
}

// Moon phase 0..1 (0 new, .5 full) from a known new moon (6 Jan 2000, 18:14 UTC)
export function moonPhase(wt) {
  return (((wt - 947182440000) / DAY_MS / 29.530588) % 1 + 1) % 1;
}
// The moon runs about 50 minutes behind each day: full moon rises at sunset, new moon with the sun.
export function moonArc(hour, phase) {
  const rise = (6 + phase * 24.8) % 24;
  const s = ((hour - rise + 24) % 24) / 12.4;
  return s <= 1 ? { s, alt: Math.sin(Math.PI * s) } : null;
}

// ---------- weather ----------
// The sky changes in 4-hour blocks; each block is seeded by its number, so a given hour always has the same weather.
const KINDS = ['clear', 'cloudy', 'rain', 'storm', 'snow', 'fog'];
const ODDS = [   // per season: clear, cloudy, rain, storm, snow, fog
  [.34, .3, .22, .05, .0, .09],
  [.52, .24, .1, .09, .0, .05],
  [.26, .3, .24, .06, .0, .14],
  [.24, .28, .12, .02, .22, .12],
];
export function blockWeather(block, seasonW, forced) {
  if (forced && forced !== 'auto') return forced;
  const odds = ODDS[0].map((_, k) => seasonW.reduce((a, w, s) => a + w * ODDS[s][k], 0));
  // weather sticks around: half the time a block repeats the one before
  if (block > 0 && hash(block, 77) < .45) return blockWeather(block - 1, seasonW);
  let r = hash(block, 13);
  for (let k = 0; k < KINDS.length; k++) { r -= odds[k]; if (r <= 0) return KINDS[k]; }
  return 'clear';
}
const AMOUNTS = {   // cloud, rain, snow, fog, storm
  clear: [.08, 0, 0, 0, 0], cloudy: [.55, 0, 0, 0, 0], rain: [.8, .7, 0, .05, 0],
  storm: [.95, 1, 0, .05, 1], snow: [.75, 0, .8, .1, 0], fog: [.3, 0, 0, 1, 0],
};
export function weather(wt, seasonW, forced) {
  const hours = wt / 3600000, block = Math.floor(hours / 4), f = hours / 4 - block;
  const now = AMOUNTS[blockWeather(block, seasonW, forced)], prev = AMOUNTS[blockWeather(block - 1, seasonW, forced)];
  const k = smooth(0, .3, f);                     // first ~70 minutes of a block blend over from the last one
  const [cloud, rain, snow, fog, storm] = now.map((v, i) => lerp(prev[i], v, k));
  // snow lying on the ground: what fell in the last 3 days, melting slower in deep winter
  let cover = 0;
  for (let b = 1; b <= 18; b++) cover += AMOUNTS[blockWeather(block - b, seasonW, forced)][2] * .32 * Math.pow(.86 + seasonW[3] * .1, b);
  cover = clamp(cover + snow * .25) * clamp(seasonW[3] * 1.4 + .1);
  return { kind: blockWeather(block, seasonW, forced), cloud, rain, snow, fog, storm, cover };
}

// ---------- wind ----------
// One shared wind: a slow drift that sometimes swings round, plus gusts. Uses real seconds,
// so it moves at a natural pace whatever the clock speed. Returns -1..1 (sign = direction).
export function wind(realSec, extra = 0) {
  const drift = noise1(realSec / 600, 3) * .8 + noise1(realSec / 140, 4) * .35;
  const gust = Math.max(0, noise1(realSec / 9, 5)) * .45;
  const dir = drift >= 0 ? 1 : -1;
  const strength = clamp(Math.abs(drift) * .9 + gust + extra * .5 + .08);
  return { dir, strength, gust };
}

// ---------- festivals ----------
// A castle festival every few weeks (2 days), plus New Year's Eve and Day.
export function festival(cal) {
  if ((cal.month === 11 && cal.date === 31) || (cal.month === 0 && cal.date === 1)) return true;
  return hash(cal.day, 31) < .06 || hash(cal.day - 1, 31) < .06;
}
