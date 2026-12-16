---
name: "replace-story-memory"
description: "Replace a story that is already a FamilySearch Memory with its new PDF, keeping the old tags plus anyone new. Use for \"replace the story\", \"update the story memory\", \"upload the new story\"."
---

# Replace an Ancestor Story Memory on FamilySearch

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use this when a person's story is already a Memory on FamilySearch and the story has since been rebuilt. If the person has no story Memory yet, stop and use the upload-story-memory skill instead.

FamilySearch does not let you swap the file inside an existing Memory. So this skill uploads the new PDF as a new Memory, gives it the same tags as the old one (plus anyone new in the People list), and then deletes the old Memory.

The user's request to replace the story (or to upload it, from the app's Upload Story button) is their approval to upload the new Memory, tag it and delete the old story Memory. Don't ask before deleting. FamilySearch keeps deleted Memories in the Gallery's Recently Deleted for 120 days.

## 1. Find the files

1. Work in the Genealogy folder on the computer this chat is linked to (the `genealogy_root` folder named in `genealogy_config.json`). Ignore "._" files.
2. In Family Research Logs/<Surname> Family/<Full Name> <PID>/ find:
   - the current story PDF: "Story_<Full Name>, <birth year>–<death year>.pdf" (maiden name only, e.g. "Story_Mary Ann Smith, 1859–1925.pdf"; older files may still carry a married name in parentheses). Older stories may still be named "Ancestor_Story_<Full Name> <birth year>.pdf"; use whichever is in the folder (not the Superseded/ copies).
   - People in <Full Name> <birth year> story.xlsx
3. If the person's folder is not in Family Research Logs, look in the archive beside the Genealogy folder: `Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/` (only on the computer with the main copy). If it is there, stop and ask the user to restore them first (Restore on the app's Show Archive tab). Never make a second folder for them. If the story PDF is missing, stop and tell the user. If the PDF is older than the story .docx, say so and ask before going on.
4. If the story starts with "LIVING – ask Public or Private before uploading to Memories" (older files say "LIVING – do not upload to Memories"), or any person to be tagged is living, don't refuse: ask the user "Upload as a Public or a Private Memory?" and wait for the answer. Use that answer on the visibility screen. The user decides. If the old Memory was Private, ask too.

## 2. Read the People list

1. Read every row of the .xlsx with openpyxl: Name, Relationship, PID, FamilySearch URL.
2. Keep the rows with a FamilySearch PID (e.g. ABCD-123). Skip "not in tree" and blank PIDs, but list them in the report.
3. Remove duplicate PIDs. Put the target ancestor first.

## 3. Find the old Memory and record its tags

Use Claude in Chrome (load the chrome-browser skill first). Open a new tab.

1. Open https://www.familysearch.org/tree/person/memories/<target PID>.
2. Find the old story Memory. It is titled "Story_…", "Ancestor_Story_…" or "Life of …" for this person. If there is none, stop and use upload-story-memory. If there is more than one, list them and ask the user which to replace.
3. Open it and note its title, date range, description and its Tagged People (name and PID of each).
4. Build the tag list for the new Memory: every PID tagged on the old Memory, plus every PID from the People list that is not already there. If someone tagged on the old Memory is not in the People list, keep them, and mention them in the report.
5. Check each PID that is new since the old Memory: the person page must open. Tag living and deceased people alike (a living person the user added is private to the user, and the user wants them tagged). Don't tag anyone private to someone else or not found. Check old-Memory tags too. If the page says "This person was deleted by merge", open the surviving person it names, use that PID instead, and replace the old PID (and its FamilySearch URL) in the People list .xlsx.

## 4. Upload the new PDF

1. On the target's Memories tab, click Add Memories, then Upload.
2. Try the browser's file upload tool with the PDF. If it can't reach the file (common on some computers), ask the user to drag the PDF into the open FamilySearch upload window, then carry on once it shows as uploaded.
3. Open the new Memory (Info panel, Edit Details):
   - Title: the PDF's file name without .pdf, e.g. "Story_Mary Ann Smith, 1859–1925". FamilySearch usually fills this from the file name; check it. The old Memory may have a married name in its title; the new one does not.
   - Date: birth year to death year, as on the old Memory.
   - Description: the story's title line, e.g. "Life of Mary Ann Smith, 1859–1925".
4. On the visibility screen keep Make Public unless the user chose Private. Save. Don't accept new terms or change account settings; if FamilySearch asks, stop and ask the user.

## 5. Tag the new Memory

1. Open the Tagged tab and click Tag People. The person whose Memories tab you uploaded from is usually tagged already.
2. For each PID in the tag list, type the PID in the search box, check that the name and dates match, and click the person.
3. If FamilySearch says "We were unable to save your changes" for one person, open that PID's page: if it says "deleted by merge", tag the surviving PID instead and update the People list as in step 3. Otherwise retry once, then report it as failed.
4. Re-read the Tagged People list and compare it with the tag list. Fix any missing or wrong tag before going on.

## 6. Delete the old Memory

1. Only after the new Memory has every tag from the tag list: open the old Memory found in step 3 and check it is that one (its title, and the older date in its header). Never delete the new Memory, a log Memory or any other Memory.
2. Open its ⋮ menu, choose Delete and confirm (it is your own upload). Don't ask the user first.
3. Re-open the Memories tab and confirm only the new story is listed.
4. If the new Memory is missing any tag you could not fix, or the old Memory is not your own upload, leave the old one in place and say why in the report.

## 7. Report

Tell the user briefly:
- the new Memory's title and where to find it (the person's Memories tab URL)
- how many people were tagged, and anyone added since the old Memory
- anyone skipped, and why (not in tree, private to someone else, not found), and any merged PID you replaced with its survivor
- whether the old Memory was deleted or kept

Don't change the log or the story. Record the upload in the tracker: run from Genealogy/_tools `python3 upload_status.py <PID> story uploaded` (today's date in "Story uploaded"); change nothing else in the tracker. Close the tabs you opened.

## Rules

- Never edit any person's FamilySearch tree data. This skill only adds the new Memory, tags it, and deletes the old story Memory.
- Never delete the old Memory before the new one is uploaded and fully tagged. Delete only the old story Memory found in step 3.
- For a story marked LIVING, or one tagging living people, never refuse and never choose for the user: ask Public or Private.
- Never tag <Researcher Name>. Living people in the People list are tagged like everyone else.
- If the browser tool fails two or three times on the same step, stop and tell the user what happened.