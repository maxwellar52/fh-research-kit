! Application Builder
=====================

This folder holds the Mac and Windows command files that build the FH Research Builder app.
WARNING: Do not move the application from this folder, on a Mac or on Windows.
         To open it from your desktop, make a shortcut (below).

Make a shortcut on the desktop
------------------------------
A shortcut opens the app where it is, and keeps working after every rebuild.

  Mac:      Right-click FH Research Builder.app and choose Make Alias, then drag the alias
            to the desktop. Or, while the app is open, right-click its Dock icon and choose
            Options > Keep in Dock.
  Windows:  Right-click FH Research Builder.exe and choose Send to > Desktop (create shortcut).
            On Windows 11 it's under Show more options first.

What the app does
-----------------
FH Research Builder is a window with buttons. It sends research and other requests to Claude,
keeps track of what you have uploaded to FamilySearch, and builds research logs, stories,
family evaluations and tracker rows from the data files Claude saves. The research itself is
done by Claude.

The window has four tabs at the top, and a Tools button after them.

Builder: pick a person in the list on the left.
  - Research in Claude: type a name and PID under the list and click it. Tick the countries
    the person lived in (and untick any sites you don't want), then click Start.
    On Windows, the app opens a new session in the Claude desktop app and sends the request.
    Don't click or type for a few seconds while it does. The first time on a computer (or when
    the drive letter changes), confirm the Genealogy folder in Claude and press Enter yourself.
    Claude keeps using the folder you used last: if you work in another folder in Claude,
    choose the Genealogy folder there again before you go back to the app.
    The request ends with the full path of your Genealogy folder (such as E:\Genealogy), so
    Claude can find it even if the session opens without the folder.
    On a Mac, the app opens a new chat and sends the request. The first time, the
    app opens System Settings > Privacy & Security > Accessibility: turn on FH Research
    Builder, then quit and reopen the app. If Claude can't be opened this way, the app copies
    the request for you to paste.
  - Ask Claude to: Rerun Research, Write Story, Evaluate Family, Same-Name Study, Upload Log
    and Upload Story send a request about the chosen person to Claude, which does the work.
    Evaluate Family shows only when the person's research lists children, and Same-Name
    Study only when the research found same-name signs (or when the person already has
    that report); if neither shows, the person needs neither. Upload Final Note
    appears at the end of this row once the person's log and story are both uploaded and
    the Final Note isn't added yet.
  - Show rebuild tools: tick it to show Rebuild Research, Rebuild Story, Rebuild Evaluation,
    Rebuild Study and Update Tracker. They only remake files from the data Claude saved.
  - FamilySearch reading: Data set or Click. It tells Claude how to read a person's
    FamilySearch sources, and is added to every Research, Rerun, Evaluate Family and
    Same-Name Study request. Click (the default) opens each source and reads it. Data set
    reads all of them at once from FamilySearch's own data service, inside the open page;
    use it only if FamilySearch has told you reading this way is acceptable for you. The
    choice is saved in _tools/fs_settings.json, so a USB copy uses it too.
  - Files in this folder: double-click a file to open it. Right-click it (or Control-click on
    a Mac) and choose Delete to take it out of the folder. The app asks first, then moves the
    file to the person's Superseded folder, so you can get it back.
    Delete is only for work in progress: it is greyed out, with the reason, once a story has
    been written for the person or the file is uploaded to FamilySearch.
  - Delete a person: right-click (or Control-click on a Mac) someone in the people list and
    choose Delete Person. It works only for people in "XXNot in my line", such as research
    done for someone else. The app asks first, then moves their whole folder to the Trash
    (Recycle Bin on Windows) and takes their row out of the tracker. Anything already uploaded
    to FamilySearch stays there. It works only on the computer with the main Genealogy folder;
    delete the person's folder from a USB copy too, or it could come back from there.
  - Archive (top right): appears when a person's log and story are both uploaded and their
    Final Note is added, or for anyone in "XXNot in my line". It moves their folder to
    "Genealogy Archive/Family Research Logs" beside the Genealogy folder, so it isn't copied
    to the USB drive. Archiving works only on the computer with the main Genealogy folder.

Upload Status: every person in the tracker, with whether their log, story and Family
Evaluation are uploaded to FamilySearch Memories (a date), not uploaded, or not known, and
when their Final Note was added. Rows are green when the log and story are both uploaded,
blue for only the log, yellow for only the story and red for nothing. Use Show to filter the
list, and the "Uploaded Today" buttons to record an upload you made yourself. An upload date
is final: a later rebuild doesn't change it. Double-click a person to open them on the
Builder tab.

Show Archive: the archived people. Open Folder, Open in FS, and Restore (moves a person back
to Family Research Logs).

Statistics: counts of uploads, finished work (in the Builder and in the archive) and row
colours.

Tools (right of Statistics): a menu with Cleanup Dry Run and Cleanup Final, which clean out
the older backup copies in the Superseded folders. Each keeps the latest copy of every file,
and the tracker keeps every backup from today and yesterday plus one a day for 14 days.
Cleanup Dry Run lists what would be deleted and deletes nothing. Cleanup Final asks first,
then deletes them for good. Both show a progress window, and they work only on the computer
with the main Genealogy folder, not on the USB drive.

On a Mac the build signs the app with a certificate it makes once in your login keychain
(FH Research Builder Signing), so the permission stays after a rebuild. The first build asks
"codesign wants to access key": type your Mac login password and click Always Allow.

Build the app
-------------
Double-click the build file for your computer:

  Mac:      Build FH Research Builder.command
            FH Research Builder.app appears here.
            If the Mac says it can't open the file, right-click it, choose Open, then Open.
  Windows:  Build FH Research Builder.bat
            A folder, FH Research Builder, appears here with FH Research Builder.exe inside.
            Keep that whole folder together.
            If a blue box says Windows protected your PC, click More info, then Run anyway.

The build file finds Python, installs what the app needs the first time, and builds the app.
If Python isn't installed yet, it opens the python.org download page: install Python, then
double-click the build file again. Run it again after updating the kit's scripts.
Quit FH Research Builder first: the build won't replace the app while it is open.

Build it on each kind of computer you use; a Mac can't make the Windows program.
Keep this folder at the top of your Genealogy folder, so the app finds your research by itself.
The user guide (Documents folder, Part 4, section 11) explains how to use it.
