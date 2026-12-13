import { RAMP, BAYER4 } from './convert.js';
import { EXTRA_GLYPHS, RAIN_COLOUR } from './effects.js';

export const isVideo = file => file.type.startsWith('video/') || /\.(mp4|webm|mov|m4v|ogv|ogg|mkv|avi)$/i.test(file.name);

// All possible peak-normalised RGB triples at four levels per channel.
// Keep indices stable across frames so the renderer can reuse its atlas.
const colours = [], lookup = new Uint8Array(64);
const keys = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJK';
for (let i = 0; i < 64; i++) {
  const rgb = [i >> 4, i >> 2 & 3, i & 3];
  if (!rgb.includes(3)) continue;
  lookup[i] = colours.length;
  colours.push('#' + rgb.map(v => (v * 85).toString(16).padStart(2, '0')).join(''));
}

export function videoGrid(cols, width, height) {
  const rows = Math.max(1, Math.round(height / width * cols / 2));
  const n = cols * rows;
  if (!width || !height || cols > 1000 || rows > 4096 || n > 600000)
    throw new Error('Check the video track or reduce Detail.');
  const frame = { charIdx: new Uint8Array(n), colIdx: new Uint8Array(n), ms: Infinity };
  return {
    cols, rows, bg: '#05070f', charset: [...RAMP, ...EXTRA_GLYPHS], colours: [...colours, RAIN_COLOUR],
    frames: [frame], fxIdx: new Uint8Array(n), effects: [],
    update(data) {
      // Fixed exposure avoids flicker on scene changes.
      for (let i = 0; i < n; i++) {
        const r = data[i*4], g = data[i*4+1], b = data[i*4+2];
        const lum = (2126*r + 7152*g + 722*b) / 2550000;
        const d = BAYER4[((i / cols) & 3) * 4 + (i % cols & 3)];
        frame.charIdx[i] = Math.round(lum * (RAMP.length - 1) + d);
        const k = 3 / Math.max(r, g, b, 1);
        frame.colIdx[i] = lookup[Math.round(r*k)*16 + Math.round(g*k)*4 + Math.round(b*k)];
      }
    },
    snapshot(ms) {
      const chars = [], fg = [];
      for (let y = 0; y < rows; y++) {
        let line = '', ink = '';
        for (let i = y * cols; i < (y+1) * cols; i++) {
          line += RAMP[frame.charIdx[i]];
          ink += frame.charIdx[i] ? keys[frame.colIdx[i]] : ' ';
        }
        chars.push(line); fg.push(ink);
      }
      return { ms, chars, fg };
    },
  };
}

function waitFor(video, event, signal) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(new Error('Video timed out. Try a shorter clip or WebM.')), 20000);
    function finish(error) {
      clearTimeout(timer);
      video.removeEventListener(event, ready);
      video.removeEventListener('error', failed);
      signal.removeEventListener('abort', cancel);
      if (error) reject(error); else resolve();
    }
    const ready = () => finish();
    const failed = () => finish(new Error('Cannot decode this video. Try WebM (VP9) or MP4 (H.264).'));
    const cancel = () => finish(signal.reason);
    video.addEventListener(event, ready);
    video.addEventListener('error', failed);
    signal.addEventListener('abort', cancel);
    if (signal.aborted) cancel();
  });
}

async function openVideo(url, cols, signal) {
  signal.throwIfAborted();
  const video = document.createElement('video');
  video.muted = video.playsInline = video.loop = true;
  video.preload = 'auto';
  signal.addEventListener('abort', () => {
    video.pause();
    video.removeAttribute('src');
    video.load();
  }, { once: true });
  const ready = waitFor(video, 'loadeddata', signal);
  video.src = url;
  await ready;
  const art = videoGrid(cols, video.videoWidth, video.videoHeight);
  const ctx = new OffscreenCanvas(cols, art.rows).getContext('2d', { willReadFrequently: true });
  function sample() {
    if (video.readyState < 2) return;
    ctx.drawImage(video, 0, 0, cols, art.rows);
    art.update(ctx.getImageData(0, 0, cols, art.rows).data);
  }
  sample();
  return { video, art, sample };
}

export async function liveVideo(url, cols, signal) {
  const { video, art, sample } = await openVideo(url, cols, signal);
  await video.play();
  return { ...art, sample };
}

// Bound the editable document, including the per-cell arrays used by the editor.
export function clipLength(seconds, cells) {
  if (!Number.isFinite(seconds) || seconds <= 0 || seconds > 60)
    throw new Error('Use a clip up to 60 seconds or play the full video in the demo.');
  const count = Math.min(Math.ceil(seconds * 15), 450, Math.floor(2000000 / cells));
  if (count < seconds * 2) throw new Error('Reduce the grid width or trim the clip for editing.');
  return count;
}

export async function importVideo(file, cols, controller, progress) {
  const url = URL.createObjectURL(file);
  try {
    const { signal } = controller;
    const { video, art, sample } = await openVideo(url, cols, signal);
    const duration = video.duration;
    const count = clipLength(duration, cols * art.rows);
    const frames = [];
    for (let i = 0; i < count; i++) {
      if (i) {
        const ready = waitFor(video, 'seeked', signal);
        video.currentTime = duration * i / count;
        await ready;
        sample();
      }
      const end = n => Math.round(n * duration * 1000 / count);
      frames.push(art.snapshot(Math.max(1, end(i+1) - end(i))));
      progress(i + 1, count);
    }
    const palette = Object.fromEntries(colours.map((c, i) => [keys[i], c]));
    return { bg: art.bg, palette, frames };
  } finally {
    controller.abort();
    URL.revokeObjectURL(url);
  }
}
