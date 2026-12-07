import { test } from 'node:test';
import assert from 'node:assert/strict';
import { frameAt, changedCells } from './flipbook.js';
import { parseArt } from './art.js';

test('frameAt follows each frame duration and loops', () => {
  const frames = [{ ms: 3000 }, { ms: 100 }, { ms: 200 }];
  assert.equal(frameAt(frames, 0), 0);
  assert.equal(frameAt(frames, 2999), 0);
  assert.equal(frameAt(frames, 3000), 1);
  assert.equal(frameAt(frames, 3150), 2);
  assert.equal(frameAt(frames, 3300), 0);   // looped
  assert.equal(frameAt([{ ms: Infinity }], 1e9), 0);   // static art never moves
});

test('changedCells finds only cells whose glyph or colour changed', () => {
  const art = parseArt({
    palette: { x: '#fff', y: '#000' },
    frames: [
      { ms: 100, chars: ['ab', 'cd'], fg: ['xx', 'xx'] },
      { ms: 100, chars: ['ab', 'ce'], fg: ['xy', 'xx'] },   // colour change at 1, glyph change at 3
    ],
  });
  assert.deepEqual(changedCells(art.frames[0], art.frames[1]), [1, 3]);
  assert.deepEqual(changedCells(art.frames[0], art.frames[0]), []);
});
