! Application Builder
=====================

This folder holds the Mac and Windows command files that build the FH Research Builder app.
WARNING: Do not move the application from this folder. Make a desktop shortcut instead.
  - The app finds your research from here.
  - On a Mac: Each rebuild puts a fresh copy here, so a moved copy goes out of date.
  - On Windows: Moving only FH Research Builder.exe breaks it.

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
evaluations and tracker rows from the data files Claude saves.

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
