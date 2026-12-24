"""build_exe.py — build a standalone Windows .exe using PyInstaller.

Usage:
    pip install pyinstaller
    python build_exe.py

Output: dist/AIWorkflowCenter.exe (single file, no console window)

The .exe bundles Python, Tkinter, and all dependencies. Users don't need
Python installed. First run will still show the setup wizard for .bat paths.
"""

import subprocess
import sys
import os

APP_NAME = "AIWorkflowCenter"
ENTRY_POINT = "AI_Launcher.py"
ICON = "Icons/favicon.ico"

# Hidden imports that PyInstaller might miss
HIDDEN_IMPORTS = [
    "tkinterdnd2",
    "OpenEXR",
    "numpy",
    "PIL",
]


def main():
    # Check if PyInstaller is installed
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller not installed. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # Build command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        f"--name={APP_NAME}",
        f"--icon={ICON}",
        "--paths=app",
    ]

    for imp in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", imp])

    # Include the Icons folder and Config template
    cmd.extend(["--add-data", "Icons;Icons"])
    cmd.extend(["--add-data", "Config/System_config.txt;Config"])

    cmd.append(ENTRY_POINT)

    print("Building:", " ".join(cmd))
    subprocess.check_call(cmd)

    exe_path = os.path.join("dist", f"{APP_NAME}.exe")
    if os.path.exists(exe_path):
        size_mb = os.path.getsize(exe_path) / (1024 * 1024)
        print(f"\nSuccess! Built {exe_path} ({size_mb:.1f} MB)")
        print("\nTo distribute:")
        print(f"  1. Copy {exe_path} to the target PC")
        print("  2. Run it — the setup wizard will guide first-time configuration")
    else:
        print("Build failed - check output above")
        sys.exit(1)


if __name__ == "__main__":
    main()
