// The map is painted in perspective. Measure each segment in both screen cells
// (the simulation clock) and local strides (space between members of a party).
import { clamp, lerp } from './world.js';
import { endView } from './endviews.js';

export function roadPath(points, sizes) {
  const pts = [points[0]], length = [0], steps = [0];
  const size = y => {
    const r = clamp(y,0,sizes.length-1), j = Math.floor(r);
    return lerp(sizes[j], sizes[j+1] ?? sizes[j], r-j);
  };
  for (const p of points.slice(1)) {
    const q = pts.at(-1), x = p[0]-q[0], y = p[1]-q[1];
    if (!x && !y) continue;
    pts.push(p);
    length.push(length.at(-1) + Math.hypot(x,y));
    steps.push(steps.at(-1) + Math.hypot(x,3.4*y)/size((p[1]+q[1])/2));
  }
  function sample(metric, d) {
    let lo = 0, hi = metric.length-1;
    while (hi-lo > 1) {
      const mid = (lo+hi)>>1;
      if (metric[mid] < d) lo = mid;
      else hi = mid;
    }
    const t = (d-metric[lo])/(metric[hi]-metric[lo]);
    const a = pts[lo], b = pts[hi];
    const x = lerp(a[0],b[0],t), y = lerp(a[1],b[1],t);
    return { x, y, dx:b[0]-a[0], dy:b[1]-a[1], u:size(y), s:lerp(steps[lo],steps[hi],t) };
  }
  const len = length.at(-1), total = steps.at(-1);
  return {
    pts, len, total,
    at(d) { return d>len ? null : sample(length,d); },
    distance(d) { return sample(length,d).s; },
    pose(s, direction=1) {
      // Allow for roundoff when subtracting the last inter-axle gap.
      if (s < -1e-8 || s > total+1e-8) return null;
      s = clamp(s,0,total);
      const p = sample(steps,s);
      // Look ahead and behind the axle so that short segments and sharp
      // junctions can't make the whole wagon snap from left to right.
      const a = sample(steps, Math.max(0,s-1.15)), b = sample(steps, Math.min(total,s+1.15));
      return { ...p, dx:direction*(b.x-a.x), dy:direction*(b.y-a.y) };
    },
  };
}

// Every member has a separate foot or axle location along the same curve.
// A formation remains on the map until the last member clears the gate.
export function formation(name) {
  if (name === 'patrol') return [[name,0],[name,3.7],[name,7.4]];
  if (name === 'goblins') return [['goblin',0],['goblin',2.45],['goblin',4.9]];
  if (name === 'mule') return [['mule',0],['walker-merchant',2.9]];
  if (name === 'caravan' || name.startsWith('wagon-')) {
    const teams = name === 'caravan' ? [2,1,0] : [name.at(-1)];
    return teams.flatMap((id,i)=>[['draft-'+id,9*i],['cart-'+id,9*i+3.6]]);
  }
  return [[name,0]];
}

