"""upload_status.py — record in the tracker whether a person's log, story or Family Evaluation
is uploaded to FamilySearch Memories.

Usage (from Genealogy/_tools):
  python3 upload_status.py <PID> <log|story|evaluation> uploaded [date]   # uploaded today, or on [date]
  python3 upload_status.py <PID> <log|story|evaluation> rebuilt           # a new version was just made
  python3 upload_status.py <PID> <log|story|evaluation> no                # not uploaded
  python3 upload_status.py <PID> note uploaded [date]                     # the Final Note was added
  python3 upload_status.py <PID> archived yes [date]                      # the folder was moved to the archive
  python3 upload_status.py <PID> archived no                              # restored from the archive
  python3 upload_status.py <PID> <log|story|evaluation|note|archived> show  # print the value; changes nothing
  python3 upload_status.py <PID> row delete                               # take the person out of the tracker
Add --tracker <path> to use another tracker file.

"row delete" removes the person's whole row. The app runs it when a person in "XXNot in my line" is
deleted (right-click in the Builder's people list). The tracker is backed up first, as before every save.

"note" sets the "Final Note" column: the date the Final Note was added in FamilySearch (the
upload-final-note skill runs it). Once it holds a date, the app hides the Upload Final Note button,
because the note is added only once.

"archived" sets the "Archived" column: the date the person's folder was moved to the archive
(Genealogy Archive/Family Research Logs, beside the Genealogy folder), empty once restored. The app's
Archive and Restore buttons run it. The Folder column keeps the same path in both places.

The columns are "Log uploaded", "Story uploaded" and "Evaluation uploaded" in _AAResearch_Tracker.xlsx
(added at the right if missing). Values: a date such as "3 Dec 2026" (uploaded), "No",
"Not known", or empty (no such file). The row is found by PID (column B).

"rebuilt" on a log, story or Family Evaluation that is already uploaded keeps its upload date: once
it is in FamilySearch Memories it is final, and a later rebuild (a layout change, a re-run) does not
change that. One that was never uploaded becomes "No".
tracker.py never writes these columns unless a tracker_entry names them, so keep them out of tracker_entry.
"""
import copy
import datetime
import re
import sys
from pathlib import Path


def save_safely(wb, path):
    """Save to a hidden file beside the tracker first, then put it in place, so a save that fails
    halfway (a crash, a full disk) leaves the old tracker as it was instead of an empty file.
    Before the new file goes in, the old tracker is copied to _tools/Superseded as
    "_AAResearch_Tracker (YYYY-MM-DD_HHMMSS auto backup).xlsx", so there is always a copy to
    go back to (cleanup_superseded.py keeps only the latest one)."""
    import os, shutil, datetime
    from pathlib import Path as _P
    path = _P(path)
    tmp = path.with_name(".saving_" + path.name)
    try:
        wb.save(tmp)
        sup = path.parent / "_tools" / "Superseded"
        if path.exists() and sup.is_dir():
            stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
            for letter in [""] + list("bcdefghij"):
                dest = sup / f"{path.stem} ({stamp}{letter} auto backup){path.suffix}"
                if not dest.exists():
                    shutil.copy2(path, dest)
                    break
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()

COLUMNS = {"log": "Log uploaded", "story": "Story uploaded", "evaluation": "Evaluation uploaded",
           "note": "Final Note", "archived": "Archived"}
TRACKER = Path(__file__).resolve().parent.parent / "_AAResearch_Tracker.xlsx"


def today():
    d = datetime.date.today()
    return f"{d.day} {d.strftime('%b %Y')}"


def new_value(current, action, date=None, kind=None):
    cur = str(current or "").strip()
    if kind == "archived":                    # yes: archived today (or on date); no: restored
        if action in ("yes", "uploaded"):
            return date or today()
        if action == "no":
            return None
        raise ValueError(f"unknown action {action!r}: use yes or no")
    if action == "uploaded":
        return date or today()
    if action == "no":
        return "No"
    if action == "rebuilt":
        if re.fullmatch(r"\d{1,2} \w{3} \d{4}", cur) or cur == "Yes":
            return cur                         # uploaded: final, keep it
        return "No"
    raise ValueError(f"unknown action {action!r}: use uploaded, rebuilt or no")


