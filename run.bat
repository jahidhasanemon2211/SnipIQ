@echo off
rem One-click start: sets everything up the first time, then runs SnipIQ.
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
    echo First-time setup, please wait a few minutes...
    py -3.13 -m venv venv || py -3 -m venv venv || (
        echo Python was not found. Install Python 3.13 from https://www.python.org/downloads/
        echo and tick "Add python.exe to PATH", then run this file again.
        pause
        exit /b 1
    )
    venv\Scripts\python.exe -m pip install --upgrade pip
    venv\Scripts\python.exe -m pip install -r requirements.txt || (
        echo Install failed. Check your internet connection and try again.
        pause
        exit /b 1
    )
)
start "" venv\Scripts\pythonw.exe main.py
