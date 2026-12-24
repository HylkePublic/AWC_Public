' AI Workflow Center — hidden launcher
' Double-click this file instead of launch.bat.
' Launches the app via pythonw with NO console window whatsoever.

Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)

' Run pythonw hidden (0 = hide window, False = don't wait)
shell.Run "pythonw """ & appDir & "\AI_Launcher.py""", 0, False
