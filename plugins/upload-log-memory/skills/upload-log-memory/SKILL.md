---
name: "upload-log-memory"
description: "Upload a person's research log PDF to their FamilySearch Memories, or replace an older log Memory after a re-run. Use for \"upload the log\", \"add the log to FamilySearch\", \"post the log as a memory\", \"replace the log memory\"."
---

# Upload a research log to FamilySearch Memories

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use this only when the user asks to upload a research log: the app's Upload Log button (it sends "upload the log for (Full Name) (PID) to FamilySearch Memories"), or a request in chat. fh-build-log and rerun-ancestor-log never offer it. It covers a first upload and replacing an older log Memory after a re-run.

The user's request is their approval to add this Memory. Ask again only if something differs from what they asked for (a different file, more than one older log Memory). Deleting an older Memory is permanent, so always ask before deleting one (step 5).

## 1. Find the file

1. Work in the Genealogy folder on the computer this chat is linked to (the `genealogy_root` folder named in `genealogy_config.json`). Ignore "._" files.
2. In Family Research Logs/<Surname> Family/<Full Name> <PID>/ (or XXNot in my line/<Full Name> <PID>/) find the log PDF: "Log_<Full Name>, <birth year>–<death year>.pdf". Older logs may still be named "Ancestor_Research_Log_…pdf". Use the one in the person folder, never a Superseded/ copy. Upload only this one PDF file: never the .docx, the JSON, the story or any other file.
3. If the person's folder is not in Family Research Logs, look in the archive beside the Genealogy folder: `Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/` (only on the computer with the main copy). If it is there, stop and ask the user to restore them first (Restore on the app's Show Archive tab). Never make a second folder for them. If the PDF is missing, stop and tell the user. If an older log .docx is still in the folder and is newer than the PDF, run `python3 topdf.py "<person folder>/<log>.docx" --pdf-only` from Genealogy/_tools first (it remakes the PDF and deletes the .docx; logs are kept as PDF only).
4. If the log's Identification starts with "LIVING – ask Public or Private before uploading to Memories" (older files say "LIVING – do not upload to Memories"), or any person to be tagged is living, don't refuse: ask the user "Upload as a Public or a Private Memory?" and wait for the answer. Use that answer on the visibility screen. The user decides.
5. Read json_data/data_<Full Name>.json for the birth and death years and the `header_line` (it shows the research date and any "(re-run N)").

## 2. Check FamilySearch first

Use Claude in Chrome (load the chrome-browser skill first). Open a new tab.

1. Open https://www.familysearch.org/tree/person/memories/<PID> and wait for the Memories to load (they appear a few seconds after the page).
2. Look for an older log Memory for this person: a title starting "Research Log", "Log_" or "Ancestor_Research_Log_", or ending "Research Log".
   - None: this is a first upload.
   - One: this is a replacement (the log was re-run). Note its title, date and description.
   - More than one: list them and ask the user which to replace.

## 3. Upload the PDF

1. On the person's Memories tab, click Add Memories, then Upload.
2. Use `find` to locate the dialog's hidden file input, then the browser's file upload tool with the log PDF's full path as the only file. Don't click the Select Files button, which opens a file picker you can't see. If the tool can't reach the file, ask the user to drag the PDF into the open upload window, then carry on.
3. Fill in the details screen. Wait a few seconds for it to load, then use `find` to get the Title, Description and Date fields and click or type into them by reference, not by screen position. For each, select all the text first, then type. Read the field values back before clicking Continue.
   - Title: "Research Log <Full Name>", using the full name as in the log file name, e.g. "Research Log Mary Ann Smith" (no married name in parentheses). FamilySearch fills in the file name; clear it and type this title instead.
   - Description: "Research log, <date and re-run from header_line>", e.g. "Research log, 29 Nov 2026 (re-run 1)".
   - Date: type "from <birth year> to <death year>" and pick the suggested standard date. Leave it blank if the birth year is unknown.
   - Place: leave blank.
4. Click Continue. On the visibility screen keep Make Public (as the story Memories are) unless the user asked for Private (always asked for a living person, step 1.4), then click Done.
5. Don't accept new terms or change account settings. If FamilySearch asks for either, stop and ask the user.

## 4. Tag

1. Open the new Memory and its Tagged tab. The person whose Memories tab you uploaded from is tagged automatically; check the name and PID are right.
2. Tag no one else unless the user asks. A log is about one person.

## 5. Remove the older log Memory (replacement only, ask first)

1. Only after the new Memory is up and tagged, ask the user: "The new log Memory is up. Delete the old log Memory '<old title>' (dated <date>)? This can't be undone." Wait for a clear yes.
2. If yes: open the old Memory and delete it (it is the user's own upload). Confirm it no longer appears on the Memories tab.
3. If no, or no answer: leave it in place and say so in the report.

## 6. Record and report

1. In json_data/data_<Full Name>.json, add to `tracker_entry` Status: "Log uploaded to FS Memories <date>" (or "Log Memory replaced <date>"). Then run from Genealogy/_tools: `python3 tracker.py ../_AAResearch_Tracker.xlsx "<json>"`. Then run `python3 upload_status.py <PID> log uploaded` to put today's date in the "Log uploaded" column. Don't rebuild the log, so the uploaded PDF stays the same as the file in the folder.
2. Close the tabs you opened.
3. Tell the user briefly: the Memory title, the person's Memories tab URL, the visibility, and whether an older log Memory was deleted or kept.
4. If the user was asked this from fh-build-log, go on to its story question next.

## Rules

- Never edit any person's FamilySearch tree data. This skill only adds the Memory, tags the person, and (with a yes) deletes their older log Memory.
- For a log marked LIVING, never refuse and never choose for the user: ask Public or Private.
- Never tag <Researcher Name>. Living people may be tagged like anyone else if the user asks.
- Never delete an older Memory before the new one is up, and never without the user's yes.
- If the browser tool fails two or three times on the same step, stop and tell the user what happened.
