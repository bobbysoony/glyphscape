import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buildGraph } from './actors.js';
import { createWatcher, WATCHER_OPTIONS } from './scene.js';

const root = new URL('../../', import.meta.url);
const read = path => JSON.parse(readFileSync(new URL(path, root)));
const levels = [['medium', 640, 180], ['high', 800, 225], ['ultra', 960, 270],
  ['300k', 1031, 291], ['400k', 1194, 335]];
test('detail options match the baked maps and all four ages of the knight', () => {
  const sprites = read('art/watcher/sprites.json');
  assert.deepEqual(WATCHER_OPTIONS.quality.map(([id]) => id), levels.map(([id]) => id));
  for (const [, , rows] of levels) {
    for (const age of ['young','grey','old','blond']) {
      assert.ok(sprites['knight-stand-'+age].some(v => v.u === Math.round(rows*.52)));
    }
  }
});

for (const [level, cols, rows] of levels) {
  test(level + ' links both gates and all junctions on the same map', () => {
    const file = level === 'ultra' ? 'base' : 'base-' + level;
    const map = read('art/watcher/' + file + '.json'), e = map.engine;
    assert.equal(map.cols, cols);
    assert.equal(map.rows, rows);
    assert.equal(map.cells.length, cols * rows);
    assert.equal(e.roads.length, 22);
    const { gate, nodes, segs, exits, mill, byName } = buildGraph(e.roads, e, cols, rows);
    const reached = new Set([gate]);
    for (const i of reached) {
      for (const edge of nodes[i].edges) {
        const { a, b, len } = segs[edge];
        assert.ok(len > 0 && a !== b);
        reached.add(a);
        reached.add(b);
      }
    }
    assert.equal(reached.size, nodes.length);
    assert.equal(exits.length, 10);
    assert.ok(exits.includes(mill));
    const near = (i, [x,y]) => Math.hypot(nodes[i].p[0]-x, nodes[i].p[1]-y) < 1;
    assert.ok(near(gate, e.gate));
    assert.ok(exits.some(i => near(i, e.castleGate)));
    assert.ok(near(gate, e.wayside.outbound.at(-1)));
    assert.ok(byName.valley.len * .55 < 85 * 2.4 * cols / 544, 'raid reaches the guards before retreat');
  });
}

// Exercise the real simulation and buffer writes without needing a GPU in CI.
// The WebGL double records texture uploads, not the rasterised result.
test('every grid draws a complete frame through weather and clock changes', async t => {
  const noop = () => {};
  const ctx = new Proxy({}, { get: (o,k) => o[k] ?? noop });
  const uploads = [];
  const gl = new Proxy({
    getShaderParameter: () => true, TEXTURE0: 0,
    texImage2D(...args) { if (args.length === 9) uploads.push(args.at(-1)); },
  }, {get: (o,k) => o[k] ?? noop});
  const canvas = { clientWidth: 1920, clientHeight: 1080, getContext: () => gl };
  let tick, now;
  t.mock.method(Date,'now',()=>now);
  const mocks = {
    fetch: async url => ({ json: () => read(url) }),
    document: { fonts: { check: () => true }, createElement: () => ({getContext: () => ctx}) },
    devicePixelRatio: 1, addEventListener: noop, removeEventListener: noop,
    requestAnimationFrame: fn => { tick = fn; }, cancelAnimationFrame: noop,
  };
  for (const [k,v] of Object.entries(mocks)) {
    const before = Object.getOwnPropertyDescriptor(globalThis,k);
    t.after(() => before ? Object.defineProperty(globalThis,k,before) : delete globalThis[k]);
    globalThis[k] = v;
  }
  for (const [quality, cols, rows] of levels) {
    const w = await createWatcher({root, canvas, quality});
    for (const [hour,weather,show] of [[18,'cloudy','camp'], [21,'snow','fireworks'], [9,'storm','goblins'], [12,'clear','dragon']]) {
      w.apply({weather,show});
      uploads.length = 0;
      now = +new Date(2026,8,15,hour,22);
      w.frameAt(now);
      assert.deepEqual(uploads.map(a=>a.length), [4,3,3].map(n=>cols*rows*n));
      assert.ok(uploads[1].some(c=>c>20));
      if (hour===18) assert.equal(w.state.knight.act, 'stand');
      if (hour===21) assert.equal(w.state.knight.act, 'sit');
    }
    // Even a storm gust moves continuously, at most 22 base columns/s.
    for (let n=1;n<=4;n++) {
      const previous = w.state.wave;
      now += 50;
      tick(n*50);
      assert.ok(Math.abs(w.state.wave-previous) < 1.101);
      assert.ok(Math.abs(w.state.wave-previous-1.1*w.state.breeze)<1e-5);
    }
    w.stop();
  }
});
