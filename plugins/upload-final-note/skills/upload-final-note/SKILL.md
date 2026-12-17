---
name: "upload-final-note"
description: "Add the Final Note (an Alert Note pointing readers to the Research Log and Story Memories) to a person in FamilySearch, once their log and story are both uploaded. Use for \"add the final note\", \"upload the final note\"."
---

# Add the Final Note to a person in FamilySearch

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

The app's Builder tab shows an "Upload Final Note" button at the end of the "Ask Claude to:" row when the chosen person's Upload Status row is green (log and story both uploaded to Memories). It sends "add the final note for (Full Name) (PID) to FamilySearch". The user's request is their approval to add this one Note to that person. This is the only tree change this skill makes.

## 1. Check the files and the tracker

1. Work in the Genealogy folder on the computer this chat is linked to (the `genealogy_root` folder named in `genealogy_config.json`). Ignore "._" files.
2. In the tracker (_AAResearch_Tracker.xlsx), the person's "Log uploaded" and "Story uploaded" must both be dates. If either is not, stop and tell the user the note says both documents are in Memories, so upload them first.
3. The Final Note is added only once. If the person's "Final Note" column already has a date, stop and tell the user it was added on that date.

## 2. Make the note text

1. From Genealogy/_tools run `python3 final_note.py (PID)`. It prints the title, a line of dashes, then the note body. Use them exactly as printed: keep every line break and the three leading spaces on the indented lines. Don't rewrap or retype them by hand.
2. If the script can't run, build the same text: the name is the person's full name as in their folder name (never with a married name in parentheses), the title is "Read this Note before modifying (Name) information.", and the body is the template in final_note.py's make_note, with the lines under each number indented three spaces to line up with the first word after "1. ".

## 3. Add the note in FamilySearch

Use Claude in Chrome (load the chrome-browser skill first). Open a new tab.

1. Open https://www.familysearch.org/tree/person/details/(PID) and check the name and dates match the person.
2. Open Notes: on the current person page it is under **Tools → Notes (n)** at the top right (it opens /tree/person/notes/(PID)). On older layouts it is on the Details tab (scroll down), under the Other tab or "Collaborate".
3. If a note with the same title (or an older Final Note, titled "Read the Note for (Name) before modifying their information.") is already there, don't add another: run `python3 upload_status.py (PID) note uploaded` from Genealogy/_tools so the app stops offering it, then stop and say so, with the note's current text. If the user wants it changed, they say so.
4. Click Add Note (the + by Notes).
5. Tick the **Alert Note** box.
6. In "Write a Title for Your Note" put the title.
7. In "Write Your Note" put the body. Type it in one go so line breaks become new lines (Return), not a form submit. Check the box afterwards: if a line break was lost or the leading spaces were dropped, clear the box and type it again.
8. Leave "Reason" empty unless FamilySearch requires one; then use "Directs readers to the Research Log and Story in Memories."
9. Save. Don't accept any new terms or change any account settings. If FamilySearch asks for either, stop and ask the user.

## 4. Check and report

1. Reload the person's page and open the note. Check: Alert Note is on (the alert shows at the top of the person page), the title matches, and the body's lines and indentation match final_note.py's output.
2. If FamilySearch shows the note without the leading spaces (it may trim them on display), say so in the report; don't keep re-saving it.
3. Tell the user, briefly: the person, the note title, that it is an Alert Note, and the person page URL.
4. Only once the note is saved and checked, record it: from Genealogy/_tools run `python3 upload_status.py (PID) note uploaded` (today's date in the tracker's "Final Note" column). The app then hides the Upload Final Note button for this person. If the note was not saved, don't run it. Change nothing else in the tracker, and nothing in the log or the story.
5. Close the tabs you opened.

## Rules

- Add the Final Note only once per person; the tracker's "Final Note" date records it.
- Add only this one Note. Never edit any other part of the person's tree data (vitals, relationships, sources, other notes).
- Never add the note to <Researcher Name>.
- If the browser tool fails two or three times on the same step, stop and tell the user what happened.
