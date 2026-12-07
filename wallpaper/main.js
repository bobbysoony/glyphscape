import { createRenderer, loadFont } from '../core/renderer.js';
import { parseArt } from '../core/art.js';

// Paths are relative to this file. build.py rewrites '../' to './' for the flat dist folder.
const ROOT = new URL('../', import.meta.url);
const settings = { detail: 120, preset: 'mountain-night' };
const renderer = createRenderer(document.getElementById('screen'));
let ready = false;

// Wallpaper Engine calls this once with every property, then with only the changed ones.
// It must be set at top level (not in onload) so the first call isn't missed.
window.wallpaperPropertyListener = {
  applyUserProperties(props) {
    if (props.detail) settings.detail = props.detail.value;
    if (props.preset) settings.preset = props.preset.value;
    if (ready) apply(props);
  },
};

async function loadPreset(id) {
  const manifest = await (await fetch(new URL('art/index.json', ROOT))).json();
  const entry = manifest.presets.find(p => p.id === id) ?? manifest.presets[0];
  return parseArt(await (await fetch(new URL(`art/${entry.file}`, ROOT))).json());
}

async function apply(changed) {
  if (changed.preset) renderer.setArt(await loadPreset(settings.preset));
  if (changed.detail) renderer.setCols(settings.detail);
}

async function start() {
  await loadFont(new URL('fonts/JetBrainsMono-Regular.woff2', ROOT));
  renderer.setCols(settings.detail);
  renderer.setArt(await loadPreset(settings.preset));
  ready = true;
  addEventListener('resize', renderer.render);
}

start().catch(err => {
  document.body.insertAdjacentHTML('beforeend', `<pre class="error">${err.stack ?? err}</pre>`);
  console.error(err);
});
