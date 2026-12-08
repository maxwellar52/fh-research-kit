# Changelog

What changed in each release of fh-research-kit. The newest release is at the top.
Download any release from the [Releases page](https://github.com/maxwellar52/fh-research-kit/releases).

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
