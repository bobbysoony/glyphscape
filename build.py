"""Build a clean Wallpaper Engine folder.

    python build.py                      -> dist/wallpaper/
    python build.py "<WE project folder>" -> also copies it there (keeps WE's project.json)

Wallpaper Engine reads every file in the wallpaper folder, so dist/ holds only what
the wallpaper needs: no Python, docs, tests or .git.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist" / "wallpaper"


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    for folder in ("core", "art", "fonts"):
        shutil.copytree(ROOT / folder, DIST / folder, ignore=shutil.ignore_patterns("*.test.js", "*.md"))
    # In the repo, the wallpaper files sit one level below core/ and art/; in dist they are siblings.
    for name, quote in (("main.js", "'"), ("index.html", '"')):
        text = (ROOT / "wallpaper" / name).read_text(encoding="utf-8")
        (DIST / name).write_text(text.replace(quote + "../", quote + "./"), encoding="utf-8")
    print(f"built {DIST}")


if __name__ == "__main__":
    build()
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
        shutil.copytree(DIST, target, dirs_exist_ok=True)  # overwrite our files, leave project.json alone
        print(f"copied to {target}")
