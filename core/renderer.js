import { buildAtlas } from './atlas.js';
import { frameAt, changedCells } from './flipbook.js';
import { compose } from './effects.js';

export const FONT_FAMILY = 'JetBrains Mono';
const LINE_HEIGHT = 1.2;   // cell height in em; with JetBrains Mono (0.6em wide) cells are 2:1
const MAX_DPR = 1.5;       // chunky ASCII gains nothing from full 4K DPR
const FPS = 15;            // enough for ASCII motion, and it keeps CPU low behind other windows
const GLOW_SCALE = 4;      // glow is drawn at quarter size, then stretched (blurrier and cheaper)

// Draws an artwork onto a canvas as a grid that is `cols` cells across.
// The art sits centred in the grid; cells outside it stay background.
// `glow` is an optional second canvas layered on top (see stage.css) that gets a blurred copy.
export function createRenderer(canvas, { glow = null } = {}) {
  const ctx = canvas.getContext('2d', { alpha: false });
  const glowCtx = glow?.getContext('2d');
  let art = null, cols = 120, grid = null, atlasKey = '';
  let opts = { style: 'full', mode: 'chars', anim: 'none', speed: 1, glow: false, playing: true };
  let shown = null, next = null, ripples = [];
  let startTime = 0, lastTick = 0, loop = 0;

  function layout() {
    const dpr = Math.min(devicePixelRatio || 1, MAX_DPR);
    canvas.width = Math.round(canvas.clientWidth * dpr);
    canvas.height = Math.round(canvas.clientHeight * dpr);
    // Measure the real font so cell size matches the glyphs, not a guess
    ctx.font = `100px "${FONT_FAMILY}"`;
    const advance = ctx.measureText('M').width / 100;     // glyph width per 1px of font size
    const cellW = Math.max(1, Math.floor(canvas.width / cols));   // past ~1 cell per device pixel the extra columns get cropped
    const fontSize = cellW / advance;
    const cellH = Math.round(fontSize * LINE_HEIGHT);
    const rows = Math.floor(canvas.height / cellH);
    // Rebuilding the atlas is the slow part, so skip it when nothing it depends on changed
    const key = [art.charset.join(''), art.colours.join(), cellW, cellH, opts.style, opts.mode].join('|');
    grid = {
      cellW, cellH, rows,
      // centre the grid, and the art inside it (rounded so glyphs land on whole pixels)
      offX: Math.floor((canvas.width - cols * cellW) / 2),
      offY: Math.floor((canvas.height - rows * cellH) / 2),
      artX: Math.floor((cols - art.cols) / 2),
      artY: Math.floor((rows - art.rows) / 2),
      atlas: key === atlasKey ? grid.atlas : buildAtlas(art.charset, art.colours, `${fontSize}px "${FONT_FAMILY}"`, cellW, cellH, opts),
    };
    atlasKey = key;
    if (glow) { glow.width = Math.ceil(canvas.width / GLOW_SCALE); glow.height = Math.ceil(canvas.height / GLOW_SCALE); }
  }

  // Draws one cell from a display buffer. `clear` paints the background first,
  // which a full redraw skips because it already filled the whole canvas.
  function drawCell(i, buf, clear) {
    const { cellW, cellH, rows, offX, offY, artX, artY, atlas } = grid;
    const gx = (i % art.cols) + artX, gy = Math.floor(i / art.cols) + artY;
    if (gx < 0 || gx >= cols || gy < 0 || gy >= rows) return;   // shortcut: art bigger than the grid is cropped; convert at the detail you use, or add scaling if presets need it
    const px = offX + gx * cellW, py = offY + gy * cellH;
    if (clear) { ctx.fillStyle = art.bg; ctx.fillRect(px, py, cellW, cellH); }
    const ch = buf.charIdx[i];
    if (ch !== 0) ctx.drawImage(atlas, ch * cellW, buf.colIdx[i] * cellH, cellW, cellH, px, py, cellW, cellH);   // index 0 is always space
  }

  function updateGlow() {
    if (!glow || !opts.glow) return;
    glowCtx.clearRect(0, 0, glow.width, glow.height);
    glowCtx.filter = 'blur(2px)';
    glowCtx.drawImage(canvas, 0, 0, glow.width, glow.height);
  }

  // Seconds of animation time; speed scales effects and intros, not flipbook frame durations
  const elapsed = now => (now - startTime) / 1000;

  function composeInto(buf, now) {
    art.sample?.();
    const frame = opts.playing ? frameAt(art.frames, now - startTime) : 0;
    const t = elapsed(now) * opts.speed;
    ripples = ripples.filter(r => t - r.t < 3);
    return compose(art, frame, opts.playing ? t : 1e6, { anim: opts.playing ? opts.anim : 'none', fx: opts.playing, ripples }, buf);
  }

  function draw() {
    composeInto(shown, performance.now());
    ctx.fillStyle = art.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let i = 0; i < art.cols * art.rows; i++) drawCell(i, shown, false);
    updateGlow();
  }

  // Runs on requestAnimationFrame (which Wallpaper Engine throttles and pauses for us),
  // but only does work FPS times a second, and only touches cells that changed.
  function tick(now) {
    loop = requestAnimationFrame(tick);
    if (now - lastTick < 1000 / FPS) return;
    lastTick = now;
    composeInto(next, now);
    const changed = changedCells(shown, next);
    if (!changed.length) return;
    for (const i of changed) drawCell(i, next, true);
    [shown, next] = [next, shown];
    updateGlow();
  }

  function render() { if (art && canvas.clientWidth) { layout(); draw(); } }

  function restart() {
    cancelAnimationFrame(loop);
    startTime = lastTick = performance.now();
    ripples = [];
    render();
    if (opts.playing) loop = requestAnimationFrame(tick);
  }

  return {
    clear() {
      cancelAnimationFrame(loop);
      art = shown = next = grid = null;
      atlasKey = '';
    },
    setArt(a) {
      art = a;
      const n = a.cols * a.rows;
      shown = { charIdx: new Uint8Array(n), colIdx: new Uint8Array(n) };
      next = { charIdx: new Uint8Array(n), colIdx: new Uint8Array(n) };
      restart();
    },
    setCols(c) { cols = Math.max(1, Math.round(c) || 1); render(); },
    // style, mode, anim, speed, glow, playing. A new animation replays from the start.
    setOptions(o) {
      const replay = (o.anim !== undefined && o.anim !== opts.anim) || (o.playing !== undefined && o.playing !== opts.playing);
      opts = { ...opts, ...o };
      if (glow) glow.style.display = opts.glow ? '' : 'none';
      if (!art) return;
      if (replay) restart(); else render();
    },
    // Screen point -> art cell, or null when outside the art. Used by the editor and mouse ripples.
    cellAt(clientX, clientY) {
      if (!grid) return null;
      const r = canvas.getBoundingClientRect();
      const px = (clientX - r.left) * canvas.width / r.width, py = (clientY - r.top) * canvas.height / r.height;
      const x = Math.floor((px - grid.offX) / grid.cellW) - grid.artX, y = Math.floor((py - grid.offY) / grid.cellH) - grid.artY;
      return x >= 0 && y >= 0 && x < art.cols && y < art.rows ? { x, y } : null;
    },
    // Art cell -> its box in client (CSS) pixels. The editor uses it to draw the brush outline.
    cellBox(x, y) {
      if (!grid) return null;
      const r = canvas.getBoundingClientRect(), k = r.width / canvas.width;
      return {
        left: r.left + (grid.offX + (x + grid.artX) * grid.cellW) * k,
        top: r.top + (grid.offY + (y + grid.artY) * grid.cellH) * k,
        width: grid.cellW * k, height: grid.cellH * k,
      };
    },
    ripple(clientX, clientY) {
      const c = this.cellAt(clientX, clientY);
      if (c) ripples.push({ ...c, t: elapsed(performance.now()) * opts.speed });
    },
    render,
  };
}

// Load the bundled font before measuring, otherwise the cell size comes from a fallback font.
export async function loadFont(url) {
  const face = new FontFace(FONT_FAMILY, `url("${url}")`);
  document.fonts.add(await face.load());
}
