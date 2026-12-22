"""tracker.py — add or update a row in Research_Tracker.xlsx from a JSON file's tracker_entry.
Usage: python3 tracker.py Research_Tracker.xlsx data.json

Works with data_<Name>.json (research logs) and evaldata_<Head of family>.json (Family Evaluations).
The row is found by PID (column B). On an existing row only the columns named in
tracker_entry are changed, so a log re-run keeps the story and upload columns, and an
evaluation (whose tracker_entry names only the PID, plus the basic columns for a new row)
changes nothing on an existing row. A column named in tracker_entry that the sheet lacks
is added at the right, styled like the last header.

"Story date" is the date the current story was made ("3 Dec 2026"), empty if there is none.
Older data files may still name the retired columns "Story (Y/N)", "Family Evaluation" and
"Evaluation date": those are ignored, so they never come back into the tracker.

The Name column holds the person's name without any married name in parentheses
("Ellen Brown", not "Ellen Brown (Taylor)"); a trailing "(…)" in tracker_entry's Name is dropped.
"Log file" and "Superseded copy" name the log PDF (logs are kept as PDF only); a .docx name in an
older data file is written as .pdf.
Married names are not used anywhere: not in names, file names, headings or Memory titles."""
import sys, json, openpyxl, copy, re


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
try:
    from tracker_lock import tracker_lock   # take turns with other scripts saving the tracker
except ImportError:                          # an older copy of _tools without it
    import contextlib
    tracker_lock = lambda path: contextlib.nullcontext()
with tracker_lock(sys.argv[1]):   # held from reading the tracker until it is saved
    wb = openpyxl.load_workbook(sys.argv[1]); ws = wb['Tracker']
    e = json.load(open(sys.argv[2], encoding='utf-8'))['tracker_entry']
    for old in ('Story (Y/N)', 'Family Evaluation', 'Evaluation date'):   # retired columns
        e.pop(old, None)
    # logs are kept as PDF only: the file columns name the PDF, even if an older data file says .docx
    for k in ('Log file', 'Superseded copy'):
        if isinstance(e.get(k), str) and e[k].lower().endswith('.docx'):
            e[k] = e[k][:-5] + '.pdf'
    if e.get('Name'):
        e['Name'] = re.sub(r'\s*\([^)]*\)\s*$', '', str(e['Name'])).strip()
    head = [c.value for c in ws[1]]
    for h in e:
        if h not in head:
            last = ws.cell(1, len(head))
            c = ws.cell(1, len(head) + 1, h); c._style = copy.copy(last._style)
            ws.cell(2, c.column)._style = copy.copy(ws.cell(2, last.column)._style)
            ws.column_dimensions[c.column_letter].width = ws.column_dimensions[last.column_letter].width or 30
            head.append(h)
    row = next((r for r in range(2, ws.max_row + 1) if ws.cell(r, 2).value == e['PID']), None)
    new = row is None
    if new:
        row = ws.max_row + 1
    for ci, h in enumerate(head, 1):
        if not new and h not in e:
            continue
        c = ws.cell(row, ci, e.get(h, ''))
        if row > 2:
            c._style = copy.copy(ws.cell(2, ci)._style)
    save_safely(wb, sys.argv[1]); print('tracker row', row, '(new)' if new else '(updated)')
