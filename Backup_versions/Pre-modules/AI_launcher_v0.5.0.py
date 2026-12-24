import math
import os
import queue
import subprocess
import threading
import time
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
LLAMA_BAT = ROOT_DIR / "llama Server.bat"
OPENWEBUI_BAT = ROOT_DIR / "OpenWebUI" / "start-openwebui.bat"
COMFY_BAT = ROOT_DIR / "ComfyUI" / "ComfyUI_windows_portable" / "run_nvidia_gpu.bat"
LOG_DIR = ROOT_DIR / "launcher_logs"

LLAMA_URLS = (
    "http://127.0.0.1:1235/health",
    "http://127.0.0.1:1235/v1/models",
)
OPENWEBUI_URL = "http://127.0.0.1:8080/"
OPENWEBUI_BROWSER_URL = "http://localhost:8080"
LLAMA_TIMEOUT_SECONDS = 600
OPENWEBUI_TIMEOUT_SECONDS = 180
HTTP_POLL_SECONDS = 2
WINDOW_WIDTH = 660
PANEL_WIDTH = 560
WINDOW_HEIGHT = 740
WINDOW_ALPHA = 0.96
STOP_COOLDOWN_SECONDS = 2.0
BUTTON_RADIUS = 6

PROCESS_SPECS = {
    "llama": {
        "label": "llama server",
        "bat": LLAMA_BAT,
        "cwd": ROOT_DIR,
        "log": "llama-server.log",
        "match": ("llama server.bat", "llama-server", "llama_server", "llama.exe"),
    },
    "openwebui": {
        "label": "OpenWebUI",
        "bat": OPENWEBUI_BAT,
        "cwd": OPENWEBUI_BAT.parent,
        "log": "openwebui.log",
        "match": ("open-webui", "OpenWebUI", "start-openwebui.bat"),
    },
    "comfy": {
        "label": "ComfyUI",
        "bat": COMFY_BAT,
        "cwd": COMFY_BAT.parent,
        "log": "comfyui.log",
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
        "launch": "#2C4A7D",
        "launch_hover": "#3A5D99",
        "gold": "#8F7226",
        "gold_hover": "#AC8B31",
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
    "light": {
        "bg": "#EEF2F7",
        "panel": "#FFFFFF",
        "log": "#F7F9FC",
        "glow": "#B9D2F5",
        "fg": "#1B2430",
        "muted": "#687588",
        "accent": "#356FE0",
        "launch": "#3D66A8",
        "launch_hover": "#4C79C2",
        "gold": "#C9A227",
        "gold_hover": "#D9B43A",
        "gold_fg": "#221A04",
        "button": "#E4EAF1",
        "button_hover": "#D3DDE9",
        "border": "#D5DDE7",
        "running": "#128356",
        "starting": "#996500",
        "error": "#C43D3D",
        "danger": "#C05555",
        "danger_hover": "#AC4343",
        "white": "#FFFFFF",
        "input_bg": "#FFFFFF",
    },
}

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
        script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and "
            f"($_.CommandLine -like '*{escaped}*') }} | ForEach-Object {{ $_.ProcessId }}"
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
        self.canvas.tag_bind(self.tag, "<Enter>", lambda _: self.set_hover(True))
        self.canvas.tag_bind(self.tag, "<Leave>", lambda _: self.set_hover(False))
        self.canvas.tag_bind(self.tag, "<Button-1>", lambda _: self.set_pressed(True))
        self.canvas.tag_bind(self.tag, "<ButtonRelease-1>", lambda _: self.release())
        self.draw()

    def set_hover(self, value):
        if not self.enabled:
            return
        self.hover = value
        if not value:
            self.pressed = False
        self.draw()

    def set_pressed(self, value):
        if not self.enabled:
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
            self.command()

    def update(self, text=None, role=None, enabled=None):
        if text is not None:
            self.text = text
        if role is not None:
            self.role = role
        if enabled is not None:
            self.enabled = enabled
        self.draw()

    def unbind(self):
        for sequence in ("<Enter>", "<Leave>", "<Button-1>", "<ButtonRelease-1>"):
            self.canvas.tag_unbind(self.tag, sequence)

    def draw(self):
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
        self.canvas.coords(
            self.shape,
            rounded_points(self.x, self.y, self.width, self.height, self.radius),
        )
        self.canvas.coords(self.text_item, self.x + self.width / 2, self.y + self.height / 2)
        self.canvas.tag_raise(self.tag)


class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Workflow")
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
        self.panel_expanded = False
        self.extra_tab = "logs"
        self.selected_log = "llama server"
        self.log_offsets = {}
        self.log_menu = None
        self.log_menu_var = None
        self.cooldown_until = 0.0
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.canvas = tk.Canvas(
            root,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.draw_ui()
        try:
            self.root.wm_attributes("-alpha", WINDOW_ALPHA)
        except Exception:
            pass
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(100, self.process_events)
        self.root.after(500, self.monitor_processes)
        self.root.after(500, self.poll_live_log)
        self.emit_log("Ready. Your existing batch files will be used unchanged.")

    def theme(self):
        return THEMES["dark" if self.dark else "light"]

    def add_button(self, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS):
        button = CanvasButton(
            self, x, y, width, height, text, command, role=role, font=font, radius=radius,
        )
        self.buttons.append(button)
        return button

    def current_window_width(self):
        return WINDOW_WIDTH + PANEL_WIDTH if self.panel_expanded else WINDOW_WIDTH

    def set_window_width(self, width):
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        self.root.geometry(f"{width}x{WINDOW_HEIGHT}{x:+d}{y:+d}")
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
        window_width = self.current_window_width()
        self.root.configure(bg=colors["bg"])
        self.canvas.configure(bg=colors["bg"], width=window_width)
        self.canvas.create_rectangle(
            0, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="",
        )
        self.draw_ambient(colors)

        self.canvas.create_text(
            28, 28, text="AI Workflow", anchor="nw",
            font=("Segoe UI", 25, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            30, 66, text="LOCAL CONTROL CENTER", anchor="nw",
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
            self.canvas, 28, 276, 604, 180, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.llm_button = self.add_button(
            44, 300, 184, 44, "Launch LLM Stack", self.toggle_llm, "launch",
            ("Segoe UI", 10, "bold"),
        )
        self.comfy_button = self.add_button(
            238, 300, 184, 44, "Launch ComfyUI", self.toggle_comfy, "launch",
            ("Segoe UI", 10, "bold"),
        )
        self.all_button = self.add_button(
            432, 300, 184, 44, "Launch Everything", self.toggle_all, "gold",
            ("Segoe UI", 10, "bold"),
        )
        self.canvas.create_text(
            48, 366, text="LLM stack = llama server + OpenWebUI", anchor="nw",
            font=("Segoe UI", 8), fill=colors["muted"],
        )
        self.refresh_launch_buttons()

        draw_rounded(
            self.canvas, 28, 476, 604, 212, 14,
            fill=colors["panel"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            48, 492, text="LAUNCHER ACTIVITY", anchor="nw",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        self.canvas.create_text(
            610, 498, text="LIVE", anchor="e",
            font=("Segoe UI", 8, "bold"), fill=colors["running"],
        )
        draw_rounded(
            self.canvas, 44, 512, 572, 156, 10,
            fill=colors["log"], outline=colors["border"], width=1,
        )
        self.log_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=colors["log"], fg=colors["fg"], insertbackground=colors["fg"],
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self.canvas.create_window(
            52, 520, anchor="nw", width=556, height=140, window=self.log_text,
        )
        if content:
            self.log_text.configure(state="normal")
            self.log_text.insert("1.0", content)
            self.log_text.configure(state="disabled")

        self.canvas.create_text(
            28, 708, text="Managed processes only", anchor="nw",
            font=("Segoe UI", 8), fill=colors["muted"],
        )
        self.canvas.create_text(
            632, 708, text="v3.0  •  LOCAL", anchor="ne",
            font=("Segoe UI", 8, "bold"), fill=colors["muted"],
        )

        if self.panel_expanded:
            self.draw_extra_panel(colors, live_content)

        self.extra_button = self.add_button(
            522, 30, 110, 34,
            "Close" if self.panel_expanded else "Extra",
            self.toggle_extra_panel,
            "launch" if self.panel_expanded else "ghost",
            ("Segoe UI", 9, "bold"),
        )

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
            panel_x + 24, 28, text="Extra", anchor="nw",
            font=("Segoe UI", 20, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + 24, 60, text="Logs, input and fail-safes", anchor="nw",
            font=("Segoe UI", 9), fill=colors["muted"],
        )

        # Tab bar
        self.tab_buttons["logs"] = self.add_button(
            panel_x + 24, 84, 130, 34, "Log Viewer",
            lambda: self.set_extra_tab("logs"),
            "launch" if self.extra_tab == "logs" else "ghost",
            ("Segoe UI", 9, "bold"),
        )
        self.tab_buttons["settings"] = self.add_button(
            panel_x + 162, 84, 130, 34, "Settings",
            lambda: self.set_extra_tab("settings"),
            "launch" if self.extra_tab == "settings" else "ghost",
            ("Segoe UI", 9, "bold"),
        )

        if self.extra_tab == "logs":
            self.draw_log_tab(colors, terminal_bg, terminal_fg, live_content, panel_x)
        else:
            self.draw_settings_tab(colors, panel_x)

    def draw_log_tab(self, colors, terminal_bg, terminal_fg, live_content, panel_x):
        self.log_dropdown_button = self.add_button(
            panel_x + 24, 132, 508, 36,
            f"{self.selected_log}  ▾",
            self.show_log_menu,
            "secondary",
            ("Segoe UI", 10, "bold"),
        )
        draw_rounded(
            self.canvas, panel_x + 24, 180, 508, 452, 12,
            fill=terminal_bg, outline=colors["border"], width=1,
        )
        self.live_log_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=terminal_bg, fg=terminal_fg, insertbackground=terminal_fg,
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self.canvas.create_window(
            panel_x + 38, 194, anchor="nw", width=480, height=424,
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
        self.canvas.create_window(
            panel_x + 24, 644, anchor="nw", width=392, height=34,
            window=self.log_input,
        )
        self.send_button = self.add_button(
            panel_x + 424, 644, 108, 34, "Send",
            self.handle_log_command, "launch", ("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            panel_x + 24, 692, anchor="nw",
            text="commands: status · start/stop <llama|openwebui|comfy|all> · killall · clear · theme",
            font=("Segoe UI", 8), fill=colors["muted"],
        )
        self.canvas.create_text(
            panel_x + 532, 692, anchor="ne",
            text="LIVE TAIL", font=("Segoe UI", 8, "bold"), fill=colors["running"],
        )

    def draw_settings_tab(self, colors, panel_x):
        self.add_button(
            panel_x + 24, 140, 250, 40,
            "Light mode" if self.dark else "Dark mode",
            self.toggle_theme, "ghost", ("Segoe UI", 10, "bold"),
        )
        self.add_button(
            panel_x + 24, 196, 508, 44,
            "Kill all services", self.kill_all_services, "danger",
            ("Segoe UI", 10, "bold"),
        )
        self.canvas.create_text(
            panel_x + 24, 258, anchor="nw",
            text=("Fail-safe: scans running processes by command line for llama server,\n"
                  "OpenWebUI and ComfyUI, and force-kills them even if this launcher\n"
                  "did not start them. Use when a service is stuck."),
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        self.canvas.create_text(
            panel_x + 24, 330, anchor="nw",
            text="THEME", font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        draw_rounded(
            self.canvas, panel_x + 24, 344, 508, 60, 10,
            fill=colors["log"], outline=colors["border"], width=1,
        )
        self.canvas.create_text(
            panel_x + 40, 374, anchor="w",
            text=("Dark semi-transparent theme" if self.dark else "Light theme"),
            font=("Segoe UI", 10), fill=colors["fg"],
        )

    def set_extra_tab(self, tab):
        if tab == self.extra_tab:
            return
        self.extra_tab = tab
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
        if self.is_busy():
            self.emit_log("Busy right now; try again in a moment.")
            return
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
        for name in PROCESS_SPECS:
            if self.status.get(name) in ("running", "starting", "stopping"):
                self.emit_status(name, "stopped")
        self.emit_log(f"Fail-safe done. {total} process(es) killed in total.")
        self.start_cooldown()

    def show_log_menu(self):
        if self.log_menu is not None:
            try:
                self.log_menu.destroy()
            except Exception:
                pass
        colors = self.theme()
        menu = tk.Menu(
            self.canvas,
            tearoff=0,
            bd=1,
            relief="solid",
            bg=colors["panel"],
            fg=colors["fg"],
            activebackground=colors["launch"],
            activeforeground=colors["white"],
            selectcolor=colors["accent"],
            font=("Segoe UI", 10),
            width=56,
        )
        self.log_menu = menu
        self.log_menu_var = tk.StringVar(value=self.selected_log)
        for source in LOG_SOURCES:
            menu.add_radiobutton(
                label=f"  {source}",
                variable=self.log_menu_var,
                value=source,
                command=lambda source=source: self.on_log_selection(source),
            )
            index = menu.index("end")
            menu.entryconfig(
                index,
                background=colors["panel"],
                foreground=colors["fg"],
                activebackground=colors["launch_hover"],
                activeforeground=colors["white"],
                selectcolor=colors["accent"],
            )
        menu.post(
            self.root.winfo_rootx() + WINDOW_WIDTH + 24,
            self.root.winfo_rooty() + 132 + 36 + 4,
        )

    def toggle_theme(self):
        self.dark = not self.dark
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
        self.root.after(int(STOP_COOLDOWN_SECONDS * 1000) + 100, self.refresh_launch_buttons)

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
            all_text, all_role = "Stop Everything", "danger"
        else:
            all_text, all_role = "Launch Everything", "gold"
        self.all_button.update(text=all_text, role=all_role, enabled=not busy)

    def toggle_llm(self):
        if self.is_busy():
            return
        if self.llm_active():
            self.stop_llm()
        else:
            self.launch_llm_stack()
        self.refresh_launch_buttons()

    def toggle_comfy(self):
        if self.is_busy():
            return
        if self.is_running("comfy"):
            self.stop_comfy()
        else:
            self.launch_comfy()
        self.refresh_launch_buttons()

    def toggle_all(self):
        if self.is_busy():
            return
        if self.all_apps_running():
            self.stop_all()
        else:
            self.launch_all()
        self.refresh_launch_buttons()

    def set_status(self, name, state):
        self.status[name] = state
        if name in self.status_items:
            dot, text_item = self.status_items[name]
            color = self.theme()[STATUS_COLOR[state]]
            self.canvas.itemconfigure(dot, fill=color)
            self.canvas.itemconfigure(text_item, text=STATUS_TEXT[state], fill=color)
        self.refresh_launch_buttons()

    def emit_status(self, name, state):
        self.events.put(("status", name, state))

    def emit_log(self, message):
        self.events.put(("log", message))

    def write_log(self, message):
        if self.log_text is None:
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
        self.root.after(100, self.process_events)

    def is_running(self, name):
        with self.process_lock:
            process = self.processes.get(name)
            return process is not None and process.poll() is None

    def running_names(self):
        with self.process_lock:
            return [
                name
                for name, process in self.processes.items()
                if process.poll() is None
            ]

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
        self.set_status("comfy", "starting")
        process = self.start_process("comfy")
        if process is None:
            self.set_status("comfy", "error")
            return
        self.set_status("comfy", "running")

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
                "OpenWebUI was not started. Check launcher_logs/llama-server.log."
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
        elif result == "exited":
            self.emit_status("openwebui", "error")
            self.emit_log("OpenWebUI exited during startup. Check launcher_logs/openwebui.log.")
        elif result == "timeout":
            self.emit_status("openwebui", "running")
            self.emit_log(
                "OpenWebUI is running, but its web interface did not respond within "
                f"{OPENWEBUI_TIMEOUT_SECONDS // 60} minutes. Check launcher_logs/openwebui.log."
            )

    def launch_all(self):
        self.launch_comfy()
        self.launch_llm_stack()

    def stop_llm(self):
        self.llm_cancel.set()
        names = ("openwebui", "llama")
        for name in names:
            if self.is_running(name):
                self.set_status(name, "stopping")
        results = {}
        with self.process_lock:
            for name in names:
                results[name] = self.stop_process(name)
        for name in names:
            self.set_status(name, "stopped" if results[name] else "error")
        self.start_cooldown()

    def stop_comfy(self):
        if self.is_running("comfy"):
            self.set_status("comfy", "stopping")
        stopped = self.stop_process("comfy")
        self.set_status("comfy", "stopped" if stopped else "error")
        self.start_cooldown()

    def stop_all(self):
        self.llm_cancel.set()
        for name in PROCESS_SPECS:
            if self.is_running(name):
                self.set_status(name, "stopping")
        results = {}
        with self.process_lock:
            for name in PROCESS_SPECS:
                results[name] = self.stop_process(name)
        for name in PROCESS_SPECS:
            self.set_status(name, "stopped" if results[name] else "error")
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
                f"See launcher_logs/{PROCESS_SPECS[name]['log']}."
            )
        self.refresh_launch_buttons()
        self.root.after(500, self.monitor_processes)

    def toggle_extra_panel(self):
        self.panel_expanded = not self.panel_expanded
        self.set_window_width(self.current_window_width())
        self.draw_ui()
        if self.panel_expanded and self.extra_tab == "logs":
            self.read_live_log(reset=True)

    def on_log_selection(self, selection):
        if selection not in LOG_SOURCES:
            return
        self.selected_log = selection
        if self.log_dropdown_button is not None:
            self.log_dropdown_button.update(text=f"{selection}  ▾")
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
        self.root.after(500, self.poll_live_log)

    def on_close(self):
        running = self.running_names()
        if running:
            should_stop = messagebox.askyesno(
                "Exit AI Launcher",
                "Stop all apps started by this launcher before exiting?\n\n"
                "Yes: stop apps and exit\nNo: keep the launcher open",
                icon="warning",
                parent=self.root,
            )
            if not should_stop:
                return
            self.llm_cancel.set()
            if running:
                self.stop_all()
            if self.running_names():
                messagebox.showerror(
                    "Exit AI Launcher",
                    "Some apps could not be stopped. Check the activity log and stop them manually.",
                    parent=self.root,
                )
                return
        self.root.destroy()


def main():
    if tk is None or messagebox is None:
        message = "Tkinter is required. Reinstall Python from python.org with the 'tcl/tk and IDLE' option enabled."
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, "AI Workflow Launcher", 0x10)
        raise SystemExit(message)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    LauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
