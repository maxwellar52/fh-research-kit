# fh-research-kit

Genealogy and family history research skills for Claude. They research one ancestor at a time on the FamilySearch website and other record sites, then produce:

- a research log (PDF) with cited sources, evidence ratings and suggested FamilySearch tree fixes
- a readable life story of the ancestor, with numbered notes
- a "People in this story" list, used to upload the story to FamilySearch Memories and tag everyone in it
- optionally, the research log itself as a FamilySearch Memory, titled "Research Log" and the person's name

Claude never edits your FamilySearch tree. It only suggests changes, and you make them yourself. The three Memories skills are the exception: they upload a story or a research log and tag people, and only when you ask.

## New here? Start with the Quick Start Guide

The **[Quick Start Guide (PDF)](genealogy-starter/Documents/Quick%20Start%20Guide.pdf)** takes you from download to your first research in five steps, on a Mac or Windows computer. It's also available as a [Word file](genealogy-starter/Documents/Quick%20Start%20Guide.docx).

For every skill, script and setting, see the full guide: [How to Install and Run fh-research-kit (PDF)](genealogy-starter/Documents/How%20to%20Install%20and%20Run%20fh-research-kit.pdf).

## What's in the kit

| Skill | What it does |
|---|---|
| `fh-research-sources` | Checks the FamilySearch relationship, reads attached sources and searches FamilySearch plus the sites you tick, by country. Saves the findings to the person's data file. |
| `fh-build-log` | Builds the research log (PDF) and updates the tracker spreadsheet. |
| `fh-write-story` | Writes the ancestor's life story and the People list. |
| `fh-family-evaluation` | Checks a couple and all their children in FamilySearch for wrong children, duplicates, grandchildren listed as children, mixed families and wrong sources, using the attached sources, the census child count and the GRO index. Builds a Family Evaluation (PDF). |
| `fh-same-name-study` | Tells apart people of the same name who are mixed together in FamilySearch (overlapping marriages, two fathers named, two households in one census). Compares them side by side, assigns every record and tree profile to the right person, and builds a Same-Name Study (PDF). |
| `rerun-ancestor-log` | Re-checks FamilySearch after you've fixed the tree, then updates the log and story. |
| `upload-story-memory` | Uploads a new story PDF to FamilySearch Memories and tags the people in it. |
| `replace-story-memory` | Replaces a story that's already a Memory, keeping its tags. |
| `upload-log-memory` | Uploads the research log PDF to the person's FamilySearch Memories, or replaces an older log Memory after a re-run. |
| `upload-final-note` | Adds the Final Note in FamilySearch: an Alert Note pointing readers to the Research Log and Story Memories, once both are uploaded. |

