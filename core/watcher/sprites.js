// Sprites baked by tools/watcher/bake_sprites.py: each one at several sizes (u = how tall a person
// is at that distance, in rows), each size with its animation frames.
const MIRROR = { '/': '\\', '\\': '/', '(': ')', ')': '(', '[': ']', ']': '[', '{': '}', '}': '{', '<': '>', '>': '<' };

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

// JSON -> flat lists of cells, ready to stamp. Frames face right; `flip` mirrors them at draw time.
export function loadSprites(json, glyphIndex) {
  const out = {};
  for (const [name, variants] of Object.entries(json)) {
    out[name] = variants.map(v => ({
      u: v.u,
      frames: v.frames.map(f => {
        const cells = [];
        f.rows.forEach((row, r) => [...row].forEach((ch, c) => {
          if (ch === ' ') return;
          const k = f.keys[r][c];
          cells.push({ dx: c - f.ax, dy: r - f.ay, g: glyphIndex.get(ch) ?? 0, gm: glyphIndex.get(MIRROR[ch] ?? ch) ?? 0, col: rgb(f.pal[k]), emit: f.emit[r]?.[c] === 'x' });
        }));
        return { w: f.w, h: f.h, ax: f.ax, ay: f.ay, cells };
      }),
    }));
  }
  return out;
}

// The size closest to u (sprites drawn too big or small by up to ~20% still read fine)
export function pick(sprites, name, u) {
  const vs = sprites[name];
  if (!vs) return null;
  let best = vs[0];
  for (const v of vs) if (Math.abs(v.u - u) < Math.abs(best.u - u)) best = v;
  return best;
}
