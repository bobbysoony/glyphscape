import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { itinerary, stopAt, createWayside } from './wayside.js';
import { calendar, wind, CLOCKS } from './world.js';
import { loadSprites, pick } from './sprites.js';
import { buildGraph } from './actors.js';

const day = calendar(Date.UTC(2026, 8, 15)).day;
test('merchant camp arrives, pitches, spends the night, strikes camp and leaves the grass flattened', () => {
  const p = itinerary(day, 'normal', 'real');
  const sequence = [
    [12, 'empty'], [p.arrive, 'arriving'], [p.park, 'pitching'],
    [p.pitched, 'camp'], [24, 'camp'], [p.pack, 'packing'],
    [p.leave, 'departing'], [p.gone, 'ashes'], [p.cold, 'empty'],
  ];
  for (const [hour, phase] of sequence) assert.equal(stopAt(p, hour).phase, phase);
  assert.ok(Math.abs(stopAt(p, (p.pack + p.leave) / 2).pitch - .5) < 1e-6);
  assert.ok(stopAt(p, p.gone).ashes > 0);
  assert.equal(stopAt(null, 18).phase, 'empty');
});

test('camp has quiet nights and does not overlap the following noon, on every clock', () => {
  for (const clock of Object.keys(CLOCKS)) {
    let visits = 0;
    for (let i = 0; i < 366; i++) {
      const p = itinerary(day + i, 'normal', clock);
      if (!p) continue;
      visits++;
      assert.ok(p.arrive > 12 && p.pitched < 24 && p.pack > 24 && p.cold < 36);
      assert.deepEqual(p, itinerary(day + i, 'normal', clock));
    }
    assert.ok(visits > 80 && visits < 300);
  }
});

test('reloading after midnight restores the campsite and wagon uses both approach roads', () => {
  const read = path => JSON.parse(readFileSync(new URL('../../art/watcher/' + path, import.meta.url)));
  const { engine: eng, cols, rows } = read('base.json');
  const graph = buildGraph(eng.roads, eng, cols, rows);
  const { site, inbound, outbound } = eng.wayside;
  assert.deepEqual(inbound.at(-1), site);
  assert.deepEqual(outbound[0], site);
  assert.ok(inbound.length > 2 && outbound.length > 2);
  const gi = new Map(Array.from({length: 95}, (_, i) => [String.fromCharCode(i + 32), i]));
  const sprites = loadSprites(read('sprites.json'), gi);
  let fire = false, tent = false;
  const create = () => createWayside({
    eng, sprites, pick, path: graph.path, G: ch => gi.get(ch),
    put(x, y, g, colour, emit) {
      assert.ok(x > 0 && y > 0 && x < cols && y < rows);
      assert.ok(g >= 0 && colour.every(Number.isFinite));
      if (emit > .4) fire = true;
      if (g === gi.get('%')) tent = true;
    },
    stamp(frame) { assert.ok(frame.cells.length > 0); },
    smoke() {},
  });
  const p = itinerary(day, 'normal', 'real');
  for (const hour of [(p.arrive + p.park) / 2, p.park + .2, 23.9, 24.1, p.pack + .2, p.leave + .001, p.gone + .1]) {
    const camp = create();
    const wt = (day * 24 + hour) * 3600000;
    const S = { T: wt / 1000, cal: calendar(wt), wx: { rain: 0, cover: 0 }, wind: wind(wt / 1000), light: .1 };
    camp.update(S, { clock: 'real', traffic: 'normal' });
    assert.equal(S.wayside.phase, stopAt(p, hour).phase);
    const journey = camp.onRoad(S);
    if (journey) assert.ok(Number.isFinite(journey.at.x) && Number.isFinite(journey.at.y));
    assert.equal(Boolean(journey), ['arriving','departing'].includes(S.wayside.phase));
    fire = tent = false;
    camp.draw(S);
    if (S.wayside.phase === 'camp') assert.ok(fire && tent);
  }
});
