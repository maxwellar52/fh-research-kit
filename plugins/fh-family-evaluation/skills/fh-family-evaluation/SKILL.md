---
name: "fh-family-evaluation"
description: "Check a FamilySearch couple and all their children for wrong children, duplicates, grandchildren or mixed families, using sources, census and the GRO index, and build a Family Evaluation. Use for \"evaluate this family\"."
---

# Fh Family Evaluation: check a couple and their children

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use Claude in Chrome for the FamilySearch and GRO work, and Bash for the build. Never edit FamilySearch: suggest changes only, and the user makes them. Rate every conclusion **Proven**, **Probable** or **Possible**. Flag open questions instead of stating them as fact.

## Step 0: check the setup first

1. Claude in Chrome tools (`mcp__claude-in-chrome__*`) are available. Load them in one ToolSearch call, including `javascript_tool`, `get_page_text`, `find`, `form_input` and `browser_batch`.
2. The Genealogy folder is reachable, with `_tools/evaluate.py`, `_tools/base/Ancestor_Research_Log_TEMPLATE.docx` and `_AAResearch_Tracker.xlsx` in its root (the `genealogy_root` folder named in `genealogy_config.json`).

If either is missing, stop and tell the user in two lines what is missing.

## Inputs

- The FamilySearch PID of the head of the family (see step 1). The user may paste a tree link or the person card.
- What the user suspects, if they say (for example "one or two families mixed").

## Steps

### 1. Check who heads the family (always first)

An evaluation is run only on the **head of a family**, and covers that family's couple and all their children. Open the person's page and look at their Family Members section before anything else:

- **The husband or father heads the family.** If the user gave the wife's or mother's PID and a husband is listed with her and the children, tell the user in one line that the evaluation goes on him (name and PID) and run it on him.
- **The mother heads the family only when no father is listed** with her children. Then run it on her, for her and her children. If she has children with a husband and other children with no father listed, the husband heads his family; her children with no father form her own family, evaluated on her. Ask the user which family they mean if that isn't clear.
- **A child is never evaluated on their own.** Their place is checked inside their parents' evaluation. A child can be evaluated only as the head of their own family: a son with a wife and children, or a daughter with children and no husband listed, as above.
- **Stop if the person heads no family**: no children listed (a couple with no children, or a single person). Tell the user in one or two lines why, and who the head of the family they belong to is, with the PID, so they can evaluate that family instead.
- If a man has children with more than one wife, each wife and her children is a separate family. Ask the user which one, unless they said.

In the steps below, "the father" means the head of the family. When the mother is the head, use her name, PID and folder wherever the father's are named, and leave out the second spouse: the header line is "<Mother> <years> (<PID>) and her children   •   evaluated <date>", the footer "<Mother> • <PID> • Family Evaluation <date>" and the file name "Family Evaluation_<Mother Full Name> and her children".

### 2. Read the family

Open `https://www.familysearch.org/en/tree/person/details/<PID>` and read it with `get_page_text`. Record:

- the couple: names, PIDs, dates, places and the marriage;
- every child: name, years and PID, in tree order;
- the couple's parents, and any second set of parents shown on a child;
- "Foster", "Guardianship" or "Preferred" labels, which show non-biological links already set.

### 3. Read every attached source

Do this for the father, the mother and **every** child. Read them with `fs_sources_helper.js`.

**Reading method: data set or click.** The request names it: "(FamilySearch reading: data set)" or "(FamilySearch reading: click)". If it doesn't, read `Genealogy/_tools/fs_settings.json` (`"fs_read": "dataset"` or `"click"`; no file means click). Before starting the helper on a page, run `localStorage.__xmode='dataset'` (or `'click'`) in `javascript_tool`; it stays set until changed. In data-set mode the helper reads every attached source at once from FamilySearch's own data service (the /service/ and /platform/ requests the FamilySearch site makes for itself), from inside the open page, in seconds and with no 22-source limit. For the full record details it takes the sign-in token from the page's own session cookie, inside the page, and sends it only to familysearch.org with its read requests. Never show, copy, save or print the token, and make no FamilySearch data requests outside the helper. Use data-set mode only if FamilySearch has told you that reading this way is acceptable for you (otherwise choose Click in the app). Either way nothing is written back except the Final Note, so never add, edit, attach, detach or tag anything in FamilySearch. The helper's second output line says `MODE: data set` or `MODE: click`. `MODE: click (data set refused: …)` means a request was refused (signed out, a bot check, access withdrawn) and the helper clicked instead for that person: carry on, and say so in the searches row. Never try to get past a FamilySearch bot check; if refusals keep coming, tell the user they can choose Click in the app. Each indexed FamilySearch record's line has "Record person:", "Record:" (register references such as piece/folio or volume/page) and "Other People on This Record:" (everyone in it, with ages, birthplaces, occupations and relationships), and its IDS list everyone's record IDs, as in click mode. A record that is gone shows "Record details: not found (404)".

Once per session, run the whole of `Genealogy/_tools/fs_sources_helper.js` in `javascript_tool` on any familysearch.org page. It saves the helper in the site's localStorage, where it stays across pages.