def show_status(pid, kind, tracker=TRACKER):
    """Print one upload column for a person, read-only (for example "3 Dec 2026", "No" or "(empty)").
    A date means the file is in FamilySearch Memories and final."""
    import openpyxl
    ws = openpyxl.load_workbook(tracker, read_only=True)["Tracker"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    col = COLUMNS[kind.lower()]
    for r in rows:
        if len(r) > 1 and r[1] == pid:
            v = r[head.index(col)] if col in head and head.index(col) < len(r) else None
            print(f"{col}: {v if v not in (None, '') else '(empty)'}")
            return v
    raise SystemExit(f"No tracker row with PID {pid}.")


try:
    from tracker_lock import tracker_lock   # take turns with other scripts saving the tracker
except ImportError:                          # an older copy of _tools without it
    import contextlib
    tracker_lock = lambda path: contextlib.nullcontext()


def set_status(pid, kind, action, date=None, tracker=TRACKER):
    with tracker_lock(tracker):               # held from reading the tracker until it is saved
        return _set_status(pid, kind, action, date, tracker)


def _set_status(pid, kind, action, date, tracker):
    import openpyxl
    col = COLUMNS[kind.lower()]
    wb = openpyxl.load_workbook(tracker)
    ws = wb["Tracker"]
    head = [c.value for c in ws[1]]
    for h in COLUMNS.values():
        if h not in head:
            last = ws.cell(1, len(head))
            c = ws.cell(1, len(head) + 1, h)
            c._style = copy.copy(last._style)
            ws.column_dimensions[c.column_letter].width = 22
            head.append(h)
    ci = head.index(col) + 1
    row = next((r for r in range(2, ws.max_row + 1) if ws.cell(r, 2).value == pid), None)
    if row is None:
        raise SystemExit(f"No tracker row with PID {pid}. Run tracker.py for this person first.")
    old = ws.cell(row, ci).value
    value = new_value(old, action, date, kind.lower())
    c = ws.cell(row, ci)
    c.value = value                           # ws.cell(row, ci, None) would leave the old value
    if row > 2:
        c._style = copy.copy(ws.cell(2, ci)._style)
    save_safely(wb, tracker)
    print(f"tracker row {row}: {col} = {value or '(empty)'}" + (f" (was {old})" if old and old != value else ""))
    return value


def delete_row(pid, tracker=TRACKER):
    """Remove the person's row from the tracker. True if there was one."""
    import openpyxl
    with tracker_lock(tracker):
        wb = openpyxl.load_workbook(tracker)
        ws = wb["Tracker"]
        rows = [r for r in range(2, ws.max_row + 1)
                if str(ws.cell(r, 2).value or "").strip().upper() == pid.upper()]
        if not rows:
            print(f"No tracker row with PID {pid}, so nothing to remove.")
            return False
        for row in reversed(rows):
            name, last = ws.cell(row, 1).value, ws.max_row
            # delete_rows moves the cells up but not the row heights, so move those too
            heights = {r: ws.row_dimensions[r].height for r in range(row + 1, last + 1)}
            ws.delete_rows(row)
            for r in range(row, last + 1):
                ws.row_dimensions[r].height = heights.get(r + 1)
            print(f"tracker row {row} removed: {name} ({pid})")
        save_safely(wb, tracker)
    return True


if __name__ == "__main__":
    a = sys.argv[1:]
    tracker = TRACKER
    if "--tracker" in a:                      # the app passes the Genealogy folder's tracker
        i = a.index("--tracker")
        tracker = Path(a[i + 1])
        del a[i:i + 2]
    if [x.lower() for x in a[1:]] == ["row", "delete"]:
        delete_row(a[0], tracker)
        raise SystemExit(0)
    if len(a) < 3 or a[1].lower() not in COLUMNS:
        raise SystemExit(__doc__)
    if a[2].lower() == "show":
        show_status(a[0], a[1], tracker)
    else:
        set_status(a[0], a[1], a[2].lower(), " ".join(a[3:]) or None, tracker)
