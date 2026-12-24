@echo off
REM AI Workflow Center launcher
REM Runs the app with pythonw (no console window).
REM Requires Python 3.10+ with tkinter and dependencies from requirements.txt

cd /d "%~dp0"

REM Check if pythonw is available
where pythonw >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo Error: Python is not installed or not in PATH.
    echo Install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

REM Check if dependencies are installed
pythonw -c "import tkinterdnd2, OpenEXR, numpy" 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo Installing dependencies...
    python -m pip install -r requirements.txt
    if %ERRORLEVEL% NEQ 0 (
        echo Error: Failed to install dependencies.
        pause
        exit /b 1
    )
)

REM Launch the app
start "" pythonw AI_Launcher.py
