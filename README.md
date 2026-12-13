# glyphscape

![glyphscape demo: a medieval night scene in coloured ASCII, with swaying grass, twinkling stars and a rippling river](docs/demo.gif)

glyphscape is an animated, coloured ASCII-art wallpaper for [Wallpaper Engine](https://www.wallpaperengine.io/). One small JavaScript rendering core powers three apps: the wallpaper, a [live demo](https://bobbysoony.github.io/glyphscape/) and a paint-style [ASCII editor](https://bobbysoony.github.io/glyphscape/editor/). A Python tool converts photos and GIFs into art.

## Features

- **Presets:** Mountain night, Blinking eye (flipbook) and Medieval night (effect masks), plus your own image or animated GIF, converted live.
- **Flipbook animation:** frames with their own durations.
- **Effect masks:** paint which cells sway (grass, trees), twinkle (stars) or ripple (water).
- **Animations:** Typewriter, Matrix rain, Glitch and Colour wave, on any art. Click the desktop to send a ripple through it.
- **Looks:** full colour, blue glow or retro green, glow and scanlines, and character, LED-dot or halftone-dot glyphs.
- **Editor:** colour brush (it picks the glyph from the colour's brightness), char brush, fill, eraser, effect brush, palette, frames with onion skin, play preview, undo, image import, and one-click save to your wallpaper.

## The Watcher (living scene)

The knight keeps watch above a walled outpost and its hilltop keep. Twenty-two stretches of road wind through strip fields, farmsteads and hedgerows, over three stone bridges and into the gates. The oak, grazing horse and campfire share the ridge with the knight. His standing cloak follows the same gusts as the flags and windmill.

**Watcher detail** changes the character grid while keeping the same view. Ultra is the default. At 1920 × 1080 each Ultra cell covers two by four pixels.

| Preset | Grid | Cells |
| --- | --- | ---: |
| Medium | 640 × 180 | 115,200 |
| High | 800 × 225 | 180,000 |
| Ultra | 960 × 270 | 259,200 |
| 300K | 1031 × 291 | 300,021 |
| 400K | 1194 × 335 | 399,990 |

The 300K and 400K settings use separately painted maps and higher-resolution knight sprites. The extra detail increases the work per frame. Choose a lower setting if motion starts to stutter.

- **Overnight stops.** On some evenings a merchant wagon pulls off the road before sunset. The party puts up a tent and tends a fire while a dog wanders nearby. In the morning they pack up and leave for the gate. Flattened grass and embers fade over the next few hours. Visits follow the calendar, so reopening the scene after midnight restores the same stop.
- **A real clock.** Sun, moon (with its real phase), stars, and window lights follow your local time and the calendar (day length, seasons, snow, autumn leaves, spring blossom). Or run it fast: 1 day per hour, 10 minutes or 2 minutes, or hold dawn, day, dusk or night.
- **Weather** changes by itself in 4-hour spells: clear, cloudy, rain, storms with lightning, snow that settles, and valley fog where only the castle spires poke out. One shared wind drives everything: gusts roll over the grass and fields, trees sway (tops more than trunks), leaves, petals or snow dust blow past, and clouds, smoke, rain, the windmill and every flag follow it.
- **The knight's routine.** He sits by the fire at night, watches the sunrise, walks up to the tree (getting smaller as he goes) and sits against it beside his horse, some days rides out and comes back. He ages over the months (greying, then white) until a successor takes over.
- **Travellers with depth.** Walkers, riders, wagons, caravans, patrols and torch-bearers take random trips along the road network (gate, passes, village, edges), drawn bigger the nearer they are, with 8-step walk cycles matched to the ground they cover. Guards march single file. Horses and carts turn separately at bends, and travellers face up or down the steep lanes. Villagers potter along the lanes by day, sheep graze on the common, chimneys smoke at mealtimes, and hundreds of windows, gate lanterns and wall torches light up after dusk.
- **Rare events.** Dragons and wyverns cross the sky, goblin raids get beaten back, and castle festivals bring lanterns, banners and fireworks.

The landscape comes from `tools/watcher/plains.py`. The painter records material, colour and depth before converting the scene into glyphs. The browser uses these layers to light the landscape and hide distant travellers behind nearer buildings and trees. WebGL draws the grid in a single pass. The scene targets 30 fps and staggers terrain updates across three frames.

- Preview a morning stop at `/watcher/?t=2026-09-16T07:00&weather=cloudy&quality=ultra`. Other controls include `clock`, `season`, `traffic` and `show=camp|dragon|goblins|fireworks`.
- Run `python tools/watcher/standalone.py` to make `dist/The-Watcher.html`. Double-click it and press S for settings. This preview opens at a sample dawn. The main wallpaper follows local time by default.
- The baked grids and sprite atlas are included. To redraw the landscape, install NumPy and Pillow and run `python tools/watcher/bake_base.py --all`. To regenerate the sprites, set `GLYPH_FONT` to a JetBrains Mono TTF and run `python tools/watcher/bake_sprites.py`. Run `python build.py` afterwards.

Auto-update: `python tools/autoupdate.py --install` (once, on the PC that runs Wallpaper Engine) checks GitHub every minute, fast-forwards the checked-out branch and rebuilds, so a pushed change appears on the desktop by itself. It never touches local changes; see `dist/autoupdate.log`.

## How it works

- **Art is data, in layers.** Each artwork is a JSON file of same-shaped grids: `chars` (which glyph is in each cell), `fg` (which palette colour) and an optional `fx` (which effect). They load into flat typed arrays indexed `x + y * cols`. Animated art is a list of `frames`, each with its own `ms`.
- **Effects are pure functions.** Each effect is a function of (cell, time, per-cell hash), so the same code runs in the wallpaper, the editor and Node tests. Each tick builds a display buffer, diffs it against the screen and redraws only the cells that changed.
- **Glyph atlas renderer.** Every glyph is pre-drawn once in every palette colour and shade (normal, dim, bright) on an offscreen canvas, so drawing a cell is one `drawImage` copy. In testing inside Wallpaper Engine this beat `fillText`. Styles and dot modes only change how the atlas is built. Halftone dot sizes come from measuring each glyph's real ink coverage in the font.
- **15 fps, diff-only.** The animation runs on `requestAnimationFrame` (which Wallpaper Engine throttles and pauses) and does work 15 times a second.
- **Cheap glow.** The finished frame is copied to a quarter-size canvas, blurred and screen-blended over the art. That is one extra `drawImage` per changed frame, and no per-glyph `shadowBlur`. Scanlines are a static CSS overlay that never redraws.
- **One core, several shells.** `core/` knows nothing about Wallpaper Engine. `wallpaper/` and `demo/` only feed settings into `core/app.js`, and the editor uses the same renderer.

## Layout

```
core/        shared renderer, effects, art loader, image converter; core/watcher/ is the living scene
wallpaper/   Wallpaper Engine shell
demo/        GitHub Pages demo shell
editor/      paint-style editor
art/         presets + index.json manifest (a wallpaper can't list its own folder); art/watcher/ is the baked scene
watcher/     preview page for the living scene
fonts/       JetBrains Mono (OFL)
tools/       Python image/GIF converter; tools/watcher/ draws and bakes the scene
docs/        research notes, feature list, demo GIF
build.py     builds dist/wallpaper/ (+ project.json) and links it into Wallpaper Engine
```

## Run it

**In a browser:** open the repo folder in VS Code and start Live Server. Then open `/demo/` for the demo, `/editor/` for the editor, or `/wallpaper/` for the bare wallpaper.

**In Wallpaper Engine (one-time setup):**

```
python build.py --link
```

This builds `dist/wallpaper/` and links it into Wallpaper Engine's `projects\myprojects\glyphscape` folder (a Windows junction, no admin needed). It finds Wallpaper Engine in your Steam libraries; if it can't, pass the `myprojects` folder: `python build.py --link "<path to myprojects>"`. Restart Wallpaper Engine once, and **glyphscape** is in your wallpaper list with all its settings already there. Because it's a link, not a copy, later `python build.py` runs and editor saves show up without copying anything.

**Put a photo or GIF on your wallpaper:**

1. Open the editor, click **Import image…** and pick the photo or GIF.
2. Click **Save to wallpaper**. The first time only, pick the `dist/wallpaper` folder (Chrome/Edge).
3. The wallpaper switches to it within 2 seconds (its **Art** setting defaults to *Latest saved from the editor*).

Or skip the editor: in Wallpaper Engine, set **Or pick a picture / GIF** to any file. It's converted live; clear it to go back.

The editor can't save into `myprojects` itself, because Chrome refuses to write anywhere under Program Files, where Steam usually lives. That's why the link exists.

Settings (`build.py` writes them into `project.json`, so they appear in Wallpaper Engine's panel by themselves):

| Key | Type | Values |
|---|---|---|
| `preset` | combo | `latest` (last editor save), `mountain-night`, `blinking-eye`, `medieval-night` |
| `image` | file | any image or animated GIF (overrides the preset; clear it to go back) |
| `detail` | slider | default 120 (characters across), up to 1000. Past about 400 glyphs get too small to read |
| `style` | combo | `full`, `blue`, `green` |
| `glyphs` | combo | `chars`, `led`, `halftone` |
| `animation` | combo | `none`, `typewriter`, `rain`, `glitch`, `wave` |
| `speed` | slider | default 1 (0 freezes effects) |
| `glow` | bool | default off |
| `scanlines` | bool | default off |
| `ripple` | bool | default on (click ripples) |

## Live demo on GitHub Pages

The repo root has an `index.html` that redirects to `demo/`. To publish, go to **Settings > Pages**, set **Source** to *Deploy from a branch*, then pick `main` and `/ (root)`. The demo is then at `https://bobbysoony.github.io/glyphscape/`, and the editor is at `/editor/`.

## Make your own art

**Editor:** open `/editor/`. Paint, add frames, and paint effects with the effect brush (`g` grass, `t` tree, `s` star, `w` water). **Save to wallpaper** (Chrome/Edge) writes the file, adds it to `art/index.json` and makes it the wallpaper's latest art. Pick `dist/wallpaper` to put it on your desktop, or the repo's `art/` folder to add a preset. Elsewhere, **Download** it and drop it into `art/`.

**Converter:** for photos and GIFs:

```
pip install -r tools/requirements.txt
python tools/convert.py photo.jpg art/hike.json --cols 120
python tools/convert.py loop.gif art/loop.json --cols 100 --colours 24
```

Then add the file to `art/index.json`. All GIF frames share one palette, and the brightness is ordered-dithered, so frames don't shimmer.

**File format:** see `art/medieval-night.json`. Custom effects go in an `effects` legend, for example `"f": { "type": "sway", "chars": ">}~", "speed": 2 }`. The types are `sway`, `twinkle` and `ripple`.

## Tests

```
node --test                          # JS core: parsing, flipbook, effects, converter
python -m unittest discover tools    # Python converter
```

## Prior art

[ASCII_Art_Paint](https://github.com/Kirilllive/ASCII_Art_Paint) (MIT) is the closest existing browser ASCII editor. Layered per-cell colour formats like [3a](https://dev.to/asciimoth/3a-a-format-and-tooling-for-creating-ascii-animations-3jcj) and REXPaint inspired the layer model. Paul Bourke's ramp is used for brightness.

## Art and licences

Code is MIT. The bundled font is OFL 1.1 (`fonts/OFL.txt`). Presets in `art/` are original work by the author. Only add art you made, or art you have the rights to.