Then, for each person:

1. `navigate` to `https://www.familysearch.org/en/tree/person/details/<PID>`, on its own;
2. in one `browser_batch`: `javascript_tool` with `localStorage.__xmode='dataset'` (or `'click'`, see Reading method); `javascript_tool` with `(new (Object.getPrototypeOf(async function(){}).constructor)(localStorage.__x))(); 'started'` (start it, don't await it: in click mode a run takes 1 to 2 seconds a source and `javascript_tool` gives up after 45 seconds); `computer` wait 10 seconds (twice in click mode); `get_page_text`, which returns the vitals plus one compact line per source.
3. If the page has no `SOURCES(` line yet, it is still running: wait 10 seconds and read again. Never start it twice on one page (it answers "already running"). The helper waits for the page and each source panel to load by itself.

Do one person at a time. In data-set mode the helper reads all of a person's sources in one go. In click mode it reads the first 22. Check that its `SOURCES(n)` count matches the page (it says `n of N on the page` if not); untagged RecordSeek sources are marked `[RecordSeek]` and identified by their "Web Page (Link to the Record)" link. In click mode, for a person with more (often the father), save that result, `navigate` to the page again, run `localStorage.__xstart='22'` in `javascript_tool`, then start the helper the same way for the next batch (numbered from 22); then '44' and so on. Its `SOURCES(…)` line says when there are more. `javascript_tool` output is cut off at about 1,000 characters, so always write long text into `<main>` and read it back with `get_page_text`. Each RecordSeek source line also carries `NOTES:` (the Ancestry text). RecordSeek can attach one record to everyone named in it, so a source whose "Name" is a parent, sibling or spouse is correctly attached to this person when its Notes name them: never count it as a wrong attachment or mixed family on its title alone.

### 4. Test each child

For every child, ask these questions:

- **Census fit.** Is the child in the couple's household, with the right relationship ("son"/"daughter", not "granddaughter", "nephew" or "visitor") and an age that fits? Census indexes put grandchildren and others under "Other People on This Record". Read the relationship.
- **Parents named.** Do baptism, marriage and death records name this father and mother? Remember a late baptism: several older children baptised on one day.
- **Mother's age.** Was the mother between about 15 and 50 at the birth? A child born to a mother of 47 or more, living with an unmarried older daughter, is often a grandchild.
- **Duplicates.** Two children with the same name: is one a duplicate (same baptism, no other records), or a namesake born after an earlier child died (check the burial)?
- **Mixed families.** Does any child have two sets of parents, or sources from another place, another spouse or another family (different birthplaces, different parents' names)? Check the merge history ("Latest Changes") for recent merges.
- **Wrong attachments.** Index lines with a different surname or spouse (for example a marriage index naming another spouse) are often attached by mistake. But a FamilySearch record that names both the person and their own spouse (or household) is one shared record: on the husband it may open at the wife's entry, and it is correctly attached to both. Never call that a wrong attachment.
- **Places.** Does the birth place match the census birthplace and the GRO district?

Give each child one verdict: **Proven child**, **Probable child**, **Possible child**, **Duplicate of #n**, **Grandchild**, **Belongs to another family**, or **Unsourced**.

### 5. Count the children (very important)

The 1911 census of England and Wales asks a married woman how many children were born alive, how many were still living and how many had died. The index does not show this, so ask the user to read it from the image: "What does the 1911 census say for children born alive, living and died?" Then check the tree against it:

- documented children + unsourced children = **born alive**?
- children with a death before April 1911 = **died**?
- If the tree has more children than the census, the extras are duplicates, grandchildren or another family's children.

For the United States, the 1900 and 1910 censuses ask the same question ("mother of how many children / number living").

### 6. Check the GRO index (England and Wales)

For any child without a birth or death record, search the GRO online index at https://www.gro.gov.uk/gro/content/certificates/indexes_search.asp. The user must already be signed in. Never enter a password.

- Births give the **mother's maiden name**. This proves the mother, and it often shows the real spelling of her surname.
- Deaths give the **age at death**, which links a death to a birth.
- Search surname + forename + sex + year ±1 or ±2, then filter the result rows to the family's district. For deaths, also search the surname alone with the district (no forename) to catch infants listed under another name.
- Form quirks: changing the year, the range or Birth/Death reloads the page and may clear text boxes. Set those dropdowns first, then type the surname and forename, then pick the sex, then click Search. Read the results with `javascript_tool` over `tr` rows: the name row plus the next row (the GRO reference).
- Write each reference as "1872 Dec qtr, Stoke upon Trent 6B/255". GRO entries have no permanent link, so record the search page URL.
- **Same-name families: group the GRO table by person.** When the head of the family's research log found same-name signs (`same_name_check.signs` in their `data_<Full Name>.json`), or the GRO results themselves show another family of the same name (for example a second mother's maiden name in the same years), sort the GRO table by person. Use the same letters and labels as the person's `same_name_check.people`, or as their Same-Name Study's `people` if there is one, so the log, study and evaluation agree. A is the head of the family. If neither exists, make them: A = "My <first name> – son of <father>", then B, C … labelled by parents or spouse. Give the table `"groups": [[key, label], …]`, end every row with its key (or "?" when it could belong to more than one of them, or to none; never guess), and list the rows group by group (A first, "?" last), births then deaths in each. Name the last column "Relationship" and say who each entry is to that man ("Son, with Mary", "1st wife, Ann Jones"), since the heading row already says which man it is. `evaluate.py` adds a shaded heading row for each group. Without same-name signs, leave out `groups` and the keys.

### 7. Write the data file

Save `json_data/evaldata_<Father Full Name>.json` in the father's folder: `Family Research Logs/<Surname> Family/<Full Name> <PID>/`. Create the folder if needed, reusing the surname folder. If the person's folder is not in Family Research Logs, look in the archive beside the Genealogy folder: `Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/` (only on the computer with the main copy). If it is there, stop and ask the user to restore them first (Restore on the app's Show Archive tab). Never make a second folder for them. Use the fields listed at the top of `_tools/evaluate.py`:

- `header_line`: "<Father> <years> (<PID>) and <Mother> <years> (<PID>)   •   m. <date>, <place>   •   evaluated <date>"
- `summary`: what is right, the counts (well supported / duplicate / grandchild / other family / unsourced), and the main problem in one paragraph. End with "No tree changes were made."
- `footer`: "<Father> & <Mother> • <PID> • Family Evaluation <date>" (re-runs: add "(re-run N)")
- `couple`, `children`: the verdict tables (bold with `**…**`). **The user's relative first:** in `couple`, the head of the family and his own wives come first, and anyone who belongs to another family last. In `children`, list the proven and probable children first (in birth order), then stepchildren, then duplicates, grandchildren and children of other families. Keep the # column as the tree order ("–" for a child not linked).
- `mixed`: one paragraph per mixed-in family or unrelated person, plus how to tell the families apart
- `checks`: the census count, the GRO results (with a table) and what would prove it (the GRO table grouped by person when there are same-name families: see step 6)
- `searches`: every search, including ones that found nothing
- `tree_intro`, `tree_actions`: step-by-step FamilySearch fixes. Give each a reason the user can paste, and cite tree profiles as "FamilySearch Family Tree, Name (PID), URL". Put first the fixes that keep or bring people and records onto the head of the family's family (merges, links, facts), then those that move other families' people and records away. Don't number the titles: `evaluate.py` numbers them.
- `unresolved`: the open questions
- `tracker_entry`: the father's tracker row. The tracker has no column for the evaluation's file or date (the app finds the evaluation from its file in the folder), so if the tracker already has a row with this PID, give only `PID`. If there is no row, also give `Name` (never with a married name in parentheses), `FamilySearch URL`, `Birth`, `Death`, `In my line?`, `Folder` ("Genealogy/Family Research Logs/...") and `Status` (a one-line result and what is still to do); leave `Log file`, `Log date`, `Superseded copy` and `Story date` empty.

Every URL must be a full https link; `evaluate.py` makes them clickable.

### 8. Build

1. If an earlier evaluation of this family is in the folder, first move its .pdf (and any older .docx or .md) into the folder's `Superseded/` with the date added, for example "Family Evaluation_<Father> and <Mother>, m. <year> (2026-11-26).pdf". The build overwrites files of the same name.
2. From the father's folder, run (the command is complete, so don't open the script):

```
python3 ../../../_tools/evaluate.py "json_data/evaldata_<Father Full Name>.json" "Family Evaluation_<Father Full Name> and <Mother Full Name>, m. <marriage year>" --pdf-only
```

This writes the .pdf and deletes the .docx it was made from; evaluations are kept as PDF only (add `--md` only if the user asks for a Markdown copy). The PDF is made by Microsoft Word on a Mac, otherwise by LibreOffice. If it reports "PDF NOT MADE" (the .docx is then kept), run `python3 ../../../_tools/topdf.py "<file>.docx" --pdf-only`, and if that fails too, tell the user to open the .docx in Word and save it as PDF.

3. Make sure the head of the family has a tracker row (always, also on a re-run). From the father's folder, run:

```
python3 ../../../_tools/tracker.py ../../../_AAResearch_Tracker.xlsx "json_data/evaldata_<Father Full Name>.json"
```

It updates only the columns named in `tracker_entry`, so the father's log columns are kept. Then record the upload status: a new evaluation that was never uploaded becomes "No"; if an older evaluation is already a Memory, it keeps that upload date, because an uploaded evaluation is final (the same as a log or story):

```
python3 ../../../_tools/upload_status.py <father PID> evaluation rebuilt
```

Never put the upload columns in `tracker_entry`.

### 9. Finish

- Send the PDF with SendUserFile.
- In chat, give a short outline: what is right, what is wrong (each problem with its PID), the 1911 count result and the top tree actions.
- Offer research logs (fh-research-sources, then fh-build-log) for any child whose identity is still in doubt.
