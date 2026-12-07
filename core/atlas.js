// Glyph atlas: every glyph pre-drawn once in every palette colour.
// Row = colour, column = glyph. Drawing a cell is then one drawImage copy,
// with no fillText and no fillStyle change per cell.

export function buildAtlas(charset, colours, font, cellW, cellH) {
  const atlas = document.createElement('canvas');
  atlas.width = charset.length * cellW;
  atlas.height = colours.length * cellH;
  const ctx = atlas.getContext('2d');
  ctx.font = font;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  colours.forEach((colour, row) => {
    ctx.fillStyle = colour;
    charset.forEach((ch, col) => ctx.fillText(ch, col * cellW + cellW / 2, row * cellH + cellH / 2));
  });
  return atlas;
}
