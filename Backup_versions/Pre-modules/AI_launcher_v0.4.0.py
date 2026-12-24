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
LOG_PANEL_WIDTH = 560
WINDOW_HEIGHT = 740
WINDOW_ALPHA = 0.98
STOP_COOLDOWN_SECONDS = 2.0

PROCESS_SPECS = {
    "llama": {
        "label": "llama server",
        "bat": LLAMA_BAT,
        "cwd": ROOT_DIR,
        "log": "llama-server.log",
    },
    "openwebui": {
        "label": "OpenWebUI",
        "bat": OPENWEBUI_BAT,
        "cwd": OPENWEBUI_BAT.parent,
        "log": "openwebui.log",
    },
    "comfy": {
        "label": "ComfyUI",
        "bat": COMFY_BAT,
        "cwd": COMFY_BAT.parent,
        "log": "comfyui.log",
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
        "panel": "#171D26",
        "log": "#10151D",
        "glow": "#244A78",
        "fg": "#F3F6FA",
        "muted": "#93A1B3",
        "accent": "#5B8CFF",
        "accent_hover": "#4778E8",
        "button": "#222B38",
        "button_hover": "#303C4D",
        "border": "#2B3542",
        "running": "#42D39A",
        "starting": "#F2C14E",
        "error": "#FF7070",
        "danger": "#D45454",
        "danger_hover": "#B94141",
        "white": "#FFFFFF",
    },
    "light": {
        "bg": "#EEF2F7",
        "panel": "#FFFFFF",
        "log": "#F7F9FC",
        "glow": "#B9D2F5",
        "fg": "#1B2430",
        "muted": "#687588",
        "accent": "#356FE0",
        "accent_hover": "#285FC5",
        "button": "#E4EAF1",
        "button_hover": "#D5DEE8",
        "border": "#D5DDE7",
        "running": "#128356",
        "starting": "#996500",
        "error": "#C43D3D",
        "danger": "#C94A4A",
        "danger_hover": "#AC3838",
        "white": "#FFFFFF",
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
    def __init__(self, app, x, y, width, height, text, command, role="secondary", font=None):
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
        self.hover = False
        self.pressed = False
        self.enabled = True
        self.tag = f"canvas_button_{id(self)}"
        self.shape = self.canvas.create_polygon(
            rounded_points(x, y, width, height, height / 2),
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
        if self.role == "primary":
            fill, hover, foreground, outline = (
                colors["accent"],
                colors["accent_hover"],
                colors["white"],
                colors["accent"],
            )
        elif self.role == "danger":
            fill, hover, foreground, outline = (
                colors["danger"],
                colors["danger_hover"],
                colors["white"],
                colors["danger"],
            )
        elif self.role == "ghost":
            fill, hover, foreground, outline = (
                colors["panel"],
                colors["button_hover"],
                colors["muted"],
                colors["border"],
            )
        else:
            fill, hover, foreground, outline = (
                colors["button"],
                colors["button_hover"],
                colors["fg"],
                colors["border"],
            )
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
            rounded_points(self.x, self.y, self.width, self.height, self.height / 2),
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
        self.llm_button = None
        self.comfy_button = None
        self.all_button = None
        self.log_dropdown_button = None
        self.log_text = None
        self.live_log_text = None
        self.logs_expanded = False
        self.selected_log = "llama server"
        self.log_offsets = {}
        self.log_menu = None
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

    def add_button(self, x, y, width, height, text, command, role="secondary", font=None):
        button = CanvasButton(
            self,
            x,
            y,
            width,
            height,
            text,
            command,
            role=role,
            font=font,
        )
        self.buttons.append(button)
        return button

    def current_window_width(self):
        return WINDOW_WIDTH + LOG_PANEL_WIDTH if self.logs_expanded else WINDOW_WIDTH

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
        if self.log_menu is not None:
            try:
                self.log_menu.destroy()
            except Exception:
                pass
            self.log_menu = None
        for button in self.buttons:
            button.unbind()
        self.buttons = []
        self.status_items = {}
        self.llm_button = None
        self.comfy_button = None
        self.all_button = None
        self.log_dropdown_button = None
        self.canvas.delete("all")
        colors = self.theme()
        window_width = self.current_window_width()
        self.root.configure(bg=colors["bg"])
        self.canvas.configure(bg=colors["bg"], width=window_width)
        self.canvas.create_rectangle(
            0,
            0,
            window_width,
            WINDOW_HEIGHT,
            fill=colors["bg"],
            outline="",
        )
        self.draw_ambient(colors)

        self.canvas.create_text(
            28,
            28,
            text="AI Workflow",
            anchor="nw",
            font=("Segoe UI", 25, "bold"),
            fill=colors["fg"],
        )
        self.canvas.create_text(
            30,
            66,
            text="LOCAL CONTROL CENTER",
            anchor="nw",
            font=("Segoe UI", 9, "bold"),
            fill=colors["muted"],
        )

        draw_rounded(
            self.canvas,
            28,
            100,
            604,
            156,
            20,
            fill=colors["panel"],
            outline=colors["border"],
            width=1,
        )
        self.canvas.create_text(
            48,
            118,
            text="SYSTEM STATUS",
            anchor="nw",
            font=("Segoe UI", 9, "bold"),
            fill=colors["muted"],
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
                70,
                y,
                text=title,
                anchor="w",
                font=("Segoe UI", 11),
                fill=colors["fg"],
            )
            status_item = self.canvas.create_text(
                610,
                y,
                text=STATUS_TEXT[state],
                anchor="e",
                font=("Segoe UI", 10, "bold"),
                fill=color,
            )
            self.status_items[name] = (dot, status_item)
            if name != "comfy":
                self.canvas.create_line(48, y + 19, 612, y + 19, fill=colors["border"])

        draw_rounded(
            self.canvas,
            28,
            356,
            604,
            332,
            20,
            fill=colors["panel"],
            outline=colors["border"],
            width=1,
        )
        self.canvas.create_text(
            48,
            372,
            text="LAUNCHER ACTIVITY",
            anchor="nw",
            font=("Segoe UI", 9, "bold"),
            fill=colors["muted"],
        )
        self.canvas.create_text(
            610,
            378,
            text="LIVE",
            anchor="e",
            font=("Segoe UI", 8, "bold"),
            fill=colors["running"],
        )
        draw_rounded(
            self.canvas,
            44,
            400,
            572,
            268,
            12,
            fill=colors["log"],
            outline=colors["border"],
            width=1,
        )
        self.log_text = tk.Text(
            self.canvas,
            relief="flat",
            bd=0,
            highlightthickness=0,
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
            cursor="arrow",
            bg=colors["log"],
            fg=colors["fg"],
            insertbackground=colors["fg"],
            selectbackground=colors["accent"],
            selectforeground=colors["white"],
        )
        self.canvas.create_window(
            52,
            408,
            anchor="nw",
            width=556,
            height=252,
            window=self.log_text,
        )
        if content:
            self.log_text.configure(state="normal")
            self.log_text.insert("1.0", content)
            self.log_text.configure(state="disabled")

        self.canvas.create_text(
            28,
            708,
            text="Managed processes only",
            anchor="nw",
            font=("Segoe UI", 8),
            fill=colors["muted"],
        )
        self.canvas.create_text(
            632,
            708,
            text="v2.4  •  LOCAL",
            anchor="ne",
            font=("Segoe UI", 8, "bold"),
            fill=colors["muted"],
        )

        if self.logs_expanded:
            self.draw_live_panel(colors, live_content)

        small_font = ("Segoe UI", 9, "bold")
        toggle_font = ("Segoe UI", 10, "bold")
        self.add_button(
            400,
            30,
            110,
            36,
            "Close logs" if self.logs_expanded else "Open logs",
            self.toggle_logs_panel,
            "primary" if self.logs_expanded else "ghost",
            small_font,
        )
        self.add_button(
            522,
            30,
            110,
            36,
            "Light mode" if self.dark else "Dark mode",
            self.toggle_theme,
            "ghost",
            small_font,
        )
        self.llm_button = self.add_button(
            28,
            282,
            194,
            56,
            "Launch LLM Stack",
            self.toggle_llm,
            "primary",
            toggle_font,
        )
        self.comfy_button = self.add_button(
            233,
            282,
            194,
            56,
            "Launch ComfyUI",
            self.toggle_comfy,
            "secondary",
            toggle_font,
        )
        self.all_button = self.add_button(
            438,
            282,
            194,
            56,
            "Launch Everything",
            self.toggle_all,
            "primary",
            toggle_font,
        )
        self.refresh_launch_buttons()

    def draw_live_panel(self, colors, live_content):
        window_width = self.current_window_width()
        terminal_bg = "#050A08" if self.dark else "#101820"
        terminal_fg = "#8CFFB0" if self.dark else "#A5FFD0"
        self.canvas.create_rectangle(
            WINDOW_WIDTH,
            0,
            window_width,
            WINDOW_HEIGHT,
            fill=colors["bg"],
            outline="",
        )
        self.canvas.create_line(
            WINDOW_WIDTH,
            24,
            WINDOW_WIDTH,
            WINDOW_HEIGHT - 24,
            fill=colors["border"],
            width=1,
        )
        self.canvas.create_text(
            684,
            28,
            text="Live server logs",
            anchor="nw",
            font=("Segoe UI", 20, "bold"),
            fill=colors["fg"],
        )
        self.canvas.create_text(
            684,
            60,
            text="Select a process to tail",
            anchor="nw",
            font=("Segoe UI", 9),
            fill=colors["muted"],
        )
        draw_rounded(
            self.canvas,
            684,
            146,
            508,
            542,
            18,
            fill=terminal_bg,
            outline=colors["border"],
            width=1,
        )
        self.live_log_text = tk.Text(
            self.canvas,
            relief="flat",
            bd=0,
            highlightthickness=0,
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
            cursor="arrow",
            bg=terminal_bg,
            fg=terminal_fg,
            insertbackground=terminal_fg,
            selectbackground=colors["accent"],
            selectforeground=colors["white"],
        )
        self.canvas.create_window(
            698,
            160,
            anchor="nw",
            width=480,
            height=514,
            window=self.live_log_text,
        )
        if live_content:
            self.live_log_text.configure(state="normal")
            self.live_log_text.insert("1.0", live_content)
            self.live_log_text.configure(state="disabled")
        self.canvas.create_text(
            684,
            708,
            text="Auto-scroll  •  500 ms",
            anchor="nw",
            font=("Segoe UI", 8),
            fill=colors["muted"],
        )
        self.canvas.create_text(
            1192,
            708,
            text="LIVE TAIL",
            anchor="ne",
            font=("Segoe UI", 8, "bold"),
            fill=colors["running"],
        )
        self.log_dropdown_button = self.add_button(
            684,
            84,
            508,
            38,
            f"{self.selected_log}  ▾",
            self.show_log_menu,
            "secondary",
            ("Segoe UI", 10, "bold"),
        )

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
            bd=0,
            relief="flat",
            bg=colors["panel"],
            fg=colors["fg"],
            activebackground=colors["accent"],
            activeforeground=colors["white"],
            selectcolor=colors["accent"],
            font=("Segoe UI", 10),
        )
        self.log_menu = menu
        for source in LOG_SOURCES:
            menu.add_command(
                label=source,
                command=lambda source=source: self.on_log_selection(source),
            )
        menu.post(
            self.root.winfo_rootx() + 684,
            self.root.winfo_rooty() + 126,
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
        llm_active = self.llm_active()
        comfy_active = self.is_running("comfy")
        all_active = self.all_apps_running()

        if llm_transition == "stopping":
            llm_text, llm_role = "Stopping…", "secondary"
        elif llm_transition == "starting":
            llm_text, llm_role = "Starting…", "secondary"
        elif llm_active:
            llm_text, llm_role = "Stop LLM Stack", "danger"
        else:
            llm_text, llm_role = "Launch LLM Stack", "primary"
        self.llm_button.update(text=llm_text, role=llm_role, enabled=not busy)

        if comfy_transition == "stopping":
            comfy_text, comfy_role = "Stopping…", "secondary"
        elif comfy_transition == "starting":
            comfy_text, comfy_role = "Starting…", "secondary"
        elif comfy_active:
            comfy_text, comfy_role = "Stop ComfyUI", "danger"
        else:
            comfy_text, comfy_role = "Launch ComfyUI", "secondary"
        self.comfy_button.update(text=comfy_text, role=comfy_role, enabled=not busy)

        if all_transition == "stopping":
            all_text, all_role = "Stopping…", "secondary"
        elif all_transition == "starting":
            all_text, all_role = "Starting…", "secondary"
        elif all_active:
            all_text, all_role = "Stop Everything", "danger"
        else:
            all_text, all_role = "Launch Everything", "primary"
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
        result = wait_for_http(
            llama,
            LLAMA_URLS,
            LLAMA_TIMEOUT_SECONDS,
            self.llm_cancel,
        )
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
        result = wait_for_http(
            openwebui,
            (OPENWEBUI_URL,),
            OPENWEBUI_TIMEOUT_SECONDS,
            self.llm_cancel,
        )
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

    def toggle_logs_panel(self):
        self.logs_expanded = not self.logs_expanded
        self.set_window_width(self.current_window_width())
        self.draw_ui()
        if self.logs_expanded:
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
        if not self.logs_expanded or self.live_log_text is None:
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
