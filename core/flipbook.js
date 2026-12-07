// Flipbook timing and frame diffing. Pure functions, no canvas, so they test in Node.

// Which frame is showing `ms` milliseconds after the animation started. Loops forever.
export function frameAt(frames, ms) {
  const total = frames.reduce((sum, f) => sum + f.ms, 0);
  let t = ms % total;   // static art has ms = Infinity, so t = ms and frame 0 is returned
  for (let i = 0; i < frames.length; i++) {
    if (t < frames[i].ms) return i;
    t -= frames[i].ms;
  }
  return frames.length - 1;
}

// Cell indexes whose glyph or colour differs between two buffers ({ charIdx, colIdx }).
// These are the only cells that need redrawing.
export function changedCells(a, b) {
  const out = [];
  for (let i = 0; i < a.charIdx.length; i++) {
    if (a.charIdx[i] !== b.charIdx[i] || a.colIdx[i] !== b.colIdx[i]) out.push(i);
  }
  return out;
}
