#!/usr/bin/env python3
"""fh_app.py — FH Research Builder: a window for building research logs, stories, family
evaluations and tracker rows from the data JSON files that Claude saves in each person's folder.

Run it:    python3 fh_app.py
Build it:  python3 build_app.py   (the Mac app, or the Windows .exe, goes in "! Application Builder")

It runs the scripts in the Genealogy folder's _tools (refill.py, story.py, evaluate.py, tracker.py,
topdf.py), so changes to those scripts apply without rebuilding the app. If that folder has no
_tools, it uses the copies built into the app. The research itself (the data JSON) still comes
from Claude.
"""
import contextlib
import datetime
import json
import os
import queue
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

APP = "FH Research Builder"
GREEN = "#85B940"   # the FamilySearch logo green, also the icon's background (make_icon.py)
SETTINGS = Path.home() / ".fh_research_builder.json"
FROZEN = getattr(sys, "frozen", False)
BUNDLED_TOOLS = Path(sys._MEIPASS) / "tools" if FROZEN else Path(__file__).resolve().parent
TRACKER = "_AAResearch_Tracker.xlsx"
TRASH = "Recycle Bin" if os.name == "nt" else "Trash"

# A windowed app on Windows has no console, so give print() somewhere to go.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")


class Stop(Exception):
    """A problem to report in the window, without a traceback."""


# ---------- settings and folders ----------

def load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(**kw):
    s = load_settings()
    s.update(kw)
    try:
        SETTINGS.write_text(json.dumps(s, indent=1), encoding="utf-8")
    except Exception:
        pass


# How Claude reads a person's FamilySearch sources (the Builder's "FamilySearch reading" choice). It is
# kept in the Genealogy folder, not in the home folder like the other settings, so the USB copy and the
# skills (which read it when a request doesn't say) use the same choice:
#   _tools/fs_settings.json  {"fs_read": "dataset"}  or  {"fs_read": "click"}
# "dataset": FamilySearch's own data service, read from inside the open FamilySearch page (fast, all
# sources at once); fs_sources_helper.js clicks instead whenever a request is refused.
# "click": click each source and read its panel. With no file, the choice is click.
FS_SETTINGS = "fs_settings.json"
FS_READ_NAMES = {"dataset": "data set", "click": "click"}


def fs_read(gen):
    try:
        v = json.loads((Path(gen) / "_tools" / FS_SETTINGS).read_text(encoding="utf-8")).get("fs_read")
    except Exception:
        v = None
    return v if v in FS_READ_NAMES else "click"


def set_fs_read(gen, mode):
    p = Path(gen) / "_tools" / FS_SETTINGS
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        s = {}
    s["fs_read"] = mode
    try:
        p.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
        return True
    except OSError:
        return False


def is_genealogy(p):
    try:
        return bool(p) and (Path(p) / "Family Research Logs").is_dir()
    except OSError:
        return False


def guess_genealogy():
    saved = load_settings().get("genealogy")
    if is_genealogy(saved):
        return Path(saved)
    for start in (Path(sys.executable).resolve(), Path(__file__).resolve()):
        for parent in start.parents:
            if is_genealogy(parent):
                return parent
    places = [Path.home() / "Documents" / "Genealogy"]
    places += [Path(v) for v in Path("/Volumes").glob("*")] + [Path(v) / "Genealogy" for v in Path("/Volumes").glob("*")]
    if os.name == "nt":
        places += [Path(f"{d}:/") for d in "DEFGHIJKLM"] + [Path(f"{d}:/Genealogy") for d in "DEFGHIJKLM"]
    return next((p for p in places if is_genealogy(p)), None)


def tools_dir(gen):
    own = Path(gen) / "_tools"
    return own if (own / "refill.py").is_file() else BUNDLED_TOOLS


def visible(paths):
    """Leave out the ._ files macOS writes on USB drives, and Office lock files."""
    return sorted(p for p in paths if not p.name.startswith(("._", "~$", ".")))


def find_people(gen, root=None):
    """Every person folder (one with a json_data folder) in Family Research Logs, or in root."""
    people = []
    root = Path(root) if root else Path(gen) / "Family Research Logs"
    if not root.is_dir():
        return people
    for fam in visible(root.iterdir()):
        if fam.is_dir():
            for person in visible(fam.iterdir()):
                if person.is_dir() and (person / "json_data").is_dir():
                    people.append(person)
    return people


# ---------- the archive ----------
# People whose work is finished can be moved out of the Genealogy folder, so the USB copy holds only the
# people being worked on. The archive sits beside the Genealogy folder, with the same layout:
#   Documents/Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/
# Their tracker row stays (its "Archived" column holds the date), so Upload Status still lists them.

ARCHIVE = "Genealogy Archive"


def archive_logs(gen):
    """The archive's Family Research Logs folder, beside the Genealogy folder."""
    return Path(gen).resolve().parent / ARCHIVE / "Family Research Logs"


def find_archived(gen):
    return find_people(gen, archive_logs(gen)) if gen else []


def archive_problem(gen):
    """Why people can't be archived or restored here (None if they can). The archive is kept only on the
    computer with the main copy, never on a USB drive, or it would be copied with the Genealogy folder."""
    g = Path(gen).resolve()
    if sys.platform == "darwin" and g.parts[:2] == ("/", "Volumes"):
        return "This Genealogy folder is on a USB or other drive."
    if os.name == "nt" and g.drive.upper() != os.environ.get("SystemDrive", "C:").upper():
        return "This Genealogy folder is on a USB or other drive."
    if g.parent == g or g.parent.parent == g.parent:
        return "This Genealogy folder is at the top of a drive."
    return None


def move_person(folder, dest_root):
    """Move a person folder to the same "<Surname> Family" folder under dest_root. Returns the new path.
    A surname folder left empty is removed. Raises Stop if it can't be moved."""
    folder = Path(folder)
    locks = [p.name for p in folder.rglob("~$*")]
    if locks:
        raise Stop(f"A file in {folder.name} is open in Word or Excel ({locks[0]}). Close it, then try again.")
    dest = Path(dest_root) / folder.parent.name / folder.name
    if dest.exists():
        raise Stop(f"There is already a folder for {folder.name} in\n{dest.parent}\n\n"
                   "Open both folders and keep one before trying again.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(folder), str(dest))
    fam = folder.parent
    try:
        # an empty surname folder is removed, but "XXNot in my line" always stays
        if fam.name != "XXNot in my line" and fam.is_dir() and not visible(fam.iterdir()):
            shutil.rmtree(fam)                 # only hidden files (.DS_Store, ._) were left
    except OSError:
        pass
    return dest


def move_to_trash(folder):
    """Move a folder to the Trash (Mac) or the Recycle Bin (Windows), so it can be got back.
    Raises Stop if it can't be moved; the folder is then still where it was."""
    folder = Path(folder).resolve()
    why = ""
    if sys.platform == "darwin":
        js = ("ObjC.import('Foundation'); function run(a) { const e = Ref(); "
              "const ok = $.NSFileManager.defaultManager.trashItemAtURLResultingItemURLError("
              "$.NSURL.fileURLWithPath(a[0]), null, e); "
              "return ok ? 'ok' : ObjC.unwrap(e[0].localizedDescription); }")
        r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js, str(folder)], capture_output=True, text=True)
        why = r.stdout.strip() or r.stderr.strip()
    elif os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class FileOp(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR), ("fFlags", wintypes.WORD), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", wintypes.LPVOID), ("lpszProgressTitle", wintypes.LPCWSTR)]
        # 3 = delete; 0x40 = to the Recycle Bin, 0x10 = no question (the app has asked), 0x4 = no progress
        # window, 0x4000 = still warn if it would be deleted outright. The path ends with two nulls.
        op = FileOp(None, 3, str(folder) + "\0", None, 0x40 | 0x10 | 0x4 | 0x4000, False, None, None)
        code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        why = f"Windows error {code}" if code else ""
    else:
        raise Stop("Moving to the Trash works only on a Mac or Windows.")
    if folder.exists():
        raise Stop(f"{folder.name} could not be moved to the {TRASH}. If one of its files is open, close it "
                   f"and try again.\n\n{why}")


def folder_pid(folder):
    """The FamilySearch ID at the end of a person folder's name, e.g. 'John Smith ABCD-123' -> 'ABCD-123'."""
    m = re.search(r"\b([0-9A-Z]{4}-[0-9A-Z]{3,4})$", Path(folder).name)
    return m.group(1) if m else None


# a child row that starts with one of these means no child is known ("Not identified individually" is not
# here: it means there are children, just not listed one by one)
NO_ONE = ("none", "no ", "not researched", "not found", "not known", "unknown", "—", "-", "?")


def has_children(D):
    """True when a person's data file lists at least one real child (not "None found", "Not researched" …).
    Only a person with children heads a family, so only they can have a Family Evaluation."""
    for row in D.get("children") or []:
        first = (row[0] if isinstance(row, (list, tuple)) and row else str(row or "")).strip().lower()
        if first and not first.startswith(NO_ONE):
            return True
    return False


def has_same_name_signs(D):
    """True when the research's Same-Name Check found signs of another person of the same name mixed in."""
    return bool((D.get("same_name_check") or {}).get("signs"))


SUFFIXES ={"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}


def split_name(name):
    """(surname, given names) from "Given Names Surname": the surname is the last word, or the word
    before a suffix such as Jr. Folder, file and tracker names keep "Given Surname"; this is only for
    showing and sorting the lists by surname."""
    words = str(name or "").split()
    suffix = []
    while len(words) > 1 and words[-1].lower() in SUFFIXES:
        suffix.insert(0, words.pop())
    if len(words) < 2:
        return " ".join(words + suffix), ""
    return words[-1], " ".join(words[:-1] + suffix)


def birth_year(value):
    """The birth year for the lists, from the tracker's Birth ("1859", "abt 1835", "3 Mar 1859"):
    the four-digit year, keeping "abt", "bef" or "aft" in front if it is there."""
    v = str(value or "").strip()
    m = re.search(r"\b(\d{4})\b", v)
    if not m:
        return ""
    q = re.match(r"(abt|about|c\.?|circa|bef|before|aft|after)\b", v, re.I)
    return (q.group(1).lower().rstrip(".").replace("about", "abt").replace("circa", "abt").replace("c", "abt")
            .replace("before", "bef").replace("after", "aft") + " " if q else "") + m.group(1)


def last_first(name):
    """ "John Smith" -> "Smith, John" (for the lists only)."""
    last, given = split_name(name)
    return f"{last}, {given}" if given else last


def surname_key(name, pid=""):
    last, given = split_name(name)
    return (last.lower(), given.lower(), str(pid).upper())


def person_name(folder):
    """The name part of a person folder "<Full Name> <PID>"."""
    pid = folder_pid(folder)
    n = Path(folder).name
    return n[: -len(pid)].strip() if pid and n.endswith(pid) else n


PID_RE = re.compile(r"(?<![0-9A-Z])([0-9A-Z]{4}-[0-9A-Z]{3,4})(?![0-9A-Z])", re.I)


def search_terms(text):
    """Split what was typed or pasted in the find box into (PIDs, words).
    Invisible characters, punctuation, years and other numbers are ignored, so a pasted
    FamilySearch line such as 'John Smith 1835–1878 • ABCD-123' or a person link still works."""
    text = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00a0]", " ", text)
    # a PID is in capitals (as FamilySearch shows it) or has a digit, so "mary-ann" is a name, not a PID
    pids = {m.upper() for m in PID_RE.findall(text)
            if (m == m.upper() or re.search(r"\d", m)) and not re.fullmatch(r"\d{4}-\d{3,4}", m)}
    rest = text
    for pid in pids:
        rest = re.sub(re.escape(pid), " ", rest, flags=re.I)
    words = [w for w in re.findall(r"[^\W_]+(?:[-'’][^\W_]+)*", rest.lower())
             if not w.replace("-", "").isdigit()          # years and other numbers
             and w not in {"https", "http", "www", "familysearch", "org", "ark", "tree", "person",
                           "details", "sources", "memories"}]
    return pids, words


def data_pid(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("pid")
    except Exception:
        return None


def open_path(p):
    if sys.platform == "darwin":
        subprocess.run(["open", str(p)])
    elif os.name == "nt":
        os.startfile(str(p))
    else:
        subprocess.run(["xdg-open", str(p)])


def open_claude():
    """Open the Claude desktop app, or claude.ai in the browser if the app isn't installed."""
    try:
        if sys.platform == "darwin":
            if subprocess.run(["open", "-a", "Claude"], capture_output=True).returncode == 0:
                return True
        elif os.name == "nt":
            os.startfile("claude://")
            return True
    except OSError:
        pass
    import webbrowser
    return webbrowser.open("https://claude.ai/new")


def open_in_chrome(url):
    """Open a web page in Google Chrome only (where Claude in Chrome works and your FamilySearch sign-in is),
    never in another browser. Returns False if Chrome can't be found or started."""
    try:
        if sys.platform == "darwin":
            return subprocess.run(["open", "-a", "Google Chrome", url], capture_output=True).returncode == 0
        if os.name == "nt":
            for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                         os.environ.get("LOCALAPPDATA")):
                exe = Path(base or "") / "Google" / "Chrome" / "Application" / "chrome.exe"
                if base and exe.is_file():
                    subprocess.Popen([str(exe), url])
                    return True
            return False
        exe = shutil.which("google-chrome") or shutil.which("google-chrome-stable") or shutil.which("chromium")
        if exe:
            subprocess.Popen([exe, url])
            return True
    except OSError:
        pass
    return False


def fs_person_url(pid):
    return f"https://www.familysearch.org/tree/person/details/{pid.upper()}"


MAC_SETTINGS = "x-apple.systempreferences:com.apple.preference.security?Privacy_"   # + Accessibility / Automation


def mac_can_type(ask=False):
    """True if macOS lets this app type into other apps (Accessibility). With ask=True and no
    permission yet, macOS shows its own "would like to control this computer" message.
    Returns None if it can't tell (then just try)."""
    try:
        import ctypes
        import ctypes.util
        ax = ctypes.cdll.LoadLibrary(ctypes.util.find_library("ApplicationServices"))
        cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
        if not ask:
            ax.AXIsProcessTrusted.restype = ctypes.c_bool
            return bool(ax.AXIsProcessTrusted())
        key = ctypes.c_void_p.in_dll(ax, "kAXTrustedCheckOptionPrompt")
        true = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue")
        keys = (ctypes.c_void_p * 1)(key.value)
        vals = (ctypes.c_void_p * 1)(true.value)
        cf.CFDictionaryCreate.restype = ctypes.c_void_p
        cf.CFDictionaryCreate.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
        opts = cf.CFDictionaryCreate(None, keys, vals, 1,
                                     ctypes.addressof(ctypes.c_char.in_dll(cf, "kCFTypeDictionaryKeyCallBacks")),
                                     ctypes.addressof(ctypes.c_char.in_dll(cf, "kCFTypeDictionaryValueCallBacks")))
        ax.AXIsProcessTrustedWithOptions.restype = ctypes.c_bool
        ax.AXIsProcessTrustedWithOptions.argtypes = [ctypes.c_void_p]
        ok = bool(ax.AXIsProcessTrustedWithOptions(opts))
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        cf.CFRelease(opts)
        return ok
    except Exception:
        return None


def open_mac_settings(page):
    """Open System Settings at Privacy & Security > page (Accessibility or Automation)."""
    subprocess.run(["open", MAC_SETTINGS + page], capture_output=True)


MAX_LINK = 2000   # Windows can cut off or refuse longer links


def claude_link(folder, request):
    """The link that opens a new Claude Code session in this folder with the request typed in. A request too
    long for a Windows link is left out (it is on the clipboard). Returns (link, True if the request is in it).
    With folder=None the session keeps the folder Claude used last, and Claude doesn't ask to confirm it."""
    base = "claude://code/new"
    if folder is not None:
        base += "?folder=" + urllib.parse.quote(str(folder), safe="")
    full = base + ("&" if folder is not None else "?") + "q=" + urllib.parse.quote(request, safe="")
    return (full, True) if len(full) <= MAX_LINK else (base, False)


def with_folder(folder, request):
    """The request with the Genealogy folder's full path added (Windows). Claude can open the new session
    without the folder, so the request itself says where the folder is (the drive letter can change)."""
    return f"{request}\n\nGenealogy folder on this computer: {folder} (work there, and read its CLAUDE.md first)"


def link_folder(folder):
    """The folder as written in the next claude_link: with a \\ at the end every other time. When a link names
    exactly the folder Claude already has selected, Claude for Windows starts the session with no folder
    (github.com/anthropics/claude-code/issues/92210), so two links in a row must not be spelled the same."""
    slash = not load_settings().get("link_slash", False)
    save_settings(link_slash=slash)
    plain = str(folder).rstrip("\\")
    if plain.endswith(":"):                    # the top of a drive: "E:" alone would mean something else
        return plain + ("/" if slash else "\\")
    return plain + ("\\" if slash else "")


def win_claude_in_front():
    """True if the window in front belongs to the Claude desktop app (Windows)."""
    import ctypes
    from ctypes import wintypes
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                  ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(user.GetForegroundWindow(), ctypes.byref(pid))
    proc = kernel.OpenProcess(0x1000, False, pid.value)      # PROCESS_QUERY_LIMITED_INFORMATION
    if not proc:
        return False
    try:
        name, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        ok = kernel.QueryFullProcessImageNameW(proc, 0, name, ctypes.byref(size))
        return bool(ok) and name.value.lower().endswith("\\claude.exe")
    finally:
        kernel.CloseHandle(proc)


def win_press(*keys):
    """Press these keys together (Windows virtual-key codes)."""
    import ctypes
    from ctypes import wintypes
    key = ctypes.WinDLL("user32").keybd_event
    key.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
    for k in keys:
        key(k, 0, 0, 0)
    for k in reversed(keys):
        key(k, 0, 2, 0)                        # 2: key up


def win_send(link, typed_in):
    """Open the link in Claude, then press Enter there (after pasting the request if the link has no room for
    it). Keys are pressed only while Claude is in front. Returns (sent, problem)."""
    try:
        os.startfile(link)
        start = time.monotonic()
        while not win_claude_in_front():
            if time.monotonic() - start > 30:
                return False, "Claude did not come to the front."
            time.sleep(0.25)
        # wait for the new session's page; longer when Claude itself had to start
        time.sleep(3 if time.monotonic() - start < 3 else 8)
        if not typed_in:
            if not win_claude_in_front():
                return False, "Claude lost the front before pasting."
            win_press(0x11, 0x56)              # Ctrl+V
            time.sleep(1)
        if not win_claude_in_front():
            return False, "Claude lost the front before sending."
        win_press(0x0D)                        # Enter
        return True, ""
    except (OSError, AttributeError) as e:
        return False, str(e)


