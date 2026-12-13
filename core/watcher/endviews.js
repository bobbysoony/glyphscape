// Along a steep lane we see the front or back of a traveller.
// Coordinates are in standing heights above the point on the road. A column
// is half a row wide. The caller caches these like the side-view atlas.
const mirror = { '/': '\\', '\\': '/', '(': ')', ')': '(', '<': '>', '>': '<' };
const cloth = {
  guard: 0xab3530, merchant: 0x88416e, pilgrim: 0x78654c, hunter: 0x50723c,
  messenger: 0x337099, peasant: 0x998663, commander: 0xac292a, knight: 0x355aa4,
  'knight-green': 0x38844e, 'knight-purple': 0x783896, squire: 0x987442,
  banner: 0x395a94, goblin: 0x74512d,
};
const coats = {
  0: 0xb8925a, 1: 0x8a5230, 2: 0xa8a6a2, mule: 0xb8925a,
  squire: 0xb8925a, knight: 0xa8a6a2, 'knight-green': 0xa85a2a,
  'knight-purple': 0xdcd8d0, commander: 0x4a4240, banner: 0x8a5230, messenger: 0xa85a2a,
};
const iron = 0x99a7b5, leather = 0x4b3325, boots = 0x30241f, brass = 0xd3a355;
const stone = 0x262027, wood = 0x986337, skin = 0xd79967;
const sin = Math.sin;

