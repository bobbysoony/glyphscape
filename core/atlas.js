// Glyph atlas: every glyph pre-drawn once in every palette colour and shade.
// Row = colour * SHADES + shade, column = glyph. Drawing a cell is then one drawImage copy,
// with no fillText and no fillStyle change per cell.
import { SHADES } from './effects.js';

export const STYLES = ['full', 'blue', 'green'];
export const GLYPH_MODES = ['chars', 'led', 'halftone'];

const rgb = hex => {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? [...h].map(c => c + c).join('') : h, 16);
  return [n >> 16 & 255, n >> 8 & 255, n & 255];
};
const css = ([r, g, b]) => `rgb(${r | 0},${g | 0},${b | 0})`;
const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
export const luminance = hex => { const [r, g, b] = rgb(hex); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };

// "Blue glow" and "retro green" swap each colour for a shade of one hue with the same brightness
const MONO = { blue: [[6, 26, 64], [190, 232, 255]], green: [[6, 40, 14], [150, 255, 150]] };
export function styleColour(hex, style) {
  if (!MONO[style]) return rgb(hex);
  const [dark, light] = MONO[style];
  return mix(dark, light, Math.min(1, luminance(hex) * 1.4));
}

export function buildAtlas(charset, colours, font, cellW, cellH, { style = 'full', mode = 'chars' } = {}) {
  const atlas = document.createElement('canvas');
  atlas.width = charset.length * cellW;
  atlas.height = colours.length * SHADES * cellH;
  const ctx = atlas.getContext('2d');
  ctx.font = font;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const ink = mode === 'halftone' ? inkCoverage(charset, font, cellW, cellH) : null;

  colours.forEach((colour, c) => {
    const base = styleColour(colour, style);
    const shades = [base, base.map(v => v * 0.45), mix(base, [255, 255, 255], 0.45)];   // NORMAL, DIM, BRIGHT
    shades.forEach((shade, s) => {
      ctx.fillStyle = css(shade);
      const cy = (c * SHADES + s) * cellH + cellH / 2;
      charset.forEach((ch, g) => {
        const cx = g * cellW + cellW / 2;
        if (mode === 'chars') return ctx.fillText(ch, cx, cy);
        if (ch === ' ') return;
        // LED: every lit cell is the same dot. Halftone: dot area follows the glyph's ink.
        const r = cellW * 0.42 * (ink ? Math.sqrt(ink[g]) : 1);
        ctx.beginPath();
        ctx.arc(cx, cy, Math.max(r, 0.6), 0, Math.PI * 2);
        ctx.fill();
      });
    });
  });
  return atlas;
}

// How much of its cell each glyph covers, 0..1 relative to the inkiest glyph.
// Measured from the real font, so '@' reads darker than '.' whatever the typeface.
function inkCoverage(charset, font, cellW, cellH) {
  const c = document.createElement('canvas');
  c.width = cellW; c.height = cellH;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.font = font; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = '#fff';
  const ink = charset.map(ch => {
    ctx.clearRect(0, 0, cellW, cellH);
    ctx.fillText(ch, cellW / 2, cellH / 2);
    const a = ctx.getImageData(0, 0, cellW, cellH).data;
    let sum = 0;
    for (let i = 3; i < a.length; i += 4) sum += a[i];
    return sum;
  });
  const max = Math.max(...ink) || 1;
  return ink.map(v => v / max);
}