export function createTraffic({gi, pick, sprites, stamp, shadow}) {
  const cache = new Map();
  // Split the baked side view at the hitch. Move the pivot of each part
  // from the centre of the old picture to its own contact with the ground.
  function side(name, u, index) {
    const draft = name.startsWith('draft-'), cart = name.startsWith('cart-');
    const art = draft || cart ? 'wagon-'+name.at(-1) : name;
    const v = pick(sprites,art,u), f = v.frames[Math.floor(index*v.frames.length/8)];
    const person = art.startsWith('walker-');
    const pivot = (draft ? 1.55 : cart ? -1.94 : person ? .4 : name === 'mule' ? .18 : 0)*v.u;
    const cells = f.cells.filter(c=>draft ? c.dx>=-.3*v.u : cart ? c.dx<-.3*v.u : name!=='mule' || c.dx> -1.84*v.u);
    const foot = Math.max(...cells.map(c=>c.dy));
    return {cells:cells.map(c=>({...c, dx:c.dx-Math.round(pivot), dy:c.dy-foot})), u:v.u};
  }
  function frame(name, at, index) {
    const u = Math.max(2,Math.round(at.u));
    const cart = name.startsWith('cart-');
    const steep = Math.abs(at.dy) > Math.abs(at.dx)*(cart ? .24 : .48);
    const key = [name,u,index,steep ? (at.dy>0?'front':'back'):'side'].join('/');
    if (!cache.has(key)) {
      if (cache.size >= 600) cache.clear();
      const id = name==='patrol' ? 'walker-guard' : name;
      cache.set(key,steep ? endView(gi,id,u,at.dy>0,index) : side(name,u,index));
    }
    const image = cache.get(key);
    if (steep && cart) {
      // Sweep the wagon's end section down its centre line. The near end
      // covers the far one, exposing more of the roof as the road turns.
      const cells = new Map(), len = Math.hypot(at.dx,3.4*at.dy);
      const x = at.dx * 1.36*u/len, y = at.dy * 1.36*u/len;
      const n = Math.ceil(2*Math.hypot(x,y));
      for (let i=0;i<=n;i++) {
        const t = (2*i/n-1)*Math.sign(y);
        const a = Math.round(t*x), b = Math.round(t*y);
        for (const c of image.cells) {
          // Leave room beneath the wagon between the two axles.
          if (c.dy > -.26*u && Math.abs(t)<.78) continue;
          const dx = a+c.dx, dy = b+c.dy;
          const shade = i===n ? 1 : (i%Math.max(2,Math.round(n/4))===0 ? .65 : .87);
          cells.set(dy*256+dx, {...c,dx,dy,col:c.col.map(v=>Math.round(v*shade))});
        }
      }
      return {cells:[...cells.values()]};
    }
    if (steep) return image;
    // Project horizontal distances onto the road. The upper body stays
    // vertical while hooves and wheels sit on the lane's local incline.
    const slope = at.dy / (Math.abs(at.dx) || 1);
    const across = 1/Math.hypot(1,3.35*slope);
    const wide = /^(cart|draft|mule|rider)/.test(name);
    const scale = at.u/image.u, stretch = scale*(wide ? across : .74+.26*across);
    const cells = [];
    for (const c of image.cells) {
      const x0 = Math.round(c.dx*stretch), x1 = Math.round((c.dx+1)*stretch);
      for (let dx=x0;dx<x1;dx++) {
        const offset = Math.round(clamp(dx,-.79*u,.79*u)*slope*(wide ? .72 : .32));
        const y0 = Math.round(c.dy*scale), y1 = Math.round((c.dy+1)*scale);
        for (let dy=y0;dy<y1;dy++) cells.push({...c,dx,dy:dy+offset});
      }
    }
    return {cells, flip:at.dx<0};
  }

  function add(queue, road, name, distance, direction=1, moving=true) {
    const group = formation(name);
    let horse;
    for (let i=0;i<group.length;i++) {
      const [role, gap] = group[i], s = distance-gap*direction;
      const at = road.pose(s,direction);
      if (!at) continue;
      const stride = /^(draft|cart|rider|mule)/.test(role) ? 1.45 : .94;
      const phase = moving ? Math.floor((s*direction/stride+i*.29)*8)&7 : 2;
      const entry = {role, at, phase};
      if (role.startsWith('draft-')) horse = at;
      if (role.startsWith('cart-')) { entry.hitch = horse; horse = null; }
      queue.push(entry);
    }
    return direction>0 ? distance-group.at(-1)[1] <= road.total : distance+group.at(-1)[1]>=0;
  }

  function draw(queue) {
    queue.sort((a,b)=>a.at.y-b.at.y);
    for (const {role,at} of queue) {
      const wide = /^(cart|draft|rider|mule)/.test(role);
      shadow?.(at,Math.ceil(at.u*(wide ? .89 : .44)));
    }
    for (const {at,hitch} of queue) if (hitch) {
      const n = Math.ceil(Math.max(Math.abs(hitch.x-at.x),Math.abs(hitch.y-at.y)));
      const g = gi.get(Math.abs(at.x-hitch.x)<n*.3 ? '|' : '-');
      for (let j=0;j<n;j++) {
        const t = j/n;
        stamp({cells:[{dx:0,dy:0,g,col:[107,71,38]}]}, lerp(at.x,hitch.x,t),
          lerp(at.y-.44*at.u,hitch.y-.54*hitch.u,t), {depth:lerp(at.y,hitch.y,t)});
      }
    }
    for (const {role,at,phase} of queue) {
      const f = frame(role,at,phase);
      stamp(f,at.x,at.y,{flip:f.flip,depth:at.y});
    }
  }
  return {add,draw};
}
