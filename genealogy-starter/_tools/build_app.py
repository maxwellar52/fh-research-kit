#!/usr/bin/env python3
"""build_app.py — make the FH Research Builder app from fh_app.py with PyInstaller.
Usage:  python3 build_app.py
  Mac:      "Claude outputs/FH Research Builder.app"
  Windows:  "Claude outputs/FH Research Builder/FH Research Builder.exe" (keep the whole folder)
Build on each system for that system; a Mac cannot make the .exe.
Needs:  python3 -m pip install pyinstaller python-docx openpyxl
Only the blank log template goes into the app, so no family data is built in.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

APP = "FH Research Builder"
TOOLS = Path(__file__).resolve().parent
OUT = TOOLS.parent / "Claude outputs"
SCRIPTS = ["refill.py", "story.py", "evaluate.py", "tracker.py", "topdf.py"]
TEMPLATE = TOOLS / "base" / "Ancestor_Research_Log_TEMPLATE.docx"

work = Path(tempfile.mkdtemp(prefix="fh_app_build_"))
args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", APP,
        "--distpath", str(OUT), "--workpath", str(work / "build"), "--specpath", str(work),
        "--collect-all", "docx", "--collect-submodules", "openpyxl",
        "--osx-bundle-identifier", "org.fhresearchkit.builder"]
for s in SCRIPTS:
    args += ["--add-data", f"{TOOLS / s}{os.pathsep}tools"]
args += ["--add-data", f"{TEMPLATE}{os.pathsep}tools/base", str(TOOLS / "fh_app.py")]

print("Building", APP, "with", sys.executable)
subprocess.run(args, check=True)
if sys.platform == "darwin":
    shutil.rmtree(OUT / APP, ignore_errors=True)  # the loose folder; the .app is the one to use
    print("\nDone:", OUT / f"{APP}.app")
else:
    print("\nDone:", OUT / APP / f"{APP}.exe")
shutil.rmtree(work, ignore_errors=True)
