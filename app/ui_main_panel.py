"""ui_main_panel.py — MainPanelMixin: the main dashboard panel.
Launch tiles, system status rows (CPU/RAM/GPU/uptime), launcher activity
log, log viewer, and the main draw_ui() orchestration."""

import math
import os
import queue
import random
import threading
import time
from pathlib import Path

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


class MainPanelMixin:
    """Mixin: see AI_Launcher.py for the app-level overview."""

    def load_saved_theme(self):
        """The user's theme from Config/User_config.txt (which overrides the
        System_config.txt default); falls back to dark."""
        name = (getattr(self, "cfg", {}) or {}).get("theme") or "dark"
        return name if name in THEMES else "dark"


    def save_theme(self, name=None):
        if name is not None:
            self.theme_name = name
        self.cfg["theme"] = self.theme_name
        save_user_config(self.cfg)


    def load_tile_mode(self):
        """Icon or text launch tiles from the user config (default: text)."""
        mode = (getattr(self, "cfg", {}) or {}).get("tile_mode") or "text"
        return mode if mode in ("icons", "text") else "text"


    def save_tile_mode(self):
        self.cfg["tile_mode"] = self.tile_mode
        save_user_config(self.cfg)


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


    # ----- Tools panel (Data Viewer & Image Extractor) -----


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
                     "_log_sb_win", "_live_sb_win", "_changes_sb_win",
                     "_meta_win", "_meta_sb_win", "_media_win", "_grid_win", "_grid_sb_win"):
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
        if getattr(self, "grid_canvas", None) is not None:
            self.grid_canvas.destroy()
            self.grid_canvas = None
        self._grid_photos = []
        self._grid_tiles = []
        self._grid_content_h = 0
        self._zoom_photo = None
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
        if getattr(self, "media_menu", None) is not None:
            try:
                self.media_menu.destroy()
            except Exception:
                pass
            self.media_menu = None
        if self.changes_text is not None:
            self.changes_text.destroy()
            self.changes_text = None
        if self.meta_text is not None:
            self.meta_text.destroy()
            self.meta_text = None
        for attr in ("log_scrollbar", "live_scrollbar", "changes_scrollbar", "meta_scrollbar", "grid_scrollbar"):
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
        self.tools_button = None
        self.log_button = None
        self.web_button = None
        if getattr(self, "tooltip_win", None) is not None:
            try:
                self.tooltip_win.destroy()
            except Exception:
                pass
            self.tooltip_win = None
            self.tooltip_label = None
        self.canvas.delete("all")
        colors = self.theme()
        window_width = self._forced_width or self.current_window_width()
        self.root.configure(bg=colors["bg"])
        self.canvas.configure(bg=colors["bg"], width=window_width, height=WINDOW_HEIGHT)
        self.canvas.create_rectangle(
            0, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="",
        )
        stops = colors.get("bg_stops")
        if stops and len(stops) >= 2:
            # one smooth multi-stop vertical gradient background (Galaxy)
            strips = 40
            last = len(stops) - 1
            for i in range(strips):
                t = (i / (strips - 1)) * last
                k = min(int(t), last - 1)
                self.canvas.create_rectangle(
                    0, WINDOW_HEIGHT * i / strips, window_width, WINDOW_HEIGHT * (i + 1) / strips,
                    fill=blend_colors(stops[k], stops[k + 1], t - k), outline="",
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
        launch_box = (OUTER_MARGIN, PANEL_TAB_TOP, WINDOW_WIDTH - 2 * OUTER_MARGIN, 170)
        status_box = (OUTER_MARGIN, 280, WINDOW_WIDTH - 2 * OUTER_MARGIN, 160)
        activity_box = (OUTER_MARGIN, PANEL_CONTENT_BOTTOM - 228, WINDOW_WIDTH - 2 * OUTER_MARGIN, 228)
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
            fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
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
            ("llm", self.toggle_llm, "secondary", None,
             "Start/stop the LLM stack (llama server + OpenWebUI)"),
            ("comfy", self.toggle_comfy, "secondary", None,
             "Start/stop ComfyUI"),
            ("all", self.toggle_all, "secondary", "gold",
             "Start/stop everything at once"),
        )
        for key, command, role, outline, hint in tile_specs:
            icon = self.tile_icons.get(key)
            idle_label, _running_label = self.tile_labels(key)
            button = self.add_button(
                TILE_X[key], TILE_Y, TILE_W, TILE_H, "" if icon else idle_label,
                command, role, self.tile_font(), icon=icon, icon_size=TILE_ICON,
                outline_override=outline, hint=hint,
            )
            setattr(self, f"{key}_button", button)
        self.refresh_launch_buttons()

        draw_rounded(
            self.canvas, *status_box, 14,
            fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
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
                hint="Restart this service (stop, wait out the cooldown, start again)",
            )
            main_btn = self.add_button(
                598, y - 13, 26, 26, "▶",
                lambda n=name: self.status_button_action(n),
                "secondary", ("Segoe UI Symbol", 10, "bold"), radius=6,
                fg_override="muted",
                hint="Start/stop this service",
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
            fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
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
            fill=colors["log"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
        )
        self.log_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=colors["log"], fg=colors["fg"], insertbackground=colors["fg"],
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        tx, ty, tw, th, sx, sy, sw, sh = self._inset_text_sb(36, 496, 588, 176)
        self._log_win = self.canvas.create_window(
            tx, ty, anchor="nw", width=tw, height=th, window=self.log_text,
        )
        self.log_scrollbar, self._log_sb_win = self.add_themed_scrollbar(
            self.log_text, sx, sy, sw, sh, colors,
        )
        if content:
            self.log_text.configure(state="normal")
            self.log_text.insert("1.0", content)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        if self._log_buffer:
            # logs emitted while the main panel was still hidden (startup check)
            self.log_text.configure(state="normal")
            self.log_text.insert("end", "".join(self._log_buffer))
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
            self._log_buffer = []

        if self.panel_expanded:
            if self.tools_panel_open:
                self.draw_tools_panel(colors, live_content)
            elif self.log_panel_open:
                self.draw_log_panel(colors, live_content)
            else:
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
            text=f"Copyright © {time.strftime('%Y')} Studio Hylke", anchor="se",
            font=("Segoe UI", 8), fill=colors["muted"],
        )

        self.extra_button = self.add_button(
            WINDOW_WIDTH - OUTER_MARGIN - 34, OUTER_MARGIN, 34, 34,
            "✕" if (self.panel_expanded and not self.tools_panel_open and not self.log_panel_open) else "🔧",
            self.toggle_extra_panel,
            "launch" if (self.panel_expanded and not self.tools_panel_open and not self.log_panel_open) else "ghost",
            ("Segoe UI Emoji", 15),
            fg_override="muted",
            hint="Extra's side panel: Settings, Change log",
        )
        # Log Viewer panel button: a scroll icon between the wrench and the
        # scissors; it opens the Log Viewer side panel (only one side panel
        # can be open at a time, the three buttons switch between them)
        self.log_button = self.add_button(
            WINDOW_WIDTH - OUTER_MARGIN - 74, OUTER_MARGIN, 34, 34,
            "✕" if (self.panel_expanded and self.log_panel_open) else "📜",
            self.toggle_log_panel,
            "launch" if (self.panel_expanded and self.log_panel_open) else "ghost",
            ("Segoe UI Emoji", 15),
            hint="Log Viewer side panel: live service logs & commands",
            fg_override="muted",
        )
        # Tools panel button: a scissors icon next to the log viewer button;
        # it opens the Data Viewer / Image Extractor side panel
        self.tools_button = self.add_button(
            WINDOW_WIDTH - OUTER_MARGIN - 114, OUTER_MARGIN, 34, 34,
            "✕" if (self.panel_expanded and self.tools_panel_open) else "✂\ufe0e",
            self.toggle_tools_panel,
            "launch" if (self.panel_expanded and self.tools_panel_open) else "ghost",
            ("Segoe UI Emoji", 15),
            hint="Tools side panel: Data Viewer, Image Extractor",
            fg_override="muted",
        )
        # Globe button: only drawn while the webpage interface is running, in
        # the next square to the left of the scissors; opens the webpage
        self.web_button = None
        try:
            from web_server import web_server_running
            web_on = web_server_running()
        except Exception:
            web_on = False
        if web_on:
            self.web_button = self.add_button(
                WINDOW_WIDTH - OUTER_MARGIN - 154, OUTER_MARGIN, 34, 34,
                "\U0001f310", self.open_webpage, "ghost", ("Segoe UI Emoji", 15),
                hint="Open the webpage interface in the default browser",
                fg_override="muted",
            )
        # keep the window transparency in sync with the theme on every redraw
        # (skipped while the matrix easter egg fades the window to opaque)
        if not getattr(self, "_matrix_active", False):
            self.apply_window_alpha()
        # during the panel slide animation the popup is left alone (it would
        # flicker on every redraw step); it is re-anchored once at the end
        if not getattr(self, "_panel_animating", False):
            self.refresh_popup()

    def open_webpage(self):
        """Globe button: open the webpage interface in the default browser."""
        from web_server import web_lan_url
        url = web_lan_url()
        if not url:
            return
        self.emit_log(f"Opening webpage: {url}")
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception as exc:
            self.emit_log(f"Could not open a browser: {exc}")


    # ----- Extra panel (tabs) -----


    def _toggle_panel(self, which):
        # capture the actual current width BEFORE toggling the flags
        start = self._forced_width or self.current_window_width()
        # only one side panel at a time: the wrench, scroll and scissors
        # buttons switch between the Extra, Log Viewer and Tools panels
        if which == "extra":
            if self.tools_panel_open or self.log_panel_open:
                self.tools_panel_open = False
                self.log_panel_open = False
                if not self.panel_expanded:
                    self.panel_expanded = True
            else:
                self.panel_expanded = not self.panel_expanded
        else:
            flag = "tools_panel_open" if which == "tools" else "log_panel_open"
            if getattr(self, flag):
                setattr(self, flag, False)
                self.panel_expanded = not self.panel_expanded
            else:
                self.tools_panel_open = which == "tools"
                self.log_panel_open = which == "log"
                self.panel_expanded = True
        self.log_menu_open = False
        self.theme_menu_open = False
        self.zoom_path = None
        self.zoom_from = None
        target = self.current_window_width()
        if start == target:
            # switching between the side panels (or re-clicking the open
            # one): the window width does not change, so just swap
            # the content instead of collapsing and re-expanding the window
            self.draw_ui()
            self._place_and_refresh_popup()
            if self.log_panel_open:
                self.read_live_log(reset=True)
            return
        self.animate_panel(start, target)


    def toggle_extra_panel(self):
        self._toggle_panel("extra")


    def toggle_log_panel(self):
        self._toggle_panel("log")


    def toggle_tools_panel(self):
        self._toggle_panel("tools")


    def animate_panel(self, start, target):
        """Slide the Extra panel out/in by animating the window width."""
        if self._panel_anim_id is not None:
            try:
                self.root.after_cancel(self._panel_anim_id)
            except Exception:
                pass
            self._panel_anim_id = None
        self._panel_animating = True
        steps = 20

        def make_step(i):
            def step():
                self._panel_anim_id = None
                width = round(start + (target - start) * (i / steps))
                self._forced_width = width
                self.set_window_width(width)
                self.draw_ui()
                if i < steps:
                    self._panel_anim_id = self.safe_after(10, make_step(i + 1))
                else:
                    self._forced_width = None
                    self._panel_animating = False
                    self._place_and_refresh_popup()
                    if self.panel_expanded and self.log_panel_open:
                        self.read_live_log(reset=True)
            return step

        self._panel_anim_id = self.safe_after(10, make_step(1))


    def start_matrix_egg(self):
        """Matrix sequence: fade to black, letter rain, fade into matrix theme.

        Layering (bottom to top): UI elements < black cover < rain < fade rect.
        The black cover stays ABOVE the UI during rain so the theme switch is
        always hidden. Rain items are pre-created once and updated via coords.
        Characters mutate periodically for the classic Matrix feel."""
        self.cancel_matrix_egg()
        self._matrix_active = True
        self._matrix_phase = "fadein"
        self._matrix_redraw = False
        self._matrix_from_color = self.theme()["bg"]
        width = self._forced_width or self.current_window_width()
        shades = self._matrix_shades()
        n_shades = len(shades)

        # Rain columns: every 10px (was 8px — fewer items = less lag).
        self._matrix_cols = [
            {"x": x, "y": -random.randint(0, 700), "speed": random.randint(8, 24),
             "chars": [random.choice(MATRIX_CHARS) for _ in range(n_shades)]}
            for x in range(6, width, 10)
        ]

        # Black cover — created AFTER the existing UI was drawn, so it sits
        # above the UI. NEVER lowered below the UI during the effect.
        self._matrix_bg = self.canvas.create_rectangle(
            0, 0, width, WINDOW_HEIGHT,
            fill="#000000", outline="", tags=("matrix_egg",), state="hidden",
        )

        # Pre-create rain text items (above the black cover).
        self._matrix_items = []
        for col_idx, col in enumerate(self._matrix_cols):
            for i in range(n_shades):
                item = self.canvas.create_text(
                    col["x"], -1000, anchor="nw",
                    text=col["chars"][i],
                    font=("Segoe UI Symbol", 12, "bold"),
                    fill=shades[i],
                    tags=("matrix_egg",),
                    state="hidden",
                )
                self._matrix_items.append(item)

        # Fade overlay — always on the very top, used for fadein/outro.
        self._matrix_fade_rect = self.canvas.create_rectangle(
            0, 0, width, WINDOW_HEIGHT,
            fill="#000000", outline="", tags=("matrix_egg",), state="hidden",
        )

        # Track per-item visibility to avoid redundant itemconfigure calls.
        self._matrix_visible = [False] * len(self._matrix_items)

        self._matrix_frames = 0
        self._matrix_outro_frames = 0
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
        self._matrix_items = []
        self._matrix_bg = None
        self._matrix_fade_rect = None
        self._matrix_visible = []
        self._show_window_items()
        pending = getattr(self, "_matrix_pending_theme", None)
        if pending:
            self._matrix_pending_theme = None
            self.theme_name = pending
            try:
                self.apply_window_alpha()
            except Exception:
                pass


    def _set_window_items_hidden(self, hidden):
        state = "hidden" if hidden else "normal"
        for attr in ("_log_win", "_live_win", "_input_win", "_menu_win", "_changes_win", "_theme_win",
                     "_log_sb_win", "_live_sb_win", "_changes_sb_win",
                     "_meta_win", "_meta_sb_win", "_media_win", "_grid_win", "_grid_sb_win"):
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
        """Fade via stipple overlay — O(1) per frame.
        amount: 0 = clear, 1 = solid black."""
        rect = getattr(self, "_matrix_fade_rect", None)
        if rect is None:
            return
        if amount <= 0.0:
            self.canvas.itemconfigure(rect, state="hidden")
        elif amount >= 1.0:
            self.canvas.itemconfigure(rect, state="normal", stipple="")
        elif amount < 0.25:
            self.canvas.itemconfigure(rect, state="normal", stipple="gray75")
        elif amount < 0.5:
            self.canvas.itemconfigure(rect, state="normal", stipple="gray50")
        elif amount < 0.75:
            self.canvas.itemconfigure(rect, state="normal", stipple="gray25")
        else:
            self.canvas.itemconfigure(rect, state="normal", stipple="gray12")
        self.canvas.tag_raise(rect)


    @staticmethod
    def _matrix_shades():
        return ("#E2FFE9", "#A8FFC4", "#6EFF9E", "#39FF6E", "#1FCC57", "#12A03E",
                "#0B7A2E", "#07571F", "#054016", "#03300F", "#02220A", "#011605")


    def _draw_matrix_rain(self, fade_to_black, advance=True):
        """Update pre-created rain items. During pure rain (fade_to_black=0),
        only coords+state are updated — fill colors never change, so we skip
        itemconfigure(fill) entirely. Characters mutate periodically."""
        shades = self._matrix_shades()
        n_shades = len(shades)
        items = getattr(self, "_matrix_items", [])
        visible = getattr(self, "_matrix_visible", [])
        if not items:
            return False

        if fade_to_black > 0:
            fills = [blend_colors(s, "#000000", fade_to_black) for s in shades]
        else:
            fills = shades

        still_falling = False
        for col_idx, col in enumerate(self._matrix_cols):
            if advance:
                col["y"] += col["speed"]
                # Character mutation: ~15% chance per column per frame to
                # change one random character — classic Matrix shimmer.
                if random.random() < 0.15:
                    mi = random.randrange(n_shades)
                    col["chars"][mi] = random.choice(MATRIX_CHARS)
                    item = items[col_idx * n_shades + mi]
                    self.canvas.itemconfigure(item, text=col["chars"][mi])

            base = col_idx * n_shades
            for i in range(n_shades):
                yy = col["y"] - i * 14
                idx = base + i
                item = items[idx]
                is_visible = 0 <= yy < WINDOW_HEIGHT

                if is_visible:
                    self.canvas.coords(item, col["x"], yy)
                    if not visible[idx]:
                        self.canvas.itemconfigure(item, state="normal")
                        visible[idx] = True
                    if fade_to_black > 0:
                        self.canvas.itemconfigure(item, fill=fills[i])
                elif visible[idx]:
                    self.canvas.itemconfigure(item, state="hidden")
                    visible[idx] = False

            if col["y"] - (n_shades - 1) * 14 < WINDOW_HEIGHT:
                still_falling = True

        return still_falling


    def _matrix_frame(self):
        if not self._matrix_active or self._closed:
            return
        width = self._forced_width or self.current_window_width()
        phase = getattr(self, "_matrix_phase", "rain")

        if phase == "fadein":
            self._matrix_frames += 1
            amount = min(1.0, self._matrix_frames / MATRIX_FADE_FRAMES)
            self._draw_ui_faded(amount)
            if amount >= 1.0:
                # Screen is fully black — safe to switch theme now.
                pending = getattr(self, "_matrix_pending_theme", None)
                if pending:
                    self._matrix_pending_theme = None
                    self.theme_name = pending
                    self.apply_window_alpha()
                self._matrix_phase = "rain"
                # Swap fade rect → black cover. The black cover was created
                # AFTER the UI was drawn, so it's already above the UI.
                # Raise it (and rain above it) to be safe. All changes batch
                # into one screen update — theme switch stays hidden.
                if self._matrix_fade_rect:
                    self.canvas.itemconfigure(self._matrix_fade_rect, state="hidden")
                if self._matrix_bg:
                    self.canvas.itemconfigure(self._matrix_bg, state="normal")
                    self.canvas.tag_raise(self._matrix_bg)
                    for item in self._matrix_items:
                        self.canvas.tag_raise(item)
                self._hide_window_items()
            self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            return

        if phase == "rain":
            still_falling = self._draw_matrix_rain(0.0)
            self._matrix_frames += 1
            rain_frames = self._matrix_frames - MATRIX_FADE_FRAMES
            if still_falling and rain_frames < MATRIX_RAIN_FRAMES and self._matrix_frames < MATRIX_MAX_FRAMES:
                self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            else:
                self._matrix_phase = "outro"
                self._matrix_outro_frames = 0
                self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            return

        # Outro: reveal the matrix-themed UI.
        # Layering: new UI < fade rect (black, fades out) < rain (fades to black).
        self._matrix_outro_frames += 1
        t = min(1.0, self._matrix_outro_frames / MATRIX_OUTRO_FRAMES)

        if self._matrix_outro_frames == 1:
            # Frame 1: draw new theme UI, then cover with black + rain.
            # All within one handler — Tkinter batches, new UI never visible.
            self.canvas.delete("matrix_egg")
            self._matrix_items = []
            self._matrix_visible = []
            self._matrix_bg = None
            self._matrix_fade_rect = None
            self._matrix_redraw = True
            try:
                self.draw_ui()
            finally:
                self._matrix_redraw = False
            # Solid black cover above the new UI
            self._matrix_fade_rect = self.canvas.create_rectangle(
                0, 0, width, WINDOW_HEIGHT,
                fill="#000000", outline="", stipple="", tags=("matrix_egg",),
            )
            # Rain items above the black cover
            shades = self._matrix_shades()
            n_shades = len(shades)
            self._matrix_items = []
            self._matrix_visible = []
            for col_idx, col in enumerate(self._matrix_cols):
                for i in range(n_shades):
                    item = self.canvas.create_text(
                        col["x"], -1000, anchor="nw",
                        text=col["chars"][i],
                        font=("Segoe UI Symbol", 12, "bold"),
                        fill=shades[i],
                        tags=("matrix_egg",),
                        state="hidden",
                    )
                    self._matrix_items.append(item)
                    self._matrix_visible.append(False)
            self._hide_window_items()

        # Fade the black cover out (reverse of fadein): solid → clear.
        # amount goes from 1.0 (solid black) to 0.0 (fully clear).
        self._draw_ui_faded(1.0 - t)
        # Rain keeps falling above the fading cover, letters blend to black.
        if t < 1.0:
            self._draw_matrix_rain(t)
            for item in self._matrix_items:
                self.canvas.tag_raise(item)

        if t >= 1.0:
            self._matrix_active = False
            self._matrix_phase = None
            self._matrix_anim_id = None
            self.canvas.delete("matrix_egg")
            self._matrix_items = []
            self._matrix_visible = []
            self._matrix_bg = None
            self._matrix_fade_rect = None
            self._show_window_items()
            self.draw_ui()
        else:
            self._matrix_anim_id = self.safe_after(30, self._matrix_frame)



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
            llm_text, llm_role = ("" if tiles.get("llm") else llm_idle), "secondary"
        self.llm_button.update(text=llm_text, role=llm_role, enabled=not busy,
                                font=self.tile_font())

        comfy_idle, comfy_running = self.tile_labels("comfy")
        if comfy_transition in ("stopping", "starting"):
            comfy_text, comfy_role = ("Stopping…" if comfy_transition == "stopping" else "Starting…"), "secondary"
        elif self.is_running("comfy"):
            comfy_text, comfy_role = ("" if tiles.get("comfy") else comfy_running), "danger"
        else:
            comfy_text, comfy_role = ("" if tiles.get("comfy") else comfy_idle), "secondary"
        self.comfy_button.update(text=comfy_text, role=comfy_role, enabled=not busy,
                                  font=self.tile_font())

        all_idle, all_running = self.tile_labels("all")
        if all_transition in ("stopping", "starting"):
            all_text, all_role = ("Stopping…" if all_transition == "stopping" else "Starting…"), "secondary"
        elif self.all_apps_running():
            all_text, all_role = ("" if tiles.get("all") else all_running), "danger"
        else:
            all_text, all_role = ("" if tiles.get("all") else all_idle), "secondary"
        self.all_button.update(text=all_text, role=all_role, enabled=not busy,
                                font=self.tile_font())
        self.refresh_status_buttons()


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
                                font=("Segoe UI Symbol", 13, "bold"), text_dy=-1)
            elif state in ("starting", "stopping"):
                main_btn.update(text="▶", role="secondary", enabled=False,
                                font=("Segoe UI Symbol", 10, "bold"), text_dy=0)
            else:
                main_btn.update(text="▶", role="secondary", enabled=not busy,
                                font=("Segoe UI Symbol", 10, "bold"), text_dy=0)
            restart_btn.set_visible(running)
            restart_btn.update(enabled=running and not busy)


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


    @property
    def dark(self):
        # every theme except "light" counts as dark (alpha, terminal colors)
        return getattr(self, "theme_name", "dark") != "light"


    def theme(self):
        return THEMES.get(getattr(self, "theme_name", "dark"), THEMES["dark"])


try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None


