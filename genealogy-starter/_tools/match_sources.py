#!/usr/bin/env python3
"""Match a person's attached FamilySearch sources to their log by record ID.

Usage (from Genealogy/_tools):
  python3 match_sources.py "<json>" "<helper output .txt>"          # report only
  python3 match_sources.py "<json>" "<helper output .txt>" --apply  # also set Attached in FS? to Y
  python3 match_sources.py "<json>" "<helper .txt>" --other "Cyril Chatfield (PJK7-6DW)" "<his helper .txt>" --apply

--other (any number of times) adds the attached sources of another person in the tree: a spouse,
child or parent, living or deceased. A log source attached only to that person is marked
"Y (on <Name (PID)>)". Living people the user added to FamilySearch are private to the user, so
their sources count as attached in FamilySearch like anyone else's.

The helper output is the text that fs_sources_helper.js leaves on the page (read with
get_page_text), saved to a file. Each source line ends with "IDS:" and its record IDs.

Record IDs are taken from FamilySearch arks, Ancestry records (any URL form RecordSeek uses),
Newspapers.com images and clippings, Find a Grave memorials and Findmypast transcripts.
For each log source, the IDs come from its URL column, citation and notes, so a source whose
own record is attached with RecordSeek is found even when the titles differ.

--apply changes only log sources that are matched and not already "Y": the column becomes
"Y" and "Attached (matched by record ID <id>, <date>)" is added to the notes. It never sets a
source to "N" and never changes a "D" (duplicate of a FamilySearch source); a source with
no ID match is listed for checking by hand.
"""
import json
import re
import sys
from datetime import date
from urllib.parse import unquote

URL_RE = re.compile(r"https?://[^\s\"<>]+")


def key(u):
    u = re.sub(r"[).,;]+$", "", str(u))
    if re.search(r"ark:/61903/4:1", u):
        return None
    m = re.search(r"ark:/61903/(?:\d:\d:)?([A-Z0-9]{2,5}-[A-Z0-9]{2,5}(?:-[A-Z0-9]{2,5})?)", u, re.I)
    if m:
        return "fs:" + m.group(1).upper()
    if re.search(r"ancestry\.", u, re.I):
        m = re.search(r"collections/(\d+)/records/(\d+)", u)
        if m:
            return f"anc:{m.group(1)}/{m.group(2)}"
        m = re.search(r"view/(\d+):(\d+)", u)
        if m:
            return f"anc:{m.group(2)}/{m.group(1)}"
        d, h = re.search(r"[?&]dbid=(\d+)", u), re.search(r"[?&]h=(\d+)", u)
        if d and h:
            return f"anc:{d.group(1)}/{h.group(1)}"
        m = re.search(r"collections/(\d+)/images/([^?#/]+)", u)
        if m:
            return f"ancimg:{m.group(1)}/{m.group(2)}"
        return None
    if re.search(r"newspapers\.com", u, re.I):
        m = re.search(r"/image/(\d+)", u)
        if m:
            return "npc:img" + m.group(1)
        m = re.search(r"/(?:article|clip)/[^?#]*?(\d{5,})", u)
        if m:
            return "npc:clip" + m.group(1)
        return None
    m = re.search(r"findagrave\.com/memorial/(\d+)", u, re.I)
    if m:
        return "fag:" + m.group(1)
    if re.search(r"findmypast", u, re.I):
        m = re.search(r"[?&]id=([^&#]+)", u)
        if m:
            return "fmp:" + unquote(m.group(1)).upper()
    return None


def keys_in(text):
    keys = []
    for u in URL_RE.findall(text) + re.findall(r"ark:/61903/\S+", text):
        k = key(u)
        if k and k not in keys:
            keys.append(k)
    return keys


def log_keys(row):
    """(main IDs, notes-only IDs) for one log source.
    Main IDs come from the citation and URL column; notes can mention other people's records,
    so an ID found only in the notes is never applied automatically."""
    main = keys_in(" ".join(str(x) for x in row[1:3] if x is not None))
    notes = [k for k in keys_in(" ".join(str(x) for x in row[5:] if x is not None)) if k not in main]
    return main, notes


def tree_sources(path):
    out = []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s*(\d+)\)\s*(.*)", line)
        if not m:
            continue
        body = m.group(2)
        ids = []
        im = re.search(r"\|IDS:(.*)$", body)
        if im and im.group(1).strip() != "none":
            ids = [x.strip() for x in im.group(1).split(",") if x.strip()]
        title = body.split("|IDS:")[0]
        out.append((int(m.group(1)), title[:90], ids))
    return out


