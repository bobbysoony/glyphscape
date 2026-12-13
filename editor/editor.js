import { isVideo, importVideo } from '../core/video.js';
// Paint-style ASCII editor. It edits a plain document (rows of single characters per layer)
// and shows it through the same core renderer as the wallpaper, so what you paint is what you get.
import { createRenderer, loadFont } from '../core/renderer.js';
import { parseArt } from '../core/art.js';
import { luminance } from '../core/atlas.js';
import { glyphFor, fileToArt } from '../core/convert.js';

const $ = id => document.getElementById(id);
const KEYS = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
const FX_VIEW = { key: '!', colour: '#ff5fd2' };   // how painted effects show while the effect brush is out

// ---------- document model ----------
// doc = { name, author, licence, bg, palette, effects, fx: grid, frames: [{ ms, chars: grid, fg: grid }] }
// A grid is an array of rows, each an array of single characters, so painting is a plain assignment.
const grid = (cols, rows, ch = ' ') => Array.from({ length: rows }, () => Array(cols).fill(ch));
const copyGrid = g => g.map(r => [...r]);
const rowsOf = g => g.map(r => r.join(''));

function blankDoc(cols, rows) {
  return {
    name: 'untitled', author: '', licence: 'MIT', bg: '#05070f',
    palette: { a: '#ffffff', b: '#9fb0e8', c: '#ffe9a8', d: '#5d9a62', e: '#4f7fd0', f: '#e2504a' },
    effects: {}, fx: grid(cols, rows),
    frames: [{ ms: 500, chars: grid(cols, rows), fg: grid(cols, rows) }],
  };
}

// Document -> scene JSON (the file format). `frames` lets the canvas show a single frame.
function toJSON(d, frames = d.frames) {
  const out = { name: d.name, author: d.author, licence: d.licence, bg: d.bg, palette: d.palette };
  if (Object.keys(d.effects).length) out.effects = d.effects;
  if (d.fx.some(r => r.some(c => c !== ' '))) out.fx = rowsOf(d.fx);
  if (frames.length === 1 && frames === d.frames) Object.assign(out, { chars: rowsOf(frames[0].chars), fg: rowsOf(frames[0].fg) });
  else out.frames = frames.map(f => ({ ms: f.ms, chars: rowsOf(f.chars), fg: rowsOf(f.fg) }));
  return out;
}

// Scene JSON -> document. Rows are padded so every grid is a full rectangle.
function fromJSON(j) {
  parseArt(j);   // throws a readable error on a broken file before we replace anything
  const src = j.frames ?? [{ ms: 500, chars: j.chars, fg: j.fg }];
  const rows = src[0].chars.length, cols = Math.max(...src[0].chars.map(r => [...r].length));
  const pad = lines => Array.from({ length: rows }, (_, y) => { const r = [...(lines?.[y] ?? '')]; while (r.length < cols) r.push(' '); return r.slice(0, cols); });
  return {
    name: j.name ?? 'untitled', author: j.author ?? '', licence: j.licence ?? '', bg: j.bg ?? '#05070f',
    palette: { ...j.palette }, effects: { ...j.effects }, fx: pad(j.fx),
    frames: src.map(f => ({ ms: Number.isFinite(f.ms) ? f.ms : 500, chars: pad(f.chars), fg: pad(f.fg) })),
  };
}

// ---------- state ----------
let doc = blankDoc(120, 34);   // the wallpaper's default detail, so an imported picture fills the screen
let cur = 0, playing = false, colourKey = 'a', currentTool = 'brush', lastTool = 'brush';
let zoom = 0;   // CSS pixels per cell width; 0 = fit the window
const undo = [];
const tool = () => currentTool;
const TOOL_NAMES = { brush: 'Colour brush', char: 'Char brush', fill: 'Fill', erase: 'Eraser', pick: 'Colour picker', fx: 'Effect brush' };
const cols = () => doc.fx[0].length, rows = () => doc.fx.length;
const frame = () => doc.frames[cur];

await loadFont(new URL('../fonts/JetBrainsMono-Regular.woff2', import.meta.url));
const canvas = $('canvas'), onionCanvas = $('onion');
const view = createRenderer(canvas), onion = createRenderer(onionCanvas);

