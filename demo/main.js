// GitHub Pages demo: the same app as the wallpaper, with HTML controls instead of
// Wallpaper Engine's property panel feeding it settings.
import { createApp } from '../core/app.js';
import { ANIMATIONS } from '../core/effects.js';
import { STYLES, GLYPH_MODES } from '../core/atlas.js';
import { WATCHER_OPTIONS } from '../core/watcher/scene.js';

const form = document.getElementById('panel');
const toggle = document.getElementById('toggle');

const app = await createApp({
  root: new URL('../', import.meta.url),
  canvas: document.getElementById('screen'),
  glow: document.getElementById('glow'),
  scanlines: document.getElementById('scanlines'),
}).catch(err => {
  document.body.insertAdjacentHTML('beforeend', `<pre class="error">${err.stack ?? err}</pre>`);
  throw err;
});

const options = (name, list) => form.elements[name].replaceChildren(...list.map(([value, label]) => new Option(label, value)));
options('preset', app.presets.map(p => [p.id, p.name]));
options('style', STYLES.map(s => [s, { full: 'Full colour', blue: 'Blue glow', green: 'Retro green' }[s]]));
options('glyphs', GLYPH_MODES.map(m => [m, { chars: 'Characters', led: 'LED dots', halftone: 'Halftone dots' }[m]]));
options('animation', ANIMATIONS.map(a => [a, { none: 'None', typewriter: 'Typewriter', rain: 'Matrix rain', glitch: 'Glitch', wave: 'Colour wave' }[a]]));
for (const [k, list] of Object.entries(WATCHER_OPTIONS)) options(k, list);

// Show the current settings in the controls
for (const [k, v] of Object.entries(app.settings)) {
  const el = form.elements[k];
  if (!el || el.type === 'file') continue;
  if (el.type === 'checkbox') el.checked = v; else el.value = v;
}

let imageUrl = '';
form.addEventListener('change', e => {
  const el = e.target;
  if (el.type === 'file') {
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = el.files[0] ? URL.createObjectURL(el.files[0]) : '';
    return app.apply({ image: imageUrl });
  }
  const value = el.type === 'checkbox' ? el.checked : el.type === 'number' ? +el.value : el.value;
  // Picking a preset drops your image, so the dropdown always does something
  if (el.name === 'preset') { form.elements.image.value = ''; return app.apply({ preset: value, image: '' }); }
  app.apply({ [el.name]: value });
});
// Clicks on the panel shouldn't send ripples through the art behind it
for (const el of [form, toggle]) el.addEventListener('pointerdown', e => e.stopPropagation());
toggle.addEventListener('click', () => {
  form.hidden = !form.hidden;
  toggle.textContent = form.hidden ? '☰' : '×';
});
