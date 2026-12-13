// Cloth hangs from two fixed clasps. The upper band stays put; the hem trails
// the shared gusts, and the creases carry a slower travelling wave down the wool.
import { clamp, hash, smooth } from './world.js';

const sin = Math.sin;
export function createMantle(gi, put) {
  const madder = Array.from({length: 128}, (_, i) => [50 + i * 1.55, 29 + i * .65, 36 + i * .43]);
  const weave = [...'.,:;/+x*%M'].map(c => gi.get(c));
  const thread = [gi.get('/'), gi.get('\\')];
  let gust;
  return function draw(S, x, feet, height) {
    const { dir, strength } = S.wind;
    const force = dir * Math.min(1, .13 + strength * 1.03);
    // Ease through a reversal instead of mirroring the cloak in one frame.
    gust = S.dt && gust !== undefined ? gust + (force - gust) * (1 - Math.exp(-S.dt * 2)) : force;
    const side = Math.sign(gust) || -1, pull = Math.abs(gust), t = S.T;
    // Trace each vertical strip from the windward edge to the loose hem.
    // The distance travelled by ripples increases towards the free corner.
    const shoulder = Math.round(feet - .846*height);
    const start = -.095, end = .14 + pull * (.68 + .037*sin(2.3*t));
    const a = Math.round(start*2*height), b = Math.round(end*2*height);
    for (let k=a; k<=b; k++) {
      const d = k/(2*height), u = (k-a)/(b-a);
      const loose = smooth(.04,.78,d);
      const wave = sin(3.2*t-10*d) * .7 + sin(5.3*t-18*d) * .3;
      const flutter = loose * (.055*wave + .035*sin(26*d-4*t));
      const rise = smooth(.08,.4,d);
      const upper = .022 + .29*rise + .065*loose + flutter + .026*sin(12*d-2*t)*rise;
      const hem = .724 - .17*loose + flutter + .02*sin(19*d-2*t) - .06*smooth(.88,1,u);
      const fray = hash(Math.floor(k/2),86);
      const y0 = Math.round(height*upper);
      const y1 = Math.round(height*(hem - .04*fray - .032*hash(k,87)));
      for (let y=y0; y<=y1; y++) {
        const v = y/height;
        const edge = d + .095 - .078*pull*smooth(.06,.63,v) + .022*sin(6*v);
        if (edge < 0 || 1-u < .08*sin(29*v+wave) + .05*hash(y,18)) continue;
        const seed = hash(k,y);
        const fold = (v - .6*flutter) / (.24+u);
        const phase = 24*fold + 5*d - 3.8*v + 1.8*wave*loose + 1.1*sin(11*fold+4*d);
        const ridge = sin(phase);
        let value = 35 + ridge*19 + 9*sin(2*phase) + 10*sin(54*fold-4*d)
          + 9*wave*loose - v*17 + seed*30 - 5;
        if (y === y0 || edge < .008) value += 45;
        if (y === y0+2 || edge < .018) value += 16;
        if (y1-y < 3 && seed < .28) continue;
        const index = clamp(value | 0, 0, 127);
        const mark = seed < .38 ? thread[side < 0 ? 0 : 1] : weave[Math.min(9, index >> 3)];
        put(x + side*k, shoulder+y, mark, madder[index]);
      }
    }
  };
}

// Walk, rest and fire frames use the existing atlas. Scale the occupied cells
// around the foot pivot, using integer bounds so adjacent cells don't leave seams.
export function fitFrame(frame, scale) {
  if (Math.abs(scale-1) < .005) return frame;
  const cells = [];
  for (const c of frame.cells) {
    const x0 = Math.round(c.dx*scale), x1 = Math.round((c.dx+1)*scale);
    const y0 = Math.round(c.dy*scale), y1 = Math.round((c.dy+1)*scale);
    for (let dy=y0; dy<y1; dy++) for (let dx=x0; dx<x1; dx++) cells.push({ ...c, dx, dy });
  }
  return { w: frame.w*scale, h: frame.h*scale, cells };
}
