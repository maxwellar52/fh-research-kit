---
name: "upload-story-memory"
description: "Upload a new story PDF to FamilySearch Memories and tag everyone with a PID in its People list. Use for \"upload the story\", \"add the story to FamilySearch\", \"post the story as a memory\"."
---

# Upload a new Ancestor Story to FamilySearch Memories

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use this when a person's story has never been uploaded to FamilySearch. If a story Memory for this person is already there, don't stop or ask: go straight on with the replace-story-memory skill (step 3.2).

The user's request to upload the story is their approval to add this Memory and its tags. It is also their approval to replace an older story Memory and delete it, as replace-story-memory does. Ask again only if something differs from what they asked for (a different file, a person not in the People list).

## 1. Find the files

1. Work in the Genealogy folder on the computer this chat is linked to (the `genealogy_root` folder named in `genealogy_config.json`). Ignore "._" files.
2. In Family Research Logs/<Surname> Family/<Full Name> <PID>/ find:
   - the story PDF: "Story_<Full Name>, <birth year>–<death year>.pdf" (maiden name only, e.g. "Story_Mary Ann Smith, 1859–1925.pdf"). Older stories may still be named "Ancestor_Story_<Full Name> <birth year>.pdf"; use whichever is in the folder (not the Superseded/ copies).
   - People in <Full Name> <birth year> story.xlsx
3. If the person's folder is not in Family Research Logs, look in the archive beside the Genealogy folder: `Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/` (only on the computer with the main copy). If it is there, stop and ask the user to restore them first (Restore on the app's Show Archive tab). Never make a second folder for them. If either file is missing, stop and tell the user. If the story PDF is older than the story .docx, say so and ask before uploading.
4. If the story starts with "LIVING – ask Public or Private before uploading to Memories" (older files say "LIVING – do not upload to Memories"), or any person to be tagged is living, don't refuse: ask the user "Upload as a Public or a Private Memory?" and wait for the answer. Use that answer on the visibility screen. The user decides. Check the People list for living people after step 3.3 and ask then if needed.

## 2. Read the People list

1. Read every row of the .xlsx with openpyxl: Name, Relationship, PID, FamilySearch URL.
2. Keep the rows whose PID looks like a FamilySearch PID (e.g. ABCD-123). Skip "not in tree" rows and blank PIDs, but list them in the report.
3. Remove duplicate PIDs. Put the target ancestor first.

## 3. Check FamilySearch first

Use Claude in Chrome (load the chrome-browser skill first). Open a new tab.

1. Open https://www.familysearch.org/tree/person/memories/<target PID>.
2. If a story for this person (titled "Story_…", "Life of …" or "Ancestor_Story_…") is already there, switch to the replace-story-memory skill and carry on from its step 3, without asking. Say in one line that you are replacing the old Memory. Exception: if that Memory already has the same title as the current PDF and the tracker's "Story uploaded" date is on or after its "Story date", the story on FamilySearch is already current: stop and say so.
3. For each PID in the list, check that the person page opens. Tag living and deceased people alike: a living person the user added is private to the user, and the user wants them tagged. Note any PID that won't open (private to someone else or not found), and don't tag it. If the page says "This person was deleted by merge", open the surviving person it names, use that PID instead, and replace the old PID (and its FamilySearch URL) in the People list .xlsx.

## 4. Upload the PDF

1. On the target's Memories tab, click Add Memories and choose to upload a file.
2. Upload the story PDF with the browser's file upload tool. If the tool can't reach the file on this computer, ask the user to drag the PDF into the open FamilySearch upload window, then carry on from step 3 once it appears.
3. Title: the PDF's file name without .pdf, e.g. "Story_Mary Ann Smith, 1859–1925". FamilySearch usually fills this in from the file name; check it and correct it if needed.
4. Add a date range of the person's birth year to death year (e.g. 1859 to 1925), as the earlier story Memories have.
5. Description (optional): the story's title line, e.g. "Life of Mary Ann Smith, 1859–1925" (no "The" at the start).
6. On the visibility screen keep Make Public unless the user chose Private. Save. Don't accept any new terms or change any account settings. If FamilySearch asks for either, stop and ask the user.

## 5. Tag the people

1. Open the new Memory and its Tagged tab, and wait until the tagged list has loaded. Click Tag People (or Tag a Person).
2. For a PDF, FamilySearch may ask for a tag area or ask you to name the person. Use one tag per person and don't draw face areas.
3. For each PID in order, add a tag with the name from the list, then attach it to the person by searching by PID (or pasting the PID) under "Attach to Family Tree". Check that the name and dates shown match the list before confirming.
4. Tag the target ancestor first, then everyone else in list order.
5. If a tag attaches to the wrong person, remove that tag at once and try again with the PID.
6. If FamilySearch says "We were unable to save your changes" for one person, open that PID's page: if it says "deleted by merge", tag the surviving PID instead and update the People list as in step 3. Otherwise retry once, then report it as failed.

## 6. Check and report

1. Re-open the Memory and read its tagged people. Compare them with the PIDs from the list.
2. Open the target's Memories tab and confirm the story is listed.
3. Tell the user, briefly:
   - the Memory title and its URL
   - how many people were tagged, out of how many PIDs in the list
   - anyone skipped, and why (not in tree, private to someone else, not found, tagging failed), and any merged PID you replaced with its survivor
4. Don't change the log or the story. Record the upload in the tracker: run from Genealogy/_tools `python3 upload_status.py <PID> story uploaded` (today's date in "Story uploaded"); change nothing else in the tracker.
5. Close the tabs you opened.

## Rules

- Never edit any person's FamilySearch tree data. This skill only adds the Memory and its tags.
- For a story marked LIVING, or one tagging living people, never refuse and never choose for the user: ask Public or Private.
- Never tag <Researcher Name>. Living people in the People list are tagged like everyone else.
- If the browser tool fails two or three times on the same step, stop and tell the user what happened.