// ---------- drawing ----------
// The artboard is sized to the art exactly, like a canvas in a paint app. Cells are 1:2,
// and the renderer is told the art's own width, so each cell lands on whole pixels.
const fitZoom = () => {
  const ws = $('workspace');
  return Math.min((ws.clientWidth - 64) / cols(), (ws.clientHeight - 64) / (rows() * 2));
};
function sizeArtboard() {
  // Snap to whole device pixels per cell (the renderer caps DPR at 1.5), so the board has no empty margin
  const dpr = Math.min(devicePixelRatio || 1, 1.5);
  const z = Math.max(1, Math.floor((zoom || fitZoom()) * dpr)) / dpr;
  $('artboard').style.width = `${Math.round(cols() * z)}px`;
  $('artboard').style.height = `${Math.ceil(rows() * z * 2) + 2}px`;
  $('zoomPct').textContent = `${Math.round(z * 10)}%`;   // 100% = 10 px cells
  $('size2').textContent = `${cols()} × ${rows()}`;
}

function render() {
  sizeArtboard();
  view.setCols(cols());
  onion.setCols(cols());
  view.setOptions({ playing });
  let shown;
  if (playing) shown = toJSON(doc);
  else if (tool() === 'fx') shown = fxView();
  else shown = toJSON(doc, [{ ...frame(), ms: Infinity }]);
  view.setArt(parseArt(shown));
  const showOnion = !playing && $('onionOn').checked && cur > 0 && tool() !== 'fx';
  onionCanvas.hidden = !showOnion;
  if (showOnion) { onion.setOptions({ playing: false }); onion.setArt(parseArt(toJSON(doc, [{ ...doc.frames[cur - 1], ms: Infinity }]))); }
  renderFrames();
  renderSwatch();
}

// The big swatch shows exactly what the current tool lays down: the glyph in its colour
function renderSwatch() {
  const hex = doc.palette[colourKey];
  const glyph = tool() === 'brush' || (tool() === 'fill' && !$('char').value) ? glyphFor(luminance(hex)) : currentChar();
  $('swatch').style.background = doc.bg;
  $('swatch').style.color = hex;
  $('swatch').textContent = tool() === 'erase' ? '' : glyph;
}

// Effect brush view: each painted effect shows as its key letter in pink, so the mask is visible
function fxView() {
  const f = frame();
  const chars = doc.fx.map((r, y) => r.map((k, x) => k !== ' ' ? k : f.chars[y][x]));
  const fg = doc.fx.map((r, y) => r.map((k, x) => k !== ' ' ? FX_VIEW.key : f.fg[y][x]));
  return { bg: doc.bg, palette: { ...doc.palette, [FX_VIEW.key]: FX_VIEW.colour }, chars: rowsOf(chars), fg: rowsOf(fg) };
}

function renderPalette() {
  $('palette').replaceChildren(...Object.entries(doc.palette).map(([k, hex]) => {
    const b = document.createElement('button');
    b.style.background = hex;
    b.title = `${k}: ${hex}`;
    b.setAttribute('aria-label', `Colour ${hex}`);
    b.setAttribute('aria-pressed', k === colourKey);
    b.onclick = () => { colourKey = k; $('colour').value = hex; renderPalette(); renderSwatch(); };
    return b;
  }));
}

// Tiny preview of a frame: one pixel per cell (two tall, since cells are 1:2)
function thumbnail(f) {
  const c = document.createElement('canvas');
  c.width = cols(); c.height = rows() * 2;
  const ctx = c.getContext('2d');
  ctx.fillStyle = doc.bg;
  ctx.fillRect(0, 0, c.width, c.height);
  f.fg.forEach((row, y) => row.forEach((k, x) => {
    if (k === ' ' || f.chars[y][x] === ' ') return;
    ctx.fillStyle = doc.palette[k];
    ctx.fillRect(x, y * 2, 1, 2);
  }));
  return c;
}

function renderFrames() {
  $('frameList').replaceChildren(...doc.frames.map((f, i) => {
    const b = document.createElement('button');
    b.append(thumbnail(f), `${i + 1} · ${f.ms}ms`);
    b.setAttribute('aria-label', `Frame ${i + 1}, ${f.ms} ms`);
    b.setAttribute('aria-pressed', i === cur);
    b.onclick = () => { cur = i; $('ms').value = f.ms; render(); };
    return b;
  }));
  $('delFrame').disabled = doc.frames.length < 2;
  $('play').textContent = playing ? '■ Stop' : '▶ Play';
}

