"""cleanup_superseded.py — trim every Superseded folder in the Genealogy folder down to
ONE backup per file: the latest superseded copy, so there is always a previous version
to back out to if something goes wrong. All older copies are deleted.

Copies of the same file are grouped by their name with the date and note taken off, e.g.
    fh_app (2026-12-07).py, fh_app (2026-12-15g before birth year).py,
    fh_app_before_related_filter_2026-12-08.py, fh_app_20261217_005650.py
are all copies of fh_app.py, and only the newest is kept. "SKILL_fh-build-log_..." and
"fh-build-log SKILL (...)" count as the same file. A .docx and a .pdf are kept apart
(one of each). Logs, stories, Family Evaluations and Same-Name Studies are kept as PDF
only, so a superseded Word copy of one of them ("Log_", "Story_", "Family Evaluation_" or
"Same-Name Study_" ... ".docx") is always deleted; only its PDF copies are kept. The newest is chosen by the date in the name (with its time or b/c/d
letter), then by the file's modified time. A copy whose name says it is broken
("emptied by failed save", "corrupt" ...) is not kept if there is another copy.

The tracker (_AAResearch_Tracker.xlsx) keeps a history instead, because an error in it may
not be noticed until after later saves: every backup from today and yesterday, plus the
last good backup of each day for the past 14 days. The newest good backup is always kept,
even if it is older than that.

Works on Mac and Windows. By default the Genealogy
folder is the one this script sits in (_tools/..), so it cleans whichever copy
you run it from.

Usage:
    python3 cleanup_superseded.py              # dry run: list what would be deleted
    python3 cleanup_superseded.py --apply      # delete them
    python3 cleanup_superseded.py --root "E:\\Genealogy" --apply   # another copy

On Windows use "py" or "python" in place of "python3".
"""
import argparse
import os
import re
import sys

# Where the date/note part of a backup name starts.
CUT = re.compile(r'( \(|[ _]before(?![a-z])|[ _]20\d\d[-_]?\d\d)', re.IGNORECASE)
# A backup whose name says it is broken is never chosen as the one to keep.
BROKEN = re.compile(r'emptied|failed|broken|corrupt', re.IGNORECASE)
# The tracker keeps a history (see above).
TRACKER_KEY = ('aaresearch_tracker', '.xlsx')   # group_key drops the leading _
TRACKER_ALL_DAYS = 2      # today and yesterday: keep every backup
TRACKER_DAILY_DAYS = 14   # past 14 days: keep the last backup of each day
# Kept as PDF only: superseded Word copies of these are always deleted.
PDF_ONLY = ('log_', 'story_', 'family evaluation_', 'same-name study_')
DATE = re.compile(r'(20\d\d)-?(\d\d)-?(\d\d)(?:[-_](\d{4,6}))?([a-z])?(?![a-z])', re.IGNORECASE)


def group_key(fname):
    """Name of the original file this backup is a copy of (lower case, with extension)."""
    stem, ext = os.path.splitext(fname)
    m = CUT.search(stem)
    base = stem[:m.start()] if m else stem
    base = base.strip(' _')
    if base.upper() == 'SKILL':          # SKILL_fh-research-sources_... -> fh-research-sources SKILL
        rest = stem[len('SKILL_'):]
        m2 = CUT.search(rest)
        base = (rest[:m2.start()] if m2 else rest).strip(' _') + ' SKILL'
    elif base.upper().startswith('SKILL_'):
        base = base[len('SKILL_'):] + ' SKILL'
    return (base.lower(), ext.lower())


def age_key(path):
    """Sort key: newer is bigger."""
    name = os.path.basename(path)
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0
    m = DATE.search(name)
    if m:
        y, mo, d, hm, letter = m.groups()
        return (y + mo + d, (hm or '').ljust(6, '0'), (letter or '').lower(), mtime)
    import time
    return (time.strftime('%Y%m%d', time.localtime(mtime)), '', '', mtime)


def tracker_keep(paths, good):
    """Which tracker backups to keep (paths and good are sorted oldest first)."""
    import datetime
    today = datetime.date.today()
    day = lambda n: (today - datetime.timedelta(days=n)).strftime('%Y%m%d')
    keep = set(good[-1:] or paths[-1:])
    all_from, daily_from = day(TRACKER_ALL_DAYS - 1), day(TRACKER_DAILY_DAYS - 1)
    last_of_day = {}
    for p in paths:
        d = age_key(p)[0]
        if d >= all_from:
            keep.add(p)
        elif d >= daily_from and p in good:
            last_of_day[d] = p           # sorted oldest first, so the last one wins
    keep.update(last_of_day.values())
    return keep


