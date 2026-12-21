---
name: "fh-build-log"
description: "Build or rebuild an ancestor's research log (PDF) from their saved data JSON in Claude Code, update the tracker and supersede older versions. Use for \"build the log\"."
---

# Family history: build the research log

Run this in Claude Code, opened in the Genealogy folder. Use the scripts in _tools. Do not write new scripts. Make minimal changes.

## Before building

1. Confirm the folder has _tools and _AAResearch_Tracker.xlsx in its root. If not, stop and ask the user.
2. Ignore the "._" files macOS leaves behind.

## Folder and file names

- Folder: Genealogy/Family Research Logs/<Surname> Family/<Full Name> <PID>/ (e.g. Genealogy/Family Research Logs/Smith Family/John Smith ABCD-123/). All family folders go in Family Research Logs, never at the top of Genealogy.
- If the relationship check found no relationship, use Genealogy/Family Research Logs/XXNot in my line/<Full Name> <PID>/ instead.
- **Archived people.** If the person's folder is not in Family Research Logs, look in the archive beside the Genealogy folder: `Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/` (only on the computer with the main copy). If it is there, stop and ask the user to restore them first (Restore on the app's Show Archive tab). Never make a second folder for them.
- Log file: Log_<Full Name>, <birth year>–<death year>. Example: Log_Mary Ann Smith, 1859–1925.
- Women: maiden (birth) name only. Never add a married name in parentheses, in any name, file name, heading, header, footer or Memory title.
- Unknown birth year: "abt 1874". No death year: "–present" for a living person, "–unknown" when unknown, "–abt <year>" when estimated. Never use "?" in a file name.
- Folder and JSON names use the same name (e.g. Ellen Brown).

## Build

1. Build with the scripts, running these from Genealogy/_tools (`<json>` is `../<person folder>/json_data/data_<Full Name>.json`, `<log>` is the file name without extension):
   - `python3 refill.py base/Ancestor_Research_Log_TEMPLATE.docx "<json>" "../<person folder>/<log>.docx"`
   - `python3 topdf.py "../<person folder>/<log>.docx" --pdf-only` (`--pdf-only` deletes the .docx once the PDF is made: logs, stories, evaluations and studies are kept as PDF only, and the Word file is rebuilt from the data file whenever it is needed)
   - `python3 tracker.py ../_AAResearch_Tracker.xlsx "<json>"` Don't open the scripts to learn their options; these commands are complete.
   Don't make a Markdown (.md) copy unless the user asks for one (then run `python3 makemd.py "<json>" "../Claude outputs/<log>.md"`).
2. Use portrait layout and these seven sections, in this order: Identification; Vital Events; Spouse(s); Child(ren); Sources; Research Notes; Tree Actions Suggested.
3. Same-Name Check: when the data file has `same_name_check`, refill.py shows it just after the summary (a shaded warning with each sign, or one plain line when no signs were found). When it also has `people`, the Sources table gets a shaded heading row for each person (A – My …, B …, ? – Not yet sorted), from each source's 7th item; the research has already sorted and renumbered the sources with regroup_sources.py. Nothing to do by hand.
4. Identification: if the person is living, add "LIVING – ask Public or Private before uploading to Memories".
5. Sources table: six columns, including "Attached in FS? (Y/N/D)". "Attached in FS?" answers one question: is this record already in FamilySearch? It is Y when the record is attached as a source to anyone in the user's tree (the target, a spouse, child or parent, living or deceased) or is a Memory on any of them. Write "Y" when it is on the target, "Y (on <Name> (<PID>))" when it is on another person, or "Y (Memory on <Name>)" when it is a Memory. Write N only when it is in FamilySearch nowhere. Never put a problem in this column (attached to the wrong person, not tagged, still to move): the column stays Y, and the problem goes in the source's Findings / Notes and in Tree Actions. A living person the user added is private to the user (profile, PID and sources), so their PID may appear in the log. Show the full clickable URL for every source, including ones already attached. **Duplicates (D).** When a source is attached to the person, from any site (FamilySearch, Ancestry, Findmypast or another), any other copy of the same record is a duplicate if it gives no new information (the same names, dates, places and reference). That includes a copy on another site and a second index entry for the same event on the same site. Mark the copy "D (duplicate of S<n>)", where S<n> is the attached source (the FamilySearch one if more than one copy is attached), keep its URL and citation, and write "Same entry as S<n>; no new information." in its notes. D goes in the column even when the copy is also attached with RecordSeek. If the copy adds anything (a different reading of a date or name, a full name, an address, the registration district, a household member the attached source leaves out), it is not a duplicate: mark it Y or N as usual and say in its notes what it adds. Never leave a copy as N with "duplicate" or "same entry" in its notes: it is either D or, if it adds something, Y or N with what it adds.
   **Shared FamilySearch records.** A FamilySearch indexed record that names more than one person (a marriage index with both partners, a census or 1939 household, a baptism with child and parents) is one record: attaching it from one person's entry attaches it to everyone in it who is in the tree. So on the husband it can open at the wife's entry (for example "Mary Smith, England and Wales, Marriage Registration Index" on her husband John, with John listed under Spouses), and that is correct. Mark the log source Y, say "Shared record: attached as <other person>'s entry, which lists <target> as <role>", and never suggest detaching it or attaching the target's own entry instead. `match_sources.py` counts it as attached.

   **Shared records (RecordSeek).** RecordSeek can attach one record to every person named in it (a household, a couple, a child and parents). A source whose "Name" field or title is another person is still correctly attached when its Notes name the target (Spouse, Household Members, Father, Mother, Child…, a woman under her married name too). Mark it Y, say in its notes "Shared household record: <main person>'s entry; its Notes name <target> as <role>", and never suggest detaching it as the wrong person; at most suggest tagging it. Only a record that does not name the target at all is a wrong attachment.
