import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isVideo, videoGrid, clipLength } from './video.js';
import { parseArt } from './art.js';

test('video routing handles missing MIME and leaves images alone', () => {
  assert.ok(isVideo({ type: '', name: 'A.MP4' }));
  assert.ok(isVideo({ type: 'video/webm', name: 'clip' }));
  assert.ok(!isVideo({ type: 'image/gif', name: 'clip.gif' }));
});

test('live frames reuse buffers while snapshots preserve the old colours and glyphs', () => {
  const grid = videoGrid(4, 2, 1);
  const frame = grid.frames[0];
  grid.update([0,0,0,255, 255,255,255,255, 255,0,0,255, 0,255,0,255]);
  const first = grid.snapshot(67);
  grid.update(new Uint8Array(16).fill(255));
  assert.equal(frame, grid.frames[0]);
  assert.equal(first.chars[0].slice(0,2), ' @');
  assert.equal(grid.snapshot(66).chars[0], '@@@@');
  assert.equal(grid.colours[frame.colIdx[1]], '#ffffff');
  const palette = Object.fromEntries([...'abcdefghijklmnopqrstuvwxyzABCDEFGHIJK'].map((k,i)=>[k,grid.colours[i]]));
  assert.equal(palette[first.fg[0][2]], '#ff0000');
  assert.equal(parseArt({palette, frames:[first,grid.snapshot(66)]}).frames.length, 2);
});

test('sampling respects clip duration, aspect ratio and document budget', () => {
  assert.equal(videoGrid(120, 1920, 1080).rows, 34);
  assert.equal(clipLength(10, 4080), 150);
  assert.equal(clipLength(60, 4080), 450);
  assert.equal(clipLength(30, 10000), 200);
  assert.throws(() => clipLength(61, 100));
  assert.throws(() => clipLength(30, 100000));
});
