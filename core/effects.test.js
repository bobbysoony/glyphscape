import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseArt } from './art.js';
import { compose, SHADES } from './effects.js';

const scene = () => parseArt({
  palette: { x: '#fff' },
  chars: ['****', ',,,,'],
  fg: ['xxxx', 'xxxx'],
  fx: ['    ', 'gggg'],
});
const buffer = a => ({ charIdx: new Uint8Array(a.cols * a.rows), colIdx: new Uint8Array(a.cols * a.rows) });

test('fx layer links cells to effects and adds their glyphs to the charset', () => {
  const a = scene();
  assert.deepEqual([...a.fxIdx], [0, 0, 0, 0, 1, 1, 1, 1]);
  assert.equal(a.effects[0].type, 'sway');
  for (const ch of ",'`/") assert.ok(a.charset.includes(ch));
  assert.throws(() => parseArt({ palette: { x: '#fff' }, chars: ['a'], fg: ['x'], fx: ['?'] }), /not defined/);
});

test('sway moves only the masked cells, and changes over time', () => {
  const a = scene();
  const seen = new Set();
  for (let t = 0; t < 3; t += 0.1) {
    const out = compose(a, 0, t, {}, buffer(a));
    assert.deepEqual([...out.charIdx.slice(0, 4)], [...a.frames[0].charIdx.slice(0, 4)]);   // stars row untouched
    seen.add(out.charIdx.slice(4).join());
  }
  assert.ok(seen.size > 1);
  const still = compose(a, 0, 1, { fx: false }, buffer(a));
  assert.deepEqual([...still.charIdx], [...a.frames[0].charIdx]);
});

test('typewriter starts blank and ends with the whole art', () => {
  const a = scene();
  const start = compose(a, 0, 0, { anim: 'typewriter' }, buffer(a));
  assert.ok(start.charIdx.slice(1).every(c => c === 0));
  const end = compose(a, 0, 10, { anim: 'typewriter', fx: false }, buffer(a));
  assert.deepEqual([...end.charIdx], [...a.frames[0].charIdx]);
  assert.deepEqual([...end.colIdx], [...a.frames[0].colIdx].map(c => c * SHADES));
});
