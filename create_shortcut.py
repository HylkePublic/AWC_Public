"""create_shortcut.py — create a Windows desktop shortcut for AI Workflow Center.

Run once:  python create_shortcut.py

Creates a shortcut on your Desktop that launches the app via pythonw.exe
directly — no console window, no batch file. Can be pinned to taskbar.
"""

import os
import sys
from pathlib import Path


def main():
    if os.name != "nt":
        print("This script is for Windows only.")
        sys.exit(1)

    app_dir = Path(__file__).resolve().parent
    script_path = app_dir / "AI_Launcher.py"
    icon_path = app_dir / "Icons" / "favicon.ico"

    if not script_path.exists():
        print(f"Error: {script_path} not found")
        sys.exit(1)

    desktop = Path(os.environ.get("USERPROFILE", "")) / "Desktop"
    shortcut_path = desktop / "AI Workflow Center.lnk"

    # Find pythonw.exe
    pythonw = Path(sys.executable).parent / "pythonw.exe"
    if not pythonw.exists():
        pythonw = Path(sys.executable)  # fallback to python.exe

    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(str(shortcut_path))
        shortcut.TargetPath = str(pythonw)
        shortcut.Arguments = f'"{script_path}"'
        shortcut.WorkingDirectory = str(app_dir)
        if icon_path.exists():
            shortcut.IconLocation = str(icon_path)
        shortcut.Description = "AI Workflow Center — server monitoring & data extraction"
        shortcut.save()
        print(f"Shortcut created: {shortcut_path}")
        print("Double-click it to launch — no console window.")
    except ImportError:
        # Fallback: use VBScript via cscript
        vbs_path = app_dir / "_create_shortcut.vbs"
        vbs_content = f'''
Set shell = CreateObject("WScript.Shell")
Set link = shell.CreateShortcut("{shortcut_path}")
link.TargetPath = "{pythonw}"
link.Arguments = "{script_path}"
link.WorkingDirectory = "{app_dir}"
'''
        if icon_path.exists():
            vbs_content += f'link.IconLocation = "{icon_path}"\n'
        vbs_content += 'link.Save\n'

        vbs_path.write_text(vbs_content)
        os.system(f'cscript //nologo "{vbs_path}"')
        vbs_path.unlink()
        print(f"Shortcut created: {shortcut_path}")


if __name__ == "__main__":
    main()
