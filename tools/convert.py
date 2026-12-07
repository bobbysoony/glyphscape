"""Convert an image or animated GIF into a glyphscape art file.

    python tools/convert.py photo.jpg art/hike.json --cols 120
    python tools/convert.py loop.gif art/loop.json --cols 100 --colours 24

Each cell gets a glyph from its brightness and a colour from its average colour.
All frames share one palette, so colours don't flicker between frames, and the
brightness is ordered-dithered (Bayer), which stays still between frames where
error diffusion would shimmer.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence

RAMP = " .:-=+*#%@"            # Paul Bourke's 10-step ramp, dark to light
CELL_ASPECT = 2.0               # cells are twice as tall as wide
KEYS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"   # palette keys, one char each
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5


def load_frames(path):
    """RGB frames and their durations in ms. GIF frames after the first come
    out composited by Pillow; a missing duration defaults to 100 ms."""
    img = Image.open(path)
    frames, durations = [], []
    for f in ImageSequence.Iterator(img):
        frames.append(f.convert("RGB"))
        durations.append(int(f.info.get("duration") or 100))
    return frames, durations


def to_cells(frame, cols):
    """Average colour per cell, as a float array (rows, cols, 3) in 0..1."""
    rows = max(1, round(frame.height / frame.width * cols / CELL_ASPECT))
    small = frame.resize((cols, rows), Image.Resampling.BOX)   # BOX = true average of each cell
    return np.asarray(small, dtype=np.float32) / 255


def luminance(cells):
    return cells @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def glyphs(cells, lo, hi, contrast=1.0):
    """Glyph index into RAMP for each cell, from dithered luminance stretched to lo..hi."""
    lum = (luminance(cells) - lo) / max(hi - lo, 1e-6)
    lum = np.clip((lum - 0.5) * contrast + 0.5, 0, 1)
    h, w = lum.shape
    dither = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    steps = len(RAMP) - 1
    return np.clip(np.floor(lum * steps + 0.5 + dither), 0, steps).astype(int)   # dither in [-0.5, 0.44), so pure black and white stay clean


def normalise(cells):
    """Push each colour to full brightness: the glyph already shows how dark a cell is,
    so the colour only needs to carry hue. Without this dark scenes go muddy."""
    peak = cells.max(axis=2, keepdims=True)
    return np.where(peak > 0.02, cells / np.maximum(peak, 1e-6), 0)


def convert(frames, durations, cols=120, colours=16, contrast=1.0, name="untitled"):
    cells = [to_cells(f, cols) for f in frames]
    colour_cells = [normalise(c) for c in cells]
    # One shared palette: quantise every frame stacked into a single image
    stacked = np.concatenate(colour_cells, axis=0)
    pal_img = Image.fromarray((stacked * 255).astype(np.uint8)).quantize(colours, dither=Image.Dither.NONE)
    pal = np.array(pal_img.getpalette()[: colours * 3]).reshape(-1, 3)
    idx = np.asarray(pal_img)
    rows = cells[0].shape[0]
    used = sorted(set(idx.flatten().tolist()))
    key_of = {p: KEYS[n] for n, p in enumerate(used)}

    # Stretch brightness over all frames at once (stretching per frame would flicker).
    # Percentiles ignore a few stray bright pixels; the floor keeps near-black as spaces.
    all_lum = np.concatenate([luminance(c).ravel() for c in cells])
    lo, hi = np.percentile(all_lum, 2), np.percentile(all_lum, 99.5)
    lo = max(lo, 0.06)
    out_frames = []
    for n, c in enumerate(cells):
        g = glyphs(c, lo, hi, contrast)
        ci = idx[n * rows:(n + 1) * rows]
        chars = ["".join(RAMP[v] for v in row) for row in g]
        fg = ["".join(key_of[v] if RAMP[gv] != " " else " " for v, gv in zip(crow, grow)) for crow, grow in zip(ci, g)]
        out_frames.append({"ms": durations[n], "chars": chars, "fg": fg})

    art = {
        "name": name, "author": "", "licence": "", "bg": "#05070f",
        "palette": {key_of[p]: "#%02x%02x%02x" % tuple(pal[p]) for p in used},
    }
    if len(out_frames) == 1:
        art.update(chars=out_frames[0]["chars"], fg=out_frames[0]["fg"])
    else:
        art["frames"] = out_frames
    return art


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--cols", type=int, default=120, help="characters across (default 120)")
    ap.add_argument("--colours", type=int, default=16, help="palette size, max 62 (default 16)")
    ap.add_argument("--contrast", type=float, default=1.0, help="brightness contrast (default 1.0)")
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    if not 1 <= a.colours <= len(KEYS):
        ap.error(f"--colours must be 1 to {len(KEYS)}")
    frames, durations = load_frames(a.src)
    art = convert(frames, durations, a.cols, a.colours, a.contrast, a.name or Path(a.src).stem)
    Path(a.out).write_text(json.dumps(art, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{a.out}: {a.cols} cols, {len(frames)} frame(s), {len(art['palette'])} colours")


if __name__ == "__main__":
    main()
