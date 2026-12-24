# Changelog

What changed in each release of fh-research-kit. The newest release is at the top.
Download any release from the [Releases page](https://github.com/maxwellar52/fh-research-kit/releases).

## v1.17 (2026-12-24)

- **Delete a person who isn't in your line.** In FH Research Builder, right-click someone in the people list and choose Delete Person. It works only for people in "XXNot in my line". The app asks first, then moves their folder to the Trash (Recycle Bin on Windows) and takes their row out of the tracker, after backing it up. Nothing in FamilySearch changes. It works only on the main computer, not on a USB drive.
- **Delete a file.** Right-click a file under "Files in this folder" to move it to the person's Superseded folder. This is turned off once a story has been written or that file is uploaded.
- **Windows: requests are sent to Claude for you.** You confirm the Genealogy folder once on each computer. After that, the app sends each request itself.
- **Clearer same-name checks.** A look-alike profile no longer counts as a sign once it's shown to be a different person and nothing is mixed. Re-runs drop signs that are resolved, and logs no longer point to a deleted Same-Name Study.
- **Skills updated:** `fh-research-sources` and `rerun-ancestor-log`.
- **Not yet tested on Windows:** Delete Person.

## v1.16 (2026-12-21)

- **Several Claude sessions can share the tracker safely.** Scripts that change `_AAResearch_Tracker.xlsx` now take turns. These are `tracker.py`, `upload_status.py`, and `replace_pid.py` and `organize_folders.py` with `--apply`. Each one holds a lock (a hidden `.lock__AAResearch_Tracker.xlsx` beside the tracker) from reading the tracker until it has saved it, and the others wait. Without the lock, two scripts saving at the same moment could lose a change or even leave the tracker unreadable. A lock left behind by a script that crashed is cleared by itself.
- **New script:** `tracker_lock.py`. The app build includes it.

## v1.15 (2026-12-21)

- **FH Research Builder on Windows opens Claude for you.** Clicking a request opens a new Claude session with your Genealogy folder and the request filled in. Confirm the folder, then press Enter to send it. If the request is too long for a Windows link, the app asks you to paste it instead. The Mac app works as before.
- **Fixed on Windows: the tracker could be left open.** The app now closes the tracker after reading it, so `tracker.py` can save changes.
- **Fixed on Windows: `replace_pid.py`** no longer uses a date format that Windows doesn't accept.
- **The app's README.txt** explains the new steps on Windows.

## v1.14 (2026-12-21)

- **Cleanup always deletes superseded Word copies of reports.** Logs, stories, Family Evaluations and Same-Name Studies are kept as PDF only, so `cleanup_superseded.py` (and the app's Cleanup Dry Run and Cleanup Final) now always deletes a superseded Word copy of one of them ("Log_", "Story_", "Family Evaluation_" or "Same-Name Study_" ... .docx). Their PDF copies are kept as before, the latest of each.
- **FH Research Builder on a USB drive:** the archive is never kept on a USB copy, so the Show Archive tab is greyed out and can't be opened, and the Archive button stays hidden. If Show Archive was open, the app goes back to the Builder.
- **Guides:** the install guide (Revision 39) says superseded Word copies of logs, stories and reports are always deleted.

## v1.13 (2026-12-20)

- **PDF only.** Logs, stories, Family Evaluations and Same-Name Studies are now kept as PDF only, the format FamilySearch Memories takes. The scripts still build a Word file as a step, then `topdf.py --pdf-only` (or `evaluate.py --pdf-only`) makes the PDF and deletes the Word file. If no PDF can be made, the Word file is kept. Everything can be rebuilt from the data files.
- **`story.py` no longer needs the log's Word file.** When there is none, it builds a temporary one from the data file to copy the log's look, then deletes it. In FH Research Builder, Rebuild Story no longer stops when the log's Word file is missing.
- **Tracker names the PDF.** `tracker.py` writes the .pdf name in the "Log file" and "Superseded copy" columns, even when an older data file says .docx.
- **FH Research Builder** keeps only the PDF when you click Rebuild Research, Rebuild Story, Rebuild Evaluation or Rebuild Study.
- **Skills updated** to match: `fh-build-log`, `fh-write-story`, `rerun-ancestor-log`, `fh-family-evaluation`, `fh-same-name-study` and `upload-log-memory`.
- **Fixed: `regroup_sources.py` was missing from the kit.** The skills that sort a log's sources by person use it; it is now included.
- **Guides:** the install guide (Revision 38), the Quick Start Guide and both READMEs describe PDF-only and the FamilySearch reading choice. The install guide's scripts table lists `regroup_sources.py`, `organize_folders.py` and `make_icon.py`.

## v1.12 (2026-12-20)

- **FamilySearch reading: Data set or Click.** FH Research Builder's Builder tab has a new "FamilySearch reading" choice, saved in `_tools/fs_settings.json` and added to every Research, Rerun, Evaluate Family and Same-Name Study request. Click (the default) clicks each source and reads its panel, as before. Data set has `fs_sources_helper.js` read all of a person's sources at once from FamilySearch's own data service, from inside the open page, with each indexed record in full (everyone in it, with ages, relationships and register references) and no 22-source limit. Use Data set only if FamilySearch has told you reading this way is acceptable for you. If a request is refused, the helper clicks instead and says why. Nothing is ever written back to FamilySearch except the Final Note.
- **Steadier source reading.** The helper is started without waiting on it and read back about 10 seconds later, so long runs no longer time out. In click mode, people with more than 22 sources are read in batches of 22.
- **Skills updated** to match: `fh-research-sources`, `rerun-ancestor-log`, `fh-family-evaluation` and `fh-same-name-study`.
- **`match_sources.py`** recognises older RecordSeek links (FreeBMD by name and the old Ancestry image viewer), so more attached sources match by record ID.
- **`refill.py`:** once a Same-Name Study is made and its tree actions are done, the log's Same-Name Check says the mix-up is resolved and names the study.
- **Guides:** the install guide describes the FamilySearch reading choice. The app's README.txt lists the Same-Name Study and Rebuild Study buttons and says when Evaluate Family and Same-Name Study show.

## v1.11 (2026-12-19)

- **Same-Name Study.** A new skill, `fh-same-name-study`, tells apart people of the same name who are mixed together in FamilySearch: two marriages that overlap, two different fathers named, or two households in one census. It compares them side by side, assigns every record and tree profile to the right person, and builds a landscape Same-Name Study with `evaluate.py`. FH Research Builder has a Same-Name Study button and a Rebuild Study button.
- **Same-Name Check in every research run.** `fh-research-sources` and `rerun-ancestor-log` now check every person for signs of a namesake. The log shows the result just after its summary, either a shaded warning recommending a study or one plain line when no signs were found. When there are signs, the log's Sources table is grouped by person.
- **Grouped by person.** When namesakes are involved, the Family Evaluation's GRO table and the study's records and profiles are grouped by person (A = your person, then B, C …), so the log, study and evaluation agree.
- **Fewer buttons when they don't apply.** In FH Research Builder, Evaluate Family shows only for a person whose research lists children, and Same-Name Study only when the research found same-name signs. Either one also shows when the person already has that report.
- **`upload_status.py`** has a read-only `show` option that prints one upload column without changing anything.
- **Guides** (install guide Revision 35 and Quick Start Guide) describe the Same-Name Study and when each button shows, and list Rebuild Study.

## v1.10 (2026-12-18)

- **Guides cover the Tools button.** The install guide (Revision 34) describes the Tools button in FH Research Builder: Cleanup Dry Run, Cleanup Final, the progress window, and that both run only on the main computer. Its section on `cleanup_superseded.py` now explains that the latest copy of each file is kept, along with two weeks of tracker backups, and the `--guides` option is gone. The scripts table matches.
- **Quick Start Guide** and the app's **README.txt** mention the Tools button.

## v1.9 (2026-12-18)

- **Tools menu in FH Research Builder.** A new Tools button, right of Statistics, has Cleanup Dry Run (lists what would be deleted, deletes nothing) and Cleanup Final (deletes after a warning). Both show a progress window with the full list. They run only on the main computer, never on a copy on a USB drive.
- **Superseded cleanup keeps one backup per file.** `cleanup_superseded.py` now keeps the latest copy of each file in every Superseded folder and deletes older copies, so there is always a previous version to go back to. A copy whose name says it is broken ("emptied by failed save") is never the one kept. The `--guides` option is no longer needed.
- **Tracker history.** `tracker.py` and `upload_status.py` copy the tracker to `_tools/Superseded` before every save. The cleanup keeps every tracker backup from today and yesterday, plus the last good one of each day for 14 days.
- **build_app.py** packs the cleanup script into the app.

## v1.8 (2026-12-18)

- **Guides brought up to date.** The install guide (Revision 33) and the Quick Start Guide now cover all nine skills, including `upload-final-note`; the app's four tabs (Builder, Upload Status, Show Archive and Statistics); Archive and Restore; the Show rebuild tools tick box; the Upload Log, Upload Story and Upload Final Note buttons; and the Research in Claude countries screen, with Australia. They also describe the current order: a log build stops there, and you upload the log and ask for the story when you're ready.
- **README:** adds the `upload-final-note` skill and its install line, Australia, and the current steps. The upload skills now ask whether a living person's Memory should be Public or Private, instead of refusing it.
- **App README.txt** describes the four tabs, the upload buttons and Archive.
- **upload-log-memory** runs only when you ask, from the app's Upload Log button or a request in chat. fh-build-log and rerun-ancestor-log never offer it.

## v1.7 (2026-12-17)

- **FH Research Builder:** the "Upload Final Note" button is no longer cut off at the default window size. If the window is too narrow for it, it moves to a line under the "Ask Claude to:" row.
- **fh-research-sources:** adds Lancashire OPC (lan-opc.org.uk), free Lancashire parish registers. It is searched only when the person or their family lived in Lancashire.

## v1.6 (2026-12-17)

- **Upload Final Note is on the Builder.** The button now sits at the end of the Builder's "Ask Claude to:" row. It shows when the chosen person's log and story are both uploaded and their Final Note isn't added yet. Before, it was on the Upload Status tab. The `upload-final-note` skill is updated to match.
- **No more cut-off button.** When Upload Final Note appears, the Builder makes room for the whole row. It takes spare space from the people list first, then widens the window if needed, never past the edge of the screen.

## v1.5 (2026-12-16)

- **Archive.** People whose work is finished can be moved out of the Genealogy folder with the new Archive button (top right). It shows once a person's log and story are both uploaded and their Final Note is added. People in "XXNot in my line" can be archived at any time. The archive is `Genealogy Archive/Family Research Logs` beside the Genealogy folder, and it is never copied to a USB drive. A new **Show Archive** tab lists archived people, with Open Folder, Open in FS and Restore. The skills and `final_note.py` look in the archive when a person isn't in Family Research Logs, and they ask you to Restore the person before working on them.
- **Final Note Uploaded Today** button on the Upload Status tab, for a Final Note you added in FamilySearch yourself.
- **Upload Status filters:** "My family" and "My spouse's family". The Upload Stats tab is now called **Statistics**.
- **Rebuild buttons** are hidden unless you tick "Show rebuild tools".
- **Merged PIDs.** The new `replace_pid.py` puts the surviving PID in place of a merged one in every data file, People list, folder name and the tracker. The `rerun-ancestor-log` skill runs it.
- **Married women** are searched under both their maiden and married names on every site, plus once under the husband's name for household records.
- **Safer tracker saving.** The tracker is saved to a temporary copy first, so a failed save can no longer leave it empty. `build_app.py` won't rebuild while the app is open.
- **Word PDFs on a Mac** no longer bring up Word's "Grant File Access" window.

## v1.4 (2026-12-11)

- **Australia added to the research sites.** Australia now has nationwide lists (Trove, Ryerson Index, Findmypast Australia, Ancestry), war and immigration lists (National Archives of Australia, Australian War Memorial), and a page in the app for choosing which states' and territories' records to search. The `fh-research-sources` skill searches only the states you pick.
- **Countries in alphabetical order** on the app's Research in Claude screen.
- **The app chooses the person you sent to Claude.** After Research in Claude, the Builder selects that person as soon as Claude makes their folder.
- **Stories only when you ask.** `fh-write-story` no longer asks Yes/No at the end of a log build. You write a story from the app's Write Story button, or by asking for it, after you've reviewed the log.
- **Name check on re-runs.** If FamilySearch now gives the person a different name, `rerun-ancestor-log` asks before renaming their folder, files, tracker row and People lists.
- **Log builds** fall back to the sample log if the blank template fails, and never save to a Windows computer's own folders.

## v1.3 (2026-12-09)

- **Research in Claude screen in the app.** Tick the countries to search and the app shows one combined "Web sites to search" list for them. You can untick sites or add your own. The `fh-research-sources` skill then uses those choices and doesn't ask about countries or sites again.
- **Shared FamilySearch records.** A FamilySearch indexed record that names more than one person (a marriage index with both partners, a census or 1939 household, a baptism with child and parents) is one record. When it's attached from one person's entry, it counts as attached for everyone in it. `match_sources.py` now marks these as attached instead of flagging the wrong entry. The research, build-log, family-evaluation and re-run skills now cite these records correctly and never suggest detaching them.
- **Guides.** The install guide and Quick Start Guide are updated.

## v1.2 (2026-12-09)

- **Shared RecordSeek records.** RecordSeek can attach one record to everyone named in it (a household, a couple, or a child and parents). The source helper now reads each source's Notes (clicking MORE first), and `match_sources.py` checks whether the person is named in them, so a record filed under a spouse's or parent's name is no longer flagged as the wrong person. The research, build-log, re-run and story skills explain how to cite these records.
- **Family Evaluations, once uploaded, are final.** Like logs and stories, a rebuilt evaluation keeps its upload date. "Out of date" is gone from `upload_status.py` and the app.
- **Upload Status tab.** A new "Work completed" row counts people whose log and story are both uploaded. The "✓ Uploaded" counts take the row colours (blue for logs, yellow for stories, green for work completed). New filters: "Everyone I'm related to", "Everyone I'm not related to" and "No log and no story".
- **The app's People list** stays readable in dark mode.
- **README:** the first line now says genealogy.

## v1.1 (2026-12-07)

- **New skill: upload-final-note.** It adds an Alert Note in FamilySearch that points readers to the person's Research Log and Story Memories. It's added once, after both the log and the story are uploaded. `final_note.py` builds the note.
- **Upload Status tab in the app.** It tracks whether each person's log, story and Family Evaluation are uploaded, and when the Final Note was added. You set these with the new `upload_status.py`.
- **Starter tracker updated.** A "Story date" column replaces Story (Y/N), and there are new "Log uploaded", "Story uploaded", "Evaluation uploaded" and "Final Note" columns.
- **Safer rebuilds.** Logs and stories already uploaded to FamilySearch are treated as final. They're never marked out of date or offered for upload again.
- **Story Memory skills.** Uploading and replacing story Memories keeps the existing tags and adds anyone new from the People list.
- **Family Evaluation.** It now checks first that it is being run on the head of a family.
- **"Open in FS" uses Chrome only.**
- **New `cleanup_superseded.py`.** It clears out old guide drafts from Superseded and keeps everything else.
- **Guides.** The install guide and Quick Start Guide are updated.
- Smaller fixes to all the research, log, story and upload skills, `tracker.py` and `rename_all.py`.

## v1.0 (2026-12-03)

First release: eight Claude skills (research sources, build log, write story, family evaluation, re-run log, upload story, replace story, upload log), the starter folder with scripts, blank log template, empty tracker, starter `CLAUDE.md` and fictional example, the FH Research Builder app builder for Mac and Windows, and the Quick Start and install guides.
