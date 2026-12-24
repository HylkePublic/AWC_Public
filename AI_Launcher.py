"""AI_Launcher.py — AI Workflow Center, server monitoring & data extraction.
Main script: pulls in the modules that live beside it (launcher_config,
themes, services, log_handler, ui_widgets, ui_main_panel, ui_panels,
tools_backend), defines the system-tray icon (Windows) and the LauncherApp
class that combines all mixins, plus startup/shutdown and main()."""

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

from launcher_config import *  # constants, config files, crash logger, archiving, helpers
from services import ServicesMixin
from log_handler import LogHandlerMixin
from ui import *  # themes, widgets, WindowMixin/MainPanelMixin/PanelsMixin
from ui import WindowMixin, MainPanelMixin, PanelsMixin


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




class LauncherApp(ServicesMixin, LogHandlerMixin, WindowMixin, MainPanelMixin, PanelsMixin):
    """The whole application: one class combining the mixins above; each
    mixin module holds a coherent slice of the behavior (see its docstring)."""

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
        # All user preferences (theme, tile mode, service .bat paths,
        # magick.exe path) come from Config/User_config.txt, which overrides
        # the defaults mirrored in Config/System_config.txt. Theme and tile
        # mode are read from there before the startup popup is drawn.
        write_system_config()
        self.cfg = load_config()
        self.theme_name = self.load_saved_theme()
        self.tile_mode = self.load_tile_mode()
        self._apply_config_paths()
        # Tools panel (scissors button): only one side panel (Extra's or
        # Tools) can be open at a time.
        self.tools_panel_open = False
        self.tools_tab = "data"
        self.tools_button = None
        self.log_panel_open = False
        self.log_button = None
        self.web_button = None
        self._no_browser_starts = set()
        self._drop_procs = {}
        self._drop_widgets = {}
        self._drop_logged = False
        self.last_media = None
        self.last_meta_lines = []
        self.media_files = []
        self.media_index = 0
        self.meta_cache = {}
        self.data_status_text = ""
        self.data_status_ok = None
        self.media_menu_open = False
        self.media_menu = None
        self.media_dropdown_button = None
        self._media_menu_rect = None
        self._media_win = None
        self._preview_img = None
        self._photo_cache = {}
        self.extract_folder = None
        self.extract_status_text = ""
        self.extract_status_ok = None
        self.extract_lines = []
        self.extract_pngs = []
        self._grid_rect = None
        self.grid_canvas = None
        self._grid_win = None
        self.grid_scrollbar = None
        self._grid_sb_win = None
        self._grid_photos = []
        self.zoom_path = None
        self.zoom_from = None
        self._preview_rect = None
        self._drop_error_reported = False
        self._grid_tiles = []
        self._grid_content_h = 0
        self._zoom_photo = None
        self._extract_running = False
        self.meta_text = None
        self._meta_win = None
        self.meta_scrollbar = None
        self._meta_sb_win = None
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
        self.extra_tab = "settings"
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
        self.progress_title = f"Starting {APP_LABEL.partition(',')[0].strip()}"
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
        self.canvas.bind("<Double-Button-1>", self.on_canvas_double)
        self.canvas.bind("<MouseWheel>", self.on_canvas_wheel)
        self.canvas.bind("<Button-4>", lambda e: self.on_canvas_wheel(e, 120))
        self.canvas.bind("<Button-5>", lambda e: self.on_canvas_wheel(e, -120))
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
        # Windows drag & drop onto the window (WM_DROPFILES), once mapped
        self.safe_after(600, lambda: enable_drop_target(self))
        self.root.bind("<Map>", lambda _e: enable_drop_target(self))
        self.safe_after(100, self.process_events)
        self.safe_after(500, self.monitor_processes)
        self.safe_after(500, self.poll_live_log)
        self.safe_after(45000, self._safety_reveal_startup)
        self.emit_log("Ready. Your existing batch files will be used unchanged.")
        threading.Thread(target=self.adopt_running_services, daemon=True).start()


    def draw_ui(self):
        # every redraw recreates the embedded widget windows, so re-register
        # them as drop targets (no-op for the ones already registered alive)
        super().draw_ui()
        if os.name == "nt":
            try:
                enable_drop_target(self)
            except Exception:
                pass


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
                    if name in getattr(self, "_no_browser_starts", set()):
                        self._no_browser_starts.discard(name)
                        self.emit_log(f"{PROCESS_SPECS[name]['label']} was started from the webpage; no browser window opened on this PC.")
                        self.safe_after(5000, lambda n=name: self.close_url_windows(n))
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
            elif event[0] == "web_action":
                _, target, action = event
                self._handle_web_action(target, action)
            elif event[0] == "web_command":
                text = str(event[1])
                self.emit_log(f"> {text}")
                self.run_text_command(text.lower())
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
            elif event[0] == "tool_progress":
                _, title, step, value = event
                self.tool_progress(title, step, value)
            elif event[0] == "tool_done":
                self.tool_progress_done("done")
            elif event[0] == "tool_meta":
                _, path, lines = event
                self.meta_cache[path] = lines
                if path == self.last_media:
                    self.last_meta_lines = lines
                if self.panel_expanded and self.tools_panel_open and self.tools_tab == "data":
                    self._refresh_data_viewer()
            elif event[0] == "extract_progress":
                _, step, value = event
                self.tool_progress("Extracting PNGs from EXR files", step, value)
            elif event[0] == "extract_png":
                # one more PNG finished converting: add it to the preview grid
                _, path = event
                if path not in self.extract_pngs:
                    self.extract_pngs.append(path)
                if (self.panel_expanded and self.tools_panel_open
                        and self.tools_tab == "extract"):
                    self._refresh_extract_grid()
            elif event[0] == "extract_done":
                _, text, ok, lines, pngs = event
                self.extract_status_text = text
                self.extract_status_ok = ok
                self.extract_lines = lines
                self.extract_pngs = pngs
                self._extract_running = False
                if self.panel_expanded and self.tools_panel_open:
                    self.draw_ui()
            elif event[0] == "drop_error":
                if not getattr(self, "_drop_error_reported", False):
                    self._drop_error_reported = True
                    self.emit_log(f"Drag & drop error in window proc: {event[1]} "
                                  f"(further drop errors suppressed)")
            elif event[0] == "drop":
                self.handle_drop(event[1])
        self.safe_after(100, self.process_events)


    def _apply_config_paths(self):
        """Point the service specs at the .bat paths from the user config
        (the defaults stay the hardcoded C:\\DEV\\AI_Generation paths)."""
        for key, name in (("llama_bat", "llama"), ("openwebui_bat", "openwebui"), ("comfy_bat", "comfy")):
            bat = Path(self.cfg.get(key) or DEFAULT_CONFIG[key])
            PROCESS_SPECS[name]["bat"] = bat
            PROCESS_SPECS[name]["cwd"] = bat.parent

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

        def hide_if_iconic():
            try:
                # during the Unmap event itself the state may not read
                # "iconic" yet, so re-check once the event loop settles
                if str(self.root.state()) == "iconic":
                    self.root.withdraw()
            except Exception:
                pass

        try:
            if str(self.root.state()) == "iconic":
                self.root.withdraw()
            else:
                self.root.after_idle(hide_if_iconic)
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




