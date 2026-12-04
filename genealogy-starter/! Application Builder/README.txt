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
FH Research Builder is a window with buttons that builds research logs, stories, family
evaluations and tracker rows from the data files Claude saves. The Rebuild buttons only remake
files from that saved data. The Ask Claude buttons (Rerun Research, Write Story, Evaluate
Family) send a request about the chosen person to Claude, which does the new work.
The research itself is done by Claude. To start it, type a name and PID under the list
and click Research in Claude: the app opens a new chat in the Claude desktop app and sends
the request. On a Mac, the first time, the app opens System Settings > Privacy & Security >
Accessibility: turn on FH Research Builder, then quit and reopen the app. If it can't send,
it copies the request for you to paste.

The window has two tabs at the top. Builder is the screen described above. Upload Status
lists every person in the tracker, with whether their log, story and Family Evaluation are
uploaded to FamilySearch Memories (a date), not uploaded, out of date (a newer version was
made after the upload) or not known. Use Show to list only what still needs uploading, and
the "Uploaded Today" buttons to record an upload you made yourself. Double-click a person
to open them on the Builder tab.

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

Build it on each kind of computer you use; a Mac can't make the Windows program.
Keep this folder at the top of your Genealogy folder, so the app finds your research by itself.
The user guide (Documents folder, Part 4, section 11) explains how to use it.
