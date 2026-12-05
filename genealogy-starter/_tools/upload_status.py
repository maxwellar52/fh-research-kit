"""upload_status.py — record in the tracker whether a person's log, story or Family Evaluation
is uploaded to FamilySearch Memories.

Usage (from Genealogy/_tools):
  python3 upload_status.py <PID> <log|story|evaluation> uploaded [date]   # uploaded today, or on [date]
  python3 upload_status.py <PID> <log|story|evaluation> rebuilt           # a new version was just made
  python3 upload_status.py <PID> <log|story|evaluation> no                # not uploaded
  python3 upload_status.py <PID> note uploaded [date]                     # the Final Note was added
Add --tracker <path> to use another tracker file.

"note" sets the "Final Note" column: the date the Final Note was added in FamilySearch (the
upload-final-note skill runs it). Once it holds a date, the app hides the Upload Final Note button,
because the note is added only once.

The columns are "Log uploaded", "Story uploaded" and "Evaluation uploaded" in _AAResearch_Tracker.xlsx
(added at the right if missing). Values: a date such as "3 Dec 2026" (uploaded), "No",
"Out of date (uploaded 3 Dec 2026)" (a newer version was made after the upload: Family Evaluations
only), "Not known", or empty (no such file). The row is found by PID (column B).

"rebuilt" on a log or story that is already uploaded keeps its upload date: once a log or story is in
FamilySearch Memories it is final, and a later rebuild (a layout change, a re-run) never marks it
out of date. An old "Out of date (uploaded <date>)" there goes back to "<date>". A log or story that
was never uploaded becomes "No". For a Family Evaluation, "rebuilt" still turns an uploaded date into
"Out of date (…)", keeps an "Out of date" as it is, and otherwise writes "No".
tracker.py never writes these columns unless a tracker_entry names them, so keep them out of tracker_entry.
"""
import copy
import datetime
import re
import sys
from pathlib import Path

COLUMNS = {"log": "Log uploaded", "story": "Story uploaded", "evaluation": "Evaluation uploaded",
           "note": "Final Note"}
TRACKER = Path(__file__).resolve().parent.parent / "_AAResearch_Tracker.xlsx"


def today():
    d = datetime.date.today()
    return f"{d.day} {d.strftime('%b %Y')}"


FINAL_ONCE_UPLOADED = ("log", "story")   # never marked out of date once uploaded


def new_value(current, action, date=None, kind=None):
    cur = str(current or "").strip()
    if action == "uploaded":
        return date or today()
    if action == "no":
        return "No"
    if action == "rebuilt" and kind in FINAL_ONCE_UPLOADED:
        m = re.fullmatch(r"Out of date \(uploaded (\d{1,2} \w{3} \d{4})\)", cur)
        if m:
            return m.group(1)                  # an older "Out of date" goes back to its upload date
        if re.fullmatch(r"\d{1,2} \w{3} \d{4}", cur) or cur == "Yes":
            return cur                         # uploaded: keep it
        if cur.startswith("Out of date"):
            return "Yes"                       # "Out of date (uploaded earlier)"
        return "No"
    if action == "rebuilt":
        if cur.startswith("Out of date"):
            return cur
        if re.fullmatch(r"\d{1,2} \w{3} \d{4}", cur):
            return f"Out of date (uploaded {cur})"
        if cur == "Yes":
            return "Out of date (uploaded earlier)"
        return "No"
    raise ValueError(f"unknown action {action!r}: use uploaded, rebuilt or no")


def set_status(pid, kind, action, date=None, tracker=TRACKER):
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
    c = ws.cell(row, ci, value)
    if row > 2:
        c._style = copy.copy(ws.cell(2, ci)._style)
    wb.save(tracker)
    print(f"tracker row {row}: {col} = {value}" + (f" (was {old})" if old and old != value else ""))
    return value


if __name__ == "__main__":
    a = sys.argv[1:]
    tracker = TRACKER
    if "--tracker" in a:                      # the app passes the Genealogy folder's tracker
        i = a.index("--tracker")
        tracker = Path(a[i + 1])
        del a[i:i + 2]
    if len(a) < 3 or a[1].lower() not in COLUMNS:
        raise SystemExit(__doc__)
    set_status(a[0], a[1], a[2].lower(), " ".join(a[3:]) or None, tracker)