def _report_drop_error(app, exc):
    """Route a wndproc/registration exception to the event queue, but at
    most once: a recurring low-level error must not spam the log on every
    UI refresh."""
    if getattr(app, "_drop_error_reported", False):
        return
    app._drop_error_reported = True
    try:
        app.events.put(("drop_error", repr(exc)))
    except Exception:
        pass


def enable_drop_target(app, attempts=0):
    """Windows drag & drop: accept files/folders dropped onto the window
    (WM_DROPFILES via subclassed wndprocs). The dropped paths are routed
    through the event queue, so the window proc never touches Tk directly.
    The shell delivers WM_DROPFILES to the window actually under the mouse, so
    the drop target is registered on the top-level frame, the Tk client window,
    the canvas AND every embedded widget window (log boxes, menus, the
    extractor grid); without those, drops onto the children are refused and the
    shell shows the "no drop" cursor. draw_ui() re-runs this after every redraw
    because the embedded widget windows are recreated there (destroyed widgets
    and recycled HWNDs are detected via winfo_exists and re-registered).
    64-bit-safe Get/SetWindowLongPtrW API is used throughout. The main window
    is withdrawn during startup, so keep retrying until the real HWND exists
    (also re-run on every <Map>)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32
        # 64-bit: GWLP_WNDPROC does not fit in 32 bits on x64, GetWindowLongW
        # would truncate the old wndproc and crash the window
        getptr = getattr(user32, "GetWindowLongPtrW", None) or user32.GetWindowLongW
        setptr = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
        # without explicit restype/argtypes ctypes truncates pointers to
        # 32 bits, which corrupts the old wndproc address on x64 Windows
        getptr.restype = ctypes.c_void_p
        getptr.argtypes = [wintypes.HWND, ctypes.c_int]
        setptr.restype = ctypes.c_void_p
        setptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        user32.GetParent.restype = wintypes.HWND
        user32.GetParent.argtypes = [wintypes.HWND]
        user32.CallWindowProcW.restype = wintypes.LRESULT
        user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                           wintypes.WPARAM, wintypes.LPARAM]
        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragQueryFileW.argtypes = [wintypes.HDROP, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell32.DragFinish.argtypes = [wintypes.HDROP]
        client = 0
        try:
            client = int(app.root.winfo_id())
        except Exception:
            client = 0
        frame = 0
        try:
            if client:
                frame = user32.GetParent(client)
        except Exception:
            frame = 0
        if not frame:
            try:
                fr = app.root.wm_frame()
                if fr:
                    frame = int(fr, 16)
            except Exception:
                frame = 0
        # candidate drop-target windows: frame and client (widget None = a
        # permanent window, registered once) plus the canvas and every
        # embedded widget window
        candidates = []
        if frame:
            candidates.append((int(frame), None))
        if client:
            candidates.append((int(client), None))
        for attr in ("canvas", "log_text", "live_log_text", "meta_text", "changes_text",
                     "log_input", "grid_canvas", "log_menu", "theme_menu", "media_menu"):
            w = getattr(app, attr, None)
            if w is None:
                continue
            try:
                candidates.append((int(w.winfo_id()), w))
            except Exception:
                pass
        if not candidates:
            if attempts < 30:
                app.safe_after(500, lambda: enable_drop_target(app, attempts + 1))
            else:
                try:
                    app.emit_log("Drag & drop could not be registered on this window; use the Browse buttons instead.")
                except Exception:
                    pass
            return
        procs = getattr(app, "_drop_procs", None)
        if procs is None:
            procs = app._drop_procs = {}
        widgets = getattr(app, "_drop_widgets", None)
        if widgets is None:
            widgets = app._drop_widgets = {}
        # prune registrations whose widget was destroyed by a previous redraw
        # (and whose HWND was not recycled), so the dicts cannot grow forever
        for stale in list(procs):
            old = widgets.get(stale)
            if old is None:
                continue
            try:
                alive = bool(old.winfo_exists())
            except Exception:
                alive = False
            if not alive:
                procs.pop(stale, None)
                widgets.pop(stale, None)
        for hwnd, widget in candidates:
            if hwnd in procs and hwnd in widgets:
                old = widgets[hwnd]
                if old is None:
                    continue  # frame/client: registered once, they never die
                try:
                    alive = bool(old.winfo_exists())
                except Exception:
                    alive = False
                if alive:
                    continue
                # the old widget was destroyed by draw_ui (its HWND may be
                # reused by the new widget): drop the stale registration
                procs.pop(hwnd, None)
                widgets.pop(hwnd, None)
            shell32.DragAcceptFiles(wintypes.HWND(hwnd), True)
            prev = getptr(hwnd, -4)  # GWLP_WNDPROC

            @ctypes.WINFUNCTYPE(wintypes.LRESULT, wintypes.HWND, wintypes.UINT,
                                wintypes.WPARAM, wintypes.LPARAM)
            def proc(h, msg, wparam, lparam, _prev=prev):
                if msg == 0x0233:  # WM_DROPFILES
                    try:
                        count = shell32.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                        paths = []
                        for i in range(count):
                            n = shell32.DragQueryFileW(wparam, i, None, 0)
                            buf = ctypes.create_unicode_buffer(n + 1)
                            shell32.DragQueryFileW(wparam, i, buf, n + 1)
                            if buf.value:
                                paths.append(buf.value)
                        shell32.DragFinish(wparam)
                        if paths:
                            app.events.put(("drop", paths))
                    except Exception as exc:
                        _report_drop_error(app, exc)
                    return 0
                return user32.CallWindowProcW(_prev, h, msg, wparam, lparam)

            procs[hwnd] = proc  # keep the callbacks alive
            widgets[hwnd] = widget
        if not getattr(app, "_drop_logged", False):
            app._drop_logged = True
            try:
                app.emit_log("Drag & drop enabled on the launcher window.")
            except Exception:
                pass
    except Exception as exc:
        _report_drop_error(app, exc)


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
    