---
name: "fh-same-name-study"
description: "Tell apart people of the same name who are mixed together in FamilySearch (overlapping marriages, two fathers named, two households in one census): compare them side by side in a matrix, assign every record and tree profile to the right person, and build a Same-Name Study. Use for \"make a same-name study\"."
---

# Fh Same-Name Study: tell apart people of the same name

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use Claude in Chrome for the FamilySearch and GRO work, and Bash for the build. Never edit FamilySearch: suggest changes only, and the user makes them. Rate every conclusion **Proven**, **Probable** or **Possible**. Flag open questions instead of stating them as fact.

A Same-Name Study is for one of the user's people (the **target**, person A) whose tree profile carries records, spouses or children of other people with the same name, born in the same place and years. It puts the people side by side (A, B, C …) and says which records and profiles belong to whom. It does not replace the target's research log or a Family Evaluation: the log stays about the target, an evaluation checks one couple's children, and the study sorts out the namesakes.

## Step 0: check the setup first

1. Claude in Chrome tools (`mcp__claude-in-chrome__*`) are available. Load them in one ToolSearch call, including `javascript_tool`, `get_page_text`, `find`, `browser_batch` and `tabs_close_mcp`.
2. The Genealogy folder is reachable, with `_tools/evaluate.py`, `_tools/fs_sources_helper.js` and `_AAResearch_Tracker.xlsx` in its root (the `genealogy_root` folder named in `genealogy_config.json`).
3. The target has a folder in `Family Research Logs/<Surname> Family/<Full Name> <PID>/` with `json_data/data_<Full Name>.json`. If not, stop and ask the user to research the person first (the app's Research in Claude). If the folder is in the archive (`Genealogy Archive/Family Research Logs/…`), stop and ask the user to Restore them on the app's Show Archive tab.

If anything is missing, stop and tell the user in two lines what is missing.

## Steps

### 1. Start from what is already known

Read the target's `data_<Full Name>.json` and, if present, `evaldata_*.json` and an earlier `studydata_*.json` in the same `json_data` folder. Reuse their sources, searches and GRO results with their access dates; don't search again for what is already there. On a re-run, show what changed.

### 2. Find the other people

Open the target's FamilySearch Details, Sources and Hints tabs (read sources with `fs_sources_helper.js`, as in the fh-family-evaluation skill, in the reading method the request names (data set or click; see that skill's Reading method).). Collect every sign of a second person:

- marriages or censuses that overlap in time (two wives alive at once, two households in the same census);
- different fathers named in marriage or baptism records;
- ages and birthplaces that don't fit one life;
- Possible Duplicate hints, record hints already attached to someone else ("Attached in Tree to"), and profiles found by a FamilySearch Family Tree search on the name, birthplace and years ±5.

Open each candidate profile and read its vitals, parents, spouses, children and sources. Give each distinct person a letter: **A is always the target**, then B, C … in order of birth. Several profiles can be one person (duplicates), and one profile can hold several people (mixed): record both.

### 3. Separate them with deciding clues

For each person, build a life line: parents, baptism, each census, each marriage and spouse, children, death, burial. The clues that usually decide are:

