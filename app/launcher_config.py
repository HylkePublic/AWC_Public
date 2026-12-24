"""launcher_config.py — paths, constants, version string, changelog, crash logging
and log archiving for AI Workflow Center, plus the small shared helpers
(color blending, uptime formatting, process creation flags).
Imported (star) by every other launcher module."""

import base64
import json
import math
import os
import re
import struct
import zlib
import queue
import random
import faulthandler
import subprocess
import sys
import threading
import traceback
import time
import shutil
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None


# Paths and folder layout
# The launcher itself lives in its own program folder; its logs live in a
# Logs subfolder beside it:
#   <app folder>\Logs\Active_logs   current session logs
#   <app folder>\Logs\Backup_logs   archived logs from previous sessions
#   <app folder>\Logs\Crash_logs    crash reports (one crash.log per session)
#   <app folder>\Icons             window icons (favicon.ico, icon-code.svg, png\icon-code-*.png)
# APP_DIR is the project root (parent of the app/ package directory), so
# Config/, Icons/, Logs/, IMG_outputs/ all resolve relative to the root.
APP_DIR = Path(__file__).resolve().parent.parent

# --- Service .bat auto-detection ---
# Candidate locations scanned on first boot, in order. The first existing
# .bat wins. Users can override any path in Config/User_config.txt or via
# the Settings tab.

def _user_profile() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home())))


def _drive_roots():
    roots = [Path("C:/"), Path("D/"), Path("E/")]
    return [r for r in roots if r.exists()]


LLAMA_BAT_CANDIDATES = [
    _user_profile() / "llama.cpp" / "llama Server.bat",
    _user_profile() / "llama.cpp" / "llama-server.bat",
    _user_profile() / "llama" / "llama Server.bat",
    _user_profile() / "Documents" / "llama.cpp" / "llama Server.bat",
] + [
    root / "llama.cpp" / "llama Server.bat" for root in _drive_roots()
] + [
    root / "llama.cpp" / "llama-server.bat" for root in _drive_roots()
] + [
    root / "llama" / "llama Server.bat" for root in _drive_roots()
]

OPENWEBUI_BAT_CANDIDATES = [
    _user_profile() / "OpenWebUI" / "start-openwebui.bat",
    _user_profile() / "OpenWebUI" / "start_openwebui.bat",
    _user_profile() / "openwebui" / "start-openwebui.bat",
    _user_profile() / "Documents" / "OpenWebUI" / "start-openwebui.bat",
] + [
    root / "OpenWebUI" / "start-openwebui.bat" for root in _drive_roots()
] + [
    root / "openwebui" / "start-openwebui.bat" for root in _drive_roots()
]

COMFY_BAT_CANDIDATES = [
    _user_profile() / "ComfyUI" / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat",
    _user_profile() / "ComfyUI" / "run_nvidia_gpu.bat",
    _user_profile() / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat",
    _user_profile() / "Documents" / "ComfyUI" / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat",
] + [
    root / "ComfyUI" / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat" for root in _drive_roots()
] + [
    root / "ComfyUI" / "run_nvidia_gpu.bat" for root in _drive_roots()
] + [
    root / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat" for root in _drive_roots()
]


def _first_existing(candidates):
    """Return the first candidate path that exists as a file, or empty string."""
    for candidate in candidates:
        try:
            if candidate.is_file():
                return str(candidate)
        except Exception:
            continue
    return ""


def detect_service_paths():
    """Scan candidate locations for each service's .bat file.
    Returns a dict with 'llama_bat', 'openwebui_bat', 'comfy_bat' keys.
    Empty string means not found — the user will need to set it manually."""
    return {
        "llama_bat": _first_existing(LLAMA_BAT_CANDIDATES),
        "openwebui_bat": _first_existing(OPENWEBUI_BAT_CANDIDATES),
        "comfy_bat": _first_existing(COMFY_BAT_CANDIDATES),
    }


# Detected at import time; used as defaults in DEFAULT_CONFIG.
# These are Path objects for backward compatibility with PROCESS_SPECS.
_detected = detect_service_paths()
LLAMA_BAT = Path(_detected["llama_bat"]) if _detected["llama_bat"] else Path("")
OPENWEBUI_BAT = Path(_detected["openwebui_bat"]) if _detected["openwebui_bat"] else Path("")
COMFY_BAT = Path(_detected["comfy_bat"]) if _detected["comfy_bat"] else Path("")
ROOT_DIR = LLAMA_BAT.parent if str(LLAMA_BAT) else APP_DIR

LOGS_ROOT = APP_DIR / "Logs"

LOG_DIR = LOGS_ROOT / "Active_logs"

BACKUP_LOG_DIR = LOGS_ROOT / "Backup_logs"

CRASH_LOG_DIR = LOGS_ROOT / "Crash_logs"

# EXR extraction batches land here: IMG_outputs\1, IMG_outputs\2, …
IMG_OUTPUTS_ROOT = APP_DIR / "IMG_outputs"

ICONS_DIR = APP_DIR / "Icons"

# User settings live in the Config folder beside the launcher.
CONFIG_DIR = APP_DIR / "Config"

THEME_FILE = CONFIG_DIR / "theme.txt"

TILE_MODE_FILE = CONFIG_DIR / "tile_mode.txt"

# Placeholder shown in the Log Viewer command input; PAD adds a small left
# margin so the placeholder text does not touch the input's left border.
INPUT_PLACEHOLDER = "type a command…"

INPUT_PLACEHOLDER_PAD = "  " + INPUT_PLACEHOLDER

# Which SVG file in the Icons folder backs which launch tile.
TILE_ICONS = {
    "llm": "icon-message-circle.svg",
    "comfy": "icon-palette.svg",
    "all": "icon-sparkles.svg",
}

# Every section shares the same margin on all four sides: OUTER_MARGIN from
# the window edge to a section box, INNER_MARGIN from a box to its content,
# SECTION_GAP between section boxes.
OUTER_MARGIN = 20

INNER_MARGIN = 16

SECTION_GAP = 20

# Side panel layout, aligned with the main panel: the side panel tab buttons
# start at the top of the Launch Services box, and all tab content ends at
# the bottom of the Launcher Activity box.
PANEL_TAB_TOP = 90
PANEL_CONTENT_BOTTOM = 688

# Launch tiles fill the Launch Services box horizontally (content area
# x 36..624 with 12px gaps).
TILE_W = 188

TILE_H = 120

TILE_Y = 124

TILE_ICON = 104

