// Turns a scene JSON file into flat typed arrays (index = x + y * cols).
// Layers are same-shaped grids: chars (which glyph), fg (which colour) and
// fx (which effect, optional). All frames share the palette, the glyph set and the fx layer.
//
// Static art has top-level chars + fg. Animated art has
// frames: [{ ms, chars, fg }, ...] instead, all the same size.
import { DEFAULT_EFFECTS, EXTRA_GLYPHS, RAIN_COLOUR, SHADES } from './effects.js';

export function parseArt(json) {
  const { palette } = json;
  if (!palette) throw new Error('art needs a palette');
  const src = json.frames ?? [{ chars: json.chars, fg: json.fg, ms: Infinity }];
  if (!Array.isArray(src) || !src.length) throw new Error('frames must be a non-empty list');
  for (const [n, f] of src.entries()) {
    if (!Array.isArray(f.chars) || !Array.isArray(f.fg)) throw new Error(`frame ${n} needs chars and fg`);
    if (!(f.ms > 0)) throw new Error(`frame ${n} needs ms > 0`);
  }

  const rows = src[0].chars.length;
  const cols = Math.max(...src[0].chars.map(r => [...r].length));
  const keys = Object.keys(palette);
  const colours = keys.map(k => palette[k]);
  const charset = [' '];   // shared by all frames, so one atlas covers the whole animation
  const glyph = ch => { const i = charset.indexOf(ch); return i < 0 ? charset.push(ch) - 1 : i; };

  const frames = src.map(({ chars, fg, ms }, n) => {
    const at = src.length > 1 ? `frame ${n}: ` : '';
    if (chars.length !== rows) throw new Error(`${at}has ${chars.length} rows, frame 0 has ${rows}`);
    if (fg.length !== rows) throw new Error(`${at}fg has ${fg.length} rows, chars has ${rows}`);
    const charIdx = new Uint8Array(cols * rows);
    const colIdx = new Uint8Array(cols * rows);
    for (let y = 0; y < rows; y++) {
      // [...str] splits by code point, so glyphs like '·' count as one cell
      const cRow = [...chars[y]], fRow = [...fg[y]];
      if (cRow.length > cols) throw new Error(`${at}row ${y} is ${cRow.length} wide, frame 0 is ${cols}`);
      if (fRow.length !== cRow.length) throw new Error(`${at}row ${y}: fg is ${fRow.length} wide, chars is ${cRow.length}`);
      for (let x = 0; x < cRow.length; x++) {
        const ki = keys.indexOf(fRow[x]);
        if (ki < 0 && cRow[x] !== ' ') throw new Error(`${at}row ${y} col ${x}: colour key '${fRow[x]}' is not in the palette`);
        charIdx[x + y * cols] = glyph(cRow[x]);
        colIdx[x + y * cols] = Math.max(ki, 0);
      }
    }
    return { charIdx, colIdx, ms };
  });

  // Effect layer: one key per cell, looked up in the art's own `effects` legend, then the defaults
  const fxIdx = new Uint8Array(cols * rows);   // 0 = no effect, n = effects[n - 1]
  const effects = [];
  if (json.fx) {
    if (json.fx.length !== rows) throw new Error(`fx has ${json.fx.length} rows, chars has ${rows}`);
    const legend = { ...DEFAULT_EFFECTS, ...json.effects };
    const fxKeys = [];
    json.fx.forEach((row, y) => [...row].forEach((k, x) => {
      if (k === ' ' || k === '.' || x >= cols) return;
      const def = legend[k];
      if (!def) throw new Error(`fx row ${y} col ${x}: effect '${k}' is not defined`);
      let e = fxKeys.indexOf(k);
      if (e < 0) {
        e = fxKeys.push(k) - 1;
        effects.push({ type: def.type, speed: def.speed ?? 1, chars: [...(def.chars ?? '')].map(glyph) });
      }
      fxIdx[x + y * cols] = e + 1;
    }));
  }
  EXTRA_GLYPHS.forEach(glyph);
  colours.push(RAIN_COLOUR);

  if (charset.length > 256) throw new Error('max 256 glyphs per artwork');
  if (colours.length * SHADES > 256) throw new Error(`max ${Math.floor(256 / SHADES) - 1} colours per artwork`);
  return { name: json.name ?? 'untitled', cols, rows, charset, colours, bg: json.bg ?? '#000', frames, fxIdx, effects };
}
