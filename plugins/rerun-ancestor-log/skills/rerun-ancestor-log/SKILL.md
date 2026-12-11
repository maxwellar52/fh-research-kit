---
name: "rerun-ancestor-log"
description: "Re-check one ancestor's FamilySearch record after the user fixes the tree, then update their log, story, People list and tracker. Use for \"fixed, run again\", \"rerun\", \"check and update\"."
---

# Re-run an ancestor log after FamilySearch corrections

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use when the user has made changes in FamilySearch for an ancestor who already has a log and says something like "fixed", "run again", "rerun", "check and update". The target is the ancestor of the current conversation unless the user names another (name + PID).

No new genealogical research unless the user asks. This is a compare-and-update pass. Claude never edits FamilySearch.

RecordSeek is the user's own Chrome tool for copying a record from Ancestry (or another site) into a FamilySearch source: it saves the record's web link as the source's link and Ancestry's page text in the source's Notes. Claude never uses RecordSeek; ignore its button in Chrome. Claude only reads the sources it made: the link identifies the record, and the Notes text is evidence that can be read like any other.

**Shared FamilySearch records.** A FamilySearch indexed record that names more than one person (a marriage index with both partners, a census or 1939 household, a baptism with child and parents) is one record: attaching it from one person's entry attaches it to everyone in it who is in the tree. So on the husband it can open at the wife's entry (for example "Mary Smith, England and Wales, Marriage Registration Index" on her husband John, with John listed under Spouses), and that is correct. Mark the log source Y, say "Shared record: attached as <other person>'s entry, which lists <target> as <role>", and never suggest detaching it or attaching the target's own entry instead. `match_sources.py` counts it as attached.

**Shared records (RecordSeek).** RecordSeek can attach one record to every person named in it: a 1939 Register or census household, both partners in a marriage, a child and parents in a baptism or pension record. The record's "Name" field and the source title then name one person, but the same source is correct on the others. Before calling a RecordSeek source "the wrong person", read its Notes: if the target is named anywhere in them (Spouse, Household Members, Father, Mother, Child, Next of Kin…, a woman under her married name too), it is correctly attached. Say so in the log source's notes ("Shared household record: <main person>'s entry; its Notes name <target> as <role>"), keep it Y, and never suggest detaching it; at most suggest tagging it. Only a record that does not name the target at all is a wrong attachment. The same applies to logs and stories: a shared record can be cited for every person it names.

**Living people.** A living person the user adds to FamilySearch is private to the user: only the user can see and edit the profile, its PID and its sources until the person is marked deceased. So treat them like anyone else in the tree: open and read their pages, name them with their PID in the log, count sources attached to them, and suggest attaching records to them. Tag living people in Memories and attach records to them exactly as for deceased people. FamilySearch warns that Memories attached to a living person's profile could be seen by anyone; the user knows this and wants living people included.

## 1. Read the current tree (Claude in Chrome)

Read the page, not FamilySearch's API: API calls with the session token are blocked. Never read the session cookie. Load the Chrome tools you need in one ToolSearch call (`navigate`, `javascript_tool`, `get_page_text`, `browser_batch`, `find`).

1. Run the whole of `Genealogy/_tools/fs_sources_helper.js` once per session in `javascript_tool` on any familysearch.org page. Run it again even if `localStorage.__x` is already set, because an older copy saved there doesn't give record IDs.
2. In one `browser_batch`: `navigate` to `https://www.familysearch.org/en/tree/person/details/<PID>`; `javascript_tool` with `await (new (Object.getPrototypeOf(async function(){}).constructor)(localStorage.__x))()`; `get_page_text`. This returns the vitals plus one compact line per attached source (the first 22), with the source count. Each line ends with `IDS:` and the record IDs found in that source's panel, for example `fs:QV8J-65S1`, `anc:9041/3086313` (Ancestry collection/record, from any RecordSeek link), `npc:img868889371`, `fag:12345` or `fmp:…`. For more than 22 sources, click the rest in a page script that writes into `<main>` the same way, and read it back with `get_page_text` (`javascript_tool` output is cut off at about 1,000 characters).
   **Check the count.** The `SOURCES(n)` line must equal the "Sources (N)" count on the page; if it says `n of N on the page`, some sources were not read: open the Sources tab and read the missing ones by hand before matching. Sources added with RecordSeek are marked `[RecordSeek]`. Until they are tagged they show only a year (or no date) and no record type, so an older helper skipped them. Each one's record ID comes from its "Web Page (Link to the Record)" link: compare that link with the URL of the log source (for example S11's Ancestry URL), and set the log source to Y when they name the same record. `TAGS:0` on a RecordSeek source means it is attached but not tagged: add a tree action to tag it.
