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

Shared FamilySearch records: a FamilySearch indexed record (a marriage index with both partners,
a census household) holds every person in it, so attaching it from one person's entry attaches it
to the others too. On the target it may open at the spouse's entry (e.g. the wife's half of a
marriage index). A log source whose own ark is one of the other people in an attached FamilySearch
source counts as attached (Y); it is never "the wrong entry".

Shared records: RecordSeek can attach one record to every person named in it (a household, a
couple, a child and parents). The helper copies each source's Notes into "NOTES:", and the last
section of the report says, for each such source, whose record it is and whether the target is
named in it (as Spouse, Household Member, Father…). A record whose main person is someone else
is still correct on the target when the target is named in it. --alias "Name" adds another
name the target is recorded under (a spouse's surname is already included).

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
        # Older RecordSeek links (about 2016): FreeBMD by name (db=FreeBMDDeath&h=…) and image viewer.
        d, h = re.search(r"[?&]db=FreeBMD(Birth|Marriage|Death)", u), re.search(r"[?&]h=(\d+)", u)
        if d and h:
            return f"anc:{ {'Birth': 8912, 'Marriage': 8913, 'Death': 8914}[d.group(1)] }/{h.group(1)}"
        m = re.search(r"collections/(\d+)/images/([^?#/]+)", u) or re.search(r"interactive\.ancestry\.[a-z.]+/(\d+)/([^?#/]+)", u)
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


def tree_sources(path, with_notes=False):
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
        nm = re.search(r"\|NOTES:(.*?)\|IDS:", body)
        notes = nm.group(1) if nm else ""
        title = body.split("|NOTES:")[0].split("|IDS:")[0]
        if with_notes:
            out.append((int(m.group(1)), title[:90], ids, notes))
        else:
            out.append((int(m.group(1)), title[:90], ids))
    return out


# Shared records. RecordSeek can attach one record to everyone named in it: a 1939 Register or
# census household, a marriage (bride and groom), a baptism (child and parents). The record's
# "Name" field (and the source title) is then one person, but the same source is correct on the
# others. A source is only "the wrong person" when the target is not named in the record at all.
ROLE_RE = re.compile(
    r"\b(Name|Spouse|Husband|Wife|Father|Mother|Parents?|Child(?:ren)?|Sons?|Daughters?|"
    r"Household Members?(?: \(Name\))?|Head|Bride|Groom|Witness(?:es)?|Informant)\b")
FIELD_END = r"(?=\s(?:Gender|Sex|Marital|Birth|Age|Death|Residence|Race|Relation|Occupation|Spouse|Father|Mother|Household|Line|Schedule|Address|Event|Registration|Baptism|Christening|Marriage|Burial|Record|Title|Description|Volume|Page)\b|$)"


def target_names(data, extra):
    """(given, {surnames}) for the target: the log's surname, a woman's spouse's surname (a married
    woman appears in records under it) and any --alias surnames."""
    parts = str(data.get("name", "")).split()
    given = parts[0] if parts else ""
    surnames = {parts[-1]} if len(parts) > 1 else set()
    sex = next((str(r[1]) for r in data.get("identification", []) if str(r[0]).lower() == "sex"), "")
    for sp in (data.get("spouses", []) or []) if sex.lower().startswith("f") else []:
        nm = re.sub(r"\(.*", "", str(sp[0] if isinstance(sp, (list, tuple)) else sp)).split()
        if len(nm) > 1:
            surnames.add(nm[-1])
    for a in extra:
        ap = a.split()
        if ap:
            surnames.add(ap[-1])
            given = given or ap[0]
    return given, surnames


def squash(s):
    return re.sub(r"[^a-z]", "", s.lower())


def find_target(notes, given, surnames):
    """Where the target is named in the notes: (start index or None, role label or None).
    Whitespace-insensitive, since notes copied from Ancestry can break a name across lines,
    and middle names between given name and surname are allowed."""
    flat = squash(notes)
    g = squash(given)
    for sn in surnames:
        m = re.search(g + r"[a-z]{0,25}?" + squash(sn), flat) if g and sn else None
        if m:
            # map back to a position in the spaced text to find the label before the name
            count, pos = 0, None
            for i, ch in enumerate(notes):
                if ch.isalpha():
                    if count == m.start():
                        pos = i
                        break
                    count += 1
            roles = [r for r in ROLE_RE.finditer(notes[:pos])] if pos is not None else []
            return pos, (roles[-1].group(1) if roles else None)
    return None, None


def principal(notes):
    m = re.match(r"\s*Name\s+(.+?)" + FIELD_END, notes)
    return m.group(1).strip() if m else None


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
    aliases = []  # other names the target is recorded under (--alias "Mary Smith")
    i = 0
    while i < len(rest):
        if rest[i] == "--alias" and i + 1 < len(rest):
            aliases.append(rest[i + 1])
            i += 2
        elif rest[i] == "--other" and i + 2 < len(rest):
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
    # Exception: in a FamilySearch source (first ID fs:), the later fs: IDs are the other people
    # in the same indexed record (the spouse in a marriage index, the household in a census). A
    # FamilySearch record holds all of them, so attaching it from one person's entry attaches it
    # to the others too: the source opens at that person's entry but is the same record. These
    # count as attached (shared_fs), never as a wrong attachment.
    tree_ids, other_ids, shared_fs = {}, {}, {}
    for n, title, ids in tree:
        for i, k in enumerate(ids):
            (tree_ids if i == 0 else other_ids).setdefault(k, n)
            if i > 0 and ids[0].startswith("fs:") and k.startswith("fs:"):
                shared_fs.setdefault(k, (n, ids[0]))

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
        shared = next((k for k in main_keys if k in shared_fs), None) if not hit else None
        if shared:
            n, entry = shared_fs[shared]
            used.add(n)
            state = f"attached as a shared FamilySearch record (tree source {n}) opens at {entry}, another person's entry in the same record"
            if apply and not was.upper().startswith("Y"):
                row[3] = "Y"
                note = (f"Attached: shared FamilySearch record. The tree source opens at {entry}, the other "
                        f"person's entry in the same record, which also holds {shared}; correct for both ({today}).")
                row[5] = (str(row[5]).rstrip() + " " + note).strip() if len(row) > 5 else note
                changed += 1
                state += " -> set to Y"
            print(f"  S{row[0]}: {state}  [{', '.join(keys)}]")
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

    # Who is named in each attached record that carries Notes (RecordSeek sources).
    given, surnames = target_names(data, aliases)
    noted = [s for s in tree_sources(tpath, with_notes=True) if s[3]]
    log_by_id = {}
    for row in data.get("sources", []):
        for k in log_keys(row)[0]:
            log_by_id.setdefault(k, row[0])
    if noted:
        print(f"\nPEOPLE IN RECORDS WITH NOTES (target: {given} {'/'.join(sorted(surnames))})")
    elif any("[RecordSeek]" in t for _, t, _ in tree):
        print("\nNote: RecordSeek sources have no NOTES field. Re-run fs_sources_helper.js (new version) "
              "so the people named in each record can be checked.")
    for n, title, ids, notes in noted:
        s = f"S{log_by_id[ids[0]]} / " if ids and ids[0] in log_by_id else ""
        tags = re.search(r"TAGS:(\d+)", title)
        untagged = " Untagged: add a tree action to tag it." if tags and tags.group(1) == "0" else ""
        who = principal(notes)
        pos, role = find_target(notes, given, surnames)
        if pos is None:
            print(f"  {s}tree {n}): record of {who or 'unknown'}; target NOT named in its Notes: "
                  f"check by hand (wrong person, or Notes cut short){untagged}  [{', '.join(ids) or 'no record ID'}]")
        elif role == "Name" or (who and find_target(who, given, surnames)[0] is not None):
            print(f"  {s}tree {n}): the target's own record ({who}).{untagged}  [{', '.join(ids)}]")
        else:
            print(f"  {s}tree {n}): SHARED RECORD: main person {who or 'unknown'}; target named as "
                  f"{role or 'a person in the record'}. Correctly attached; never detach it as 'wrong person'."
                  f"{untagged}  [{', '.join(ids)}]")

    if apply and changed:
        json.dump(data, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"\nSaved: {changed} source(s) set to Y in {jpath}")


if __name__ == "__main__":
    main()
