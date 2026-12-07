// Per-cell effects and global animations. Everything here is a pure function of
// (art, frame, time, options), so it runs the same in the wallpaper, the demo, the editor and Node tests.
//
// compose() fills a display buffer: which glyph and which atlas colour row each cell shows right now.
// The renderer diffs that buffer against what's on screen and redraws only the cells that changed.

export const SHADES = 3;                  // atlas rows per colour: 0 normal, 1 dim, 2 bright
const NORMAL = 0, DIM = 1, BRIGHT = 2;
export const EXTRA_GLYPHS = ['█'];         // typewriter cursor
export const RAIN_COLOUR = '#6dff8e';      // added to every palette for the Matrix rain

// Built-in effects for fx keys an artwork doesn't define itself
export const DEFAULT_EFFECTS = {
  g: { type: 'sway', chars: ",'`/", speed: 1.2 },     // grass
  t: { type: 'sway', chars: '({|})', speed: 0.5 },    // tree
  s: { type: 'twinkle', chars: '+*.', speed: 1 },     // star
  w: { type: 'ripple', chars: '~-=~', speed: 1 },     // water
};
export const ANIMATIONS = ['none', 'typewriter', 'rain', 'glitch', 'wave'];

// Cheap stable hash of a cell (and an optional third number) to 0..1, for per-cell variety
export function hash(x, y, z = 0) {
  let h = (x * 374761393 + y * 668265263 + z * 2147483647) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

// t is seconds since the art started (already scaled by speed), frame is the flipbook frame index.
// opts: { anim, fx (false = show the art without its effects), ripples: [{ x, y, t }] in art cells }
export function compose(art, frame, t, opts, out) {
  const f = art.frames[frame];
  const { cols, rows, fxIdx, effects } = art;
  const anim = opts.anim ?? 'none';
  const glyphs = art.charset.length - 1;
  const rain = art.colours.length - 1;
  const cursor = art.charset.indexOf('█');

  // Glitch: every 4 s, for a quarter second, some rows slip sideways
  const gCycle = Math.floor(t / 4), glitching = anim === 'glitch' && t % 4 > 3.75;

  for (let y = 0; y < rows; y++) {
    const slip = glitching && hash(y, gCycle) < 0.3 ? Math.round((hash(y, gCycle, 1) - 0.5) * 10) : 0;
    for (let x = 0; x < cols; x++) {
      const i = x + y * cols;
      const sx = x + slip;
      const src = sx >= 0 && sx < cols ? sx + y * cols : i;
      let ch = slip && (sx < 0 || sx >= cols) ? 0 : f.charIdx[src];
      let col = f.colIdx[src], shade = slip ? BRIGHT : NORMAL;

      const e = opts.fx !== false && fxIdx[i] && effects[fxIdx[i] - 1];
      if (e && ch !== 0 && e.chars.length) {
        const h = hash(x, y), n = e.chars.length;
        if (e.type === 'sway') {
          // a gust travels left to right, so neighbouring blades lean together
          const v = Math.sin(x * 0.25 - t * e.speed * 3 + h * 1.5);
          ch = e.chars[Math.min(n - 1, Math.floor((v + 1) / 2 * n))];
        } else if (e.type === 'twinkle') {
          const p = (t * e.speed * 0.35 + h * 7) % 1;    // each star on its own clock
          if (p < 0.06) { ch = e.chars[Math.floor(p / 0.06 * n)]; shade = BRIGHT; }
          else if (p < 0.12) shade = DIM;
        } else if (e.type === 'ripple') {
          const v = Math.sin(x * 0.45 + y * 1.7 - t * e.speed * 2.5 + h);
          ch = e.chars[Math.min(n - 1, Math.floor((v + 1) / 2 * n))];
          shade = v > 0.8 ? BRIGHT : v < -0.6 ? DIM : NORMAL;
        }
      }

      if (anim === 'wave' && ch !== 0) {
        const v = Math.sin((x * 0.5 + y) * 0.18 - t * 2);
        shade = v > 0.75 ? BRIGHT : v < -0.75 ? DIM : shade;
      }

      if (opts.ripples) for (const r of opts.ripples) {
        const d = Math.hypot(x - r.x, (y - r.y) * 2);    // *2: cells are twice as tall as wide
        if (Math.abs(d - (t - r.t) * 25) < 1.5 && ch !== 0) shade = BRIGHT;
      }

      if (anim === 'typewriter') {
        const typed = t * cols * rows / 5;               // whole artwork typed in 5 s
        if (i > typed) ch = 0;
        else if (i === Math.floor(typed)) { ch = cursor; shade = BRIGHT; }
      } else if (anim === 'rain') {
        const head = (t - hash(x, 7) * 2.5) * rows / 1.5; // each column starts within 2.5 s, falls in 1.5 s
        if (y > head) ch = 0;
        else if (y > head - 6) {
          ch = 1 + Math.floor(hash(x, y, Math.floor(t * 12)) * glyphs);
          col = rain;
          shade = y > head - 1 ? BRIGHT : y < head - 4 ? DIM : NORMAL;
        }
      }

      out.charIdx[i] = ch;
      out.colIdx[i] = col * SHADES + shade;
    }
  }
  return out;
}
