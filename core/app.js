// Everything a full-screen shell needs, shared by the Wallpaper Engine wallpaper and the
// GitHub Pages demo: load presets or the user's own image, and turn settings into renderer options.
// The shells only feed settings in, so the core never knows which one it's running in.
import { createRenderer, loadFont } from './renderer.js';
import { parseArt } from './art.js';
import { fileToArt } from './convert.js';

export const DEFAULTS = {
  preset: 'mountain-night', image: '', detail: 120,
  style: 'full', glyphs: 'chars', animation: 'none', speed: 1,
  glow: false, scanlines: false, ripple: true,
};

export async function createApp({ root, canvas, glow, scanlines }) {
  await loadFont(new URL('fonts/JetBrainsMono-Regular.woff2', root));
  const manifestUrl = new URL('art/index.json', root);
  let manifestText = await (await fetch(manifestUrl, { cache: 'no-store' })).text();
  let manifest = JSON.parse(manifestText);
  const renderer = createRenderer(canvas, { glow });
  const settings = { ...DEFAULTS };
  let loaded = null;   // which preset/image/detail the current art came from

  async function loadArt() {
    if (settings.image) {
      let src;
      try { src = await (await fetch(settings.image)).blob(); }
      catch { src = new Image(); src.src = settings.image; await src.decode(); }   // if WE blocks fetch outside the wallpaper folder, fall back to a still image
      return parseArt(await fileToArt(src, Math.max(1, Math.round(settings.detail) || 1), settings.image));   // converted at the detail size, so it fits the grid
    }
    // 'latest' is whatever the editor saved last (the manifest names it); before any save it's the first preset
    const id = settings.preset === 'latest' ? manifest.latest : settings.preset;
    const entry = manifest.presets.find(p => p.id === id) ?? manifest.presets[0];
    return parseArt(await (await fetch(new URL(`art/${entry.file}`, root))).json());
  }

  async function apply(changed) {
    Object.assign(settings, changed);
    renderer.setOptions({ style: settings.style, mode: settings.glyphs, anim: settings.animation, speed: settings.speed, glow: settings.glow });
    if (scanlines) scanlines.hidden = !settings.scanlines;
    renderer.setCols(settings.detail);
    const want = settings.image ? `${settings.image}@${settings.detail}` : settings.preset;
    if (want !== loaded) {
      loaded = want;
      try { renderer.setArt(await loadArt()); }
      catch (err) { if (settings.image) { console.error('could not load image', err); settings.image = ''; return apply({}); } throw err; }
    }
  }

  // The editor rewrites art/index.json on every save, so a changed manifest means new art: reload it.
  async function refresh() {
    try {
      const text = await (await fetch(manifestUrl, { cache: 'no-store' })).text();
      if (text === manifestText) return;
      manifest = JSON.parse(text);
      manifestText = text;
      loaded = null;
      await apply({});
    } catch (err) { console.error('could not reload art', err); }   // e.g. caught mid-write; the next check retries
  }

  addEventListener('resize', renderer.render);
  // Mouse clicks reach web wallpapers (tested), so a click sends a ripple out
  addEventListener('pointerdown', e => { if (settings.ripple) renderer.ripple(e.clientX, e.clientY); });
  await apply({});
  return { apply, refresh, settings, presets: manifest.presets };
}
