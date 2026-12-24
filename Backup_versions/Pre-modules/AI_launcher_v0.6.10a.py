import math
import os
import queue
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
# The launcher itself lives in its own program folder; its logs live beside it:
#   <app folder>\Active_logs   current session logs
#   <app folder>\Backup_logs   archived logs from previous sessions (crash_0001.log …)
#   <app folder>\Icons         reserved for icon files
APP_DIR = Path(__file__).resolve().parent
LLAMA_BAT = ROOT_DIR / "llama Server.bat"
OPENWEBUI_BAT = ROOT_DIR / "OpenWebUI" / "start-openwebui.bat"
COMFY_BAT = ROOT_DIR / "ComfyUI" / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat"
LOG_DIR = APP_DIR / "Active_logs"
BACKUP_LOG_DIR = APP_DIR / "Backup_logs"
ICONS_DIR = APP_DIR / "Icons"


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
WINDOW_ALPHA = 0.985
STOP_COOLDOWN_SECONDS = 2.0
# Stop actions wait this long after the popup appears before taskkill runs,
# so the "Stopping..." feedback is always visible even for near-instant stops.
STOP_POPUP_DELAY_SECONDS = 1.0
# Progress popup: a real separate popup window (Toplevel) placed at the
# bottom-right corner of the main window with a margin; it is animated with a
# slide up/down on top of the grow/shrink.
POPUP_W = 360
POPUP_H = 96
POPUP_MARGIN = 16
POPUP_SLIDE = 48
BUTTON_RADIUS = 6
# Single source of truth for the app name and version: edit WINDOW_TITLE only.
# The canvas header and the footer version are derived from this one string;
# the window title bar uses WINDOW_BAR_TITLE (program name + version only).
WINDOW_TITLE = "Server Control Center, Local AI Edition v6.10a"
VERSION = WINDOW_TITLE.rsplit(" ", 1)[-1]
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
    "dark": {
        "bg": "#0D1117",
        "panel": "#161C25",
        "log": "#10151D",
        "glow": "#244A78",
        "fg": "#F3F6FA",
        "muted": "#93A1B3",
        "accent": "#5B8CFF",
        "launch": "#1E3050",
        "launch_hover": "#2A4470",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#1E2631",
        "button_hover": "#2A3442",
        "border": "#2B3542",
        "running": "#42D39A",
        "starting": "#F2C14E",
        "error": "#FF7070",
        "danger": "#7E2F2F",
        "danger_hover": "#9A3B3B",
        "white": "#FFFFFF",
        "input_bg": "#0B0F15",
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
}

STATUS_TEXT = {
    "stopped": "Stopped",
    "starting": "Starting…",
    "running": "Running",
    "stopping": "Stopping…",
    "error": "Check log",
}

# Shown in the Extra panel's "Change log" tab, newest first.
CHANGELOG = [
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
    if process.poll() is not None:
        return
    if os.name == "nt":
        result = subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
            check=False,
        )
        if result.returncode != 0 and process.poll() is None:
            raise RuntimeError(f"taskkill exited with code {result.returncode}")
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("The process tree did not stop within 5 seconds") from exc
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


class CanvasButton:
    def __init__(self, app, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS):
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
        # No tag_bind: bindings on canvas items go stale after canvas.delete("all"),
        # and itemconfigure on a dead item id is a native access violation (crash.log).
        # Hover/click are handled by canvas-level hit-testing in LauncherApp instead.
        self.draw()

    def contains(self, x, y):
        return self.x <= x <= self.x + self.width and self.y <= y <= self.y + self.height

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

    def update(self, text=None, role=None, enabled=None):
        if text is not None:
            self.text = text
        if role is not None:
            self.role = role
        if enabled is not None:
            self.enabled = enabled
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
        outline = colors["border"]
        if self.hover or self.pressed:
            fill = hover
        if not self.enabled:
            fill = colors["button"]
            foreground = colors["muted"]
            outline = colors["border"]
        self.canvas.itemconfigure(
            self.shape,
            fill=fill,
            outline=outline,
            width=1 if self.role in ("secondary", "ghost") else 0,
        )
        self.canvas.itemconfigure(
            self.text_item,
            text=self.text,
            fill=foreground,
            font=self.font,
            justify="center",
        )
        # no coords()/tag_raise() here: moving/raising the item under the pointer
        # re-fires enter/leave and caused an infinite repaint storm

