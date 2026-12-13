// In-browser image -> art, for "use your own image" and the editor.
// Same method as tools/convert.py: glyph from dithered brightness, colour from the cell's hue.
// The Python tool does the heavier version (GIF frames, a proper shared palette); this one
// quantises colour to 4 levels per channel, which is plenty once the glyph carries brightness.

export const RAMP = ' .:-=+*#%@';     // Paul Bourke's 10-step ramp, dark to light
const KEYS = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
export const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => v / 16 - 0.5);

// Ramp glyph for a brightness 0..1 (the editor's colour brush uses this)
export const glyphFor = lum => RAMP[Math.min(RAMP.length - 1, Math.max(0, Math.round(lum * (RAMP.length - 1))))];

// Blob (a File, or a fetched file) or an <img> -> scene JSON for parseArt.
// Animated GIF/WebP/PNG frames come through WebCodecs' ImageDecoder, which Wallpaper Engine's
// Chromium has (capability test). Drawing an <img> to a canvas only ever gives the first frame.
export async function fileToArt(blob, cols, name = 'my image') {
  const type = blob.type || guessType(name);
  if (blob instanceof Blob && typeof ImageDecoder !== 'undefined' && await ImageDecoder.isTypeSupported(type)) {
    const dec = new ImageDecoder({ data: blob.stream(), type });
    await dec.tracks.ready;
    const count = dec.tracks.selectedTrack?.frameCount ?? 1;
    const frames = [];
    for (let i = 0; i < count; i++) {
      const { image } = await dec.decode({ frameIndex: i });
      // duration is in microseconds; browsers play GIF delays under 20 ms as 100 ms, so do the same
      const ms = image.duration >= 20000 ? image.duration / 1000 : 100;
      frames.push({ ...readPixels(image, image.displayWidth, image.displayHeight, cols), ms });
      image.close();
    }
    dec.close();
    return pixelsToArt(frames, cols, frames[0].rows, name);
  }
  // shortcut: without ImageDecoder (older Firefox/Safari), or from an <img>, animated images show their first frame only
  const img = await createImageBitmap(blob);
  return pixelsToArt([readPixels(img, img.width, img.height, cols)], cols, Math.round(img.height / img.width * cols / 2) || 1, name);
}

const guessType = name => ({ gif: 'image/gif', png: 'image/png', webp: 'image/webp', jpg: 'image/jpeg', jpeg: 'image/jpeg' })[name.split('.').pop().toLowerCase()] ?? 'image/png';

function readPixels(src, w, h, cols) {
  const rows = Math.max(1, Math.round(h / w * cols / 2));   // cells are twice as tall as wide
  const c = new OffscreenCanvas(cols, rows);
  const ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(src, 0, 0, cols, rows);
  return { data: ctx.getImageData(0, 0, cols, rows).data, rows };
}

// frames: [{ data: RGBA pixels, ms }]. Split out from fileToArt so it runs in Node tests without a canvas.
// All frames share one palette and one brightness stretch, so nothing flickers between frames.
export function pixelsToArt(frames, cols, rows, name) {
  const n = cols * rows;
  const lums = frames.map(({ data }) => {
    const lum = new Float32Array(n);
    for (let i = 0; i < n; i++) lum[i] = (0.2126 * data[i * 4] + 0.7152 * data[i * 4 + 1] + 0.0722 * data[i * 4 + 2]) / 255;
    return lum;
  });
  // Stretch brightness between the 2nd and 99.5th percentile; the floor keeps near-black as spaces
  const sorted = Float32Array.from(lums.flatMap(l => [...l])).sort();
  const lo = Math.max(sorted[Math.floor(sorted.length * 0.02)], 0.06), hi = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.995))];
  const steps = RAMP.length - 1;
  const palette = {}, keyOf = new Map();
  const out = frames.map(({ data, ms }, f) => {
    const lum = lums[f], chars = [], fg = [];
    for (let y = 0; y < rows; y++) {
      let cRow = '', fRow = '';
      for (let x = 0; x < cols; x++) {
        const i = x + y * cols;
        const l = Math.min(1, Math.max(0, (lum[i] - lo) / Math.max(hi - lo, 1e-6)));
        const g = Math.min(steps, Math.max(0, Math.floor(l * steps + 0.5 + BAYER4[(y % 4) * 4 + x % 4])));
        if (g === 0) { cRow += ' '; fRow += ' '; continue; }
        // Full-brightness hue: the glyph already shows how dark the cell is
        const r = data[i * 4], gr = data[i * 4 + 1], b = data[i * 4 + 2], peak = Math.max(r, gr, b, 1);
        const hex = '#' + [r, gr, b].map(v => (Math.round(v / peak * 3) * 85).toString(16).padStart(2, '0')).join('');
        if (!keyOf.has(hex)) { const k = KEYS[keyOf.size]; keyOf.set(hex, k); palette[k] = hex; }   // at most 37 hues, KEYS has 62
        cRow += RAMP[g]; fRow += keyOf.get(hex);
      }
      chars.push(cRow); fg.push(fRow);
    }
    return { ms: ms ?? 100, chars, fg };
  });
  const art = { name, bg: '#05070f', palette };
  return out.length > 1 ? { ...art, frames: out } : { ...art, chars: out[0].chars, fg: out[0].fg };
}