3. Match the sources by record ID first. Save the `get_page_text` result to a text file in the scratchpad, then run from `Genealogy/_tools`:
   `python3 match_sources.py "<json>" "<helper output .txt>" --apply`
   It sets "Attached in FS?" to Y for every log source whose own record (from its URL or citation) is now attached, including sources added with RecordSeek from Ancestry, Newspapers.com, Find a Grave or Findmypast, and adds "Attached (matched by record ID …)" to the notes. It never sets a source to N and leaves a D (duplicate) alone. Then deal with what it lists:
   - "no ID match" while the log says Y: check by hand that the source is still attached (it may have been detached, or it is a typed source such as a GRO note with no link).
   - "attached as a shared FamilySearch record": correct (see Shared FamilySearch records); keep Y and remove any tree action to detach it or attach the target's own entry.
   - "appears only in this source's notes": decide by hand. The notes may name a different record.
   - "PEOPLE IN RECORDS WITH NOTES": for each RecordSeek source it says whose record it is and whether the target is named in it. "SHARED RECORD" means it is correctly attached (see Shared records above): if the log calls it the wrong person or has a tree action to detach it, correct that and add a "Correction" line to the Changes note. "target NOT named" means check it by hand: it may be the wrong person, or its Notes are cut short. If this section is missing, the helper copy in the page is old: run fs_sources_helper.js again.
   - Tree sources not matched to the log: match them by title, date and place. If one is still unclear, or is new, open it and read its record link. A source with `IDS:none` and a RecordSeek-style title (for example an Ancestry collection name) may have its link only in the Citation Details: open it and read the URL there.
   Never mark a source N only because its title differs from the log's citation. Note any source still marked "Unfinished Attachments".
   - Log sources still not matched that belong to the spouse, a child or a parent (their birth, death or census entries): run the helper on that person's Details page too (living people included), save the output, and add `--other "<Name> (<PID>)" "<their .txt>"` to the same `match_sources.py` command. A source found there becomes "Y (on <Name> (<PID>))".
4. If the Memories count changed, open the Memories tab and read any new memory, since it may hold new evidence.
5. For any source that is new, or that reappeared after being detached, check when it was attached (shown in the source panel) and its tags. Flag an accidental re-attachment of a known-wrong source.
6. Re-check View My Relationship only if the parents or spouse changed; otherwise reuse the relationship already in the log.
6a. **Name check.** Compare the name at the top of the Details page with the saved `name` in the data JSON. Ignore a married name in parentheses, a title or a suffix. If the given names or surname differ (for example the tree now says "John Henry Smith" and the JSON "John Smith"), ask the user: "FamilySearch now names <PID> <tree name>; the files use <saved name>. Rename the folder, files, tracker row and People lists to <tree name>?" Do not rename without a yes. On yes, follow "Renaming the person" in section 3. On no, keep the saved name and add a line to the notes that the tree name differs.
7. Close the tab when done.

## 2. Compare with the log

Load `<person folder>/json_data/data_<Full Name>.json` directly from the Genealogy folder (the `genealogy_root` folder named in `genealogy_config.json`). Ignore "._" files. For each item, decide: done, still open, or newly wrong.
- Each tree action in `tree_actions`: done → remove it; partly done → reword it; still open → keep it.
- `sources`: update the Attached in FS? column (Y/N/D) and the notes. "Attached in FS?" answers one question: is this record already in FamilySearch? It is Y when the record is attached as a source to anyone in the user's tree (the target, a spouse, child or parent, living or deceased) or is a Memory on any of them. Write "Y" when it is on the target, "Y (on <Name> (<PID>))" when it is on another person, or "Y (Memory on <Name>)" when it is a Memory. Write N only when it is in FamilySearch nowhere. Never put a problem in this column (attached to the wrong person, not tagged, still to move): the column stays Y, and the problem goes in the source's Findings / Notes and in Tree Actions. Note changes as ("Attached/Detached by you <date>"). Add new evidence as new numbered sources with full citations. **Duplicates (D).** When a source is attached to the person, from any site (FamilySearch, Ancestry, Findmypast or another), any other copy of the same record is a duplicate if it gives no new information (the same names, dates, places and reference). That includes a copy on another site and a second index entry for the same event on the same site. Mark the copy "D (duplicate of S<n>)", where S<n> is the attached source (the FamilySearch one if more than one copy is attached), keep its URL and citation, and write "Same entry as S<n>; no new information." in its notes. D goes in the column even when the copy is also attached with RecordSeek. If the copy adds anything (a different reading of a date or name, a full name, an address, the registration district, a household member the attached source leaves out), it is not a duplicate: mark it Y or N as usual and say in its notes what it adds. Never leave a copy as N with "duplicate" or "same entry" in its notes: it is either D or, if it adds something, Y or N with what it adds. Check this on every re-run, for sources already in the log too: when a copy of a record has newly been attached, its other copies may now be D.
- `vital_events`, `spouses`, `children`, `notes`: say what the tree now shows. Move resolved conflicts to "(resolved)".
- Add a "Changes since the first log" note (or extend it) listing what the user changed in this pass.
- Add a row at the top of `searches`: "FamilySearch — Target Details and Sources (Nth re-run)" with the source count and findings.
- Update `summary`, `header_line` and the log `footer`, and the Research Date in `identification`. Log footers count re-runs as "(re-run N)", e.g. "Research Log 18 Nov 2026 (re-run 2)"; story footers use "(rev. N)" (see Story below).
- If no actions remain, set `tree_actions` to one entry, "No tree actions outstanding", which links the person's profile and names the records that would advance the research.
- `tracker_entry`: update Status and Superseded copy. Keep "Story date" as it is, unless the story is rebuilt: then set it to today's date (for example "3 Dec 2026").
- People list: if a story exists, update `People in <Full Name> <birth year> story.xlsx` whenever the tree now has a PID for someone listed as "not in tree" (or a PID changed): fill in the PID and the clickable FamilySearch link, and supersede the old file. Check this even when the story text itself doesn't change.
- Story: change only what the new evidence changes (keep the facts and the citation markers as fh-write-story describes). New context lookups must be cited as `C<n>` context sources. Update `written`, `header_line` and `footer` ("rev. N", e.g. "18 Nov 2026 (rev. 8)"; never "revised N times") and the open questions.

