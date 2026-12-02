#!/bin/bash
# Build FH Research Builder on a Mac. Double-click this file in Finder.
# It finds Python, installs what the app needs (once), builds FH Research Builder.app
# in this folder, then shows it. Keep this file in Genealogy/! Application Builder.

HERE="$(cd "$(dirname "$0")" && pwd)"
finish() { echo; read -n 1 -s -r -p "Press any key to close this window."; echo; exit "$1"; }

TOOLS="$HERE/../_tools"
if [ ! -f "$TOOLS/build_app.py" ]; then
  echo "Can't find _tools/build_app.py."
  echo "Keep this file in the ! Application Builder folder at the top of your Genealogy folder."
  finish 1
fi

# Use the newest Python from python.org (its window toolkit is up to date); Homebrew's next.
PY=""; BEST=-1
for c in /Library/Frameworks/Python.framework/Versions/3.*/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  [ -x "$c" ] || continue
  minor=$("$c" -c 'import sys, tkinter; print(sys.version_info[1])' 2>/dev/null) || continue
  if [ "$minor" -gt "$BEST" ]; then BEST=$minor; PY="$c"; fi
done

if [ -z "$PY" ]; then
  echo "Python from python.org is not installed yet."
  echo
  echo "1. The download page is opening now. Download and install the newest Python for macOS."
  echo "2. When it has finished, double-click this file again."
  open "https://www.python.org/downloads/"
  finish 1
fi

cd "$TOOLS" && "$PY" -u build_app.py
status=$?
if [ $status -eq 0 ]; then
  echo
  echo "FH Research Builder is ready. Double-click it in the folder that is opening now."
  open "$HERE"
fi
finish $status