// ---------- painting ----------
function paintCell(x, y) {
  if (x < 0 || y < 0 || x >= cols() || y >= rows()) return;
  const f = frame(), t = tool();
  if (t === 'brush') { f.fg[y][x] = colourKey; f.chars[y][x] = glyphFor(luminance(doc.palette[colourKey])); }
  else if (t === 'char') { f.chars[y][x] = currentChar(); f.fg[y][x] = colourKey; }
  else if (t === 'erase') { f.chars[y][x] = ' '; f.fg[y][x] = ' '; }
  else if (t === 'fx') doc.fx[y][x] = $('effect').value;
  else return;
  if (f.chars[y][x] === ' ') f.fg[y][x] = ' ';   // a blank cell needs no colour
}
const currentChar = () => [...$('char').value][0] ?? ' ';

function paintAt(c) {
  const n = Math.max(1, Math.round(+$('size').value) || 1), o = Math.floor((n - 1) / 2);
  // shortcut: square brush only; a round one would need a distance check per cell
  for (let dy = 0; dy < n; dy++) for (let dx = 0; dx < n; dx++) paintCell(c.x - o + dx, c.y - o + dy);
}

// Flood fill: replace the connected area of cells that look the same as the clicked one
function fill(c) {
  const f = frame();
  const same = (x, y) => f.chars[y][x] === f.chars[c.y][c.x] && f.fg[y][x] === f.fg[c.y][c.x];
  const ch = $('char').value ? currentChar() : glyphFor(luminance(doc.palette[colourKey]));
  if (ch === f.chars[c.y][c.x] && colourKey === f.fg[c.y][c.x]) return;
  const seen = new Uint8Array(cols() * rows()), stack = [[c.x, c.y]];
  const todo = [];
  while (stack.length) {
    const [x, y] = stack.pop();
    if (x < 0 || y < 0 || x >= cols() || y >= rows() || seen[x + y * cols()] || !same(x, y)) continue;
    seen[x + y * cols()] = 1;
    todo.push([x, y]);
    stack.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
  }
  for (const [x, y] of todo) { f.chars[y][x] = ch; f.fg[y][x] = ch === ' ' ? ' ' : colourKey; }
}

const snapshot = () => { undo.push(JSON.stringify(toJSON(doc))); if (undo.length > 200) undo.shift(); };
let painting = false, lastCell = '';
canvas.addEventListener('pointerdown', e => {
  if (playing) return;
  const c = view.cellAt(e.clientX, e.clientY);
  if (!c) return;
  if (tool() === 'pick') return pick(c);
  snapshot();
  if (tool() === 'fill') { fill(c); return render(); }
  painting = true; lastCell = '';
  canvas.setPointerCapture(e.pointerId);
  paintMove(e);
});
canvas.addEventListener('pointermove', e => { moveCursor(e); paintMove(e); });
canvas.addEventListener('pointerup', () => { painting = false; });
canvas.addEventListener('pointerleave', () => { $('cursor').hidden = true; $('pos').textContent = '–'; });

// Brush outline under the mouse, the size of what the brush will cover
function moveCursor(e) {
  const c = !playing && view.cellAt(e.clientX, e.clientY);
  $('cursor').hidden = !c;
  if (!c) return;
  $('pos').textContent = `x ${c.x}, y ${c.y}`;
  const n = ['fill', 'pick'].includes(tool()) ? 1 : Math.max(1, Math.round(+$('size').value) || 1), o = Math.floor((n - 1) / 2);
  const a = view.cellBox(c.x - o, c.y - o), b = view.cellBox(c.x - o + n - 1, c.y - o + n - 1);
  Object.assign($('cursor').style, { left: `${a.left}px`, top: `${a.top}px`, width: `${b.left + b.width - a.left}px`, height: `${b.top + b.height - a.top}px` });
}

// Picker: copy a cell's colour and character, then go back to the tool you had
function pick(c) {
  const f = frame(), k = f.fg[c.y][c.x];
  if (k !== ' ') { colourKey = k; $('colour').value = doc.palette[k]; $('char').value = f.chars[c.y][c.x]; }
  setTool(lastTool === 'pick' ? 'brush' : lastTool);
  renderPalette();
}

function paintMove(e) {
  if (!painting) return;
  const c = view.cellAt(e.clientX, e.clientY);
  if (!c || `${c.x},${c.y}` === lastCell) return;
  lastCell = `${c.x},${c.y}`;
  paintAt(c);
  render();
}

