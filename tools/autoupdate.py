"""Keep the wallpaper up to date with GitHub, so a pushed change shows up in Wallpaper Engine by itself.

    python tools/autoupdate.py             -> checks every minute: pull the current branch, rebuild if anything came in
    python tools/autoupdate.py --once      -> one check, then exit
    python tools/autoupdate.py --install   -> start it hidden at every Windows log-in (no admin needed), and now
    python tools/autoupdate.py --uninstall -> stop starting it at log-in

It only ever fast-forwards: if you have local changes, or your branch has commits GitHub doesn't,
it leaves everything alone and says so in dist/autoupdate.log. Rebuilding bumps dist/wallpaper/version.json,
which the open wallpaper checks every few seconds, so it reloads on its own.
"""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "dist" / "autoupdate.log"
# A .cmd in the Startup folder runs at log-in and, unlike a scheduled task, needs no admin. It names pythonw.exe by
# full path because .pyw files may have no program set to open them (Store Python leaves that unset)
STARTUP_DIR = Path(os.environ.get("APPDATA", "~")).expanduser() / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
STARTUP = STARTUP_DIR / "glyphscape-autoupdate.cmd"
OLD_STARTUP = STARTUP_DIR / "glyphscape-autoupdate.pyw"


def log(msg):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode, r.stdout.strip() + r.stderr.strip()


def check():
    code, out = git("fetch", "--quiet")
    if code:
        return log("fetch failed (offline?): " + out[:200])
    _, behind = git("rev-list", "--count", "HEAD..@{u}")
    if not behind.isdigit() or behind == "0":
        return
    _, dirty = git("status", "--porcelain", "--untracked-files=no")
    if dirty:
        return log(f"{behind} new commit(s) on GitHub, but you have local changes: not pulling")
    code, out = git("merge", "--ff-only", "@{u}")
    if code:
        return log("couldn't fast-forward (your branch has its own commits): " + out[:200])
    r = subprocess.run([sys.executable, str(ROOT / "build.py")], cwd=ROOT, capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log(f"pulled {behind} commit(s), rebuilt: " + ("ok" if r.returncode == 0 else "build failed: " + r.stderr[-300:]))


def install():
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pyw if pyw.exists() else sys.executable)
    me = str(Path(__file__).resolve())
    OLD_STARTUP.unlink(missing_ok=True)
    STARTUP.write_text(f'@start "" /d "{ROOT}" "{exe}" "{me}"\r\n', encoding="utf-8")
    subprocess.Popen([exe, me], cwd=ROOT,
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0))
    print("installed:", STARTUP, "- checks GitHub every minute from now on, and after every log-in")


if __name__ == "__main__":
    if "--install" in sys.argv:
        install()
    elif "--uninstall" in sys.argv:
        STARTUP.unlink(missing_ok=True); OLD_STARTUP.unlink(missing_ok=True)
    elif "--once" in sys.argv:
        check()
    else:
        try:   # only one copy at a time: a second one (another log-in, or --install while it runs) just exits
            lock = socket.socket(); lock.bind(("127.0.0.1", 47613))
        except OSError:
            sys.exit()
        log("started")
        while True:
            try:
                check()
            except Exception as e:   # never die quietly in the background: note it and keep going
                log(f"error: {e!r}")
            time.sleep(60)
