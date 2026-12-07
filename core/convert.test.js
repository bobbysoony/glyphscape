import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pixelsToArt, RAMP } from './convert.js';
import { parseArt } from './art.js';

test('pixelsToArt maps black to space and white to the densest glyph', () => {
  // 4x1 image: black, black, white, white (RGBA)
  const px = new Uint8ClampedArray([0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255, 255]);
  const art = pixelsToArt([{ data: px }], 4, 1, 'test');
  assert.equal(art.chars[0], '  ' + RAMP.at(-1).repeat(2));
  assert.equal(art.fg[0][0], ' ');
  assert.equal(art.palette[art.fg[0][2]], '#ffffff');
  parseArt(art);   // output is valid art
});

test('animated input keeps every frame, its duration and one shared palette', () => {
  const red = new Uint8ClampedArray([0, 0, 0, 255, 255, 0, 0, 255]), blue = new Uint8ClampedArray([0, 0, 0, 255, 0, 0, 255, 255]);
  const art = pixelsToArt([{ data: red, ms: 80 }, { data: blue, ms: 120 }], 2, 1, 'gif');
  assert.deepEqual(art.frames.map(f => f.ms), [80, 120]);
  assert.deepEqual(art.palette, { a: '#ff0000', b: '#0000ff' });
  assert.equal(parseArt(art).frames.length, 2);
});