def send_to_claude():
    """Send what is on the clipboard to a new chat in the Claude desktop app: bring Claude to the
    front, open a new chat, paste and press Return (Mac only; Windows uses win_send).
    Returns (sent, problem): problem is
    "Accessibility" or "Automation" when a Mac permission is missing, else a short error or ""."""
    try:
        if sys.platform == "darwin":
            # wait (up to 10 seconds) until Claude is really in front, so the keys can't go to another window
            script = ('tell application "Claude" to activate\n'
                      'tell application "System Events"\n'
                      '  repeat 20 times\n'
                      '    if exists (application process "Claude") then\n'
                      '      set frontmost of application process "Claude" to true\n'
                      '      if frontmost of application process "Claude" then exit repeat\n'
                      '    end if\n'
                      '    delay 0.5\n'
                      '  end repeat\n'
                      '  if not (frontmost of application process "Claude") then error "Claude did not come to the front."\n'
                      '  delay 1\n'
                      '  keystroke "n" using command down\n'
                      '  delay 2\n'
                      '  if not (frontmost of application process "Claude") then error "Claude lost the front before pasting."\n'
                      '  keystroke "v" using command down\n'
                      '  delay 0.7\n'
                      '  key code 36\n'
                      'end tell')
            for attempt in range(2):
                r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=60)
                if r.returncode == 0:
                    return True, ""
                if "-1743" in r.stderr or "-1719" in r.stderr or "-25211" in r.stderr:
                    break                              # a permission problem: trying again won't help
            err = (r.stderr or "").strip()
            if "-1743" in err:                      # not allowed to control System Events
                return False, "Automation"
            if "-1719" in err or "-25211" in err or "assistive" in err.lower() or "not allowed to send keystrokes" in err:
                return False, "Accessibility"
            return False, err.split("execution error:")[-1].strip() or "unknown error"
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return False, "unknown error"


def today():
    return datetime.date.today().isoformat()


# ---------- the work (runs in a background thread) ----------

class Writer:
    def __init__(self, q):
        self.q = q

    def write(self, s):
        if s:
            self.q.put(("log", s))

    def flush(self):
        pass


def run_script(tools, name, *args, out=None):
    """Run one of the _tools scripts exactly as `python3 <name> <args>` would, and report success."""
    path = tools / name
    if not path.is_file():
        raise Stop(f"{name} is missing from {tools}")
    old_argv, old_cwd, old_path = sys.argv, os.getcwd(), list(sys.path)
    sys.argv = [str(path)] + [str(a) for a in args]
    sys.path.insert(0, str(tools))
    os.chdir(tools)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            runpy.run_path(str(path), run_name="__main__")
        return True
    except SystemExit as e:
        if e.code in (None, 0):
            return True
        if isinstance(e.code, str):
            out.write(e.code + "\n")
        return False
    except Exception:
        out.write(traceback.format_exc())
        return False
    finally:
        sys.argv, sys.path = old_argv, old_path
        os.chdir(old_cwd)


def supersede(folder, files, say):
    """Move older versions into the person's Superseded folder with today's date, b, c... for repeats."""
    files = [f for f in files if f.exists()]
    if not files:
        return []
    dest = folder / "Superseded"
    dest.mkdir(exist_ok=True)
    for tag in [""] + list("bcdefghijklmnopqrstuvwxyz"):
        targets = [dest / f"{f.stem} ({today()}{tag}){f.suffix}" for f in files]
        if not any(t.exists() for t in targets):
            break
    for f, t in zip(files, targets):
        shutil.move(str(f), str(t))
        say(f"Moved older copy to Superseded: {t.name}\n")
    return targets


def old_files(folder, prefix, exts=(".docx", ".pdf")):
    return [p for p in visible(folder.glob(prefix + "*")) if p.suffix.lower() in exts]


def update_tracker(gen, tools, data, out, **changes):
    tracker = Path(gen) / TRACKER
    if not tracker.is_file():
        out.write(f"No {TRACKER} in the Genealogy folder, so the tracker was not updated.\n")
        return False
    entry = dict(data.get("tracker_entry") or {})
    if not entry:
        out.write("This data file has no tracker_entry, so the tracker was not updated.\n")
        return False
    try:  # keep the Superseded copy already in the tracker unless this build moved a newer one
        import openpyxl
        wb = openpyxl.load_workbook(tracker, read_only=True)
        try:   # read every row, then close: a read-only workbook keeps the file open, and on Windows tracker.py can't save over an open file
            rows = iter(list(wb["Tracker"].iter_rows(values_only=True)))
        finally:
            wb.close()
        head = list(next(rows))
        for r in rows:
            if r[head.index("PID")] == entry.get("PID") and r[head.index("Superseded copy")]:
                entry["Superseded copy"] = r[head.index("Superseded copy")]
    except Exception:
        pass
    entry.update({k.replace("_", " "): v for k, v in changes.items() if v})
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "tracker_entry.json"
        tmp.write_text(json.dumps({"tracker_entry": entry}, ensure_ascii=False), encoding="utf-8")
        return run_script(tools, "tracker.py", tracker, tmp, out=out)


def mark_upload(gen, pid, kind, action, out, date=None):
    """Set the tracker's "Log uploaded", "Story uploaded" or "Evaluation uploaded" column with
    upload_status.py: action is "uploaded", "rebuilt" (a new version now needs uploading) or "no"."""
    tracker = Path(gen) / TRACKER
    if not pid or not tracker.is_file():
        return False
    tools = Path(gen) / "_tools"
    if not (tools / "upload_status.py").is_file():
        tools = BUNDLED_TOOLS
    args = [pid, kind, action] + ([date] if date else []) + ["--tracker", tracker]
    return run_script(tools, "upload_status.py", *args, out=out)


def make_pdf(tools, docx, out):
    """Make the PDF and delete the Word file (logs and stories are kept as PDF only). If the PDF
    is not made, the Word file is kept so it can be saved as PDF by hand."""
    out.write("Making the PDF (Word or LibreOffice)…\n")
    if not run_script(tools, "topdf.py", docx, "--pdf-only", out=out):
        out.write("The PDF was not made, so the .docx is kept. Open it in Word and choose File › Save As › PDF.\n")
        return False
    return True


@contextlib.contextmanager
def build_space(folder):
    """A hidden folder inside the person's folder to build new files in. The new files are moved
    into the person's folder only once they are built, so a failed build leaves the current files
    where they are. (Inside the person's folder, not the system's temp folder, so Word on a Mac
    can open the file to make the PDF.) It is removed afterwards, whatever happens."""
    space = Path(tempfile.mkdtemp(prefix=".building_", dir=folder))
    try:
        yield space
    finally:
        shutil.rmtree(space, ignore_errors=True)


def put_in_place(folder, space, prefix, exts, say):
    """After a successful build: move the older versions to Superseded, then the new files from
    the build space into the person's folder. Returns the Superseded copies."""
    moved = supersede(folder, old_files(folder, prefix, exts), say)
    for f in visible(space.iterdir()):
        if f.is_file():
            shutil.move(str(f), str(folder / f.name))
    return moved


def job_build_log(gen, folder, data_path, out):
    tools = tools_dir(gen)
    D = json.loads(Path(data_path).read_text(encoding="utf-8"))
    if not D.get("file"):
        raise Stop("This data file has no \"file\" name for the log.")
    docx = folder / f"{D['file']}.docx"
    pdf = docx.with_suffix(".pdf")
    with build_space(folder) as space:
        new = space / docx.name
        out.write(f"Building {pdf.name}…\n")
        ok = run_script(tools, "refill.py", data_path, new, out=out)
        fallback = tools / "base" / "Ancestor_Research_Log_FALLBACK.docx"
        if not ok and fallback.is_file():
            out.write("The blank template failed; trying the fallback log base instead.\n")
            ok = run_script(tools, "refill.py", fallback, data_path, new, out=out)
        if not ok:
            raise Stop("The log was not built (see the messages above). The current log is unchanged.")
        pdf_ok = make_pdf(tools, new, out)
        moved = put_in_place(folder, space, "Log_", (".docx", ".pdf"), out.write)
    # the tracker names the PDF (logs are kept as PDF only); an older log may have only a .docx
    old = next((t for t in moved if t.suffix == ".pdf"), None) or next((t for t in moved if t.suffix == ".docx"), None)
    update_tracker(gen, tools, D, out, Log_file=pdf.name if pdf_ok else docx.name,
                   Superseded_copy=f"Superseded/{old.name}" if old else None)
    mark_upload(gen, D.get("pid") or folder_pid(folder), "log", "rebuilt", out)
    out.write(f"\n✓ Log built: {pdf.name if pdf_ok else docx.name + '  (no PDF)'}\n")


def job_write_story(gen, folder, data_path, out):
    tools = tools_dir(gen)
    D = json.loads(Path(data_path).read_text(encoding="utf-8"))
    S = D.get("story") or {}
    if not S.get("file"):
        raise Stop("This data file has no story yet. Ask Claude to write the story first.")
    # the story copies the log's look; logs are kept as PDF only, so when there is no log .docx
    # story.py builds one from the data file for its style and deletes it
    log_docx = folder / f"{D.get('file', '')}.docx"
    base = folder / S["file"]
    with build_space(folder) as space:
        new = space / base.name
        out.write(f"Writing {base.name}.pdf…\n")
        if not run_script(tools, "story.py", log_docx, data_path, new, out=out):
            raise Stop("The story was not built (see the messages above). The current story is unchanged.")
        pdf_ok = make_pdf(tools, new.with_name(new.name + ".docx"), out)
        put_in_place(folder, space, "Story_", (".docx", ".pdf"), out.write)
    d = datetime.date.today()
    update_tracker(gen, tools, D, out, **{"Story date": f"{d.day} {d.strftime('%b %Y')}"})
    mark_upload(gen, D.get("pid") or folder_pid(folder), "story", "rebuilt", out)
    out.write(f"\n✓ Story built: {base.name}" + ("" if pdf_ok else "  (no PDF)") + "\n"
              "The People in this story list is made by Claude, not by this app.\n")


def job_evaluate(gen, folder, eval_path, stem, out):
    tools = tools_dir(gen)
    with build_space(folder) as space:
        out.write(f"Building {stem}.pdf…\n")
        if not run_script(tools, "evaluate.py", eval_path, space / stem, "--pdf-only", out=out):
            raise Stop("The evaluation was not built (see the messages above). The current evaluation is unchanged.")
        put_in_place(folder, space, "Family Evaluation_", (".docx", ".pdf", ".md"), out.write)
    mark_upload(gen, folder_pid(folder), "evaluation", "rebuilt", out)
    out.write(f"\n✓ Family Evaluation built: {stem}\n")


def job_study(gen, folder, study_path, stem, out):
    """Build a Same-Name Study (evaluate.py builds it when the data file holds a "matrix")."""
    tools = tools_dir(gen)
    with build_space(folder) as space:
        out.write(f"Building {stem}.pdf…\n")
        if not run_script(tools, "evaluate.py", study_path, space / stem, "--pdf-only", out=out):
            raise Stop("The study was not built (see the messages above). The current study is unchanged.")
        put_in_place(folder, space, "Same-Name Study_", (".docx", ".pdf", ".md"), out.write)
    out.write(f"\n✓ Same-Name Study built: {stem}\n")


def study_name(folder, S):
    """The file name of a Same-Name Study: the current one's, else from the data file's "file"."""
    old = old_files(folder, "Same-Name Study_", (".pdf", ".docx"))
    if old:
        return old[0].stem
    return S.get("file") or "Same-Name Study_"


def job_tracker(gen, folder, data_path, out):
    D = json.loads(Path(data_path).read_text(encoding="utf-8"))
    if update_tracker(gen, tools_dir(gen), D, out):
        out.write("\n✓ Tracker updated.\n")


def eval_name(folder, E):
    old = old_files(folder, "Family Evaluation_", (".pdf", ".docx"))
    if old:
        return old[0].stem
    m = re.match(r"\s*(.+?)\s+(?:abt\s+)?\d{4}.*?\band\s+(.+?)\s+(?:abt\s+)?\d{4}.*?\bm\..*?(\d{4})",
                 E.get("header_line", ""))
    if m:
        return f"Family Evaluation_{m[1]} and {m[2]}, m. {m[3]}"
    # a mother who heads the family on her own: "<Mother> <years> (<PID>) and her children"
    m = re.match(r"\s*(.+?)\s+(?:abt\s+)?\d{4}.*?\band her children", E.get("header_line", ""))
    return f"Family Evaluation_{m[1]} and her children" if m else "Family Evaluation_"


# ---------- the record sites for the Research in Claude screen ----------
# Keep in step with the "Site lists by country" table in _tools/skills/fh-research-sources/SKILL.md.

CZECH_NOTE = "Bohemia, Moravia and Czech Silesia, part of Austria before 1918"
AU_FOOTNOTE = ("* Queensland was originally part of New South Wales. Some states also have church records "
               "predating civil registration.")
AU_STATES = "states and territories"   # Australia's list that is ticked on its own page (AustraliaStates)
SITES = [   # (country, [(list name, [(site, address and note)])]); a list name is "" when the country has one list
    ("United States", [
        ("records", [("Ancestry", "ancestry.com"), ("American Ancestors", "americanancestors.org"),
                     ("Fold3", "fold3.com, military")]),
        ("graves and newspapers", [("Find a Grave", "findagrave.com"), ("Newspapers.com", "newspapers.com"),
                                   ("Newspaper Archive", "newspaperarchive.com"),
                                   ("Chronicling America", "loc.gov, free")])]),
    ("England and Wales", [
        ("", [("Ancestry", "ancestry.com"), ("Findmypast", "findmypast.co.uk"),
              ("GRO", "gro.gov.uk, birth and death indexes"), ("Newspapers.com", "newspapers.com, UK papers"),
              ("Lancashire OPC", "lan-opc.org.uk, Lancashire parish registers, free; only if the family lived in Lancashire")])]),
    ("Scotland", [
        ("", [("ScotlandsPeople", "scotlandspeople.gov.uk"), ("Findmypast", "findmypast.co.uk"),
              ("Ancestry", "ancestry.com")])]),
    ("Ireland", [
        ("", [("IrishGenealogy.ie", "irishgenealogy.ie, civil and church"),
              ("Census of Ireland 1901/1911", "nationalarchives.ie"), ("Findmypast", "findmypast.ie"),
              ("Ancestry", "ancestry.com")])]),
    ("France", [
        ("", [("Geneanet", "geneanet.org"), ("Filae", "filae.com")])]),
    ("Denmark", [
        ("", [("Danish Family Search", "danishfamilysearch.com"), ("Arkivalieronline", "sa.dk, church books"),
              ("Geneanet", "geneanet.org")])]),
    ("Germany", [
        ("", [("Archion", "archion.de, Protestant church books"),
              ("Matricula", "matricula-online.eu, Catholic church books, free"),
              ("CompGen", "compgen.de, local family books and GEDBAS"),
              ("Ancestry", "ancestry.com, German collections")])]),
    ("Sweden", [
        ("", [("ArkivDigital", "arkivdigital.net, church books and household examination rolls"),
              ("Riksarkivet", "sok.riksarkivet.se, National Archives, census and records, free"),
              ("Ancestry", "ancestry.com, Swedish church records")])]),
    ("Czech Republic", [
        ("Prague, central, west and south Bohemia", [
            ("Prague City Archives", "katalog.ahmp.cz/pragapublica, Prague parishes"),
            ("eBadatelna", "ebadatelna.soapraha.cz, Central Bohemia"),
            ("Porta fontium", "portafontium.eu, West Bohemia"),
            ("SOA Třeboň", "digi.ceskearchivy.cz, South Bohemia")]),
        ("north and east Bohemia, Moravia and Silesia", [
            ("SOA Litoměřice", "digi.soalitomerice.cz, North Bohemia"),
            ("East Bohemian Archives", "aron.vychodoceskearchivy.cz, Zámrsk"),
            ("Acta Publica", "actapublica.eu, Moravia"),
            ("Zemský archiv Opava", "archives.cz, Silesia and north Moravia")])]),
    ("Australia", [
        ("nationwide", [
            ("Trove", "trove.nla.gov.au, newspapers and gazettes, free"),
            ("Ryerson Index", "ryersonindex.org, death notices and funerals, free"),
            ("Findmypast Australia", "findmypast.com.au"),
            ("Ancestry", "ancestry.com.au, BDM indexes, electoral rolls, passenger lists")]),
        ("war and immigration", [
            ("National Archives of Australia", "recordsearch.naa.gov.au, service and immigration files, free"),
            ("Australian War Memorial", "awm.gov.au, rolls of honour and service, free")]),
        # the state and territory lists are ticked on the Australia page, which opens when Australia is ticked
        (AU_STATES, [
            ("New South Wales (NSW)", "nsw.gov.au/family-and-relationships/family-history-search, from 1856"),
            ("Victoria (VIC)", "bdm.vic.gov.au/research-and-family-history/search-your-family-history, from 1853"),
            ("Queensland (QLD)", "familyhistory.bdm.qld.gov.au, from 1856*"),
            ("Western Australia (WA)",
             "wa.gov.au/organisation/department-of-justice/the-registry-of-births-deaths-and-marriages, from 1841"),
            ("South Australia (SA)", "genealogysa.org.au, from 1842"),
            ("Tasmania (TAS)", "libraries.tas.gov.au, from 1838"),
            ("Northern Territory (NT)", "nt.gov.au/law/bdm/search-births-deaths-and-marriages-records, from 1870"),
            ("Australian Capital Territory (ACT)", "accesscanberra.act.gov.au, from 1930")])]),
]
SITES.sort(key=lambda c: c[0])   # the countries are shown in alphabetical order


def research_request(who, choice):
    """The one-line request sent to Claude after the Research in Claude screen. choice holds the ticked
    "countries", the picked "sites" (None = all sites for those countries), the "others" typed in and,
    when Australia is ticked, the "au_states" sites ticked on the Australia page."""
    parts = []
    au = choice.get("au_states")
    if choice["countries"]:
        parts.append("countries: " + ", ".join(choice["countries"]))
        sites = choice["sites"]
        every = "all sites for these countries" + (", but for Australia's states and territories only those "
                                                    "named next" if au is not None else "")
        parts.append("sites: " + (every if sites is None else ", ".join(sites) if sites else "none from the lists"))
    if au is not None:
        parts.append("Australian states and territories: " + (", ".join(au) if au else "none (nationwide sites only)"))
    if choice["others"]:
        parts.append("also search: " + ", ".join(choice["others"]))
    if not parts:
        parts.append("FamilySearch only, no other sites")
    return f"research {who}. Sites chosen in the app, so don't ask again: " + "; ".join(parts)


# ---------- the window ----------

