import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as W from './world.js';
import { buildGraph } from './actors.js';

const base = JSON.parse(readFileSync(new URL('../../art/watcher/base.json', import.meta.url)));

test('hash and noise are repeatable and in range', () => {
  assert.equal(W.hash(5, 7), W.hash(5, 7));
  assert.notEqual(W.hash(5, 7), W.hash(5, 8));
  for (let i = 0; i < 200; i++) {
    const n = W.noise1(i * .37, 2), m = W.noise2(i * .21, i * .13, 1);
    assert.ok(n >= -1 && n <= 1 && m >= 0 && m <= 1);
  }
});

test('the sun is up at noon and down at midnight, longer in June than December', () => {
  const june = W.sun(12.5, 172), dec = W.sun(12.5, 355);
  assert.ok(june.light > .99 && dec.light > .9);
  assert.equal(W.sun(0.5, 172).light, 0);
  assert.ok(june.set - june.rise > 16 && dec.set - dec.rise < 8.5);
  assert.ok(W.sun(june.rise, 172).golden > .5, 'dawn glow at sunrise');
});

test('season weights add up to one and follow the calendar', () => {
  for (let d = 0; d < 365; d += 5) assert.ok(Math.abs(W.seasonWeights(d).reduce((a, b) => a + b) - 1) < 1e-9);
  assert.equal(W.seasonWeights(196)[1], 1, 'mid July is summer');
  assert.equal(W.seasonWeights(15)[3], 1, 'mid January is winter');
});

test('fast clocks run the calendar faster, fixed clocks hold the hour', () => {
  const now = Date.UTC(2026, 11, 10, 9, 0);
  const a = W.worldTime(now, 'hour'), b = W.worldTime(now + 3600000, 'hour');
  assert.ok(Math.abs((b - a) - 86400000) < 1, 'one real hour is one world day');
  assert.ok(Math.abs(W.calendar(W.worldTime(now, 'night')).hour - 23.5) < 1e-6);
});

test('moon phase: full about 15 days after a new moon', () => {
  const newMoon = Date.UTC(2000, 0, 6, 18, 14);
  assert.ok(W.moonPhase(newMoon) < .01);
  assert.ok(Math.abs(W.moonPhase(newMoon + 14.77 * 86400000) - .5) < .01);
});

test('weather: never snows in summer, and the same hour always has the same weather', () => {
  const summer = [0, 1, 0, 0];
  for (let h = 0; h < 2000; h += 4) assert.notEqual(W.blockWeather(h, summer), 'snow');
  const t = Date.UTC(2026, 0, 10, 15);
  assert.deepEqual(W.weather(t, [0, 0, 0, 1]), W.weather(t, [0, 0, 0, 1]));
  assert.equal(W.weather(t, [0, 0, 0, 1], 'fog').kind, 'fog');
});

test('the road network has junctions, ways in and out, and the castle gate', () => {
  const g = buildGraph(base.engine.roads, base.engine, base.cols, base.rows);
  assert.ok(g.exits.length >= 6, `exits: ${g.exits.length}`);
  assert.ok(g.nodes.some(n => n.edges.length >= 3), 'at least one crossroads');
  assert.ok(Math.hypot(g.nodes[g.gate].p[0] - base.engine.gate[0], g.nodes[g.gate].p[1] - base.engine.gate[1]) < 15, 'gate exit is at the gate');
  // every trip is a connected path along the roads (no jumps between points)
  let r = 1;
  const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647;
  let missing = 0;
  for (let k = 0; k < 40; k++) {
    const route = g.route(rnd);
    if (!route) { missing++; continue; }
    for (let i = 1; i < route.pts.length; i++) {
      const [a, b] = [route.pts[i - 1], route.pts[i]];
      assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1]) < 20, `jump in route ${k} at ${i}`);   // joins across a wide road are short straight steps
    }
    assert.ok(route.at(0) && !route.at(route.len + 1));
  }
  assert.ok(missing === 0, `${missing} trips had no way through: the roads don't all join up`);
});

test('no building stands on a road, and the lamps and torches are there', () => {
  const cls = base.cells.map(k => base.keys[k].c);
  let onRoad = 0;
  for (let y = 0; y < base.rows; y++) for (let x = 1; x < base.cols - 1; x++) {
    const i = x + y * base.cols;
    if (cls[i] === 'b' && (cls[i - 1] === 'r' || cls[i] === 'r' || cls[i + 1] === 'r')) onRoad++;
  }
  assert.equal(onRoad, 0, 'building cells touching a road');
  assert.ok(base.engine.lamps.length >= 8 && base.engine.torches.length >= 8);
});

test('the world painter hands the actors everything they need', () => {
  const e = base.engine;
  for (const k of ['castle', 'windmill', 'mill', 'pasture', 'fire', 'tree', 'hill', 'chimneys', 'flags']) assert.ok(e[k], `engine.${k}`);
  assert.equal(e.personRows.length, base.rows);
  for (const [ri, t0, t1] of e.folk) assert.ok(e.roads[ri]?.length > 1 && t0 >= 0 && t1 <= 1, `folk road ${ri}`);
  assert.ok(e.roads[e.valley].length > 1, 'valley road for the goblin raids');
  const windows = base.cells.filter(k => base.keys[k].c === 'L').length;
  assert.ok(windows > 200, `lit windows: ${windows}`);
});

test('standing things know their foot row, so travellers behind them pass behind', () => {
  const { cols, rows, foot, engine: e } = base;
  const ft = new Uint16Array(cols * rows);
  for (let k = 0; k < foot.length; k += 3) ft.fill(foot[k + 2], foot[k], foot[k] + foot[k + 1]);
  const [tx, ty] = e.tree, trunk = ft[Math.round(tx) + (Math.round(ty) - 3) * cols];
  assert.ok(Math.abs(trunk - ty) < 3, `the oak's trunk stands at row ${trunk}, its root is at ${ty}`);
  const [gx, gy] = e.gate;   // nothing stands in front of travellers walking in at the town gate
  for (let y = gy - 6; y < gy; y++) assert.ok(ft[Math.round(gx) + y * cols] <= gy + .5, `row ${y} at the gate`);
});
