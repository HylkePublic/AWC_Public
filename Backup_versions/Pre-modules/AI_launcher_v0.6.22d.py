import base64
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
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None

ROOT_DIR = Path(r"C:\DEV\AI_Generation")
# The launcher itself lives in its own program folder; its logs live in a
# Logs subfolder beside it:
#   <app folder>\Logs\Active_logs   current session logs
#   <app folder>\Logs\Backup_logs   archived logs from previous sessions (crash_0001.log …)
#   <app folder>\Icons             window icons (favicon.ico, icon-code.svg, png\icon-code-*.png)
APP_DIR = Path(__file__).resolve().parent
LLAMA_BAT = ROOT_DIR / "llama Server.bat"
OPENWEBUI_BAT = ROOT_DIR / "OpenWebUI" / "start-openwebui.bat"
COMFY_BAT = ROOT_DIR / "ComfyUI" / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat"
LOGS_ROOT = APP_DIR / "Logs"
LOG_DIR = LOGS_ROOT / "Active_logs"
BACKUP_LOG_DIR = LOGS_ROOT / "Backup_logs"
ICONS_DIR = APP_DIR / "Icons"
# User settings live in the Config folder beside the launcher.
CONFIG_DIR = APP_DIR / "Config"
THEME_FILE = CONFIG_DIR / "theme.txt"
TILE_MODE_FILE = CONFIG_DIR / "tile_mode.txt"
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
# Launch tiles fill the Launch Services box horizontally (content area
# x 36..624 with 12px gaps).
TILE_W = 188
TILE_H = 120
TILE_Y = 124
TILE_ICON = 104
TILE_X = {"llm": 36, "comfy": 236, "all": 436}


def _crash_logger(exc_type, exc_value, exc_tb):
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (LOG_DIR / "crash.log").open("a", encoding="utf-8") as handle:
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
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass
try:
    _faulthandler_file = (LOG_DIR / "crash.log").open("a", encoding="utf-8")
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
WINDOW_HEIGHT = 740
WINDOW_ALPHA = 0.97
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
WINDOW_TITLE = "Server Control Center, Local AI Edition v0.6.22d (beta)"
# VERSION is everything after the last " v" in the title, so it can carry a
# subtitle as well, e.g. "v0.6.22d (beta)".
VERSION = WINDOW_TITLE[WINDOW_TITLE.rindex(" v") + 1:]
APP_LABEL = WINDOW_TITLE[: -len(VERSION)].rstrip()
WINDOW_BAR_TITLE = f"{APP_LABEL.partition(',')[0].strip()} {VERSION}"