## 3. Supersede, rebuild, save

1. List `<person folder>/Superseded/` and pick the next free suffix for today: `(YYYY-MM-DD)`, then `b`, `c`… Never overwrite.
2. Move the current log and story .docx/.pdf (and the People list .xlsx, if it changes) into `<person folder>/Superseded/` with the suffixed names. Work on the files in place in the Genealogy folder; do not copy them anywhere else first.
3. Save the updated JSON to `<person folder>/json_data/data_<Full Name>.json`.
4. Rebuild with the project scripts, run from `Genealogy/_tools` (`<person folder>` here is `../Family Research Logs/<Surname> Family/<Full Name> <PID>`; these commands are complete, so don't open the scripts):
   - `python3 refill.py base/Ancestor_Research_Log_TEMPLATE.docx "<json>" "<person folder>/<log>.docx"`
   - `python3 story.py "<person folder>/<log>.docx" "<json>" "<person folder>/<story>"` (only if a story exists)
   - `python3 topdf.py "<person folder>/<log>.docx" "<person folder>/<story>.docx"` (leave out the story if there is none)
   - `python3 tracker.py ../_AAResearch_Tracker.xlsx "<json>"`
5. Don't make Markdown (.md) copies unless the user asks for them.

**Renaming the person** (only after a yes in step 6a). Do this before steps 1–4 above, so the rebuilt files get the new name:
- Rename the person folder to `<New Full Name> <PID>` in the same "<Surname> Family" folder (a new surname means the matching "<Surname> Family" folder, reused if it exists), and the data file to `json_data/data_<New Full Name>.json`.
- In the JSON change `name`, `display`, `file` ("Log_<New Full Name>, <years>"), the Ancestor Name row in `identification`, `header_line`, `footer`, and `tracker_entry` Name, Log file and Folder. If there is a story: its `file`, `title_line` ("Life of <New Full Name>, <years>"), `header_line` and `footer`, and the first full mention of the person in the opening paragraph. Leave later short mentions ("Norman") alone. Add a "Changes since the first log" line: "Renamed from <old> to <new> to match FamilySearch".
- Move the old Log_, Story_ and People list files to Superseded with the date suffix; the rebuild then writes them under the new name. Rename the People list to `People in <New Full Name> <birth year> story.xlsx` and change the person's own row.
- Tracker: `tracker.py` matches the row by PID; check afterwards that Name, Log file and Folder show the new name and that no second row was added.
- Other people's People lists: change the Name cell in every `People in … story.xlsx` row with this PID (supersede each old file first). Do not rebuild other people's logs or stories: an uploaded one is final, and the PID keeps the tags right.
6. Send the log PDF (and the story PDF, if it changed) with SendUserFile.

## 4. Report (short)

- What the user fixed (one line per item).
- Anything new or newly wrong, such as a re-attached wrong source or new evidence in a Memory. Give its ID and when it was attached.
- What's still outstanding (it's in the log's Tree Actions), or "no tree actions outstanding" plus the records that would advance the research.
- Whether the story's content changed or only its date line, and whether the People list was updated with new PIDs.
- The Superseded suffix used.

Don't offer to upload or replace the log in FamilySearch Memories: the user uploads logs from the app. End the tracker Status with "Log not uploaded", unless the log is already a Memory: then leave the upload as it is (an uploaded log is final and is never marked out of date or replaced unless the user asks). After tracker.py, run from Genealogy/_tools `python3 upload_status.py <PID> log rebuilt` (and `python3 upload_status.py <PID> story rebuilt` if the story was rebuilt). For a log or story that is already uploaded, these keep the upload date. Never put the upload columns in `tracker_entry`. Use the upload-log-memory skill only if the user asks for it.
