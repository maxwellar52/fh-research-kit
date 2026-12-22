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
Only the blank log template and the app icon (_tools/icons) go into the app, so no family data is built in.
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
SCRIPTS = ["refill.py", "story.py", "evaluate.py", "tracker.py", "tracker_lock.py", "topdf.py", "upload_status.py",
           "cleanup_superseded.py"]
TEMPLATE = TOOLS / "base" / "Ancestor_Research_Log_TEMPLATE.docx"
ICONS = TOOLS / "icons"   # made by make_icon.py: .icns for the Mac, .ico for Windows, .png for the window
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


CERT = "FH Research Builder Signing"   # a certificate made on this Mac, kept in the login keychain


def mac_identity():
    """The fixed certificate the Mac app is signed with, made once on this Mac. macOS remembers a
    permission (such as Accessibility) for an app by its signature, so signing every build with the
    same certificate keeps the permission after a rebuild. Returns its SHA-1 hash, or None."""
    def find():
        out = subprocess.run(["security", "find-identity", "-p", "codesigning"],
                             capture_output=True, text=True).stdout
        for line in out.splitlines():
            if f'"{CERT}"' in line:
                return line.split()[1]
        return None
    found = find()
    if found:
        return found
    print(f"Making a signing certificate ({CERT}) in your login keychain. This happens once.")
    tmp = Path(tempfile.mkdtemp(prefix="fh_cert_"))
    try:
        conf = tmp / "cert.cnf"
        conf.write_text("[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n"
                        f"[dn]\nCN={CERT}\n"
                        "[ext]\nbasicConstraints=critical,CA:false\nkeyUsage=critical,digitalSignature\n"
                        "extendedKeyUsage=critical,codeSigning\n")
        key, crt, p12 = tmp / "key.pem", tmp / "cert.pem", tmp / "cert.p12"
        pw = "fh-" + os.urandom(6).hex()
        ok = subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
                             "-keyout", str(key), "-out", str(crt), "-config", str(conf)],
                            capture_output=True).returncode == 0
        ok = ok and subprocess.run(["/usr/bin/openssl", "pkcs12", "-export", "-inkey", str(key), "-in", str(crt),
                                    "-out", str(p12), "-passout", f"pass:{pw}", "-name", CERT],
                                   capture_output=True).returncode == 0
        ok = ok and subprocess.run(["security", "import", str(p12), "-P", pw, "-T", "/usr/bin/codesign"],
                                   capture_output=True).returncode == 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not ok:
        print("Couldn't make the certificate, so the app keeps its usual signature.")
        return None
    return find()


def mac_sign(app):
    ident = mac_identity()
    if not ident:
        return
    r = subprocess.run(["codesign", "--force", "--deep", "--sign", ident, str(app)], capture_output=True, text=True)
    if r.returncode == 0:
        print(f"Signed with {CERT}, so macOS keeps the app's permissions after a rebuild.")
    else:
        print("Couldn't sign the app with the fixed certificate:", r.stderr.strip())
        print("If macOS asked about the keychain, run the build again and click Always Allow.")


def build_env():
    """The environment for PyInstaller, without TCL_LIBRARY and TK_LIBRARY when they point into a built app.
    A program started from the app (such as a Claude session) inherits them, and PyInstaller would then copy
    Tcl/Tk from the very app it is replacing, which fails."""
    env = dict(os.environ)
    for k in ("TCL_LIBRARY", "TK_LIBRARY"):
        v = env.get(k, "")
        if v and (Path(v).name in ("_tcl_data", "_tk_data") or str(OUT) in v):
            env.pop(k)
    return env


def build():
    work = Path(tempfile.mkdtemp(prefix="fh_app_build_"))
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", APP,
            "--distpath", str(OUT), "--workpath", str(work / "build"), "--specpath", str(work),
            "--collect-all", "docx", "--collect-submodules", "openpyxl",
            "--osx-bundle-identifier", "org.fhresearchkit.builder", "--log-level", "WARN"]
    for s in SCRIPTS:
        args += ["--add-data", f"{TOOLS / s}{os.pathsep}tools"]
    args += ["--add-data", f"{TEMPLATE}{os.pathsep}tools/base"]
    icon = ICONS / ("fh_app.icns" if sys.platform == "darwin" else "fh_app.ico")
    if icon.is_file():
        args += ["--icon", str(icon)]
    for png in ("fh_app.png", "fh_app_48.png"):   # the window icon and the heading icon
        if (ICONS / png).is_file():
            args += ["--add-data", f"{ICONS / png}{os.pathsep}tools/icons"]
    args.append(str(TOOLS / "fh_app.py"))
    OUT.mkdir(exist_ok=True)
    print(f"Building {APP} with Python {sys.version.split()[0]}. This takes a minute or two…")
    r = subprocess.run(args, env=build_env())
    shutil.rmtree(work, ignore_errors=True)
    if r.returncode != 0:
        sys.exit(f"The build failed (see the messages above). If {APP} is open, close it and try again.")
    if sys.platform == "darwin":
        shutil.rmtree(OUT / APP, ignore_errors=True)  # the loose folder; the .app is the one to use
        mac_sign(OUT / f"{APP}.app")
        print("\nDone:", OUT / f"{APP}.app")
    else:
        print("\nDone:", OUT / APP / f"{APP}.exe")


def app_running():
    """True if FH Research Builder is open. Rebuilding replaces the files the open app still loads
    parts of itself from, so it can quit in the middle of a job (on 15 Dec 2026 that emptied the
    tracker while a person was being archived)."""
    import subprocess
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["pgrep", "-f", f"{APP}.app/Contents/MacOS"], capture_output=True, text=True)
            return bool(r.stdout.strip())
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {APP}.exe"], capture_output=True, text=True)
            return f"{APP}.exe".lower() in r.stdout.lower()
    except OSError:
        pass
    return False


if __name__ == "__main__":
    if app_running():
        sys.exit(f"{APP} is open. Quit it first, then build again: rebuilding while it is open "
                 "can make it quit in the middle of a job.")
    check_python()
    install_missing()
    build()