PROCESS_SPECS = {
    "llama": {
        "label": "llama server",
        "bat": LLAMA_BAT,
        "cwd": ROOT_DIR,
        "log": "llama-server.log",
        "match": ("llama server.bat", "llama-server", "llama_server", "llama.exe"),
        "urls": LLAMA_URLS,
    },
    "openwebui": {
        "label": "OpenWebUI",
        "bat": OPENWEBUI_BAT,
        "cwd": OPENWEBUI_BAT.parent,
        "log": "openwebui.log",
        "match": ("open-webui", "OpenWebUI", "start-openwebui.bat"),
        "urls": (OPENWEBUI_URL,),
    },
    "comfy": {
        "label": "ComfyUI",
        "bat": COMFY_BAT,
        "cwd": COMFY_BAT.parent,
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

THEMES = {
    # Dark: graphite with a subtle blue tint (less blue than the old dark blue)
    "dark": {
        "bg": "#14161B",
        "panel": "#1C2027",
        "log": "#0F1116",
        "glow": "#363C48",
        "fg": "#F2F4F8",
        "muted": "#96A0B4",
        "accent": "#8FA0C0",
        "launch": "#232833",
        "launch_hover": "#2D3442",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#20242D",
        "button_hover": "#2A303C",
        "border": "#2E3542",
        "running": "#42D39A",
        "starting": "#F2C14E",
        "error": "#FF7070",
        "danger": "#7E2F2F",
        "danger_hover": "#9A3B3B",
        "white": "#FFFFFF",
        "input_bg": "#0C0E13",
    },
    # Light theme: semi-transparent blue (window alpha is lowered in light mode,
    # see apply_window_alpha) as the counter-theme to the dark one. No pure white.
    "light": {
        "bg": "#B7D2EF",
        "panel": "#CFE1F8",
        "log": "#C0D8F4",
        "glow": "#8FB8EA",
        "fg": "#12233A",
        "muted": "#4A6486",
        "accent": "#2F66D0",
        "launch": "#2A4A7E",
        "launch_hover": "#3A5F9E",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#221A04",
        "button": "#B4CEEE",
        "button_hover": "#9FBFEA",
        "border": "#8AB1DC",
        "running": "#0E7A4E",
        "starting": "#8F5E00",
        "error": "#C43D3D",
        "danger": "#C05555",
        "danger_hover": "#AC4343",
        "white": "#FFFFFF",
        "input_bg": "#D5E5F8",
    },
    # Medieval: dark brown with warm amber accents
    "medieval": {
        "bg": "#1A120B",
        "panel": "#2A1D12",
        "log": "#140D07",
        "glow": "#5A3A1A",
        "fg": "#F0E2CC",
        "muted": "#A98F6F",
        "accent": "#D08A3E",
        "launch": "#3A2412",
        "launch_hover": "#54331A",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#2E2013",
        "button_hover": "#3E2C1A",
        "border": "#4A3520",
        "running": "#7BC96F",
        "starting": "#E0A84E",
        "error": "#FF7070",
        "danger": "#7E2F2F",
        "danger_hover": "#9A3B3B",
        "white": "#FFFFFF",
        "input_bg": "#120B06",
        "alpha": 0.97,
    },
    # Bloodmoon: darker, more saturated blood red with pale rose text
    "bloodmoon": {
        "bg": "#120409",
        "panel": "#1C070F",
        "log": "#0D0306",
        "glow": "#4A1019",
        "fg": "#F8D8DC",
        "muted": "#B07880",
        "accent": "#F0304E",
        "launch": "#2A0A12",
        "launch_hover": "#430F1D",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#220810",
        "button_hover": "#300B18",
        "border": "#3A0E18",
        "running": "#6FCF97",
        "starting": "#E8A34E",
        "error": "#FF5050",
        "danger": "#6E2428",
        "danger_hover": "#8A2E33",
        "white": "#FFFFFF",
        "input_bg": "#0A0205",
        "alpha": 0.97,
    },
    # Voilet Respawn: dark purple with a violet accent
    "voilet_respawn": {
        "bg": "#0E0918",
        "panel": "#191029",
        "log": "#0A0613",
        "glow": "#332052",
        "fg": "#EAE3FA",
        "muted": "#9C8CC4",
        "accent": "#A06BFF",
        "launch": "#241543",
        "launch_hover": "#33205E",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#1B1233",
        "button_hover": "#271A47",
        "border": "#382763",
        "running": "#5CE8A4",
        "starting": "#E8C15A",
        "error": "#FF6B81",
        "danger": "#5E2440",
        "danger_hover": "#7A2E55",
        "white": "#FFFFFF",
        "input_bg": "#090512",
        "alpha": 0.97,
    },
    # Matrix: pure black with terminal green
    "matrix": {
        "bg": "#000000",
        "panel": "#031007",
        "log": "#010A03",
        "glow": "#0A3D16",
        "fg": "#7CFF9E",
        "muted": "#3E9E58",
        "accent": "#22FF66",
        "launch": "#062B10",
        "launch_hover": "#0A4218",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#04180A",
        "button_hover": "#07240F",
        "border": "#0F5522",
        "running": "#39FF6E",
        "starting": "#D4FF4E",
        "error": "#FF5555",
        "danger": "#5A1F1F",
        "danger_hover": "#7A2A2A",
        "white": "#EFFFF2",
        "input_bg": "#000800",
        "alpha": 0.97,
    },
}

# Theme cycle order used by the settings theme button.
THEME_ORDER = ("dark", "light", "medieval", "bloodmoon", "voilet_respawn", "matrix")

# Display labels for the theme dropdown and the theme button.
THEME_LABELS = {
    "dark": "Dark",
    "light": "Light",
    "medieval": "Medieval",
    "bloodmoon": "Bloodmoon",
    "voilet_respawn": "Voilet Respawn",
    "matrix": "Matrix",
}


def theme_label(name):
    return THEME_LABELS.get(name, name)

# Characters used by the Matrix easter egg rain.
MATRIX_CHARS = "アカサタナハマヤラワイキシチニヒミリウエケセテネヘメレオコソトノホモヨロヲン0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$#*+=<>"
# Matrix easter egg pacing, in 30ms frames: a quick fade to black, then the
# letter rain on black, then a fade out into the matrix-themed panel. The
# fade-in + rain together are hard-capped at MATRIX_MAX_FRAMES (3 seconds).
MATRIX_FADE_FRAMES = 10
MATRIX_RAIN_FRAMES = 60
MATRIX_OUTRO_FRAMES = 15
MATRIX_MAX_FRAMES = 100

STATUS_TEXT = {
    "stopped": "Stopped",
    "starting": "Starting…",
    "running": "Running",
    "stopping": "Stopping…",
    "error": "Check log",
}

# Shown in the Extra panel's "Change log" tab, newest first.
CHANGELOG = [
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
]

STATUS_COLOR = {
    "stopped": "muted",
    "starting": "starting",
    "running": "running",
    "stopping": "starting",
    "error": "error",
}

ROLE_FILL = {
    "launch": ("launch", "launch_hover", "white"),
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


def http_responding(url):
    request = urllib.request.Request(url, headers={"User-Agent": "AI-Workflow-Launcher/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            return 100 <= response.status < 600
    except urllib.error.HTTPError as exc:
        exc.close()
        return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def wait_for_http(process, urls, timeout_seconds, cancel_event):
    deadline = time.monotonic() + timeout_seconds
    while True:
        if cancel_event.is_set():
            return "cancelled"
        if process is None or process.poll() is not None:
            return "exited"
        for url in urls:
            if http_responding(url):
                return "ready"
        if time.monotonic() >= deadline:
            return "timeout"
        time.sleep(HTTP_POLL_SECONDS)


def stop_process_tree(process):
    """Force-stop a process tree. Deliberately never raises: taskkill /F was
    already delivered, and if a child lingers past the wait the monitor picks
    up its exit. A slow shutdown (e.g. ComfyUI unloading torch) is normal,
    not an error."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
            check=False,
        )
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
        return
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()


def pids_matching_commandline(patterns):
    """Return process ids whose command line contains any of the patterns (Windows)."""
    if os.name != "nt":
        return []
    pids = set()
    for pattern in patterns:
        escaped = pattern.replace("'", "''").replace("%", "[_%]").replace("_", "[_]")
        # Exclude the querying shell itself: its own command line contains the
        # pattern text, which otherwise makes every check report a false match.
        script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and "
            f"($_.CommandLine -like '*{escaped}*') -and $_.ProcessId -ne $PID "
            "-and $_.Name -notlike '*powershell*' -and $_.Name -notlike 'pwsh*' "
            "} | ForEach-Object { $_.ProcessId }"
        )
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=creation_flags(),
            )
        except Exception:
            continue
        for line in (result.stdout or "").splitlines():
            line = line.strip()
            if line.isdigit():
                pids.add(int(line))
    return sorted(pids)


def sample_all_process_usage():
    """One PowerShell call returning {pid: (working_set_bytes, cpu_seconds,
    command_line)} for every process that has a command line. Filtering by the
    service patterns happens in Python. Empty dict off Windows."""
    if os.name != "nt":
        return {}
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine } | "
        "ForEach-Object { \"$($_.ProcessId)`t$($_.WorkingSetSize)`t"
        "$([math]::Round(($_.KernelModeTime+$_.UserModeTime)/10000000,3))`t"
        "$($_.CommandLine)\" }"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=10, creationflags=creation_flags(),
        )
    except Exception:
        return {}
    out = {}
    for line in (result.stdout or "").splitlines():
        parts = line.split("\t")
        if len(parts) >= 4 and parts[0].isdigit():
            try:
                out[int(parts[0])] = (int(parts[1]), float(parts[2]), "\t".join(parts[3:]))
            except ValueError:
                continue
    return out


def gpu_utilization():
    """Total GPU utilization percent from nvidia-smi, or None if unavailable."""
    if os.name != "nt":
        return None
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, creationflags=creation_flags(),
        )
        return int(result.stdout.strip().splitlines()[0])
    except Exception:
        return None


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


def rounded_points(x, y, width, height, radius):
    radius = max(0, min(radius, width / 2, height / 2))
    points = []
    corners = (
        (x + width - radius, y + radius, -90),
        (x + width - radius, y + height - radius, 0),
        (x + radius, y + height - radius, 90),
        (x + radius, y + radius, 180),
    )
    for center_x, center_y, start_angle in corners:
        for angle in range(start_angle, start_angle + 91, 10):
            radians = math.radians(angle)
            points.extend(
                (
                    center_x + radius * math.cos(radians),
                    center_y + radius * math.sin(radians),
                )
            )
    return points


def draw_rounded(canvas, x, y, box_width, box_height, radius, **kwargs):
    return canvas.create_polygon(
        rounded_points(x, y, box_width, box_height, radius),
        smooth=True,
        splinesteps=24,
        **kwargs,
    )


def _mat_mul(m1, m2):
    """Compose two 2D affine matrices (m1 applied after m2).
    Matrix (a, b, c, d, e, f): x' = a*x + c*y + e, y' = b*x + d*y + f."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _mat_apply(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def _svg_transform_matrix(text):
    """Parse an SVG transform attribute into a single affine matrix."""
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not text:
        return m
    for name, args in re.findall(r"([A-Za-z]+)\s*\(([^)]*)\)", text):
        vals = [float(v) for v in re.split(r"[\s,]+", args.strip()) if v]
        if name == "translate" and vals:
            t = (1.0, 0.0, 0.0, 1.0, vals[0], vals[1] if len(vals) > 1 else 0.0)
        elif name == "scale" and vals:
            t = (vals[0], 0.0, 0.0, vals[1] if len(vals) > 1 else vals[0], 0.0, 0.0)
        elif name == "rotate" and vals:
            a = math.radians(vals[0])
            t = (math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 0.0, 0.0)
            if len(vals) >= 3:
                cx, cy = vals[1], vals[2]
                t = _mat_mul(_mat_mul((1, 0, 0, 1, cx, cy), t), (1, 0, 0, 1, -cx, -cy))
        elif name == "matrix" and len(vals) >= 6:
            t = tuple(float(v) for v in vals[:6])
        elif name == "skewX" and vals:
            t = (1.0, 0.0, math.tan(math.radians(vals[0])), 1.0, 0.0, 0.0)
        elif name == "skewY" and vals:
            t = (1.0, math.tan(math.radians(vals[0])), 0.0, 1.0, 0.0, 0.0)
        else:
            continue
        m = _mat_mul(m, t)
    return m


_SVG_CACHE = {}


def _svg_tokens(data):
    """Split an SVG path 'd' string into command letters and number tokens."""
    tokens = []
    i, n = 0, len(data)
    while i < n:
        ch = data[i]
        if ch.isspace() or ch == ",":
            i += 1
            continue
        if ch.isalpha():
            tokens.append(ch)
            i += 1
            continue
        j = i + 1 if ch in "+-" else i
        while j < n and data[j].isdigit():
            j += 1
        if j < n and data[j] == ".":
            j += 1
            while j < n and data[j].isdigit():
                j += 1
        if j == i or (j == i + 1 and data[i] in "+-"):
            i += 1
            continue
        tokens.append(data[i:j])
        i = j
    return tokens


def _cubic_points(p0, p1, p2, p3, segments=10):
    pts = []
    for k in range(1, segments + 1):
        t = k / segments
        mt = 1.0 - t
        pts.append((
            mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
            mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return pts


def _quad_points(p0, p1, p2, segments=8):
    pts = []
    for k in range(1, segments + 1):
        t = k / segments
        mt = 1.0 - t
        pts.append((
            mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
            mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1],
        ))
    return pts


def _arc_points(x1, y1, rx, ry, phi_deg, large, sweep, x2, y2, segments=12):
    """SVG elliptical arc (endpoint parameterization) flattened to points."""
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [(x2, y2)]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(phi_deg)
    dx, dy = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = math.cos(phi) * dx + math.sin(phi) * dy
    y1p = -math.sin(phi) * dx + math.cos(phi) * dy
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if bool(large) == bool(sweep):
        co = -co
    cxp = co * rx * y1p / ry
    cyp = -co * ry * x1p / rx
    cx = math.cos(phi) * cxp - math.sin(phi) * cyp + (x1 + x2) / 2.0
    cy = math.sin(phi) * cxp + math.cos(phi) * cyp + (y1 + y2) / 2.0

    def angle(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        norm = math.sqrt((ux * ux + uy * uy) * (vx * vx + vy * vy))
        a = math.acos(max(-1.0, min(1.0, dot / norm if norm else 1.0)))
        return -a if ux * vy - uy * vx < 0 else a

    theta1 = angle(1.0, 0.0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dtheta = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dtheta > 0:
        dtheta -= 2 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2 * math.pi
    pts = []
    for k in range(1, segments + 1):
        t = theta1 + dtheta * k / segments
        pts.append((
            math.cos(phi) * rx * math.cos(t) - math.sin(phi) * ry * math.sin(t) + cx,
            math.sin(phi) * rx * math.cos(t) + math.cos(phi) * ry * math.sin(t) + cy,
        ))
    return pts


def _svg_path_polylines(d):
    """Flatten an SVG path 'd' string into a list of polylines [(x, y), ...]."""
    tokens = _svg_tokens(d)
    polylines = []
    current = None
    x = y = 0.0
    sx = sy = 0.0
    prev_c2 = None
    prev_q = None
    i = 0
    cmd = None

    def take():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    def ensure():
        nonlocal current
        if current is None:
            current = [(x, y)]

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd.upper() == "Z":
                if current:
                    current.append((sx, sy))
                    if len(current) > 1:
                        polylines.append(current)
                    current = None
                x, y = sx, sy
                prev_c2 = prev_q = None
                cmd = None
                continue
        if cmd is None:
            i += 1
            continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            nx, ny = take(), take()
            if rel:
                nx += x
                ny += y
            if current and len(current) > 1:
                polylines.append(current)
            current = [(nx, ny)]
            x, y = nx, ny
            sx, sy = nx, ny
            cmd = "l" if rel else "L"
            prev_c2 = prev_q = None
        elif c == "L":
            nx, ny = take(), take()
            if rel:
                nx += x
                ny += y
            ensure()
            current.append((nx, ny))
            x, y = nx, ny
            prev_c2 = prev_q = None
        elif c == "H":
            nx = take() + (x if rel else 0.0)
            ensure()
            current.append((nx, y))
            x = nx
            prev_c2 = prev_q = None
        elif c == "V":
            ny = take() + (y if rel else 0.0)
            ensure()
            current.append((x, ny))
            y = ny
            prev_c2 = prev_q = None
        elif c == "C":
            x1, y1, x2, y2, nx, ny = (take() for _ in range(6))
            if rel:
                x1 += x; y1 += y; x2 += x; y2 += y; nx += x; ny += y
            ensure()
            current.extend(_cubic_points((x, y), (x1, y1), (x2, y2), (nx, ny)))
            prev_c2 = (x2, y2)
            prev_q = None
            x, y = nx, ny
        elif c == "S":
            x2, y2, nx, ny = (take() for _ in range(4))
            if rel:
                x2 += x; y2 += y; nx += x; ny += y
            x1, y1 = (2 * x - prev_c2[0], 2 * y - prev_c2[1]) if prev_c2 else (x, y)
            ensure()
            current.extend(_cubic_points((x, y), (x1, y1), (x2, y2), (nx, ny)))
            prev_c2 = (x2, y2)
            prev_q = None
            x, y = nx, ny
        elif c == "Q":
            x1, y1, nx, ny = (take() for _ in range(4))
            if rel:
                x1 += x; y1 += y; nx += x; ny += y
            ensure()
            current.extend(_quad_points((x, y), (x1, y1), (nx, ny)))
            prev_q = (x1, y1)
            prev_c2 = None
            x, y = nx, ny
        elif c == "T":
            nx, ny = take(), take()
            if rel:
                nx += x
                ny += y
            x1, y1 = (2 * x - prev_q[0], 2 * y - prev_q[1]) if prev_q else (x, y)
            ensure()
            current.extend(_quad_points((x, y), (x1, y1), (nx, ny)))
            prev_q = (x1, y1)
            prev_c2 = None
            x, y = nx, ny
        elif c == "A":
            rx, ry, rot, large, sweep, nx, ny = (take() for _ in range(7))
            if rel:
                nx += x
                ny += y
            ensure()
            current.extend(_arc_points(x, y, rx, ry, rot, large, sweep, nx, ny))
            x, y = nx, ny
            prev_c2 = prev_q = None
        else:
            i += 1
    if current and len(current) > 1:
        polylines.append(current)
    return polylines


def svg_icon_shapes(path, box_x, box_y, box_w, box_h):
    """Parse a stroke-based SVG icon into drawable polylines scaled to fit
    the given box. Handles viewBox scaling, transform attributes on any
    element, and <use href="#id"> references, so Material-style icons wrapped
    in <defs><g transform="...">...</g></defs><use .../> render at full size
    too. Returns [(points, stroke_width), ...]; the stroke color is applied
    by the caller so icons follow the theme. Cached per box."""
    key = (str(path), box_x, box_y, box_w, box_h)
    if key in _SVG_CACHE:
        return _SVG_CACHE[key]
    shapes = []
    try:
        import xml.etree.ElementTree as ET
        root = ET.parse(str(path)).getroot()
        vb = (root.get("viewBox") or "0 0 24 24").split()
        vb_x, vb_y, vb_w, vb_h = (float(v) for v in vb)
        scale = min(box_w / vb_w if vb_w else 1.0, box_h / vb_h if vb_h else 1.0)
        ox = box_x + (box_w - vb_w * scale) / 2.0 - vb_x * scale
        oy = box_y + (box_h - vb_h * scale) / 2.0 - vb_y * scale

        def tr(pts):
            return [(ox + px * scale, oy + py * scale) for px, py in pts]

        def walk(elem, sw, mat, seen):
            tag = elem.tag.split("}")[-1]
            if tag in ("defs", "symbol", "metadata", "title", "desc"):
                return  # not rendered directly, only through <use>
            sw = float(elem.get("stroke-width", sw))
            m = _mat_mul(mat, _svg_transform_matrix(elem.get("transform")))
            m_scale = math.sqrt(abs(m[0] * m[3] - m[1] * m[2])) or 1.0

            def tp(pts):
                return tr([_mat_apply(m, px, py) for px, py in pts])

            if tag == "path":
                for line in _svg_path_polylines(elem.get("d", "")):
                    if len(line) > 1:
                        shapes.append((tp(line), sw * m_scale * scale))
            elif tag == "circle":
                cx, cy, r = float(elem.get("cx", 0)), float(elem.get("cy", 0)), float(elem.get("r", 0))
                pts = [(cx + r * math.cos(2 * math.pi * k / 24.0),
                        cy + r * math.sin(2 * math.pi * k / 24.0)) for k in range(25)]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "ellipse":
                cx, cy = float(elem.get("cx", 0)), float(elem.get("cy", 0))
                rx, ry = float(elem.get("rx", 0)), float(elem.get("ry", 0))
                pts = [(cx + rx * math.cos(2 * math.pi * k / 24.0),
                        cy + ry * math.sin(2 * math.pi * k / 24.0)) for k in range(25)]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "line":
                pts = [(float(elem.get("x1", 0)), float(elem.get("y1", 0))),
                       (float(elem.get("x2", 0)), float(elem.get("y2", 0)))]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "rect":
                rx, ry = float(elem.get("x", 0)), float(elem.get("y", 0))
                w, h = float(elem.get("width", 0)), float(elem.get("height", 0))
                pts = [(rx, ry), (rx + w, ry), (rx + w, ry + h), (rx, ry + h), (rx, ry)]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag in ("polygon", "polyline"):
                raw = elem.get("points", "").replace(",", " ").split()
                pts = [(float(raw[k]), float(raw[k + 1])) for k in range(0, len(raw) - 1, 2)]
                if tag == "polygon" and pts:
                    pts.append(pts[0])
                if len(pts) > 1:
                    shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "use":
                href = elem.get("href") or elem.get("{http://www.w3.org/1999/xlink}href") or ""
                ref = href.lstrip("#")
                if ref and ref not in seen:
                    target = None
                    for cand in root.iter():
                        if cand.get("id") == ref:
                            target = cand
                            break
                    if target is not None:
                        ux = float(elem.get("x", 0) or 0)
                        uy = float(elem.get("y", 0) or 0)
                        walk(target, sw, _mat_mul(m, (1.0, 0.0, 0.0, 1.0, ux, uy)), seen | {ref})
            for child in elem:
                walk(child, sw, m, seen)

        walk(root, float(root.get("stroke-width", "2")), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), set())
    except Exception:
        shapes = []
    _SVG_CACHE[key] = shapes
    return shapes


def _hex_rgb(color):
    d = color.lstrip("#")
    return int(d[0:2], 16), int(d[2:4], 16), int(d[4:6], 16)


def _png_rgba(width, height, rgba):
    """Encode raw RGBA bytes as a PNG (pure stdlib, alpha channel included)."""
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type 0 (none)
        raw += rgba[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


_SVG_ALPHA_CACHE = {}


def _svg_icon_alpha(path, box_w, box_h, supersample):
    """Per-pixel coverage alpha (bytearray of box_w*box_h) for a stroke SVG
    icon, supersampled. Cached per (file, size, factor) because coverage
    does not depend on color; recoloring only reuses this alpha channel."""
    key = (str(path), box_w, box_h, supersample)
    cached = _SVG_ALPHA_CACHE.get(key)
    if cached is not None:
        return cached
    ss = supersample
    w, h = box_w * ss, box_h * ss
    shapes = svg_icon_shapes(path, 0, 0, w, h)
    cov = [0.0] * (w * h)
    for pts, sw in shapes:
        half = sw / 2.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            seg2 = dx * dx + dy * dy
            minx = max(0, int(math.floor(min(x0, x1) - half - 1)))
            maxx = min(w - 1, int(math.ceil(max(x0, x1) + half + 1)))
            miny = max(0, int(math.floor(min(y0, y1) - half - 1)))
            maxy = min(h - 1, int(math.ceil(max(y0, y1) + half + 1)))
            for py in range(miny, maxy + 1):
                row = py * w
                for px in range(minx, maxx + 1):
                    if seg2 == 0:
                        d = math.hypot(px - x0, py - y0)
                    else:
                        t = ((px - x0) * dx + (py - y0) * dy) / seg2
                        t = max(0.0, min(1.0, t))
                        d = math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
                    a = half + 0.5 - d
                    if a > 0.0:
                        idx = row + px
                        v = a if a < 1.0 else 1.0
                        if v > cov[idx]:
                            cov[idx] = v
    alpha = bytearray(box_w * box_h)
    for y in range(box_h):
        for x in range(box_w):
            s = 0.0
            for sy in range(ss):
                base = (y * ss + sy) * w + x * ss
                for sx in range(ss):
                    s += cov[base + sx]
            alpha[y * box_w + x] = int(round(255 * s / (ss * ss)))
    _SVG_ALPHA_CACHE[key] = alpha
    return alpha


_SVG_IMG_CACHE = {}


def svg_icon_photo(path, box_w, box_h, color, supersample=8):
    """Rasterize a stroke SVG icon into an anti-aliased tk.PhotoImage of
    box_w x box_h in the given color. The canvas cannot anti-alias line
    items, so the icon is supersampled (8x), coverage-tested per pixel
    against every segment, downsampled, and encoded as an RGBA PNG that
    tk.PhotoImage reads natively (Tk 8.6). The alpha channel is cached per
    (file, size, factor) and only recolored per color, so theme/hover
    recolors are cheap."""
    key = (str(path), box_w, box_h, color, supersample)
    cached = _SVG_IMG_CACHE.get(key)
    if cached is not None:
        return cached
    alpha = _svg_icon_alpha(path, box_w, box_h, supersample)
    r, g, b = _hex_rgb(color)
    rgba = bytearray(box_w * box_h * 4)
    for i, a in enumerate(alpha):
        o = i * 4
        rgba[o] = r
        rgba[o + 1] = g
        rgba[o + 2] = b
        rgba[o + 3] = a
    png = _png_rgba(box_w, box_h, rgba)
    photo = tk.PhotoImage(data=base64.b64encode(png).decode("ascii"), format="png")
    _SVG_IMG_CACHE[key] = photo
    return photo


class CanvasButton:
    def __init__(self, app, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS, icon=None, icon_size=44, fg_override=None, outline_override=None):
        self.app = app
        self.canvas = app.canvas
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.text = text
        self.command = command
        self.role = role
        self.font = font or ("Segoe UI", 10, "bold")
        self.radius = radius
        self.hover = False
        self.pressed = False
        self.enabled = True
        self.visible = True
        self.fg_override = fg_override
        self.outline_override = outline_override
        self.tag = f"canvas_button_{id(self)}"
        self.shape = self.canvas.create_polygon(
            rounded_points(x, y, width, height, radius),
            smooth=True,
            splinesteps=24,
            tags=(self.tag,),
        )
        self.text_item = self.canvas.create_text(
            x + width / 2,
            y + height / 2,
            text=text,
            justify="center",
            tags=(self.tag,),
        )
        # optional SVG icon file, drawn as one anti-aliased image item that
        # shares the button tag so it follows visibility/redraws; it is
        # re-rasterized in the current glyph color on every draw
        self.icon_path = icon
        self.icon_size = icon_size
        self.image_item = self.canvas.create_image(
            x + width / 2, y + height / 2, anchor="center", state="hidden",
            tags=(self.tag,),
        )
        # No tag_bind: bindings on canvas items go stale after canvas.delete("all"),
        # and itemconfigure on a dead item id is a native access violation (crash.log).
        # Hover/click are handled by canvas-level hit-testing in LauncherApp instead.
        self.draw()

    def contains(self, x, y):
        return (self.visible
                and self.x <= x <= self.x + self.width
                and self.y <= y <= self.y + self.height)

    def set_visible(self, value):
        self.visible = value
        try:
            self.canvas.itemconfigure(self.tag, state="normal" if value else "hidden")
        except Exception:
            pass

    def set_hover(self, value):
        if not self.enabled or self.hover == value:
            return
        self.hover = value
        if not value:
            self.pressed = False
        self.draw()

    def set_pressed(self, value):
        if not self.enabled or self.pressed == value:
            return
        self.pressed = value
        self.draw()

    def release(self):
        if not self.enabled:
            return
        was_pressed = self.pressed
        self.pressed = False
        self.draw()
        if was_pressed and self.hover:
            try:
                self.command()
            except Exception:
                self.app.emit_log("Button action failed; see crash.log.")

    def update(self, text=None, role=None, enabled=None, font=None, fg_override=None):
        if fg_override is not None:
            self.fg_override = fg_override
        if text is not None:
            self.text = text
        if role is not None:
            self.role = role
        if enabled is not None:
            self.enabled = enabled
        if font is not None:
            self.font = font
        self.draw()

    def unbind(self):
        pass

    def draw(self):
        # never paint items that a redraw already deleted; find_withtag is safe
        if getattr(self.app, "_closed", False):
            return
        try:
            if not self.canvas.find_withtag(self.tag):
                return
            self._draw()
        except Exception:
            pass

    def _draw(self):
        colors = self.app.theme()
        fill_key, hover_key, fg_key = ROLE_FILL.get(self.role, ROLE_FILL["secondary"])
        fill = colors[fill_key]
        hover = colors[hover_key]
        foreground = colors[fg_key]
        if self.fg_override:
            # themed glyph color override (the wrench/✕ toggle and the play
            # buttons use the theme's muted color, not hardcoded white)
            foreground = colors[self.fg_override]
        outline = colors["border"]
        if self.hover or self.pressed:
            fill = hover
        if not self.enabled:
            fill = colors["button"]
            foreground = colors["muted"]
            outline = colors["border"]
        border_width = 1 if self.role in ("secondary", "ghost") else 0
        if self.outline_override:
            # e.g. the Launch-both tile: same fill as the other tiles, but a
            # golden border — 1px, as sleek as every other border
            outline = colors[self.outline_override]
            border_width = 1
        self.canvas.itemconfigure(
            self.shape,
            fill=fill,
            outline=outline,
            width=border_width,
        )
        self.canvas.itemconfigure(
            self.text_item,
            text=self.text,
            fill=foreground,
            font=self.font,
            justify="center",
        )
        self.canvas.itemconfigure(
            self.tag, state="normal" if self.visible else "hidden",
        )
        if self.visible and self.icon_path is not None:
            # the icon shows only when there is no text (transition states
            # like "Starting…" replace the icon with text). During matrix-egg
            # fade redraws the icon fades with the panel too; the glyph color
            # is quantized so the per-color image cache stays tiny and the
            # tiles no longer flash at the start/end of the egg.
            if not self.text:
                glyph = foreground
                if getattr(self.app, "_matrix_redraw", False):
                    glyph = _quantize_color(glyph)
                photo = svg_icon_photo(self.icon_path, self.icon_size, self.icon_size, glyph)
                self.canvas.itemconfigure(self.image_item, image=photo, state="normal")
            else:
                self.canvas.itemconfigure(self.image_item, state="hidden")
        # no coords()/tag_raise() here: moving/raising the item under the pointer
        # re-fires enter/leave and caused an infinite repaint storm

class CanvasScrollbar:
    """A slim vertical scrollbar drawn on the canvas itself, wired to a Text
    widget via yview. The classic tk.Scrollbar rendered pure white on some
    Windows/Tk builds no matter which colors were set, so it is no longer
    used; this one is always painted in the current theme colors."""

    def __init__(self, app, text, x, y, width, height):
        self.app = app
        self.canvas = app.canvas
        self.text = text
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.tag = f"canvas_scrollbar_{id(self)}"
        self.visible = True
        self.hover = False
        self.pressed = False
        self._dragging = False
        self._drag_offset = 0.0
        self._thumb_top = y
        self._thumb_height = height
        self.trough = self.canvas.create_polygon(
            rounded_points(x, y, width, height, max(2, width // 2)),
            smooth=True, splinesteps=12, tags=(self.tag,),
        )
        self.thumb = self.canvas.create_polygon(
            rounded_points(x + 2, y + 2, width - 4, max(10, height - 4), 3),
            smooth=True, splinesteps=12, tags=(self.tag,),
        )
        text.configure(yscrollcommand=self._on_scroll)
        self._sync()
        self.draw()

    def contains(self, x, y):
        return (self.visible
                and self.x <= x <= self.x + self.width
                and self.y <= y <= self.y + self.height)

    def _view(self):
        try:
            first, last = self.text.yview()
            return float(first), float(last)
        except Exception:
            return 0.0, 1.0

    def _on_scroll(self, first, last):
        try:
            self._update_thumb(float(first), float(last))
        except Exception:
            pass

    def _update_thumb(self, first, last):
        span = max(0.0, min(1.0, last - first))
        thumb_h = self.height if span >= 1.0 else max(14.0, self.height * span)
        thumb_h = min(thumb_h, self.height)
        travel = self.height - thumb_h
        top = self.y + travel * max(0.0, min(1.0, first))
        self._thumb_top = top
        self._thumb_height = thumb_h
        self.canvas.coords(
            self.thumb,
            *rounded_points(self.x + 2, top + 2, self.width - 4, max(8.0, thumb_h - 4), 3),
        )

    def _sync(self):
        self._on_scroll(*self._view())

    def set_hover(self, value):
        if self.hover == value:
            return
        self.hover = value
        self.draw()

    def press(self, x, y):
        self.pressed = True
        if self._thumb_top <= y <= self._thumb_top + self._thumb_height:
            self._dragging = True
            self._drag_offset = y - self._thumb_top
        else:
            try:
                if y < self._thumb_top:
                    self.text.yview_scroll(-1, "pages")
                else:
                    self.text.yview_scroll(1, "pages")
            except Exception:
                pass
        self.draw()

    def drag_to(self, y):
        if not self._dragging:
            return
        travel = self.height - self._thumb_height
        if travel <= 0:
            return
        fraction = (y - self._drag_offset - self.y) / travel
        fraction = max(0.0, min(1.0, fraction))
        try:
            self.text.yview_moveto(fraction)
        except Exception:
            pass

    def release(self):
        self.pressed = False
        self._dragging = False
        self.draw()

    def set_visible(self, value):
        self.visible = value
        try:
            self.canvas.itemconfigure(self.tag, state="normal" if value else "hidden")
        except Exception:
            pass

    def destroy(self):
        try:
            self.canvas.delete(self.tag)
        except Exception:
            pass

    def draw(self):
        if getattr(self.app, "_closed", False):
            return
        try:
            if not self.canvas.find_withtag(self.tag):
                return
            colors = self.app.theme()
            if self.pressed or self._dragging:
                thumb_fill = colors["accent"]
            elif self.hover:
                thumb_fill = colors["button_hover"]
            else:
                thumb_fill = colors["button"]
            self.canvas.itemconfigure(self.trough, fill=colors["log"], outline=colors["border"], width=1)
            self.canvas.itemconfigure(self.thumb, fill=thumb_fill, outline="")
            self.canvas.itemconfigure(self.tag, state="normal" if self.visible else "hidden")
        except Exception:
            pass


class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title(WINDOW_BAR_TITLE)
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.resizable(False, False)
        self._center_window()
        # The whole window stays hidden during startup; only the loading popup
        # shows, and _reveal_main_panel deiconifies the window once it closes.
        self.root.withdraw()
        self._apply_window_icon(self.root)
        # The user's last selected theme (Config/theme.txt) is restored here,
        # before the startup loading popup is drawn, so the popup already
        # wears the saved theme.
        self.theme_name = self.load_saved_theme()
        self.tile_mode = self.load_tile_mode()
        self.tile_icons = {}
        for key, fname in TILE_ICONS.items():
            icon_file = ICONS_DIR / fname
            # store the file path; the tile button rasterizes it per theme color
            self.tile_icons[key] = (
                icon_file if (self.tile_mode == "icons" and icon_file.exists()) else None
            )
        self.processes = {}
        # per-service resource usage shown in the Systems section
        self.usage = {name: {"cpu": 0.0, "ram": 0, "gpu": None} for name in PROCESS_SPECS}
        self._last_cpu_sample = {}
        self.log_paused = False
        self._hl_line = 1
        self.pause_button = None
        self.live_tail_item = None
        self.tray = None
        self.log_handles = {}
        self.process_lock = threading.RLock()
        self.events = queue.Queue()
        self.llm_cancel = threading.Event()
        self.llm_thread = None
        self.status = {name: "stopped" for name in PROCESS_SPECS}
        self.status_items = {}
        self.status_buttons = {}
        self.scrollbars = []
        self._pressed_scrollbar = None
        self._matrix_pending_theme = None
        self._restart_after_stop = None
        self.buttons = []
        self.tab_buttons = {}
        self.llm_button = None
        self.comfy_button = None
        self.all_button = None
        self.extra_button = None
        self.log_dropdown_button = None
        self.send_button = None
        self.log_text = None
        self.live_log_text = None
        self.log_input = None
        self.changes_text = None
        self._log_win = None
        self._live_win = None
        self._input_win = None
        self._changes_win = None
        self.panel_expanded = False
        self.extra_tab = "logs"
        self.selected_log = "llama server"
        self.log_offsets = {}
        self.log_menu = None
        self.log_menu_open = False
        self._menu_rect = None
        self._menu_win = None
        self.theme_menu = None
        self.theme_menu_open = False
        self._theme_menu_rect = None
        self._theme_win = None
        self.log_scrollbar = None
        self.live_scrollbar = None
        self.changes_scrollbar = None
        self._log_sb_win = None
        self._live_sb_win = None
        self._changes_sb_win = None
        self.theme_dropdown_button = None
        self.adopted = {}
        self._monitor_cycles = 0
        self._last_center_urls = 0.0
        self.status_since = {name: time.monotonic() for name in PROCESS_SPECS}
        self.progress_visible = False
        self.progress_value = 0.0
        self.progress_title = ""
        self.progress_step = ""
        self.progress_mode = "launch"
        self.launch_targets = ()
        self._progress_hide_id = None
        self._after_ids = []
        self.cooldown_until = 0.0
        self._closed = False
        self._stop_thread = None
        # Startup loading screen: shown immediately and kept up while the
        # startup check scans for already-running services (adopt_running_services).
        # While self.starting is True the main panel is hidden and only the popup shows.
        self.starting = True
        self.progress_visible = True
        self.progress_title = "Starting Server Control Center"
        self.progress_step = "checking for running services…"
        self.progress_value = 0.0
        self._adoption_checked = set()
        self._adoption_total = len(PROCESS_SPECS)
        self._popup_scale = 0.0
        self._popup_slide = POPUP_SLIDE
        self._popup_hiding = False
        self._popup_anim_id = None
        self._popup_win = None
        self._popup_canvas = None
        self._popup_origin = None
        self._panel_anim_id = None
        self._matrix_active = False
        self._matrix_phase = None
        self._matrix_anim_id = None
        self._matrix_cols = []
        self._matrix_frames = 0
        self._matrix_outro_frames = 0
        self._matrix_redraw = False
        self._matrix_from_color = "#000000"
        self._forced_width = None
        self._log_buffer = []
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.canvas = tk.Canvas(
            root,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self._pressed_button = None
        self.canvas.bind("<Motion>", self.on_canvas_motion)
        self.canvas.bind("<Button-1>", self.on_canvas_press)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.draw_ui()
        try:
            self.ensure_popup()
        except Exception:
            pass
        self.place_popup()
        self.animate_popup(1.0)
        self.apply_window_alpha()
        # once mapped, re-anchor the startup popup to the desktop corner
        self.safe_after(300, self._place_and_refresh_popup)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if os.name == "nt":
            # minimizing hides to the system tray; left-click restores
            try:
                self.tray = TrayIcon(
                    APP_LABEL,
                    str(ICONS_DIR / "favicon.ico") if (ICONS_DIR / "favicon.ico").exists() else None,
                    self._tray_restore,
                )
            except Exception:
                self.tray = None
        self.root.bind("<Unmap>", self._on_unmap)
        # F-key hotkeys: F1 llama, F2 OpenWebUI, F3 LLM stack, F4 ComfyUI,
        # F5 everything, F6 restart launcher
        self.root.bind("<F1>", lambda _e: self.hotkey_toggle("llama"))
        self.root.bind("<F2>", lambda _e: self.hotkey_toggle("openwebui"))
        self.root.bind("<F3>", lambda _e: self.toggle_llm())
        self.root.bind("<F4>", lambda _e: self.toggle_comfy())
        self.root.bind("<F5>", lambda _e: self.toggle_all())
        self.root.bind("<F6>", lambda _e: self.restart_launcher())
        self.safe_after(100, self.process_events)
        self.safe_after(500, self.monitor_processes)
        self.safe_after(500, self.poll_live_log)
        self.safe_after(45000, self._safety_reveal_startup)
        self.emit_log("Ready. Your existing batch files will be used unchanged.")
        threading.Thread(target=self.adopt_running_services, daemon=True).start()

    def _apply_window_icon(self, win):
        """Title bar / taskbar icon from the Icons folder beside the launcher:
        favicon.ico via iconbitmap (the Windows title-bar icon), falling back
        to the icon-code PNG set via iconphoto."""
        try:
            ico = ICONS_DIR / "favicon.ico"
            if ico.exists():
                win.iconbitmap(str(ico))
                return
            for size in (256, 128, 64, 48, 32, 16):
                png = ICONS_DIR / "png" / f"icon-code-{size}.png"
                if png.exists():
                    win.iconphoto(True, tk.PhotoImage(file=str(png)))
                    return
        except Exception:
            pass

    def load_saved_theme(self):
        """The user's last selected theme, persisted in Config/theme.txt."""
        try:
            name = THEME_FILE.read_text(encoding="utf-8").strip()
            if name in THEMES:
                return name
        except Exception:
            pass
        return "dark"

    def save_theme(self, name=None):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            THEME_FILE.write_text((name or self.theme_name) + "\n", encoding="utf-8")
        except Exception:
            pass

    def load_tile_mode(self):
        """Icon or text launch tiles, persisted in Config/tile_mode.txt."""
        try:
            mode = TILE_MODE_FILE.read_text(encoding="utf-8").strip()
            if mode in ("icons", "text"):
                return mode
        except Exception:
            pass
        # fresh install (no saved choice yet): text tiles
        return "text"

    def save_tile_mode(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            TILE_MODE_FILE.write_text(self.tile_mode + "\n", encoding="utf-8")
        except Exception:
            pass

    def tile_labels(self, key):
        """(idle label, running label) for a launch tile in the current mode."""
        if self.tile_mode == "text":
            return {
                "llm": ("LLM", "Stop LLM"),
                "comfy": ("imgGen", "Stop imgGen"),
                "all": ("Both", "Stop Both"),
            }[key]
        return {
            "llm": ("Launch LLM Stack", "Stop LLM Stack"),
            "comfy": ("Launch ComfyUI", "Stop ComfyUI"),
            "all": ("Launch both", "Stop both"),
        }[key]

    def tile_font(self):
        return ("Segoe UI", 13, "bold") if self.tile_mode == "text" else ("Segoe UI", 8, "bold")

    def toggle_tile_mode(self):
        self.tile_mode = "text" if self.tile_mode == "icons" else "icons"
        self.save_tile_mode()
        self.tile_icons = {}
        for key, fname in TILE_ICONS.items():
            icon_file = ICONS_DIR / fname
            self.tile_icons[key] = (
                icon_file if (self.tile_mode == "icons" and icon_file.exists()) else None
            )
        self.emit_log(
            "Launch tiles now show "
            + ("text labels." if self.tile_mode == "text" else "icons.")
        )
        self.draw_ui()

    def popup_alpha(self):
        # Popups are a bit more see-through than the main window, so they sit
        # lighter over whatever they float above.
        base = self.theme().get("alpha", WINDOW_ALPHA if self.dark else 0.90)
        return max(0.5, round(base * POPUP_ALPHA_FACTOR, 3))

    def style_title_bar(self):
        """Paint the native window title bar in the current theme via the
        Windows DWM attributes (caption = panel color, text = fg, border =
        border color) plus the immersive dark-mode flag. Best effort: on Windows
        builds without these attributes the calls fail silently and the default
        title bar stays."""
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes
            hwnd = None
            try:
                frame = self.root.wm_frame()
                if frame:
                    hwnd = int(frame, 16)
            except Exception:
                pass
            if not hwnd:
                hwnd = self.root.winfo_id()
            colors = self.theme()

            def colorref(hex_color):
                digits = hex_color.lstrip("#")
                r, g, b = (int(digits[i:i + 2], 16) for i in (0, 2, 4))
                return wintypes.COLORREF(r | (g << 8) | (b << 16))

            dwm = ctypes.windll.dwmapi
            dark_mode = wintypes.BOOL(1 if self.dark else 0)
            # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode))
            # DWMWA_BORDER_COLOR = 34, DWMWA_CAPTION_COLOR = 35, DWMWA_TEXT_COLOR = 36
            for attr, key in ((34, "border"), (35, "panel"), (36, "fg")):
                value = wintypes.COLORREF(colorref(colors[key]))
                dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), ctypes.sizeof(value))
            # SWP_NOSIZE|SWP_NOMOVE|SWP_NOZORDER|SWP_FRAMECHANGED: repaint the frame
            ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)
        except Exception:
            pass

    def _safety_reveal_startup(self):
        """Safety net: if the startup scan never finishes (e.g. its thread
        died), never leave the whole window hidden forever."""
        if self.starting:
            self.emit_log("Startup check did not finish in time; showing the main panel anyway.")
            self.hide_progress(on_done=self._reveal_main_panel)

    def apply_window_alpha(self):
        # Light mode is semi-transparent blue; dark themes are nearly opaque,
        # all themes get a slight transparency (0.97); light is more see-through at 0.90.
        alpha = self.theme().get("alpha", WINDOW_ALPHA if self.dark else 0.90)
        try:
            self.root.wm_attributes("-alpha", alpha)
        except Exception:
            pass
        if self._popup_win is not None:
            try:
                self._popup_win.attributes("-alpha", self.popup_alpha())
            except Exception:
                pass

    def adopt_running_services(self):
        """Startup check (read-only): detect services already running, by command
        line AND by answering HTTP, and mark them Running. Never kills anything.
        Runs while the startup loading popup is visible; emits adoption_done when
        finished so the popup can go away."""
        results = []

        def scan(name, spec):
            try:
                pids = pids_matching_commandline(spec["match"])
            except Exception:
                pids = []
            try:
                port_up = any(http_responding(url) for url in spec["urls"])
            except Exception:
                port_up = False
            results.append((name, spec, pids, port_up))
            # this service's check just finished: advance the startup popup
            self.events.put(("adoption_step", name))

        threads = []
        for name, spec in PROCESS_SPECS.items():
            if self.is_running(name):
                # already tracked as running: counts as checked right away
                self.events.put(("adoption_step", name))
                continue
            thread = threading.Thread(target=scan, args=(name, spec), daemon=True)
            thread.start()
            threads.append(thread)
        for thread in threads:
            thread.join()
        for name, spec, pids, port_up in results:
            if pids or port_up:
                with self.process_lock:
                    self.adopted[name] = list(pids)
                self.emit_status(name, "running")
                details = []
                if pids:
                    details.append(f"PID {', '.join(map(str, pids))}")
                if port_up:
                    details.append("HTTP responding")
                self.emit_log(f"Detected {spec['label']} already running ({'; '.join(details)}); marked as Running.")
            else:
                self.emit_log(f"No running {spec['label']} processes found.")
        self.emit_log("Startup check complete.")
        self.events.put(("adoption_done",))

    @property
    def dark(self):
        # every theme except "light" counts as dark (alpha, terminal colors)
        return getattr(self, "theme_name", "dark") != "light"

    def theme(self):
        return THEMES.get(getattr(self, "theme_name", "dark"), THEMES["dark"])

    def button_at(self, x, y):
        for button in reversed(self.buttons):
            if button.contains(x, y):
                return button
        return None

    def scrollbar_at(self, x, y):
        for bar in reversed(self.scrollbars):
            if bar.contains(x, y):
                return bar
        return None

    def on_canvas_motion(self, event):
        hovered = self.button_at(event.x, event.y)
        for button in self.buttons:
            button.set_hover(button is hovered)
        pressed_sb = getattr(self, "_pressed_scrollbar", None)
        if pressed_sb is not None and pressed_sb._dragging:
            pressed_sb.drag_to(event.y)
        hovered_sb = None if hovered is not None else self.scrollbar_at(event.x, event.y)
        for bar in self.scrollbars:
            bar.set_hover(bar is hovered_sb)

    def on_canvas_press(self, event):
        if (self.log_menu_open and self._menu_rect is not None
                and not (self._menu_rect[0] <= event.x <= self._menu_rect[2]
                         and self._menu_rect[1] <= event.y <= self._menu_rect[3])):
            dropdown = self.log_dropdown_button
            if dropdown is None or not dropdown.contains(event.x, event.y):
                self.log_menu_open = False
                self.draw_ui()
        if (self.theme_menu_open and self._theme_menu_rect is not None
                and not (self._theme_menu_rect[0] <= event.x <= self._theme_menu_rect[2]
                         and self._theme_menu_rect[1] <= event.y <= self._theme_menu_rect[3])):
            dropdown = self.theme_dropdown_button
            if dropdown is None or not dropdown.contains(event.x, event.y):
                self.theme_menu_open = False
                self.draw_ui()
        self._pressed_button = self.button_at(event.x, event.y)
        if self._pressed_button is not None:
            self._pressed_button.set_pressed(True)
        else:
            bar = self.scrollbar_at(event.x, event.y)
            if bar is not None:
                self._pressed_scrollbar = bar
                bar.press(event.x, event.y)

    def on_canvas_release(self, event):
        bar = getattr(self, "_pressed_scrollbar", None)
        self._pressed_scrollbar = None
        if bar is not None:
            bar.release()
        button = self._pressed_button
        self._pressed_button = None
        if button is None:
            return
        was_pressed = button.pressed
        button.set_pressed(False)
        if was_pressed and button.contains(event.x, event.y):
            if self._matrix_active:
                # any click during the matrix effect skips it: draw_ui cancels
                # the egg and repaints the current (matrix) theme
                self.draw_ui()
                return
            try:
                button.command()
            except Exception:
                self.emit_log("Button action failed; see crash.log.")

    def safe_after(self, ms, fn):
        if self._closed:
            return

        def guarded():
            # Tk swallows callback exceptions when running under pythonw
            # (stderr is None); log them to Active_logs/crash.log so a
            # mid-draw_ui abort can never silently hide part of the UI again.
            try:
                fn()
            except Exception:
                _crash_logger(*sys.exc_info())

        try:
            after_id = self.root.after(ms, guarded)
            self._after_ids.append(after_id)
        except Exception:
            pass

    # ----- Progress popup (a real popup window, bottom-right of the desktop) -----

    def work_area(self):
        """Desktop work area: the screen minus the Windows taskbar, so popups
        float in the actual desktop frame just above the taskbar. Falls back
        to the full screen minus an assumed taskbar height on failure."""
        try:
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
        except Exception:
            screen_w, screen_h = 1920, 1080
        left, top, right, bottom = 0, 0, screen_w, screen_h
        if os.name == "nt":
            queried = False
            try:
                import ctypes
                from ctypes import wintypes
                rect = wintypes.RECT()
                # SPI_GETWORKAREA = 0x0030: the work area excludes the taskbar
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                    left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
                    queried = True
            except Exception:
                pass
            if not queried:
                bottom = screen_h - 48  # assume a default taskbar height
        if right - left <= 0 or bottom - top <= 0:
            left, top, right, bottom = 0, 0, screen_w, screen_h
        return left, top, right, bottom

    def popup_base_position(self):
        """Bottom-right corner of the desktop work area (minus a margin), so the
        popup floats just above the Windows taskbar instead of over it."""
        left, top, right, bottom = self.work_area()
        x = max(left, right - POPUP_W - POPUP_MARGIN)
        y = max(top, bottom - POPUP_H - POPUP_MARGIN)
        return x, y

    def _center_window(self):
        """Place the main window in the center of the desktop work area
        (screen minus the taskbar) instead of wherever the window manager
        happens to drop it."""
        try:
            left, top, right, bottom = self.work_area()
            x = left + max(0, (right - left - WINDOW_WIDTH) // 2)
            y = top + max(0, (bottom - top - WINDOW_HEIGHT) // 2)
            self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{x}+{y}")
        except Exception:
            pass

    def center_url_windows(self):
        """Best effort (Windows only): the service .bat files open their web UIs
        in the default browser; center any visible top-level window whose title
        mentions one of our service addresses (127.0.0.1:8188, :8080, …)."""
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes
            hosts = []
            for spec in PROCESS_SPECS.values():
                for url in spec["urls"]:
                    host = url.split("//", 1)[-1].split("/")[0]
                    if host not in hosts:
                        hosts.append(host)
            browser_host = OPENWEBUI_BROWSER_URL.split("//", 1)[-1]
            if browser_host not in hosts:
                hosts.append(browser_host)
            found = []
            enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def enum_proc(hwnd, _lparam):
                try:
                    if ctypes.windll.user32.IsWindowVisible(hwnd):
                        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                        if length:
                            buffer = ctypes.create_unicode_buffer(length + 1)
                            ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
                            if any(host in buffer.value for host in hosts):
                                found.append(hwnd)
                except Exception:
                    pass
                return True

            ctypes.windll.user32.EnumWindows(enum_proc_type(enum_proc), 0)
            if not found:
                return
            left, top, right, bottom = self.work_area()
            for hwnd in found:
                rect = wintypes.RECT()
                if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    continue
                width = rect.right - rect.left
                height = rect.bottom - rect.top
                x = left + max(0, (right - left - width) // 2)
                y = top + max(0, (bottom - top - height) // 2)
                # SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
                ctypes.windll.user32.SetWindowPos(hwnd, 0, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)
        except Exception:
            pass

    def ensure_popup(self):
        """Create the popup as its own Toplevel window, so it is a real popup
        and not glued to the main window's canvas."""
        if self._popup_win is not None:
            try:
                if self._popup_win.winfo_exists():
                    return self._popup_win
            except Exception:
                pass
            self._popup_win = None
            self._popup_canvas = None
        win = tk.Toplevel(self.root)
        win.withdraw()
        self._apply_window_icon(win)
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except Exception:
            pass
        try:
            win.attributes("-alpha", self.popup_alpha())
        except Exception:
            pass
        # rounded corners: background is a key color made transparent
        win.configure(bg=POPUP_KEY_COLOR)
        try:
            win.attributes("-transparentcolor", POPUP_KEY_COLOR)
        except Exception:
            pass
        win.protocol("WM_DELETE_WINDOW", lambda: None)
        canvas = tk.Canvas(
            win, width=POPUP_W, height=POPUP_H,
            highlightthickness=0, bd=0, bg=POPUP_KEY_COLOR,
        )
        canvas.pack(fill="both", expand=True)
        self._popup_win = win
        self._popup_canvas = canvas
        return win

    def destroy_popup(self):
        win = self._popup_win
        self._popup_win = None
        self._popup_canvas = None
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    def render_popup(self):
        """Draw the popup into its own window at the current scale/slide.
        The popup is anchored to its bottom-right corner: it grows/shrinks
        from there and slides up/down by _popup_slide pixels."""
        if not self.progress_visible:
            return
        if self._popup_win is None or self._popup_canvas is None:
            try:
                self.ensure_popup()
            except Exception:
                return
        win = self._popup_win
        canvas = self._popup_canvas
        try:
            if not win.winfo_exists():
                return
        except Exception:
            return
        colors = self.theme()
        scale = max(0.0, min(1.0, self._popup_scale))
        w = max(10, int(POPUP_W * scale))
        h = max(10, int(POPUP_H * scale))
        if self._popup_origin is None:
            self.place_popup()
        base_x, base_y = self._popup_origin
        x = base_x + (POPUP_W - w)
        y = base_y + (POPUP_H - h) + int(self._popup_slide)
        try:
            win.configure(bg=POPUP_KEY_COLOR)
            win.geometry(f"{w}x{h}+{int(x)}+{int(y)}")
            win.deiconify()
        except Exception:
            pass
        canvas.configure(bg=POPUP_KEY_COLOR, width=w, height=h)
        canvas.delete("all")
        draw_rounded(canvas, 0, 0, w, h, max(2, int(12 * scale)),
                     fill=colors["panel"], outline=colors["border"], width=1)
        if scale > 0.4:
            canvas.create_text(16, 14, anchor="nw",
                               text=self.progress_title, font=("Segoe UI", 11, "bold"),
                               fill=colors["fg"])
            canvas.create_text(16, 36, anchor="nw",
                               text=self.progress_step, font=("Segoe UI", 9),
                               fill=colors["muted"])
            pct = int(self.progress_value * 100)
            canvas.create_text(w - 16, 14, anchor="ne",
                               text=f"{pct}%", font=("Segoe UI", 11, "bold"),
                               fill=colors["running"] if pct >= 100 else colors["accent"])
        track_x, track_y, track_w, track_h = 16, h - 34, w - 32, 10
        if track_w > 0:
            draw_rounded(canvas, track_x, track_y, track_w, track_h, 5,
                         fill=colors["log"], outline=colors["border"], width=1)
            fill_w = max(8, int(track_w * self.progress_value))
            bar_color = colors["running"] if self.progress_value >= 1.0 else colors["accent"]
            draw_rounded(canvas, track_x, track_y, fill_w, track_h, 5,
                         fill=bar_color, outline="")

    def refresh_popup(self):
        if self.progress_visible:
            self.render_popup()

    def place_popup(self):
        """Anchor the popup to the bottom-right corner of the desktop work area
        (just above the taskbar). Called when the popup is shown and when the
        window is resized (Extra panel slide). Moving the window does NOT move
        an already-placed popup."""
        base_x, base_y = self.popup_base_position()
        self._popup_origin = (base_x, base_y)

    def _place_and_refresh_popup(self):
        if self.progress_visible:
            self.place_popup()
            self.render_popup()

    def start_progress(self, targets, mode="launch", title=None):
        self.launch_targets = tuple(targets)
        self.progress_mode = mode
        self.progress_visible = True
        self.progress_value = 0.0
        launch_titles = {
            ("comfy",): "Launching ComfyUI",
            ("llama", "openwebui"): "Launching LLM Stack",
        }
        stop_titles = {
            ("comfy",): "Stopping ComfyUI",
            ("llama", "openwebui"): "Stopping LLM Stack",
        }
        if title is not None:
            self.progress_title = title
        elif mode == "stop":
            self.progress_title = stop_titles.get(tuple(sorted(targets)), "Stopping services")
        else:
            self.progress_title = launch_titles.get(tuple(sorted(targets)), "Launching services")
        self.progress_step = "stopping…" if mode == "stop" else "starting…"
        if self._progress_hide_id is not None:
            try:
                self.root.after_cancel(self._progress_hide_id)
            except Exception:
                pass
            self._progress_hide_id = None
        self._popup_hiding = False
        self._popup_scale = 0.0
        self._popup_slide = POPUP_SLIDE
        try:
            self.ensure_popup()
        except Exception:
            pass
        self.place_popup()
        self.animate_popup(1.0)
        self.update_progress()

    def start_stop_progress(self, targets, title=None):
        self.start_progress(targets, mode="stop", title=title)

    def update_progress(self):
        if not self.launch_targets:
            return
        if self.progress_mode == "stop":
            weights = {"running": 0.0, "starting": 0.0, "stopping": 0.5, "stopped": 1.0, "error": 1.0}
            done_states = ("stopped", "error")
            done_text = "all services stopped"
        else:
            weights = {"stopped": 0.0, "starting": 0.5, "stopping": 0.5, "running": 1.0, "error": 1.0}
            done_states = ("running", "error")
            done_text = "all services up"
        vals = [weights.get(self.status.get(n), 0.0) for n in self.launch_targets]
        self.progress_value = sum(vals) / len(vals)
        pending = [f"{PROCESS_SPECS[n]['label']}: {STATUS_TEXT.get(self.status.get(n), '?')}"
                   for n in self.launch_targets if self.status.get(n) not in done_states]
        self.progress_step = "; ".join(pending) if pending else (done_text if self.progress_value >= 1.0 else "finishing…")
        busy = any(self.status.get(n) in ("starting", "stopping") for n in self.launch_targets)
        if busy:
            self.progress_visible = True
            if self._progress_hide_id is not None:
                try:
                    self.root.after_cancel(self._progress_hide_id)
                except Exception:
                    pass
                self._progress_hide_id = None
        elif self.progress_visible and self._progress_hide_id is None and not self._popup_hiding:
            # work confirmed done: linger a moment, then hide (shorter for stops)
            linger = 3000 if self.progress_mode == "stop" else 8000
            self._progress_hide_id = self.safe_after(linger, self.hide_progress)
        self.refresh_popup()

    def hide_progress(self, on_done=None):
        self._progress_hide_id = None
        if not self.progress_visible or self._popup_hiding:
            if on_done is not None:
                on_done()
            return
        self._popup_hiding = True

        def finish():
            self._finish_hide()
            if on_done is not None:
                on_done()

        self.animate_popup(0.0, on_done=finish)

    def _reveal_main_panel(self):
        # Startup scan done and the loading popup has fully closed: only now is
        # the whole window shown again (draw_ui flushes the buffered startup logs).
        self.starting = False
        try:
            self.root.deiconify()
        except Exception:
            pass
        self.draw_ui()
        self.write_log(
            f"Welcome to {APP_LABEL} {VERSION}! Use the launch buttons at the top, "
            "or open Extra's with the wrench (top right) for logs, settings and the change log."
        )

    def _finish_hide(self):
        self._popup_hiding = False
        self._popup_scale = 1.0
        self._popup_slide = 0.0
        self.progress_visible = False
        self.launch_targets = ()
        self.destroy_popup()

    def animate_popup(self, target, on_done=None):
        """Grow/shrink the popup toward target scale (0..1) while sliding it
        up (appearing) or down (disappearing) by POPUP_SLIDE pixels."""
        if self._popup_anim_id is not None:
            try:
                self.root.after_cancel(self._popup_anim_id)
            except Exception:
                pass
            self._popup_anim_id = None
        start_scale = self._popup_scale
        start_slide = getattr(self, "_popup_slide", 0.0)
        target_slide = 0.0 if target > 0 else POPUP_SLIDE
        steps = 8

        def make_step(i):
            def step():
                self._popup_anim_id = None
                fraction = i / steps
                self._popup_scale = start_scale + (target - start_scale) * fraction
                self._popup_slide = start_slide + (target_slide - start_slide) * fraction
                if self.progress_visible or target > 0:
                    self.render_popup()
                if i < steps:
                    self._popup_anim_id = self.safe_after(24, make_step(i + 1))
                else:
                    self._popup_scale = target
                    self._popup_slide = target_slide
                    if on_done is not None:
                        on_done()
            return step

        self._popup_anim_id = self.safe_after(24, make_step(1))

    def add_button(self, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS, icon=None, icon_size=44, fg_override=None, outline_override=None):
        button = CanvasButton(
            self, x, y, width, height, text, command, role=role, font=font, radius=radius, icon=icon,
            icon_size=icon_size, fg_override=fg_override, outline_override=outline_override,
        )
        self.buttons.append(button)
        return button

    def current_window_width(self):
        return WINDOW_WIDTH + PANEL_WIDTH if self.panel_expanded else WINDOW_WIDTH

    def set_window_width(self, width):
        # Resize only. Re-applying +x/+y from winfo_x/y is what made the window
        # jump back to the primary monitor when it lived on a negative-x display.
        self.root.geometry(f"{width}x{WINDOW_HEIGHT}")
        self.canvas.configure(width=width)

    def draw_ambient(self, colors):
        blobs = (
            (630, 20, colors["glow"], 0.30),
            (20, 730, colors["accent"], 0.10),
        )
        for center_x, center_y, color, maximum in blobs:
            for index in range(16, 0, -1):
                strength = (16 - index) / 15 * maximum
                radius = index * 18
                fill = blend_colors(colors["bg"], color, strength)
                self.canvas.create_oval(
                    center_x - radius,
                    center_y - radius,
                    center_x + radius,
                    center_y + radius,
                    fill=fill,
                    outline="",
                )

    def add_themed_scrollbar(self, text, x, y, width, height, colors):
        """A slim themed vertical scrollbar drawn on the canvas itself and wired
        to the Text widget via yview (classic tk.Scrollbar rendered pure white
        on some Windows/Tk builds regardless of -bg/-troughcolor)."""
        bar = CanvasScrollbar(self, text, x, y, width, height)
        self.scrollbars.append(bar)
        return bar, None

    def draw_ui(self):
        # any full redraw cleanly ends a running matrix effect (except while the
        # egg itself redraws the panel for a fade frame)
        if getattr(self, "_matrix_active", False) and not getattr(self, "_matrix_redraw", False):
            self.cancel_matrix_egg()
        self.style_title_bar()
        content = ""
        live_content = ""
        # Detach embedded widget windows from the canvas BEFORE destroying the
        # widgets; destroying a widget that is still a canvas window item leaves a
        # dangling item and later causes a native access violation.
        for attr in ("_log_win", "_live_win", "_input_win", "_menu_win", "_changes_win", "_theme_win",
                     "_log_sb_win", "_live_sb_win", "_changes_sb_win"):
            win_id = getattr(self, attr, None)
            if win_id is not None:
                try:
                    self.canvas.delete(win_id)
                except Exception:
                    pass
                setattr(self, attr, None)
        if self.log_text is not None:
            content = self.log_text.get("1.0", "end-1c")
            self.log_text.destroy()
            self.log_text = None
        if self.live_log_text is not None:
            live_content = self.live_log_text.get("1.0", "end-1c")
            self.live_log_text.destroy()
            self.live_log_text = None
        if self.log_input is not None:
            self.log_input.destroy()
            self.log_input = None
        if self.log_menu is not None:
            try:
                self.log_menu.destroy()
            except Exception:
                pass
            self.log_menu = None
        if self.theme_menu is not None:
            try:
                self.theme_menu.destroy()
            except Exception:
                pass
            self.theme_menu = None
        if self.changes_text is not None:
            self.changes_text.destroy()
            self.changes_text = None
        for attr in ("log_scrollbar", "live_scrollbar", "changes_scrollbar"):
            bar = getattr(self, attr, None)
            if bar is not None:
                try:
                    bar.destroy()
                except Exception:
                    pass
                setattr(self, attr, None)
        for button in self.buttons:
            button.unbind()
        self.buttons = []
        self.tab_buttons = {}
        self.status_items = {}
        self.status_buttons = {}
        self.scrollbars = []
        self.llm_button = None
        self.comfy_button = None
        self.all_button = None
        self.extra_button = None
        self.log_dropdown_button = None
        self.theme_dropdown_button = None
        self.send_button = None
        self.pause_button = None
        self.live_tail_item = None
        self.tile_mode_button = None
        self.canvas.delete("all")
        colors = self.theme()
        window_width = self._forced_width or self.current_window_width()
        self.root.configure(bg=colors["bg"])
        self.canvas.configure(bg=colors["bg"], width=window_width)
        self.canvas.create_rectangle(
            0, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="",
        )
        self.draw_ambient(colors)

        if self.starting:
            # Startup: the main panel stays hidden; only the loading popup
            # (running-services check) is visible until adoption_done arrives.
            self.refresh_popup()
            return

        header_name, _, header_edition = APP_LABEL.partition(",")
        # Section boxes share the same margins on every side (OUTER_MARGIN /
        # INNER_MARGIN / SECTION_GAP).
        launch_box = (OUTER_MARGIN, 90, WINDOW_WIDTH - 2 * OUTER_MARGIN, 170)
        status_box = (OUTER_MARGIN, 280, WINDOW_WIDTH - 2 * OUTER_MARGIN, 160)
        activity_box = (OUTER_MARGIN, 460, WINDOW_WIDTH - 2 * OUTER_MARGIN, 228)
        self.canvas.create_text(
            OUTER_MARGIN, OUTER_MARGIN, text=header_name.strip(), anchor="nw",
            font=("Segoe UI", 25, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            OUTER_MARGIN + 2, 58, anchor="nw",
            text=header_edition.strip().upper() + (" · BETA" if "beta" in VERSION.lower() else ""),
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )

        # Launch Services on top, Systems below it, activity at the bottom.
        draw_rounded(
            self.canvas, *launch_box, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            OUTER_MARGIN + INNER_MARGIN, 104, text="LAUNCH SERVICES", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        # Wide tiles filling the Launch Services box; they show the user's SVG
        # icons from the Icons folder, or text labels when the Tiles setting in
        # the Settings tab is set to Text. The Launch-both tile has the same fill
        # as the other tiles, only a slim golden border.
        tile_specs = (
            ("llm", self.toggle_llm, "launch", None),
            ("comfy", self.toggle_comfy, "launch", None),
            ("all", self.toggle_all, "launch", "gold"),
        )
        for key, command, role, outline in tile_specs:
            icon = self.tile_icons.get(key)
            idle_label, _running_label = self.tile_labels(key)
            button = self.add_button(
                TILE_X[key], TILE_Y, TILE_W, TILE_H, "" if icon else idle_label,
                command, role, self.tile_font(), icon=icon, icon_size=TILE_ICON,
                outline_override=outline,
            )
            setattr(self, f"{key}_button", button)
        self.refresh_launch_buttons()

        draw_rounded(
            self.canvas, *status_box, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            OUTER_MARGIN + INNER_MARGIN, 294, text="SYSTEMS", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        # column headers above the data columns
        for label, x in (("USAGE", 380), ("UPTIME", 440), ("STATUS", 552), ("OPTIONS", 624)):
            self.canvas.create_text(
                x, 318, text=label, anchor="e",
                font=("Segoe UI", 8, "bold"), fill=colors["muted"],
            )
        rows = (
            ("llama", "llama server", 340),
            ("openwebui", "OpenWebUI", 372),
            ("comfy", "ComfyUI", 404),
        )
        for name, title, y in rows:
            state = self.status[name]
            color = colors[STATUS_COLOR[state]]
            self.canvas.create_text(
                OUTER_MARGIN + INNER_MARGIN, y, text=title, anchor="w",
                font=("Segoe UI", 11), fill=colors["fg"],
            )
            usage_item = self.canvas.create_text(
                380, y, text="", anchor="e",
                font=("Segoe UI", 8), fill=colors["muted"],
            )
            uptime_item = self.canvas.create_text(
                440, y, text="", anchor="e",
                font=("Segoe UI", 8), fill=colors["muted"],
            )
            status_item = self.canvas.create_text(
                552, y, text=STATUS_TEXT[state], anchor="e",
                font=("Segoe UI", 10, "bold"), fill=color,
            )
            self.status_items[name] = (status_item, uptime_item, usage_item)
            # mini square buttons to the right of the status text: restart
            # (recycle) and play/stop; each shows its own action popup
            restart_btn = self.add_button(
                568, y - 13, 26, 26, "⟳",
                lambda n=name: self.restart_service(n),
                "gold", ("Segoe UI Symbol", 13, "bold"), radius=6,
            )
            main_btn = self.add_button(
                598, y - 13, 26, 26, "▶",
                lambda n=name: self.status_button_action(n),
                "launch", ("Segoe UI Symbol", 10, "bold"), radius=6,
                fg_override="muted",
            )
            self.status_buttons[name] = (main_btn, restart_btn)
            if name != "comfy":
                self.canvas.create_line(
                    OUTER_MARGIN + INNER_MARGIN, y + 16,
                    WINDOW_WIDTH - OUTER_MARGIN - INNER_MARGIN, y + 16,
                    fill=colors["border"],
                )
        self.refresh_status_buttons()
        # fill the uptime/usage columns right away, so they never flash empty
        # on a redraw (Extra's panel toggle, tab switch, dropdown, service change)
        for name, entry in self.status_items.items():
            self._update_uptime(name, entry[1])
            self.canvas.itemconfigure(entry[2], text=self.usage_text(name))

        draw_rounded(
            self.canvas, *activity_box, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            OUTER_MARGIN + INNER_MARGIN, 474, text="LAUNCHER ACTIVITY", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        self.canvas.create_text(
            WINDOW_WIDTH - OUTER_MARGIN - INNER_MARGIN, 480, text="LIVE", anchor="e",
            font=("Segoe UI", 8, "bold"), fill=colors["running"],
        )
        draw_rounded(
            self.canvas,
            OUTER_MARGIN + INNER_MARGIN, 496,
            WINDOW_WIDTH - 2 * (OUTER_MARGIN + INNER_MARGIN), 176, 10,
            fill=colors["log"], outline=colors["border"], width=1,
        )
        self.log_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=colors["log"], fg=colors["fg"], insertbackground=colors["fg"],
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self._log_win = self.canvas.create_window(
            44, 504, anchor="nw", width=564, height=160, window=self.log_text,
        )
        self.log_scrollbar, self._log_sb_win = self.add_themed_scrollbar(
            self.log_text, 612, 504, 12, 160, colors,
        )
        if content:
            self.log_text.configure(state="normal")
            self.log_text.insert("1.0", content)
            self.log_text.configure(state="disabled")
        if self._log_buffer:
            # logs emitted while the main panel was still hidden (startup check)
            self.log_text.configure(state="normal")
            self.log_text.insert("end", "".join(self._log_buffer))
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
            self._log_buffer = []

        if self.panel_expanded:
            self.draw_extra_panel(colors, live_content)

        # Bottom-left: version. Bottom-right: copyright with a dynamic year, so
        # it never needs a manual bump around new year. Drawn AFTER the Extra
        # panel so it stays visible in the bottom-right corner of the expanded
        # panel instead of disappearing behind the panel background.
        self.canvas.create_text(
            OUTER_MARGIN, WINDOW_HEIGHT - OUTER_MARGIN, text=f"{VERSION}  •  LOCAL", anchor="sw",
            font=("Segoe UI", 8, "bold"), fill=colors["muted"],
        )
        self.canvas.create_text(
            window_width - OUTER_MARGIN, WINDOW_HEIGHT - OUTER_MARGIN,
            text=f"Copyright © {time.strftime('%Y')} Studio Hylke", anchor="ne",
            font=("Segoe UI", 8), fill=colors["muted"],
        )

        self.extra_button = self.add_button(
            WINDOW_WIDTH - OUTER_MARGIN - 34, OUTER_MARGIN, 34, 34,
            "✕" if self.panel_expanded else "🔧",
            self.toggle_extra_panel,
            "launch" if self.panel_expanded else "ghost",
            ("Segoe UI Emoji", 15),
            fg_override="muted",
        )
        self.refresh_popup()

    # ----- Extra panel (tabs) -----

    def draw_extra_panel(self, colors, live_content):
        window_width = self.current_window_width()
        panel_x = WINDOW_WIDTH
        terminal_bg = "#050A08" if self.dark else "#101820"
        terminal_fg = "#8CFFB0" if self.dark else "#A5FFD0"
        self.canvas.create_rectangle(
            panel_x, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="",
        )
        self.canvas.create_line(
            panel_x, 24, panel_x, WINDOW_HEIGHT - 24,
            fill=colors["border"], width=1,
        )
        self.canvas.create_text(
            panel_x + 28, 28, text="Extra's", anchor="nw",
            font=("Segoe UI", 20, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + 30, 66, text="Logs & Commands | Settings & Fail Safe | Changes & Bugfixes", anchor="nw",
            font=("Segoe UI", 9), fill=colors["muted"],
        )

        # Tab bar: three tabs spanning the full content width (24..532) so
        # they line up with the dropdown, log box, send button and version.
        self.tab_buttons["logs"] = self.add_button(
            panel_x + 24, 100, 164, 34, "Log Viewer",
            lambda: self.set_extra_tab("logs"),
            "launch" if self.extra_tab == "logs" else "ghost",
            ("Segoe UI", 9, "bold"),
        )
        self.tab_buttons["settings"] = self.add_button(
            panel_x + 196, 100, 164, 34, "Settings",
            lambda: self.set_extra_tab("settings"),
            "launch" if self.extra_tab == "settings" else "ghost",
            ("Segoe UI", 9, "bold"),
        )
        self.tab_buttons["changes"] = self.add_button(
            panel_x + 368, 100, 164, 34, "Change log",
            lambda: self.set_extra_tab("changes"),
            "launch" if self.extra_tab == "changes" else "ghost",
            ("Segoe UI", 9, "bold"),
        )

        if self.extra_tab == "logs":
            self.draw_log_tab(colors, terminal_bg, terminal_fg, live_content, panel_x)
        elif self.extra_tab == "changes":
            self.draw_changes_tab(colors, panel_x)
        else:
            self.draw_settings_tab(colors, panel_x)


    def draw_log_tab(self, colors, terminal_bg, terminal_fg, live_content, panel_x):
        self.log_dropdown_button = self.add_button(
            panel_x + 24, 146, 508, 36,
            f"{self.selected_log}  {'▴' if self.log_menu_open else '▾'}",
            self.toggle_log_menu,
            "secondary",
            ("Segoe UI", 10, "bold"),
        )

        draw_rounded(
            self.canvas, panel_x + 24, 198, 508, 434, 12,
            fill=terminal_bg, outline=colors["border"], width=1,
        )
        self.live_log_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=terminal_bg, fg=terminal_fg, insertbackground=terminal_fg,
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self._live_win = self.canvas.create_window(
            panel_x + 38, 212, anchor="nw", width=466, height=406,
            window=self.live_log_text,
        )
        self.live_scrollbar, self._live_sb_win = self.add_themed_scrollbar(
            self.live_log_text, panel_x + 508, 212, 12, 406, colors,
        )
        self.live_log_text.tag_configure("err", foreground=colors["error"])
        if live_content:
            self.live_log_text.configure(state="normal")
            self.live_log_text.insert("1.0", live_content)
            self.live_log_text.configure(state="disabled")
            self.highlight_errors(full=True)

        # Input bar at the bottom of the log viewer
        self.log_input = tk.Entry(
            self.canvas,
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=colors["border"], highlightcolor=colors["accent"],
            font=("Consolas", 9),
            bg=colors["input_bg"], fg=colors["fg"], insertbackground=colors["fg"],
        )
        self.log_input.insert(0, "type a command…")
        self.log_input.bind("<FocusIn>", self.clear_input_placeholder)
        self.log_input.bind("<Return>", lambda _: self.handle_log_command())
        # Pause/resume for the live tail: a small square pause/play button at
        # the left of the command input bar.
        self.pause_button = self.add_button(
            panel_x + 24, 644, 34, 34,
            "▶" if self.log_paused else "⏸",
            self.toggle_log_pause, "ghost", ("Segoe UI Symbol", 13, "bold"), radius=6,
        )
        self._input_win = self.canvas.create_window(
            panel_x + 66, 644, anchor="nw", width=350, height=34,
            window=self.log_input,
        )
        self.send_button = self.add_button(
            panel_x + 424, 644, 108, 34, "Send",
            self.handle_log_command, "launch", ("Segoe UI", 9, "bold"),
        )
        # Bottom-left corner label for the live tail.
        self.live_tail_item = self.canvas.create_text(
            panel_x + 24, 708, anchor="w",
            text="PAUSED" if self.log_paused else "LIVE TAIL",
            font=("Segoe UI", 8, "bold"),
            fill=colors["starting"] if self.log_paused else colors["running"],
        )

        if self.log_menu_open:
            menu_x, menu_y, menu_w = panel_x + 24, 188, 508
            self._menu_rect = None  # set after measuring the packed menu
            # Canvas window items (the log Text) always render above polygon
            # items, so a polygon menu can never sit on top of the log viewer.
            # The menu is therefore a real tk.Frame embedded as a window item;
            # window items respect stacking among themselves, so tag_raise lifts
            # the menu above the log Text window.
            menu = tk.Frame(
                self.canvas,
                bg=colors["panel"],
                bd=1,
                highlightthickness=1,
                highlightbackground=colors["border"],
            )
            for source in LOG_SOURCES:
                selected = source == self.selected_log
                marker = "●  " if selected else "    "
                entry = tk.Button(
                    menu,
                    text=f"{marker}{source}",
                    anchor="w",
                    relief="flat",
                    bd=0,
                    padx=10,
                    bg=colors["launch"] if selected else colors["panel"],
                    fg=colors["white"] if selected else colors["fg"],
                    activebackground=colors["launch_hover"],
                    activeforeground=colors["fg"],
                    font=("Segoe UI", 10, "bold"),
                    command=lambda src=source: self.on_log_selection(src),
                )
                entry.pack(fill="x", padx=6, pady=2)
            # measure the real packed height so no empty strip is left
            # underneath the last entry
            menu.update_idletasks()
            menu_h = menu.winfo_reqheight()
            self._menu_rect = (menu_x, menu_y, menu_x + menu_w, menu_y + menu_h)
            self.log_menu = menu
            self._menu_win = self.canvas.create_window(
                menu_x, menu_y, anchor="nw",
                width=menu_w, height=menu_h,
                window=menu, tags=("log_menu",),
            )
            self.canvas.tag_raise("log_menu")
        else:
            self._menu_rect = None

    def draw_changes_tab(self, colors, panel_x):
        """Change log tab: read-only view of CHANGELOG, newest version first."""
        draw_rounded(
            self.canvas, panel_x + 24, 146, 508, 534, 12,
            fill=colors["log"], outline=colors["border"], width=1,
        )
        text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=colors["log"], fg=colors["fg"], insertbackground=colors["fg"],
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self.changes_text = text
        self._changes_win = self.canvas.create_window(
            panel_x + 38, 160, anchor="nw", width=466, height=506, window=text,
        )
        self.changes_scrollbar, self._changes_sb_win = self.add_themed_scrollbar(
            text, panel_x + 508, 160, 12, 506, colors,
        )
        text.configure(state="normal")
        text.tag_configure("vtag", foreground=colors["accent"], font=("Consolas", 9, "bold"))
        for version, entries in CHANGELOG:
            text.insert("end", f"{version}\n", ("vtag",))
            for entry in entries:
                text.insert("end", f"  •  {entry}\n")
            text.insert("end", "\n")
        text.configure(state="disabled")

    def draw_settings_tab(self, colors, panel_x):
        # Rows are 164x34, stacked with a 42px pitch (same as the tab buttons).
        # Row 1: theme dropdown + hint (text sits right of the button)
        self.theme_dropdown_button = self.add_button(
            panel_x + 24, 140, 164, 34,
            f"Theme: {theme_label(self.theme_name)}  {'▴' if self.theme_menu_open else '▾'}",
            self.toggle_theme_menu, "ghost", ("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            panel_x + 200, 157, anchor="w",
            text="Pick a theme: Dark, Light & more available",
            font=("Segoe UI", 9), fill=colors["muted"],
        )
        if self.theme_menu_open:
            menu_x, menu_y, menu_w = panel_x + 24, 178, 250
            # window item (tk.Frame) so the menu renders above other items,
            # same approach as the log source dropdown
            menu = tk.Frame(
                self.canvas,
                bg=colors["panel"],
                bd=1,
                highlightthickness=1,
                highlightbackground=colors["border"],
            )
            for name in THEME_ORDER:
                selected = name == self.theme_name
                marker = "●  " if selected else "    "
                entry = tk.Button(
                    menu,
                    text=f"{marker}{theme_label(name)}",
                    anchor="w",
                    relief="flat",
                    bd=0,
                    padx=10,
                    bg=colors["launch"] if selected else colors["panel"],
                    fg=colors["white"] if selected else colors["fg"],
                    activebackground=colors["launch_hover"],
                    activeforeground=colors["fg"],
                    font=("Segoe UI", 9, "bold"),
                    command=lambda n=name: self.on_theme_selection(n),
                )
                entry.pack(fill="x", padx=6, pady=2)
            # measure the real packed height so no empty strip is left
            # underneath the last entry (Matrix)
            menu.update_idletasks()
            menu_h = menu.winfo_reqheight()
            self._theme_menu_rect = (menu_x, menu_y, menu_x + menu_w, menu_y + menu_h)
            self.theme_menu = menu
            self._theme_win = self.canvas.create_window(
                menu_x, menu_y, anchor="nw",
                width=menu_w, height=menu_h,
                window=menu, tags=("theme_menu",),
            )
            self.canvas.tag_raise("theme_menu")
        else:
            self._theme_menu_rect = None
        # Row 2: launch tile style (icons or text) + hint
        self.tile_mode_button = self.add_button(
            panel_x + 24, 182, 164, 34,
            f"Tiles: {'Text' if self.tile_mode == 'text' else 'Icons'}",
            self.toggle_tile_mode, "ghost", ("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            panel_x + 200, 199, anchor="w",
            text="Switch the launch tiles between SVG icons and text labels",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Row 3: open the Logs folder + hint
        self.add_button(
            panel_x + 24, 224, 164, 34,
            "Open Logs", self.open_logs_folder, "secondary",
            ("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            panel_x + 200, 241, anchor="w",
            text="Opens the Logs folder (Active_logs & Backup_logs)",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Row 4: fail-safe kill + hint
        self.add_button(
            panel_x + 24, 266, 164, 34,
            "Kill all services", self.kill_all_services, "danger",
            ("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            panel_x + 200, 283, anchor="w",
            text="Kill switch: checks and kills all services",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Row 5: restart the launcher itself + hint
        self.add_button(
            panel_x + 24, 308, 164, 34,
            "Restart Launcher", self.restart_launcher, "secondary",
            ("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            panel_x + 200, 325, anchor="w",
            text="Starts a fresh launcher window and closes this one",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Row 6: exit the launcher
        self.add_button(
            panel_x + 24, 350, 164, 34,
            "Exit Launcher", self.on_close, "secondary",
            ("Segoe UI", 9, "bold"),
        )
        # Commands list: one dotted line per command
        self.canvas.create_text(
            panel_x + 24, 412, anchor="nw",
            text=("Commands (type them in the Log Viewer input bar):\n"
                  "· status\n"
                  "· start llama | openwebui | comfy | all\n"
                  "· stop llama | openwebui | comfy | all\n"
                  "· killall\n"
                  "· clear\n"
                  "· theme\n"
                  "\nHotkeys: F1 llama · F2 OpenWebUI · F3 LLM stack\n"
                  "F4 ComfyUI · F5 everything · F6 restart launcher"),
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Credits
        self.canvas.create_text(
            panel_x + 24, 580, anchor="nw",
            text="Credits",
            font=("Segoe UI", 9, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + 24, 598, anchor="nw",
            text="· Clanker\n· Clanker Supervisor: Hylke",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )

    def set_extra_tab(self, tab):
        if tab == self.extra_tab:
            return
        self.extra_tab = tab
        self.log_menu_open = False
        self.theme_menu_open = False
        self.draw_ui()
        if tab == "logs" and self.panel_expanded:
            self.read_live_log(reset=True)

    def clear_input_placeholder(self, _event):
        if self.log_input is not None and self.log_input.get() == "type a command…":
            self.log_input.delete(0, "end")

    def handle_log_command(self):
        if self.log_input is None:
            return
        raw = self.log_input.get().strip()
        if raw and raw != "type a command…":
            self.emit_log(f"> {raw}")
        self.log_input.delete(0, "end")
        self.log_input.insert(0, "type a command…")
        self.run_text_command(raw.lower())

    def run_text_command(self, text):
        parts = text.split()
        if not parts:
            return
        verb = parts[0]
        if verb == "status":
            for name in PROCESS_SPECS:
                self.emit_log(f"{PROCESS_SPECS[name]['label']}: {STATUS_TEXT[self.status[name]]}")
        elif verb == "clear":
            self.log_text.configure(state="normal")
            self.log_text.delete("1.0", "end")
            self.log_text.configure(state="disabled")
        elif verb == "theme":
            self.toggle_theme()
        elif verb in ("start", "stop") and len(parts) > 1:
            target = parts[1]
            mapping = {
                "llama": self.toggle_llm if verb == "start" else self.stop_llm,
                "openwebui": self.toggle_llm if verb == "start" else self.stop_llm,
                "comfy": self.toggle_comfy if verb == "start" else self.stop_comfy,
                "all": self.toggle_all if verb == "start" else self.stop_all,
            }
            action = mapping.get(target)
            if action is None:
                self.emit_log(f"Unknown target '{target}'. Use llama, openwebui, comfy or all.")
            else:
                action()
        elif verb in ("killall", "kill"):
            self.kill_all_services()
        else:
            self.emit_log("Unknown command. Try: status, start/stop <llama|openwebui|comfy|all>, killall, clear, theme")

    def kill_all_services(self):
        # Fail-safe: always allowed, even while services are starting/stopping or
        # the busy lock is stuck. That is exactly when it is needed.
        self.start_stop_progress(tuple(PROCESS_SPECS), title="Fail-safe: stopping all services")
        self.emit_log("Fail-safe: scanning for llama / OpenWebUI / ComfyUI processes…")
        threading.Thread(target=self.kill_all_worker, daemon=True).start()

    def kill_all_worker(self):
        self.llm_cancel.set()
        total = 0
        for name, spec in PROCESS_SPECS.items():
            pids = pids_matching_commandline(spec["match"])
            killed = 0
            for pid in pids:
                result = subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                    check=False,
                )
                if result.returncode == 0:
                    killed += 1
            total += killed
            if killed:
                self.emit_log(f"Killed {killed} {spec['label']} process(es).")
            else:
                self.emit_log(f"No running {spec['label']} processes found.")
        with self.process_lock:
            for name, process in list(self.processes.items()):
                if process.poll() is None:
                    self.processes.pop(name, None)
                    handle = self.log_handles.pop(name, None)
                    if handle is not None:
                        handle.close()
            self.adopted.clear()
        for name in PROCESS_SPECS:
            if self.status.get(name) in ("running", "starting", "stopping"):
                self.emit_status(name, "stopped")
        self.emit_log(f"Fail-safe done. {total} process(es) killed in total.")
        self.start_cooldown()

    def toggle_log_menu(self):
        self.log_menu_open = not self.log_menu_open
        self.theme_menu_open = False
        self.draw_ui()

    def toggle_theme(self):
        # Switching themes is instant; it also cancels a running matrix effect.
        self.cancel_matrix_egg()
        try:
            index = THEME_ORDER.index(self.theme_name)
        except ValueError:
            index = 0
        nxt = THEME_ORDER[(index + 1) % len(THEME_ORDER)]
        if nxt == "matrix":
            # the theme switch itself happens mid-egg, once the fade-to-black
            # is fully opaque (see _matrix_frame)
            self.start_matrix_egg()
            self._matrix_pending_theme = "matrix"
            self.save_theme(nxt)
        else:
            self._matrix_pending_theme = None
            self.theme_name = nxt
            self.save_theme()
            self.apply_window_alpha()
            self.draw_ui()

    def toggle_theme_menu(self):
        self.cancel_matrix_egg()
        self.theme_menu_open = not self.theme_menu_open
        self.log_menu_open = False
        self.draw_ui()

    def on_theme_selection(self, name):
        if name not in THEMES:
            return
        self.theme_menu_open = False
        self.cancel_matrix_egg()
        if name == "matrix":
            # switch to the matrix theme only once the fade-to-black is fully
            # opaque, in the middle of the transition, so it can be seen switching
            self.start_matrix_egg()
            self._matrix_pending_theme = "matrix"
            self.save_theme(name)
        else:
            self._matrix_pending_theme = None
            self.theme_name = name
            self.save_theme()
            self.apply_window_alpha()
            self.draw_ui()

    # ----- Matrix theme easter egg -----

    def start_matrix_egg(self):
        """Matrix sequence: a quick fade to black, then the classic green letter
        rain on black, then a fade out into the matrix-themed panel. The fade-in
        plus rain are hard-capped at MATRIX_MAX_FRAMES (3 seconds); any click or
        theme switch skips the effect."""
        self.cancel_matrix_egg()
        self._matrix_active = True
        self._matrix_phase = "fadein"
        self._matrix_redraw = False
        self._matrix_from_color = self.theme()["bg"]
        width = self._forced_width or self.current_window_width()
        # rain: a column every 8px (about a third fewer letters than the 5px
        # version) with a wide head start and varied speeds, so the drops are
        # spread out over time instead of all falling at once; some never reach
        # the bottom before the outro fades them out
        self._matrix_cols = [
            {"x": x, "y": -random.randint(0, 700), "speed": random.randint(8, 24)}
            for x in range(6, width, 8)
        ]
        self._matrix_frames = 0
        self._matrix_outro_frames = 0
        # hide the embedded widgets (dropdown, log viewer, live tail, scrollbars)
        # from the very first frame; faded redraws re-hide them (see _draw_ui_faded)
        self._hide_window_items()
        self._matrix_anim_id = self.safe_after(30, self._matrix_frame)

    def cancel_matrix_egg(self):
        self._matrix_active = False
        self._matrix_phase = None
        if self._matrix_anim_id is not None:
            try:
                self.root.after_cancel(self._matrix_anim_id)
            except Exception:
                pass
            self._matrix_anim_id = None
        try:
            self.canvas.delete("matrix_egg")
        except Exception:
            pass
        self._show_window_items()
        # if the egg was cut short (click/switch), the picked matrix theme
        # still applies
        pending = getattr(self, "_matrix_pending_theme", None)
        if pending:
            self._matrix_pending_theme = None
            self.theme_name = pending
            try:
                self.apply_window_alpha()
            except Exception:
                pass

    def _set_window_items_hidden(self, hidden):
        # Canvas window items (embedded widgets) always render above polygon
        # items, so they must be explicitly hidden while the rain overlay covers
        # the panel; the next draw_ui recreates them visible again.
        state = "hidden" if hidden else "normal"
        for attr in ("_log_win", "_live_win", "_input_win", "_menu_win", "_changes_win", "_theme_win",
                     "_log_sb_win", "_live_sb_win", "_changes_sb_win"):
            win_id = getattr(self, attr, None)
            if win_id is not None:
                try:
                    self.canvas.itemconfigure(win_id, state=state)
                except Exception:
                    pass
        for bar in getattr(self, "scrollbars", []):
            bar.set_visible(not hidden)

    def _hide_window_items(self):
        self._set_window_items_hidden(True)

    def _show_window_items(self):
        self._set_window_items_hidden(False)

    def _draw_ui_faded(self, amount):
        """Redraw the whole panel with every theme color blended toward black by
        `amount` (0 = full theme colors, 1 = black). Used for the matrix egg's
        fade-to-black and fade-to-matrix phases."""
        base_theme = self.theme  # bound method (or test double), captured before shadowing

        def faded_theme():
            colors = base_theme()
            return {
                key: (blend_colors(value, "#000000", amount)
                      if isinstance(value, str) and value.startswith("#") else value)
                for key, value in colors.items()
            }

        self.theme = faded_theme  # instance attribute shadows the method
        try:
            self._matrix_redraw = True
            self.draw_ui()
            if getattr(self, "_matrix_phase", None) == "fadein":
                # draw_ui recreated the embedded widgets visible; hide them
                # again so the fade-to-black shows no dropdown/tail
                self._hide_window_items()
        finally:
            self._matrix_redraw = False
            self.__dict__.pop("theme", None)  # restore the real theme()

    @staticmethod
    def _matrix_shades():
        return ("#E2FFE9", "#A8FFC4", "#6EFF9E", "#39FF6E", "#1FCC57", "#12A03E",
                "#0B7A2E", "#07571F", "#054016", "#03300F", "#02220A", "#011605")

    def _draw_matrix_rain(self, fade_to_black, advance=True):
        """Draw one rain frame; fade_to_black blends every letter toward
        black (the outro fades the letters out with the black while they keep
        falling). Returns True while any drop is still above the bottom."""
        shades = self._matrix_shades()
        still_falling = False
        for col in self._matrix_cols:
            if advance:
                col["y"] += col["speed"]
            for i, shade in enumerate(shades):
                yy = col["y"] - i * 14
                if 0 <= yy < WINDOW_HEIGHT:
                    fill = blend_colors(shade, "#000000", fade_to_black) if fade_to_black else shade
                    self.canvas.create_text(
                        col["x"], yy, anchor="nw", text=random.choice(MATRIX_CHARS),
                        font=("Segoe UI Symbol", 12, "bold"), fill=fill,
                        tags=("matrix_egg",),
                    )
            if col["y"] - (len(shades) - 1) * 14 < WINDOW_HEIGHT:
                still_falling = True
        return still_falling

    def _matrix_frame(self):
        if not self._matrix_active or self._closed:
            return
        width = self._forced_width or self.current_window_width()
        phase = getattr(self, "_matrix_phase", "rain")

        if phase == "fadein":
            # quick fade to black: redraw the current theme blending to black
            self._matrix_frames += 1
            amount = min(1.0, self._matrix_frames / MATRIX_FADE_FRAMES)
            self._draw_ui_faded(amount)
            if amount >= 1.0:
                # black is fully opaque now: switch to the matrix theme here,
                # in the middle of the transition, so it can be seen switching
                pending = getattr(self, "_matrix_pending_theme", None)
                if pending:
                    self._matrix_pending_theme = None
                    self.theme_name = pending
                    self.apply_window_alpha()
                self._matrix_phase = "rain"
                self._hide_window_items()
            self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            return

        if phase == "rain":
            # letter rain on pure black; the overlay covers the panel and the
            # embedded widgets were hidden when the rain started
            self.canvas.delete("matrix_egg")
            self.canvas.create_rectangle(0, 0, width, WINDOW_HEIGHT,
                                         fill="#000000", outline="", tags=("matrix_egg",))
            still_falling = self._draw_matrix_rain(0.0)
            self._matrix_frames += 1
            # rain budget: stop while letters are still on screen so the outro
            # can fade them out; hard cap: fade-in + rain never exceed 3 seconds
            rain_frames = self._matrix_frames - MATRIX_FADE_FRAMES
            if still_falling and rain_frames < MATRIX_RAIN_FRAMES and self._matrix_frames < MATRIX_MAX_FRAMES:
                self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            else:
                self._matrix_phase = "outro"
                self._matrix_outro_frames = 0
                self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            return

        # outro: fade from black into the matrix-themed panel while the rain
        # keeps falling and fades out WITH the black, so no letters pop at
        # full brightness once the black has faded out
        self._matrix_outro_frames += 1
        t = min(1.0, self._matrix_outro_frames / MATRIX_OUTRO_FRAMES)
        self._draw_ui_faded(1.0 - t)
        if t < 1.0:
            self._draw_matrix_rain(t)
        if t >= 1.0:
            # settled: full matrix theme, effect over; wipe any leftover
            # rain letters before the final repaint
            self._matrix_active = False
            self._matrix_phase = None
            self._matrix_anim_id = None
            self.canvas.delete("matrix_egg")
            self.draw_ui()
        else:
            self._matrix_anim_id = self.safe_after(30, self._matrix_frame)

    def llm_active(self):
        if self.llm_thread is not None and self.llm_thread.is_alive():
            return True
        return self.is_running("llama") or self.is_running("openwebui")

    def all_apps_running(self):
        return all(self.is_running(name) for name in PROCESS_SPECS)

    def transition_state(self, names):
        states = [self.status.get(name) for name in names]
        if "stopping" in states:
            return "stopping"
        if "starting" in states:
            return "starting"
        return None

    def is_busy(self):
        if any(state in ("starting", "stopping") for state in self.status.values()):
            return True
        return time.monotonic() < self.cooldown_until

    def start_cooldown(self):
        self.cooldown_until = time.monotonic() + STOP_COOLDOWN_SECONDS
        self.refresh_launch_buttons()
        self.safe_after(int(STOP_COOLDOWN_SECONDS * 1000) + 100, self.refresh_launch_buttons)

    def refresh_launch_buttons(self):
        if self.llm_button is None or self.comfy_button is None or self.all_button is None:
            return
        busy = self.is_busy()
        tiles = getattr(self, "tile_icons", {})
        llm_transition = self.transition_state(("llama", "openwebui"))
        comfy_transition = self.transition_state(("comfy",))
        all_transition = self.transition_state(tuple(PROCESS_SPECS))

        llm_idle, llm_running = self.tile_labels("llm")
        if llm_transition in ("stopping", "starting"):
            llm_text, llm_role = ("Stopping…" if llm_transition == "stopping" else "Starting…"), "secondary"
        elif self.llm_active():
            llm_text, llm_role = ("" if tiles.get("llm") else llm_running), "danger"
        else:
            llm_text, llm_role = ("" if tiles.get("llm") else llm_idle), "launch"
        self.llm_button.update(text=llm_text, role=llm_role, enabled=not busy,
                                font=self.tile_font())

        comfy_idle, comfy_running = self.tile_labels("comfy")
        if comfy_transition in ("stopping", "starting"):
            comfy_text, comfy_role = ("Stopping…" if comfy_transition == "stopping" else "Starting…"), "secondary"
        elif self.is_running("comfy"):
            comfy_text, comfy_role = ("" if tiles.get("comfy") else comfy_running), "danger"
        else:
            comfy_text, comfy_role = ("" if tiles.get("comfy") else comfy_idle), "launch"
        self.comfy_button.update(text=comfy_text, role=comfy_role, enabled=not busy,
                                  font=self.tile_font())

        all_idle, all_running = self.tile_labels("all")
        if all_transition in ("stopping", "starting"):
            all_text, all_role = ("Stopping…" if all_transition == "stopping" else "Starting…"), "secondary"
        elif self.all_apps_running():
            all_text, all_role = ("" if tiles.get("all") else all_running), "danger"
        else:
            all_text, all_role = ("" if tiles.get("all") else all_idle), "launch"
        self.all_button.update(text=all_text, role=all_role, enabled=not busy,
                                font=self.tile_font())
        self.refresh_status_buttons()

    def hotkey_toggle(self, name):
        """F1/F2: toggle a single service (llama / openwebui) on or off."""
        if self.is_busy():
            return
        self.emit_log(f"Hotkey: toggling {PROCESS_SPECS[name]['label']} on/off")
        self.status_button_action(name)

    def toggle_llm(self):
        if self.is_busy():
            return
        if self.llm_active():
            self.stop_llm()
        else:
            self.start_progress(("llama", "openwebui"))
            self.launch_llm_stack()
        self.refresh_launch_buttons()

    def toggle_comfy(self):
        if self.is_busy():
            return
        if self.is_running("comfy"):
            self.stop_comfy()
        else:
            self.start_progress(("comfy",))
            self.launch_comfy()
        self.refresh_launch_buttons()

    def toggle_all(self):
        if self.is_busy():
            return
        if self.all_apps_running():
            self.stop_all()
        else:
            self.start_progress(tuple(PROCESS_SPECS))
            self.launch_all()
        self.refresh_launch_buttons()

    def refresh_status_buttons(self):
        """Mini play/stop + recycle buttons in the System Status rows: play (▶)
        when stopped, stop (×) when running, recycle (⟳) only while running."""
        busy = self.is_busy()
        for name, pair in getattr(self, "status_buttons", {}).items():
            main_btn, restart_btn = pair
            state = self.status.get(name, "stopped")
            running = self.is_running(name)
            if running:
                main_btn.update(text="×", role="danger", enabled=not busy,
                                  font=("Segoe UI Symbol", 13, "bold"))
            elif state in ("starting", "stopping"):
                main_btn.update(text="▶", role="secondary", enabled=False,
                                font=("Segoe UI Symbol", 10, "bold"))
            else:
                main_btn.update(text="▶", role="launch", enabled=not busy,
                                font=("Segoe UI Symbol", 10, "bold"))
            restart_btn.set_visible(running)
            restart_btn.update(enabled=running and not busy)

    def status_button_action(self, name):
        """Mini button in a status row: play launches that service, × stops it."""
        if self.is_busy():
            return
        label = PROCESS_SPECS[name]["label"]
        if self.is_running(name):
            self.request_stop((name,), title=f"Stopping {label}")
        else:
            self.launch_single(name)
        self.refresh_launch_buttons()

    def launch_single(self, name):
        """Launch exactly one service (from its own status-row play button)."""
        if name not in PROCESS_SPECS:
            return
        if self.is_running(name):
            self.emit_log(f"{PROCESS_SPECS[name]['label']} is already running.")
            return
        label = PROCESS_SPECS[name]["label"]
        self.start_progress((name,), title=f"Launching {label}")
        if name == "comfy":
            self.launch_comfy()
            return
        self.llm_cancel.clear()
        self.set_status(name, "starting")
        process = self.start_process(name)
        if process is None:
            self.set_status(name, "error")
            return
        threading.Thread(target=self.single_worker, args=(name, process), daemon=True).start()

    def single_worker(self, name, process):
        spec = PROCESS_SPECS[name]
        limits = {
            "llama": LLAMA_TIMEOUT_SECONDS,
            "openwebui": OPENWEBUI_TIMEOUT_SECONDS,
            "comfy": COMFY_TIMEOUT_SECONDS,
        }
        timeout_is_error = {"llama": True, "openwebui": False, "comfy": False}
        self.emit_log(f"Waiting for {spec['label']} HTTP readiness…")
        result = wait_for_http(process, spec["urls"], limits[name], self.llm_cancel)
        if result == "cancelled":
            if self.status.get(name) == "starting":
                self.emit_status(name, "stopped")
            return
        if result == "ready":
            self.emit_status(name, "running")
            self.emit_log(f"{spec['label']} is ready.")
            others_done = all(
                self.status.get(n) in ("running", "error")
                for n in self.launch_targets if n != name
            )
            if others_done:
                self.events.put(("progress_finish",))
        elif result == "exited":
            self.emit_status(name, "error")
            self.emit_log(f"{spec['label']} exited during startup. Check Active_logs/{spec['log']}.")
        elif result == "timeout":
            if timeout_is_error.get(name):
                self.emit_status(name, "error")
                self.emit_log(f"{spec['label']} did not respond within {limits[name] // 60} minutes; check Logs/Active_logs/{spec['log']}.")
            else:
                self.emit_status(name, "running")
                self.emit_log(f"{spec['label']} is up but did not answer HTTP within {limits[name] // 60} minutes; check Logs/Active_logs/{spec['log']}.")

    def restart_service(self, name):
        """Recycle button: stop the service, then launch it again once stopped."""
        if self.is_busy() or not self.is_running(name):
            return
        if self._stop_thread is not None and self._stop_thread.is_alive():
            return
        label = PROCESS_SPECS[name]["label"]
        self._restart_after_stop = name
        if name in ("llama", "openwebui"):
            self.llm_cancel.set()
        self.request_stop((name,), title=f"Restarting {label}")
        self.refresh_launch_buttons()

    def set_status(self, name, state):
        self.status[name] = state
        self.status_since[name] = time.monotonic()
        if name in self.status_items:
            text_item, uptime_item, usage_item = self.status_items[name]
            color = self.theme()[STATUS_COLOR[state]]
            self.canvas.itemconfigure(text_item, text=STATUS_TEXT[state], fill=color)
            self._update_uptime(name, uptime_item)
        self.update_progress()
        self.refresh_launch_buttons()

    def _update_uptime(self, name, item):
        if self.status.get(name) == "running":
            text = format_uptime(time.monotonic() - self.status_since.get(name, time.monotonic()))
        else:
            text = ""
        try:
            self.canvas.itemconfigure(item, text=text)
        except Exception:
            pass

    def update_uptimes(self):
        for name, entry in list(self.status_items.items()):
            if len(entry) >= 3:
                self._update_uptime(name, entry[1])

    def usage_text(self, name):
        """One-line CPU/RAM(/GPU) usage string for a Systems row."""
        u = self.usage.get(name) or {"cpu": 0.0, "ram": 0, "gpu": None}
        text = f"CPU {u['cpu']:4.0f}%  RAM {u['ram'] / 1073741824:.1f}GB"
        if name == "comfy":
            text += f"  GPU {u['gpu']}%" if u["gpu"] is not None else "  GPU —"
        return text

    def update_usage(self):
        """Refresh the per-service CPU/RAM (one PowerShell call) and GPU
        (nvidia-smi, ComfyUI only) columns in the Systems section.
        No-ops off Windows."""
        samples = sample_all_process_usage()
        now = time.monotonic()
        cpus = os.cpu_count() or 1
        gpu = None
        for name, spec in PROCESS_SPECS.items():
            pids = [
                pid for pid, (_ws, _cpu, cmd) in samples.items()
                if any(m in cmd for m in spec["match"])
            ]
            ram = sum(samples[p][0] for p in pids)
            cpu_total = sum(samples[p][1] for p in pids)
            prev = self._last_cpu_sample.get(name)
            cpu_pct = 0.0
            if prev and pids and now > prev[0]:
                cpu_pct = max(
                    0.0,
                    min(100.0, (cpu_total - prev[1]) / ((now - prev[0]) * cpus) * 100.0),
                )
            self._last_cpu_sample[name] = (now, cpu_total)
            if name == "comfy" and pids and gpu is None:
                gpu = gpu_utilization()
            self.usage[name] = {
                "cpu": cpu_pct,
                "ram": ram,
                "gpu": gpu if name == "comfy" else None,
            }
            entry = self.status_items.get(name)
            if entry is not None:
                try:
                    self.canvas.itemconfigure(entry[2], text=self.usage_text(name))
                except Exception:
                    pass

    def emit_status(self, name, state):
        self.events.put(("status", name, state))

    def emit_log(self, message):
        self.events.put(("log", message))

    def write_log(self, message):
        if self.log_text is None:
            # main panel not drawn yet (startup): buffer until it is
            self._log_buffer.append(f"{time.strftime('%H:%M:%S')}  {message}\n")
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{time.strftime('%H:%M:%S')}  {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def process_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event[0] == "log":
                self.write_log(event[1])
            elif event[0] == "status":
                _, name, state = event
                if (
                    name in ("llama", "openwebui")
                    and self.llm_cancel.is_set()
                    and state in ("starting", "running")
                ):
                    continue
                self.set_status(name, state)
                if state == "running" and name in PROCESS_SPECS:
                    # the most recently booted service becomes the log viewer
                    # default (ComfyUI over OpenWebUI over llama server)
                    self.selected_log = PROCESS_SPECS[name]["label"]
                    if self.panel_expanded:
                        self.draw_ui()
                    # and its browser page (opened by the .bat) gets centered once
                    now = time.monotonic()
                    if now - getattr(self, "_last_center_urls", 0.0) > 10:
                        self._last_center_urls = now
                        self.safe_after(5000, self.center_url_windows)
            elif event[0] == "progress_finish":
                if self._progress_hide_id is not None:
                    try:
                        self.root.after_cancel(self._progress_hide_id)
                    except Exception:
                        pass
                    self._progress_hide_id = None
                self.hide_progress()
            elif event[0] == "adoption_step":
                # One more service checked during the startup scan: advance the
                # loading popup so each finished check is visible immediately.
                _, name = event
                self._adoption_checked.add(name)
                count = len(self._adoption_checked)
                self.progress_value = min(1.0, count / self._adoption_total)
                remaining = [PROCESS_SPECS[n]["label"] for n in PROCESS_SPECS
                             if n not in self._adoption_checked]
                tail = f"; still checking: {', '.join(remaining)}" if remaining else ""
                self.progress_step = (f"checked {PROCESS_SPECS[name]['label']} "
                                      f"({count}/{self._adoption_total}){tail}")
                self.refresh_popup()
            elif event[0] == "adoption_done":
                # Startup scan finished: the loading popup must fully close
                # (shrink away) BEFORE the main panel becomes visible.
                self.progress_value = 1.0
                self.progress_step = "all services checked"
                self.refresh_popup()
                if self.launch_targets:
                    self._reveal_main_panel()
                else:
                    self.hide_progress(on_done=self._reveal_main_panel)
            elif event[0] == "cooldown":
                self.start_cooldown()
            elif event[0] == "restart":
                _, name = event

                def do_restart(n=name):
                    if self._closed:
                        return
                    if n in ("llama", "openwebui"):
                        self.llm_cancel.clear()
                    self.launch_single(n)

                # wait out the stop cooldown so the relaunch is not "busy"
                self.safe_after(int(STOP_COOLDOWN_SECONDS * 1000) + 200, do_restart)
        self.safe_after(100, self.process_events)

    def is_running(self, name):
        with self.process_lock:
            process = self.processes.get(name)
            if process is not None and process.poll() is None:
                return True
            return name in self.adopted

    def running_names(self):
        with self.process_lock:
            names = [
                name
                for name, process in self.processes.items()
                if process.poll() is None
            ]
            for name in self.adopted:
                if name not in names:
                    names.append(name)
            return names

    def start_process(self, name):
        spec = PROCESS_SPECS[name]
        with self.process_lock:
            existing = self.processes.get(name)
            if existing is not None and existing.poll() is None:
                self.emit_log(f"{spec['label']} is already running.")
                return existing
            old_handle = self.log_handles.pop(name, None)
            if old_handle is not None:
                old_handle.close()
            batch_path = spec["bat"]
            if not batch_path.is_file():
                self.emit_log(f"Missing batch file: {batch_path}")
                return None
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            log_path = LOG_DIR / spec["log"]
            try:
                handle = log_path.open("a", encoding="utf-8")
                handle.write(f"\n--- Launcher start {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
                handle.flush()
                process = subprocess.Popen(
                    batch_command(batch_path),
                    cwd=str(spec["cwd"]),
                    stdin=subprocess.DEVNULL,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    creationflags=creation_flags(),
                    shell=False,
                )
            except Exception as exc:
                if "handle" in locals():
                    handle.close()
                self.emit_log(f"Could not start {spec['label']}: {exc}")
                return None
            self.processes[name] = process
            self.log_handles[name] = handle
            self.emit_log(f"Started {spec['label']} (PID {process.pid}).")
            self.emit_log(f"Log: {log_path}")
            return process

    def stop_process(self, name):
        spec = PROCESS_SPECS[name]
        # Only the bookkeeping happens under the lock. The slow work (PowerShell
        # PID scan, taskkill, process.wait) runs WITHOUT it; holding the lock
        # during those froze the whole UI thread in monitor_processes/is_running.
        with self.process_lock:
            process = self.processes.pop(name, None)
            handle = self.log_handles.pop(name, None)
            adopted = self.adopted.pop(name, None)
        if adopted is not None:
            # adopted via port check only -> PID list may be empty; rescan now
            pids_to_kill = adopted or pids_matching_commandline(spec["match"])
            if pids_to_kill:
                self.emit_log(f"Stopping {spec['label']} (detected PID {', '.join(map(str, pids_to_kill))})…")
                ok = True
                for pid in pids_to_kill:
                    result = subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/F"],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=15,
                        check=False,
                    )
                    if result.returncode != 0:
                        ok = False
                if not ok:
                    with self.process_lock:
                        self.adopted[name] = adopted
                    if handle is not None:
                        handle.close()
                    self.emit_log(f"Could not stop {spec['label']} (detected PID); it may still be running.")
                    return False
            else:
                self.emit_log(f"{spec['label']} was adopted but no PID found; leaving it alone.")
        if process is None:
            if handle is not None:
                handle.close()
            return True
        if process.poll() is None:
            self.emit_log(f"Stopping {spec['label']} (PID {process.pid})…")
            try:
                stop_process_tree(process)
            except Exception as exc:
                with self.process_lock:
                    self.processes[name] = process
                    if handle is not None:
                        self.log_handles[name] = handle
                self.emit_log(f"Could not stop {spec['label']}: {exc}")
                return False
        if handle is not None:
            handle.close()
        return True

    def launch_comfy(self):
        if self.is_running("comfy"):
            self.emit_log("ComfyUI is already running.")
            return
        # Clear a stale cancel from a previous stop: without this, comfy_worker's
        # readiness wait returns "cancelled" instantly and ComfyUI gets stuck
        # in "starting" forever, which then blocks every action as "busy".
        self.llm_cancel.clear()
        self.set_status("comfy", "starting")
        process = self.start_process("comfy")
        if process is None:
            self.set_status("comfy", "error")
            return
        threading.Thread(target=self.comfy_worker, args=(process,), daemon=True).start()

    def comfy_worker(self, process):
        self.emit_log("Waiting for ComfyUI HTTP readiness at http://127.0.0.1:8188…")
        result = wait_for_http(process, COMFY_URLS, COMFY_TIMEOUT_SECONDS, self.llm_cancel)
        if result == "cancelled":
            self.emit_log("ComfyUI startup was cancelled.")
            if self.status.get("comfy") == "starting":
                self.emit_status("comfy", "stopped")
            return
        if result == "ready":
            self.emit_status("comfy", "running")
            self.emit_log("ComfyUI is ready: http://127.0.0.1:8188")
        elif result == "exited":
            self.emit_status("comfy", "error")
            self.emit_log("ComfyUI exited during startup. Check Active_logs/comfyui.log.")
        elif result == "timeout":
            self.emit_status("comfy", "running")
            self.emit_log("ComfyUI process is up but did not answer HTTP within 5 minutes; check Logs/Active_logs/comfyui.log.")

    def launch_llm_stack(self):
        if self.llm_thread is not None and self.llm_thread.is_alive():
            self.emit_log("LLM stack startup is already in progress.")
            return
        if self.is_running("llama") and self.is_running("openwebui"):
            self.emit_log("The LLM stack is already running.")
            self.set_status("llama", "running")
            self.set_status("openwebui", "running")
            return
        self.llm_cancel.clear()
        self.llm_thread = threading.Thread(target=self.llm_worker, daemon=True)
        self.llm_thread.start()

    def llm_worker(self):
        with self.process_lock:
            if self.llm_cancel.is_set():
                return
            llama = self.start_process("llama")
            if llama is None:
                self.emit_status("llama", "error")
                return
        self.emit_status("llama", "starting")
        self.emit_log("Waiting for llama server HTTP readiness…")
        result = wait_for_http(llama, LLAMA_URLS, LLAMA_TIMEOUT_SECONDS, self.llm_cancel)
        if result == "cancelled":
            return
        if result == "exited":
            self.emit_status("llama", "error")
            self.emit_log("llama server exited before becoming ready; OpenWebUI was not started.")
            return
        if result == "timeout":
            self.emit_status("llama", "error")
            self.emit_log(
                f"llama server did not respond within {LLAMA_TIMEOUT_SECONDS // 60} minutes; "
                "OpenWebUI was not started. Check Active_logs/llama-server.log."
            )
            return
        self.emit_status("llama", "running")
        self.emit_log("llama server is ready. Starting OpenWebUI…")
        with self.process_lock:
            if self.llm_cancel.is_set():
                return
            openwebui = self.start_process("openwebui")
            if openwebui is None:
                self.emit_status("openwebui", "error")
                return
        if self.llm_cancel.is_set():
            return
        self.emit_status("openwebui", "starting")
        self.emit_log("Waiting for OpenWebUI at http://127.0.0.1:8080…")
        result = wait_for_http(openwebui, (OPENWEBUI_URL,), OPENWEBUI_TIMEOUT_SECONDS, self.llm_cancel)
        if result == "cancelled":
            return
        if result == "ready":
            self.emit_status("openwebui", "running")
            self.emit_log(f"OpenWebUI is ready: {OPENWEBUI_BROWSER_URL}")
            # The loading bar goes away as soon as OpenWebUI answers HTTP (and
            # nothing else is still launching). The browser page itself is opened
            # by start-openwebui.bat only; the launcher never opens a second tab.
            others_done = all(
                self.status.get(n) in ("running", "error")
                for n in self.launch_targets if n != "openwebui"
            )
            if others_done:
                self.events.put(("progress_finish",))
        elif result == "exited":
            self.emit_status("openwebui", "error")
            self.emit_log("OpenWebUI exited during startup. Check Active_logs/openwebui.log.")
        elif result == "timeout":
            self.emit_status("openwebui", "running")
            self.emit_log(
                "OpenWebUI is running, but its web interface did not respond within "
                f"{OPENWEBUI_TIMEOUT_SECONDS // 60} minutes. Check Active_logs/openwebui.log."
            )

    def launch_all(self):
        self.launch_comfy()
        self.launch_llm_stack()

    def stop_llm(self):
        self.llm_cancel.set()
        self.request_stop(("openwebui", "llama"))

    def stop_comfy(self):
        self.request_stop(("comfy",))

    def stop_all(self):
        self.llm_cancel.set()
        self.request_stop(tuple(PROCESS_SPECS))

    def request_stop(self, names, title=None):
        """Stop services on a worker thread so the UI stays live and the stop
        popup animates while taskkill runs (which can take a while).
        The popup is shown first and the actual stop starts about a second
        later, so the user always sees the 'Stopping...' feedback, even when
        the stop itself would finish almost instantly."""
        if self._stop_thread is not None and self._stop_thread.is_alive():
            return
        names = tuple(names)
        self.start_stop_progress(names, title=title)
        for name in names:
            if self.is_running(name):
                self.set_status(name, "stopping")
        self._stop_thread = threading.Thread(target=self._delayed_stop_worker, args=(names,), daemon=True)
        self._stop_thread.start()

    def _delayed_stop_worker(self, names):
        # Give the stop popup about a second to pop up before the services are
        # actually stopped; the visual feedback matters more than the wait.
        time.sleep(STOP_POPUP_DELAY_SECONDS)
        if self._closed:
            return
        self.stop_worker(names)

    def stop_worker(self, names):
        results = {}
        # No lock around the loop: stop_process does its slow work outside the
        # process lock, so the UI thread never freezes during a stop.
        for name in names:
            results[name] = self.stop_process(name)
        for name in names:
            ok = results[name]
            self.emit_status(name, "stopped" if ok else "error")
            if ok:
                self.emit_log(f"{PROCESS_SPECS[name]['label']} stopped.")
            else:
                self.emit_log(f"Could not fully stop {PROCESS_SPECS[name]['label']}; check the log.")
        self.events.put(("cooldown",))
        restart = getattr(self, "_restart_after_stop", None)
        if restart is not None:
            self._restart_after_stop = None
            self.events.put(("restart", restart))

    def stop_all_sync(self):
        """Blocking stop used when exiting the app (no popup needed then)."""
        self.llm_cancel.set()
        for name in PROCESS_SPECS:
            if self.is_running(name):
                self.set_status(name, "stopping")
        for name in PROCESS_SPECS:
            self.stop_process(name)
        for name in PROCESS_SPECS:
            self.set_status(name, "stopped")
        self.start_cooldown()

    def monitor_processes(self):
        exited = []
        with self.process_lock:
            for name, process in list(self.processes.items()):
                code = process.poll()
                if code is None:
                    continue
                self.processes.pop(name, None)
                handle = self.log_handles.pop(name, None)
                if handle is not None:
                    handle.close()
                exited.append((name, code))
        for name, code in exited:
            if self.status.get(name) in ("stopped", "error"):
                continue
            self.set_status(name, "error" if code != 0 else "stopped")
            self.emit_log(
                f"{PROCESS_SPECS[name]['label']} exited with code {code}. "
                f"See Logs/Active_logs/{PROCESS_SPECS[name]['log']}."
            )
        self._monitor_cycles += 1
        if self._monitor_cycles % 4 == 0:
            # refresh the CPU/RAM/GPU usage columns (every ~2s)
            self.update_usage()
        if self._monitor_cycles % 12 == 0:
            self.recheck_adopted_services()
        self.resolve_stuck_starting()
        self.update_uptimes()
        self.refresh_launch_buttons()
        self.safe_after(500, self.monitor_processes)

    def resolve_stuck_starting(self):
        """Safety net: if a service stays "starting" past its own readiness timeout
        plus a margin (e.g. its worker thread died), force it to running/error so
        the busy lock can never get stuck permanently."""
        limits = {
            "llama": LLAMA_TIMEOUT_SECONDS,
            "openwebui": OPENWEBUI_TIMEOUT_SECONDS,
            "comfy": COMFY_TIMEOUT_SECONDS,
        }
        for name, limit in limits.items():
            if self.status.get(name) != "starting":
                continue
            if time.monotonic() - self.status_since.get(name, 0) <= limit + 60:
                continue
            if self.is_running(name):
                self.set_status(name, "running")
                self.emit_log(f"{PROCESS_SPECS[name]['label']} is alive but never confirmed readiness; marked as Running.")
            else:
                self.set_status(name, "error")
                self.emit_log(f"{PROCESS_SPECS[name]['label']} never became ready and is not running; marked as Check log.")

    def recheck_adopted_services(self):
        """Verify adopted (externally started) PIDs are still alive; drop dead ones."""
        def worker():
            for name, spec in PROCESS_SPECS.items():
                with self.process_lock:
                    if name not in self.adopted:
                        continue
                    pids = list(self.adopted.get(name, ()))
                try:
                    alive = set(pids_matching_commandline(spec["match"]))
                except Exception:
                    alive = set()
                try:
                    port_up = any(http_responding(url) for url in spec["urls"])
                except Exception:
                    port_up = False
                remaining = [pid for pid in pids if pid in alive]
                if remaining == pids and (pids or port_up):
                    continue
                with self.process_lock:
                    if remaining or port_up:
                        self.adopted[name] = remaining
                    else:
                        self.adopted.pop(name, None)
                if not remaining and not port_up and self.status.get(name) == "running":
                    self.emit_status(name, "stopped")
                    self.emit_log(f"{spec['label']} (detected at startup) is no longer running.")
        threading.Thread(target=worker, daemon=True).start()

    def toggle_extra_panel(self):
        self.panel_expanded = not self.panel_expanded
        self.log_menu_open = False
        self.theme_menu_open = False
        target = self.current_window_width()
        start = self._forced_width or (WINDOW_WIDTH if self.panel_expanded else WINDOW_WIDTH + PANEL_WIDTH)
        self.animate_panel(start, target)

    def animate_panel(self, start, target):
        """Slide the Extra panel out/in by animating the window width."""
        if self._panel_anim_id is not None:
            try:
                self.root.after_cancel(self._panel_anim_id)
            except Exception:
                pass
            self._panel_anim_id = None
        steps = 8

        def make_step(i):
            def step():
                self._panel_anim_id = None
                width = round(start + (target - start) * (i / steps))
                self._forced_width = width
                self.set_window_width(width)
                self.draw_ui()
                self._place_and_refresh_popup()
                if i < steps:
                    self._panel_anim_id = self.safe_after(18, make_step(i + 1))
                else:
                    self._forced_width = None
                    if self.panel_expanded and self.extra_tab == "logs":
                        self.read_live_log(reset=True)
            return step

        self._panel_anim_id = self.safe_after(18, make_step(1))

    def on_log_selection(self, selection):
        if selection not in LOG_SOURCES:
            return
        self.selected_log = selection
        self.log_menu_open = False
        self.draw_ui()
        self.read_live_log(reset=True)

    def clear_live_log(self):
        if self.live_log_text is None:
            return
        self.live_log_text.configure(state="normal")
        self.live_log_text.delete("1.0", "end")
        self.live_log_text.configure(state="disabled")
        self._hl_line = 1

    def append_live_log(self, text):
        if self.live_log_text is None or not text:
            return
        self.live_log_text.configure(state="normal")
        self.live_log_text.insert("end", text)
        self.highlight_errors()
        if len(self.live_log_text.get("1.0", "end-1c")) > 200000:
            self.live_log_text.delete("1.0", "1000.0")
            self._hl_line = max(1, getattr(self, "_hl_line", 1) - 1000)
        self.live_log_text.see("end")
        self.live_log_text.configure(state="disabled")

    def highlight_errors(self, full=False):
        """Tag Log Viewer lines that look like errors. Incremental (only new
        lines are scanned); full=True rescans everything, e.g. after the tail
        is reloaded."""
        widget = self.live_log_text
        if widget is None:
            return
        try:
            widget.configure(state="normal")
            if full:
                widget.tag_remove("err", "1.0", "end")
                self._hl_line = 1
            end_line = int(str(widget.index("end-1c")).split(".")[0])
            line = max(1, getattr(self, "_hl_line", 1))
            while line <= end_line:
                if ERROR_LINE_RE.search(widget.get(f"{line}.0", f"{line}.end")):
                    widget.tag_add("err", f"{line}.0", f"{line}.end")
                line += 1
            self._hl_line = end_line + 1
            widget.configure(state="disabled")
        except Exception:
            pass

    def toggle_log_pause(self):
        """Freeze/resume the live tail in the Log Viewer."""
        self.log_paused = not self.log_paused
        if self.pause_button is not None:
            self.pause_button.update(text="▶" if self.log_paused else "⏸")
        if self.live_tail_item is not None:
            colors = self.theme()
            self.canvas.itemconfigure(
                self.live_tail_item,
                text="PAUSED" if self.log_paused else "LIVE TAIL",
                fill=colors["starting"] if self.log_paused else colors["running"],
            )
        if not self.log_paused:
            self.read_live_log(reset=True)
        self.emit_log("Live tail paused." if self.log_paused else "Live tail resumed.")

    def read_live_log(self, reset=False):
        if not self.panel_expanded or self.extra_tab != "logs" or self.live_log_text is None:
            return
        if self.log_paused and not reset:
            return
        path = LOG_DIR / LOG_SOURCES[self.selected_log]
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        if reset:
            self.log_offsets[path] = max(0, size - 65536)
            self.clear_live_log()
            self.append_live_log(f"--- Tailing {path.name} ---\n")
            if size == 0:
                self.append_live_log("Waiting for log file...\n")
        if size == 0:
            if not reset:
                self.log_offsets[path] = 0
            return
        offset = self.log_offsets.get(path, 0)
        if size < offset:
            offset = 0
            self.log_offsets[path] = 0
            self.append_live_log("\n--- Log truncated; restarting tail ---\n")
        try:
            with path.open("rb") as handle:
                handle.seek(offset)
                data = handle.read(65536)
                self.log_offsets[path] = handle.tell()
        except OSError:
            return
        if data:
            self.append_live_log(data.decode("utf-8", errors="replace"))

    def poll_live_log(self):
        self.read_live_log()
        self.safe_after(500, self.poll_live_log)

    def export_activity_log(self):
        """Write the Launcher Activity log to Active_logs/launcher-activity.log
        so it is moved into Backup_logs on exit like the other session logs."""
        try:
            content = ""
            if self.log_text is not None:
                content = self.log_text.get("1.0", "end-1c")
            text = "".join(self._log_buffer) + content
            if not text.strip():
                return
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with (LOG_DIR / "launcher-activity.log").open("w", encoding="utf-8") as handle:
                handle.write(f"# Launcher Activity, session ended {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                handle.write(text if text.endswith("\n") else text + "\n")
        except Exception:
            pass

    def restart_launcher(self):
        """Start a fresh launcher process, then close this window without
        touching the running services."""
        try:
            subprocess.Popen(
                [sys.executable, os.path.abspath(__file__)],
                creationflags=creation_flags(), close_fds=True,
            )
            self.emit_log("Restarting the launcher…")
        except Exception as exc:
            self.emit_log(f"Restart failed: {exc}")
            return
        self.on_close(restart=True)

    def open_logs_folder(self):
        """Open the Logs folder (Active_logs + Backup_logs) in the explorer."""
        try:
            LOGS_ROOT.mkdir(parents=True, exist_ok=True)
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            BACKUP_LOG_DIR.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(LOGS_ROOT))
            self.emit_log("Opened the Logs folder.")
        except Exception as exc:
            self.emit_log(f"Could not open the Logs folder: {exc}")

    def _tray_restore(self):
        """Left-click on the tray icon: bring the window back."""
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
        except Exception:
            pass

    def _on_unmap(self, _event):
        # minimizing hides the window to the system tray instead of the taskbar
        if os.name != "nt" or self.tray is None or self._closed or self.starting:
            return
        try:
            if str(self.root.state()) == "iconic":
                self.root.withdraw()
        except Exception:
            pass

    def on_close(self, restart=False):
        self._closed = True
        if self.tray is not None:
            try:
                self.tray.remove()
            except Exception:
                pass
            self.tray = None
        self.destroy_popup()
        for _id in self._after_ids:
            try:
                self.root.after_cancel(_id)
            except Exception:
                pass
        self._closed = True
        running = self.running_names()
        if running and not restart:
            should_stop = messagebox.askyesno(
                f"Exit {APP_LABEL}",
                "Stop all apps started by this launcher before exiting?\n\n"
                "Yes: stop apps and exit\nNo: keep the launcher open",
                icon="warning",
                parent=self.root,
            )
            if not should_stop:
                return
            self.llm_cancel.set()
            if running:
                self.stop_all_sync()
            if self.running_names():
                messagebox.showerror(
                    f"Exit {APP_LABEL}",
                    "Some apps could not be stopped. Check the activity log and stop them manually.",
                    parent=self.root,
                )
                return
        # Session end: export the Launcher Activity log so it is archived
        # too, close the crash log handle (so it can be moved), then move
        # Active_logs into Backup_logs with incremental names (crash_0001.log …).
        self.export_activity_log()
        _close_crash_log()
        archive_active_logs()
        self.root.destroy()


if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        # ctypes.wintypes has no GUID on every Python build, so define it at
        # module level (nested class bodies cannot see enclosing class names)
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class TrayIcon:
        """Minimal system-tray icon (Windows only): a hidden message-only
        window plus Shell_NotifyIconW. Left-click runs on_click (restore)."""

        WM_TRAY = 0x8000 + 20
        WM_LBUTTONUP = 0x0202
        NIM_ADD = 0
        NIM_DELETE = 2

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("hWnd", wintypes.HWND),
                ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD),
                ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256),
                ("uTimeoutOrVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64),
                ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", GUID),
                ("hBalloonIcon", wintypes.HICON),
            ]

        def __init__(self, tooltip, icon_path, on_click):
            self._user32 = ctypes.windll.user32
            self._shell32 = ctypes.windll.shell32
            self._on_click = on_click
            self._hwnd = None
            self._wndproc = ctypes.WINFUNCTYPE(
                wintypes.LRESULT, wintypes.HWND, wintypes.UINT,
                wintypes.WPARAM, wintypes.LPARAM,
            )(self._proc)
            wc = wintypes.WNDCLASSEX()
            wc.cbSize = ctypes.sizeof(wintypes.WNDCLASSEX)
            wc.lpfnWndProc = self._wndproc
            wc.hInstance = wintypes.HINSTANCE()
            wc.lpszClassName = "LauncherTrayWnd"
            self._user32.RegisterClassExW(ctypes.byref(wc))
            self._hwnd = self._user32.CreateWindowExW(
                0, "LauncherTrayWnd", "tray", 0,
                0, 0, 0, 0, 0, 0, wc.hInstance, None,
            )
            self._hicon = None
            if icon_path:
                self._hicon = self._user32.LoadImageW(
                    None, str(icon_path), 1, 0, 0, 0x00000010 | 0x00002000,
                )
            self._add()

        def _notify_data(self):
            nid = self.NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(self.NOTIFYICONDATAW)
            nid.hWnd = self._hwnd
            nid.uID = 1
            nid.uFlags = 0x01 | 0x02 | 0x04  # NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = self.WM_TRAY
            nid.hIcon = self._hicon
            nid.szTip = (tooltip or "Launcher")[:127]
            return nid

        def _add(self):
            nid = self._notify_data()
            self._shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid))

        def remove(self):
            try:
                nid = self._notify_data()
                self._shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
            except Exception:
                pass
            if self._hwnd:
                try:
                    self._user32.DestroyWindow(self._hwnd)
                except Exception:
                    pass
                self._hwnd = None

        def _proc(self, hwnd, msg, wparam, lparam):
            if msg == self.WM_TRAY and lparam == self.WM_LBUTTONUP:
                try:
                    self._on_click()
                except Exception:
                    pass
                return 0
            return self._user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def main():
    if tk is None or messagebox is None:
        message = "Tkinter is required. Reinstall Python from python.org with the 'tcl/tk and IDLE' option enabled."
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, APP_LABEL, 0x10)
        raise SystemExit(message)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    app = LauncherApp(root)
    try:
        root.mainloop()
    except Exception:
        _crash_logger(*sys.exc_info())
        raise


if __name__ == "__main__":
    main()
    