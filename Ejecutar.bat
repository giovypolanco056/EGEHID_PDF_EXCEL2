@echo off
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
    start "" /B pyw main.py
    exit
)

where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" /B pythonw main.py
    exit
)

where python >nul 2>&1
if %errorlevel%==0 (
    start "" /B pythonw.exe main.py
    exit
)