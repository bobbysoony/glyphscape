import { createApp } from '../core/app.js';

// Paths are relative to this file. build.py rewrites '../' to './' for the flat dist folder.
const ROOT = new URL('../', import.meta.url);
let app = null, pending = {};

// Wallpaper Engine property keys -> app settings. Combos, sliders and bools all arrive as { value }.
const KEYS = ['preset', 'detail', 'style', 'glyphs', 'animation', 'speed', 'glow', 'scanlines', 'ripple', 'quality', 'clock', 'weather', 'season', 'traffic', 'events'];

// Wallpaper Engine calls this once with every property, then with only the changed ones.
// It must be set at top level (not in onload) so the first call isn't missed.
window.wallpaperPropertyListener = {
  applyUserProperties(props) {
    const changed = {};
    for (const k of KEYS) if (props[k]) changed[k] = props[k].value;
    // A file property gives a bare path; empty means the user cleared it
    for (const key of ['image', 'video']) {
      if (props[key]) changed[key] = props[key].value ? 'file:///' + props[key].value.replaceAll('%', '%25').replaceAll('#', '%23') : '';
    }
    if (app) app.apply(changed).catch(showError);
    else Object.assign(pending, changed);
  },
};

// When the wallpaper's own files change (a rebuild, or an update copied in), build.py bumps version.json:
// reload so the change shows up without touching Wallpaper Engine. WE keeps the settings across a reload.
async function watchForUpdates() {
  const url = new URL('version.json', import.meta.url);
  const read = () => fetch(url, { cache: 'no-store' }).then(r => r.ok ? r.text() : '').catch(() => '');
  const first = await read();
  setInterval(async () => { const now = await read(); if (now && now !== first) location.reload(); }, 3000);
}

function showError(err) {
  document.body.insertAdjacentHTML('beforeend', `<pre class="error">${err.stack ?? err}</pre>`);
  console.error(err);
}

createApp({
  root: ROOT, initial: pending,
  canvas: document.getElementById('screen'),
  glow: document.getElementById('glow'),
  scanlines: document.getElementById('scanlines'),
}).then(a => {
  app = a;
  setInterval(app.refresh, 2000);   // picks up 'Save to wallpaper' from the editor within 2 s
  watchForUpdates();
  return app.apply(pending);
}).catch(showError);
