import { buildAtlas } from './atlas.js';

export const FONT_FAMILY = 'JetBrains Mono';
const LINE_HEIGHT = 1.2;   // cell height in em; with JetBrains Mono (0.6em wide) cells are 2:1
const MAX_DPR = 1.5;       // chunky ASCII gains nothing from full 4K DPR

// Draws an artwork onto a canvas as a grid that is `cols` cells across.
// The art sits centred in the grid; cells outside it stay background.
export function createRenderer(canvas) {
  const ctx = canvas.getContext('2d', { alpha: false });
  let art = null, cols = 120, grid = null;

  function layout() {
    const dpr = Math.min(devicePixelRatio || 1, MAX_DPR);
    canvas.width = Math.round(innerWidth * dpr);
    canvas.height = Math.round(innerHeight * dpr);
    // Measure the real font so cell size matches the glyphs, not a guess
    ctx.font = `100px "${FONT_FAMILY}"`;
    const advance = ctx.measureText('M').width / 100;     // glyph width per 1px of font size
    const cellW = Math.max(2, Math.floor(canvas.width / cols));
    const fontSize = cellW / advance;
    const cellH = Math.round(fontSize * LINE_HEIGHT);
    const rows = Math.floor(canvas.height / cellH);
    const font = `${fontSize}px "${FONT_FAMILY}"`;
    grid = {
      cellW, cellH, rows,
      // centre the grid, and the art inside it (rounded so glyphs land on whole pixels)
      offX: Math.floor((canvas.width - cols * cellW) / 2),
      offY: Math.floor((canvas.height - rows * cellH) / 2),
      artX: Math.floor((cols - art.cols) / 2),
      artY: Math.floor((rows - art.rows) / 2),
      atlas: buildAtlas(art.charset, art.colours, font, cellW, cellH),
    };
  }

  function draw() {
    const { cellW, cellH, rows, offX, offY, artX, artY, atlas } = grid;
    ctx.fillStyle = art.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < art.rows; y++) {
      const gy = y + artY;
      if (gy < 0 || gy >= rows) continue;   // shortcut: art bigger than the grid is cropped, scale it once the converter exists (step 3)
      for (let x = 0; x < art.cols; x++) {
        const gx = x + artX;
        const i = x + y * art.cols;
        const ch = art.charIdx[i];
        if (gx < 0 || gx >= cols || ch === 0) continue;   // index 0 is always space
        ctx.drawImage(atlas, ch * cellW, art.colIdx[i] * cellH, cellW, cellH,
                      offX + gx * cellW, offY + gy * cellH, cellW, cellH);
      }
    }
  }

  function render() { if (art) { layout(); draw(); } }

  return {
    setArt(a) { art = a; render(); },
    setCols(c) { cols = Math.max(20, Math.round(c)); render(); },
    render,
  };
}

// Load the bundled font before measuring, otherwise the cell size comes from a fallback font.
export async function loadFont(url) {
  const face = new FontFace(FONT_FAMILY, `url("${url}")`);
  document.fonts.add(await face.load());
}