- **Father's name** in marriage and baptism records.
- **Mother's maiden name in the GRO birth index** (England and Wales): search the surname with each wife's maiden name, years ±2 around every five years of the marriage, both sexes, and note the registration district. One wife's children cluster in one district. Search the children by forename too, because index spellings vary. Signed in already; never enter a password.
- **Age at death in the GRO death index**, which ties a death to a birth year.
- **Places and districts** (which registration district each family's events fall in), occupations and household members (a sister, a stepchild, a son who appears in two censuses).

Use the GRO form by setting the year and range first (it reloads the page), then the other fields; a page script may post the form with `fetch` and read the result rows, run in the background if it takes over 40 seconds. GRO entries have no permanent link: cite the search page URL and the reference ("1872 Dec qtr, Wigan 8C/45").

### 4. Assign every record and profile

- **Record assignments**: every record on any of the profiles, plus new ones found, gets one row: the record (citation title with its full URL), which person it belongs to, the deciding clue, the profile it is on now (PID), and the action (keep, move to PID, attach to PID, detach). Shared household records stay with everyone they name.
- **Tree profiles**: every PID involved (the people, their spouses and children where they are mixed or duplicated): its name and years in the tree, which person it is, and the action (keep, merge into PID, move records, not a match, check).

### 5. Write the data file

Save `json_data/studydata_<Full Name>.json` in the target's folder. The fields (read by `evaluate.py`; a `matrix` makes it build a study, landscape):

- `file`: "Same-Name Study_<Name as in records>, <place> <first birth year>–<last birth year>", e.g. "Same-Name Study_John Smith, Wigan 1840–1846".
- `header_line`: "<Full Name> <years> (<PID>) and other men/women named <Name>   •   <place>, born <years>   •   studied <date>"
- `summary`: who the people are, how many profiles, the main finding, and how sure. End with "No tree changes were made."
- `footer`: "<Full Name> • <PID> • Same-Name Study <date>" (re-runs: add "(re-run N)").
- `people`: [[key, label], …], e.g. ["A", "MY JOHN – son of William Smith"]. Mark the target "MY …".
- `matrix`: [[row label, cell for A, cell for B, …], …]. Rows in this order, leaving out any that are empty for everyone: Parents; Born / baptised; one row per census year (or a row for each decade group); 1st marriage; 2nd marriage (and more); Children (with mother's maiden name from GRO); Death; Burial; Tree profiles; Confidence. Keep cells short; cite sources by short title.
- `tell_apart`: one line per deciding clue ("Groom's father: William = A, James = B").
- `assignments`: [[Record (with URL), Belongs to, Deciding clue, Now on, Action, key], …]. **The user's relative first:** list the rows person by person, A first, then B, C …, then "?" (records that could belong to more than one, or to none). Inside A, put the records that stay (Keep) first, in date order, then the ones to bring in (Move to A, Attach); inside the others, Keep first, then Move or Attach. The last item, `key`, is the person's key (or "?"); `evaluate.py` adds a heading row for each person.
- `profiles`: [[PID, Name in tree, Is person, Action, key], …], in the same order: A's own profile and duplicates first, then A's wives, children and stepchildren, then B's, C's … and "?" last, each ending with its key.
- `checks` (optional): [{"heading", "paras", "table"}], e.g. the GRO results table.
- `searches`: [[Site / collection, Search terms, Result], …], including searches that found nothing.
- `tree_intro`, `tree_actions`: step-by-step FamilySearch fixes grouped by person (A first, then B, C …), each with a reason the user can paste; cite profiles as "FamilySearch Family Tree, Name (PID), URL". In A's group, put first what stays and comes in (merges into A's profile, records moved to A, fixes to A's facts and family), then what moves out (detaching other men's records, removing wrong spouses and children). A record moved from another man's profile to A goes in A's group, not his.
- A GRO table in `checks` is grouped by person in the same way (`"groups"`, A first; see the fh-family-evaluation skill).
- `unresolved`: the open questions.

Never add a married name in parentheses to any name. Every URL must be a full https link.

### 6. Build

1. If an earlier study is in the folder, first move its .pdf (and any older .docx or .md) into the folder's `Superseded/` with the date added, for example "Same-Name Study_John Smith, Wigan 1840–1846 (2026-12-01).pdf".
2. From the target's folder, run (the command is complete):

```
python3 ../../../_tools/evaluate.py "json_data/studydata_<Full Name>.json" "<file>" --pdf-only
```

This writes the .pdf and deletes the .docx it was made from (studies are kept as PDF only).

If it reports "PDF NOT MADE" (the .docx is then kept), run `python3 ../../../_tools/topdf.py "<file>.docx" --pdf-only`. Add `--md` only if the user asks for a Markdown copy.

3. The study is not listed in the tracker (the app finds it from the "Same-Name Study_" file in the folder). Don't run tracker.py or upload_status.py for the study itself (step 7 does them for the log).

### 7. Point the log to the study and group its sources

The target's research log carries a Same-Name Check warning (`same_name_check` in the data file) that asks for a study. Once the study is built, make the log name it instead, but only if the log is not yet in FamilySearch Memories:

1. From `Genealogy/_tools`, run `python3 upload_status.py <PID> log show`. If it prints a date, the log is uploaded and final: leave the log and data file alone, and tell the user the log's warning still says "Consider a Same-Name Study" and will name the study at the next re-run.
2. Otherwise, in `json_data/data_<Full Name>.json`, set `same_name_check.study` to the study's file name (no extension). If the data file has no `same_name_check` yet (an older log), add one: `checked` today and `signs` from the study's evidence (one short line each). Set `same_name_check.people` to the study's `people` (same keys and labels), and give every log source a 7th item: the key of the person the study assigns it to, or "?" if the study leaves it open. Change nothing else.
   Then, from `Genealogy/_tools`, run `python3 regroup_sources.py "<json>" --also "<studydata json>"` (dry run), then the same with `--apply`. It sorts the log's sources by person, renumbers them and changes every S reference in both files. If it says the study data changed, rebuild the study (step 6's build command, after moving the copy just built to `Superseded/` with the date added).
3. Move the current log .pdf (and any older .docx) into the person's `Superseded/` with the date added (b, c … for more on the same day), then rebuild from `Genealogy/_tools`:
   - `python3 refill.py base/Ancestor_Research_Log_TEMPLATE.docx "<json>" "../<person folder>/<log>.docx"`
   - `python3 topdf.py "../<person folder>/<log>.docx" --pdf-only`
   - `python3 tracker.py ../_AAResearch_Tracker.xlsx "<json>"` (set `tracker_entry` "Log file" to the log .pdf and "Superseded copy" to the moved log .pdf first)
   - `python3 upload_status.py <PID> log rebuilt`
4. Say in one line that the log's warning now names the study and its sources are grouped by person.

### 8. Finish

- Send the PDF with SendUserFile, and close the Chrome tabs you opened.
- In chat, show the people matrix in short form, the top tree actions (merges and moves) and the open questions.
- If the target's research log disagrees with the study in its findings (a record assigned to the wrong person), say so and offer to rerun the log (rerun-ancestor-log) once the user has fixed FamilySearch.
- Offer research logs (fh-research-sources) for any other person in the study the user wants to follow up.
