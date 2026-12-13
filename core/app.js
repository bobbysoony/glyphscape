import { liveVideo } from './video.js';
// Everything a full-screen shell needs, shared by the Wallpaper Engine wallpaper and the
// GitHub Pages demo: load presets or the user's own image, and turn settings into renderer options.
// The shells only feed settings in, so the core never knows which one it's running in.
import { createRenderer, loadFont } from './renderer.js';
import { parseArt } from './art.js';
import { fileToArt } from './convert.js';
import { createWatcher, WATCHER_DEFAULTS } from './watcher/scene.js';

export const DEFAULTS = {
  preset: 'the-watcher', image: '', video: '', detail: 120,
  style: 'full', glyphs: 'chars', animation: 'none', speed: 1,
  scanlines: false, ripple: true,
  ...WATCHER_DEFAULTS, glow: false,   // the living scene's own settings (clock, weather, season, traffic, events)
};
const SCENE_KEYS = Object.keys(WATCHER_DEFAULTS);

export async function createApp({ root, canvas, glow, scanlines, initial = {} }) {
  await loadFont(new URL('fonts/JetBrainsMono-Regular.woff2', root));
  const manifestUrl = new URL('art/index.json', root);
  let manifestText = await (await fetch(manifestUrl, { cache: 'no-store' })).text();
  let manifest = JSON.parse(manifestText);
  const renderer = createRenderer(canvas, { glow });
  const settings = { ...DEFAULTS };
  let loaded = null;   // which preset/image/detail the current art came from
  let watcher = null, loading = null;
  const presetEntry = () => {
    const id = settings.preset === 'latest' ? manifest.latest : settings.preset;
    return manifest.presets.find(p => p.id === id) ?? manifest.presets[0];
  };

  let active;
  async function loadArt(signal) {
    if (settings.video) return liveVideo(settings.video, Math.max(1, Math.round(settings.detail) || 1), signal);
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

  // Keep the current scene visible until its replacement has its own grid and sprites.
  // A setting change during a load must never bring back an obsolete canvas or loop.
  function discard(scene) {
    if (!scene) return;
    scene.instance?.stop();
    scene.canvas.remove();
    if (scene.instance) scene.canvas.getContext('webgl')?.getExtension('WEBGL_lose_context')?.loseContext();
  }

  function cancelLoad() {
    loading?.controller.abort();
    loading = null;
  }

  async function showWatcher() {
    const { quality } = settings;
    if (loading && loading.quality !== quality) cancelLoad();
    if (watcher?.quality !== quality) {
      if (loading) return;   // the in-flight load reads the latest settings on completion
      const target = Object.assign(document.createElement('canvas'), { className: 'stage' });
      target.style.visibility = 'hidden';
      canvas.after(target);
      const next = { canvas: target, quality, controller: new AbortController() };
      loading = next;
      try {
        next.instance = await createWatcher({ root, canvas: target, quality, signal: next.controller.signal });
      } catch (error) {
        discard(next);
        if (next !== loading) return;
        loading = null;
        throw error;
      }
      if (next !== loading) { discard(next); return; }
      discard(watcher);
      watcher = next;
      loading = null;
      target.style.visibility = '';
    }
    watcher.instance.apply(Object.fromEntries(SCENE_KEYS.map(k => [k, settings[k]])));
  }

  async function apply(changed) {
    Object.assign(settings, changed);
    const scene = !settings.video && !settings.image && presetEntry().scene;
    if (scanlines) scanlines.hidden = !settings.scanlines;
    if (scene) {
      active?.abort();
      loaded = null;
      renderer.clear();
      canvas.style.display = 'none';
      if (glow) glow.style.display = 'none';
      return showWatcher();
    }
    cancelLoad();
    discard(watcher);
    watcher = null;
    canvas.style.display = '';
    renderer.setOptions({ style: settings.style, mode: settings.glyphs, anim: settings.animation, speed: settings.speed, glow: settings.glow });
    renderer.setCols(settings.detail);
    const source = settings.video || settings.image;
    const want = source ? JSON.stringify([settings.video, settings.image, settings.detail]) : settings.preset;
    if (want === loaded) return;
    loaded = want;
    active?.abort();
    active = new AbortController();
    const { signal } = active;
    try {
      const art = await loadArt(signal);
      if (!signal.aborted) renderer.setArt(art);
    } catch (err) {
      if (signal.aborted) return;
      if (!source) throw err;
      await apply({ image: '', video: '' });
      throw err;
    }
  }

  // The editor rewrites art/index.json on every save, so a changed manifest means new art: reload it.
  async function refresh() {
    try {
      const text = await (await fetch(manifestUrl, { cache: 'no-store' })).text();
      if (text === manifestText) return;
      manifest = JSON.parse(text);
      manifestText = text;
      if (settings.video || settings.image) return;
      loaded = null;
      await apply({});
    } catch (err) { console.error('could not reload art', err); }   // e.g. caught mid-write; the next check retries
  }

  addEventListener('resize', renderer.render);
  // Mouse clicks reach web wallpapers (tested), so a click sends a ripple out
  addEventListener('pointerdown', e => { if (settings.ripple) renderer.ripple(e.clientX, e.clientY); });
  await apply({ quality: initial.quality ?? WATCHER_DEFAULTS.quality });
  return { apply, refresh, settings, presets: manifest.presets };
}
