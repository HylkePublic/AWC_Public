"""build_exe.py — build a standalone Windows .exe using PyInstaller.

Usage (on Windows):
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

# Hidden imports that PyInstaller's static analysis might miss.
# The app/ modules are found via sys.path manipulation in AI_Launcher.py,
# which PyInstaller can't follow — so list them explicitly.
HIDDEN_IMPORTS = [
    # Third-party dependencies
    "tkinterdnd2",
    "OpenEXR",
    "numpy",
    # App modules (in app/ subdirectory)
    "launcher_config",
    "services",
    "log_handler",
    "tools_backend",
    "setup_wizard",
    "web_server",
    # Split UI modules
    "ui",
    "ui_themes",
    "ui_draw",
    "ui_widgets",
    "ui_window",
    "ui_main_panel",
    "ui_panels",
]


def main():
    if os.name != "nt":
        print("WARNING: This script must be run on Windows to produce a .exe")
        print("PyInstaller builds for the host platform only.")
        sys.exit(1)

    # Check if PyInstaller is installed
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller not installed. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # Find tkinterdnd2's Tk extension DLLs — these must be bundled as data
    tkdnd_data = []
    try:
        import tkinterdnd2
        tkdnd_dir = os.path.dirname(tkinterdnd2.__file__)
        for root, _dirs, files in os.walk(tkdnd_dir):
            for f in files:
                if f.endswith((".dll", ".so", ".dylib")):
                    src = os.path.join(root, f)
                    rel = os.path.relpath(src, tkdnd_dir)
                    dest = os.path.join("tkinterdnd2", os.path.dirname(rel))
                    tkdnd_data.append((src, dest))
    except ImportError:
        print("WARNING: tkinterdnd2 not installed — drag & drop won't work in the exe")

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

    # Include tkinterdnd2 binary files
    for src, dest in tkdnd_data:
        cmd.extend(["--add-data", f"{src};{dest}"])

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