`genealogy-starter/` is the folder you copy to start your own Genealogy folder. It holds the scripts, the blank log template, an empty tracker, a starter `CLAUDE.md` with the working rules, a fictional example data file, and the build files for the FH Research Builder app (a window with buttons that sends requests to Claude, tracks what you've uploaded to FamilySearch, archives finished people and rebuilds files).

Countries offered in `fh-research-sources`: United States, England and Wales, Scotland, Ireland, France, Denmark, Germany, Sweden, the Czech Republic and Australia (with its states and territories). You pick countries, then either all their sites or individual ones, in chat or on the app's Research in Claude screen.

## What you need

- A **paid Claude plan: Pro or higher** (Pro, Max, Team or Enterprise). The free plan doesn't include Claude Code or Claude in Chrome, and the kit needs both. See https://claude.com/pricing
- The **Claude desktop app**, with **Claude Code** and **Claude in Chrome** connected. Everything runs in Claude Code (the Code tab), not in the Chat tab or on claude.ai. The research and Memories skills drive your own Chrome, so you must be signed in to FamilySearch there, and to any paid sites you want searched.
- A free **FamilySearch** account.
- **Python 3** with two packages: `pip3 install python-docx openpyxl`
- **LibreOffice** or **Microsoft Word**, to turn the .docx files the scripts build into PDFs. Logs, stories, evaluations and studies are kept as PDF only (FamilySearch Memories takes the PDF), so the .docx is deleted once its PDF is made; everything can be rebuilt from the data files.

## Getting the kit

The project is public, so you don't need a GitHub account. Choose one of these ways.

**Download a ZIP (easiest)**

1. Go to https://github.com/maxwellar52/fh-research-kit
2. Click the green **Code** button, then **Download ZIP**.
3. Unzip it wherever you like.

This is a snapshot. To get later updates, download the ZIP again.

**Clone with Git (best for updates)**

Git is usually already on a Mac. On Windows, install it from https://git-scm.com. In Terminal (Mac) or Git Bash / PowerShell (Windows):

```
git clone https://github.com/maxwellar52/fh-research-kit.git
```

This creates a `fh-research-kit` folder. To get updates later, run `git pull` inside that folder.

**GitHub Desktop (Git without commands)**

1. Install GitHub Desktop from https://desktop.github.com
2. Choose **File → Clone repository → URL**, paste `https://github.com/maxwellar52/fh-research-kit` and pick a folder.
3. To get updates later, click **Fetch origin**, then **Pull**.

Your copy is your own. You can't change this project directly. To suggest a change, click **Fork** on the GitHub page and send a pull request.

Updates never touch your own `Genealogy` folder, because you copy `genealogy-starter` out of the kit (see Setup). After an update, copy any new scripts from `genealogy-starter/_tools` into your `Genealogy/_tools` yourself.

## Setup

1. Copy the `genealogy-starter` folder to where you keep your research and rename it `Genealogy`.
2. Edit `Genealogy/genealogy_config.json`: put your full name (as FamilySearch knows you) in `researcher_name` and the folder's full path in `genealogy_root`.
3. Add any rules of your own to `Genealogy/CLAUDE.md`.
4. Install the skills in Claude Code:

   ```
   /plugin marketplace add maxwellar52/fh-research-kit
   /plugin install fh-research-sources@fh-research-kit
   /plugin install fh-build-log@fh-research-kit
   /plugin install fh-write-story@fh-research-kit
   /plugin install fh-family-evaluation@fh-research-kit
   /plugin install fh-same-name-study@fh-research-kit
   /plugin install rerun-ancestor-log@fh-research-kit
   /plugin install upload-story-memory@fh-research-kit
   /plugin install replace-story-memory@fh-research-kit
   /plugin install upload-log-memory@fh-research-kit
   /plugin install upload-final-note@fh-research-kit
   ```

   To use the skills on claude.ai instead, zip each `plugins/<name>/skills/<name>` folder and upload it as a skill.
5. Open a Claude Code session in your `Genealogy` folder.

## Using it

1. Copy the person's name and PID from FamilySearch and ask Claude to research them, or use **Research in Claude** in the app. It runs `fh-research-sources`, asks which countries and sites to search (unless you ticked them in the app), then runs `fh-build-log` to build the log.
2. Review the log and fix the tree in FamilySearch. Then say "Fixed, run again". This runs `rerun-ancestor-log`.
3. When you're happy with the log, say "Upload the log" (or click **Upload Log** in the app). This runs `upload-log-memory`. Claude never offers it by itself.
4. Say "Write the story" (or click **Write Story**). This runs `fh-write-story`. Stories are written only when you ask.
5. Say "Upload the story" (or click **Upload Story**) to add it to FamilySearch Memories.
6. Once the log and story are both in Memories, say "Add the final note" (or click **Upload Final Note**). This runs `upload-final-note`. Then the app's **Archive** button can move the finished person out of your Genealogy folder.

**How Claude reads FamilySearch.** The app's Builder tab has a **FamilySearch reading** choice, saved in `_tools/fs_settings.json` and added to every research, rerun, evaluation and same-name study request. **Click** (the default) opens each attached source and reads it. **Data set** reads all of a person's sources at once from FamilySearch's own data service, inside the open page, with every person named in each record. Use Data set only if FamilySearch has told you reading this way is acceptable for you. Either way, nothing is written to FamilySearch except the Final Note.

## Privacy

Your Genealogy folder holds details of real people, some of them living. Keep it out of this repository and out of any public place. Logs and stories for living people are marked "LIVING – ask Public or Private before uploading to Memories", and the upload skills ask you which to use.

## Trademark

FamilySearch is a trademark of Intellectual Reserve, Inc. fh-research-kit is an independent project. It is not made, approved or supported by FamilySearch.

## Licence

See [LICENSE](LICENSE).