class BlueButton(tk.Canvas):
    """A light blue button with rounded corners. The standard Mac buttons ignore colours, so this one is
    drawn: lighter when the pointer is over it, darker while pressed, grey when it can't be used."""
    UP, OVER, DOWN, TEXT = "#A9D1F5", "#C4E0F9", "#8DBFEC", "#0B2A4A"
    OFF, OFF_TEXT = "#D3DCE4", "#8A97A3"
    PADX, PADY, RADIUS = 14, 6, 9

    def __init__(self, parent, text, command):
        from tkinter import font as tkfont
        f = tkfont.nametofont("TkDefaultFont")
        w, h = f.measure(text) + 2 * self.PADX, f.metrics("linespace") + 2 * self.PADY
        bg = ttk.Style().lookup("TFrame", "background") or parent.winfo_toplevel().cget("bg")
        super().__init__(parent, width=w, height=h, bg=bg, highlightthickness=0, borderwidth=0, cursor="hand2")
        r, x2, y2 = self.RADIUS, w - 1, h - 1
        pts = [r, 0, x2 - r, 0, x2, 0, x2, r, x2, y2 - r, x2, y2, x2 - r, y2, r, y2, 0, y2, 0, y2 - r, 0, r, 0, 0]
        self.shape = self.create_polygon(pts, smooth=True, splinesteps=24, fill=self.UP, outline="")
        self.label = self.create_text(w / 2, h / 2, text=text, fill=self.TEXT, font=f)
        self.command, self.enabled = command, True
        self.bind("<Enter>", lambda e: self._paint(self.OVER))
        self.bind("<Leave>", lambda e: self._paint(self.UP))
        self.bind("<ButtonPress-1>", lambda e: self._paint(self.DOWN))
        self.bind("<ButtonRelease-1>", self._release)

    def colour(self):
        return self.itemcget(self.shape, "fill")

    def _paint(self, colour):
        if self.enabled:
            self.itemconfig(self.shape, fill=colour)

    def _release(self, e):
        if not self.enabled:
            return
        self._paint(self.OVER)
        if 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height():   # released over the button
            self.command()

    def state(self, spec):
        """Takes ["disabled"] or ["!disabled"], like a ttk button."""
        self.enabled = "disabled" not in spec
        self.itemconfig(self.shape, fill=self.UP if self.enabled else self.OFF)
        self.itemconfig(self.label, fill=self.TEXT if self.enabled else self.OFF_TEXT)
        self.config(cursor="hand2" if self.enabled else "arrow")


class TabButton(tk.Canvas):
    """A tab in the heading row: green with white text when it is the open tab, light grey otherwise.
    The notebook's own tabs are hidden, so these sit beside the app's name instead."""
    ON, ON_TEXT, OFF, OVER, OFF_TEXT = GREEN, "white", "#E2E6EA", "#D0D6DC", "#1F2A33"
    PADX, PADY, RADIUS = 16, 7, 9

    def __init__(self, parent, text, command):
        from tkinter import font as tkfont
        f = tkfont.nametofont("TkDefaultFont").copy()
        f.configure(weight="bold")
        self._font = f
        w, h = f.measure(text) + 2 * self.PADX, f.metrics("linespace") + 2 * self.PADY
        bg = ttk.Style().lookup("TFrame", "background") or parent.winfo_toplevel().cget("bg")
        super().__init__(parent, width=w, height=h, bg=bg, highlightthickness=0, borderwidth=0, cursor="hand2")
        r, x2, y2 = self.RADIUS, w - 1, h - 1
        pts = [r, 0, x2 - r, 0, x2, 0, x2, r, x2, y2 - r, x2, y2, x2 - r, y2, r, y2, 0, y2, 0, y2 - r, 0, r, 0, 0]
        self.shape = self.create_polygon(pts, smooth=True, splinesteps=24, fill=self.OFF, outline="")
        self.label = self.create_text(w / 2, h / 2, text=text, fill=self.OFF_TEXT, font=f)
        self.command, self.on, self.enabled = command, False, True
        self.bind("<Enter>", lambda e: self.on or not self.enabled or self.itemconfig(self.shape, fill=self.OVER))
        self.bind("<Leave>", lambda e: self.on or not self.enabled or self.itemconfig(self.shape, fill=self.OFF))
        self.bind("<ButtonRelease-1>", lambda e: self.enabled and self.command())

    def set_on(self, on):
        self.on = on
        self._paint()

    def state(self, spec):
        """Takes ["disabled"] or ["!disabled"], like a ttk button. A disabled tab is greyed out and can't be opened."""
        self.enabled = "disabled" not in spec
        self.config(cursor="hand2" if self.enabled else "arrow")
        self._paint()

    def _paint(self):
        if self.on:
            fill, text = self.ON, self.ON_TEXT
        elif self.enabled:
            fill, text = self.OFF, self.OFF_TEXT
        else:
            fill, text = BlueButton.OFF, BlueButton.OFF_TEXT
        self.itemconfig(self.shape, fill=fill)
        self.itemconfig(self.label, fill=text)


def site_label(site, addr):
    """How a site is named in the request to Claude: "Trove (trove.nla.gov.au)"."""
    return f"{site} ({addr.split(',')[0]})"


def au_state_sites():
    """Australia's state and territory sites: [(state, address and "from <year>")]."""
    return next(ss for c, lists in SITES if c == "Australia" for t, ss in lists if t == AU_STATES)


class AustraliaStates(tk.Toplevel):
    """The page that opens when Australia is ticked: one tick box per state or territory, with the year its
    civil registration began and its family history website. Done goes back to the Research screen with the
    ticks in self.result (a set of state names); Cancel leaves self.result None."""

    def __init__(self, parent, name, ticked):
        super().__init__(parent)
        self.result = None
        self.title("Australia")
        self.transient(parent)
        self.resizable(False, False)
        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Which Australian states or territories did {name} live in?",
                  font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        ttk.Label(body, text="The nationwide sites (Trove, Ryerson Index and the others) are on the Research "
                             "screen. Tick the states here to search their family history sites as well.",
                  foreground="gray", wraplength=640, justify="left").pack(anchor="w", pady=(2, 12))
        grid = ttk.Frame(body)
        grid.pack(anchor="w")
        bold = ("TkDefaultFont", 13, "bold")
        for col, head in enumerate(("State or territory", "Civil registration began", "Research website")):
            ttk.Label(grid, text=head, font=bold).grid(row=0, column=col, sticky="w", padx=(0, 24), pady=(0, 4))
        self.vars = {}
        for r, (state, addr) in enumerate(au_state_sites(), start=1):
            web, year = (x.strip() for x in addr.split(",", 1))
            v = tk.BooleanVar(value=state in ticked)
            self.vars[state] = v
            ttk.Checkbutton(grid, text=state, variable=v).grid(row=r, column=0, sticky="w", padx=(0, 24), pady=2)
            ttk.Label(grid, text=year.replace("from ", "")).grid(row=r, column=1, sticky="w", padx=(0, 24))
            link = ttk.Label(grid, text=web.split("/")[0], foreground="#1A5FB4", cursor="hand2")
            link.grid(row=r, column=2, sticky="w")
            link.bind("<Button-1>", lambda e, u=web: webbrowser.open("https://" + u))
        ttk.Label(body, text=AU_FOOTNOTE, foreground="gray", wraplength=640, justify="left").pack(
            anchor="w", pady=(10, 0))
        ttk.Label(body, text="Click a website to open it in your browser.", foreground="gray").pack(
            anchor="w", pady=(4, 0))
        btns = ttk.Frame(body)
        btns.pack(anchor="e", pady=(18, 0))
        BlueButton(btns, text="Cancel", command=self.cancel).pack(side="left", padx=(0, 10))
        BlueButton(btns, text="Done", command=self.done).pack(side="left")
        self.bind("<Escape>", lambda e: self.cancel())
        self.bind("<Return>", lambda e: self.done())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.update_idletasks()                # over the Research screen
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - self.winfo_reqwidth()) // 2)
        y = parent.winfo_rooty() + 40
        self.geometry(f"+{x}+{y}")
        self.grab_set()
        self.focus_set()

    def done(self):
        self.result = {s for s, v in self.vars.items() if v.get()}
        self.close()

    def cancel(self):
        self.result = None
        self.close()

    def close(self):
        self.grab_release()
        parent = self.master
        self.destroy()
        parent.grab_set()                      # the Research screen takes the clicks again
        parent.focus_set()


class ResearchChoices(tk.Toplevel):
    """The screen that opens from Research in Claude: the country and site tick boxes the research skill
    would otherwise ask for in Claude. self.result stays None when the user cancels."""
    WRAP = 560

    def __init__(self, parent, name, last=None):
        super().__init__(parent)
        self.result = None
        self.title(f"Research {name}")
        self.transient(parent)
        self.resizable(False, False)
        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Which countries did {name} live in?",
                  font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        ttk.Label(body, text="FamilySearch is always searched. Tick the countries for the other record sites.",
                  foreground="gray").pack(anchor="w", pady=(2, 10))
        grid = ttk.Frame(body)
        grid.pack(anchor="w")
        last = last or {}
        self.name = name
        self.country_vars = {}
        for i, (country, _) in enumerate(SITES):
            v = tk.BooleanVar(value=country in last.get("countries", []))
            self.country_vars[country] = v
            cmd = self.australia_clicked if country == "Australia" else self.show_sites
            ttk.Checkbutton(grid, text=country, variable=v, command=cmd).grid(
                row=i // 3, column=i % 3, sticky="w", padx=(0, 28), pady=3)
        # Australia's states: ticked on the Australia page; last time's are ticked again
        said_sites = last.get("sites", [])
        self.au_states = {s for s, _ in au_state_sites() if any(x.startswith(s) for x in said_sites)}
        self.au_row = ttk.Frame(body)          # "Australian states and territories: …  [Choose states]"
        self.au_text = ttk.Label(self.au_row, wraplength=self.WRAP - 160, justify="left")
        self.au_text.pack(side="left")
        BlueButton(self.au_row, text="Choose states", command=self.choose_states).pack(side="left", padx=(12, 0))
        self.au_after = grid
        # once a country is ticked: a blank line, "Web sites to search", then the ticked countries' websites
        self.web_box = ttk.Frame(body)
        self.web_box.pack(fill="x")
        self.web_head = ttk.Label(self.web_box, text="Web sites to search")
        self.site_list = ttk.Label(self.web_box, foreground="gray", wraplength=self.WRAP, justify="left")
        if last:
            said = "; ".join(x for x in (", ".join(last.get("countries", [])),
                                         ", ".join(last.get("sites", []))) if x) or "FamilySearch only"
            ttk.Label(body, text=f"Last time ({last['file']}): {said}", foreground="gray",
                      wraplength=self.WRAP, justify="left").pack(anchor="w", pady=(6, 0))

        ttk.Separator(body).pack(fill="x", pady=12)
        self.mode = tk.StringVar(value="all")
        mrow = ttk.Frame(body)
        mrow.pack(anchor="w")
        ttk.Radiobutton(mrow, text="All sites for these countries", variable=self.mode, value="all",
                        command=self.show_sites).pack(side="left", padx=(0, 28))
        ttk.Radiobutton(mrow, text="Let me pick sites", variable=self.mode, value="pick",
                        command=self.show_sites).pack(side="left")
        self.holder = ttk.Frame(body)          # the site tick boxes, only for "Let me pick sites"
        self.holder.pack(fill="x")
        self.site_vars = {}                    # kept while the screen is open, so ticks survive a redraw

        ttk.Label(body, text="Other sites or URLs to search (separate with commas):").pack(anchor="w", pady=(14, 3))
        self.other_var = tk.StringVar()
        other = tk.Entry(body, textvariable=self.other_var, width=64, bg="white", fg="black",
                         insertbackground="black", selectbackground="#A9D1F5", selectforeground="black",
                         relief="solid", borderwidth=1, highlightthickness=0)
        other.pack(fill="x", ipady=2)

        btns = ttk.Frame(body)
        btns.pack(anchor="e", pady=(18, 0))
        BlueButton(btns, text="Cancel", command=self.cancel).pack(side="left", padx=(0, 10))
        BlueButton(btns, text="Start", command=self.start).pack(side="left")
        self.bind("<Escape>", lambda e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.show_sites()
        self.update_idletasks()                # centre it over the main window
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - self.winfo_reqwidth()) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - self.winfo_reqheight()) // 3)
        self.geometry(f"+{x}+{y}")
        self.grab_set()
        self.focus_set()

    def australia_clicked(self):
        """Ticking Australia opens its states page; unticking it just hides the states line."""
        if self.country_vars["Australia"].get():
            self.choose_states()
        else:
            self.show_sites()

    def choose_states(self):
        page = AustraliaStates(self, self.name, self.au_states)
        self.wait_window(page)
        if page.result is not None:
            self.au_states = page.result
        self.show_sites()

    def show_states(self):
        self.au_row.pack_forget()
        if not self.country_vars["Australia"].get():
            return
        picked = [s for s, _ in au_state_sites() if s in self.au_states]
        self.au_text.config(text="Australian states and territories: "
                                 + (", ".join(picked) if picked else "none (nationwide sites only)"))
        self.au_row.pack(anchor="w", pady=(8, 0), after=self.au_after)

    def list_sites(self):
        """Under the countries: the websites of the ticked countries as one list, each website once
        (ancestry.com, for one, is on several countries' lists)."""
        webs = []
        for country, lists in SITES:
            if self.country_vars[country].get():
                for title, sites in lists:
                    for site, addr in sites:
                        if title == AU_STATES and site not in self.au_states:
                            continue
                        web = addr.split(",")[0]
                        if web not in webs:
                            webs.append(web)
        self.web_head.pack_forget()
        self.site_list.pack_forget()
        self.web_box.config(height=1)          # nothing ticked: no heading and no list
        if not webs:
            return
        text = ", ".join(webs)
        if self.country_vars["Czech Republic"].get():
            text += f"\nCzech Republic: {CZECH_NOTE}."
        self.site_list.config(text=text)
        self.web_head.pack(anchor="w", pady=(18, 2))
        self.site_list.pack(anchor="w")

    def show_sites(self):
        self.show_states()
        self.list_sites()
        for w in self.holder.winfo_children():
            w.destroy()
        self.holder.config(height=1)           # an emptied frame keeps its old size unless told otherwise
        self.unbind_all("<MouseWheel>")
        if self.mode.get() != "pick":
            return
        ticked = [c for c, _ in SITES if self.country_vars[c].get()]
        if not ticked:
            return
        bg = ttk.Style().lookup("TFrame", "background") or self.cget("bg")
        canvas = tk.Canvas(self.holder, bg=bg, highlightthickness=0, borderwidth=0)
        inner = ttk.Frame(canvas)
        canvas.create_window(0, 0, window=inner, anchor="nw")
        bold = ("TkDefaultFont", 13, "bold")
        for country, lists in SITES:
            if country not in ticked:
                continue
            for title, sites in lists:
                if title == AU_STATES:         # these are ticked on the Australia page
                    continue
                ttk.Label(inner, text=country + (f": {title}" if title else ""), font=bold).pack(
                    anchor="w", pady=(10, 2))
                for site, addr in sites:
                    v = self.site_vars.setdefault((country, title, site), tk.BooleanVar(value=False))
                    row = ttk.Frame(inner)
                    row.pack(anchor="w", padx=(12, 0))
                    ttk.Checkbutton(row, text=site, variable=v).pack(side="left")
                    ttk.Label(row, text=addr, foreground="gray").pack(side="left", padx=(6, 0))
        inner.update_idletasks()
        w, h = inner.winfo_reqwidth(), inner.winfo_reqheight()
        self.update_idletasks()                # the rest of the screen, so the whole screen fits the display
        room = self.winfo_screenheight() - 140 - self.winfo_reqheight()
        shown = min(h, max(150, min(320, room)))
        canvas.config(width=w, height=shown, scrollregion=(0, 0, w, h))
        canvas.pack(side="left", fill="x", expand=True)
        if h > shown:                          # a long list scrolls, so the buttons stay on the screen
            sb = ttk.Scrollbar(self.holder, command=canvas.yview)
            canvas.config(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            step = 1 if sys.platform == "darwin" else 120
            canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / step), "units"))

    def start(self):
        countries = [c for c, _ in SITES if self.country_vars[c].get()]
        others = [x.strip() for x in self.other_var.get().split(",") if x.strip()]
        sites = None                           # None = all sites for the ticked countries
        if self.mode.get() == "pick" and countries:
            sites = []
            for country, lists in SITES:
                for title, ss in lists:
                    for site, addr in ss:
                        v = self.site_vars.get((country, title, site))
                        label = site_label(site, addr)
                        if country in countries and v is not None and v.get() and label not in sites:
                            sites.append(label)
            if not sites and not others and not ("Australia" in countries and self.au_states):
                messagebox.showinfo(APP, "Tick at least one site, or choose All sites for these countries.",
                                    parent=self)
                return
        if not countries and not others and not messagebox.askyesno(
                APP, "No countries are ticked and no other sites are typed in.\n\nSearch FamilySearch only?",
                parent=self):
            return
        au = None
        if "Australia" in countries:
            au = [site_label(s, a) for s, a in au_state_sites() if s in self.au_states]
        self.result = {"countries": countries, "sites": sites, "others": others, "au_states": au}
        self.close()

    def cancel(self):
        self.result = None
        self.close()

    def close(self):
        self.unbind_all("<MouseWheel>")
        self.grab_release()
        self.destroy()


