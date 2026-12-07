// Turns a scene JSON file into flat typed arrays (index = x + y * cols).
// Layers are same-shaped grids: chars (which glyph) and fg (which colour).
// The effect layer joins them in build step 4.

export function parseArt(json) {
  const { chars, fg, palette } = json;
  if (!Array.isArray(chars) || !Array.isArray(fg) || !palette) throw new Error('art needs chars, fg and palette');
  const rows = chars.length;
  const cols = Math.max(...chars.map(r => [...r].length));
  if (fg.length !== rows) throw new Error(`fg has ${fg.length} rows, chars has ${rows}`);

  const keys = Object.keys(palette);
  const colours = keys.map(k => palette[k]);
  const charset = [' '];
  const charIdx = new Uint8Array(cols * rows);
  const colIdx = new Uint8Array(cols * rows);

  for (let y = 0; y < rows; y++) {
    // [...str] splits by code point, so glyphs like '·' count as one cell
    const cRow = [...chars[y]], fRow = [...fg[y]];
    if (fRow.length !== cRow.length) throw new Error(`row ${y}: fg is ${fRow.length} wide, chars is ${cRow.length}`);
    for (let x = 0; x < cRow.length; x++) {
      let ci = charset.indexOf(cRow[x]);
      if (ci < 0) ci = charset.push(cRow[x]) - 1;
      const ki = keys.indexOf(fRow[x]);
      if (ki < 0 && cRow[x] !== ' ') throw new Error(`row ${y} col ${x}: colour key '${fRow[x]}' is not in the palette`);
      charIdx[x + y * cols] = ci;
      colIdx[x + y * cols] = Math.max(ki, 0);
    }
  }
  if (charset.length > 256 || colours.length > 256) throw new Error('max 256 glyphs and 256 colours per artwork');
  return { name: json.name ?? 'untitled', cols, rows, charset, colours, bg: json.bg ?? '#000', charIdx, colIdx };
}
