# glyphscape

glyphscape is an animated, coloured ASCII-art wallpaper for [Wallpaper Engine](https://www.wallpaperengine.io/), built on a small JavaScript rendering core that will also power a live demo and a paint-style ASCII editor.

> Status: build step 1 of 7, a static preset on the desktop. Animation, effects and the editor are next (see [docs/features.txt](docs/features.txt)).

## How it works

- **Art is data, in layers.** Each artwork is a JSON file of same-shaped grids: `chars` (which glyph goes in each cell) and `fg` (which palette colour). They load into flat typed arrays indexed `x + y * cols`. An effect layer (which cells sway, twinkle or ripple) comes next.
- **Glyph atlas renderer.** At startup every glyph is drawn once in every palette colour onto an offscreen canvas. Drawing a cell is then a single `drawImage` copy, with no per-cell text rendering. In testing inside Wallpaper Engine this beat `fillText`.
- **Measured cells.** The detail setting fixes the number of columns (default 120). Cell height comes from the real font's measurements, so the grid fits any screen or aspect ratio.
- **One core, several shells.** `core/` knows nothing about Wallpaper Engine; `wallpaper/` is a thin shell that feeds it settings.

## Layout

```
core/        shared renderer (glyph atlas, art loader)
wallpaper/   Wallpaper Engine shell
art/         presets + index.json manifest (a wallpaper can't list its own folder)
fonts/       JetBrains Mono (OFL)
tools/       Python converter (coming)
docs/        research notes and feature list
build.py     builds a clean dist/wallpaper/ for Wallpaper Engine
```

## Run it

**In a browser:** open the repo folder in VS Code, start Live Server, and open `/wallpaper/index.html`.

**In Wallpaper Engine:**

```
python build.py
```

Then drag `dist/wallpaper/index.html` onto **Create Wallpaper**. Wallpaper Engine copies it into its `projects\myprojects\` folder. To update it later, pass that folder: `python build.py "<path to myprojects\your-wallpaper>"`.

Optional settings (add in Wallpaper Engine via **Edit > Change Project settings > Add Property**):

| Key | Type | Values |
|---|---|---|
| `detail` | slider | 60 to 200, default 120 (characters across) |
| `preset` | combo | `mountain-night` |

**Tests:** `node --test`

## Art and licences

Code is MIT. The bundled font is OFL 1.1 (`fonts/OFL.txt`). Presets in `art/` are original work by the author.
