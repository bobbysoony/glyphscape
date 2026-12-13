"""Build the Wallpaper Engine folder, and link it into Wallpaper Engine once.

    python build.py          -> builds dist/wallpaper/ (with a project.json that already has every setting)
    python build.py --link   -> also links it into Wallpaper Engine's myprojects folder (run this once)
    python build.py --link "<myprojects folder>"   -> same, if Wallpaper Engine isn't in the default Steam library

After --link, Wallpaper Engine reads dist/wallpaper/ directly, so rebuilding or saving from the
editor shows up without copying anything. The link is a Windows junction (no admin needed).
Why not let the editor save straight into myprojects: Chrome refuses to write anywhere under
Program Files, which is where Steam usually lives.

Rebuilding keeps what isn't ours to delete: art the editor saved into dist/wallpaper/art/,
and the fields Wallpaper Engine adds to project.json.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist" / "wallpaper"


def combo(order, text, value, options):
    return {"order": order, "text": text, "type": "combo", "value": value,
            "options": [{"label": label, "value": v} for v, label in options]}


def properties(presets):
    # Same keys main.js reads. Wallpaper Engine shows these in its panel, so nobody adds them by hand.
    return {
        "preset": combo(0, "Art", "the-watcher", [("latest", "Latest saved from the editor")] + [(p["id"], p["name"]) for p in presets]),
        "image": {"order": 1, "text": "Or pick a picture / GIF", "type": "file", "fileType": "image", "value": ""},
        "video": {"order": 16, "text": "Video override (WebM)", "type": "file", "fileType": "video", "value": ""},
        "detail": {"order": 2, "text": "Other art and media (characters across)", "type": "slider", "value": 120, "min": 20, "max": 1000, "fraction": False},
        "style": combo(3, "Colour", "full", [("full", "Full colour"), ("blue", "Blue glow"), ("green", "Retro green")]),
        "glyphs": combo(4, "Glyphs", "chars", [("chars", "Characters"), ("led", "LED dots"), ("halftone", "Halftone dots")]),
        "animation": combo(5, "Animation", "none", [("none", "None"), ("typewriter", "Typewriter"), ("rain", "Matrix rain"), ("glitch", "Glitch"), ("wave", "Colour wave")]),
        "speed": {"order": 6, "text": "Effect speed", "type": "slider", "value": 1, "min": 0, "max": 10, "fraction": True, "precision": 1},
        "glow": {"order": 7, "text": "Glow", "type": "bool", "value": False},
        "scanlines": {"order": 8, "text": "Scanlines", "type": "bool", "value": False},
        "ripple": {"order": 9, "text": "Click ripples", "type": "bool", "value": True},
        # The Watcher (living scene) only; same choices as WATCHER_OPTIONS in core/watcher/scene.js
        "quality": combo(10, "Watcher: detail", "ultra", [("medium", "Medium · 640×180"), ("high", "High · 800×225"), ("ultra", "Ultra · 960×270"),
            ("300k", "300K · 1031×291"), ("400k", "400K · 1194×335")]),
        "clock": combo(11, "Watcher: clock", "real", [("real", "Real time"), ("hour", "1 day = 1 hour"), ("ten", "1 day = 10 minutes"), ("two", "1 day = 2 minutes"),
                                                      ("dawn", "Always dawn"), ("day", "Always day"), ("dusk", "Always dusk"), ("night", "Always night")]),
        "weather": combo(12, "Watcher: weather", "auto", [("auto", "Changes by itself"), ("clear", "Clear"), ("cloudy", "Cloudy"), ("rain", "Rain"), ("storm", "Storm"), ("snow", "Snow"), ("fog", "Fog")]),
        "season": combo(13, "Watcher: season", "auto", [("auto", "From the date"), ("spring", "Spring"), ("summer", "Summer"), ("autumn", "Autumn"), ("winter", "Winter")]),
        "traffic": combo(14, "Watcher: traffic", "normal", [("few", "Quiet roads"), ("normal", "Normal"), ("busy", "Busy")]),
        "events": combo(15, "Watcher: dragons and raids", "normal", [("off", "Off"), ("rare", "Rare"), ("normal", "Normal"), ("often", "Often")]),
    }


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def build():
    # Rebuild in place rather than deleting dist: the editor saves art into it, and it may be linked into WE
    old_art = read_json(DIST / "art" / "index.json", {"presets": []})
    old_project = read_json(DIST / "project.json", {})
    for folder in ("core", "fonts"):
        shutil.rmtree(DIST / folder, ignore_errors=True)
    DIST.mkdir(parents=True, exist_ok=True)
    for folder in ("core", "art", "fonts"):
        shutil.copytree(ROOT / folder, DIST / folder, ignore=shutil.ignore_patterns("*.test.js", "*.md"), dirs_exist_ok=True)

    # Repo presets first, then anything the editor saved (if its file is still there), and its "latest" pointer
    art = read_json(ROOT / "art" / "index.json", {"presets": []})
    ids = {p["id"] for p in art["presets"]}
    art["presets"] += [p for p in old_art.get("presets", []) if p["id"] not in ids and (DIST / "art" / p["file"]).exists()]
    art.update({k: v for k, v in old_art.items() if k != "presets"})
    (DIST / "art" / "index.json").write_text(json.dumps(art, indent=2) + "\n", encoding="utf-8")

    # In the repo, the wallpaper files sit one level below core/ and art/; in dist they are siblings.
    for name, quote in (("main.js", "'"), ("index.html", '"')):
        text = (ROOT / "wallpaper" / name).read_text(encoding="utf-8")
        (DIST / name).write_text(text.replace(quote + "../", quote + "./"), encoding="utf-8")

    # the wallpaper reloads itself when this changes (see watchForUpdates in wallpaper/main.js)
    (DIST / "version.json").write_text(json.dumps({"built": time.time()}) + "\n", encoding="utf-8")

    project = {"title": "glyphscape", "type": "web", "file": "index.html", **old_project}
    project.setdefault("general", {})["properties"] = properties(art["presets"])
    (DIST / "project.json").write_text(json.dumps(project, indent=2) + "\n", encoding="utf-8")
    print(f"built {DIST}")


def find_myprojects():
    steam = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam"
    libraries = [steam]
    vdf = steam / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():  # other Steam library drives
        libraries += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="ignore"))]
    for lib in libraries:
        folder = lib / "steamapps" / "common" / "wallpaper_engine" / "projects" / "myprojects"
        if folder.is_dir():
            return folder
    sys.exit("Couldn't find Wallpaper Engine. Run: python build.py --link \"<path to wallpaper_engine\\projects\\myprojects>\"")


def link(myprojects):
    target = myprojects / "glyphscape"
    if os.path.realpath(target) == os.path.realpath(DIST):
        print(f"already linked: {target}")
    elif os.path.lexists(target):
        sys.exit(f"{target} already exists (an older copy?). Rename or delete it, then run this again.")
    elif os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(DIST.resolve())], check=True, stdout=subprocess.DEVNULL)
        print(f"linked {target} -> {DIST.resolve()}")
    else:
        os.symlink(DIST.resolve(), target, target_is_directory=True)
        print(f"linked {target} -> {DIST.resolve()}")
    print("Restart Wallpaper Engine once if 'glyphscape' isn't in your wallpaper list yet.")
    print(f"In the editor, 'Save to wallpaper' asks for a folder the first time: pick {DIST.resolve()}")


if __name__ == "__main__":
    build()
    if "--link" in sys.argv:
        rest = [a for a in sys.argv[1:] if a != "--link"]
        link(Path(rest[0]) if rest else find_myprojects())
