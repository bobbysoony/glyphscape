// WebGL text grid: a cols x rows grid where every cell has its own glyph, colour, background and glow.
// Why WebGL and not the 2D renderer: a living scene relights up to 399,990 cells as the sun moves,
// and redrawing that many glyphs on a 2D canvas 15 times a second costs real CPU behind your windows.
// Here the CPU only fills three small textures (one pixel per cell) and the GPU draws every glyph in one pass.
import { FONT_FAMILY } from './renderer.js';

const VERT = `
attribute vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }`;

const FRAG = `
precision highp float;
uniform sampler2D uCells;   // rgb = glyph colour, a = glyph index
uniform sampler2D uBg;      // rgb = cell background
uniform sampler2D uGlow;    // rgb = light the cell gives off (sampled smoothly, so it spreads)
uniform sampler2D uAtlas;   // every glyph once, white, with a 1px gap so smooth sampling doesn't bleed
uniform vec2 uRes, uGrid, uCell, uOff, uAtlasCells, uAtlasPx, uGlyphPx;
uniform float uGlowAmt;
void main() {
  vec2 px = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y) - uOff;
  vec2 g = px / uCell;
  vec2 cell = floor(g);
  if (cell.x < 0.0 || cell.y < 0.0 || cell.x >= uGrid.x || cell.y >= uGrid.y) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec2 uv = (cell + 0.5) / uGrid;
  vec4 c = texture2D(uCells, uv);
  float idx = floor(c.a * 255.0 + 0.5);
  vec2 slot = vec2(mod(idx, uAtlasCells.x), floor(idx / uAtlasCells.x));
  vec2 apx = slot * (uGlyphPx + 2.0) + 1.0 + fract(g) * uGlyphPx;
  float ink = texture2D(uAtlas, apx / uAtlasPx).a;
  vec3 col = mix(texture2D(uBg, uv).rgb, c.rgb, ink);
  // glow: a soft blur of the light layer, a few taps wide
  vec2 gp = g / uGrid, d = 1.0 / uGrid;
  vec3 glow = texture2D(uGlow, gp).rgb * 0.3;
  glow += (texture2D(uGlow, gp + vec2(d.x * 2.0, 0.0)).rgb + texture2D(uGlow, gp - vec2(d.x * 2.0, 0.0)).rgb
         + texture2D(uGlow, gp + vec2(0.0, d.y)).rgb + texture2D(uGlow, gp - vec2(0.0, d.y)).rgb) * 0.12;
  glow += (texture2D(uGlow, gp + vec2(d.x * 4.0, d.y * 2.0)).rgb + texture2D(uGlow, gp - vec2(d.x * 4.0, d.y * 2.0)).rgb
         + texture2D(uGlow, gp + vec2(d.x * 4.0, -d.y * 2.0)).rgb + texture2D(uGlow, gp - vec2(d.x * 4.0, -d.y * 2.0)).rgb) * 0.055;
  gl_FragColor = vec4(col + glow * uGlowAmt, 1.0);
}`;

export function createGrid(canvas, cols, rows, charset) {
  const gl = canvas.getContext('webgl', { antialias: false, alpha: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error('this scene needs WebGL');
  const prog = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(prog, s);
  }
  gl.linkProgram(prog);
  gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const aPos = gl.getAttribLocation(prog, 'aPos');
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  const U = name => gl.getUniformLocation(prog, name);

  function texture(unit, name, smooth) {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
                          [gl.TEXTURE_MIN_FILTER, smooth ? gl.LINEAR : gl.NEAREST], [gl.TEXTURE_MAG_FILTER, smooth ? gl.LINEAR : gl.NEAREST]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.uniform1i(U(name), unit);
    return t;
  }
  const tex = { cells: texture(0, 'uCells', false), bg: texture(1, 'uBg', false), glow: texture(2, 'uGlow', true), atlas: texture(3, 'uAtlas', true) };
  const n = cols * rows;
  // The scene writes straight into these; draw() uploads them
  const buf = { glyph: new Uint8Array(n), fg: new Uint8ClampedArray(n * 3), bg: new Uint8ClampedArray(n * 3), glow: new Uint8ClampedArray(n * 3) };
  const cellsRGBA = new Uint8Array(n * 4);
  const ATLAS_COLS = 16;
  let glowAmt = 1, atlasKey = '';

  function buildAtlas(glyphW) {
    const glyphH = glyphW * 2;
    const c = document.createElement('canvas');
    const arows = Math.ceil(charset.length / ATLAS_COLS);
    c.width = ATLAS_COLS * (glyphW + 2); c.height = arows * (glyphH + 2);
    const ctx = c.getContext('2d');
    ctx.font = `${glyphH / 1.2}px "${FONT_FAMILY}"`;   // JetBrains Mono at line height 1.2 has 1:2 cells
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = '#fff';
    charset.forEach((ch, i) => {
      const x = (i % ATLAS_COLS) * (glyphW + 2) + 1, y = Math.floor(i / ATLAS_COLS) * (glyphH + 2) + 1;
      ctx.save(); ctx.beginPath(); ctx.rect(x, y, glyphW, glyphH); ctx.clip();
      ctx.fillText(ch, x + glyphW / 2, y + glyphH / 2);
      ctx.restore();
    });
    gl.activeTexture(gl.TEXTURE3);
    gl.bindTexture(gl.TEXTURE_2D, tex.atlas);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    gl.uniform2f(U('uAtlasCells'), ATLAS_COLS, arows);
    gl.uniform2f(U('uAtlasPx'), c.width, c.height);
    gl.uniform2f(U('uGlyphPx'), glyphW, glyphH);
  }

  function layout() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(canvas.clientWidth * dpr);
    canvas.height = Math.round(canvas.clientHeight * dpr);
    gl.viewport(0, 0, canvas.width, canvas.height);
    // Fit one 16:9 view at every detail level. The two densest grids
    // approximate 1:2 cells, so use both dimensions to keep the framing exact.
    const width = Math.max(canvas.width, canvas.height * 16 / 9);
    const cw = width / cols, ch = width * 9 / 16 / rows;
    gl.uniform2f(U('uRes'), canvas.width, canvas.height);
    gl.uniform2f(U('uGrid'), cols, rows);
    gl.uniform2f(U('uCell'), cw, ch);
    gl.uniform2f(U('uOff'), (canvas.width - cw * cols) / 2, (canvas.height - ch * rows) / 2);
    const glyphW = Math.max(6, Math.round(cw));
    if (String(glyphW) !== atlasKey) { atlasKey = String(glyphW); buildAtlas(glyphW); }
  }

  function upload(t, unit, format, data) {
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, format, cols, rows, 0, format, gl.UNSIGNED_BYTE, data);
  }

  return {
    buf,
    glyphIndex: new Map(charset.map((c, i) => [c, i])),
    layout,
    setGlow(v) { glowAmt = v; },
    draw() {
      const { glyph, fg } = buf;
      for (let i = 0, j = 0, k = 0; i < n; i++, j += 4, k += 3) {
        cellsRGBA[j] = fg[k]; cellsRGBA[j + 1] = fg[k + 1]; cellsRGBA[j + 2] = fg[k + 2]; cellsRGBA[j + 3] = glyph[i];
      }
      upload(tex.cells, 0, gl.RGBA, cellsRGBA);
      upload(tex.bg, 1, gl.RGB, buf.bg);
      upload(tex.glow, 2, gl.RGB, buf.glow);
      gl.uniform1f(U('uGlowAmt'), glowAmt);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    },
  };
}