TILE_X = {"llm": 36, "comfy": 236, "all": 436}
# All user preferences live in Config\User_config.txt; Config\System_config.txt
# mirrors DEFAULT_CONFIG below and User_config.txt overrides it key by key.
USER_CONFIG_FILE = CONFIG_DIR / "User_config.txt"
SYSTEM_CONFIG_FILE = CONFIG_DIR / "System_config.txt"
CONFIG_KEYS = ("theme", "tile_mode", "llama_bat", "openwebui_bat", "comfy_bat")
DEFAULT_CONFIG = {
    "theme": "dark",
    "tile_mode": "text",
    "llama_bat": _detected["llama_bat"],
    "openwebui_bat": _detected["openwebui_bat"],
    "comfy_bat": _detected["comfy_bat"],
    # webpage interface (web_server.py): empty token = generated once and saved,
    # empty port = default WEB_PORT in web_server.py
    "web_token": "",
    "web_port": "",
}


def _parse_config_file(path):
    """Parse a simple `key = value` config file (# comments allowed)."""
    values = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    except Exception:
        pass
    return values


def write_system_config():
    """Create System_config.txt from DEFAULT_CONFIG if it does not exist yet."""
    try:
        if not SYSTEM_CONFIG_FILE.exists():
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            lines = [
                "# System_config.txt — default configuration of AI Workflow Center.",
                "# User_config.txt overrides these values key by key.",
                "",
            ]
            for key in CONFIG_KEYS:
                lines.append(f"{key} = {DEFAULT_CONFIG[key]}")
            SYSTEM_CONFIG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass


def load_config():
    """Merged config: DEFAULT_CONFIG <- System_config.txt <- User_config.txt
    (user file wins). Migrates the old theme.txt / tile_mode.txt if present."""
    values = dict(DEFAULT_CONFIG)
    values.update(_parse_config_file(SYSTEM_CONFIG_FILE))
    # legacy single-value files (theme.txt / tile_mode.txt hold just the value)
    try:
        name = THEME_FILE.read_text(encoding="utf-8").strip()
        if name:
            values["theme"] = name
    except Exception:
        pass
    try:
        mode = TILE_MODE_FILE.read_text(encoding="utf-8").strip()
        if mode in ("icons", "text"):
            values["tile_mode"] = mode
    except Exception:
        pass
    values.update(_parse_config_file(USER_CONFIG_FILE))
    for key in CONFIG_KEYS:
        values.setdefault(key, DEFAULT_CONFIG[key])
    return values


def save_user_config(values):
    """Write the merged config to User_config.txt, which takes priority over
    System_config.txt on the next start."""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        lines = [
            "# User_config.txt — your personal settings; these override System_config.txt.",
            "",
        ]
        for key in CONFIG_KEYS:
            lines.append(f"{key} = {values.get(key, DEFAULT_CONFIG[key])}")
        USER_CONFIG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass



