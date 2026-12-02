@echo off
rem Build FH Research Builder on Windows. Double-click this file in File Explorer.
rem It finds Python, installs what the app needs (once), builds the program in this
rem folder, then shows it. Keep this file in Genealogy\! Application Builder.
setlocal
set "HERE=%~dp0"
set "TOOLS=%HERE%..\_tools"

if not exist "%TOOLS%\build_app.py" (
  echo Can't find _tools\build_app.py.
  echo Keep this file in the ! Application Builder folder at the top of your Genealogy folder.
  goto fail
)

rem The py launcher comes with Python from python.org. The "python" command can be a
rem Microsoft Store shortcut that isn't Python, so each one is tested before it is used.
set "PY="
py -3 -c "import tkinter" >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import tkinter" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python from python.org is not installed yet.
  echo.
  echo 1. The download page is opening now. Download and install the newest Python for Windows.
  echo    Keep the default settings, and press Enter for any questions in the black window.
  echo 2. When it has finished, double-click this file again.
  start "" "https://www.python.org/downloads/"
  goto fail
)

pushd "%TOOLS%"
%PY% -u build_app.py
set "STATUS=%ERRORLEVEL%"
popd
if not "%STATUS%"=="0" goto fail

echo.
echo FH Research Builder is ready. Open the FH Research Builder folder that is opening now
echo and double-click FH Research Builder.exe. Keep that whole folder together.
start "" "%HERE%"
echo.
pause
exit /b 0

:fail
echo.
pause
exit /b 1
