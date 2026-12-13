import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { roadPath, createTraffic } from './traffic.js';
import { loadSprites, pick } from './sprites.js';
import { createWayside } from './wayside.js';

const read = name => JSON.parse(readFileSync(new URL('../../art/watcher/'+name+'.json',import.meta.url)));
const gi = new Map(Array.from({length:95},(_,i)=>[String.fromCharCode(i+32),i]));
const sprites = loadSprites(read('sprites'),gi);
const traffic = createTraffic({gi, pick, sprites, stamp() {}});
const bend = roadPath([[0,0],[100,0],[100,0],[100,100]], Array(101).fill(10));

test('single-file guards take the bend in turn and finish their own walk', () => {
  const q = [];
  traffic.add(q,bend,'patrol',12);
  assert.equal(q.length,3);
  assert.ok(q[0].at.y>0 && q[0].at.x===100);
  assert.ok(q[1].at.y===0 && q[1].at.x>q[2].at.x);
  const next = [];
  traffic.add(next,bend,'patrol',12.35);
  assert.ok(next.every((p,i)=>p.phase!==q[i].phase));
  const tail = [];
  assert.ok(traffic.add(tail,bend,'patrol',bend.total+5));
  assert.equal(tail.length,1);
  assert.equal(traffic.add([],bend,'patrol',bend.total+8),false);
});

test('each horse and axle follows its own tangent, in both directions', () => {
  for (const direction of [-1,1]) {
    const q = [];
    traffic.add(q,bend,'wagon-1',10+1.8*direction,direction);
    const [horse,cart] = q;
    assert.equal(cart.hitch,horse.at);
    assert.equal(horse.at.dx*cart.at.dx+horse.at.dy*cart.at.dy,0);
    assert.ok(horse.at.s*direction>cart.at.s*direction);
  }
});

test('park and departure use the same hitch position at every detail level', () => {
  for (const suffix of ['-medium','-high','','-300k','-400k']) {
    const eng = read('base'+suffix).engine;
    const camp = createWayside({eng,sprites,pick,path:points=>roadPath(points,eng.personRows)});
    const stops = ['arriving','departing'].map(phase=>{
      const {tr} = camp.onRoad({wayside:{phase,travel:phase==='arriving'?1:0}});
      const q = [];
      traffic.add(q,tr.route,tr.name,tr.route.distance(tr.d));
      assert.equal(q.length,2);
      return q.map(({at})=>[Math.round(at.x),Math.round(at.y)]);
    });
    assert.deepEqual(stops[0],stops[1]);
  }
});

test('road sprites have valid glyphs, positions and shades on flats, inclines and steep lanes', () => {
  const roles = Object.keys(sprites).filter(key=>/^(rider|walker)-/.test(key)).concat(['mule','goblins','patrol','caravan']);
  let drawn = 0;
  const renderer = createTraffic({gi, pick, sprites, stamp(frame,x,y) {
    assert.ok(frame.cells.length && Number.isFinite(x+y));
    for (const c of frame.cells) assert.ok(Number.isFinite(c.g+c.dx+c.dy) && c.col.every(Number.isFinite));
    drawn++;
  }});
  for (const u of [2,6,15]) for (const dx of [0,40,100]) for (const direction of [-1,1]) {
    const route = roadPath([[0,0],[dx*10,dx===100?0:140]],Array(141).fill(u));
    const q = [];
    for (const name of roles) traffic.add(q,route,name,route.total/2,direction);
    const before = drawn;
    renderer.draw(q);
    assert.ok(drawn-before>=roles.length);
  }
});
