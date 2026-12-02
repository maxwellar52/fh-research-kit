#!/usr/bin/env python3
"""build_app.py — make the FH Research Builder app from fh_app.py with PyInstaller.
Easiest: double-click "Build FH Research Builder" in the "! Application Builder" folder
(.command on a Mac, .bat on Windows). It finds Python and runs this script.
Or run it yourself:  python3 build_app.py   (py build_app.py on Windows)
  Mac:      "! Application Builder/FH Research Builder.app"
  Windows:  "! Application Builder/FH Research Builder/FH Research Builder.exe" (keep the whole folder)
The "! Application Builder" folder sits at the top of the Genealogy folder, so the app finds
your Genealogy folder by itself.
Build on each system for that system; a Mac cannot make the .exe.
It installs PyInstaller, python-docx and openpyxl first if they are missing.
Only the blank log template goes into the app, so no family data is built in.
"""
import importlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

APP = "FH Research Builder"
TOOLS = Path(__file__).resolve().parent
OUT = TOOLS.parent / "! Application Builder"
SCRIPTS = ["refill.py", "story.py", "evaluate.py", "tracker.py", "topdf.py"]
TEMPLATE = TOOLS / "base" / "Ancestor_Research_Log_TEMPLATE.docx"
NEEDED = {"PyInstaller": "pyinstaller", "docx": "python-docx", "openpyxl": "openpyxl"}  # module: pip name


def check_python():
    if sys.version_info < (3, 10):
        print(f"Note: this is Python {sys.version.split()[0]}. A newer one from https://www.python.org/downloads/ "
              "is better; the app may not build or look right with this one.\n")
    try:
        import tkinter
    except ImportError:
        sys.exit("This Python has no tkinter, which the app's window needs.\n"
                 "Install Python from https://www.python.org/downloads/ (it includes tkinter), then try again.")
    if tkinter.TkVersion < 8.6:
        print(f"Note: this Python's window toolkit is old (Tk {tkinter.TkVersion}), so the window may look wrong.\n"
              "Python from https://www.python.org/downloads/ fixes this.\n")


def install_missing():
    missing = [pip for mod, pip in NEEDED.items() if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    print("Installing", ", ".join(missing), "(once only)…")
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *missing]
    if subprocess.run(cmd).returncode != 0 and subprocess.run(cmd + ["--user"]).returncode != 0:
        sys.exit("Could not install " + ", ".join(missing) + ". Check your internet connection and try again.")
    importlib.invalidate_caches()
    still = [pip for mod, pip in NEEDED.items() if importlib.util.find_spec(mod) is None]
    if still:
        sys.exit("Installed, but this Python still can't find " + ", ".join(still) + ". Close this window and try again.")


def build():
    work = Path(tempfile.mkdtemp(prefix="fh_app_build_"))
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", APP,
            "--distpath", str(OUT), "--workpath", str(work / "build"), "--specpath", str(work),
            "--collect-all", "docx", "--collect-submodules", "openpyxl",
            "--osx-bundle-identifier", "org.fhresearchkit.builder", "--log-level", "WARN"]
    for s in SCRIPTS:
        args += ["--add-data", f"{TOOLS / s}{os.pathsep}tools"]
    args += ["--add-data", f"{TEMPLATE}{os.pathsep}tools/base", str(TOOLS / "fh_app.py")]
    OUT.mkdir(exist_ok=True)
    print(f"Building {APP} with Python {sys.version.split()[0]}. This takes a minute or two…")
    r = subprocess.run(args)
    shutil.rmtree(work, ignore_errors=True)
    if r.returncode != 0:
        sys.exit(f"The build failed (see the messages above). If {APP} is open, close it and try again.")
    if sys.platform == "darwin":
        shutil.rmtree(OUT / APP, ignore_errors=True)  # the loose folder; the .app is the one to use
        print("\nDone:", OUT / f"{APP}.app")
    else:
        print("\nDone:", OUT / APP / f"{APP}.exe")


if __name__ == "__main__":
    check_python()
    install_missing()
    build()
