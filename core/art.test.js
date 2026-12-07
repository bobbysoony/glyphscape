// Run with: node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseArt } from './art.js';

test('flattens chars and colours into same-shaped arrays', () => {
  const a = parseArt({ chars: ['ab', ' ·'], fg: ['xy', '.x'], palette: { x: '#fff', y: '#000' } });
  assert.equal(a.cols, 2);
  assert.equal(a.rows, 2);
  assert.deepEqual(a.charset, [' ', 'a', 'b', '·', '█']);   // █ is the built-in typewriter cursor
  assert.deepEqual([...a.frames[0].charIdx], [1, 2, 0, 3]);
  assert.deepEqual([...a.frames[0].colIdx], [0, 1, 0, 0]);
});

test('rejects mismatched layers and unknown colour keys', () => {
  assert.throws(() => parseArt({ chars: ['ab'], fg: ['x'], palette: { x: '#fff' } }), /fg is 1 wide/);
  assert.throws(() => parseArt({ chars: ['a'], fg: ['q'], palette: { x: '#fff' } }), /not in the palette/);
});
