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
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

APP = "FH Research Builder"
SETTINGS = Path.home() / ".fh_research_builder.json"
FROZEN = getattr(sys, "frozen", False)
BUNDLED_TOOLS = Path(sys._MEIPASS) / "tools" if FROZEN else Path(__file__).resolve().parent
TRACKER = "_AAResearch_Tracker.xlsx"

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


def find_people(gen):
    people = []
    root = Path(gen) / "Family Research Logs"
    for fam in visible(root.iterdir()):
        if fam.is_dir():
            for person in visible(fam.iterdir()):
                if person.is_dir() and (person / "json_data").is_dir():
                    people.append(person)
    return people


def open_path(p):
    if sys.platform == "darwin":
        subprocess.run(["open", str(p)])
    elif os.name == "nt":
        os.startfile(str(p))
    else:
        subprocess.run(["xdg-open", str(p)])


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
        ws = openpyxl.load_workbook(tracker, read_only=True)["Tracker"]
        rows = ws.iter_rows(values_only=True)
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


def make_pdf(tools, docx, out):
    out.write("Making the PDF (Word or LibreOffice)…\n")
    if not run_script(tools, "topdf.py", docx, out=out):
        out.write("The PDF was not made. Open the .docx in Word and choose File › Save As › PDF.\n")
        return False
    return True


def job_build_log(gen, folder, data_path, out):
    tools = tools_dir(gen)
    D = json.loads(Path(data_path).read_text(encoding="utf-8"))
    if not D.get("file"):
        raise Stop("This data file has no \"file\" name for the log.")
    docx = folder / f"{D['file']}.docx"
    moved = supersede(folder, old_files(folder, "Log_"), out.write)
    out.write(f"Building {docx.name}…\n")
    ok = run_script(tools, "refill.py", data_path, docx, out=out)
    fallback = tools / "base" / "Ancestor_Research_Log_FALLBACK.docx"
    if not ok and fallback.is_file():
        out.write("The blank template failed; trying the fallback log base instead.\n")
        ok = run_script(tools, "refill.py", fallback, data_path, docx, out=out)
    if not ok:
        raise Stop("The log was not built (see the messages above).")
    pdf_ok = make_pdf(tools, docx, out)
    old_docx = next((t for t in moved if t.suffix == ".docx"), None)
    update_tracker(gen, tools, D, out, Log_file=docx.name,
                   Superseded_copy=f"Superseded/{old_docx.name}" if old_docx else None)
    out.write(f"\n✓ Log built: {docx.name}" + ("" if pdf_ok else "  (no PDF)") + "\n")


def job_write_story(gen, folder, data_path, out):
    tools = tools_dir(gen)
    D = json.loads(Path(data_path).read_text(encoding="utf-8"))
    S = D.get("story") or {}
    if not S.get("file"):
        raise Stop("This data file has no story yet. Ask Claude to write the story first.")
    log_docx = folder / f"{D.get('file', '')}.docx"
    if not log_docx.is_file():
        raise Stop(f"The story uses the log for its style, and {log_docx.name} is not in the folder. Build the log first.")
    supersede(folder, old_files(folder, "Story_"), out.write)
    base = folder / S["file"]
    out.write(f"Writing {base.name}.docx…\n")
    if not run_script(tools, "story.py", log_docx, data_path, base, out=out):
        raise Stop("The story was not built (see the messages above).")
    pdf_ok = make_pdf(tools, base.with_name(base.name + ".docx"), out)
    update_tracker(gen, tools, D, out, **{"Story (Y/N)": "Y"})
    out.write(f"\n✓ Story built: {base.name}" + ("" if pdf_ok else "  (no PDF)") + "\n"
              "The People in this story list is made by Claude, not by this app.\n")


def job_evaluate(gen, folder, eval_path, stem, out):
    tools = tools_dir(gen)
    supersede(folder, old_files(folder, "Family Evaluation_", (".docx", ".pdf", ".md")), out.write)
    out.write(f"Building {stem}.docx…\n")
    if not run_script(tools, "evaluate.py", eval_path, folder / stem, "--pdf", out=out):
        raise Stop("The evaluation was not built (see the messages above).")
    out.write(f"\n✓ Family Evaluation built: {stem}\n")