class ArchivePage(ttk.Frame):
    """The Show Archive tab: the people in the archive beside the Genealogy folder. Open their folder,
    open them in FamilySearch, or restore them to Family Research Logs. Same layout as Family Research Logs."""
    COLS = (("name", "Person", 230), ("birth", "Birth Year", 85), ("pid", "PID", 90), ("family", "Family", 160), ("log", "Log uploaded", 130),
            ("story", "Story uploaded", 130), ("note", "Note Upload", 130), ("date", "Archived", 110))

    def __init__(self, parent, app):
        super().__init__(parent, padding=6)
        self.app = app
        box = self
        self.where = tk.StringVar()
        ttk.Label(box, textvariable=self.where, foreground="gray", wraplength=1100).pack(anchor="w", pady=(2, 6))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Find:").pack(side="left")
        self.find = tk.StringVar()
        self.find.trace_add("write", lambda *_: self.fill())
        e = tk.Entry(bar, textvariable=self.find, width=24, bg="white", fg="black", insertbackground="black",
                     relief="solid", borderwidth=1, highlightthickness=0)
        e.pack(side="left", padx=(6, 4), ipady=2)
        e.bind("<Escape>", lambda ev: self.find.set(""))
        BlueButton(bar, text="Clear", command=lambda: self.find.set("")).pack(side="left")
        BlueButton(bar, text="Open Archive Folder", command=self.open_root).pack(side="right")
        tf = ttk.Frame(box)
        tf.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in self.COLS], show="headings", selectmode="browse")
        for key, title, width in self.COLS:
            self.tree.heading(key, text=title, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, anchor="w", stretch=key in ("name", "family"))
        sb = ttk.Scrollbar(tf, command=self.tree.yview)
        self.tree.config(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda ev: self.open_folder())
        self.tree.bind("<<TreeviewSelect>>", lambda ev: self.set_buttons())
        btns = ttk.Frame(box)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Label(btns, text="For the chosen person:").pack(side="left", padx=(0, 6))
        self.b_open = BlueButton(btns, text="Open Folder", command=self.open_folder)
        self.b_fs = BlueButton(btns, text="Open in FS", command=self.open_fs)
        self.b_restore = BlueButton(btns, text="Restore", command=self.restore)
        for b in (self.b_open, self.b_fs, self.b_restore):
            b.pack(side="left", padx=(0, 6))
        self.count = tk.StringVar()
        ttk.Label(box, textvariable=self.count, foreground="gray").pack(anchor="w", pady=(6, 0))
        self.folders = {}
        self.sort = ("name", False)
        self.fill()

    def sort_by(self, key):
        """Click a heading to sort by it; click it again to reverse (as on Upload Status)."""
        k, rev = self.sort
        self.sort = (key, not rev if k == key else False)
        self.fill()

    def _sort_key(self, key, values):
        """Person by surname, Birth Year by year, the date columns by date, the rest as text."""
        i = [c[0] for c in self.COLS].index(key)
        v = str(values[i])
        if key == "name":
            return (v.lower(),)
        if key == "birth":
            return (v[-4:] or "9999", values[0].lower())
        if key in ("log", "story", "note", "date"):
            d = App._parse_day(v.replace("✓", "").strip())
            return (d.isoformat() if d else "9999", values[0].lower())
        return (v.lower(), values[0].lower())

    def fill(self):
        app = self.app
        root = archive_logs(app.gen) if app.gen else None
        problem = archive_problem(app.gen) if app.gen else "No Genealogy folder is chosen."
        self.where.set((f"Kept in {root}" if root else "")
                       + (f"\n{problem} Archiving and Restore work only on the computer with the main "
                          "Genealogy folder." if problem else
                          "\nDouble-click a person to open their folder. Restore moves them back to "
                          "Family Research Logs."))
        rows = {r["pid"].upper(): r for r in getattr(app, "up_rows", [])}   # dates from the tracker
        keep = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.folders = {}
        pids, words = search_terms(self.find.get())
        shown = 0
        items = []
        for p in sorted(app.archived, key=lambda f: surname_key(person_name(f), folder_pid(f) or "")):
            pid = folder_pid(p) or p.name
            if pids and pid.upper() not in pids:
                continue
            if words and not all(w in f"{p.parent.name} {p.name}".lower() for w in words):
                continue
            name = last_first(person_name(p))
            self.folders[pid] = p
            r = rows.get(pid.upper(), {})
            st = r.get("states", {})
            items.append((pid, (name, r.get("birth", ""), pid, p.parent.name, st.get("log", ("", ""))[1],
                                st.get("story", ("", ""))[1], App.note_text(r) if r else "", r.get("archived_on", ""))))
        key, rev = self.sort
        if key != "name":                       # already in surname order
            items.sort(key=lambda it: self._sort_key(key, it[1]))
        if rev:
            items.reverse()
        for pid, values in items:
            self.tree.insert("", "end", iid=pid, values=values)
            shown += 1
        self.count.set(f"Showing {shown} of {len(app.archived)} archived people.")
        if keep and keep[0] in self.folders:
            self.tree.selection_set(keep[0])
        self.set_buttons()

    def chosen(self):
        sel = self.tree.selection()
        return (sel[0], self.folders.get(sel[0])) if sel else (None, None)

    def set_buttons(self):
        pid, folder = self.chosen()
        for b in (self.b_open, self.b_fs):
            b.state(["!disabled"] if folder else ["disabled"])
        ok = folder and not archive_problem(self.app.gen) and not self.app.busy
        self.b_restore.state(["!disabled"] if ok else ["disabled"])

    def open_root(self):
        root = archive_logs(self.app.gen) if self.app.gen else None
        if root and root.is_dir():
            open_path(root)
        else:
            messagebox.showinfo(APP, "No one has been archived yet, so there is no archive folder.")

    def open_folder(self):
        _, folder = self.chosen()
        if folder:
            open_path(folder)

    def open_fs(self):
        pid, folder = self.chosen()
        if folder and folder_pid(folder):
            self.app.open_fs(pid)

    def restore(self):
        pid, folder = self.chosen()
        if folder and self.app.restore_person(pid):
            self.app.nb.select(0)             # show them in the Builder