def plan(folder):
    """Return (keep, delete) lists of file paths for one Superseded folder."""
    groups = {}
    pdf_only_word = []
    for dirpath, _dirs, files in os.walk(folder):
        for f in files:
            if f.startswith('._') or f == '.DS_Store':
                continue
            if f.lower().endswith('.docx') and f.lower().startswith(PDF_ONLY):
                pdf_only_word.append(os.path.join(dirpath, f))
                continue
            groups.setdefault(group_key(f), []).append(os.path.join(dirpath, f))
    keep, delete = [], []
    for paths in groups.values():
        paths.sort(key=age_key)
        good = [p for p in paths if not BROKEN.search(os.path.basename(p))]
        if group_key(os.path.basename(paths[0])) == TRACKER_KEY:
            kept = tracker_keep(paths, good)
        else:
            kept = {good[-1] if good else paths[-1]}
        keep.extend(kept)
        delete.extend(p for p in paths if p not in kept)
    delete.extend(pdf_only_word)
    return sorted(keep), sorted(delete)


def human(n):
    for unit in ('bytes', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return f'{n:.0f} {unit}' if unit == 'bytes' else f'{n:.1f} {unit}'
        n /= 1024


def remove(path):
    os.remove(path)
    dot = os.path.join(os.path.dirname(path), '._' + os.path.basename(path))
    if os.path.exists(dot):              # macOS sidecar file on other drives
        os.remove(dot)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description='Keep only the latest copy of each file in every Superseded folder.')
    ap.add_argument('--root', default=os.path.dirname(here),
                    help='Genealogy folder to clean (default: the folder above _tools)')
    ap.add_argument('--apply', action='store_true', help='actually delete (default is a dry run)')
    ap.add_argument('--guides', action='store_true', help=argparse.SUPPRESS)  # old option, now always on
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    # Safety: only run on a Genealogy folder that has _tools and the tracker in it.
    if not (os.path.isdir(os.path.join(root, '_tools'))
            and os.path.isfile(os.path.join(root, '_AAResearch_Tracker.xlsx'))):
        sys.exit(f'Stopped: {root} has no _tools folder or _AAResearch_Tracker.xlsx, '
                 'so it does not look like the Genealogy folder.')

    folders = []
    for dirpath, dirs, _files in os.walk(root):
        for d in list(dirs):
            if d == 'Superseded':
                folders.append(os.path.join(dirpath, d))
                dirs.remove(d)           # don't walk inside it

    total_n, total_size = 0, 0
    for folder in sorted(folders):
        keep, delete = plan(folder)
        rel = os.path.relpath(folder, root)
        if not delete:
            print(f'{rel}: nothing to delete ({len(keep)} file(s) kept).\n')
            continue
        size = sum(os.path.getsize(p) for p in delete if os.path.exists(p))
        total_n += len(delete); total_size += size
        print(('Deleting' if args.apply else 'DRY RUN — would delete')
              + f' {len(delete)} older copies in {rel} ({human(size)}):')
        for p in delete:
            print(f'  - {os.path.relpath(p, folder)}')
            if args.apply:
                try:
                    remove(p)
                except OSError as e:
                    print(f'    !! could not delete: {e}')
        print(f'\nKept the latest copy of each file, and the tracker history ({len(keep)}):')
        for p in keep:
            print(f'  + {os.path.relpath(p, folder)}')
        print()
        if args.apply:                   # drop subfolders left empty
            for dirpath, _d, _f in sorted(os.walk(folder), key=lambda t: -len(t[0])):
                if dirpath != folder and not [x for x in os.listdir(dirpath) if not x.startswith('._') and x != '.DS_Store']:
                    import shutil
                    shutil.rmtree(dirpath, ignore_errors=True)

    if not folders:
        print(f'No Superseded folders in {root}.')
    elif total_n:
        print(f'Total: {total_n} older copies, {human(total_size)}.')
        if not args.apply:
            print('Nothing was deleted. Run again with --apply to delete.')


if __name__ == '__main__':
    main()