def main():
    # Windows: output piped to Claude uses the old code page, which can't print names such as
    # Czech or Danish ones; write UTF-8 instead.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    jpath, tpath = sys.argv[1], sys.argv[2]
    rest = sys.argv[3:]
    apply = "--apply" in rest
    others = []  # [(label, {id: source number})] for other people in the tree
    i = 0
    while i < len(rest):
        if rest[i] == "--other" and i + 2 < len(rest):
            ids = {}
            for n, _, sids in tree_sources(rest[i + 2]):
                if sids:
                    ids.setdefault(sids[0], n)
            others.append((rest[i + 1], ids))
            i += 3
        else:
            i += 1
    data = json.load(open(jpath, encoding="utf-8"))
    tree = tree_sources(tpath)
    if not tree:
        sys.exit("No source lines found in the helper output.")
    if not any(ids for _, _, ids in tree):
        print("Note: no IDS fields found. Re-run fs_sources_helper.js (new version) first.")
    # Only the first ID in each attached source is that source's own record: the record link
    # of a FamilySearch source, or the web link of a RecordSeek source. Later IDs are other
    # people in a FamilySearch record (household, spouse, parents), or links inside the page
    # text RecordSeek copies from Ancestry into the source's Notes. Those are reported for
    # checking but never applied.
    tree_ids, other_ids = {}, {}
    for n, title, ids in tree:
        for i, k in enumerate(ids):
            (tree_ids if i == 0 else other_ids).setdefault(k, n)

    today = date.today().strftime("%-d %b %Y") if sys.platform != "win32" else date.today().strftime("%#d %b %Y")
    used = set()
    changed = 0
    print("LOG SOURCES")
    for row in data.get("sources", []):
        main_keys, note_keys = log_keys(row)
        keys = main_keys + note_keys
        hit = next((k for k in main_keys if k in tree_ids), None)
        note_hit = next((k for k in note_keys if k in tree_ids), None)
        was = str(row[3]) if len(row) > 3 else ""
        other_hit = next((k for k in main_keys if k in other_ids), None)
        if was.upper().startswith("D"):
            if hit:
                used.add(tree_ids[hit])
            print(f"  S{row[0]}: duplicate ({was}), left as D" + (f"; its own record {hit} is also attached" if hit else "") + f"  [{', '.join(keys) or 'no record ID'}]")
            continue
        if not hit and other_hit:
            print(f"  S{row[0]}: ID {other_hit} appears in attached source {other_ids[other_hit]}) only as a second link (another person in the record, or a link in its notes): check by hand  [{', '.join(keys)}]")
            continue
        if not hit and note_hit:
            used.add(tree_ids[note_hit])
            print(f"  S{row[0]}: ID {note_hit} is attached but appears only in this source's notes: check by hand  [{', '.join(keys)}]")
            continue
        if hit:
            used.add(tree_ids[hit])
            state = "attached"
            if apply and not was.upper().startswith("Y"):
                row[3] = "Y"
                note = f"Attached (matched by record ID {hit}, {today})."
                row[5] = (str(row[5]).rstrip() + " " + note).strip() if len(row) > 5 else note
                changed += 1
                state += " -> set to Y"
            elif not was.upper().startswith("Y"):
                state += f" (log says {was!r}; use --apply)"
        else:
            on = next(((lab, k) for k in main_keys for lab, ids in others if k in ids), None)
            if on:
                lab, k = on
                state = f"attached to {lab}"
                if apply and not was.upper().startswith("Y"):
                    row[3] = f"Y (on {lab})"
                    note = f"Attached to {lab} (matched by record ID {k}, {today})."
                    row[5] = (str(row[5]).rstrip() + " " + note).strip() if len(row) > 5 else note
                    changed += 1
                    state += " -> set to Y"
                elif not was.upper().startswith("Y"):
                    state += f" (log says {was!r}; use --apply)"
                print(f"  S{row[0]}: {state}  [{', '.join(keys)}]")
                continue
            state = "no ID match" + (" (log says Y: check by hand)" if was.upper().startswith("Y") else "")
        print(f"  S{row[0]}: {state}  [{', '.join(keys) or 'no record ID'}]")

    print("\nTREE SOURCES NOT MATCHED TO THE LOG (new, or matched only by title)")
    for n, title, ids in tree:
        if n not in used:
            print(f"  {n}) {title}  [{', '.join(ids) or 'no record ID'}]")

    if apply and changed:
        json.dump(data, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"\nSaved: {changed} source(s) set to Y in {jpath}")


if __name__ == "__main__":
    main()