class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title(WINDOW_BAR_TITLE)
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.resizable(False, False)
        self.dark = True
        self.processes = {}
        self.log_handles = {}
        self.process_lock = threading.RLock()
        self.events = queue.Queue()
        self.llm_cancel = threading.Event()
        self.llm_thread = None
        self.status = {name: "stopped" for name in PROCESS_SPECS}
        self.status_items = {}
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
        self.adopted = {}
        self._monitor_cycles = 0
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
        self._popup_scale = 0.0
        self._popup_slide = POPUP_SLIDE
        self._popup_hiding = False
        self._popup_anim_id = None
        self._popup_win = None
        self._popup_canvas = None
        self._panel_anim_id = None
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
        self.root.bind("<Configure>", self.on_root_configure)
        self.draw_ui()
        try:
            self.ensure_popup()
        except Exception:
            pass
        self.animate_popup(1.0)
        self.apply_window_alpha()
        self.safe_after(300, self.refresh_popup)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.safe_after(100, self.process_events)
        self.safe_after(500, self.monitor_processes)
        self.safe_after(500, self.poll_live_log)
        self.emit_log("Ready. Your existing batch files will be used unchanged.")
        threading.Thread(target=self.adopt_running_services, daemon=True).start()

    def apply_window_alpha(self):
        # Light mode gets a real semi-transparent blue look; dark stays nearly opaque.
        alpha = WINDOW_ALPHA if self.dark else 0.90
        try:
            self.root.wm_attributes("-alpha", alpha)
        except Exception:
            pass
        if self._popup_win is not None:
            try:
                self._popup_win.attributes("-alpha", alpha)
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

        threads = []
        for name, spec in PROCESS_SPECS.items():
            if self.is_running(name):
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

    def theme(self):
        return THEMES["dark" if self.dark else "light"]

    def button_at(self, x, y):
        for button in reversed(self.buttons):
            if button.contains(x, y):
                return button
        return None

    def on_canvas_motion(self, event):
        hovered = self.button_at(event.x, event.y)
        for button in self.buttons:
            button.set_hover(button is hovered)

    def on_canvas_press(self, event):
        if (self.log_menu_open and self._menu_rect is not None
                and not (self._menu_rect[0] <= event.x <= self._menu_rect[2]
                         and self._menu_rect[1] <= event.y <= self._menu_rect[3])):
            dropdown = self.log_dropdown_button
            if dropdown is None or not dropdown.contains(event.x, event.y):
                self.log_menu_open = False
                self.draw_ui()
        self._pressed_button = self.button_at(event.x, event.y)
        if self._pressed_button is not None:
            self._pressed_button.set_pressed(True)

    def on_canvas_release(self, event):
        button = self._pressed_button
        self._pressed_button = None
        if button is None:
            return
        was_pressed = button.pressed
        button.set_pressed(False)
        if was_pressed and button.contains(event.x, event.y):
            try:
                button.command()
            except Exception:
                self.emit_log("Button action failed; see crash.log.")

    def safe_after(self, ms, fn):
        if self._closed:
            return
        try:
            after_id = self.root.after(ms, fn)
            self._after_ids.append(after_id)
        except Exception:
            pass

    # ----- Progress popup (a real popup window, bottom-right of the window) -----

    def popup_base_position(self):
        """Screen position of the popup's bottom-right resting spot: the
        bottom-right corner of the main window (which widens when the Extra
        panel is expanded) minus a margin."""
        try:
            root_x = self.root.winfo_rootx()
            root_y = self.root.winfo_rooty()
            width = self.root.winfo_width()
            height = self.root.winfo_height()
        except Exception:
            root_x, root_y = 0, 0
            width = self.current_window_width()
            height = WINDOW_HEIGHT
        x = root_x + width - POPUP_W - POPUP_MARGIN
        y = root_y + height - POPUP_H - POPUP_MARGIN
        return max(0, x), max(0, y)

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
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except Exception:
            pass
        try:
            win.attributes("-alpha", WINDOW_ALPHA if self.dark else 0.90)
        except Exception:
            pass
        win.protocol("WM_DELETE_WINDOW", lambda: None)
        canvas = tk.Canvas(
            win, width=POPUP_W, height=POPUP_H,
            highlightthickness=0, bd=0,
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
        base_x, base_y = self.popup_base_position()
        x = base_x + (POPUP_W - w)
        y = base_y + (POPUP_H - h) + int(self._popup_slide)
        try:
            win.configure(bg=colors["bg"])
            win.geometry(f"{w}x{h}+{int(x)}+{int(y)}")
            win.deiconify()
        except Exception:
            pass
        canvas.configure(bg=colors["bg"], width=w, height=h)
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

    def on_root_configure(self, _event):
        # Keep the popup at the window's bottom-right corner when the main
        # window moves or resizes (e.g. while the Extra panel slides out).
        if self._closed:
            return
        if self.progress_visible and self._popup_anim_id is None:
            try:
                if self._popup_win is not None and self._popup_win.winfo_exists():
                    self.render_popup()
            except Exception:
                pass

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
        # Startup scan done and the loading popup has fully closed: only now
        # is the main panel revealed (draw_ui flushes the buffered startup logs).
        self.starting = False
        self.draw_ui()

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

    def add_button(self, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS):
        button = CanvasButton(
            self, x, y, width, height, text, command, role=role, font=font, radius=radius,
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

    def draw_ui(self):
        content = ""
        live_content = ""
        # Detach embedded widget windows from the canvas BEFORE destroying the
        # widgets; destroying a widget that is still a canvas window item leaves a
        # dangling item and later causes a native access violation.
        for attr in ("_log_win", "_live_win", "_input_win", "_menu_win", "_changes_win"):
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
        if self.changes_text is not None:
            self.changes_text.destroy()
            self.changes_text = None
        for button in self.buttons:
            button.unbind()
        self.buttons = []
        self.tab_buttons = {}
        self.status_items = {}
        self.llm_button = None
        self.comfy_button = None
        self.all_button = None
        self.extra_button = None
        self.log_dropdown_button = None
        self.send_button = None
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
        self.canvas.create_text(
            28, 28, text=header_name.strip(), anchor="nw",
            font=("Segoe UI", 25, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            30, 66, text=header_edition.strip().upper(), anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )

        draw_rounded(
            self.canvas, 28, 100, 604, 156, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            48, 118, text="SYSTEM STATUS", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        rows = (
            ("llama", "llama server", 154),
            ("openwebui", "OpenWebUI", 192),
            ("comfy", "ComfyUI", 230),
        )
        for name, title, y in rows:
            state = self.status[name]
            color = colors[STATUS_COLOR[state]]
            dot = self.canvas.create_oval(48, y - 5, 58, y + 5, fill=color, outline="")
            self.canvas.create_text(
                70, y, text=title, anchor="w",
                font=("Segoe UI", 11), fill=colors["fg"],
            )
            status_item = self.canvas.create_text(
                610, y, text=STATUS_TEXT[state], anchor="e",
                font=("Segoe UI", 10, "bold"), fill=color,
            )
            self.status_items[name] = (dot, status_item)
            if name != "comfy":
                self.canvas.create_line(48, y + 19, 612, y + 19, fill=colors["border"])

        draw_rounded(
            self.canvas, 28, 276, 604, 90, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            48, 288, text="LAUNCH SERVICES", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        self.llm_button = self.add_button(
            44, 308, 184, 44, "Launch LLM Stack", self.toggle_llm, "launch",
            ("Segoe UI", 10, "bold"),
        )
        self.comfy_button = self.add_button(
            238, 308, 184, 44, "Launch ComfyUI", self.toggle_comfy, "launch",
            ("Segoe UI", 10, "bold"),
        )
        self.all_button = self.add_button(
            432, 308, 184, 44, "Launch both", self.toggle_all, "gold",
            ("Segoe UI", 10, "bold"),
        )
        self.refresh_launch_buttons()

        draw_rounded(
            self.canvas, 28, 380, 604, 308, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            48, 396, text="LAUNCHER ACTIVITY", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        self.canvas.create_text(
            610, 402, text="LIVE", anchor="e",
            font=("Segoe UI", 8, "bold"), fill=colors["running"],
        )
        draw_rounded(
            self.canvas, 44, 416, 572, 256, 10,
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
            52, 424, anchor="nw", width=556, height=240, window=self.log_text,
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

        self.canvas.create_text(
            28, 708, text="Managed processes only", anchor="nw",
            font=("Segoe UI", 8), fill=colors["muted"],
        )
        if not self.panel_expanded:
            # while the Extra panel is open, the version lives in that panel instead
            self.canvas.create_text(
                632, 708, text=f"{VERSION}  •  LOCAL", anchor="ne",
                font=("Segoe UI", 8, "bold"), fill=colors["muted"],
            )

        if self.panel_expanded:
            self.draw_extra_panel(colors, live_content)

        self.extra_button = self.add_button(
            WINDOW_WIDTH - 62, 30, 34, 34,
            "🔧",
            self.toggle_extra_panel,
            "launch" if self.panel_expanded else "ghost",
            ("Segoe UI Emoji", 15),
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

        self.canvas.create_text(
            panel_x + 532, 708, anchor="e",
            text=f"{VERSION}  •  LOCAL", font=("Segoe UI", 8, "bold"), fill=colors["muted"],
        )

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
            panel_x + 38, 212, anchor="nw", width=480, height=406,
            window=self.live_log_text,
        )
        if live_content:
            self.live_log_text.configure(state="normal")
            self.live_log_text.insert("1.0", live_content)
            self.live_log_text.configure(state="disabled")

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
        self._input_win = self.canvas.create_window(
            panel_x + 24, 644, anchor="nw", width=392, height=34,
            window=self.log_input,
        )
        self.send_button = self.add_button(
            panel_x + 424, 644, 108, 34, "Send",
            self.handle_log_command, "launch", ("Segoe UI", 9, "bold"),
        )
        # Bottom-left corner: bottom-right is reserved for the version text
        # that draw_extra_panel draws (they used to overlap each other).
        self.canvas.create_text(
            panel_x + 24, 708, anchor="w",
            text="LIVE TAIL", font=("Segoe UI", 8, "bold"), fill=colors["running"],
        )

        if self.log_menu_open:
            menu_x, menu_y, menu_w = panel_x + 24, 188, 508
            menu_h = 8 + 36 * len(LOG_SOURCES)
            self._menu_rect = (menu_x, menu_y, menu_x + menu_w, menu_y + menu_h)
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
            panel_x + 38, 160, anchor="nw", width=480, height=506, window=text,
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
        # Row 1: theme toggle + explanation (text sits right of the button)
        self.add_button(
            panel_x + 24, 140, 250, 40,
            "Light mode" if self.dark else "Dark mode",
            self.toggle_theme, "ghost", ("Segoe UI", 10, "bold"),
        )
        self.canvas.create_text(
            panel_x + 290, 160, anchor="w",
            text=("Dark semi-transparent theme" if self.dark
                  else "Light semi-transparent blue theme"),
            font=("Segoe UI", 9), fill=colors["muted"],
        )
        # Row 2: fail-safe kill + explanation (same layout as the theme row)
        self.add_button(
            panel_x + 24, 196, 260, 36,
            "Kill all services", self.kill_all_services, "danger",
            ("Segoe UI", 10, "bold"),
        )
        self.canvas.create_text(
            panel_x + 290, 214, anchor="w",
            text="Kill switch: checks and kills all services",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Row 3: exit program
        self.add_button(
            panel_x + 24, 248, 260, 36,
            "Exit program", self.on_close, "secondary",
            ("Segoe UI", 10, "bold"),
        )
        # Commands list: one dotted line per command
        self.canvas.create_text(
            panel_x + 24, 316, anchor="nw",
            text=("Commands (type them in the Log Viewer input bar):\n"
                  "· status\n"
                  "· start llama | openwebui | comfy | all\n"
                  "· stop llama | openwebui | comfy | all\n"
                  "· killall\n"
                  "· clear\n"
                  "· theme"),
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Credits
        self.canvas.create_text(
            panel_x + 24, 452, anchor="nw",
            text="Credits",
            font=("Segoe UI", 9, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + 24, 470, anchor="nw",
            text="· Clanker\n· Clanker Supervisor: Hylke",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )

    def set_extra_tab(self, tab):
        if tab == self.extra_tab:
            return
        self.extra_tab = tab
        self.log_menu_open = False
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
        self.draw_ui()

    def toggle_theme(self):
        self.dark = not self.dark
        self.apply_window_alpha()
        self.draw_ui()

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
        llm_transition = self.transition_state(("llama", "openwebui"))
        comfy_transition = self.transition_state(("comfy",))
        all_transition = self.transition_state(tuple(PROCESS_SPECS))

        if llm_transition in ("stopping", "starting"):
            llm_text, llm_role = ("Stopping…" if llm_transition == "stopping" else "Starting…"), "secondary"
        elif self.llm_active():
            llm_text, llm_role = "Stop LLM Stack", "danger"
        else:
            llm_text, llm_role = "Launch LLM Stack", "launch"
        self.llm_button.update(text=llm_text, role=llm_role, enabled=not busy)

        if comfy_transition in ("stopping", "starting"):
            comfy_text, comfy_role = ("Stopping…" if comfy_transition == "stopping" else "Starting…"), "secondary"
        elif self.is_running("comfy"):
            comfy_text, comfy_role = "Stop ComfyUI", "danger"
        else:
            comfy_text, comfy_role = "Launch ComfyUI", "launch"
        self.comfy_button.update(text=comfy_text, role=comfy_role, enabled=not busy)

        if all_transition in ("stopping", "starting"):
            all_text, all_role = ("Stopping…" if all_transition == "stopping" else "Starting…"), "secondary"
        elif self.all_apps_running():
            all_text, all_role = "Stop both", "danger"
        else:
            all_text, all_role = "Launch both", "gold"
        self.all_button.update(text=all_text, role=all_role, enabled=not busy)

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

    def set_status(self, name, state):
        self.status[name] = state
        self.status_since[name] = time.monotonic()
        if name in self.status_items:
            dot, text_item = self.status_items[name]
            color = self.theme()[STATUS_COLOR[state]]
            self.canvas.itemconfigure(dot, fill=color)
            self.canvas.itemconfigure(text_item, text=STATUS_TEXT[state], fill=color)
        self.update_progress()
        self.refresh_launch_buttons()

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
            elif event[0] == "progress_finish":
                if self._progress_hide_id is not None:
                    try:
                        self.root.after_cancel(self._progress_hide_id)
                    except Exception:
                        pass
                    self._progress_hide_id = None
                self.hide_progress()
            elif event[0] == "adoption_done":
                # Startup scan finished: the loading popup must fully close
                # (shrink away) BEFORE the main panel becomes visible.
                if self.launch_targets:
                    self.starting = False
                    self.draw_ui()
                else:
                    self.hide_progress(on_done=self._reveal_main_panel)
            elif event[0] == "cooldown":
                self.start_cooldown()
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
                    self.processes[name] = process
                    if handle is not None:
                        self.log_handles[name] = handle
                    handle = None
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
            self.emit_log("ComfyUI process is up but did not answer HTTP within 5 minutes; check Active_logs/comfyui.log.")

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

    def request_stop(self, names):
        """Stop services on a worker thread so the UI stays live and the stop
        popup animates while taskkill runs (which can take a while).
        The popup is shown first and the actual stop starts about a second
        later, so the user always sees the 'Stopping...' feedback, even when
        the stop itself would finish almost instantly."""
        if self._stop_thread is not None and self._stop_thread.is_alive():
            return
        names = tuple(names)
        self.start_stop_progress(names)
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
        with self.process_lock:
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

    def stop_all_sync(self):
        """Blocking stop used when exiting the app (no popup needed then)."""
        self.llm_cancel.set()
        for name in PROCESS_SPECS:
            if self.is_running(name):
                self.set_status(name, "stopping")
        with self.process_lock:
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
                f"See Active_logs/{PROCESS_SPECS[name]['log']}."
            )
        self._monitor_cycles += 1
        if self._monitor_cycles % 12 == 0:
            self.recheck_adopted_services()
        self.resolve_stuck_starting()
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

    def append_live_log(self, text):
        if self.live_log_text is None or not text:
            return
        self.live_log_text.configure(state="normal")
        self.live_log_text.insert("end", text)
        if len(self.live_log_text.get("1.0", "end-1c")) > 200000:
            self.live_log_text.delete("1.0", "1000.0")
        self.live_log_text.see("end")
        self.live_log_text.configure(state="disabled")

    def read_live_log(self, reset=False):
        if not self.panel_expanded or self.extra_tab != "logs" or self.live_log_text is None:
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

    def on_close(self):
        self._closed = True
        self.destroy_popup()
        for _id in self._after_ids:
            try:
                self.root.after_cancel(_id)
            except Exception:
                pass
        self._closed = True
        running = self.running_names()
        if running:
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
        # Session end: close the crash log handle (so it can be moved), then move
        # Active_logs into Backup_logs with incremental names (crash_0001.log …).
        _close_crash_log()
        archive_active_logs()
        self.root.destroy()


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
    