"""ui_window.py — WindowMixin: window chrome, event handling, popups.
Title bar styling (DWM), window alpha, icon, canvas event handlers
(motion/press/release/wheel), popup windows, tooltips, dropdown menus,
progress popup, and the safe_after scheduling helper."""

import math
import os
import queue
import random
import threading
import time

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None

from launcher_config import *  # constants, config files, crash logger, helpers
from ui_themes import THEMES, THEME_ORDER, THEME_LABELS, theme_label
from ui_draw import rounded_points, draw_rounded, svg_icon_photo
from ui_widgets import CanvasButton, CanvasScrollbar


class WindowMixin:
    """Mixin: see AI_Launcher.py for the app-level overview."""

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
        # Per-theme window transparency. On Windows a non-1.0 -alpha makes the
        # top-level layered (WS_EX_LAYERED) and layered windows never receive
        # WM_DROPFILES, so the drop target is also registered on the canvas
        # child HWND (see enable_drop_target), which keeps drag & drop working.
        try:
            alpha = self.theme().get("alpha", WINDOW_ALPHA if self.dark else 0.90)
            self.root.wm_attributes("-alpha", max(0.5, alpha))
        except Exception:
            pass
        if self._popup_win is not None:
            try:
                self._popup_win.attributes("-alpha", self.popup_alpha())
            except Exception:
                pass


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


    def close_url_windows(self, name):
        """Best effort (Windows only): close visible top-level browser windows
        whose title mentions one of the service's addresses. Used when a
        service is (re)started from the webpage, so no local browser page
        of that service opens on this PC."""
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes
            hosts = [url.split("//", 1)[-1].split("/")[0] for url in PROCESS_SPECS[name]["urls"]]
            if name == "openwebui":
                hosts.append(OPENWEBUI_BROWSER_URL.split("//", 1)[-1])
            enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def enum_proc(hwnd, _lparam):
                try:
                    if ctypes.windll.user32.IsWindowVisible(hwnd):
                        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                        if length:
                            buffer = ctypes.create_unicode_buffer(length + 1)
                            ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
                            if any(host in buffer.value for host in hosts):
                                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                except Exception:
                    pass
                return True

            ctypes.windll.user32.EnumWindows(enum_proc_type(enum_proc), 0)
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
            "or open a side panel with the wrench, scroll or scissors buttons (top right)."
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


    def add_button(self, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS, icon=None, icon_size=44, fg_override=None, outline_override=None, hint=None):
        button = CanvasButton(
            self, x, y, width, height, text, command, role=role, font=font, radius=radius, icon=icon,
            icon_size=icon_size, fg_override=fg_override, outline_override=outline_override, hint=hint,
        )
        self.buttons.append(button)
        return button


    def current_window_width(self):
        return WINDOW_WIDTH + PANEL_WIDTH if self.panel_expanded else WINDOW_WIDTH


    def set_window_width(self, width):
        # Resize only. Re-applying +x/+y from winfo_x/y is what made the window
        # jump back to the primary monitor when it lived on a negative-x display.
        # geometry only; the canvas is packed fill=both and follows the window
        self.root.geometry(f"{width}x{WINDOW_HEIGHT}")


    def draw_ambient(self, colors):
        if "ambient" in colors:
            blobs = colors["ambient"]
        else:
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


    @staticmethod
    def _inset_text_sb(box_x, box_y, box_w, box_h):
        """Uniform padding for every log/results box: the text window is inset
        8px on every side, then a 4px gap, then the 12px scrollbar with a 4px
        right inset, so all scrollbars line up the same way everywhere."""
        tx, ty = box_x + 8, box_y + 8
        th = box_h - 16
        sx = box_x + box_w - 16
        tw = sx - 4 - tx
        return tx, ty, tw, th, sx, ty, 12, th

    def add_themed_scrollbar(self, text, x, y, width, height, colors):
        """A slim themed vertical scrollbar drawn on the canvas itself and wired
        to the Text widget via yview (classic tk.Scrollbar rendered pure white
        on some Windows/Tk builds regardless of -bg/-troughcolor)."""
        bar = CanvasScrollbar(self, text, x, y, width, height)
        self.scrollbars.append(bar)
        return bar, None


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
        if getattr(self, "_matrix_active", False):
            # no hover highlights or tooltips while the matrix effect plays
            for button in self.buttons:
                button.set_hover(False)
            self._update_tooltip(None)
            return
        hovered = self.button_at(event.x, event.y)
        for button in self.buttons:
            button.set_hover(button is hovered)
        pressed_sb = getattr(self, "_pressed_scrollbar", None)
        if pressed_sb is not None and pressed_sb._dragging:
            pressed_sb.drag_to(event.y)
        hovered_sb = None if hovered is not None else self.scrollbar_at(event.x, event.y)
        for bar in self.scrollbars:
            bar.set_hover(bar is hovered_sb)
        # hover tooltip: a small real window just below the hovered button
        self._update_tooltip(hovered)


    def _update_tooltip(self, hovered):
        """Hover tooltips are real little popup windows (a borderless Toplevel
        with a Label), so the hint stays readable on every theme instead of
        floating canvas text on a transparent background."""
        hint = getattr(hovered, "hint", "") if hovered is not None else ""
        if not hint:
            if getattr(self, "tooltip_win", None) is not None:
                try:
                    self.tooltip_win.withdraw()
                except Exception:
                    pass
            return
        colors = self.theme()
        if getattr(self, "tooltip_win", None) is None:
            win = tk.Toplevel(self.root)
            win.withdraw()
            win.overrideredirect(True)
            try:
                win.attributes("-topmost", True)
            except Exception:
                pass
            win.configure(bg=colors["border"])
            label = tk.Label(
                win, text=hint, bg=colors["panel"], fg=colors["fg"],
                font=("Segoe UI", 8), padx=8, pady=5, wraplength=280, justify="left",
                borderwidth=0, highlightthickness=0,
            )
            label.pack(padx=1, pady=1)
            self.tooltip_win = win
            self.tooltip_label = label
        else:
            self.tooltip_label.configure(text=hint, bg=colors["panel"], fg=colors["fg"])
            self.tooltip_win.configure(bg=colors["border"])
        try:
            x = self.root.winfo_rootx() + hovered.x + 2
            y = self.root.winfo_rooty() + hovered.y + hovered.height + 6
            self.tooltip_win.geometry(f"+{x}+{y}")
            self.tooltip_win.deiconify()
        except Exception:
            pass


    def on_canvas_double(self, event):
        # Real Tk fires <Double-Button-1> on the second click of a double-click;
        # event.num in a Button-1 event is the button number, so the double
        # click needs its own binding to copy the text under the cursor.
        self.copy_canvas_text(event.x, event.y)

    def copy_canvas_text(self, x, y):
        """Double-click any canvas text (status lines, version, button labels…)
        copies it to the clipboard, so text in the launcher can be copied like
        in any normal program. (The log/results boxes are real text widgets
        and are selectable natively.)"""
        try:
            ids = self.canvas.find_closest(x, y, halo=8)
        except Exception:
            return
        for i in ids:
            try:
                text = self.canvas.itemcget(i, "text")
            except Exception:
                continue
            if text:
                try:
                    self.root.clipboard_clear()
                    self.root.clipboard_append(str(text))
                except Exception:
                    pass
                self.emit_log(f"Copied to clipboard: {str(text)[:80]}")
                return


    def _zoom_navigate(self, direction):
        """Cycle through images while zoomed. direction=+1 for next, -1 for
        previous. Uses media_files for Data Viewer, extract_pngs for Extractor.
        Wraps around at both ends. No-op if not zoomed or only one image.
        Does NOT call _select_media_file (it would clear zoom_path)."""
        if getattr(self, "zoom_path", None) is None:
            return
        zoom_from = getattr(self, "zoom_from", None)
        if zoom_from == "data":
            files = getattr(self, "media_files", [])
            if len(files) < 2:
                return
            idx = getattr(self, "media_index", 0)
            idx = (idx + direction) % len(files)
            self.media_index = idx
            path = files[idx]
            self.zoom_path = path
            self.last_media = path
            # Load metadata in background if not cached (same as _select_media_file
            # but without clearing zoom_path/zoom_from)
            cached = self.meta_cache.get(path)
            if cached is not None:
                self.last_meta_lines = cached
            else:
                self.last_meta_lines = []
                threading.Thread(target=self._meta_worker, args=(path,), daemon=True).start()
        elif zoom_from == "extract":
            pngs = getattr(self, "extract_pngs", [])
            if len(pngs) < 2:
                return
            current = self.zoom_path
            try:
                idx = pngs.index(current)
            except ValueError:
                idx = 0
            idx = (idx + direction) % len(pngs)
            self.zoom_path = pngs[idx]
        self.draw_ui()


    def on_canvas_press(self, event):
        if getattr(self, "zoom_path", None) is not None:
            # zoomed preview: any click anywhere minimizes it again
            self.zoom_path = None
            self.zoom_from = None
            self.draw_ui()
            return
        if (self.panel_expanded and self.tools_panel_open
                and self.tools_tab == "data"
                and getattr(self, "_preview_img", None) is not None
                and getattr(self, "_preview_rect", None) is not None
                and self._preview_rect[0] <= event.x <= self._preview_rect[2]
                and self._preview_rect[1] <= event.y <= self._preview_rect[3]):
            # click the Data Viewer preview tile: zoom like the extractor grid
            self.zoom_path = self.last_media
            self.zoom_from = "data"
            self.draw_ui()
            return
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
        if (self.media_menu_open and self._media_menu_rect is not None
                and not (self._media_menu_rect[0] <= event.x <= self._media_menu_rect[2]
                         and self._media_menu_rect[1] <= event.y <= self._media_menu_rect[3])):
            dropdown = getattr(self, "media_dropdown_button", None)
            if dropdown is None or not dropdown.contains(event.x, event.y):
                self.media_menu_open = False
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


try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None