# Crash logging: every uncaught exception (incl. Tk callback errors under
# pythonw) and every faulthandler dump lands in Logs/Crash_logs/crash.log.
def _crash_logger(exc_type, exc_value, exc_tb):
    try:
        CRASH_LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (CRASH_LOG_DIR / "crash.log").open("a", encoding="utf-8") as handle:
            handle.write(f"--- crash {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
            traceback.print_exception(exc_type, exc_value, exc_tb, file=handle)
            handle.write("\n")
    except Exception:
        pass
    if sys.stderr is not None:
        try:
            traceback.print_exception(exc_type, exc_value, exc_tb)
        except Exception:
            pass



sys.excepthook = _crash_logger

try:
    CRASH_LOG_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

try:
    _faulthandler_file = (CRASH_LOG_DIR / "crash.log").open("a", encoding="utf-8")
except Exception:
    _faulthandler_file = open(os.devnull, "w")

faulthandler.enable(all_threads=True, file=_faulthandler_file)

if hasattr(threading, "excepthook"):
    threading.excepthook = lambda args: _crash_logger(args.exc_type, args.exc_value, args.exc_traceback)


def _close_crash_log():
    """Stop faulthandler and close its file so Active_logs can be archived on exit
    (Windows cannot move a file that is still open)."""
    global _faulthandler_file
    try:
        faulthandler.disable()
    except Exception:
        pass
    handle = _faulthandler_file
    _faulthandler_file = None
    if handle is not None:
        try:
            handle.close()
        except Exception:
            pass



def archive_active_logs():
    """Session end: move every log in Active_logs into Backup_logs with an
    incremental numerical name, e.g. crash.log -> crash_0001.log,
    llama-server.log -> llama-server_0001.log, then start a fresh Active_logs."""
    try:
        BACKUP_LOG_DIR.mkdir(parents=True, exist_ok=True)
        LOG_DIR.mkdir(parents=True, exist_ok=True)
    except Exception:
        return
    for path in sorted(LOG_DIR.glob("*.log")):
        stem = path.stem
        taken = {p.stem for p in BACKUP_LOG_DIR.glob(f"{stem}_*.log")}
        index = 1
        while f"{stem}_{index:04d}" in taken:
            index += 1
        try:
            shutil.move(str(path), str(BACKUP_LOG_DIR / f"{stem}_{index:04d}.log"))
        except Exception:
            pass



# Service endpoints, timeouts and window/popup geometry
LLAMA_URLS = (
    "http://127.0.0.1:1235/health",
    "http://127.0.0.1:1235/v1/models",
)

OPENWEBUI_URL = "http://127.0.0.1:8080/"

COMFY_URLS = ("http://127.0.0.1:8188/",)

COMFY_TIMEOUT_SECONDS = 300

OPENWEBUI_BROWSER_URL = "http://localhost:8080"

LLAMA_TIMEOUT_SECONDS = 600

OPENWEBUI_TIMEOUT_SECONDS = 180

HTTP_POLL_SECONDS = 2

WINDOW_WIDTH = 660

PANEL_WIDTH = 560

# Side panel content uses the same outer margin as the main panel boxes,
# so both panels have identical left/right padding.
PANEL_MARGIN = OUTER_MARGIN
PANEL_CONTENT_WIDTH = PANEL_WIDTH - 2 * PANEL_MARGIN

WINDOW_HEIGHT = 740


WINDOW_ALPHA = 0.97

# Media file types the Data Viewer can read (metadata) and preview
MEDIA_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov"}

STOP_COOLDOWN_SECONDS = 2.0

# Stop actions wait this long after the popup appears before taskkill runs,
# so the "Stopping..." feedback is always visible even for near-instant stops.
STOP_POPUP_DELAY_SECONDS = 1.0

# Progress popup: a real separate popup window (Toplevel) placed at the
# bottom-right corner of the desktop work area (just above the Windows
# taskbar) with a margin; it is animated with a slide up/down on top of the
# grow/shrink.
POPUP_W = 360

POPUP_H = 96

POPUP_MARGIN = 16

POPUP_SLIDE = 48

# Popups get this fraction of the window alpha: more see-through than the
# main panel, so they sit lighter over whatever they float above.
POPUP_ALPHA_FACTOR = 0.85

# Key color for the popup window: the window/canvas background uses this color
# and is made transparent (-transparentcolor), so only the rounded popup
# panel is visible and the square window corners don't show.
POPUP_KEY_COLOR = "#FF00FF"

BUTTON_RADIUS = 6

# Single source of truth for the app name and version: edit WINDOW_TITLE only.
# The canvas header and the footer version are derived from this one string;
# the window title bar uses WINDOW_BAR_TITLE (program name + version only).
WINDOW_TITLE = "AI Workflow Center, server monitoring & data extraction v0.7.14b (beta)"

# VERSION is everything after the last " v" in the title, so it can carry a
# subtitle as well, e.g. "v0.6.22d (beta)".
VERSION = WINDOW_TITLE[WINDOW_TITLE.rindex(" v") + 1:]

APP_LABEL = WINDOW_TITLE[: -len(VERSION)].rstrip()

WINDOW_BAR_TITLE = f"{APP_LABEL.partition(',')[0].strip()} {VERSION}"


def _spec_cwd(bat_path):
    """Return the working directory for a service: the .bat's parent if set,
    otherwise the app directory as a safe fallback."""
    if bat_path and str(bat_path):
        return bat_path.parent
    return APP_DIR


PROCESS_SPECS = {
    "llama": {
        "label": "llama server",
        "bat": LLAMA_BAT,
        "cwd": _spec_cwd(LLAMA_BAT),
        "log": "llama-server.log",
        "match": ("llama server.bat", "llama-server", "llama_server", "llama.exe"),
        "urls": LLAMA_URLS,
    },
    "openwebui": {
        "label": "OpenWebUI",
        "bat": OPENWEBUI_BAT,
        "cwd": _spec_cwd(OPENWEBUI_BAT),
        "log": "openwebui.log",
        "match": ("open-webui", "OpenWebUI", "start-openwebui.bat"),
        "urls": (OPENWEBUI_URL,),
    },
    "comfy": {
        "label": "ComfyUI",
        "bat": COMFY_BAT,
        "cwd": _spec_cwd(COMFY_BAT),
        "log": "comfyui.log",
        "urls": COMFY_URLS,
        "match": ("ComfyUI_windows_portable", "run_nvidia_gpu.bat", "ComfyUI\\main.py"),
    },
}


LOG_SOURCES = {
    "llama server": "llama-server.log",
    "OpenWebUI": "openwebui.log",
    "ComfyUI": "comfyui.log",
}


# Characters used by the Matrix easter egg rain.
MATRIX_CHARS = "アカサタナハマヤラワイキシチニヒミリウエケセテネヘメレオコソトノホモヨロヲン0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$#*+=<>"

# Matrix easter egg pacing, in 30ms frames: a quick fade to black, then the
# letter rain on black, then a fade out into the matrix-themed panel. The
# fade-in + rain together are hard-capped at MATRIX_MAX_FRAMES (3 seconds).
MATRIX_FADE_FRAMES = 10

MATRIX_RAIN_FRAMES = 60

MATRIX_OUTRO_FRAMES = 15

MATRIX_MAX_FRAMES = 100


# Shown in the Extra panel's "Change log" tab, newest first.
CHANGELOG = [
    ("v0.7.14b (beta)", [
        "Matrix easter egg fixed: black cover now stays ABOVE the UI during rain (was lowered below it, exposing the old theme during the theme switch); theme change is fully hidden behind the black + falling letters",
        "Matrix rain letters now mutate as they fall (~15% chance per column per frame to change a character) — restores the classic Matrix shimmer instead of static letters",
        "Matrix rain performance: columns every 10px (was 8px), visibility tracking avoids redundant itemconfigure calls, fill colors only updated during outro fade (not every rain frame)",
    ]),
    ("v0.7.14a (beta)", [
        "Split the 4100-line ui.py monolith into 6 focused modules: ui_themes.py, ui_draw.py, ui_widgets.py, ui_window.py, ui_main_panel.py, ui_panels.py — ui.py is now a thin backward-compatible re-export",
        "Matrix easter egg optimized for smoothness: rain letters are pre-created once and updated via coords/itemconfigure (was delete+recreate ~960 items per frame); fades use a stipple overlay (was full draw_ui() redraw per frame); characters are stable per position (was random.choice flicker every frame)",
    ]),
    ("v0.7.13e (beta)", [
        "Performance: EXR extraction no longer makes the app laggy — vectorized the PNG writer (was a Python row-loop with O(n²) string concat holding the GIL), replaced per-pixel np.power sRGB with a 4096-entry lookup table (~50x faster), float32 instead of float64, GIL yield between files, grid refreshes throttled to 2/second, progress events throttled to 5/second",
    ]),
    ("v0.7.13d (beta)", [
        "Fixed: empty app window no longer flickers on launch — root is withdrawn immediately after Tk() creation, before LauncherApp initializes",
        "Image Extractor: added format info text — 'Works with CorridorKey Straight FG exports (RGBA, straight alpha). Output: 16-bit sRGB PNGs with alpha preserved.'",
        "Zoomed image viewer: scroll wheel and ← → arrow keys now cycle through images without needing to click away first; works in both Data Viewer and Image Extractor; wraps around at both ends",
    ]),
    ("v0.7.13c (beta)", [
        "Setup wizard now matches the main app's window chrome: DWM dark title bar (caption/border/text in theme colors), per-theme window alpha transparency, and favicon — all applied via the same code path as the main window",
        "Setup wizard buttons restyled as flat theme-colored buttons with hover color swap (Enter/Leave bindings), matching the canvas button aesthetic; Continue uses the launch role",
    ]),
    ("v0.7.13b (beta)", [
        "Fixed: main app window no longer flashes white during first-run setup — root stays withdrawn, wizard is a standalone window",
        "Fixed: setup wizard window enlarged (620x580) so all service rows and buttons are visible without cutoff",
        "Reorganized file structure: all Python modules moved into app/ subfolder; root now only has launch.bat, AI_Launcher.py, build_exe.py, requirements.txt — easy to find the launcher",
    ]),
    ("v0.7.13a (beta)", [
        "New first-run setup wizard: when service .bat paths are missing, a themed dialog appears before the main UI — browse for each service's .bat file, see found/missing status, or exit; paths save to User_config.txt immediately",
        "Added launch.bat: double-click to start the app with pythonw (no console window); auto-installs dependencies on first run",
        "Added build_exe.py: builds a standalone AIWorkflowCenter.exe via PyInstaller (pip install pyinstaller && python build_exe.py) for distribution to PCs without Python",
    ]),
    ("v0.7.12d (beta)", [
        "Fixed: 16-bit RGBA PNG writing — Pillow/imageio cannot handle 16-bit RGBA, replaced with a built-in PNG writer (struct + zlib) that writes proper 16-bit RGB/RGBA PNGs directly; imageio dependency removed",
    ]),
    ("v0.7.12c (beta)", [
        "Fixed: EXR extraction now reads and preserves the alpha channel — CorridorKey exports Straight FG (foreground with straight/unpremultiplied alpha), output PNGs are now RGBA when alpha is present",
        "Added channel diagnostics to crash.log: every EXR extraction now logs the available channel names for debugging",
    ]),
    ("v0.7.12b (beta)", [
        "Fixed: EXR extraction errors are now logged to Logs/Crash_logs/crash.log with full traceback, and the actual error message is shown in the extraction results instead of a silent failure",
    ]),
    ("v0.7.12a (beta)", [
        "Image Extractor now converts EXR to 16-bit sRGB PNGs entirely in Python using OpenEXR + numpy + imageio — no external tools required",
        "Removed the external converter path picker from Settings; the Image Extractor works out of the box after installing dependencies",
        "New dependencies in requirements.txt: OpenEXR, numpy, imageio (install with: pip install -r requirements.txt)",
    ]),
    ("v0.7.11a (beta)", [
        "Service .bat paths are now auto-detected on first boot: scans %USERPROFILE% and C:/D:/E:/ roots for llama.cpp, OpenWebUI and ComfyUI in their default install locations, instead of hardcoded C:\\DEV\\AI_Generation paths",
        "Drag & drop rebuilt on tkinterdnd2 (new dependency, see requirements.txt): replaces ~150 lines of raw Win32 WM_DROPFILES window subclassing with ~30 lines; drops now work reliably with window transparency and survive widget redraws",
        "Added .gitignore: excludes Logs/, IMG_outputs/, Config/User_config.txt, Python cache files and IDE/OS artifacts",
        "Added requirements.txt for pip dependency management",
        "Better error message when a service .bat path is not configured: directs the user to Settings → Service paths",
    ]),
    ("v0.7.10d (beta)", [
        "Change log backfilled retroactively: the archived single-file versions (v2.2 up to v6.5b) were diffed pairwise and their changes are now logged below as '(retro)' entries",
    ]),
    ("v0.7.10c (beta)", [
        "Galaxy theme removed from the desktop app on request (the webpage keeps it, where the CSS gradient background and border look right)",
    ]),
    ("v0.7.10b (beta)", [
        "Galaxy theme: window alpha lowered to 0.75 so the gradient window is clearly see-through (re-applied on every redraw so it can never drift), and the gradient container border slimmed to a 2px edge",
        "Webpage: Settings now lists every LAN address of the PC (192.168.x.x first) so a phone can use the right one; log hint added about the Windows Firewall; the page shows its own full URL in the footer",
    ]),
    ("v0.7.10a (beta)", [
        "Galaxy theme: window alpha lowered so the multi-colour gradient visibly blends with the desktop, and the gradient container border is now a thin 3px multi-colour edge (border_stops) instead of a thick band",
        "New square globe button in the top button row (left of the scissors), visible only while the webpage is on; it opens the webpage in the default browser",
        "Webpage: theme choice is local to the page now (no longer changes the desktop app); RAM shown in GB; per-service buttons start/stop/restart only that one service, with separate Launch LLM Stack / Launch ComfyUI buttons; log viewer split into service logs and a separate Launcher activity view; wrench button top-right opens a floating panel with the theme picker and credits; shorter 8-character access token",
        "Launcher Activity log is written to disk live (flushed per line) so the webpage activity view and stop/start messages appear immediately; service processes are started with PYTHONUNBUFFERED=1 so their log output reaches the log file right away",
        "Leak fixes: web job registry capped, EXR upload staging folders removed after extraction, old media uploads pruned, stale drag&drop wndproc registrations cleaned up on each redraw",
    ]),
    ("v0.7.9a (beta)", [
        "Optional webpage interface (new web_server.py), toggled with the Webpage button in Settings: open the shown URL from any phone, tablet or PC on the network; the page is responsive and mirrors all desktop themes (including a Matrix rain effect)",
        "Webpage can start/stop/restart services, tail the logs, run commands and upload media/EXR files (Data Viewer + Image Extractor with preview grid); services started from the webpage never open a browser page on the PC (AI_WORKFLOW_NO_BROWSER env var for the .bat + any opened window is closed again)",
        "Galaxy theme redone: one smooth multi-colour background gradient (bg_stops) with gradient container borders, no separate glow blobs",
        "Drag & drop: the drop target is now registered on the canvas AND every embedded widget window (log boxes, menus, grid), re-registered after each redraw, so drops and the drop cursor work again even with window transparency",
    ]),
    ("v0.7.8a (beta)", [
        "Log Viewer has its own side panel now, with a dedicated square button between the scissors and wrench buttons; the Extra panel keeps Settings and Change log",
        "New 'Galaxy' theme at the top of the theme dropdown (above Matrix): deep space purple with a vibrant pink/purple/orange/blue gradient background and glows",
        "Window transparency is back on every theme (per-theme alpha); drag & drop keeps working because the drop target is now also registered on the canvas child window",
        "Fixed: the Data Viewer zoom no longer leaves the metadata text floating above the zoomed image (embedded text windows are hidden while zoomed)",
    ]),
    ("v0.7.7a (beta)", [
        "Data Viewer: click the preview image to zoom it to fill the side panel; click anywhere to go back (same as the Image Extractor grid)",
        "Streaming updates refresh in place instead of redrawing the whole window per finished file (extractor grid, Data Viewer results), which also stops per-image drag & drop error spam in the log",
        "Drag & drop: window-proc pointers now use proper 64-bit ctypes signatures, and a drop error is reported in the log at most once instead of on every occurrence",
    ]),
    ("v0.7.6a (beta)", [
        "Image Extractor: converted PNGs now appear in the preview grid one by one as each file finishes, instead of all at once at the end",
        "Image Extractor: click a preview thumbnail to zoom it to fill the side panel; click anywhere to go back to the grid",
        "Fixed: the Extract button and the Data Viewer file dropdown no longer touch the right wall of their container (12px inset)",
    ]),
    ("v0.7.5b (beta)", [
        "Image Extractor grid: partially visible thumbnails are now clipped exactly at the container edge instead of being hidden entirely, and the grid uses the same themed scrollbar as the log viewers",
        "Settings tab: group buttons no longer clip outside their section containers (160px wide, 12px inset on both sides), and there is more space between the path list and the commands/hotkeys",
        "Side panel content uses the same outer margin as the main panel, so the panel has less left/right padding and matches the main panel",
    ]),
    ("v0.7.5a (beta)", [
        "Settings tab: buttons are grouped by relevance in section containers (Appearance, Service paths, Actions) with a caption and space between the groups",
        "Side panel aligned with the main panel: panel title/subtitle match the main header, tab buttons start at the top of the Launch Services box, and every tab's content ends at the bottom of the Launcher Activity box (log controls, change log, data viewer results, extractor preview grid)",
        "Image Extractor grid: thumbnails that would cross the container edge are no longer drawn, so more than 6 images never clip outside the container",
        "Drag & drop: the drop target is now also registered on the Tk client window (the window actually under the mouse) using the 64-bit-safe window-proc API, and drop errors are logged; the window stays opaque so Windows accepts drops",
        "Settings commands/hotkeys: the explanation text is removed, only the Commands: and Hotkeys: titles remain",
        "Double-click copy fixed: <Double-Button-1> is bound explicitly (event.num is the button number in Tk, so the old num==2 check never fired on a double-click); any canvas text can be copied again",
    ]),
    ("v0.7.4a (beta)", [
        "Drag & drop works again: the main window is now fully opaque, because a non-1.0 window alpha makes the window layered on Windows and layered windows never receive drops; every dropped item is now enumerated and either used or reported",
        "Dropped but unused items (unsupported file type, extra folders, missing paths) are reported in the Launcher Activity log and in the status line of the tool tab; a startup check logs if drop registration failed",
        "Dropping several media files at once loads them all into the Data Viewer; a dropdown on the file row switches between them",
        "Side panel tabs now have a divider line and more space below them, so tab buttons and the content below can no longer be mixed up",
        "Settings tab: commands and hotkeys sit side by side in two columns, one entry per line",
        "The matrix theme now switches the UI colors only once its fade-to-black is fully completed",
        "Hover tooltips are hidden while the matrix effect is playing",
        "Data Viewer shows a preview of the loaded image to the right of the metadata text (videos get no preview)",
        "Image Extractor shows the PNGs of the latest run in a scrollable grid (3 per row, mouse wheel) under the status line",
        "The stop (x) button in the Systems rows is vertically centered again (1px glyph nudge)",
    ]),
    ("v0.7.3a (beta)", [
        "Switching between the Extra's and Tools side panels no longer closes the first panel with a jump before opening the second; the window width only animates when a panel actually opens or closes",
        "Side panels expand/retract more smoothly (20 animation steps)",
        "Settings tab buttons follow the tab-button structure again: rows of at most 3 buttons (164px), with the current paths listed underneath the buttons and without explanation comments",
        "Light theme: the launch tiles, the play buttons in the Systems rows, the log dropdown, the Send button and the Extract button are inline with the other buttons again; blue is only used for the selected tab / open panel",
        "Image Extractor tab: the explanation box and the 'PNGs are saved to…' line are removed",
        "The Extract button no longer touches the right border; it has the same 24px padding as the Browse button on the left",
        "Every button now has a hover tooltip",
        "Double-click any text on the canvas (status, version, buttons…) to copy it to the clipboard; the log boxes are real text widgets and stay selectable as before",
    ]),
    ("v0.7.2a (beta)", [
        "Settings tab: the path buttons (llama Path, OpenWebUI Path, ComfyUI Path) and the action buttons (Open Logs, Kill all services, Restart Launcher, Exit Launcher) are now rows of buttons side by side instead of one long list; the current paths are listed underneath the path buttons",
        "Hover explanations are now small popup windows instead of floating canvas text, so they stay readable in every theme",
        "Drag & drop from Explorer now also attaches while the window is still starting up (the drop target is enabled as soon as the window is mapped)",
        "Light theme: the launch buttons (LLM stack, ComfyUI, Everything, active tab) are a soft tint with dark text instead of full blue, inline with the other buttons; Open Logs, Restart Launcher and Exit Launcher now match the other Settings buttons",
        "Every log/results box and its scrollbar now use the same padding throughout the program",
        "Fixed: the version footer and the copyright now sit on the same baseline",
        "Side panels expand and retract more smoothly (more animation steps, lighter per-step resize)",
    ]),
    ("v0.7.1a (beta)", [
        "Settings tab: you can now pick your own .bat files for the llama server, OpenWebUI and ComfyUI; the current paths stay the defaults. Button explanations moved to hover tooltips, and the chosen paths show next to the buttons",
        "All preferences now live in Config\\User_config.txt (theme, tile mode, paths); Config\\System_config.txt mirrors the defaults and User_config.txt takes priority over it",
        "Tools panel: both drop boxes accept drag & drop from Explorer (Windows) — drop a media file for the Data Viewer or a folder for the Image Extractor; the Image Extractor no longer has its own log box, everything feeds the Launcher Activity live tail; both tool boxes now line up with the bottom of the Launcher Activity section",
        "The resizable-window mode is removed for now",
        "Fixed: opening/closing a side panel no longer re-shows the loading popup during the slide animation",
        "Fixed: the version footer is below the Launcher Activity section again, inline with the copyright",
        "Fixed: the scissors button icon now points diagonally like the wrench",
        "Fixed: the hotkey list explains that F1-F5 start/stop their services, and there is space between it and the credits",
        "ComfyUI usage now shows GPU before CPU/RAM so the columns read consistently",
        "Matrix easter egg: falling letters that have left the window are destroyed instead of piling up",
    ]),
    ("v0.7.0a (beta)", [
        "Renamed to AI Workflow Center, server monitoring & data extraction; the version v0.7.0a (beta) shows in the window title bar, the header, the footer and this change log",
        "The single launcher script is split into modules beside AI_Launcher.py (config, themes, log handler, services, UI widgets, panels, tools backend)",
        "New Tools panel (scissors button next to the Extra's wrench, only one side panel open at a time): Data Viewer reads the AI metadata (prompts, seed, checkpoint, LoRAs, CFG, size) of the latest PNG/JPEG/WebP/GIF/MP4/MOV; Image Extractor converts every .exr in a chosen folder to PNGs in IMG_outputs\\# with a Success/Failed status",
        "Both tools report progress in the Launcher Activity live tail and through the loading popup",
        "New Window: Resizable toggle in Settings: grow the window up to 1080px wide, content stays centered, and the activity live tail stretches to the bottom",
        "Crash logs moved to Logs\\Crash_logs, separate from Active_logs and Backup_logs",
        "Fixed: scrollbar thumbs now reach the very bottom of the trough",
        "Fixed: the Launcher Activity live tail no longer scrolls back to the top when a side panel opens or closes",
        "Fixed: minimizing now reliably hides the window to the system tray",
        "Fixed: the command input placeholder no longer touches the left border",
    ]),
    ("v0.6.22d (beta)", [
        "The launcher is now marked as beta software: v0.6.22d (beta), shown in the window title bar, the canvas header, the footer and this change log",
        "Fresh installs now default to the text launch tiles (LLM / imgGen / Both); the SVG icons are one click away via the Tiles toggle in Settings",
        "F-key hotkeys: F1 llama server on/off, F2 OpenWebUI on/off, F3 LLM stack on/off, F4 ComfyUI on/off, F5 everything on/off, F6 restart launcher",
        "Fixed: the Launcher Activity log box was drawn past the bottom of its container, so the live tail clipped outside the panel",
        "Fixed: the CPU/RAM/GPU and uptime columns no longer flash empty on redraws (Extra's panel toggle, tab switches, dropdown menus, service changes)",
        "The live-tail pause button is now a small square pause/play button at the left of the Log Viewer command input bar",
    ]),
    ("v6.22c", [
        "Fixed another startup crash on Windows: the GUID struct was defined inside TrayIcon, but nested class bodies cannot see enclosing class names (NameError at import); GUID now lives at module level",
    ]),
    ("v6.22b", [
        "Fixed a startup crash on Windows: ctypes.wintypes has no GUID attribute on every Python build, which killed the launcher at import; TrayIcon now defines its own GUID struct (NOTIFYICONDATAW layout verified: 976 bytes on x64)",
    ]),
    ("v6.22a", [
        "Settings tab: a 'Tiles' toggle switches the launch tiles between the SVG icons and text labels (LLM / imgGen / Both); the choice is saved in Config/tile_mode.txt",
        "Margins truly unified now: 20px from the window edge, 16px inside a section box, 20px between sections, on every side",
        "The golden border of the Launch-both tile is now 1px, as sleek as every other border",
        "The Log Viewer dropdown menu measures its real height, so no empty strip is left under the last entry",
        "The play / restart / stop mini buttons moved to the right of the status text in the Systems section",
        "System Status renamed to Systems, with column headers: Usage, Uptime, Status, Options",
        "No more bullet dots in front of the service names",
        "Per-service CPU / RAM (and GPU for ComfyUI) usage, shown left of the uptime counters",
        "Matrix easter egg: the tile icons now fade with the panel instead of flashing at the end of the fade",
        "Settings tab: new 'Open Logs' button (opens the Logs folder) and 'Restart Launcher' button; 'Exit program' renamed to 'Exit Launcher'",
        "Logs moved one level deeper: Logs/Active_logs and Logs/Backup_logs",
        "Log Viewer: error lines are highlighted, and a pause/resume button under the input bar freezes the live tail",
        "Minimizing the window now hides it to the system tray instead of the taskbar (left-click the tray icon to restore)",
    ]),
    ("v6.21a", [
        "Launch tiles now fill the Launch Services box horizontally (180x128, 12px gaps); the Launch-both tile has the same background as the other tiles with a golden border",
        "All sections (Launch Services, System Status, Launcher Activity) now share the same margins: 28px outer, 20px inner, 20px between sections",
        "Tile icons are larger (112px) and rendered at 8x supersampling with a cached alpha channel, so they are smoother and theme recolors stay instant",
        "Fixed: the tile buttons flashed during the Matrix easter egg (the icons were re-rasterized per fade color on every frame; they are now hidden while the egg fades)",
        "The Launcher Activity log is exported to Backup_logs when the program closes (archived as launcher-activity_0001.log etc.)",
    ]),
    ("v6.20a", [
        "The window is fixed-size again; the resizable-window experiment is reverted",
        "Launch tiles are much larger now (132x132, spread across the whole Launch Services box); System Status moved down and Launcher Activity shrank to make room",
        "SVG tile icons are now rasterized with 4x supersampling into an anti-aliased PNG image, so they render smooth instead of pixellated, and are re-rendered in the current theme color on every redraw",
        "All themes have a slight window transparency again (alpha 0.97; Light stays at 0.90)",
        "Matrix easter egg outro: the letters keep falling while they fade out with the black",
    ]),
    ("v6.19a", [
        "Launch tiles are true squares now (84x84, centered in the Launch Services box) and the SVG icons actually fill them: the icon parser now handles transform attributes and <use>/<defs> references, which the Material-style 512-viewBox SVGs need to render at full size",
        "The Extra button's ✕ and the status rows' ▶ play glyph are drawn in the themed muted color like the wrench instead of hardcoded white",
        "Matrix easter egg outro fixed: the rain freezes and fades out together with the black, so the ending no longer stutters and no letters fall after the black has faded out",
        "All themes except Light are now fully opaque (window alpha 1.0); Light keeps its semi-transparent look",
    ]),
    ("v6.18a", [
        "Launch Services buttons are now bigger square tiles showing your SVG icons from the Icons folder (icon-message-circle.svg, icon-palette.svg, icon-sparkles.svg), drawn on the canvas in theme colors; Launcher Activity gave up some height for the tiles and the System Status box is a few px shorter at the bottom",
        "Settings tab buttons (theme dropdown, Kill all services, Exit program) are now the same size as the tab buttons above them",
        "The copyright line is drawn after the Extra panel, so it shows in the bottom-right corner of the expanded panel instead of vanishing behind it",
        "The play glyph in the status rows is smaller now, matching the stop (×) and recycle (⟳) glyphs",
        "Matrix easter egg: about a third fewer letters, spread out over time (varied speeds and head starts); some fade out before reaching the bottom",
        "The selected theme is saved to Config/theme.txt and restored during the startup loading popup",
        "The window is now resizable; the current size is the minimum size",
    ]),
    ("v6.17a", [
        "Extra's button shows an ✕ while the panel is open and turns back into the wrench when closed",
        "Matrix easter egg: the theme switches to Matrix only once the fade-to-black is fully opaque (in the middle of the transition, so it can be seen switching), and the falling letters are twice as dense",
        "Theme dropdown: no more empty strip under Matrix; the menu height is measured from its real content",
        "Scrollbars are drawn on the canvas in theme colors now (the classic tk.Scrollbar rendered pure white on some Windows/Tk builds); click the trough to page, drag the thumb to scroll",
        "The copyright line slides to the right edge when the Extra panel opens",
        "Voilet Respawn theme is a little less transparent (window alpha 0.98)",
        "System Status moved below Launch Services; every service row has a mini play (▶) / stop (×) square button left of its status text, plus a recycle (⟳) restart button while running, each with its own launch/stop/restart popup",
    ]),
    ("v6.16a", [
        "Fixed: the Extra's wrench button never appeared — the copyright line used time.localtime().year (struct_time has no .year), so draw_ui aborted with an AttributeError right before the button was drawn; scheduled-callback exceptions now also land in Active_logs/crash.log instead of vanishing under pythonw",
        "Window and popup title bars now use Icons/favicon.ico as the window icon (icon-code PNGs as fallback)",
    ]),
    ("v6.15a", [
        "Fixed: the Extra's wrench button and bottom bar disappeared — tk.Scrollbar has no -activeforeground option, and that TclError aborted draw_ui halfway",
        "Main window now opens centered on the screen (work area, so above the taskbar)",
        "Browser pages opened by the service .bat files (127.0.0.1:8188 / localhost:8080) are centered on the screen a few seconds after the service is ready",
        "Launcher activity shows a welcome line when the main panel is revealed",
        "Log Viewer dropdown now defaults to the most recently booted service (ComfyUI over OpenWebUI over llama server)",
        "New: per-service uptime next to each status row (e.g. 'up 3m 12s'), refreshed every 500ms",
    ]),
    ("v6.14a", [
        "Window title bar is painted in the theme colors (caption, text, border) via the Windows DWM attributes",
        "Startup: the whole window stays hidden until the loading popup has fully closed; a 45s safety net reveals it if the scan never finishes",
        "Popups are more transparent now (85% of the window alpha) so they don't dominate your content",
        "Bottom bar: version text moved to the bottom-left; bottom-right shows 'Copyright © <current year> Studio Hylke' with a dynamic year",
        "New theme 'Voilet Respawn' (dark purple), listed above Matrix in the theme dropdown; theme names are capitalized labels now",
        "Bloodmoon theme is darker and more red",
        "Matrix easter egg: dropdown menu, log viewer, live tail and scrollbars stay hidden during the whole fade-to-black and rain",
        "Themed scrollbars added on the right edge of the launcher activity log, the Log Viewer tail and the Change log",
        "Theme hint next to the dropdown shortened to 'Pick a theme: Dark, Light & more available'",
    ]),
    ("v6.13a", [
        "Matrix easter egg reworked: a quick fade to black first, then the green letter rain on black, then a fade out into the matrix-themed panel; any click skips the effect",
        "Popups now sit just above the Windows taskbar (bottom-right of the desktop work area) instead of over it",
        "Dark theme is graphite with a subtle blue tint again, less blue than the old dark blue",
    ]),
    ("v6.12c", [
        "Fixed freeze when stopping a service: slow taskkill/PID-scan work no longer runs under the process lock, so the UI thread never blocks; a slow shutdown no longer reports a false 'check the log' error",
        "Matrix easter egg: letters fall over the current theme with a fading background (no instant black), capped at 3 seconds",
        "Theme transparency tuned: bloodmoon/matrix 0.95, medieval 0.96, dark 0.985, light 0.90",
        "Dark theme is graphite gray now instead of dark blue",
        "Popups appear at the bottom-right corner of the desktop screen, not the window",
    ]),
    ("v6.12b", [
        "Settings theme selector is now a dropdown listing all five themes (with the current one marked), no more blind cycling",
        "Bloodmoon and Matrix themes are now fully opaque (window alpha 1.0)",
        "Popup windows get real rounded corners via a transparent window background, so the square window corners no longer show",
        "Matrix easter egg: much denser rain over the whole visible panel, hard-capped at 5 seconds; the theme switches only after full coverage",
    ]),
    ("v6.12a", [
        "New themes: Medieval (dark brown), Bloodmoon (dark red) and Matrix (black & green); the theme button cycles through all five",
        "Matrix theme easter egg: classic green falling letters fill the window top-to-bottom, then the Matrix theme stays; switching theme cancels it instantly",
        "Popups stay put when you move the main window; they are placed once at the bottom-right corner and only re-anchor when the window is resized (Extra panel)",
    ]),
    ("v6.11a", [
        "Startup loading popup now advances after every service it has checked (per-service progress % and 'checked X (n/3)' step text)",
        "Note: popups are separate windows but stay anchored to the main window's bottom-right corner on purpose (they follow moves/resizes)",
    ]),
    ("v6.10a", [
        "Progress popups are now real separate popup windows at the bottom-right of the window (with a margin), sliding up/down while growing/shrinking",
        "Fail-safe text shortened to one line: 'Kill switch: checks and kills all services'",
        "Credits simplified to: Clanker / Clanker Supervisor: Hylke",
        "Extra's tab buttons and log dropdown now span the full content width, lining up with the log viewer, send button and version text",
        "Extra button icon changed from the cogwheel glyph to a wrench",
    ]),
    ("v6.9a", [
        "Stop buttons always show the 'Stopping...' popup first; the stop itself starts about a second later so the feedback is always visible",
        "Window title bar shows only 'Server Control Center v...' (the subtitle stays inside the main panel)",
        "Startup loading popup fully closes before the main panel becomes visible",
        "Settings tab: Credits section added (Clanker, Clanker supervisor Hylke); shorter fail-safe text that fits beside the Kill all button",
        "Fixed: 'LIVE TAIL' label no longer overlaps the version text in the Extra panel",
    ]),
    ("v6.8a", [
        "Startup: main panel stays hidden behind the loading popup until the running-services check is done",
        "Extra button is now a small square cogwheel; panel slides out/in",
        "New 'Change log' tab in the Extra panel (this list); popups grow/shrink",
        "Settings tab reformatted; fail-safe text next to its button; Exit program button added",
        "Version text moves into the Extra panel while it is open",
    ]),
    ("v6.7a", [
        "Launcher folder is now its own program folder; logs live in Active_logs and are archived to Backup_logs on exit (crash_0001.log …)",
        "Startup loading popup while checking for already-running services (command line + HTTP port)",
        "Adopted services are tracked by PID: buttons show Running and can stop them",
        "Fixed: ComfyUI stuck in 'Starting' after stopping the LLM stack (stale cancel event) — this also unblocked the fail-safe",
        "Fixed: fail-safe 'Kill all services' no longer blocked by the busy state",
        "Stop buttons show a popup and log 'stopped' when done; launcher no longer opens a second browser tab",
        "Light mode is semi-transparent blue; dropdown renders above the log viewer; version in one place (WINDOW_TITLE)",
    ]),
    ("v6.6b", [
        "Fixed: launching ComfyUI after a stop left it 'Starting' forever and locked every action as busy",
        "Fail-safe kill always allowed, even mid-start/stop",
        "Safety net: services stuck in 'Starting' past their readiness timeout are force-resolved",
    ]),
    ("v6.6a", [
        "Fixed: startup scan no longer matches its own PowerShell query (false 'all running')",
        "Window title 'Server Control Center, Local AI Edition'; single WINDOW_TITLE drives title, header and footer version",
        "Loading bar hides as soon as OpenWebUI validates; log dropdown renders above the log viewer (window item)",
    ]),
    ("v6.5c", [
        "Removed the repeating watchdog thread (source of native crashes under pythonw)",
        "Canvas hit-testing instead of tag_bind; popup progress bar; startup adoption of running services",
    ]),
    ("v6.5b (retro)", [
        "Embedded widget windows (log tail, command input) are detached from the canvas before being destroyed, fixing a native access violation on redraw",
        "ComfyUI startup now waits for HTTP readiness at 127.0.0.1:8188 and reports ready/exited/timeout in the activity log",
        "Main panel split into LAUNCH SERVICES and LAUNCHER ACTIVITY sections",
    ]),
    ("v6.5a (retro)", [
        "Launch progress bar: start/update/hide_progress, lingering 8 seconds after a confirmed launch",
        "Log-source dropdown in the activity panel to pick which service log is tailed",
    ]),
    ("v6.5 (retro)", [
        "LAUNCH CONTROLS section with Launch LLM Stack / Launch ComfyUI / Launch both buttons",
        "Window resize is size-only now (no +x/+y from winfo), fixing the window jumping back to the primary monitor on negative-x displays",
    ]),
    ("v5-stable (retro, snapshot)", [
        "Stable snapshot of the v3 line: AI Workflow branding, Launch Everything / Stop Everything buttons, dark semi-transparent and light theme toggle",
    ]),
    ("v6.4 (retro)", [
        "Hover/click moved to canvas-level hit-testing (button_at + motion/press/release handlers) instead of per-item tag_bind, fixing stale bindings after a redraw and a native crash from itemconfigure on deleted items",
    ]),
    ("v6.3-classic (retro, side branch)", [
        "Text-tile variant with Launch Everything / Stop Everything labels",
    ]),
    ("v6.3 (retro)", [
        "Fixed an infinite hover->draw->event repaint storm: canvas items under the pointer are never moved/raised with coords()/tag_raise()",
    ]),
    ("v6.2 (retro)", [
        "Button action failures are logged to crash.log instead of vanishing silently under pythonw",
    ]),
    ("v6.1 / v6 (retro)", [
        "Crash guard around canvas redraws (_closed flag + guarded _draw wrapper)",
    ]),
    ("v5.6 (retro)", [
        "Window title shows the live version string",
    ]),
    ("v5.5 (retro)", [
        "Watchdog startup logged to crash.log",
    ]),
    ("v5.4 (retro)", [
        "Internal cleanup pass, no user-facing change",
    ]),
    ("v5.3 (retro)", [
        "Global excepthook writes uncaught exceptions to crash.log",
    ]),
    ("v5.2 (retro)", [
        "safe_after scheduling helper + _closed guard, so callbacks firing after the window closed can no longer touch Tk",
    ]),
    ("v5.1 (retro)", [
        "Per-service status colours (starting/running/stopped) in the systems list",
        "Idle launch buttons drawn outline-only with coloured text, no filler",
    ]),
    ("v3.1 (retro)", [
        "Renamed to AI Control Center; launcher crash log (launcher_crash.log)",
        "Size-only window geometry: re-applying +x/+y no longer fights the window manager while dragging",
        "'Launch both' button; dark semi-transparent and light themes",
        "Cooldown work is marshalled to the UI thread instead of touching Tk from the worker thread",
    ]),
    ("v3.0 (retro)", [
        "Already-running services are adopted by matching process command lines (llama-server, OpenWebUI, ComfyUI_windows_portable/run_nvidia_gpu.bat) instead of only tracking self-started PIDs",
        "Theme palettes with launch/gold/danger button roles; per-service status rows",
    ]),
    ("v2.4 (retro)", [
        "Starting/stopping states with a busy guard and a cooldown between actions",
        "Per-button Starting…/Stopping… feedback; Stop LLM Stack / Stop ComfyUI buttons",
    ]),
    ("v2.3 (retro)", [
        "Live server log panel: tail the selected process, with auto-scroll",
        "Open logs / Close logs buttons; Launch LLM Stack / Launch ComfyUI / Launch Everything buttons",
        "LAUNCHER ACTIVITY + LIVE TAIL panel layout",
    ]),
    ("v2.2 (retro, baseline)", [
        "First archived version: start/stop the llama server, OpenWebUI and ComfyUI via their .bat files, with process-tree stop",
        "Dark/light mode toggle, activity log with a 'Check log' button",
    ]),
]


# Shared helpers
# Status/role color tables (used by the UI and the log handler)
STATUS_TEXT = {
    "stopped": "Stopped",
    "starting": "Starting…",
    "running": "Running",
    "stopping": "Stopping…",
    "error": "Check log",
}

STATUS_COLOR = {
    "stopped": "muted",
    "starting": "starting",
    "running": "running",
    "stopping": "starting",
    "error": "error",
}

ROLE_FILL = {
    "launch": ("launch", "launch_hover", "launch_fg"),
    "gold": ("gold", "gold_hover", "gold_fg"),
    "danger": ("danger", "danger_hover", "white"),
    "primary": ("accent", "accent_hover", "white"),
    "ghost": ("panel", "button_hover", "muted"),
    "secondary": ("button", "button_hover", "fg"),
}

def batch_command(path):
    return f'cmd.exe /d /c call "{path}"'



def creation_flags():
    if os.name != "nt":
        return 0
    return getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)



