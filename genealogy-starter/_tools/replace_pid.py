"""replace_pid.py — put a surviving PID in place of one FamilySearch deleted by merge.

Usage (from Genealogy/_tools):
  python3 replace_pid.py <OLD PID> <NEW PID>            # dry run: lists every change, writes nothing
  python3 replace_pid.py <OLD PID> <NEW PID> --apply    # makes the changes
Add --date "12 Dec 2026" to set the date written in the notes (default: today).

Run it when a person's Details page says "This person was deleted by merge" and names the
surviving person. It changes, in Family Research Logs:

- Data files (json_data/*.json): every link or mention of OLD becomes NEW, and a line is added to
  the "Changes since the first log" note. Left as they are, because they record history:
  the "searches" list, the "Changes since the first log" note, any note whose heading mentions a
  merge, and any text that mentions a merge or "deleted by". The data file of the surviving
  person (pid NEW) is never changed: its mentions of OLD are its merge history.
- People lists ("People in … story.xlsx"): the PID cell and its clickable FamilySearch link.
  The old file is copied first to that person's Superseded folder with the date in its name.
- Person folders: a folder named "<Name> OLD" (the merged person had their own log) is renamed
  "<Name> NEW", and its data file's pid, header, footer and tracker_entry follow.
- Tracker: a row with PID OLD gets NEW, its FamilySearch URL and Folder. If a row for NEW already
  exists, the tracker is left alone and the clash is reported for the user to decide.
  The tracker is copied first to _tools/Superseded.

Logs and stories (.docx/.pdf) are not rebuilt: an uploaded one is final, and a re-run rebuilds
the rest from the corrected data file.
"""
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

import openpyxl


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

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
LOGS = ROOT / "Family Research Logs"
ARCHIVE_LOGS = ROOT.parent / "Genealogy Archive" / "Family Research Logs"   # people the app archived
ALL_LOGS = [LOGS] + ([ARCHIVE_LOGS] if ARCHIVE_LOGS.is_dir() else [])
TRACKER = ROOT / "_AAResearch_Tracker.xlsx"
URL = "https://www.familysearch.org/tree/person/details/"
PID_RE = re.compile(r"^[0-9A-Z]{4}-[0-9A-Z]{2,4}$")
HISTORY = re.compile(r"merge|deleted by", re.I)


def args():
    a = sys.argv[1:]
    apply = "--apply" in a
    today = datetime.date.today()
    date = f"{today.day} {today:%b %Y}"   # no %-d: Windows does not accept it
    if "--date" in a:
        i = a.index("--date"); date = a[i + 1]; del a[i:i + 2]
    a = [x for x in a if x != "--apply"]
    if len(a) != 2 or not all(PID_RE.match(x.upper()) for x in a):
        sys.exit(__doc__)
    return a[0].upper(), a[1].upper(), apply, date


def free_name(folder, stem, suffix, tag):
    """Next unused '<stem> (<tag>)<suffix>', then b, c … in folder."""
    folder.mkdir(exist_ok=True)
    for extra in [""] + list("bcdefghij"):
        p = folder / f"{stem} ({tag}{extra}){suffix}"
        if not p.exists():
            return p
    sys.exit(f"No free Superseded name for {stem}")


def swap(value, old, new, changes, where):
    """Replace old in every string of value, except history text."""
    if isinstance(value, str):
        if old in value and not HISTORY.search(value):
            changes.append(f"{where}: {value[:110]}")
            return value.replace(old, new)
        return value
    if isinstance(value, list):
        return [swap(v, old, new, changes, f"{where}[{i}]") for i, v in enumerate(value)]
    if isinstance(value, dict):
        return {k: swap(v, old, new, changes, f"{where}.{k}") for k, v in value.items()}
    return value


