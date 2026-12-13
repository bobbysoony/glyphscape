// Merchant stops are dated from noon to noon. The same party and pitched tents
// reappear after a restart, including across midnight and New Year's Day.
import { calendar, sun, hash, clamp, smooth, festival, CLOCKS, noise1 } from './world.js';

export function itinerary(day, traffic, clock) {
  const evening = calendar(day * 86400000);
  const morning = calendar((day + 1) * 86400000);
  const chance = ({ few: .32, normal: .54, busy: .77 })[traffic] ?? .54;
  if (hash(day, 500) >= chance + (festival(evening) ? .18 : 0)) return null;
  // Keep travel visible on the accelerated clocks, but don't make wagons
  // crawl for hours at real speed. Times are in world hours after midnight.
  const speed = CLOCKS[clock] || 1;
  const park = sun(12, evening.doy).set - 1.5 - hash(day, 501) * .65;
  const leave = 24 + sun(12, morning.doy).rise + .72 + hash(day, 502) * .42;
  return {
    arrive: park - Math.min(1.5, speed * 110 / 3600),
    park, pitched: park + .6, pack: leave - .55, leave,
    gone: leave + Math.min(.68, speed * 38 / 3600),
    cold: leave + 2.2,
  };
}

export function stopAt(plan, hour) {
  if (!plan || hour < plan.arrive || hour >= plan.cold) return { phase: 'empty' };
  const { arrive, park, pitched, pack, leave, gone, cold } = plan;
  if (hour < park) return { phase: 'arriving', travel: (hour - arrive) / (park - arrive) };
  if (hour < leave) {
    const phase = hour < pitched ? 'pitching' : hour < pack ? 'camp' : 'packing';
    return { phase, pitch: Math.min(smooth(park, pitched, hour), 1 - smooth(pack, leave, hour)) };
  }
  const ashes = 1 - smooth(leave, cold, hour);
  return hour < gone ? { phase: 'departing', ashes, travel: (hour - leave) / (gone - leave) }
    : { phase: 'ashes', ashes };
}

const canvas = [197, 173, 132], shade = [107, 89, 70], boot = [46, 37, 32];
const fur = [150, 111, 74], rim = [200, 154, 86], coal = [240, 89, 37];
const ash = [75, 68, 60], straw = [134, 125, 95];

