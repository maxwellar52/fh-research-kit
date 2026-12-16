#!/usr/bin/env python3
"""final_note.py — print the "Final Note" for a person, ready to add to their FamilySearch Notes
(the upload-final-note skill uses it; the app's Upload Final Note button asks Claude to run that skill).

Usage (from Genealogy/_tools):
  python3 final_note.py <PID>            # prints the title, a line of dashes, then the note body
  python3 final_note.py <PID> --json     # {"name": ..., "title": ..., "body": ...}

The name is the person's full name as in their folder and file names, without any married name
in parentheses (e.g. "Mary Ann Smith"), so it matches the Memory titles. The numbered items' following
lines are indented to line up with the first word after the number, and wrapped at WIDTH characters.
"""
import json
import re
import sys
import textwrap
from pathlib import Path

GEN = Path(__file__).resolve().parent.parent
LOGS = GEN / "Family Research Logs"
ARCHIVE_LOGS = GEN.parent / "Genealogy Archive" / "Family Research Logs"   # people moved out by the app
WIDTH = 72          # longest line in the note body
INDENT = "   "      # lines up with the first word after "1. "


def find_folder(pid):
    pid = pid.upper()
    for root in (LOGS, ARCHIVE_LOGS):
        for p in root.glob("*/*"):
            if p.is_dir() and not p.name.startswith("._") and p.name.upper().endswith(" " + pid):
                return p
    return None


def person_name(folder, pid):
    """The full name from the folder name "<Full Name> <PID>", e.g. "Mary Ann Smith".
    Any married name in parentheses is dropped."""
    return re.sub(r"\s*\([^)]*\)", "", folder.name[: -len(pid)]).strip()


def item(number, heading, text):
    """A numbered item: the heading on the number line, then the text indented under its first word."""
    lines = [f"{number}. {heading}"]
    lines += textwrap.wrap(text, WIDTH, initial_indent=INDENT, subsequent_indent=INDENT)
    return lines


def make_note(name):
    title = f"Read this Note before modifying {name} information."
    lines = [f"In the memories section for {name} are two documents.", ""]
    lines += item(1, f"Research Log {name}",
                  f"This document has all the source information used to add sources and documents to {name}.")
    lines += item(2, f"Story_{name}",
                  f"This is the Story of {name}'s life based on the Research Log, and information from history "
                  "about the time they were living in and the professions listed in the Logs and FamilySearch. "
                  "It also lists the sources and questions that may still need to be reviewed.")
    lines += [""]
    lines += textwrap.wrap("Both files were generated using Claude.ai with specific rules about being factual, "
                           "and not guessing on the information.", WIDTH)
    return title, "\n".join(lines)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    pid = args[0].upper()
    folder = find_folder(pid)
    if not folder:
        sys.exit(f"No person folder ending in {pid} in {LOGS}")
    name = person_name(folder, pid)
    title, body = make_note(name)
    if "--json" in sys.argv:
        print(json.dumps({"name": name, "pid": pid, "title": title, "body": body}, ensure_ascii=False, indent=2))
    else:
        print(title)
        print("-" * len(title))
        print(body)


if __name__ == "__main__":
    main()
