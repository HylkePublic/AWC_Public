@echo off
rem Launches the AI Workflow Center WinUI app from whatever branch is
rem currently checked out. Does NOT pull, fetch or switch branches.
cd /d "%~dp0"
winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
if errorlevel 1 (
    echo.
    echo Launch failed ^(see messages above^). Press any key to close this window.
    pause >nul
)