// ---------- palette, frames, file ----------
$('colour').addEventListener('input', e => { doc.palette[colourKey] = e.target.value; renderPalette(); render(); });
$('addColour').onclick = () => {
  const k = [...KEYS].find(k => !(k in doc.palette));
  if (!k) return;
  doc.palette[k] = $('colour').value;
  colourKey = k;
  renderPalette();
};
$('bg').addEventListener('input', e => { doc.bg = e.target.value; render(); });
$('name').addEventListener('input', e => { doc.name = e.target.value; });
$('ms').addEventListener('change', e => { frame().ms = Math.max(20, +e.target.value || 500); renderFrames(); });
$('onionOn').addEventListener('change', render);
$('char').addEventListener('input', renderSwatch);

function setTool(t) {
  if (t !== 'pick') lastTool = t;
  else if (currentTool !== 'pick') lastTool = currentTool;
  currentTool = t;
  for (const b of document.querySelectorAll('.tool')) b.setAttribute('aria-pressed', b.dataset.tool === t);
  $('toolName').textContent = TOOL_NAMES[t];
  render();
}
for (const b of document.querySelectorAll('.tool')) b.onclick = () => setTool(b.dataset.tool);

// Zoom: buttons, + / - / 0 keys, or Ctrl + mouse wheel
const setZoom = z => { zoom = z && Math.min(100, Math.max(0.5, z)); render(); };
$('zoomIn').onclick = () => setZoom((zoom || fitZoom()) * 1.25);
$('zoomOut').onclick = () => setZoom((zoom || fitZoom()) / 1.25);
$('zoomFit').onclick = () => setZoom(0);
$('workspace').addEventListener('wheel', e => {
  if (!e.ctrlKey) return;
  e.preventDefault();
  setZoom((zoom || fitZoom()) * (e.deltaY < 0 ? 1.1 : 1 / 1.1));
}, { passive: false });
$('undo').onclick = undoLast;

$('addFrame').onclick = () => { snapshot(); doc.frames.splice(++cur, 0, { ms: frame().ms, chars: grid(cols(), rows()), fg: grid(cols(), rows()) }); render(); };
$('dupFrame').onclick = () => { snapshot(); const f = frame(); doc.frames.splice(++cur, 0, { ms: f.ms, chars: copyGrid(f.chars), fg: copyGrid(f.fg) }); render(); };
$('delFrame').onclick = () => { if (doc.frames.length < 2) return; snapshot(); doc.frames.splice(cur, 1); cur = Math.min(cur, doc.frames.length - 1); render(); };
$('play').onclick = () => { playing = !playing; render(); };

function setDoc(d) {
  doc = d; cur = 0; playing = false;
  colourKey = Object.keys(doc.palette)[0] ?? 'a';
  if (!doc.palette[colourKey]) doc.palette[colourKey] = '#ffffff';
  $('name').value = doc.name; $('bg').value = doc.bg; $('ms').value = frame().ms;
  $('newCols').value = cols(); $('newRows').value = rows();
  $('colour').value = doc.palette[colourKey];
  renderPalette(); render();
}

$('new').onclick = () => { snapshot(); zoom = 0; $('newMenu').open = false; setDoc(blankDoc(Math.max(1, Math.round(+$('newCols').value) || 120), Math.max(1, Math.round(+$('newRows').value) || 34))); };
$('load').onclick = () => $('fileJson').click();
$('fileJson').onchange = async e => {
  const file = e.target.files[0]; e.target.value = '';
  if (!file) return;
  try { snapshot(); setDoc(fromJSON(JSON.parse(await file.text()))); }
  catch (err) { undo.pop(); alertError(`Couldn't open ${file.name}: ${err.message}`); }
};
$('import').onclick = () => $('fileImage').click();
$('fileImage').onchange = async e => {
  const file = e.target.files[0]; e.target.value = '';
  if (!file) return;
  const modal = $('conversion');
  try {
    let art;
    if (isVideo(file)) {
      const controller = new AbortController();
      $('progress').textContent = 'Opening video…';
      modal.oncancel = $('cancelVideo').onclick = () => controller.abort();
      modal.showModal();
      art = await importVideo(file, cols(), controller, (n, total) => {
        $('progress').textContent = `Converting frame ${n} of ${total}…`;
      });
    } else art = await fileToArt(file, cols(), file.name);
    art.name = file.name.replace(/\.\w+$/, '');
    const next = fromJSON(art);
    snapshot();
    setDoc(next);
    if (isVideo(file)) status(`Imported ${next.frames.length} frames. Press Play to preview.`);
  } catch (err) {
    if (err.name !== 'AbortError') alertError(`Couldn't import ${file.name}: ${err.message}`);
  } finally {
    modal.close();
    modal.oncancel = $('cancelVideo').onclick = null;
  }
};

