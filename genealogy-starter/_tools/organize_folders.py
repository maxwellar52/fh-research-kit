"""organize_folders.py: move every "<Surname> Family" folder and "XXNot in my line" from the
top of the Genealogy folder into "Family Research Logs", so the top holds only
_AAResearch_Tracker.xlsx, _tools, CLAUDE.md, Claude outputs and Family Research Logs.

    python3 organize_folders.py              dry run: lists what would move and change
    python3 organize_folders.py --apply      does it
    python3 organize_folders.py --root "E:\\Genealogy" --apply   another copy

What --apply does:
  1. Creates "Family Research Logs" with its README.txt (if not there yet).
  2. Backs up the tracker and every person's data JSON into _tools/Superseded first.
  3. Moves the folders. It never overwrites: a folder whose name is already taken in
     Family Research Logs is left where it is and reported.
  4. Changes "Genealogy/<Surname> Family/..." to "Genealogy/Family Research Logs/<Surname> Family/..."
     in the tracker's Folder column and in each person's json_data/*.json (Superseded copies are
     left as they are). Logs and stories pick up the new path the next time they are rebuilt.
  5. Writes a list of every change to _tools/organize_log.txt.

It stops before doing anything if a Word or Excel file in the folder is open (a "~$" lock file).
Running it again is safe: anything already moved is skipped.
"""
import argparse, contextlib, datetime, json, os, re, shutil, sys, zipfile


def save_safely(wb, path):
    """Save to a hidden file beside the tracker first, then put it in place, so a save that fails
    halfway (a crash, a full disk) leaves the old tracker as it was instead of an empty file."""
    import os
    from pathlib import Path as _P
    path = _P(path)
    tmp = path.with_name(".saving_" + path.name)
    try:
        wb.save(tmp)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()

DEST_NAME = "Family Research Logs"
README = ("This folder will contain or contains all Family folders created from running the "
          "fh-research-sources skill or other plugins that modify these Family folders.\n\n"
          "Each surname has a \"<Surname> Family\" folder, with one \"<Full Name> <PID>\" folder per person "
          "inside it. People FamilySearch shows as not related are in \"XXNot in my line\".\n")
# Genealogy/<X> Family or Genealogy/XXNot in my line, not already inside Family Research Logs
PATH_RX = re.compile(r'Genealogy/(?!' + re.escape(DEST_NAME) + r'/)([^/"\n\\]+? Family|XXNot in my line)(?=[/"\s.,;)]|$)')
NEW = r'Genealogy/' + DEST_NAME + r'/\1'


def movable(root):
    return sorted(d for d in os.listdir(root)
                  if os.path.isdir(os.path.join(root, d)) and not d.startswith(('.', '_'))
                  and (d.endswith(" Family") or d == "XXNot in my line"))


def data_jsons(top):
    """Each person's current json_data/*.json under top (not Superseded copies, not '._' files)."""
    for dirpath, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if d != "Superseded" and not d.startswith('.')]
        if os.path.basename(dirpath) == "json_data":
            for f in sorted(files):
                if f.endswith(".json") and not f.startswith("._"):
                    yield os.path.join(dirpath, f)


def free_name(folder, stem, ext):
    """stem (YYYY-MM-DD).ext, then b, c ... so nothing is overwritten."""
    day = f"{datetime.date.today():%Y-%m-%d}"
    for s in [""] + list("bcdefghijklmnopqrstuvwxyz"):
        p = os.path.join(folder, f"{stem} ({day}{s}){ext}")
        if not os.path.exists(p):
            return p
    sys.exit("Stopped: too many backups today in " + folder)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.dirname(here), help="the Genealogy folder")
    ap.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    tracker = os.path.join(root, "_AAResearch_Tracker.xlsx")
    if not (os.path.isdir(os.path.join(root, "_tools")) and os.path.isfile(tracker)):
        sys.exit(f"Stopped: {root} has no _tools folder or _AAResearch_Tracker.xlsx, so it doesn't look like the Genealogy folder.")
    try:
        from tracker_lock import tracker_lock   # take turns with other scripts saving the tracker
    except ImportError:                          # an older copy of _tools without it
        tracker_lock = lambda path: contextlib.nullcontext()
    # with --apply, hold the lock from reading the tracker until it is saved
    with (tracker_lock(tracker) if a.apply else contextlib.nullcontext()):
        organize(a, root, tracker)