def format_uptime(seconds):
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"up {hours}h {minutes:02d}m"
    if minutes:
        return f"up {minutes}m {secs:02d}s"
    return f"up {secs}s"



# Lines in the Log Viewer matching this get the error highlight.
ERROR_LINE_RE = re.compile(r"(?i)(error|exception|traceback|fatal|failed)")



def _quantize_color(color, step=48):
    """Snap a #rrggbb color to a coarse grid so the per-color icon image cache
    stays tiny while the matrix egg fades (the icons then fade smoothly with
    the panel instead of flashing on/off)."""
    d = color.lstrip("#")
    if len(d) != 6:
        return color
    return "#" + "".join(
        f"{min(255, (int(d[i:i + 2], 16) // step) * step):02x}" for i in (0, 2, 4)
    )



def blend_colors(first, second, amount):
    amount = max(0.0, min(1.0, amount))
    first = first.lstrip("#")
    second = second.lstrip("#")
    channels = []
    for index in (0, 2, 4):
        a = int(first[index:index + 2], 16)
        b = int(second[index:index + 2], 16)
        channels.append(round(a + (b - a) * amount))
    return "#" + "".join(f"{channel:02X}" for channel in channels)



# star-import also re-exports the underscore helpers (_crash_logger etc.)
__all__ = [n for n in dir() if not n.startswith("__")]