const slug = () => (doc.name || 'untitled').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'untitled';
const fileText = () => JSON.stringify(toJSON(doc), null, 1) + '\n';

$('save').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([fileText()], { type: 'application/json' }));
  a.download = `${slug()}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

// Save to wallpaper (Chromium only): writes the art into the wallpaper's art/ folder and marks it as
// the latest, and the running wallpaper picks it up within 2 s. You pick the folder once (dist/wallpaper,
// which build.py --link connects to Wallpaper Engine); the handle is kept in IndexedDB, and the browser
// may ask again for permission after a restart.
if (!('showDirectoryPicker' in window)) $('saveFolder').hidden = true;
$('saveFolder').onclick = async () => {
  try {
    let dir = await kv('get', 'artDir');
    if (!dir || (await dir.requestPermission({ mode: 'readwrite' })) !== 'granted') {
      dir = await showDirectoryPicker({ id: 'glyphscape-art', mode: 'readwrite' });
      await kv('put', 'artDir', dir);
    }
    // Picking the wallpaper folder or its art/ folder both work
    const art = await dir.getDirectoryHandle('art').catch(() => dir);
    const file = `${slug()}.json`;
    await writeFile(art, file, fileText());
    // A wallpaper can't list its own folder, so the manifest has to name every preset.
    // It's written last and changes on every save (saved), which is what tells the wallpaper to reload.
    let manifest = { presets: [] };
    try { manifest = JSON.parse(await (await (await art.getFileHandle('index.json')).getFile()).text()); } catch { /* no manifest yet */ }
    if (!manifest.presets.some(p => p.file === file)) manifest.presets.push({ id: slug(), name: doc.name || slug(), file });
    Object.assign(manifest, { latest: manifest.presets.find(p => p.file === file).id, saved: new Date().toISOString() });
    await writeFile(art, 'index.json', JSON.stringify(manifest, null, 2) + '\n');
    status(`Saved ${file}. It's on your wallpaper now.`);
  } catch (err) {
    if (err.name !== 'AbortError') alertError(`Couldn't save: ${err.message}`);
  }
};
async function writeFile(dir, name, text) {
  const w = await (await dir.getFileHandle(name, { create: true })).createWritable();
  await w.write(text);
  await w.close();
}
function kv(op, key, value) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('glyphscape', 1);
    open.onupgradeneeded = () => open.result.createObjectStore('kv');
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const store = open.result.transaction('kv', 'readwrite').objectStore('kv');
      const req = op === 'get' ? store.get(key) : store.put(value, key);
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    };
  });
}

let statusTimer = 0;
function status(msg) {
  $('status').textContent = msg;
  clearTimeout(statusTimer);
  statusTimer = setTimeout(() => { $('status').textContent = ''; }, 6000);
}
function alertError(msg) { console.error(msg); status('⚠ ' + msg); }

// ---------- keyboard ----------
addEventListener('keydown', e => {
  if ($('conversion').open) return;
  if (e.target.matches('input:not([type=radio]):not([type=checkbox]), select')) return;
  if ((e.ctrlKey || e.metaKey) && e.key === 'z') { e.preventDefault(); return undoLast(); }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const t = { b: 'brush', c: 'char', f: 'fill', e: 'erase', i: 'pick', x: 'fx' }[e.key.toLowerCase()];
  if (t) setTool(t);
  else if (e.key === '+' || e.key === '=') $('zoomIn').click();
  else if (e.key === '-') $('zoomOut').click();
  else if (e.key === '0') $('zoomFit').click();
});
function undoLast() {
  const prev = undo.pop();
  if (!prev) return status('Nothing to undo');
  const keep = cur;
  setDoc(fromJSON(JSON.parse(prev)));
  cur = Math.min(keep, doc.frames.length - 1);
  render();
}
addEventListener('resize', render);

setDoc(doc);
setTool('brush');
// Expose for tests and the console
window.glyphscapeEditor = { get doc() { return doc; }, toJSON: () => toJSON(doc) };
