import { createApp } from '../core/app.js';

// Paths are relative to this file. build.py rewrites '../' to './' for the flat dist folder.
const ROOT = new URL('../', import.meta.url);
let app = null, pending = {};

// Wallpaper Engine property keys -> app settings. Combos, sliders and bools all arrive as { value }.
const KEYS = ['preset', 'detail', 'style', 'glyphs', 'animation', 'speed', 'glow', 'scanlines', 'ripple'];

// Wallpaper Engine calls this once with every property, then with only the changed ones.
// It must be set at top level (not in onload) so the first call isn't missed.
window.wallpaperPropertyListener = {
  applyUserProperties(props) {
    const changed = {};
    for (const k of KEYS) if (props[k]) changed[k] = props[k].value;
    // A file property gives a bare path; empty means the user cleared it
    if (props.image) changed.image = props.image.value ? 'file:///' + props.image.value : '';
    if (app) app.apply(changed).catch(showError);
    else Object.assign(pending, changed);
  },
};

function showError(err) {
  document.body.insertAdjacentHTML('beforeend', `<pre class="error">${err.stack ?? err}</pre>`);
  console.error(err);
}

createApp({
  root: ROOT,
  canvas: document.getElementById('screen'),
  glow: document.getElementById('glow'),
  scanlines: document.getElementById('scanlines'),
}).then(a => {
  app = a;
  setInterval(app.refresh, 2000);   // picks up 'Save to wallpaper' from the editor within 2 s
  return app.apply(pending);
}).catch(showError);