def fix_json(path, old, new, date, apply):
    d = json.load(open(path, encoding="utf-8"))
    if d.get("pid", "").upper() == new or old not in json.dumps(d, ensure_ascii=False):
        return []
    changes = []
    for key, val in d.items():
        if key == "searches":
            continue
        if key == "notes" and isinstance(val, list):
            out = []
            for i, note in enumerate(val):
                head = note[0] if isinstance(note, list) and note else ""
                if isinstance(head, str) and (head.startswith("Changes since") or HISTORY.search(head)):
                    out.append(note)
                else:
                    out.append(swap(note, old, new, changes, f"notes[{i}]"))
            d[key] = out
        else:
            d[key] = swap(val, old, new, changes, key)
    if not changes:
        return []
    line = (f"PID {old} was deleted by merge in FamilySearch; the surviving person is {new} "
            f"(checked {date}). Links and tags now use {new}.")
    notes = d.setdefault("notes", [])
    for note in notes:
        if isinstance(note, list) and note and str(note[0]).startswith("Changes since"):
            note[1].append(line)
            break
    else:
        notes.insert(0, ["Changes since the first log", [line]])
    changes.append("notes: added the merge line to “Changes since the first log”")
    if apply:
        json.dump(d, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    return changes


def fix_people(path, old, new, date, apply):
    wb = openpyxl.load_workbook(path)
    ws = wb.active
    hits = []
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if isinstance(c.value, str) and old in c.value:
                hits.append(c)
    if not hits:
        return []
    changes = [f"row {c.row}, {ws.cell(1, c.column).value}: {c.value}" for c in hits]
    if apply:
        shutil.copy2(path, free_name(path.parent / "Superseded", path.stem, path.suffix, date_tag()))
        for c in hits:
            c.value = c.value.replace(old, new)
            if c.hyperlink:
                c.hyperlink = c.value
        save_safely(wb, path)
    return changes


def date_tag():
    return datetime.date.today().isoformat()


try:
    from tracker_lock import tracker_lock   # take turns with other scripts saving the tracker
except ImportError:                          # an older copy of _tools without it
    import contextlib
    tracker_lock = lambda path: contextlib.nullcontext()


def fix_tracker(old, new, apply):
    if not apply:                             # a dry run only reads
        return _fix_tracker(old, new, apply)
    with tracker_lock(TRACKER):               # held from reading the tracker until it is saved
        return _fix_tracker(old, new, apply)


def _fix_tracker(old, new, apply):
    wb = openpyxl.load_workbook(TRACKER)
    ws = wb["Tracker"]
    head = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(head)}
    rows = {str(ws.cell(r, 2).value or "").strip().upper(): r for r in range(2, ws.max_row + 1)}
    if old not in rows:
        return []
    r = rows[old]
    if new in rows:
        return [f"CLASH: tracker rows {r} ({old}) and {rows[new]} ({new}) both exist; left unchanged — ask the user which to keep"]
    changes = [f"row {r}: PID {old} → {new}, FamilySearch URL"]
    if apply:
        shutil.copy2(TRACKER, free_name(TOOLS / "Superseded", TRACKER.stem, TRACKER.suffix,
                                        f"{date_tag()} before PID {old} to {new}"))
        ws.cell(r, 2).value = new
        if "FamilySearch URL" in col:
            c = ws.cell(r, col["FamilySearch URL"]); c.value = URL + new
            if c.hyperlink:
                c.hyperlink = URL + new
    for h in ("Folder", "Superseded copy"):
        v = ws.cell(r, col[h]).value if h in col else None
        if isinstance(v, str) and old in v:
            changes.append(f"row {r}: {h}")
            if apply:
                ws.cell(r, col[h]).value = v.replace(old, new)
    if apply:
        save_safely(wb, TRACKER)
    return changes


def main():
    old, new, apply, date = args()
    report = []
    renamed = []
    for folder in sorted(f for logs in ALL_LOGS for f in logs.glob(f"*/* {old}")):
        if folder.is_dir():
            target = folder.with_name(folder.name[: -len(old)] + new)
            if target.exists():
                report.append(f"CLASH: {target.relative_to(ROOT.parent)} already exists; {folder.name} not renamed")
                continue
            report.append(f"Rename folder {folder.relative_to(ROOT.parent)} → {target.name}")
            renamed.append(target)
            if apply:
                folder.rename(target)
    for path in sorted(f for logs in ALL_LOGS for f in logs.rglob("json_data/*.json")):
        if path.name.startswith("._") or "Superseded" in path.parts:
            continue
        ch = fix_json(path, old, new, date, apply)
        if ch:
            report.append(f"\n{path.relative_to(ROOT.parent)}")
            report += ["  " + c for c in ch]
    for path in sorted(f for logs in ALL_LOGS for f in logs.rglob("People in * story.xlsx")):
        if path.name.startswith("._") or "Superseded" in path.parts:
            continue
        ch = fix_people(path, old, new, date, apply)
        if ch:
            report.append(f"\n{path.relative_to(ROOT.parent)}")
            report += ["  " + c for c in ch]
    ch = fix_tracker(old, new, apply)
    if ch:
        report.append("\n_AAResearch_Tracker.xlsx")
        report += ["  " + c for c in ch]
    print(("APPLIED" if apply else "DRY RUN (add --apply to make these changes)") + f": {old} → {new}")
    print("\n".join(report) if report else "Nothing uses " + old + ".")


if __name__ == "__main__":
    main()
