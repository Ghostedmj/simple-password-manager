@echo off
rem Double-click this file to open the password manager.
cd /d "%~dp0"

rem Find Python: try the "py" launcher first, then "python".
set PY=
where py >nul 2>nul && set PY=py
if not defined PY (where python >nul 2>nul && set PY=python)
if not defined PY (
    echo Python is not installed.
    echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
    pause
    exit /b 1
)

rem Install the two libraries the first time (quick no-op afterwards).
%PY% -c "import cryptography, pyperclip" 2>nul || (
    echo Installing required libraries, one moment...
    %PY% -m pip install --quiet cryptography pyperclip
)

rem Open the window without leaving a console behind.
start "" %PY%w password_manager_gui.py 2>nul || start "" %PY% password_manager_gui.py