export function endView(gi, name, u, toward, frame) {
  const phase = frame * Math.PI / 4, step = sin(phase), bounce = .018 * sin(2 * phase);
  const key = name.slice(name.indexOf('-') + 1);
  const rider = name.startsWith('rider-'), mule = name === 'mule';
  const cart = name.startsWith('cart-'), draft = name.startsWith('draft-');
  const green = name === 'goblin', guard = key === 'guard';
  const coat = coats[key] ?? coats[0], tunic = cloth[key] ?? cloth.peasant;
  const points = new Map();
  function mark(dx, h, ch, paint, light = 1) {
    const col = [paint >> 16, paint >> 8 & 255, paint & 255].map(c => Math.min(255, Math.round(light * c)));
    const g = gi.get(ch);
    points.set(h * 256 + dx, { dx, dy: -h, g, gm: gi.get(mirror[ch]) ?? g, col, emit: false });
  }
  const at = (x, h, ...args) => mark(Math.round(2*u*x), Math.round(u*h), ...args);
  // A shaded scanline with narrow shaded edges reads at 4 rows and at 16.
  function band(x, y, radius, colour, ch = '%', light = 1) {
    const cx = x*2*u, r = radius*2*u, h = Math.round(y*u);
    const a = Math.min(Math.round(cx), Math.ceil(cx-r));
    const b = Math.max(Math.round(cx), Math.floor(cx+r));
    for (let j=a; j<=b; j++) {
      const t = (j-cx) / Math.max(1,r);
      const c = a === b ? ch : j === a ? '(' : j === b ? ')' : ch;
      mark(j,h,c,colour,light * (1.06 - .27*t*t - .17*t));
    }
  }
  function shape(x, base, top, radius, paint, ch, curve = 0) {
    const a = Math.round(u*base), b = Math.round(u*top);
    for (let h=a; h<=b; h++) {
      const z = 2*(h-a)/Math.max(1,b-a)-1;
      band(x,h/u,radius*(1-curve*z*z),paint,ch,1+.17*z);
    }
  }

  function person() {
    const robe = key === 'pilgrim' || key === 'merchant';
    const metal = guard || (rider && key !== 'messenger');
    const face = green ? 0x8dad49 : skin;
    const y = .86 + bounce;
    const x = (toward ? -1 : 1) * .028 * step;
    const size = green ? .6 : 1;
    const lift = rider ? .49 : 0;
    const hip = lift + size*(.47+bounce), shoulder = lift + size*(.79+bounce);
    const head = lift + size*(.91+bounce);
    for (const s of [-1,1]) {
      const stride = s*step;
      if (!rider) {
        const ankle = s*(.079 + .012*stride);
        const rise = Math.max(0,stride)*.12;
        shape(ankle,rise,hip,.036,leather,'|');
        band(ankle,rise,.049,boots,stride > .4 ? '/' : '_');
        band(ankle, .24*size + rise*.6, .049, leather, stride < 0 ? '/' : '\\');
      }
      const reach = rider ? y : hip + .06*stride;
      const elbow = x + s*(rider ? .19 : .161 + .015*stride);
      shape(elbow,reach,shoulder,.05,metal ? iron : tunic,'|');
      band(elbow,reach,.038,metal ? leather : face,'+');
    }
    shape(x,robe ? .13 : hip-.05,shoulder,.143,tunic,'#',.19);
    band(x,hip+.08*size,.14,leather,'=');
    if (toward && u>=8) at(x,hip+.08*size,'+',brass);
    if (!toward && (robe || key === 'commander')) {
      shape(x,hip-.15,shoulder,.164,tunic,'M',.12);
      at(x+.04,shoulder-.07,'/',tunic,.6);
    }
    band(x,shoulder,.168,metal ? iron : tunic,'~');
    shape(x,head-.08*size,head+.06*size,.087,green ? face : toward ? face : boots,'o',.2);
    if (green) {
      for (const s of [-1,1]) at(x+s*.128,head+.03,s<0?'<':'>',face);
      if (toward) at(x,head,'=',stone);
    } else {
      const hood = metal ? iron : key === 'peasant' ? leather : tunic;
      band(x,head+.053,.084,hood,'^',1.17);
      band(x,head+.015,key === 'merchant' || guard ? .113 : .094,hood,'=');
      if (toward && u>8) at(x,head-.036,metal ? '-' : 'o',metal ? stone : skin);
    }
    if (key === 'banner' || key === 'pilgrim') {
      const top = key === 'banner' ? 1.58 : .81;
      shape(-.29,rider ? .52 : 0,top,0,wood,'|');
      if (rider) {
        band(-.45,top,.16,cloth.commander,'~');
        band(-.44,top-.077,.13,cloth.commander,'=',.83);
        at(-.29,top,'+',brass);
      }
    }
  }

  function horse() {
    const mane = coat === coats[2] || key === 'knight-purple' ? 0xd5cdc0 : boots;
    // The far hooves land a little higher on the projected road.
    for (const far of [true,false]) for (const side of [-1,1]) {
      const beat = side * sin(phase + (far ? 1.57 : 0));
      const x = side*(far ? .064 : .137 + .02*beat);
      const lift = (far ? .13 : 0) + .096*Math.max(0,beat);
      shape(x,lift,.39,.035,far ? leather : coat,'|');
      band(x,lift,.04,boots,'_');
      band(x,.22+.04*beat,.041,coat,beat > 0 ? '/' : '\\',far ? .55 : .85);
    }
    shape(0,.35,.88+bounce,.215,coat,'%',.48);
    band(0,.60,.218,leather,'=');
    if (rider) {
      person();
      for (const s of [-1,1]) {
        shape(s*.227,.54,.82,.049,leather,'|');
        band(s*.227,.54,.059,boots,'_');
      }
    }
    if (mule) for (const s of [-1,1]) {
      shape(s*.215,.59,.91,.107,wood,'#',.18);
      band(s*.215,.76,.105,leather,'=');
    }
    const nx = .032*step, poll = 1.05 + bounce;
    for (const side of [-1,1]) {
      const ex = nx+side*.071;
      shape(ex,poll,poll+(mule ? .137 : .066),.022,coat,side<0?'/':'\\');
    }
    if (toward) {
      shape(nx,.66+bounce,poll,.105,coat,'%',.34);
      for (const side of [-1,1]) at(nx+side*.08,poll-.086,'*',stone);
      band(nx,poll-.16,.106,leather,'=');
      band(nx,poll-.29,.079,boots,'o');
      at(nx,poll-.16,'+',brass);
    } else {
      if (!rider) shape(nx,.8,poll,.086,mane,'M',.22);
      for (let i=0; i<=u*.5; i++) {
        const t = i/(u*.5);
        band(.098*t*sin(phase-t*2),.73-i/u,.053-.02*t,mane,'/');
      }
    }
  }

  function wagon() {
    const cover = key === '0' ? 0xd8ccaa : 0xa54331;
    for (const s of [-1,1]) {
      shape(s*.53,0,.41,.05,boots,'|');
    }
    shape(0,.28,.65,.50,wood,'=');
    for (const s of [-1,1]) shape(s*.43,.27,.65,.028,leather,'|');
    band(0,.31,.54,leather,'=');
    band(0,.63,.50,wood,'-',1.26);
    if (key === '2') {
      for (const x of [-.314,0,.314]) {
        shape(x,.67,1.14,.146,wood,'%',.17);
        for (const y of [.74,1.04]) band(x,y,.144,boots,'=');
      }
    } else {
      const h = Math.round(.67*u), top = Math.round(1.47*u);
      for (let i=h; i<=top; i++) {
        const t = (i-h)/Math.max(top-h,1);
        const r = .504*Math.sqrt(1-t*t);
        band(0,i/u,r,cover,'#',.77+.47*t);
        if (t<.8 && u>=5) {
          band(0,i/u,r*(.66-t*.34),leather,':',.51);
          if (t<.19) band(0,i/u,.23,wood,'=');
        }
      }
    }
    for (const s of [-1,1]) at(s*.53,.19,frame%2 ? "*" : "+",wood);
    if (toward && u>=5) {
      shape(-.16,.64,.95,.13,cloth.peasant,'#');
      band(-.16,1.03,.077,skin,'o');
      band(-.16,1.11,.105,leather,'=');
    }
  }

  // Below five rows an entire boot is a single mark. Keep the empty
  // space between feet, and alternate the planted foot rather than letting
  // both ankles round to the central column.
  function distantWalker() {
    const h = Math.max(1,Math.round(u*(green ? .57 : 1))-1);
    const s = frame < 4 ? 1 : -1;
    mark(s,0,'_',boots);
    if (frame%4 !== 2) mark(-s,0,s>0 ? '/' : '\\',leather);
    for (let j=1; j<h; j++) band(0,j/u,.15,tunic,'#');
    mark(0,h,green?'o':guard?'=':'^',green ? 0x92ae54 : guard ? iron : toward ? skin : leather);
  }

  if (cart) wagon();
  else if (draft || mule || rider) horse();
  else if (u<5) distantWalker();
  else person();
  return {cells: [...points.values()]};
}