6. GRO entries have no permanent link. If FamilySearch already holds the GRO entry, put the GRO reference in the notes of the matching index source and write where it appears, e.g. "Y (also quoted in the Birth reason)". If FamilySearch has no reference, list the GRO search as its own source, mark it "N – search GRO" and add a Tree Action to record it.
7. Research Notes: include a Searches performed block.
8. Tree Actions: give step-by-step FamilySearch fixes. When people of the same name are mixed in, put the target's first: merges into the target's profile, records moved to them and fixes to their facts and family; then what moves out (other men's records, wrong spouses and children); then fixes to the other men's own profiles. In Spouse(s) and Child(ren), list the target's own family first and wrongly attached people last. Each URL gets a short citation before it, e.g. "Utah, U.S., Select Marriage Records, 1860-1944, <URL>". Tree profiles: "FamilySearch Family Tree, Name (PID), URL". Find a Grave: "Find a Grave, memorial <no.>, Name, URL".

## Superseded and the tracker

- Before replacing a log, story or People list, move the old .pdf (and any older .docx) or .xlsx into the person's folder's Superseded/ subfolder and add the date to its name, e.g. "Log_Ellen Brown, 1890–1987 (2026-11-16).pdf". Use b, c, d for more versions on the same day.
- Update _AAResearch_Tracker.xlsx for every new or replaced log. There is only one tracker, in the root. If one is found in a subfolder, move it to that folder's Superseded/ and report it.
- Upload columns: after tracker.py, run from Genealogy/_tools `python3 upload_status.py <PID> log rebuilt`. It sets "Log uploaded" to "No" if the log was never uploaded. If an older log is already a Memory, it keeps that upload date: once uploaded, a log is final and is never marked out of date. Never put "Log uploaded", "Story uploaded" or "Evaluation uploaded" in `tracker_entry`.
- Columns: Log file (the log PDF, e.g. "Log_Ellen Brown, 1890–1987.pdf"); Superseded copy (the moved log PDF, e.g. "Superseded/Log_Ellen Brown, 1890–1987 (2026-11-16).pdf"); Folder (full path from Genealogy, e.g. Genealogy/Family Research Logs/Brown Family/Thomas Brown WXYZ-456); In my line? (Direct ancestor / Relative (relationship) / By marriage (relationship) / Not Related / Not checked (reason)); Story date (the date the current story was made, e.g. "3 Dec 2026"; empty if there is no story). The tracker has no Family Evaluation or Evaluation date columns: evaluations are found from their files, and only "Evaluation uploaded" is kept.

## Older files

- _tools/rename_all.py renames older Ancestor_Research_Log_ and Ancestor_Story_ files to the Log_ and Story_ style. Always run a dry run first, show the result, and run --apply only after the user agrees.

## Finish

Tell the user the log is built and the tracker is updated (the log is recorded on the person's row). Don't offer to upload the log to FamilySearch Memories: the user uploads logs from the app. Add "Log not uploaded" to the tracker Status, and run `python3 upload_status.py <PID> log rebuilt`. Use the upload-log-memory skill only if the user asks for it.

Stop there. Do not ask whether to write the story, and do not offer it: the user reviews the log, fixes FamilySearch and re-runs the research first, then starts the story personally (the app's Write Story button, or "write the story for <Full Name>"). Leave "Story date" empty in the tracker and add no story note to the log.