def job_tracker(gen, folder, data_path, out):
    D = json.loads(Path(data_path).read_text(encoding="utf-8"))
    if update_tracker(gen, tools_dir(gen), D, out):
        out.write("\n✓ Tracker updated.\n")


def eval_name(folder, E):
    old = old_files(folder, "Family Evaluation_", (".docx",))
    if old:
        return old[0].stem
    m = re.match(r"\s*(.+?)\s+(?:abt\s+)?\d{4}.*?\band\s+(.+?)\s+(?:abt\s+)?\d{4}.*?\bm\.\s*(?:abt\s+)?(\d{4})",
                 E.get("header_line", ""))
    return f"Family Evaluation_{m[1]} and {m[2]}, m. {m[3]}" if m else "Family Evaluation_"


# ---------- the window ----------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        self.geometry("1100x720")
        self.minsize(860, 540)
        self.q = queue.Queue()
        self.busy = False
        self.gen = None
        self.people, self.shown = [], []
        self.folder = None
        self.data_files, self.eval_files = [], []
        self._build()
        self.after(100, self._pump)
        g = guess_genealogy()
        if g:
            self.set_gen(g)
        else:
            self.after(300, self.choose_gen)

    def _build(self):
        pad = dict(padx=8, pady=4)
        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Genealogy folder:").pack(side="left")
        self.gen_var = tk.StringVar(value="(not chosen)")
        ttk.Label(top, textvariable=self.gen_var, foreground="#1F4E79").pack(side="left", padx=6)
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side="right")
        ttk.Button(top, text="Change…", command=self.choose_gen).pack(side="right", padx=4)

        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, **pad)

        left = ttk.Frame(panes)
        panes.add(left, weight=1)
        ttk.Label(left, text="Find a person (name, surname or PID):").pack(anchor="w")
        self.find_var = tk.StringVar()
        self.find_var.trace_add("write", lambda *_: self.fill_people())
        ttk.Entry(left, textvariable=self.find_var).pack(fill="x", pady=(2, 6))
        lf = ttk.Frame(left)
        lf.pack(fill="both", expand=True)
        self.people_lb = tk.Listbox(lf, activestyle="none", exportselection=False)
        sb = ttk.Scrollbar(lf, command=self.people_lb.yview)
        self.people_lb.config(yscrollcommand=sb.set)
        self.people_lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.people_lb.bind("<<ListboxSelect>>", lambda e: self.pick_person())
        self.count_var = tk.StringVar()
        ttk.Label(left, textvariable=self.count_var, foreground="gray").pack(anchor="w")

        right = ttk.Frame(panes)
        panes.add(right, weight=3)
        self.name_var = tk.StringVar(value="Choose a person on the left.")
        ttk.Label(right, textvariable=self.name_var, font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        self.info_var = tk.StringVar()
        ttk.Label(right, textvariable=self.info_var, foreground="gray", wraplength=700).pack(anchor="w", pady=(0, 6))

        row = ttk.Frame(right)
        row.pack(fill="x")
        ttk.Label(row, text="Data file:").pack(side="left")
        self.data_cb = ttk.Combobox(row, state="readonly", width=50)
        self.data_cb.pack(side="left", padx=6)
        self.data_cb.bind("<<ComboboxSelected>>", lambda e: self.show_info())

        btns = ttk.Frame(right)
        btns.pack(fill="x", pady=8)
        self.b_log = ttk.Button(btns, text="Build Log", command=self.do_log)
        self.b_story = ttk.Button(btns, text="Write Story", command=self.do_story)
        self.b_eval = ttk.Button(btns, text="Family Evaluation", command=self.do_eval)
        self.b_track = ttk.Button(btns, text="Update Tracker", command=self.do_tracker)
        self.b_open = ttk.Button(btns, text="Open Folder", command=lambda: self.folder and open_path(self.folder))
        self.buttons = [self.b_log, self.b_story, self.b_eval, self.b_track, self.b_open]
        for b in self.buttons:
            b.pack(side="left", padx=(0, 6))

        ttk.Label(right, text="Files in this folder (double-click to open):").pack(anchor="w")
        ff = ttk.Frame(right)
        ff.pack(fill="x")
        self.files_lb = tk.Listbox(ff, height=7, activestyle="none")
        fsb = ttk.Scrollbar(ff, command=self.files_lb.yview)
        self.files_lb.config(yscrollcommand=fsb.set)
        self.files_lb.pack(side="left", fill="x", expand=True)
        fsb.pack(side="right", fill="y")
        self.files_lb.bind("<Double-Button-1>", lambda e: self.open_file())

        ttk.Label(right, text="Progress:").pack(anchor="w", pady=(8, 0))
        tf = ttk.Frame(right)
        tf.pack(fill="both", expand=True)
        self.log_txt = tk.Text(tf, height=10, wrap="word", state="disabled")
        tsb = ttk.Scrollbar(tf, command=self.log_txt.yview)
        self.log_txt.config(yscrollcommand=tsb.set)
        self.log_txt.pack(side="left", fill="both", expand=True)
        tsb.pack(side="right", fill="y")

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(self, textvariable=self.status_var, relief="sunken", anchor="w").pack(fill="x", side="bottom")
        self.set_buttons()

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
        if not (self.gen / TRACKER).is_file():
            self.say(f"Note: {TRACKER} is not in this folder, so the tracker will not be updated.\n")
        self.refresh()

    def refresh(self):
        if not self.gen:
            return
        self.people = find_people(self.gen)
        self.fill_people()
        if self.folder:
            self.pick_person(self.folder)

    def fill_people(self):
        words = self.find_var.get().lower().split()
        self.shown = [p for p in self.people
                      if all(w in f"{p.parent.name} {p.name}".lower() for w in words)]
        self.people_lb.delete(0, "end")
        for p in self.shown:
            self.people_lb.insert("end", f"{p.name}    ·  {p.parent.name}")
        self.count_var.set(f"{len(self.shown)} of {len(self.people)} people")

    def pick_person(self, folder=None):
        if folder is None:
            sel = self.people_lb.curselection()
            if not sel:
                return
            folder = self.shown[sel[0]]
        self.folder = folder
        jd = folder / "json_data"
        self.data_files = sorted(visible(jd.glob("data_*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
        self.eval_files = sorted(visible(jd.glob("evaldata_*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
        self.data_cb["values"] = [p.name for p in self.data_files] or ["(no data_ file)"]
        self.data_cb.current(0)
        self.name_var.set(folder.name)
        self.show_info()
        self.fill_files()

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
            except Exception as e:
                bits.append(f"Could not read {dp.name}: {e}")
        if self.eval_files:
            bits.append(f"family evaluation data: {self.eval_files[0].name}")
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

    def set_buttons(self):
        dp = self.data_path() if self.folder else None
        has_story = False
        if dp:
            try:
                has_story = bool((json.loads(dp.read_text(encoding="utf-8")).get("story") or {}).get("file"))
            except Exception:
                pass
        states = {self.b_log: dp, self.b_story: has_story, self.b_eval: self.folder and self.eval_files,
                  self.b_track: dp, self.b_open: self.folder}
        for b, ok in states.items():
            b.state(["!disabled"] if ok and not self.busy else ["disabled"])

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
        self.start("Build Log", job_build_log, self.data_path())

    def do_story(self):
        if self.tracker_open() or not self.confirm_replace("Story_", "story"):
            return
        self.start("Write Story", job_write_story, self.data_path())

    def do_eval(self):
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
        self.start("Family Evaluation", job_evaluate, ep, stem.strip())

    def do_tracker(self):
        if self.tracker_open():
            return
        self.start("Update Tracker", job_tracker, self.data_path())


if __name__ == "__main__":
    App().mainloop()
