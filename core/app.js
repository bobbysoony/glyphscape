// Everything a full-screen shell needs, shared by the Wallpaper Engine wallpaper and the
// GitHub Pages demo: load presets or the user's own image, and turn settings into renderer options.
// The shells only feed settings in, so the core never knows which one it's running in.
import { createRenderer, loadFont } from './renderer.js';
import { parseArt } from './art.js';
import { fileToArt } from './convert.js';
import { createWatcher, WATCHER_DEFAULTS } from './watcher/scene.js';

export const DEFAULTS = {
  preset: 'the-watcher', image: '', detail: 120,
  style: 'full', glyphs: 'chars', animation: 'none', speed: 1,
  glow: false, scanlines: false, ripple: true,
  ...WATCHER_DEFAULTS, glow: false,   // the living scene's own settings (clock, weather, season, traffic, events)
};
const SCENE_KEYS = Object.keys(WATCHER_DEFAULTS);

export async function createApp({ root, canvas, glow, scanlines }) {
  await loadFont(new URL('fonts/JetBrainsMono-Regular.woff2', root));
  const manifestUrl = new URL('art/index.json', root);
  let manifestText = await (await fetch(manifestUrl, { cache: 'no-store' })).text();
  let manifest = JSON.parse(manifestText);
  const renderer = createRenderer(canvas, { glow });
  const settings = { ...DEFAULTS };
  let loaded = null;   // which preset/image/detail the current art came from
  let watcher = null, sceneCanvas = null;   // the living scene, when a preset is one (it draws with WebGL on its own canvas)
  const presetEntry = () => {
    const id = settings.preset === 'latest' ? manifest.latest : settings.preset;
    return manifest.presets.find(p => p.id === id) ?? manifest.presets[0];
  };

  async function loadArt() {
    if (settings.image) {
      let src;
      try { src = await (await fetch(settings.image)).blob(); }
      catch { src = new Image(); src.src = settings.image; await src.decode(); }   // if WE blocks fetch outside the wallpaper folder, fall back to a still image
      return parseArt(await fileToArt(src, Math.max(1, Math.round(settings.detail) || 1), settings.image));   // converted at the detail size, so it fits the grid
    }
    // 'latest' is whatever the editor saved last (the manifest names it); before any save it's the first preset
    const entry = presetEntry();
    return parseArt(await (await fetch(new URL(`art/${entry.file}`, root))).json());
  }

  async function apply(changed) {
    Object.assign(settings, changed);
    const scene = !settings.image && presetEntry().scene;
    for (const el of [canvas, glow]) if (el) el.hidden = !!scene;
    if (scene) {
      if (!watcher) {
        sceneCanvas = Object.assign(document.createElement('canvas'), { className: 'stage' });
        canvas.after(sceneCanvas);
        watcher = await createWatcher({ root, canvas: sceneCanvas });
      }
      watcher.apply(Object.fromEntries(SCENE_KEYS.map(k => [k, settings[k]])));
      if (scanlines) scanlines.hidden = !settings.scanlines;
      loaded = null;
      return;
    }
    if (watcher) { watcher.stop(); sceneCanvas.remove(); watcher = null; }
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