class CleanupWindow(tk.Toplevel):
    """The progress window for Cleanup Dry Run and Cleanup Final (the Tools menu): runs
    cleanup_superseded.py in the background and shows everything it prints."""

    def __init__(self, app, tools, apply):
        super().__init__(app)
        self.app, self.q = app, queue.Queue()
        title = "Cleanup Final" if apply else "Cleanup Dry Run"
        self.title(f"{APP} — {title}")
        self.geometry("820x560")
        self.minsize(500, 300)
        self.transient(app)
        top = ttk.Frame(self, padding=(12, 10, 12, 4))
        top.pack(fill="x")
        ttk.Label(top, text=title, foreground=GREEN, font=("TkDefaultFont", 16, "bold")).pack(side="left")
        ttk.Label(self, padding=(12, 0), wraplength=780, justify="left",
                  text=("Deletes the older copies in the Superseded folders. " if apply else
                        "Lists what Cleanup Final would delete. Nothing is deleted. ")
                  + "The latest copy of each file is kept, and the tracker keeps every backup from today "
                    "and yesterday plus one a day for 14 days.").pack(fill="x")
        self.status = tk.StringVar(value="Running…")
        self.bar = ttk.Progressbar(self, mode="indeterminate")
        self.bar.pack(fill="x", padx=12, pady=(8, 2))
        self.bar.start(12)
        ttk.Label(self, textvariable=self.status, padding=(12, 0)).pack(fill="x")
        bottom = ttk.Frame(self, padding=(12, 6, 12, 12))
        bottom.pack(fill="x", side="bottom")
        self.b_close = BlueButton(bottom, text="Close", command=self.close)
        self.b_close.pack(side="right")
        self.b_close.state(["disabled"])
        tf = ttk.Frame(self, padding=(12, 6, 12, 0))
        tf.pack(fill="both", expand=True)
        self.txt = tk.Text(tf, wrap="none", state="disabled", font="TkFixedFont")
        ysb = ttk.Scrollbar(tf, command=self.txt.yview)
        xsb = ttk.Scrollbar(tf, orient="horizontal", command=self.txt.xview)
        self.txt.config(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        ysb.pack(side="right", fill="y")
        xsb.pack(side="bottom", fill="x")
        self.txt.pack(side="left", fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.running = True
        app.busy = True                  # no other job while the cleanup runs (they share the output)
        app.set_buttons()
        app.status_var.set(title + "…")
        args = ["--root", app.gen] + (["--apply"] if apply else [])
        self.title_text = title

        def work():
            out = Writer(self.q)
            try:
                ok = run_script(tools, "cleanup_superseded.py", *args, out=out)
            except Exception:
                self.q.put(("log", traceback.format_exc()))
                ok = False
            self.q.put(("done", ok))

        threading.Thread(target=work, daemon=True).start()
        self.after(100, self._pump)

    def say(self, text):
        self.txt.config(state="normal")
        self.txt.insert("end", text)
        self.txt.see("end")
        self.txt.config(state="disabled")

    def _pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.say(val)
                else:
                    self.finish(val)
                    return
        except queue.Empty:
            pass
        self.after(100, self._pump)

    def finish(self, ok):
        self.running = False
        self.bar.stop()
        self.bar.config(mode="determinate", value=100 if ok else 0)
        text = self.txt.get("1.0", "end")
        m = re.search(r"Total: (\d+) older copies, (.+?)\.\s*$", text, re.M)
        if not ok:
            msg = "Something went wrong — see the messages below."
        elif self.title_text == "Cleanup Final":
            msg = f"Finished: deleted {m.group(1)} older copies ({m.group(2)})." if m else "Finished: nothing to delete."
        else:
            msg = (f"Finished: Cleanup Final would delete {m.group(1)} older copies ({m.group(2)}). "
                   "Nothing was deleted." if m else "Finished: nothing to delete.")
        self.status.set(msg)
        self.app.status_var.set(f"{self.title_text}: {msg}")
        self.app.busy = False
        self.app.set_buttons()
        self.b_close.state(["!disabled"])

    def close(self):
        if not self.running:
            self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        self.geometry("1340x720")
        self.minsize(860, 540)
        self.q = queue.Queue()
        self.busy = False
        self.gen = None
        self.people, self.shown = [], []
        self.archived = []             # person folders in the archive beside the Genealogy folder
        self.archive_page = None
        self._dup_warned = set()
        self.folder = None
        self.data_files, self.eval_files, self.study_files = [], [], []
        self.waiting_pid = None        # PID sent with Research in Claude: chosen once Claude makes its folder
        self._set_icon()
        self._build()
        self.bind("<Activate>", self.check_new_people)
        self.after(100, self._pump)
        g = guess_genealogy()
        if g:
            self.set_gen(g)
        else:
            self.after(300, self.choose_gen)

    def _set_icon(self):
        """The window's own icon (title bar and taskbar on Windows); the build sets the app file's icon."""
        png = BUNDLED_TOOLS / "icons" / "fh_app.png"
        try:
            img = tk.PhotoImage(file=str(png))
            self._icon = img.subsample(max(1, img.width() // 256))
            self.iconphoto(True, self._icon)
        except Exception:
            pass

    def _build(self):
        pad = dict(padx=8, pady=4)
        # heading: the app icon, then the name in the FamilySearch green of the icon
        head = ttk.Frame(self)
        head.pack(fill="x", padx=8, pady=(8, 2))
        try:
            self._head_icon = tk.PhotoImage(file=str(BUNDLED_TOOLS / "icons" / "fh_app_48.png"))
            ttk.Label(head, image=self._head_icon).pack(side="left", padx=(0, 8))
        except Exception:
            pass
        ttk.Label(head, text=APP, foreground=GREEN, font=("TkDefaultFont", 22, "bold")).pack(side="left")
        # the tabs sit in the heading row, about one button's length after the name
        self.tab_bar = ttk.Frame(head)
        self.tab_bar.pack(side="left", padx=(110, 0))
        # move the chosen person to the archive: shown only when their log and story are uploaded and
        # their Final Note is added, or at any time for a person in "XXNot in my line"; never without a
        # tracker row (see set_archive_button)
        self.b_archive = BlueButton(head, text="Archive", command=self.archive_current)
        ttk.Separator(self).pack(fill="x", padx=8, pady=(4, 2))

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(self, textvariable=self.status_var, relief="sunken", anchor="w").pack(fill="x", side="bottom")

        # four pages: the Builder, the Upload Status report, the archived people and the Statistics. The notebook's
        # own tabs are hidden; the TabButtons in the heading row switch between the pages.
        st = ttk.Style()
        st.layout("Tabless.TNotebook.Tab", [])
        self.nb = ttk.Notebook(self, style="Tabless.TNotebook")
        self.nb.pack(fill="both", expand=True, **pad)
        builder = ttk.Frame(self.nb)
        self.nb.add(builder, text="Builder")
        self.up_tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(self.up_tab, text="Upload Status")
        self.arch_tab = ttk.Frame(self.nb)
        self.nb.add(self.arch_tab, text="Show Archive")
        self.stats_tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(self.stats_tab, text="Statistics")
        self.tab_buttons = {}
        for page in (builder, self.up_tab, self.arch_tab, self.stats_tab):
            b = TabButton(self.tab_bar, self.nb.tab(page, "text"), command=lambda w=page: self.nb.select(w))
            b.pack(side="left", padx=(0, 6))
            self.tab_buttons[str(page)] = b
        self.tab_buttons[str(builder)].set_on(True)
        # Tools is not a page: it opens a menu (the Superseded cleanup, on the main computer only)
        self.b_tools = TabButton(self.tab_bar, "Tools", command=self.show_tools_menu)
        self.b_tools.pack(side="left", padx=(0, 6))
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.tab_changed())
        self._build_uploads(self.up_tab)
        self._build_stats(self.stats_tab)
        self.archive_page = ArchivePage(self.arch_tab, self)
        self.archive_page.pack(fill="both", expand=True)

        # the Genealogy folder row is on the Builder tab only; Upload Status and Statistics read
        # the tracker again whenever they are shown or the app comes back to the front
        top = ttk.Frame(builder)
        top.pack(fill="x", pady=(2, 2))
        ttk.Label(top, text="Genealogy folder:").pack(side="left")
        self.gen_var = tk.StringVar(value="(not chosen)")
        ttk.Label(top, textvariable=self.gen_var).pack(side="left", padx=6)   # same colour as the name
        BlueButton(top, text="Refresh", command=self.refresh).pack(side="right")
        BlueButton(top, text="Change…", command=self.choose_gen).pack(side="right", padx=4)

        panes = ttk.PanedWindow(builder, orient="horizontal")
        panes.pack(fill="both", expand=True, pady=(4, 0))

        left = ttk.Frame(panes)
        panes.add(left, weight=1)
        find_row = ttk.Frame(left)   # the wording and the box on one line
        find_row.pack(fill="x")
        ttk.Label(find_row, text="Find a person below (name, surname or PID):").pack(side="left")
        self.find_var = tk.StringVar()
        self.find_var.trace_add("write", lambda *_: self.fill_people())
        # a plain tk.Entry with fixed colours, so pasted text always shows (dark mode too)
        self.find_entry = tk.Entry(find_row, textvariable=self.find_var, width=14, bg="white", fg="black",
                                   insertbackground="black", selectbackground="#A9D1F5", selectforeground="black",
                                   relief="solid", borderwidth=1, highlightthickness=0)
        self.find_entry.pack(side="left", fill="x", expand=True, padx=(6, 4), ipady=2)
        self.find_entry.bind("<Escape>", lambda e: self.clear_find())
        BlueButton(find_row, text="Clear", command=self.clear_find).pack(side="left")
        ttk.Label(left, text="Or choose a person below (right-click for more).").pack(anchor="w", pady=(4, 4))
        lf = ttk.Frame(left)
        lf.pack(fill="both", expand=True)
        # fixed white background and black text, so the list reads the same in dark mode
        self.people_lb = tk.Listbox(lf, activestyle="none", exportselection=False, bg="white", fg="black",
                                    selectbackground="#A9D1F5", selectforeground="black",
                                    relief="solid", borderwidth=1, highlightthickness=0)
        sb = ttk.Scrollbar(lf, command=self.people_lb.yview)
        self.people_lb.config(yscrollcommand=sb.set)
        self.people_lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.people_lb.bind("<<ListboxSelect>>", lambda e: self.pick_person())
        for ev in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):   # right-click is button 2 or 3 on a Mac
            self.people_lb.bind(ev, self.people_menu)
        self.count_var = tk.StringVar()
        ttk.Label(left, textvariable=self.count_var, foreground="gray").pack(anchor="w")

        # Research is done by Claude, not by this app: this copies the request and opens Claude
        ttk.Separator(left).pack(fill="x", pady=(8, 6))
        ttk.Label(left, text="Research a new person in Claude (name and PID):").pack(anchor="w")
        res_row = ttk.Frame(left)
        res_row.pack(fill="x", pady=(4, 0))
        self.research_var = tk.StringVar()
        self.research_entry = tk.Entry(res_row, textvariable=self.research_var, width=14, bg="white", fg="black",
                                       insertbackground="black", selectbackground="#A9D1F5",
                                       selectforeground="black", relief="solid", borderwidth=1,
                                       highlightthickness=0)
        self.research_entry.pack(side="left", fill="x", expand=True, padx=(0, 4), ipady=2)
        self.research_entry.bind("<Return>", lambda e: self.research_in_claude())
        BlueButton(res_row, text="Research in Claude", command=self.research_in_claude).pack(side="left")
        ttk.Label(left, text="Leave it empty to research the person chosen above again.",
                  foreground="gray").pack(anchor="w")

        right = ttk.Frame(panes)
        panes.add(right, weight=3)
        self.name_var = tk.StringVar(value="")
        ttk.Label(right, textvariable=self.name_var, font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        self.info_var = tk.StringVar()
        # birth, death, story and research date, in the same colour as the name
        ttk.Label(right, textvariable=self.info_var, wraplength=700).pack(anchor="w", pady=(0, 6))

        row = self.data_row = ttk.Frame(right)   # shown only when a person has more than one data file
        ttk.Label(row, text="Data file:").pack(side="left")
        self.data_cb = ttk.Combobox(row, state="readonly", width=50)
        self.data_cb.pack(side="left", padx=6)
        self.data_cb.bind("<<ComboboxSelected>>", lambda e: self.show_info())

        btns = self.btns = ttk.Frame(right)
        btns.pack(fill="x", pady=8)
        self.b_open = BlueButton(btns, text="Open Folder", command=lambda: self.folder and open_path(self.folder))
        self.b_fs = BlueButton(btns, text="Open in FS", command=self.open_in_fs)
        for b in (self.b_open, self.b_fs):
            b.pack(side="left", padx=(0, 6))
        # the Rebuild buttons are seldom needed (Claude builds the files itself), so they are hidden
        # until this is ticked; the choice is remembered
        self.show_rebuild = tk.BooleanVar(value=bool(load_settings().get("show_rebuild")))
        ttk.Checkbutton(btns, text="Show rebuild tools", variable=self.show_rebuild,
                        command=self.toggle_rebuild).pack(side="right")
        # how Claude reads FamilySearch: Data set (the default here) or Click (the fallback); saved in
        # _tools/fs_settings.json and named in every research, rerun, evaluation and study request
        self.fs_read_var = tk.StringVar(value="click")
        fsr = ttk.Frame(btns)
        fsr.pack(side="right", padx=(0, 18))
        ttk.Label(fsr, text="FamilySearch reading:").pack(side="left", padx=(0, 4))
        for mode, text in (("dataset", "Data set"), ("click", "Click")):
            ttk.Radiobutton(fsr, text=text, value=mode, variable=self.fs_read_var,
                            command=self.change_fs_read).pack(side="left", padx=(0, 4))
        rb = self.rebuild_box = ttk.Frame(right)
        rrow = ttk.Frame(rb)
        rrow.pack(fill="x", pady=(0, 4))
        self.b_log = BlueButton(rrow, text="Rebuild Research", command=self.do_log)
        self.b_story = BlueButton(rrow, text="Rebuild Story", command=self.do_story)
        self.b_eval = BlueButton(rrow, text="Rebuild Evaluation", command=self.do_eval)
        self.b_study_rb = BlueButton(rrow, text="Rebuild Study", command=self.do_study)
        self.b_track = BlueButton(rrow, text="Update Tracker", command=self.do_tracker)
        for b in (self.b_log, self.b_story, self.b_eval, self.b_study_rb, self.b_track):
            b.pack(side="left", padx=(0, 6))
        ttk.Label(rb, text="The Rebuild buttons remake the files from the data Claude saved; they do no new research. "
                           "Use them after a failed build or a layout change, not for a log or story already in "
                           "FamilySearch.", foreground="gray", wraplength=760).pack(anchor="w")

        # these send a request to Claude, which does the research or writing
        ask = self.ask_row = ttk.Frame(right)
        ask.pack(fill="x", pady=(6, 8))
        ttk.Label(ask, text="Ask Claude to:").pack(side="left", padx=(0, 6))
        self.b_rerun = BlueButton(ask, text="Rerun Research", command=lambda: self.ask_claude("rerun"))
        self.b_write = BlueButton(ask, text="Write Story", command=lambda: self.ask_claude("story"))
        self.b_family = BlueButton(ask, text="Evaluate Family", command=lambda: self.ask_claude("evaluate"))
        self.b_study = BlueButton(ask, text="Same-Name Study", command=lambda: self.ask_claude("study"))
        self.b_upload = BlueButton(ask, text="Upload Log", command=lambda: self.ask_claude("upload"))
        self.b_upstory = BlueButton(ask, text="Upload Story", command=lambda: self.ask_claude("upload_story"))
        for b in (self.b_rerun, self.b_write, self.b_family, self.b_study, self.b_upload, self.b_upstory):
            b.pack(side="left", padx=(0, 6))
        # at the end of the row, only when the person's tracker row is green (log and story both uploaded)
        # and the Final Note is not yet added: ask Claude to add the Final Note in FamilySearch
        self.b_final_note = BlueButton(ask, text="Upload Final Note", command=self.upload_final_note)
        # if the row is ever too narrow for it (a small window or screen, larger fonts), the same button is
        # shown on its own line just under the row instead, so it is never cut off
        self.final_note_row = ttk.Frame(right)
        self.b_final_note2 = BlueButton(self.final_note_row, text="Upload Final Note", command=self.upload_final_note)
        self.b_final_note2.pack(side="left")
        right.bind("<Configure>", lambda e: self.place_final_note(), add="+")
        self.after(150, self.first_sash)
        # the Ask Claude row comes first, then Open Folder / Open in FS / Show rebuild tools, then the Rebuild row
        self.btns.pack_forget()
        self.btns.pack(fill="x", pady=(0, 8), after=self.ask_row)
        self.toggle_rebuild(save=False)

        ttk.Label(right, text="Files in this folder (double-click to open, right-click to delete):").pack(anchor="w")
        ff = ttk.Frame(right)
        ff.pack(fill="x")
        self.files_lb = tk.Listbox(ff, height=7, activestyle="none")
        fsb = ttk.Scrollbar(ff, command=self.files_lb.yview)
        self.files_lb.config(yscrollcommand=fsb.set)
        self.files_lb.pack(side="left", fill="x", expand=True)
        fsb.pack(side="right", fill="y")
        self.files_lb.bind("<Double-Button-1>", lambda e: self.open_file())
        for ev in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):   # right-click is button 2 or 3 on a Mac
            self.files_lb.bind(ev, self.files_menu)

        ttk.Label(right, text="Progress:").pack(anchor="w", pady=(8, 0))
        tf = ttk.Frame(right)
        tf.pack(fill="both", expand=True)
        self.log_txt = tk.Text(tf, height=10, wrap="word", state="disabled")
        tsb = ttk.Scrollbar(tf, command=self.log_txt.yview)
        self.log_txt.config(yscrollcommand=tsb.set)
        self.log_txt.pack(side="left", fill="both", expand=True)
        tsb.pack(side="right", fill="y")

        self.set_buttons()

    # ----- the Upload Status tab -----

    UP_COLS = (("name", "Person", 260), ("birth", "Birth Year", 85), ("pid", "PID", 90), ("family", "Family", 150),
               ("log", "Log", 115), ("story", "Story", 115), ("note", "Note Upload", 115),
               ("evaluation", "Family Evaluation", 160), ("logdate", "Log Date", 105))
    # row colours: (tag, colour, name, meaning)
    ROW_COLOURS = (("done", "#C3E6A8", "Green", "Complete: log and story both uploaded"),
                   ("needs", "#F6C9C4", "Red", "Nothing uploaded yet (not uploaded, or not known —)"),
                   ("log", "#B9D7F5", "Blue", "Only the log uploaded"),
                   ("story", "#FFE98A", "Yellow", "Only the story uploaded"))
    # white: no log or story, so the row colour has nothing to follow; the person has a Family Evaluation
    WHITE_ROW = ("", "white", "White", "No log and no story")
    UP_SHOW = ("Everyone", "Everyone I'm related to", "Everyone I'm not related to",
               "My family", "My spouse's family",
               "Needs uploading (not uploaded)", "Not known (check in FamilySearch)")
    SHOW_NOT_KNOWN = 6                # the Show choice that brings up the "Story is in FamilySearch" button
    NOT_LINE = "XXNot in my line"     # the folder for people who are not direct ancestors

    def _build_uploads(self, tab):
        ttk.Label(tab, text="Logs, stories and Family Evaluations uploaded to FamilySearch Memories, and Final Notes added, from the "
                            "tracker's upload columns. Double-click a person to open them in the Builder.",
                  foreground="gray").pack(anchor="w")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(6, 6))
        ttk.Label(bar, text="Show:").pack(side="left")
        self.up_show = ttk.Combobox(bar, state="readonly", width=44, values=self.UP_SHOW)
        self.up_show.current(0)
        self.up_show.pack(side="left", padx=(6, 10))
        self.up_show.bind("<<ComboboxSelected>>", lambda e: self.fill_uploads())
        ttk.Label(bar, text="Find:").pack(side="left")
        self.up_find = tk.StringVar()
        self.up_find.trace_add("write", lambda *_: self.fill_uploads())
        self.up_find_entry = tk.Entry(bar, textvariable=self.up_find, width=18, bg="white", fg="black",
                                      insertbackground="black", relief="solid", borderwidth=1, highlightthickness=0)
        self.up_find_entry.pack(side="left", padx=(6, 4), ipady=2)
        self.up_find_entry.bind("<Escape>", lambda e: self.clear_up_find())
        BlueButton(bar, text="Clear", command=self.clear_up_find).pack(side="left", padx=(0, 10))
        # the same Refresh as on the Builder tab: reads the folder and tracker again, keeps Find and Show
        BlueButton(bar, text="Refresh", command=self.refresh).pack(side="right")

        tf = ttk.Frame(tab)
        tf.pack(fill="both", expand=True)
        self.up_tree = ttk.Treeview(tf, columns=[c[0] for c in self.UP_COLS], show="headings", selectmode="browse")
        for key, title, width in self.UP_COLS:
            self.up_tree.heading(key, text=title, command=lambda k=key: self.sort_uploads(k))
            self.up_tree.column(key, width=width, anchor="w", stretch=key in ("name", "family"))
        ysb = ttk.Scrollbar(tf, command=self.up_tree.yview)
        self.up_tree.config(yscrollcommand=ysb.set)
        self.up_tree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")
        for tag, colour, _, _ in self.ROW_COLOURS:
            self.up_tree.tag_configure(tag, background=colour, foreground="black")
        # no log or story: plain white, or the Mac's Dark Mode would paint the row dark brown-grey
        self.up_tree.tag_configure("plain", background="white", foreground="black")
        self.up_tree.bind("<Double-1>", lambda e: self.open_upload_person())
        self.up_tree.bind("<Button-1>", lambda e: self.stop_waiting(), add="+")
        # the row colours paint over the Mac's selection highlight, so the chosen row gets its own colour
        # (dark grey, since blue now means "only a log written")
        self.up_tree.tag_configure("chosen", background="#4A4A4A", foreground="white")
        self.up_tag = {}
        self.up_tree.bind("<<TreeviewSelect>>", lambda e: (self.show_chosen_row(), self.set_up_buttons()))

        marks = ttk.Frame(tab)
        marks.pack(fill="x", pady=(6, 0))
        ttk.Label(marks, text="For the chosen person:").pack(side="left", padx=(0, 6))
        self.b_mark = {}
        for kind, label in (("log", "Log"), ("story", "Story"), ("note", "Final Note"), ("evaluation", "Evaluation")):
            b = BlueButton(marks, text=f"{label} Uploaded Today", command=lambda k=kind: self.mark_chosen(k, "uploaded"))
            b.pack(side="left", padx=(0, 6))
            self.b_mark[kind] = b
        self.b_mark_open = BlueButton(marks, text="Open in Builder", command=self.open_upload_person)
        self.b_mark_open.pack(side="left", padx=(0, 6))
        self.b_mark_fs = BlueButton(marks, text="Open in FS", command=self.open_upload_fs)
        self.b_mark_fs.pack(side="left", padx=(0, 6))
        # only with Show: "Not known": after checking FamilySearch, record the story as uploaded on its Story date
        self.b_story_checked = BlueButton(marks, text="Checked: Mark Story with Story Date",
                                          command=self.mark_story_checked)
        self.up_count = tk.StringVar()
        ttk.Label(tab, textvariable=self.up_count, foreground="gray").pack(anchor="w", pady=(6, 0))
        key = ttk.Frame(tab)
        key.pack(anchor="w", pady=(6, 2))
        for i, (_, colour, _, meaning) in enumerate(self.ROW_COLOURS + (self.WHITE_ROW,)):
            self._swatch(key, colour).grid(row=i // 3, column=2 * (i % 3), padx=(0 if i % 3 == 0 else 24, 6), pady=2)
            ttk.Label(key, text=meaning).grid(row=i // 3, column=2 * (i % 3) + 1, sticky="w", pady=2)
        ttk.Label(tab, text="✓ uploaded (date): final, a later rebuild does not change it   ✗ not uploaded   "
                            "— no such file, or not known yet: check FamilySearch, then mark it",
                  foreground="gray").pack(anchor="w")
        self.up_rows, self.up_sort = [], ("name", False)
        self.set_up_buttons()

    @staticmethod
    def _swatch(parent, colour, size=16):
        """A small box filled with one row colour, for the colour keys."""
        return tk.Frame(parent, width=size, height=size, bg=colour, highlightthickness=1,
                        highlightbackground="#7A7A7A")

    @staticmethod
    def row_colour(r):
        """The row's colour tag, from what is uploaded to FamilySearch: done (green, log and story),
        log (blue, only the log), story (yellow, only the story), needs (red, neither), or "" (no log or story)."""
        lg, sy = r["states"]["log"][0], r["states"]["story"][0]
        if lg == "none" and sy == "none":
            return ""
        return ("done" if lg == "done" and sy == "done"
                else "log" if lg == "done"
                else "story" if sy == "done"
                else "needs")

    # ----- the Statistics tab -----

    STAT_COLS = (("done", "✓ Uploaded"), ("needs", "✗ Not uploaded"),
                 ("check", "— Not known"), ("none", "No file"))

    def _build_stats(self, tab):
        head = ttk.Frame(tab)
        head.pack(fill="x")
        ttk.Label(head, text="Statistics", font=("TkDefaultFont", 16, "bold")).pack(side="left")
        BlueButton(head, text="Refresh", command=self.refresh).pack(side="right")
        ttk.Label(tab, text="Everyone in the tracker and every person folder, whatever the Upload Status tab is "
                            "showing. Updated each time this tab is opened, or with Refresh.", foreground="gray").pack(anchor="w")
        self.stats_people = tk.StringVar()
        ttk.Label(tab, textvariable=self.stats_people, font=("TkDefaultFont", 13)).pack(anchor="w", pady=(10, 4))

        ttk.Label(tab, text="Uploads to FamilySearch Memories", font=("TkDefaultFont", 13, "bold")).pack(
            anchor="w", pady=(10, 4))
        grid = tk.Frame(tab, bg="#B8BEC4")      # the gaps between the cells make the lines of the table
        grid.pack(anchor="w")
        heads = ("",) + tuple(t for _, t in self.STAT_COLS) + ("Total with a file",)
        for c, t in enumerate(heads):
            tk.Label(grid, text=t, bg="#E2E6EA", fg="black", font=("TkDefaultFont", 12, "bold"),
                     padx=14, pady=6).grid(row=0, column=c, sticky="nsew", padx=1, pady=1)
        self.stats_cells = {}
        # the ✓ Uploaded cell takes the Upload Status row colour: blue for logs, yellow for stories,
        # green for "Work completed" (log and story both uploaded)
        colour = {tag: c for tag, c, _, _ in self.ROW_COLOURS}
        done_bg = {"log": colour["log"], "story": colour["story"], "work": colour["done"]}
        # Work completed is split into the people still in Family Research Logs (the Builder) and the archived
        done_bg["work_live"] = done_bg["work_arch"] = done_bg["work"]
        for r, (kind, name) in enumerate((("log", "Logs"), ("story", "Stories"), ("work", "Work completed"),
                                          ("work_live", "      In Builder"), ("work_arch", "      In Archive"),
                                          ("evaluation", "Family Evaluations")), start=1):
            sub = kind.startswith("work_")
            tk.Label(grid, text=name, bg="#F4F6F8", fg="black",
                     font=("TkDefaultFont", 12, "normal" if sub else "bold"),
                     padx=14, pady=6, anchor="w").grid(row=r, column=0, sticky="nsew", padx=1, pady=1)
            for c in range(1, len(heads)):
                v = tk.StringVar()
                bg = done_bg.get(kind, "white") if c == 1 else "white"
                tk.Label(grid, textvariable=v, bg=bg, fg="black", font=("TkDefaultFont", 12),
                         padx=14, pady=6).grid(row=r, column=c, sticky="nsew", padx=1, pady=1)
                self.stats_cells[(kind, c)] = v

        ttk.Label(tab, text="People by row colour on Upload Status", font=("TkDefaultFont", 13, "bold")).pack(
            anchor="w", pady=(18, 4))
        key = ttk.Frame(tab)
        key.pack(anchor="w")
        self.stats_colours = {}
        for i, (tag, colour, name, meaning) in enumerate(self.ROW_COLOURS + (self.WHITE_ROW,)):
            self._swatch(key, colour, 18).grid(row=i, column=0, padx=(0, 8), pady=3)
            v = tk.StringVar()
            ttk.Label(key, textvariable=v, width=4, anchor="e", font=("TkDefaultFont", 12, "bold")).grid(
                row=i, column=1, padx=(0, 10), pady=3)
            ttk.Label(key, text=f"{name}: {meaning}").grid(row=i, column=2, sticky="w", pady=3)
            self.stats_colours[tag] = v

    def fill_stats(self):
        if not hasattr(self, "stats_cells"):
            return
        rows = self.up_rows
        in_tracker = sum(1 for r in rows if r["states"]["log"][1] != "? Not in tracker")
        archived = sum(1 for r in rows if r.get("archived"))
        self.stats_people.set(f"{len(rows)} people:  {in_tracker} in the tracker"
                              + (f",  {len(rows) - in_tracker} with a folder but no tracker row"
                                 if len(rows) - in_tracker else "")
                              + (f",  {archived} archived" if archived else ""))
        for kind in ("log", "story", "evaluation"):
            counts = {k: 0 for k, _ in self.STAT_COLS}
            for r in rows:
                counts[r["states"][kind][0]] += 1
            for c, (k, _) in enumerate(self.STAT_COLS, start=1):
                self.stats_cells[(kind, c)].set(str(counts[k]))
            self.stats_cells[(kind, len(self.STAT_COLS) + 1)].set(str(len(rows) - counts["none"]))
        # Work completed: people with both a log and a story, counted as uploaded only when both are
        both = [r for r in rows if r["states"]["log"][0] != "none" and r["states"]["story"][0] != "none"]
        for c in range(1, len(self.STAT_COLS) + 1):
            self.stats_cells[("work", c)].set("")
        self.stats_cells[("work", 1)].set(str(sum(1 for r in rows if self.row_colour(r) == "done")))
        self.stats_cells[("work", len(self.STAT_COLS) + 1)].set(str(len(both)))
        for kind, archived in (("work_live", False), ("work_arch", True)):
            for c in range(1, len(self.STAT_COLS) + 1):
                self.stats_cells[(kind, c)].set("")
            self.stats_cells[(kind, 1)].set(str(sum(1 for r in rows if self.row_colour(r) == "done"
                                                    and bool(r.get("archived")) == archived)))
            self.stats_cells[(kind, len(self.STAT_COLS) + 1)].set(
                str(sum(1 for r in both if bool(r.get("archived")) == archived)))
        for tag, v in self.stats_colours.items():
            v.set(str(sum(1 for r in rows if self.row_colour(r) == tag)))

    @staticmethod
    def _parse_day(v):
        """A tracker date ("3 Dec 2026", "2026-11-21", "3 Dec 2026 (re-run 1)" or a datetime) as a date."""
        if isinstance(v, datetime.datetime):
            return v.date()
        if isinstance(v, datetime.date):
            return v
        s = str(v or "")
        for pat, fmt in ((r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"), (r"\d{1,2} \w{3} \d{4}", "%d %b %Y")):
            m = re.search(pat, s)
            if m:
                try:
                    return datetime.datetime.strptime(m.group(0), fmt).date()
                except ValueError:
                    pass
        return None

    def _up_state(self, value, has_file):
        """(state, text) for one upload cell. A log, story or Family Evaluation, once uploaded, is
        final: it stays uploaded however often it is rebuilt (see upload_status.py)."""
        v = str(value or "").strip()
        if not has_file:
            return "none", "—"
        if re.fullmatch(r"\d{1,2} \w{3} \d{4}", v) and self._parse_day(v):
            return "done", "✓ " + v
        if v == "Yes":
            return "done", "✓ Uploaded"
        if v == "No":
            return "needs", "✗ Not uploaded"
        return "check", "—"   # not known: shown as a dash, coloured red

    def _evaluation_file(self, pid):
        """The newest Family Evaluation .docx or .pdf in this person's folder, or None."""
        folder = self.person_folder(pid)
        files = old_files(folder, "Family Evaluation_") if folder else []
        return max(files, key=lambda p: p.stat().st_mtime) if files else None

    def _family_side(self, pid):
        """"spouse" if FamilySearch's View My Relationship (saved as story.relationship in the person's
        data JSON) goes through the user's wife or husband, "mine" if it is the user's own line, None if not known."""
        folder = self.person_folder(pid)
        if not folder:
            return None
        found = sorted(visible((folder / "json_data").glob("data_*.json")),
                       key=lambda f: f.stat().st_mtime, reverse=True)
        if not found:
            return None
        key = (found[0], found[0].stat().st_mtime)
        cache = self.__dict__.setdefault("_side_cache", {})
        if key not in cache:
            try:
                rel = str((json.loads(found[0].read_text(encoding="utf-8")).get("story") or {})
                          .get("relationship") or "")
            except Exception:
                rel = ""
            low = rel.lower().replace("\u2019", "'")
            cache[key] = (None if not rel.strip() or "not related" in low
                          else "spouse" if re.search(r"\b(wife|husband)'s\b", low.split("(")[0]) else "mine")
        return cache[key]

    def load_uploads(self):
        """One row per person in the tracker, plus person folders the tracker doesn't have yet."""
        rows, self.up_error = [], None
        tracker = self.gen and self.gen / TRACKER
        seen = set()
        if tracker and tracker.is_file():
            try:
                import openpyxl
                wb = openpyxl.load_workbook(tracker, read_only=True)
                try:   # read every row, then close, so the tracker is not left open (Windows can't save over an open file)
                    it = iter(list(wb["Tracker"].iter_rows(values_only=True)))
                finally:
                    wb.close()
                head = [str(h or "") for h in next(it)]
                col = lambda r, h: r[head.index(h)] if h in head and head.index(h) < len(r) else None
                for r in it:
                    pid = col(r, "PID")
                    if not pid:
                        continue
                    seen.add(str(pid).upper())
                    folder = str(col(r, "Folder") or "")
                    family = next((part for part in folder.replace("\\", "/").split("/") if part.endswith(" Family")), "")
                    story = str(col(r, "Story date") or col(r, "Story (Y/N)") or "").strip()
                    has_story = story.startswith("Y") or self._parse_day(story) is not None   # a date, not "Awaiting answer"
                    made = self._parse_day(col(r, "Log date"))
                    ev = self._evaluation_file(pid)   # the tracker keeps no evaluation file or date
                    ev_made = datetime.date.fromtimestamp(ev.stat().st_mtime) if ev else None
                    states = {"log": self._up_state(col(r, "Log uploaded"), bool(col(r, "Log file"))),
                              "story": self._up_state(col(r, "Story uploaded"), has_story),
                              "evaluation": self._up_state(col(r, "Evaluation uploaded"), bool(ev))}
                    if ev_made and states["evaluation"][0] in ("check", "needs"):   # made, not on FamilySearch
                        states["evaluation"] = (states["evaluation"][0],
                                                f"{ev_made.day} {ev_made.strftime('%b %Y')}  Not in FH")
                    logdate = col(r, "Log date")
                    if made and (isinstance(logdate, (datetime.date, datetime.datetime))
                                 or re.match(r"\d{4}-\d{2}-\d{2}", str(logdate))):
                        logdate = f"{made.day} {made.strftime('%b %Y')}"   # the tracker has both styles
                    rows.append({"name": str(col(r, "Name") or ""), "pid": str(pid), "family": family,
                                 "birth": birth_year(col(r, "Birth")),
                                 "notline": self.NOT_LINE in folder.replace("\\", "/").split("/"),
                                 "states": states, "logdate": str(logdate or ""),
                                 "final_note": str(col(r, "Final Note") or "").strip(),   # date it was added
                                 "archived": self.is_archived(pid) and not self.person_folder(pid, archived=False),
                                 "archived_on": str(col(r, "Archived") or "").strip(),
                                 "storydate": (lambda d: f"{d.day} {d.strftime('%b %Y')}" if d else "")(
                                     self._parse_day(story))})
            except Exception as e:
                self.up_error = f"Could not read {TRACKER}: {e}"
        for p in self.people + self.archived:   # folders with no tracker row
            pid = folder_pid(p)
            if pid and pid.upper() not in seen:
                seen.add(pid.upper())
                rows.append({"name": p.name[: -len(pid)].strip(), "pid": pid, "family": p.parent.name, "birth": "",
                             "notline": p.parent.name == self.NOT_LINE,
                             "archived": p in self.archived and not self.person_folder(pid, archived=False),
                             "states": {k: ("check", "? Not in tracker") for k in ("log", "story", "evaluation")},
                             "logdate": ""})
        return rows

    def fill_uploads(self):
        if not hasattr(self, "up_tree"):
            return
        keep = self.up_tree.selection()        # keep the chosen person through a refresh or new filter
        self.up_rows = self.load_uploads()
        show = self.up_show.current()
        pids, words = search_terms(self.up_find.get())
        key, rev = self.up_sort
        sort_key = ((lambda r: surname_key(r["name"], r["pid"])) if key == "name" else   # Person: by surname
                    (lambda r: (r["birth"][-4:] or "9999", surname_key(r["name"], r["pid"]))) if key == "birth" else
                    (lambda r: self._date_sort(self.note_text(r)) + (surname_key(r["name"], r["pid"]),))
                    if key == "note" else
                    (lambda r: self._date_sort(r["states"][key][1] if key in r["states"] else r[key])
                     + (surname_key(r["name"], r["pid"]),)) if key in ("log", "story", "evaluation", "logdate") else
                    (lambda r: (r["states"][key][1] if key in r["states"] else r[key]).lower()))
        rows = sorted(self.up_rows, key=sort_key,
                      reverse=rev)
        self.up_tree.delete(*self.up_tree.get_children())
        shown = 0
        for r in rows:
            st = {s for s, _ in r["states"].values()}
            # the row colour and the Show filter follow the log and story only; a Family Evaluation
            # still waiting to be uploaded shows in its own column and the counts, not in the colour
            cst = {r["states"][k][0] for k in ("log", "story")} - {"none"} or st
            if show == 1 and r.get("notline"):        # Everyone I'm related to
                continue
            if show == 2 and not r.get("notline"):    # Everyone I'm not related to (the XXNot in my line folder)
                continue
            if show in (3, 4) and (r.get("notline") or self._family_side(r["pid"]) != ("mine", "spouse")[show - 3]):
                continue                              # My family / My spouse's family, from View My Relationship
            if show == 5 and "needs" not in cst:
                continue
            if show == self.SHOW_NOT_KNOWN and "check" not in cst:
                continue
            if r.get("archived"):                     # archived people are listed on Show Archive only
                continue
            if pids and r["pid"].upper() not in pids:
                continue
            if words and not all(w in f"{r['name']} {r['family']}".lower() for w in words):
                continue
            tag = self.row_colour(r) or "plain"
            self.up_tag[r["pid"]] = tag
            self.up_tree.insert("", "end", iid=r["pid"], tags=(tag,),
                                values=(last_first(r["name"]), r.get("birth", ""), r["pid"],
                                        r["family"],
                                        r["states"]["log"][1],
                                        r["states"]["story"][1], self.note_text(r), r["states"]["evaluation"][1],
                                        r["logdate"]))
            shown += 1
        archived = sum(1 for r in self.up_rows if r.get("archived"))
        self.up_count.set(self.up_error or f"Showing {shown} of {len(self.up_rows) - archived} people"
                          + (f" ({archived} more on Show Archive)" if archived else "")
                          + ". The totals, archived people included, are on the Statistics tab.")
        self.fill_stats()
        if keep:
            self.select_upload(keep[0])
        self.set_up_buttons()

    def _date_sort(self, text):
        """Sort key for a cell that may hold a date ("✓ 15 Dec 2026", "3 Dec 2026  Not in FH", "2026-11-21"):
        dated cells first, by date; then the others ("✗ Not uploaded", "—") grouped by their text."""
        t = str(text or "")
        m = re.search(r"\d{1,2} [A-Za-z]{3} \d{4}|\d{4}-\d{2}-\d{2}", t)
        d = self._parse_day(m.group(0)) if m else None
        return (0, d.isoformat(), "") if d else (1, "", t.lower())

    def sort_uploads(self, key):
        k, rev = self.up_sort
        self.up_sort = (key, not rev if k == key else False)
        self.fill_uploads()

    def chosen_upload(self):
        sel = self.up_tree.selection()
        return next((r for r in self.up_rows if sel and r["pid"] == sel[0]), None)

    def set_up_buttons(self):
        r = self.chosen_upload() if hasattr(self, "up_tree") else None
        for kind, b in getattr(self, "b_mark", {}).items():
            if kind == "note":   # the Final Note: only for a green row whose note is not yet recorded
                b.state(["!disabled"] if self.final_note_due(r) and not self.busy else ["disabled"])
                continue
            ok = r and r["states"][kind][0] in ("needs", "check") and r["states"][kind][1] != "? Not in tracker"
            b.state(["!disabled"] if ok and not self.busy else ["disabled"])
        if hasattr(self, "b_mark_open"):
            self.b_mark_open.state(["!disabled"] if r else ["disabled"])
        if hasattr(self, "b_mark_fs"):
            self.b_mark_fs.state(["!disabled"] if r else ["disabled"])
        self.set_final_note_button()
        self.set_archive_button()
        if hasattr(self, "b_story_checked"):
            if self.up_show.current() == self.SHOW_NOT_KNOWN:   # Show: Not known (check in FamilySearch)
                if not self.b_story_checked.winfo_ismapped():
                    self.b_story_checked.pack(side="left", padx=(12, 6))
            else:
                self.b_story_checked.pack_forget()
            ok = (r and r["states"]["story"] == ("check", "—") and r.get("storydate"))
            self.b_story_checked.state(["!disabled"] if ok and not self.busy else ["disabled"])

    def mark_story_checked(self):
        """The story's upload was not known; the user has checked FamilySearch and it is in Memories,
        so record it as uploaded on the tracker's Story date (the day the story was made)."""
        r = self.chosen_upload()
        if not r or not r.get("storydate") or self.tracker_open():
            return
        if not messagebox.askyesno(APP, f"You have checked FamilySearch and the story for {r['name']} ({r['pid']}) "
                                        f"is in Memories.\n\nRecord it in the tracker as uploaded on its Story date, "
                                        f"{r['storydate']}?"):
            return
        if mark_upload(self.gen, r["pid"], "story", "uploaded", Writer(self.q), date=r["storydate"]):
            self.status_var.set(f"Tracker updated: story for {r['name']} uploaded {r['storydate']}.")
        else:
            self.status_var.set("The tracker was not updated — see Progress on the Builder tab.")
        self.fill_uploads()
        if r["pid"] in self.up_tree.get_children():
            self.up_tree.selection_set(r["pid"])
            self.up_tree.see(r["pid"])

    def mark_chosen(self, kind, action):
        r = self.chosen_upload()
        if not r or self.tracker_open():
            return
        what = {"log": "log", "story": "story", "note": "Final Note", "evaluation": "Family Evaluation"}[kind]
        where = "added in FamilySearch" if kind == "note" else "uploaded to FamilySearch Memories"
        if not messagebox.askyesno(APP, f"Record in the tracker that the {what} for {r['name']} ({r['pid']}) "
                                        f"was {where} today?"):
            return
        out = Writer(self.q)
        if mark_upload(self.gen, r["pid"], kind, action, out):
            self.status_var.set(f"Tracker updated: {what} for {r['name']} uploaded today.")
        else:
            self.status_var.set("The tracker was not updated — see Progress on the Builder tab.")
        self.fill_uploads()
        if r["pid"] in self.up_tree.get_children():
            self.up_tree.selection_set(r["pid"])
            self.up_tree.see(r["pid"])

    def open_upload_fs(self):
        """Open the chosen Upload Status person's page on FamilySearch."""
        r = self.chosen_upload()
        if r and r.get("pid"):
            self.open_fs(r["pid"])

    @classmethod
    def note_text(cls, r):
        """The Note Upload cell: "✓ (date)" once the Final Note is added (the tracker's "Final Note" column),
        "✗ Not uploaded" for a green row still waiting for it, "—" while the log or story is not yet uploaded."""
        d = str(r.get("final_note") or "").strip()
        if d:
            return "✓ " + d
        return "✗ Not uploaded" if r.get("states") and cls.row_colour(r) == "done" else "—"

    def final_note_due(self, r):
        """True for a green row (log and story both uploaded) whose Final Note is not yet added.
        The tracker's "Final Note" column gets a date once it is (upload_status.py <PID> note uploaded),
        and the note is added only once, so the button then stays hidden."""
        return bool(r) and self.row_colour(r) == "done" and not r.get("final_note")

    def builder_upload_row(self):
        """The tracker row (from Upload Status) of the person chosen on the Builder, or None."""
        pid = self.folder and folder_pid(self.folder)
        return pid and next((x for x in getattr(self, "up_rows", []) if x["pid"].upper() == pid.upper()), None)

    def set_final_note_button(self):
        """The Upload Final Note button at the end of the Builder's Ask Claude row shows only when the
        Builder's person has a green row (log and story both uploaded) and no Final Note date yet."""
        if not hasattr(self, "b_final_note2"):
            return
        self.place_final_note()
        for b in (self.b_final_note, self.b_final_note2):
            b.state(["disabled"] if self.busy else ["!disabled"])

    def place_final_note(self):
        """Put Upload Final Note at the end of the Ask Claude row when the whole row fits on the right side;
        otherwise on its own line just under the row, so it is never cut off. Hidden when not due."""
        if not hasattr(self, "b_final_note2"):
            return
        right = self.ask_row.master
        due = self.final_note_due(self.builder_upload_row())
        inline = wrapped = False
        if due:
            row_w = self.ask_row.winfo_reqwidth()
            if not self.b_final_note.winfo_manager():          # the width the row has with the button in it
                row_w += self.b_final_note.winfo_reqwidth() + 6
            wrapped = right.winfo_width() > 1 and row_w > right.winfo_width()
            inline = not wrapped
        if inline and not self.b_final_note.winfo_manager():
            self.b_final_note.pack(side="left", padx=(0, 6), after=self.b_upstory)
        elif not inline and self.b_final_note.winfo_manager():
            self.b_final_note.pack_forget()
        if wrapped and not self.final_note_row.winfo_manager():
            self.final_note_row.pack(fill="x", pady=(0, 8), after=self.ask_row)
        elif not wrapped and self.final_note_row.winfo_manager():
            self.final_note_row.pack_forget()

    def first_sash(self):
        """When the window first opens, start the people list at the width it needs, so the right side has
        all the rest and the whole Ask Claude row, Upload Final Note included, fits at the default size.
        If it still would not fit, widen the window once (never past the screen)."""
        right = self.ask_row.master
        panes = right.master
        if panes.winfo_width() <= 1:                           # the window is not on screen yet
            self.after(100, self.first_sash)
            return
        left = panes.nametowidget(panes.panes()[0])
        left_w = left.winfo_reqwidth()
        full = self.ask_row.winfo_reqwidth()
        if not self.b_final_note.winfo_manager():
            full += self.b_final_note.winfo_reqwidth() + 6
        need = full + 4 - (panes.winfo_width() - left_w - 8)
        if need > 0 and self.state() == "normal":
            w = min(self.winfo_width() + need, self.winfo_screenwidth() - max(0, self.winfo_rootx()))
            self.geometry(f"{w}x{self.winfo_height()}")
            self.update_idletasks()
        panes.sashpos(0, left_w)
        self.after_idle(self.place_final_note)

    def upload_final_note(self):
        """Ask Claude to add the Final Note (an Alert Note pointing to the log and story Memories)
        to the Builder's person in FamilySearch. Only for a green row whose note is not yet added."""
        r = self.builder_upload_row()
        if not self.final_note_due(r):
            return
        who = self.folder.name
        if not messagebox.askyesno(APP, f"Ask Claude to add the Final Note to {r['name']} ({r['pid']}) in "
                                        "FamilySearch?\n\nIt is an Alert Note pointing readers to the Research "
                                        "Log and Story in their Memories."):
            return
        self.send_request(f"add the final note for {who} to FamilySearch")

    def open_upload_person(self):
        r = self.chosen_upload()
        if not r:
            return
        if not self.show_builder_person(r["pid"]):
            messagebox.showinfo(APP, f"There is no person folder for {r['name']} ({r['pid']}) in Family Research Logs.")
            return
        self.nb.select(0)

    def show_builder_person(self, pid):
        """Choose the person with this PID in the Builder's people list. False if they have no folder."""
        folder = next((p for p in self.people if (folder_pid(p) or "").upper() == pid.upper()), None)
        if not folder:
            return False
        if folder not in self.shown:     # hidden by the Find box
            self.find_var.set("")
        self.pick_person(folder)
        if folder in self.shown:
            i = self.shown.index(folder)
            self.people_lb.selection_clear(0, "end")
            self.people_lb.selection_set(i)
            self.people_lb.see(i)
        return True

    def show_chosen_row(self):
        """Colour the chosen row dark grey; every other row keeps its red, yellow, blue or green."""
        sel = set(self.up_tree.selection())
        for iid in self.up_tree.get_children():
            want = ("chosen",) if iid in sel else (self.up_tag.get(iid, "plain"),)
            if tuple(self.up_tree.item(iid, "tags")) != want:
                self.up_tree.item(iid, tags=want)

    def select_upload(self, pid):
        """Choose the row with this PID on the Upload Status tab, if it is in the list as shown."""
        iid = next((i for i in self.up_tree.get_children() if i.upper() == pid.upper()), None)
        if iid:
            self.up_tree.selection_set(iid)
            self.up_tree.focus(iid)
            self.up_tree.see(iid)
            self.show_chosen_row()
        return bool(iid)

    def tab_changed(self):
        """Keep the same person chosen when switching between the Builder and Upload Status tabs."""
        for page, b in self.tab_buttons.items():
            b.set_on(page == self.nb.select())
        if self.nb.select() == str(self.stats_tab):
            self.fill_uploads()                  # reads the tracker again and fills the stats
        elif self.nb.select() == str(self.arch_tab):
            self.fill_uploads()                  # the archive dates come from the tracker
            self.archive_page.fill()
        elif self.nb.select() == str(self.up_tab):
            self.fill_uploads()
            pid = self.folder and folder_pid(self.folder)
            if pid and not self.select_upload(pid) and any(r["pid"].upper() == pid.upper() for r in self.up_rows):
                self.up_show.current(0)          # hidden by Show or Find: show everyone, then choose them
                self.up_find.set("")             # (this refills the list)
                self.fill_uploads()
                self.select_upload(pid)
        else:                                    # the Builder
            r = self.chosen_upload() if hasattr(self, "up_tree") else None
            current = (folder_pid(self.folder) or "").upper() if self.folder else ""
            if r and r["pid"].upper() != current:
                self.show_builder_person(r["pid"])
        self.set_archive_button()

    # ----- folder and people -----

    def choose_gen(self):
        p = filedialog.askdirectory(title="Choose your Genealogy folder (the one with Family Research Logs in it)",
                                    initialdir=str(self.gen or Path.home()))
        if not p:
            return
        if not is_genealogy(p):
            messagebox.showerror(APP, "That folder has no \"Family Research Logs\" folder inside it.\n\n"
                                      "Choose the Genealogy folder itself.")
            return
        self.set_gen(Path(p))

    def set_gen(self, p):
        self.gen = Path(p)
        save_settings(genealogy=str(self.gen))
        self.gen_var.set(str(self.gen))
        self.fs_read_var.set(fs_read(self.gen))
        if not (self.gen / TRACKER).is_file():
            self.say(f"Note: {TRACKER} is not in this folder, so the tracker will not be updated.\n")
        self.refresh()

    def refresh(self):
        if not self.gen:
            return
        self.people = find_people(self.gen)
        self.archived = find_archived(self.gen)
        self.fill_people()
        self.fill_uploads()
        if self.folder and self.folder.is_dir():
            self.pick_person(self.folder)
        elif self.folder:
            self.clear_person()                  # archived, deleted or moved since it was chosen
        if self.archive_page:
            self.archive_page.fill()
        self.warn_duplicates()
        self.show_waiting_person()

    def stop_waiting(self):
        """The user chose someone themself: stop waiting to show the person sent to Claude."""
        self.waiting_pid = None

    def show_waiting_person(self):
        """Once the folder of the person sent with Research in Claude exists, choose them in the Builder
        and, if their tracker row is there, on Upload Status. Claude makes the folder when it saves the
        research data; the log follows a few minutes later and shows when the window is next in front."""
        pid = self.waiting_pid
        if not pid or not self.show_builder_person(pid):
            return
        self.waiting_pid = None
        if hasattr(self, "up_tree") and not self.select_upload(pid) \
                and any(r["pid"].upper() == pid.upper() for r in self.up_rows):
            self.up_show.current(0)              # hidden by Show or Find: show everyone, then choose them
            self.up_find.set("")
            self.fill_uploads()
            self.select_upload(pid)
        self.status_var.set(f"Showing {self.folder.name}, sent to Claude for research.")

    def research_in_claude(self):
        text = " ".join(self.research_var.get().split())
        if not text and self.folder:
            text = self.folder.name          # "<Full Name> <PID>"
        if not text:
            messagebox.showinfo(APP, "Type the person's name and FamilySearch PID, for example\n"
                                     "John Smith ABCD-123\n\nor choose a person in the list first.")
            return
        pids, _ = search_terms(text)
        if not pids:
            messagebox.showinfo(APP, "Add the person's FamilySearch PID after the name, for example\n"
                                     "John Smith ABCD-123\n\nThe PID is on the person's page in FamilySearch.")
            self.research_entry.focus_set()
            return
        back = [pid for pid in pids if self.is_archived(pid) and not self.person_folder(pid, archived=False)]
        if back:
            folder = self.person_folder(back[0])
            if not messagebox.askyesno(APP, f"{folder.name} is in the archive.\n\nRestore them to Family Research "
                                            "Logs first? (Otherwise Claude would make a second folder.)"):
                self.status_var.set("Research cancelled. Nothing was sent to Claude.")
                return
            if not self.restore_person(back[0], ask=False):
                return
        if "://" in text or "www." in text:   # a pasted FamilySearch link: keep the name, use the PID
            text = " ".join([w for w in text.split() if "://" not in w and "www." not in w] + sorted(pids))
        # the countries and sites are chosen here, so Claude doesn't have to ask
        name = " ".join(w for w in text.split() if w.upper() not in pids) or text
        screen = ResearchChoices(self, name, self.last_choices(pids))
        self.wait_window(screen)
        if screen.result is None:              # Cancel: nothing is sent, and the name stays in the box
            self.status_var.set("Research cancelled. Nothing was sent to Claude.")
            return
        self.send_request(research_request(text, screen.result) + self.fs_note())
        self.research_var.set("")
        # choose this person when Claude has made their folder (see show_waiting_person)
        self.waiting_pid = sorted(pids)[0] if len(pids) == 1 else None
        self.show_waiting_person()

    def last_choices(self, pids):
        """The countries and sites chosen at the person's last research, from their newest data file."""
        for folder in self.people:
            if folder_pid(folder) in pids:
                found = sorted(visible((folder / "json_data").glob("data_*.json")),
                               key=lambda p: p.stat().st_mtime, reverse=True)
                for f in found:
                    try:
                        d = json.loads(f.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    if "countries_selected" in d or "sites_selected" in d:
                        return {"countries": list(d.get("countries_selected") or []),
                                "sites": list(d.get("sites_selected") or []), "file": f.name}
                return None
        return None

    def ask_claude(self, what):
        """Send a request about the person chosen in the list: rerun, write the story, evaluate the family,
        make a same-name study, or upload the log or story to FamilySearch Memories."""
        if not self.folder:
            return
        if what == "evaluate" and not messagebox.askyesno(
                APP, "Evaluations are run on the head of the family: the husband, or the mother when no "
                     "father is listed with her children. A child is evaluated only as the head of their "
                     f"own family.\n\nClaude will check this first. Continue with {self.folder.name}?"):
            return
        if what == "study" and not messagebox.askyesno(
                APP, "A Same-Name Study is for a person whose FamilySearch record mixes in other people of "
                     "the same name: overlapping marriages, two different fathers named, or two households "
                     "in the same census. Claude compares them side by side and says which records and "
                     f"profiles belong to whom.\n\nContinue with {self.folder.name}?"):
            return
        who = self.folder.name                 # "<Full Name> <PID>"
        request = {"rerun": f"rerun {who}",
                   "story": f"write the story for {who}",
                   "evaluate": f"evaluate this family: {who} as head of the family, with their spouse and children",
                   "study": f"make a same-name study for {who}",
                   "upload": f"upload the log for {who} to FamilySearch Memories",
                   "upload_story": f"upload the story for {who} to FamilySearch Memories"}[what]
        if what in ("rerun", "evaluate", "study"):   # these read FamilySearch sources; uploads don't
            request += self.fs_note()
        self.send_request(request)

    def send_request(self, request):
        """Send a request to a new chat in Claude, or copy it for pasting if the app can't send it.
        On Windows, open a new Claude session with the request typed in and press Enter. The first time on a
        computer (or when the drive letter changes) the link names the Genealogy folder, and Claude asks to
        confirm it. After that Claude keeps the folder, so the link leaves it out and nothing is asked."""
        if os.name == "nt" and self.gen:
            request = with_folder(self.gen, request)
        self.clipboard_clear()
        self.clipboard_append(request)
        self.update()                         # keep the copy on the clipboard
        paste = "Cmd+V" if sys.platform == "darwin" else "Ctrl+V"
        if sys.platform == "darwin" and mac_can_type() is False:
            mac_can_type(ask=True)                # macOS shows its own permission message
            open_mac_settings("Accessibility")
            messagebox.showinfo(APP, f"Copied:  {request}\n\n"
                                     "To send requests to Claude for you, this app needs your permission "
                                     "(you only do this once).\n\n"
                                     "System Settings is opening at Privacy & Security > Accessibility. "
                                     "Turn on FH Research Builder (if it isn't listed, click + and add it from "
                                     "the ! Application Builder folder). Then quit this app, open it again "
                                     "and click Research in Claude.\n\n"
                                     f"Or, for now, open Claude, start a new chat, paste ({paste}) and press Return.")
            return
        if os.name == "nt" and self.gen:
            if load_settings().get("claude_folder") == str(self.gen):
                self.status_var.set("Sending to Claude… (don't click or type for a few seconds)")
                self.update()
                sent, problem = win_send(*claude_link(None, request))
            else:
                link, typed_in = claude_link(link_folder(self.gen), request)
                try:
                    os.startfile(link)
                except OSError as e:
                    sent, problem = False, str(e)
                else:
                    save_settings(claude_folder=str(self.gen))
                    todo = ("confirm the Genealogy folder, " + ("" if typed_in else f"paste the request ({paste}), ")
                            + "then press Enter")
                    self.status_var.set(f"In Claude, {todo}. You only do this once on this computer.")
                    self.say(f"Opened in Claude: {request}\nIn Claude, {todo}: the request is not sent until you do. "
                             "You only do this once on this computer; after that requests are sent for you.\n"
                             "Claude in Chrome must be connected. Claude saves the data file and builds the files; "
                             "the list updates when you come back to this window.\n")
                    return
        else:
            self.status_var.set("Sending to Claude…")
            self.update()
            sent, problem = send_to_claude()
        if sent:
            self.status_var.set(f"Sent to Claude:  {request}")
            self.say(f"Sent to Claude: {request}\nClaude in Chrome must be connected. Claude saves the data "
                     "file and builds the files; the list updates when you come back to this window.\n")
            return
        self.status_var.set("Ready.")
        if problem:
            self.say(f"Couldn't send to Claude directly: {problem}\n")
        if problem in ("Accessibility", "Automation"):
            open_mac_settings(problem)
            extra = (f"\n\nmacOS blocked it. System Settings is opening at Privacy & Security > {problem}. "
                     + ("Turn on FH Research Builder." if problem == "Accessibility" else
                        "Under FH Research Builder, tick System Events.")
                     + " Then quit this app, open it again and try once more.")
        else:
            extra = f"\n\n(Reason: {problem})" if problem else ""
        if os.name == "nt" and problem.startswith("Claude lost the front"):
            messagebox.showinfo(APP, "The request is in Claude but was not sent, because another window came to "
                                     f"the front.\n\nIn Claude, press Enter. If the box is empty, paste ({paste}) first.")
            return
        opened = open_claude()
        messagebox.showinfo(APP, f"Couldn't send it to Claude directly, so it's copied:  {request}\n\n"
                                 + ("Claude is opening. " if opened else
                                    "Open Claude (the app, or claude.ai in Chrome). ")
                                 + (f"Start a new Code session, choose the folder {self.gen}, " if os.name == "nt"
                                    else "Start a new chat, ")
                                 + f"paste ({paste}) and press Return.\n"
                                 "Claude in Chrome must be connected for the research.\n\n"
                                 "When Claude has finished, come back here: the list updates by itself."
                                 + extra)

    def check_new_people(self, event=None):
        # when the window comes back to the front, show any person Claude has added meanwhile
        if (event is not None and event.widget is not self) or not self.gen or self.busy:
            return
        if self.nb.select() in (str(self.up_tab), str(self.stats_tab)):
            self.fill_uploads()                    # show upload dates Claude added to the tracker meanwhile
        if ([p.name for p in find_people(self.gen)] != [p.name for p in self.people]
                or [p.name for p in find_archived(self.gen)] != [p.name for p in self.archived]):
            self.refresh()                         # also chooses the person sent to Claude, once they're in
        elif self.folder and self.folder.is_dir():
            chosen = self.data_cb.get()
            self.pick_person(self.folder)          # show files Claude made for this person meanwhile
            if chosen in self.data_cb["values"] and chosen != self.data_cb.get():
                self.data_cb.set(chosen)           # keep the data file that was chosen
                self.show_info()

    def clear_find(self):
        self.find_var.set("")
        self.find_entry.focus_set()

    def clear_up_find(self):
        """Empty the Upload Status Find box (Clear button or Escape); the list shows everyone again."""
        self.up_find.set("")                     # this refills the list, keeping the chosen person
        self.up_find_entry.focus_set()

    def fill_people(self):
        pids, words = search_terms(self.find_var.get())
        if pids:   # a PID anywhere in the pasted text (a FamilySearch line or link) finds that person
            self.shown = [p for p in self.people if (folder_pid(p) or "").upper() in pids]
        else:
            self.shown = [p for p in self.people
                          if all(w in f"{p.parent.name} {p.name}".lower() for w in words)]
        # by surname, then given names, shown "Surname, Given  PID"
        self.shown.sort(key=lambda p: surname_key(person_name(p), folder_pid(p) or ""))
        self.people_lb.delete(0, "end")
        for p in self.shown:
            self.people_lb.insert("end", f"{last_first(person_name(p))}  {folder_pid(p) or ''}    ·  {p.parent.name}")
        if not self.shown and self.people:
            self.people_lb.insert("end", "No one matches. Click Clear to see everyone.")
            self.people_lb.itemconfig(0, foreground="gray")
        self.count_var.set(f"{len(self.shown)} of {len(self.people)} people")

    def pick_person(self, folder=None):
        if folder is None:
            sel = self.people_lb.curselection()
            if not sel:
                return
            if sel[0] >= len(self.shown):   # the "No one matches" line
                self.people_lb.selection_clear(0, "end")
                return
            folder = self.shown[sel[0]]
            self.stop_waiting()             # chosen by a click in the list
        self.folder = folder
        jd = folder / "json_data"
        found = sorted(visible(jd.glob("data_*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
        # use only data files for this person: their PID must match the folder's PID
        pid = folder_pid(folder)
        self.data_files = [p for p in found if not pid or data_pid(p) == pid]
        self.skipped = [p for p in found if p not in self.data_files]
        self.eval_files = sorted(visible(jd.glob("evaldata_*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
        self.study_files = sorted(visible(jd.glob("studydata_*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
        self.data_cb["values"] = [p.name for p in self.data_files] or ["(no data_ file)"]
        self.data_cb.current(0)
        if len(self.data_files) > 1:
            self.data_row.pack(fill="x", before=self.ask_row)
        else:
            self.data_row.pack_forget()
        self.name_var.set(folder.name)
        self.show_info()
        self.fill_files()

    def people_menu(self, e):
        """Right-click on a person in the list: Open Folder, Open in FS or Delete."""
        i = self.people_lb.nearest(e.y)
        box = self.people_lb.bbox(i) if i >= 0 else None
        if not box or not box[1] <= e.y < box[1] + box[3] or i >= len(self.shown):   # not on a person
            return "break"
        self.people_lb.selection_clear(0, "end")
        self.people_lb.selection_set(i)
        self.pick_person()
        folder = self.folder
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Open Folder", command=lambda: open_path(folder))
        m.add_command(label="Open in FS", command=self.open_in_fs)
        m.add_separator()
        why = self.delete_person_problem(folder)
        m.add_command(label="Delete Person…", state="disabled" if why else "normal",
                      command=lambda: self.delete_person(folder))
        if why:
            m.add_command(label="Can't delete: " + why, state="disabled")
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
        return "break"

    def delete_person_problem(self, folder):
        """Why this person can't be deleted (None if they can). Only people in "XXNot in my line" can be."""
        if folder.parent.name != self.NOT_LINE:
            return f'only people in "{self.NOT_LINE}" can be deleted.'
        if self.busy:
            return "wait for the job that is running."
        why = archive_problem(self.gen)
        if why:                       # deleted only on the USB copy, they would come back from the main one
            return "main computer only. " + why
        pid = (folder_pid(folder) or "").upper()
        if not pid:
            return "the folder name has no PID."
        if any(p != folder and (folder_pid(p) or "").upper() == pid for p in self.people + self.archived):
            return "this PID has a second folder. Open both and keep one first."
        return None

    def delete_person(self, folder):
        """Delete a person who is not in the user's line, after asking: their whole folder goes to the Trash
        and their row is taken out of the tracker. Nothing in FamilySearch is changed."""
        why = self.delete_person_problem(folder)
        if why:
            messagebox.showinfo(APP, f"{folder.name} can't be deleted: {why}")
            return False
        if not folder.is_dir():
            self.refresh()
            return False
        if self.tracker_open():
            return False
        locks = [p.name for p in folder.rglob("~$*")]
        if locks:
            messagebox.showwarning(APP, f"A file in {folder.name} is open in Word or Excel ({locks[0]}). "
                                        "Close it, then try again.")
            return False
        pid = folder_pid(folder)
        r = next((x for x in self.load_uploads() if x["pid"].upper() == pid.upper()), None)
        up = [k for k in ("log", "story", "evaluation") if r and r["states"][k][0] == "done"]
        note = (f"\n\nAlready uploaded to FamilySearch: {', '.join(up).replace('evaluation', 'Family Evaluation')}. "
                "That stays there; delete it in FamilySearch yourself if you want it gone.") if up else ""
        if not messagebox.askyesno(APP, f"Delete {folder.name}?\n\nTheir folder, with every log, story and data "
                                        f"file in it, goes to the {TRASH}, and their row is taken out of the "
                                        f"tracker.\n\nNothing in FamilySearch is changed.{note}",
                                   icon="warning", default="no"):
            return False
        # the tracker first: if the folder then can't be moved, the person is still in the list and Delete
        # can be run again (a missing row is no problem)
        if (self.gen / TRACKER).is_file() and not mark_upload(self.gen, pid, "row", "delete", Writer(self.q)):
            messagebox.showerror(APP, f"{folder.name} was not deleted: the tracker could not be changed. "
                                      "See Progress on the Builder tab.")
            return False
        try:
            move_to_trash(folder)
        except (Stop, OSError) as e:
            self.refresh()
            messagebox.showerror(APP, f"The tracker row was removed, but the folder is still there. "
                                      f"Run Delete Person again.\n\n{e}")
            return False
        self.say(f"\nDeleted {folder.name}: folder moved to the {TRASH}\n")
        self.refresh()
        self.status_var.set(f"Deleted {folder.name} (folder in the {TRASH}, tracker row removed).")
        return True

    def data_path(self):
        i = self.data_cb.current()
        return self.data_files[i] if self.data_files and i >= 0 else None

    def show_info(self):
        bits = []
        dp = self.data_path()
        if dp:
            try:
                D = json.loads(dp.read_text(encoding="utf-8"))
                bits.append(f"Born {D.get('birth', '?')}  ·  Died {D.get('death', '?')}")
                bits.append("story written" if (D.get("story") or {}).get("file") else "no story yet")
                if D.get("research_date"):
                    bits.append(f"researched {D['research_date']}")
                # the research's Same-Name Check: signs that another person of the same name is mixed in
                if (D.get("same_name_check") or {}).get("signs"):
                    bits.append("same-name study done" if old_files(self.folder, "Same-Name Study_")
                                else "⚠ same-name signs found: consider a Same-Name Study")
            except Exception as e:
                bits.append(f"Could not read {dp.name}: {e}")
        if self.eval_files:
            bits.append(f"family evaluation data: {self.eval_files[0].name}")
        if self.study_files:
            bits.append(f"same-name study data: {self.study_files[0].name}")
        for p in getattr(self, "skipped", []):
            bits.append(f"ignored {p.name}: it is for another person (PID {data_pid(p) or 'unknown'})")
        self.info_var.set("   ·   ".join(bits))
        self.set_buttons()

    def fill_files(self):
        self.files_lb.delete(0, "end")
        if self.folder:
            for p in visible(self.folder.iterdir()):
                if p.is_file():
                    self.files_lb.insert("end", p.name)

    def open_file(self):
        sel = self.files_lb.curselection()
        if sel and self.folder:
            open_path(self.folder / self.files_lb.get(sel[0]))

    def files_menu(self, e):
        """Right-click on a file in the list: Open or Delete."""
        i = self.files_lb.nearest(e.y)
        box = self.files_lb.bbox(i) if i >= 0 else None
        if not self.folder or not box or not box[1] <= e.y < box[1] + box[3]:   # not on a file
            return "break"
        self.files_lb.selection_clear(0, "end")
        self.files_lb.selection_set(i)
        path = self.folder / self.files_lb.get(i)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Open", command=lambda: open_path(path))
        m.add_separator()
        why = "Wait for the job that is running." if self.busy else self.delete_problem(path)
        m.add_command(label="Delete…", state="disabled" if why else "normal",
                      command=lambda: self.delete_file(path))
        if why:
            m.add_command(label="Can't delete: " + why, state="disabled")
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
        return "break"

    def delete_problem(self, path):
        """Why this file can't be deleted (None if it can). Only work still in progress can be deleted: no
        story written for the person, and the file itself not uploaded to FamilySearch Memories. The tracker
        is read again each time, because Claude may have changed it since the last Refresh."""
        folder, pid = path.parent, (folder_pid(path.parent) or "").upper()
        if old_files(folder, "Story_"):
            return "a story has been written for this person."
        for f in visible((folder / "json_data").glob("data_*.json")):
            try:
                if (json.loads(f.read_text(encoding="utf-8")).get("story") or {}).get("file"):
                    return "a story has been written for this person."
            except Exception:
                return f"{f.name} can't be read, so it isn't known whether a story was written."
        rows = self.load_uploads()
        if self.up_error:
            return "the tracker can't be read, so it isn't known what is uploaded."
        r = next((x for x in rows if x["pid"].upper() == pid), None)
        known = bool(r) and r["states"]["log"][1] != "? Not in tracker"
        if known and r["states"]["story"][0] != "none":
            return "a story has been written for this person."
        kind = {"Log_": "log", "Family Evaluation_": "evaluation"}.get(
            next((x for x in ("Log_", "Family Evaluation_") if path.name.startswith(x)), None))
        if not kind:
            return None               # a Same-Name Study is never uploaded
        state = r["states"][kind][0] if known else "check"
        what = "log" if kind == "log" else "Family Evaluation"
        if state == "done":
            return f"this {what} is uploaded to FamilySearch."
        if state != "needs":
            return f"the tracker doesn't say whether this {what} is uploaded."
        return None

    def delete_file(self, path):
        """Take a file out of the person's folder, after asking. It goes to their Superseded folder, so a
        mistake can be undone. The tracker and FamilySearch are not changed."""
        if self.busy:
            return
        if not path.is_file():
            self.fill_files()
            return
        why = self.delete_problem(path)
        if why:
            messagebox.showinfo(APP, f"{path.name} can't be deleted: {why}")
            return
        note = ""
        if path.name.startswith("Log_"):
            note = ("\n\nThe tracker and Upload Status will still list this log. To replace it with an updated "
                    "one, use Rerun Research instead; there is no need to delete it first.")
        if not messagebox.askyesno(APP, f"Delete this file from {path.parent.name}?\n\n{path.name}\n\n"
                                        "It is moved to this person's Superseded folder, in case you need it back. "
                                        f"Nothing in FamilySearch is changed.{note}",
                                   icon="warning", default="no"):
            return
        try:
            supersede(path.parent, [path], self.say)
        except OSError as e:
            messagebox.showerror(APP, f"{path.name} was not deleted. If it is open, close it and try again.\n\n{e}")
            return
        finally:
            self.fill_files()
        self.show_info()          # the buttons and the same-name line depend on which files are there
        self.fill_uploads()
        self.status_var.set(f"Deleted {path.name} (moved to Superseded).")

    def open_in_fs(self):
        """Open the chosen person's page on FamilySearch."""
        pid = self.folder and folder_pid(self.folder)
        if pid:
            self.open_fs(pid)

    def open_fs(self, pid):
        """Open a person's FamilySearch page, in Google Chrome only."""
        url = fs_person_url(pid)
        if open_in_chrome(url):
            self.status_var.set(f"Opened {pid} in Chrome.")
        else:
            messagebox.showwarning(APP, "Google Chrome could not be found or opened, so the FamilySearch page was "
                                        f"not opened.\n\nInstall or open Chrome, then try again. The page is:\n{url}")

    def set_buttons(self):
        dp = self.data_path() if self.folder else None
        has_story = False
        D = None
        if dp:
            try:
                D = json.loads(dp.read_text(encoding="utf-8"))
                has_story = bool((D.get("story") or {}).get("file"))
            except Exception:
                pass
        self.show_ask_buttons(D)
        states = {self.b_log: dp, self.b_story: has_story, self.b_eval: self.folder and self.eval_files,
                  self.b_study_rb: self.folder and self.study_files, self.b_study: dp,
                  self.b_track: dp, self.b_open: self.folder, self.b_fs: self.folder and folder_pid(self.folder),
                  self.b_rerun: dp, self.b_write: dp, self.b_family: self.folder and folder_pid(self.folder),
                  self.b_upload: self.folder and folder_pid(self.folder) and old_files(self.folder, "Log_", (".pdf",)),
                  self.b_upstory: self.folder and folder_pid(self.folder) and old_files(self.folder, "Story_", (".pdf",))}
        for b, ok in states.items():
            b.state(["!disabled"] if ok and not self.busy else ["disabled"])
        self.set_final_note_button()
        self.set_archive_button()

    def show_ask_buttons(self, D):
        """Show Evaluate Family and Same-Name Study only when they apply to the chosen person, so the Ask
        Claude row is not cluttered. Evaluate Family: the person's data file lists children (only the head
        of a family is evaluated), or an evaluation already exists to re-run. Same-Name Study: the research's
        Same-Name Check found signs, or a study already exists. With no person chosen, or a data file that
        can't be read, both stay shown (greyed out by set_buttons when not usable)."""
        if not self.folder or D is None:
            family = study = True
        else:
            family = has_children(D) or bool(self.eval_files) or bool(old_files(self.folder, "Family Evaluation_"))
            study = has_same_name_signs(D) or bool(self.study_files) or bool(old_files(self.folder, "Same-Name Study_"))
        # Evaluate Family sits just after Write Story; Same-Name Study just before Upload Log
        if family and not self.b_family.winfo_manager():
            self.b_family.pack(side="left", padx=(0, 6), after=self.b_write)
        elif not family and self.b_family.winfo_manager():
            self.b_family.pack_forget()
        if study and not self.b_study.winfo_manager():
            self.b_study.pack(side="left", padx=(0, 6), before=self.b_upload)
        elif not study and self.b_study.winfo_manager():
            self.b_study.pack_forget()

    # ----- the archive -----

    def person_folder(self, pid, archived=True):
        """The person's folder in Family Research Logs, else (with archived) in the archive, or None."""
        pid = str(pid or "").upper()
        places = self.people + (self.archived if archived else [])
        return next((p for p in places if (folder_pid(p) or "").upper() == pid), None)

    def is_archived(self, pid):
        pid = str(pid or "").upper()
        return any((folder_pid(p) or "").upper() == pid for p in self.archived)

    def clear_person(self):
        """No one chosen in the Builder (the chosen person was archived or deleted)."""
        self.folder, self.data_files, self.eval_files, self.study_files, self.skipped = None, [], [], [], []
        self.people_lb.selection_clear(0, "end")
        self.name_var.set("")
        self.info_var.set("")
        self.data_cb["values"] = []
        self.data_cb.set("")
        self.data_row.pack_forget()
        self.files_lb.delete(0, "end")
        self.set_buttons()

    def warn_duplicates(self):
        """Warn once about anyone with a folder both in Family Research Logs and in the archive: usually
        an old copy that came back from the USB drive."""
        live = {(folder_pid(p) or "").upper(): p for p in self.people}
        dups = [(live[k], p) for p in self.archived if (k := (folder_pid(p) or "").upper()) in live]
        new = {str(a) for a, _ in dups} - self._dup_warned
        if not new:
            return
        self._dup_warned |= new
        lines = "\n".join(f"  {a.name}" for a, _ in dups)
        messagebox.showwarning(APP, "These people have a folder in Family Research Logs and another in the "
                                    f"archive:\n\n{lines}\n\nThis usually means an old copy came back from the "
                                    "USB drive. Open both folders (Show Archive opens the archived one), "
                                    "keep the newer one and delete or move the other.")

    def archive_due(self, r):
        """True when the chosen person's work is finished: log and story both uploaded (a green row),
        the Final Note added in FamilySearch, and their folder still in Family Research Logs.
        A person in "XXNot in my line" can be archived at any time: none of the three is needed.
        A person with no tracker row is never archived, as there is no row to hold the Archived date."""
        if not r or self.person_folder(r["pid"], archived=False) is None:
            return False
        if any(st[1] == "? Not in tracker" for st in r.get("states", {}).values()):
            return False
        if r.get("notline"):
            return True
        return self.row_colour(r) == "done" and bool(r.get("final_note"))

    def change_fs_read(self):
        """The Builder's FamilySearch reading choice: save it in _tools/fs_settings.json."""
        mode = self.fs_read_var.get()
        if not self.gen:
            return
        if set_fs_read(self.gen, mode):
            self.status_var.set(f"FamilySearch reading: {FS_READ_NAMES[mode]}. Claude uses this from the next request.")
        else:
            messagebox.showerror(APP, f"Couldn't save the choice in _tools/{FS_SETTINGS} (is the drive read-only?).")
            self.fs_read_var.set(fs_read(self.gen))

    def fs_note(self):
        """The words added to a request that reads FamilySearch, so Claude knows which way to read it."""
        mode = fs_read(self.gen) if self.gen else "click"
        return f" (FamilySearch reading: {FS_READ_NAMES[mode]})"

    def toggle_rebuild(self, save=True):
        """Show or hide the Rebuild buttons (the "Show rebuild tools" tick box on the Builder)."""
        if self.show_rebuild.get():
            self.rebuild_box.pack(fill="x", pady=(0, 6), after=self.btns)
        else:
            self.rebuild_box.pack_forget()
        if save:
            save_settings(show_rebuild=self.show_rebuild.get())

    def current_pid(self):
        """The person chosen on the open tab: the Upload Status row, or the Builder's person. None elsewhere."""
        tab = self.nb.select()
        if tab == str(self.up_tab):
            r = self.chosen_upload()
            return r and r["pid"]
        if tab == str(self.nb.tabs()[0]):
            return self.folder and folder_pid(self.folder)
        return None

    def set_archive_button(self):
        """The Archive button at the top right shows only when a person is chosen and their log and story
        are both uploaded and their Final Note is added, or when the person is in "XXNot in my line". Never for a person with no tracker row.
        On a USB drive (or wherever archive_problem objects) the archive is never used: the Archive button
        is hidden and the Show Archive tab is greyed out."""
        if not hasattr(self, "b_archive"):
            return
        no_archive = bool(self.gen and archive_problem(self.gen))
        if hasattr(self, "arch_tab") and str(self.arch_tab) in getattr(self, "tab_buttons", {}):
            if no_archive and self.nb.select() == str(self.arch_tab):
                self.nb.select(0)                # back to the Builder (this runs tab_changed again)
            self.tab_buttons[str(self.arch_tab)].state(["disabled"] if no_archive else ["!disabled"])
        pid = self.current_pid()
        r = pid and next((x for x in self.up_rows if x["pid"].upper() == pid.upper()), None)
        if not no_archive and self.archive_due(r):
            if not self.b_archive.winfo_manager():
                self.b_archive.pack(side="right")
            self.b_archive.state(["disabled"] if self.busy else ["!disabled"])
        else:
            self.b_archive.pack_forget()

    def archive_current(self):
        pid = self.current_pid()
        if pid:
            self.archive_person(pid)

    def _can_move(self):
        if self.busy or not self.gen:
            return False
        problem = archive_problem(self.gen)
        if problem:
            messagebox.showinfo(APP, f"{problem}\n\nPeople can be archived and restored only on the computer "
                                     "with the main Genealogy folder, so the archive stays off the USB drive.")
            return False
        return not self.tracker_open()

    def archive_person(self, pid):
        """Move the person's folder to the archive beside the Genealogy folder and record the date."""
        folder = self.person_folder(pid, archived=False)
        if not folder or not self._can_move():
            return False
        r = next((x for x in self.up_rows if x["pid"].upper() == pid.upper()), None)
        if not self.archive_due(r):            # log, story and Final Note done (or Not in my line)
            return False
        dest_root = archive_logs(self.gen)
        if not messagebox.askyesno(APP, f"Move {folder.name} to the archive?\n\n{dest_root / folder.parent.name}"
                                        f"\n\nIt leaves the Genealogy folder, so it is no longer copied to the USB "
                                        f"drive. Restore brings it back."):
            return False
        try:
            dest = move_person(folder, dest_root)
        except (Stop, OSError) as e:
            messagebox.showerror(APP, f"{folder.name} was not archived.\n\n{e}")
            return False
        self.say(f"\nArchived {folder.name} → {dest}\n")
        mark_upload(self.gen, folder_pid(folder), "archived", "yes", Writer(self.q))
        self.refresh()
        self.select_upload(pid)
        self.status_var.set(f"Archived {folder.name}.")
        return True

    def restore_person(self, pid, ask=True):
        """Move the person's folder back from the archive to Family Research Logs."""
        folder = next((p for p in self.archived if (folder_pid(p) or "").upper() == str(pid).upper()), None)
        if not folder or not self._can_move():
            return False
        dest_root = self.gen / "Family Research Logs"
        if ask and not messagebox.askyesno(APP, f"Restore {folder.name} to Family Research Logs?\n\n"
                                                f"{dest_root / folder.parent.name}"):
            return False
        try:
            dest = move_person(folder, dest_root)
        except (Stop, OSError) as e:
            messagebox.showerror(APP, f"{folder.name} was not restored.\n\n{e}")
            return False
        self.say(f"\nRestored {folder.name} → {dest}\n")
        mark_upload(self.gen, folder_pid(folder), "archived", "no", Writer(self.q))
        self.refresh()
        self.show_builder_person(pid)
        self.select_upload(pid)
        self.status_var.set(f"Restored {folder.name} to Family Research Logs.")
        return True

    # ----- the Tools menu -----

    def main_copy_problem(self):
        """Why the Tools can't run here (None if they can): only on the main computer, not on the USB drive."""
        if not self.gen:
            return "No Genealogy folder is chosen."
        return archive_problem(self.gen)

    def show_tools_menu(self):
        why = self.main_copy_problem()
        m = tk.Menu(self, tearoff=0)
        state = "disabled" if why or self.busy else "normal"
        m.add_command(label="Cleanup Dry Run", state=state, command=lambda: self.run_cleanup(False))
        m.add_command(label="Cleanup Final", state=state, command=lambda: self.run_cleanup(True))
        if why or self.busy:
            m.add_separator()
            m.add_command(label=("Main computer only: " + why) if why else "Wait for the job that is running.",
                          state="disabled")
        b = self.b_tools
        try:
            m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height() + 2)
        finally:
            m.grab_release()

    def cleanup_count(self, tools):
        """Run the cleanup as a dry run, quietly: (older copies it would delete, their size), or None."""
        import io
        buf = io.StringIO()
        if not run_script(tools, "cleanup_superseded.py", "--root", self.gen, out=buf):
            return None
        m = re.search(r"Total: (\d+) older copies, (.+?)\.\s*$", buf.getvalue(), re.M)
        return (int(m.group(1)), m.group(2)) if m else (0, "")

    def run_cleanup(self, apply):
        why = self.main_copy_problem()
        if why:
            messagebox.showwarning(APP, "The cleanup runs only on the main computer, not on the USB drive."
                                        f"\n\n{why}")
            return
        if self.busy:
            return
        tools = tools_dir(self.gen)
        if not (tools / "cleanup_superseded.py").is_file():
            messagebox.showerror(APP, f"cleanup_superseded.py is missing from {tools}.")
            return
        if apply:
            count = self.cleanup_count(tools)
            if count is None:
                messagebox.showerror(APP, "The cleanup could not check the Superseded folders. "
                                          "Run Cleanup Dry Run to see why.")
                return
            n, size = count
            if not n:
                messagebox.showinfo(APP, "Nothing to delete: the Superseded folders already hold only the "
                                         "latest copy of each file and the tracker history.")
                return
            if not messagebox.askyesno(APP, f"Delete {n} older copies ({size}) from the Superseded folders?\n\n"
                                            "They are deleted outright, not moved to the Trash, so this can't be "
                                            "undone. The latest copy of each file is kept, and the tracker keeps "
                                            "every backup from today and yesterday plus one a day for 14 days.\n\n"
                                            "Run Cleanup Dry Run first to see the list.", icon="warning"):
                return
        CleanupWindow(self, tools, apply)

    # ----- running jobs -----

    def say(self, text):
        self.log_txt.config(state="normal")
        self.log_txt.insert("end", text)
        self.log_txt.see("end")
        self.log_txt.config(state="disabled")

    def tracker_open(self):
        locks = [p for p in self.gen.glob("~$*") if "Tracker" in p.name]
        if locks:
            messagebox.showwarning(APP, f"{TRACKER} seems to be open in Excel.\n\nClose it, then try again.")
            return True
        return False

    def start(self, label, job, *args):
        if self.busy:
            return
        self.busy = True
        self.set_buttons()
        self.status_var.set(label + "…")
        self.say(f"\n——— {label}: {self.folder.name} ———\n")
        out = Writer(self.q)

        def work():
            try:
                job(self.gen, self.folder, *args, out)
                self.q.put(("done", "Finished."))
            except Stop as e:
                self.q.put(("log", f"\n✗ {e}\n"))
                self.q.put(("done", "Stopped — see Progress."))
            except Exception:
                self.q.put(("log", traceback.format_exc()))
                self.q.put(("done", "Something went wrong — see Progress."))

        threading.Thread(target=work, daemon=True).start()

    def _pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.say(val)
                else:
                    self.busy = False
                    self.status_var.set(val)
                    self.fill_files()
                    self.set_buttons()
                    self.fill_uploads()
        except queue.Empty:
            pass
        self.after(100, self._pump)

    def confirm_replace(self, prefix, what, exts=(".docx", ".pdf")):
        old = old_files(self.folder, prefix, exts)
        if not old:
            return True
        return messagebox.askyesno(APP, f"Replace the {what}?\n\nThe current one ({old[0].name}) "
                                        f"will be moved to the Superseded folder, not deleted.")

    def do_log(self):
        if self.tracker_open() or not self.confirm_replace("Log_", "research log"):
            return
        self.start("Rebuild Research", job_build_log, self.data_path())

    def do_story(self):
        if self.tracker_open() or not self.confirm_replace("Story_", "story"):
            return
        self.start("Rebuild Story", job_write_story, self.data_path())

    def do_eval(self):
        if self.tracker_open():
            return
        ep = self.eval_files[0]
        try:
            E = json.loads(ep.read_text(encoding="utf-8"))
        except Exception as e:
            messagebox.showerror(APP, f"Could not read {ep.name}:\n{e}")
            return
        stem = simpledialog.askstring(APP, "File name for the Family Evaluation (no extension):",
                                      initialvalue=eval_name(self.folder, E), parent=self)
        if not stem or not stem.strip():
            return
        if not self.confirm_replace("Family Evaluation_", "family evaluation", (".docx", ".pdf", ".md")):
            return
        self.start("Rebuild Evaluation", job_evaluate, ep, stem.strip())

    def do_study(self):
        if not self.study_files:
            return
        sp = self.study_files[0]
        try:
            S = json.loads(sp.read_text(encoding="utf-8"))
        except Exception as e:
            messagebox.showerror(APP, f"Could not read {sp.name}:\n{e}")
            return
        stem = simpledialog.askstring(APP, "File name for the Same-Name Study (no extension):",
                                      initialvalue=study_name(self.folder, S), parent=self)
        if not stem or not stem.strip():
            return
        if not self.confirm_replace("Same-Name Study_", "same-name study", (".docx", ".pdf", ".md")):
            return
        self.start("Rebuild Study", job_study, sp, stem.strip())

    def do_tracker(self):
        if self.tracker_open():
            return
        self.start("Update Tracker", job_tracker, self.data_path())


if __name__ == "__main__":
    App().mainloop()