export function createWayside({ eng, pick, sprites, stamp, put, G, smoke, path }) {
  const { site: [x, y], inbound, outbound } = eng.wayside;

  // Use the same wagon in motion and at rest. Anchor is the hitch, between
  // the horse and cart, so the two can separate while the tent goes up.
  const row = Math.floor(y);
  const sizeAtSite = eng.personRows[row] + (eng.personRows[row+1]-eng.personRows[row])*(y-row);
  const u = clamp(Math.round(sizeAtSite), 3, 7);
  // Straighten just the parking space. At both hand-offs the axle and
  // hooves must meet the same two marks as the stationary sprite.
  const gap = 3.6*sizeAtSite;
  const axle = [x-1.94*sizeAtSite, y], team = [axle[0]+gap,y];
  const approach = path([...inbound.slice(0,inbound.findLastIndex(p=>p[0]<x-4*u)+1),axle,team]);
  const departure = path([axle,team,...outbound.slice(outbound.findIndex(p=>p[0]>x+4*u))]);
  // Convert the same gap to screen cells at the gate, where the
  // final stretch is foreshortened. The tail clears it just at 'gone'.
  const clearance = 3.6/(departure.distance(departure.len+1)-departure.total);
  const wagon = pick(sprites, 'wagon-0', u).frames[0];
  const cart = { ...wagon, cells: wagon.cells.filter(c => c.dx < -.3*u) };
  const horse = { ...wagon, cells: wagon.cells.filter(c => c.dx >= -.3*u) };
  const walker = pick(sprites, 'walker-merchant', u).frames;
  let cachedKey, plan;
  function update(S, settings) {
    const beforeNoon = S.cal.hour < 12;
    const day = S.cal.day - Number(beforeNoon);
    const key = day + settings.traffic + settings.clock;
    if (cachedKey !== key) {
      plan = itinerary(day, settings.traffic, settings.clock);
      cachedKey = key;
    }
    S.wayside = settings.show === 'camp' ? { phase: 'camp', pitch: 1 }
      : stopAt(plan, S.cal.hour + (beforeNoon ? 24 : 0));
  }

  // Join the same depth sort as passing traffic on the road.
  function onRoad(S) {
    const stop = S.wayside;
    if (stop.travel == null) return null;
    const road = stop.phase === 'arriving' ? approach : departure;
    const d = road === departure
      ? gap + (road.len + clearance - gap)*stop.travel
      : road.len * stop.travel;
    const at = road.at(Math.min(d, road.len));
    const size = eng.personRows[clamp(Math.round(at.y), 0, eng.personRows.length - 1)];
    return { tr: { name: 'wagon-0', d, route: road }, at, u: size };
  }

  function draw(S) {
    const { phase, pitch, ashes } = S.wayside;
    if (phase === 'empty' || phase === 'arriving') return;
    const fx = x + .45 * u, fy = y + .4 * u;
    if (ashes) {
      // Scuffed ground, charcoal and an occasional last ember after departure.
      for (let i = 0; i < u * 5; i++) {
        if (hash(i, 88) > ashes) continue;
        put(x + (hash(i, 46) * 5 - 2) * u, y + hash(i, 22) * .6 * u,
          G(i % 2 ? '-' : '.'), S.wx.cover > .5 ? ash : straw, 0, false);
      }
      put(fx, fy, G('='), ash);
      if (ashes > .7) put(fx, fy, G('.'), coal, .15 * ashes);
      return;
    }

    const time = S.T;
    const lead = smooth(.01, .38, pitch);
    stamp(horse, x + lead * .52 * u, y - lead * 1.22 * u, { depth: y });
    stamp(cart, x, y, { depth: y });

    // A ridge tent, the two slopes lit differently. Raise the pole gradually.
    const tx = x + 3.25 * u, h = Math.round(u * 1.22 * smooth(.18, .95, pitch));
    const half = Math.ceil(1.28 * u);
    if (pitch > .12) {
      for (let j = 0; j <= h; j++) {
        const width = Math.round(half * (1 - j / Math.max(h, 1)));
        for (let i = -width; i <= width; i++) {
          const door = Math.abs(i) < .3 * u && j < h * .55;
          const ch = door ? '|' : i === -width ? '/' : i === width ? '\\' : i < 0 ? '%' : ':';
          put(tx + i, y - j, G(ch), door ? boot : i <= 0 ? canvas : shade);
        }
      }
    }

    if (lead > 0) {
      const f = noise1(time / 16, 704);
      const personX = x + u * lead * (pitch < .9 ? 1.7 : 1.37 + f * .64);
      stamp(walker[pitch === 1 ? 0 : Math.floor(lead * 14) % walker.length], personX, y + .3 * u,
        { flip: pitch > .91, depth: y });
      // Small russet hound patrols between the wagon and the fire, then curls up.
      const asleep = S.light < .15, run = noise1(time / 7, 82);
      const dog = x - (asleep ? .7 : 1.1 + .8 * run) * u, feet = y + .5 * u;
      put(dog, feet, G(asleep ? 'o' : 'm'), fur);
      put(dog - 1, feet, G(asleep ? '-' : 'n'), fur);
      if (!asleep) {
        put(dog + 1, feet - 1, G('^'), rim);
        put(dog - 2, feet - 1, G(Math.sin(time * 4) > 0 ? '\\' : '-'), fur);
      }
    }

    if (pitch > .53) {
      const flame = Math.sin(time * 11) + Math.sin(time * 7);
      put(fx - 1, fy, G('_'), coal, .24);
      put(fx, fy, G(flame > 0 ? '*' : '^'), [255, 170 + flame * 21, 70], .66 + flame * .13);
      put(fx + 1, fy, G('_'), coal, .24);
      if (S.wx.rain < .6) smoke(S, fx, fy - 1, 1.1, 5, u * .28);
    }
  }
  return { update, onRoad, draw };
}
