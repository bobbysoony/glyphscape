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
        shutil.copytree(ROOT / folder, DIST / folder, ignore=shutil.ignore_patterns("*.test.js"))
    shutil.copy(ROOT / "wallpaper" / "index.html", DIST)
    # In the repo, main.js sits one level below core/ and art/; in dist they are siblings.
    main = (ROOT / "wallpaper" / "main.js").read_text(encoding="utf-8")
    (DIST / "main.js").write_text(main.replace("'../", "'./"), encoding="utf-8")
    print(f"built {DIST}")


if __name__ == "__main__":
    build()
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
        shutil.copytree(DIST, target, dirs_exist_ok=True)  # overwrite our files, leave project.json alone
        print(f"copied to {target}")