def organize(a, root, tracker):
    dest = os.path.join(root, DEST_NAME)

    # open Word/Excel files leave "~$" lock files; moving or saving under them can lose work
    locks = [os.path.relpath(os.path.join(dp, f), root) for dp, _d, fs in os.walk(root)
             for f in fs if f.startswith("~$")]
    if locks:
        print("Stopped: close these files in Word or Excel first, then run again:")
        print("\n".join("  " + l for l in locks))
        sys.exit(1)

    folders = movable(root)
    clash = [d for d in folders if os.path.exists(os.path.join(dest, d))]
    move = [d for d in folders if d not in clash]

    # path changes in the person JSON files: they will sit under dest once moved
    json_changes = []
    for d in folders:
        for jp in data_jsons(os.path.join(root, d)):
            t = open(jp, encoding="utf-8").read()
            n = len(PATH_RX.findall(t))
            if n:
                json_changes.append((d, jp, n))
    if os.path.isdir(dest):
        for jp in data_jsons(dest):
            t = open(jp, encoding="utf-8").read()
            n = len(PATH_RX.findall(t))
            if n:
                json_changes.append((None, jp, n))

    import openpyxl
    wb = openpyxl.load_workbook(tracker)
    cell_changes = []
    for ws in wb:
        head = [c.value for c in ws[1]]
        if "Folder" not in head:
            continue
        col = head.index("Folder") + 1
        for r in range(2, ws.max_row + 1):
            c = ws.cell(r, col)
            if isinstance(c.value, str) and PATH_RX.search(c.value):
                cell_changes.append((c, c.value, PATH_RX.sub(NEW, c.value)))

    print(("APPLYING" if a.apply else "DRY RUN (nothing changed; add --apply to do it)") + f": {root}\n")
    print(f"{'Make' if not os.path.isdir(dest) else 'Keep'} folder: {DEST_NAME}/ (with README.txt)")
    print(f"Move {len(move)} folder(s) into it:" + ("" if move else " none"))
    for d in move:
        print("  " + d)
    if clash:
        print(f"Left where they are, because {DEST_NAME} already has a folder with the same name:")
        for d in clash:
            print("  " + d)
    print(f"Tracker Folder cells to update: {len(cell_changes)}")
    print(f"Person data files to update: {len(json_changes)} ({sum(n for *_x, n in json_changes)} paths)")
    if not a.apply:
        return

    tools_sup = os.path.join(root, "_tools", "Superseded")
    os.makedirs(tools_sup, exist_ok=True)
    log = [f"organize_folders.py --apply, {datetime.datetime.now():%Y-%m-%d %H:%M}", ""]

    # 1. backups first
    if cell_changes or json_changes:
        b = free_name(tools_sup, "_AAResearch_Tracker before folder move", ".xlsx")
        shutil.copy2(tracker, b)
        log.append("Backup: " + os.path.relpath(b, root))
    if json_changes:
        b = free_name(tools_sup, "json_data before folder move", ".zip")
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for _d, jp, _n in json_changes:
                z.write(jp, os.path.relpath(jp, root))
        log.append("Backup: " + os.path.relpath(b, root))

    # 2. the folder and README
    os.makedirs(dest, exist_ok=True)
    rp = os.path.join(dest, "README.txt")
    if not os.path.exists(rp):
        with open(rp, "w", encoding="utf-8") as fh:
            fh.write(README)
        log.append("Made: " + os.path.relpath(rp, root))

    # 3. the JSON paths (edited as text, so the files keep their layout), then the move
    for d, jp, n in json_changes:
        t = open(jp, encoding="utf-8").read()
        new = PATH_RX.sub(NEW, t)
        json.loads(new)                     # stop rather than write a broken file
        with open(jp, "w", encoding="utf-8") as fh:
            fh.write(new)
        log.append(f"Paths updated ({n}): {os.path.relpath(jp, root)}")
    for d in move:
        os.rename(os.path.join(root, d), os.path.join(dest, d))
        log.append(f"Moved: {d} -> {DEST_NAME}/{d}")

    # 4. the tracker
    for c, old, new in cell_changes:
        c.value = new
        log.append(f"Tracker {c.coordinate}: {old} -> {new}")
    if cell_changes:
        save_safely(wb, tracker)

    with open(os.path.join(root, "_tools", "organize_log.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(log) + "\n")
    print("\nDone. Every change is listed in _tools/organize_log.txt.")
    if clash:
        print("Check the folders left at the top: merge each into the one in Family Research Logs by hand.")


if __name__ == "__main__":
    main()
