"""ui_panels.py — PanelsMixin: side panels, tools, settings, matrix egg.
Extra's panel (settings, changelog), Tools panel (Data Viewer, Image
Extractor), log viewer panel, theme dropdown, media dropdown, drag & drop
handling, zoom overlay, and the matrix easter egg animation."""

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
from tools_backend import (summarize_media_lines, list_exr_files,
                          next_batch_dir, extract_exr_file)
from ui_themes import THEMES, THEME_ORDER, THEME_LABELS, theme_label
from ui_draw import rounded_points, draw_rounded, svg_icon_photo
from ui_widgets import CanvasButton, CanvasScrollbar


class PanelsMixin:
    """Mixin: see AI_Launcher.py for the app-level overview."""

    def draw_extra_panel(self, colors, live_content):
        window_width = self.current_window_width()
        panel_x = WINDOW_WIDTH
        self.canvas.create_rectangle(
            panel_x, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="",
        )
        self.canvas.create_line(
            panel_x, 24, panel_x, WINDOW_HEIGHT - 24,
            fill=colors["border"], width=1,
        )
        self.canvas.create_text(
            panel_x + OUTER_MARGIN, OUTER_MARGIN, text="Extra's", anchor="nw",
            font=("Segoe UI", 25, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + OUTER_MARGIN + 2, 58, anchor="nw",
            text="Settings & Fail Safe | Changes & Bugfixes",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )

        # Tab bar: two tabs spanning the full content width, so they line
        # up with the content below and the version text.
        tab_w = (PANEL_CONTENT_WIDTH - 14) // 2
        self.tab_buttons["settings"] = self.add_button(
            panel_x + PANEL_MARGIN, PANEL_TAB_TOP, tab_w, 34, "Settings",
            lambda: self.set_extra_tab("settings"),
            "launch" if self.extra_tab == "settings" else "ghost",
            ("Segoe UI", 9, "bold"),
            hint="Theme, launch tiles, service paths & fail-safe buttons",
        )
        self.tab_buttons["changes"] = self.add_button(
            panel_x + PANEL_MARGIN + tab_w + 14, PANEL_TAB_TOP, tab_w, 34, "Change log",
            lambda: self.set_extra_tab("changes"),
            "launch" if self.extra_tab == "changes" else "ghost",
            ("Segoe UI", 9, "bold"),
            hint="Version history, changes & bugfixes",
        )

        # divider under the tab row: clear separation between the tab buttons
        # and the content below, so they can't be clicked by accident
        self.canvas.create_line(
            panel_x + PANEL_MARGIN, PANEL_TAB_TOP + 42, panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH, PANEL_TAB_TOP + 42,
            fill=colors["border"], width=1,
        )

        if self.extra_tab == "changes":
            self.draw_changes_tab(colors, panel_x)
        else:
            self.draw_settings_tab(colors, panel_x)



    def draw_log_panel(self, colors, live_content):
        """Log Viewer side panel (scroll button between the wrench and the
        scissors): live tail of a service log + the command input."""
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
            panel_x + OUTER_MARGIN, OUTER_MARGIN, text="Log Viewer", anchor="nw",
            font=("Segoe UI", 25, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + OUTER_MARGIN + 2, 58, anchor="nw",
            text="Live tail of a service log | Commands",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        self.log_dropdown_button = self.add_button(
            panel_x + PANEL_MARGIN, PANEL_TAB_TOP, PANEL_CONTENT_WIDTH, 36,
            f"{self.selected_log}  {'▴' if self.log_menu_open else '▾'}",
            self.toggle_log_menu,
            "ghost",
            ("Segoe UI", 10, "bold"),
            hint="Pick which log the live tail shows",
        )

        self.canvas.create_line(
            panel_x + PANEL_MARGIN, PANEL_TAB_TOP + 44, panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH, PANEL_TAB_TOP + 44,
            fill=colors["border"], width=1,
        )
        draw_rounded(
            self.canvas, panel_x + PANEL_MARGIN, 142, PANEL_CONTENT_WIDTH, PANEL_CONTENT_BOTTOM - 46 - 142, 12,
            fill=terminal_bg, outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
        )
        self.live_log_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=terminal_bg, fg=terminal_fg, insertbackground=terminal_fg,
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        tx, ty, tw, th, sx, sy, sw, sh = self._inset_text_sb(panel_x + PANEL_MARGIN, 142, PANEL_CONTENT_WIDTH, PANEL_CONTENT_BOTTOM - 46 - 142)
        self._live_win = self.canvas.create_window(
            tx, ty, anchor="nw", width=tw, height=th,
            window=self.live_log_text,
        )
        self.live_scrollbar, self._live_sb_win = self.add_themed_scrollbar(
            self.live_log_text, sx, sy, sw, sh, colors,
        )
        self.live_log_text.tag_configure("err", foreground=colors["error"])
        if live_content:
            self.live_log_text.configure(state="normal")
            self.live_log_text.insert("1.0", live_content)
            self.live_log_text.configure(state="disabled")
            self.highlight_errors(full=True)
            self.live_log_text.see("end")

        # Input bar at the bottom of the log viewer
        self.log_input = tk.Entry(
            self.canvas,
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=colors["border"], highlightcolor=colors["accent"],
            font=("Consolas", 9),
            bg=colors["input_bg"], fg=colors["fg"], insertbackground=colors["fg"],
        )
        self.log_input.insert(0, INPUT_PLACEHOLDER_PAD)
        self.log_input.bind("<FocusIn>", self.clear_input_placeholder)
        self.log_input.bind("<Return>", lambda _: self.handle_log_command())
        # Pause/resume for the live tail: a small square pause/play button at
        # the left of the command input bar.
        self.pause_button = self.add_button(
            panel_x + PANEL_MARGIN, PANEL_CONTENT_BOTTOM - 34, 34, 34,
            "▶" if self.log_paused else "⏸",
            self.toggle_log_pause, "ghost", ("Segoe UI Symbol", 13, "bold"), radius=6,
            hint="Pause/resume the live tail",
        )
        self._input_win = self.canvas.create_window(
            panel_x + PANEL_MARGIN + 46, PANEL_CONTENT_BOTTOM - 34, anchor="nw", width=358, height=34,
            window=self.log_input,
        )
        self.send_button = self.add_button(
            panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH - 108, PANEL_CONTENT_BOTTOM - 34, 108, 34, "Send",
            self.handle_log_command, "secondary", ("Segoe UI", 9, "bold"),
            hint="Run the typed command (Enter works too)",
        )
        # Bottom-left corner label for the live tail.
        self.live_tail_item = self.canvas.create_text(
            panel_x + PANEL_MARGIN, 708, anchor="w",
            text="PAUSED" if self.log_paused else "LIVE TAIL",
            font=("Segoe UI", 8, "bold"),
            fill=colors["starting"] if self.log_paused else colors["running"],
        )

        if self.log_menu_open:
            menu_x, menu_y, menu_w = panel_x + PANEL_MARGIN, PANEL_TAB_TOP + 44, PANEL_CONTENT_WIDTH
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
                    fg=colors["launch_fg"] if selected else colors["fg"],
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
            self.canvas, panel_x + PANEL_MARGIN, 142, PANEL_CONTENT_WIDTH, PANEL_CONTENT_BOTTOM - 142, 12,
            fill=colors["log"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
        )
        text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=colors["log"], fg=colors["fg"], insertbackground=colors["fg"],
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self.changes_text = text
        tx, ty, tw, th, sx, sy, sw, sh = self._inset_text_sb(panel_x + PANEL_MARGIN, 142, PANEL_CONTENT_WIDTH, PANEL_CONTENT_BOTTOM - 142)
        self._changes_win = self.canvas.create_window(
            tx, ty, anchor="nw", width=tw, height=th, window=text,
        )
        self.changes_scrollbar, self._changes_sb_win = self.add_themed_scrollbar(
            text, sx, sy, sw, sh, colors,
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
        from web_server import web_server_running, web_lan_urls
        web_on = web_server_running()
        # The theme dropdown menu (drawn below) drops down over the groups.
        if self.theme_menu_open:
            menu_x, menu_y, menu_w = panel_x + PANEL_MARGIN + 12, 208, 250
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
                    fg=colors["launch_fg"] if selected else colors["fg"],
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
        # Buttons are grouped by relevance in section containers (caption +
        # space between groups). Inside a group: rows of at most 3 buttons,
        # 160px wide, 42px pitch, inset 12px in the container.
        groups = (
            ("APPEARANCE", (
                ("theme", f"Theme: {theme_label(self.theme_name)}  {'▴' if self.theme_menu_open else '▾'}",
                 self.toggle_theme_menu, "ghost", ("Segoe UI", 9, "bold"),
                 "Pick a theme: Dark, Light & more available", "theme_dropdown_button"),
                ("tiles", f"Tiles: {'Text' if self.tile_mode == 'text' else 'Icons'}",
                 self.toggle_tile_mode, "ghost", ("Segoe UI", 9, "bold"),
                 "Switch the launch tiles between SVG icons and text labels", "tile_mode_button"),
                ("web", f"Webpage: {'On' if web_on else 'Off'}",
                 self.toggle_web_server, "ghost", ("Segoe UI", 9, "bold"),
                 "Turn the webpage interface on/off; open the shown URL from any device on this network", None),
            )),
            ("SERVICE PATHS", (
                ("llama_bat", "llama Path",
                 None, "ghost", ("Segoe UI", 9, "bold"),
                 "Path to the batch file that starts the llama server (part of the LLM stack)", None),
                ("openwebui_bat", "OpenWebUI Path",
                 None, "ghost", ("Segoe UI", 9, "bold"),
                 "Path to the batch file that starts OpenWebUI", None),
                ("comfy_bat", "ComfyUI Path",
                 None, "ghost", ("Segoe UI", 9, "bold"),
                 "Path to the batch file that starts ComfyUI", None),
            )),
            ("ACTIONS", (
                ("openlogs", "Open Logs",
                 self.open_logs_folder, "ghost", ("Segoe UI", 9, "bold"),
                 "Opens the Logs folder (Active_logs, Backup_logs & Crash_logs)", None),
                ("kill", "Kill all services",
                 self.kill_all_services, "danger", ("Segoe UI", 9, "bold"),
                 "Kill switch: checks and kills all services", None),
                ("restart", "Restart Launcher",
                 self.restart_launcher, "ghost", ("Segoe UI", 9, "bold"),
                 "Starts a fresh launcher window and closes this one", None),
                ("exit", "Exit Launcher",
                 self.on_close, "ghost", ("Segoe UI", 9, "bold"),
                 "Closes the launcher; asks whether to stop the running services first", None),
            )),
        )
        path_filetypes = {
            "llama_bat": ("Batch files", "*.bat"),
            "openwebui_bat": ("Batch files", "*.bat"),
            "comfy_bat": ("Batch files", "*.bat"),
        }
        group_y = PANEL_TAB_TOP + 52
        for title, buttons in groups:
            n_rows = math.ceil(len(buttons) / 3)
            group_h = 26 + n_rows * 34 + (n_rows - 1) * 8 + 10
            draw_rounded(
                self.canvas, panel_x + PANEL_MARGIN, group_y, PANEL_CONTENT_WIDTH, group_h, 12,
                fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
            )
            self.canvas.create_text(
                panel_x + PANEL_MARGIN + 12, group_y + 9, anchor="nw",
                text=title, font=("Segoe UI", 8, "bold"), fill=colors["muted"],
            )
            for i, (key, label, command, role, font, hint, attr) in enumerate(buttons):
                row, col = divmod(i, 3)
                if key in path_filetypes:
                    ft = path_filetypes[key]
                    command = (lambda k=key, f=ft: self.browse_path(k, f))
                btn = self.add_button(
                    panel_x + PANEL_MARGIN + 12 + col * 168, group_y + 26 + row * 42, 160, 34, label,
                    command, role, font, hint=hint,
                )
                if attr:
                    setattr(self, attr, btn)
            group_y += group_h + 10
        # current paths, underneath the groups
        path_lines = []
        for key in ("llama_bat", "openwebui_bat", "comfy_bat"):
            value = self.cfg.get(key, "")
            shown = value if value else DEFAULT_CONFIG.get(key, "")
            if len(shown) > 88:
                shown = "…" + shown[-87:]
            label = {"llama_bat": "llama Path", "openwebui_bat": "OpenWebUI Path",
                     "comfy_bat": "ComfyUI Path"}[key]
            path_lines.append(f"{label:<14} {shown}")
        if web_on:
            # list every LAN address (192.168.x.x first) so a phone can use
            # the one on its own network
            for u in web_lan_urls()[:3]:
                path_lines.append(f"{'Webpage':<14} {u}")
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, group_y + 6, anchor="nw",
            text="\n".join(path_lines),
            font=("Consolas", 8), fill=colors["muted"], justify="left",
        )
        # Commands and hotkeys side by side, one entry per line
        cy = group_y + 76
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, cy, anchor="nw",
            text=("Commands:\n"
                  "· status\n"
                  "· start llama | openwebui | comfy | all\n"
                  "· stop llama | openwebui | comfy | all\n"
                  "· killall · clear · theme\n"
                  "· double-click any text on the window to copy it"),
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN + 260, cy, anchor="nw",
            text=("Hotkeys:\n"
                  "· F1 llama server\n"
                  "· F2 OpenWebUI\n"
                  "· F3 LLM stack\n"
                  "· F4 ComfyUI\n"
                  "· F5 everything\n"
                  "· F6 restart launcher"),
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )
        # Credits (with a blank line of space above them)
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, 640, anchor="nw",
            text="Credits",
            font=("Segoe UI", 9, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, 658, anchor="nw",
            text="· Clanker\n· Clanker Supervisor: Hylke",
            font=("Segoe UI", 9), fill=colors["muted"], justify="left",
        )


    def set_extra_tab(self, tab):
        if tab == self.extra_tab:
            return
        self.extra_tab = tab
        self.log_menu_open = False
        self.theme_menu_open = False
        self.zoom_path = None
        self.zoom_from = None
        self.draw_ui()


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
            # the theme colors switch only once the fade-to-black is fully
            # opaque (see _matrix_frame); persist the pick now WITHOUT applying
            # it, save_theme() would set theme_name immediately and switch mid-fade
            self.start_matrix_egg()
            self._matrix_pending_theme = "matrix"
            self.cfg["theme"] = nxt
            save_user_config(self.cfg)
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
            # opaque (see _matrix_frame); save_theme(name) would apply it at once
            self.start_matrix_egg()
            self._matrix_pending_theme = "matrix"
            self.cfg["theme"] = name
            save_user_config(self.cfg)
        else:
            self._matrix_pending_theme = None
            self.theme_name = name
            self.save_theme()
            self.apply_window_alpha()
            self.draw_ui()

    # ----- Matrix theme easter egg -----


    def tool_progress(self, title, step, value):
        """Show the shared loading popup for a tool run (via the event queue,
        so worker threads never touch Tk directly)."""
        self.progress_visible = True
        self.progress_title = title
        self.progress_step = step
        self.progress_value = max(0.0, min(1.0, value))
        self._popup_hiding = False
        if self._progress_hide_id is not None:
            try:
                self.root.after_cancel(self._progress_hide_id)
            except Exception:
                pass
            self._progress_hide_id = None
        try:
            self.ensure_popup()
        except Exception:
            pass
        self.place_popup()
        self.animate_popup(1.0)
        self.refresh_popup()


    def tool_progress_done(self, message):
        self.progress_value = 1.0
        self.progress_step = message
        self.refresh_popup()
        self._progress_hide_id = self.safe_after(4000, self.hide_progress)


    def set_tools_tab(self, tab):
        if tab == self.tools_tab:
            return
        self.tools_tab = tab
        self.zoom_path = None
        self.zoom_from = None
        self.draw_ui()


    def browse_path(self, key, filetypes):
        """Settings path row: pick a .bat file for a config key,
        persist it to User_config.txt and apply it right away."""
        try:
            from tkinter import filedialog
        except Exception:
            return
        current = self.cfg.get(key) or DEFAULT_CONFIG.get(key, "")
        path = filedialog.askopenfilename(
            title=f"Select {key}",
            initialfile=current or None,
            filetypes=[(filetypes[0], filetypes[1]), ("All files", "*.*")],
        )
        if not path:
            return
        self.cfg[key] = path
        save_user_config(self.cfg)
        self._apply_config_paths()
        self.emit_log(f"{key} = {path}")
        self.draw_ui()

    def handle_drop(self, paths):
        """Files/folders dropped onto the window (Windows WM_DROPFILES, routed
        here via the event queue as a list of paths): supported media files all
        load into the Data Viewer, a folder goes to the Image Extractor. Every
        dropped item that is not used is reported in the log AND in the status
        line of the tool tab."""
        self.zoom_path = None
        self.zoom_from = None
        if isinstance(paths, (str, bytes)):
            paths = [paths]
        files, folders, unused = [], [], []
        for raw in paths:
            p = Path(raw)
            if p.is_dir():
                folders.append(p)
            elif p.is_file():
                if p.suffix.lower() in MEDIA_EXTENSIONS:
                    files.append(p)
                else:
                    unused.append((p, "unsupported file type (PNG, JPEG, WebP, GIF, MP4 or MOV)"))
            else:
                unused.append((p, "path does not exist"))
        for p, reason in unused:
            self.emit_log(f"Drop not used: {p} ({reason})")
        if files:
            self._load_media_files([str(p) for p in files])
        if folders:
            self.extract_folder = str(folders[0])
            self.extract_status_text = "Folder selected (dropped)."
            self.extract_status_ok = None
            for extra in folders[1:]:
                self.emit_log(f"Drop not used: {extra} (only one folder at a time)")
                self._report_tool_status("extract", f"Not used: {extra.name} (one folder at a time)", ok=False)
        if files or folders:
            if not (self.panel_expanded and self.tools_panel_open):
                self.toggle_tools_panel()
            self.tools_tab = "data" if files else "extract"
            self.draw_ui()
        if files:
            self.emit_log(f"Loaded {len(files)} dropped file(s) into the Data Viewer")
            msg = f"Loaded {len(files)} file(s) from drop; use the dropdown to switch"
            data_unused = [(p, r) for p, r in unused if p.suffix.lower() not in MEDIA_EXTENSIONS or not p.is_file()]
            if data_unused:
                msg += " — not used: " + ", ".join(f"{p.name} ({r})" for p, r in data_unused)
            self._report_tool_status("data", msg, ok=True if not data_unused else None)
        if folders:
            self.emit_log(f"EXR folder set by drop: {folders[0]}")
            self._report_tool_status("extract", f"Folder dropped: {folders[0].name}", ok=True)
        if unused and not files:
            p, reason = unused[0]
            self._report_tool_status("data", f"Not used: {p.name} ({reason})", ok=False)
        if not files and not folders and not unused:
            self.emit_log("Drop not used: nothing was dropped")


    def _report_tool_status(self, tab, message, ok=None):
        if tab == "extract":
            self.extract_status_text = message
            self.extract_status_ok = ok
        else:
            self.data_status_text = message
            self.data_status_ok = ok
        if self.panel_expanded and self.tools_panel_open:
            self.draw_ui()


    def _load_media_files(self, paths):
        for p in paths:
            if p not in self.media_files:
                self.media_files.append(p)
        if paths:
            self._select_media_file(paths[0])


    def _select_media_file(self, path):
        if path not in self.media_files:
            self.media_files.append(path)
        self.media_index = self.media_files.index(path)
        self.last_media = path
        self.zoom_path = None
        self.zoom_from = None
        cached = self.meta_cache.get(path)
        if cached is not None:
            self.last_meta_lines = cached
        else:
            self.last_meta_lines = []
            self.emit_log(f"Reading metadata from {Path(path).name}…")
            threading.Thread(target=self._meta_worker, args=(path,), daemon=True).start()
        if self.panel_expanded and self.tools_panel_open and self.tools_tab == "data":
            self.draw_ui()


    def toggle_media_menu(self):
        if not self.media_files:
            return
        self.media_menu_open = not self.media_menu_open
        self.log_menu_open = False
        self.theme_menu_open = False
        self.draw_ui()


    def on_media_selection(self, path):
        self.media_menu_open = False
        self._select_media_file(path)


    def _preview_photo(self, path, fit_w, fit_h):
        """Thumbnail PhotoImage for a media file, cached per (path, size).
        PNG/GIF load natively (Tk 8.6), JPEG/WebP/BMP via PIL when installed,
        videos and failures return None (no preview tile)."""
        key = (path, fit_w, fit_h)
        if key in self._photo_cache:
            return self._photo_cache[key]
        photo = None
        suffix = Path(path).suffix.lower()
        try:
            if suffix in (".png", ".gif"):
                img = tk.PhotoImage(file=path)
                factor = max(1, math.ceil(max(img.width() / fit_w, img.height() / fit_h)))
                if factor > 1:
                    img = img.subsample(factor, factor)
                photo = img
            elif suffix in (".jpg", ".jpeg", ".webp", ".bmp"):
                from PIL import Image, ImageTk
                im = Image.open(path)
                im.thumbnail((fit_w, fit_h))
                photo = ImageTk.PhotoImage(im)
        except Exception:
            photo = None
        if len(self._photo_cache) > 60:
            self._photo_cache.clear()
        self._photo_cache[key] = photo
        return photo


    def _draw_extract_grid(self, colors, panel_x):
        """Scrollable grid (3 thumbnails per row) with the PNGs of the latest
        extraction run, below the status line of the Image Extractor tab."""
        gx, gy, gw, gh = panel_x + PANEL_MARGIN, 290, PANEL_CONTENT_WIDTH, PANEL_CONTENT_BOTTOM - 290
        self.canvas.delete("zoom_overlay")
        draw_rounded(
            self.canvas, gx, gy, gw, gh, 12,
            fill=colors["log"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
            tags=("extract_grid",),
        )
        pngs = list(self.extract_pngs)
        zoom = self.zoom_path if self.zoom_from == "extract" else None
        if zoom is not None and zoom not in pngs:
            zoom = self.zoom_path = self.zoom_from = None
        if zoom is not None:
            self._grid_rect = None
            self._draw_zoom_overlay(colors, panel_x, zoom)
            return
        self._grid_rect = (gx, gy, gx + gw, gy + gh) if pngs else None
        if not pngs:
            self._grid_tiles = []
            self.canvas.create_text(
                gx + gw / 2, gy + gh / 2,
                text="No PNGs yet — select a folder and run Extract",
                font=("Segoe UI", 9), fill=colors["muted"], tags=("extract_grid",),
            )
            return
        # The tiles live on their own embedded canvas: the widget clips them
        # at the container edge, so partially visible tiles are cut off exactly
        # at the border, never drawn outside it and never hidden entirely.
        # The scrollbar is the same themed one the log boxes use.
        tx, ty, tw, th, sx, sy, sw, sh = self._inset_text_sb(gx, gy, gw, gh)
        self.grid_canvas = tk.Canvas(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0,
            bg=colors["log"], width=tw, height=th,
        )
        self._grid_win = self.canvas.create_window(
            tx, ty, anchor="nw", width=tw, height=th, window=self.grid_canvas,
        )
        self.grid_scrollbar, self._grid_sb_win = self.add_themed_scrollbar(
            self.grid_canvas, sx, sy, sw, sh, colors,
        )
        self.grid_canvas.bind("<MouseWheel>", self._grid_wheel)
        self.grid_canvas.bind("<Button-4>", lambda e: self._grid_wheel(e, 120))
        self.grid_canvas.bind("<Button-5>", lambda e: self._grid_wheel(e, -120))
        self.grid_canvas.bind("<Button-1>", self._grid_click)
        thumb, pitch_x, pitch_y, cols = 152, 162, 168, 3
        rows = math.ceil(len(pngs) / cols)
        self._grid_photos = []
        self._grid_tiles = []
        for idx, path in enumerate(pngs):
            col, row = idx % cols, idx // cols
            x, y = 8 + col * pitch_x, 8 + row * pitch_y
            self._grid_tiles.append((str(path), x, y, thumb))
            draw_rounded(
                self.grid_canvas, x, y, thumb, thumb, 8,
                fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
            )
            photo = self._preview_photo(str(path), thumb - 8, thumb - 8)
            if photo is not None:
                self._grid_photos.append(photo)  # keep a reference so Tk does not GC it
                self.grid_canvas.create_image(x + thumb / 2, y + thumb / 2, image=photo)
            else:
                self.grid_canvas.create_text(
                    x + thumb / 2, y + thumb / 2, text="?",
                    font=("Segoe UI", 12, "bold"), fill=colors["muted"],
                )
        self._grid_content_h = rows * pitch_y
        self.grid_canvas.configure(scrollregion=(0, 0, tw, rows * pitch_y))


    def _refresh_extract_grid(self):
        """Rebuild only the extractor grid viewport (streaming PNG updates),
        without tearing down the whole UI on every finished image."""
        if not (self.panel_expanded and self.tools_panel_open and self.tools_tab == "extract"):
            return
        if getattr(self, "grid_canvas", None) is not None:
            try:
                if self._grid_win is not None:
                    self.canvas.delete(self._grid_win)
            except Exception:
                pass
            self._grid_win = None
            try:
                self.grid_canvas.destroy()
            except Exception:
                pass
            self.grid_canvas = None
        if self.grid_scrollbar is not None:
            try:
                self.grid_scrollbar.destroy()
            except Exception:
                pass
            self.scrollbars = [b for b in self.scrollbars if b is not self.grid_scrollbar]
            self.grid_scrollbar = None
            self._grid_sb_win = None
        self._grid_photos = []
        self.canvas.delete("extract_grid")
        self._draw_extract_grid(self.theme(), WINDOW_WIDTH)


    def _grid_click(self, event):
        """Click a thumbnail in the extractor grid: zoom it to fill the panel."""
        if self.zoom_path is not None:
            return
        tiles = getattr(self, "_grid_tiles", None) or []
        if not tiles or self.grid_canvas is None:
            return
        scroll_px = self.grid_canvas.yview()[0] * self._grid_content_h
        ex, ey = event.x, event.y + scroll_px
        for path, x, y, thumb in tiles:
            if x <= ex <= x + thumb and y <= ey <= y + thumb:
                self.zoom_path = path
                self.zoom_from = "extract"
                self.draw_ui()
                return


    def _draw_zoom_overlay(self, colors, panel_x, path):
        """One extracted PNG zoomed to fill the whole side panel; any click
        (handled in on_canvas_press) minimizes it back to the grid."""
        self.canvas.delete("zoom_overlay")
        window_width = self.current_window_width()
        self.canvas.create_rectangle(
            panel_x, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="", tags=("zoom_overlay",),
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, 40, anchor="nw",
            text=Path(path).name, font=("Segoe UI", 12, "bold"),
            fill=colors["fg"], tags=("zoom_overlay",),
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, 64, anchor="nw",
            text="scroll or ← → to browse  •  click anywhere to go back",
            font=("Segoe UI", 9),
            fill=colors["muted"], tags=("zoom_overlay",),
        )
        avail_w, avail_h = PANEL_CONTENT_WIDTH - 32, WINDOW_HEIGHT - 160
        cx = panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH / 2
        cy = 96 + avail_h / 2
        photo = self._preview_photo(path, avail_w, avail_h)
        self._zoom_photo = photo  # keep a reference so Tk does not GC it
        if photo is not None:
            self.canvas.create_image(cx, cy, image=photo, tags=("zoom_overlay",))
        else:
            self.canvas.create_text(
                cx, cy, text="no preview", font=("Segoe UI", 10),
                fill=colors["muted"], tags=("zoom_overlay",),
            )


    def _grid_wheel(self, event, delta=None):
        d = delta if delta is not None else getattr(event, "delta", 0)
        if d:
            self.grid_canvas.yview_scroll(-84 if d > 0 else 84, "units")
        return "break"


    def on_canvas_wheel(self, event, delta=None):
        """Mouse wheel: when zoomed, cycles through images; otherwise scrolls
        the extractor thumbnail grid."""
        d = delta if delta is not None else getattr(event, "delta", 0)
        if not d:
            return
        # When zoomed, scroll wheel cycles through images
        if getattr(self, "zoom_path", None) is not None:
            self._zoom_navigate(-1 if d > 0 else 1)
            return "break"
        rect = getattr(self, "_grid_rect", None)
        if (rect is not None and self.panel_expanded and self.tools_panel_open
                and self.tools_tab == "extract"
                and rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]):
            grid = getattr(self, "grid_canvas", None)
            if grid is not None:
                grid.yview_scroll(-84 if d > 0 else 84, "units")


    def draw_tools_panel(self, colors, live_content):
        """Side panel for the two extraction tools; drawn in the same place as
        the Extra's panel (only one of them is open at a time)."""
        window_width = self.current_window_width()
        panel_x = WINDOW_WIDTH
        self.canvas.create_rectangle(
            panel_x, 0, window_width, WINDOW_HEIGHT,
            fill=colors["bg"], outline="",
        )
        self.canvas.create_line(
            panel_x, 24, panel_x, WINDOW_HEIGHT - 24,
            fill=colors["border"], width=1,
        )
        self.canvas.create_text(
            panel_x + OUTER_MARGIN, OUTER_MARGIN, text="Tools", anchor="nw",
            font=("Segoe UI", 25, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + OUTER_MARGIN + 2, 58, anchor="nw",
            text="Data Viewer | Image Extractor",
            font=("Segoe UI", 9, "bold"), fill=colors["muted"],
        )
        self.tab_buttons["data"] = self.add_button(
            panel_x + PANEL_MARGIN, PANEL_TAB_TOP, 250, 34, "Data Viewer",
            lambda: self.set_tools_tab("data"),
            "launch" if self.tools_tab == "data" else "ghost",
            ("Segoe UI", 9, "bold"),
            hint="Read the AI metadata from an image or video file",
        )
        self.tab_buttons["extract"] = self.add_button(
            panel_x + PANEL_MARGIN + 270, PANEL_TAB_TOP, 250, 34, "Image Extractor",
            lambda: self.set_tools_tab("extract"),
            "launch" if self.tools_tab == "extract" else "ghost",
            ("Segoe UI", 9, "bold"),
            hint="Convert a folder of .exr files to PNGs",
        )
        # divider under the tab row, same as in the Extra's panel
        self.canvas.create_line(
            panel_x + PANEL_MARGIN, PANEL_TAB_TOP + 42, panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH, PANEL_TAB_TOP + 42,
            fill=colors["border"], width=1,
        )

        if self.tools_tab == "data":
            self.draw_data_viewer_tab(colors, panel_x)
        else:
            self.draw_image_extractor_tab(colors, panel_x)


    def draw_data_viewer_tab(self, colors, panel_x):
        """Data Viewer: drop or browse media files; shows the AI generation
        metadata of the selected file, with a preview image to the right of
        the text. The results box bottom lines up with the Launcher Activity
        log box on the main panel (306+366 = 672)."""
        box_y = 142
        draw_rounded(
            self.canvas, panel_x + PANEL_MARGIN, box_y, PANEL_CONTENT_WIDTH, 120, 12,
            fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1, dash=(4, 4),
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN + 24, box_y + 16, anchor="nw",
            text="Data Viewer: drop file(s) here, or browse (PNG / JPEG / WebP / GIF / MP4 / MOV)",
            font=("Segoe UI", 9, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN + 24, box_y + 36, anchor="nw",
            text="Shows the AI generation metadata of the selected file; its preview sits right of the text.",
            font=("Segoe UI", 9), fill=colors["muted"],
        )
        self.add_button(
            panel_x + PANEL_MARGIN + 24, box_y + 62, 150, 34, "Browse file…",
            self.browse_media_file, "secondary", ("Segoe UI", 9, "bold"),
            hint="Pick a media file to read its metadata (adds it to the dropdown)",
        )
        # file dropdown: all dropped/browsed files, switch between them here
        current_name = Path(self.last_media).name if self.last_media else "no file selected yet"
        if len(current_name) > 32:
            current_name = current_name[:31] + "…"
        self.media_dropdown_button = self.add_button(
            panel_x + PANEL_MARGIN + 186, box_y + 62, PANEL_CONTENT_WIDTH - 186 - 12, 34,
            f"{current_name}  {'▴' if self.media_menu_open else '▾'}",
            self.toggle_media_menu,
            "ghost",
            ("Segoe UI", 9, "bold"),
            hint="Switch between the loaded files (drop several at once to fill this list)",
        )
        if not self.media_files:
            self.media_dropdown_button.update(enabled=False)
        # status line for drop feedback (unused drops are logged as well)
        if self.data_status_ok is True:
            status_color = colors["running"]
        elif self.data_status_ok is False:
            status_color = colors["error"]
        else:
            status_color = colors["muted"]
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, box_y + 134, anchor="w",
            text=self.data_status_text or "Idle.",
            font=("Segoe UI", 10, "bold"), fill=status_color,
        )
        # results box: metadata text on the left, preview image on the right
        res_y, res_h = 290, PANEL_CONTENT_BOTTOM - 290
        draw_rounded(
            self.canvas, panel_x + PANEL_MARGIN, res_y, PANEL_CONTENT_WIDTH, res_h, 12,
            fill=colors["log"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
        )
        text_x, text_y, text_w, text_h = panel_x + PANEL_MARGIN + 8, res_y + 8, 320, res_h - 16
        self.meta_text = tk.Text(
            self.canvas,
            relief="flat", bd=0, highlightthickness=0, wrap="word",
            font=("Consolas", 9), state="disabled", cursor="arrow",
            bg=colors["log"], fg=colors["fg"], insertbackground=colors["fg"],
            selectbackground=colors["accent"], selectforeground=colors["white"],
        )
        self._meta_win = self.canvas.create_window(
            text_x, text_y, anchor="nw", width=text_w, height=text_h,
            window=self.meta_text,
        )
        self.meta_scrollbar, self._meta_sb_win = self.add_themed_scrollbar(
            self.meta_text, text_x + text_w + 4, text_y, 12, text_h, colors,
        )
        # preview tile to the right of the metadata text
        self._draw_preview_tile(colors, panel_x, text_x, text_w, res_y, res_h)
        # the file dropdown menu (a real window item, like the log menu)
        if self.media_menu_open and self.media_files:
            menu_x, menu_y, menu_w = panel_x + PANEL_MARGIN + 186, box_y + 104, PANEL_CONTENT_WIDTH - 186 - 12
            menu = tk.Frame(
                self.canvas,
                bg=colors["panel"],
                bd=1,
                highlightthickness=1,
                highlightbackground=colors["border"],
            )
            for path in self.media_files:
                selected = path == self.last_media
                marker = "●  " if selected else "    "
                entry = tk.Button(
                    menu,
                    text=f"{marker}{Path(path).name}",
                    anchor="w",
                    relief="flat",
                    bd=0,
                    padx=10,
                    bg=colors["launch"] if selected else colors["panel"],
                    fg=colors["launch_fg"] if selected else colors["fg"],
                    activebackground=colors["launch_hover"],
                    activeforeground=colors["fg"],
                    font=("Segoe UI", 9, "bold"),
                    command=lambda p=path: self.on_media_selection(p),
                )
                entry.pack(fill="x", padx=6, pady=2)
            menu.update_idletasks()
            menu_h = menu.winfo_reqheight()
            self._media_menu_rect = (menu_x, menu_y, menu_x + menu_w, menu_y + menu_h)
            self.media_menu = menu
            self._media_win = self.canvas.create_window(
                menu_x, menu_y, anchor="nw",
                width=menu_w, height=menu_h,
                window=menu, tags=("media_menu",),
            )
            self.canvas.tag_raise("media_menu")
        else:
            self._media_menu_rect = None
        self.meta_text.configure(state="normal")
        if self.last_meta_lines:
            self.meta_text.insert("1.0", "\n".join(self.last_meta_lines) + "\n")
        else:
            self.meta_text.insert(
                "1.0",
                "No media file loaded yet.\nDrop a media file on the box above (or use Browse) "
                "to read its embedded AI metadata (prompts, seed, checkpoint, LoRAs, CFG, size) here.",
            )
        self.meta_text.configure(state="disabled")
        self.meta_text.see("end")
        # zoomed preview covers the whole panel until any click
        if self.zoom_path is not None and self.zoom_from == "data":
            self._draw_zoom_overlay(colors, panel_x, self.zoom_path)
            # embedded widget windows render above canvas items, so the
            # results text + file dropdown must be hidden while zoomed
            for attr in ("_meta_win", "_media_win"):
                win_id = getattr(self, attr, None)
                if win_id is not None:
                    try:
                        self.canvas.itemconfigure(win_id, state="hidden")
                    except Exception:
                        pass


    def _draw_preview_tile(self, colors, panel_x, text_x, text_w, res_y, res_h):
        """Preview tile right of the metadata text in the Data Viewer. Its own
        method so it can be redrawn alone when new metadata arrives."""
        pv_x, pv_y = text_x + text_w + 20, res_y + 8
        pv_w, pv_h = panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH - 8 - pv_x, res_h - 16
        self._preview_rect = (pv_x, pv_y, pv_x + pv_w, pv_y + pv_h)
        draw_rounded(
            self.canvas, pv_x, pv_y, pv_w, pv_h, 12,
            fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1,
            tags=("preview",),
        )
        self._preview_img = None
        if self.last_media:
            photo = self._preview_photo(self.last_media, pv_w - 16, pv_h - 16)
            if photo is not None:
                self._preview_img = photo  # keep a reference so Tk does not GC it
                self.canvas.create_image(
                    pv_x + pv_w / 2, pv_y + pv_h / 2, image=photo, tags=("preview",),
                )
            else:
                # videos and unreadable files get no preview tile
                self.canvas.create_text(
                    pv_x + pv_w / 2, pv_y + pv_h / 2,
                    text="no preview", font=("Segoe UI", 8),
                    fill=colors["muted"], justify="center", width=pv_w - 16,
                    tags=("preview",),
                )
        else:
            self._preview_rect = None


    def _refresh_data_viewer(self):
        """Update only the Data Viewer results text + preview tile when a
        file's metadata finishes reading (no full draw_ui per file)."""
        if not (self.panel_expanded and self.tools_panel_open and self.tools_tab == "data"):
            return
        if self.meta_text is not None:
            try:
                self.meta_text.configure(state="normal")
                self.meta_text.delete("1.0", "end")
                if self.last_meta_lines:
                    self.meta_text.insert("1.0", "\n".join(self.last_meta_lines) + "\n")
                else:
                    self.meta_text.insert(
                        "1.0",
                        "No media file loaded yet.\nDrop a media file on the box above (or use Browse) "
                        "to read its embedded AI metadata (prompts, seed, checkpoint, LoRAs, CFG, size) here.",
                    )
                self.meta_text.configure(state="disabled")
                self.meta_text.see("end")
            except Exception:
                pass
        if self.zoom_path is None:
            self.canvas.delete("preview")
            res_y, res_h = 290, PANEL_CONTENT_BOTTOM - 290
            text_x = WINDOW_WIDTH + PANEL_MARGIN + 8
            self._draw_preview_tile(self.theme(), WINDOW_WIDTH, text_x, 320, res_y, res_h)


    def browse_media_file(self):
        try:
            from tkinter import filedialog
        except Exception:
            return
        path = filedialog.askopenfilename(
            title="Pick a media file",
            filetypes=[
                ("Media files", "*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.mov"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        self._load_media_files([path])
        self._report_tool_status("data", f"Loaded {Path(path).name}", ok=True)
        if not (self.panel_expanded and self.tools_panel_open):
            self.toggle_tools_panel()
            self.tools_tab = "data"
            self.draw_ui()


    def _meta_worker(self, path):
        self.events.put(("tool_progress", "Reading media metadata", Path(path).name, 0.05))
        try:
            lines = summarize_media_lines(path)
        except Exception as exc:
            lines = [f"ERROR: {exc}"]
        self.events.put(("tool_meta", path, lines))
        self.events.put(("tool_progress", "Reading media metadata", "done", 1.0))
        self.events.put(("tool_done",))


    def draw_image_extractor_tab(self, colors, panel_x):
        """Image Extractor: drop or browse a folder of .exr files; Extract
        converts them all to PNGs in IMG_outputs\\# and reports Success/Failed.
        Progress goes to the Launcher Activity live tail (no own log box here)."""
        box_y = 142
        draw_rounded(
            self.canvas, panel_x + PANEL_MARGIN, box_y, PANEL_CONTENT_WIDTH, 140, 12,
            fill=colors["panel"], outline=colors["border"], outline2=colors.get("border_stops") or colors.get("border2"), width=1, dash=(4, 4),
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN + 24, box_y + 16, anchor="nw",
            text="Image Extractor: drop a folder of .exr files here, or browse",
            font=("Segoe UI", 9, "bold"), fill=colors["fg"],
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN + 24, box_y + 36, anchor="nw",
            text="Works with CorridorKey Straight FG exports (RGBA, straight alpha).\nOutput: 16-bit sRGB PNGs with alpha preserved.",
            font=("Segoe UI", 8), fill=colors["muted"],
        )
        self.add_button(
            panel_x + PANEL_MARGIN + 24, box_y + 82, 150, 34, "Browse folder…",
            self.browse_extract_folder, "secondary", ("Segoe UI", 9, "bold"),
            hint="Pick a folder with .exr files",
        )
        self.canvas.create_text(
            panel_x + PANEL_MARGIN + 186, box_y + 99, anchor="w",
            text=str(self.extract_folder) if self.extract_folder else "no folder selected yet",
            font=("Segoe UI", 9),
            fill=colors["fg"] if self.extract_folder else colors["muted"],
        )
        extract_button = self.add_button(
            panel_x + PANEL_MARGIN + PANEL_CONTENT_WIDTH - 12 - 144, box_y + 82, 144, 34, "Extract",
            self.run_exr_extraction, "secondary", ("Segoe UI", 9, "bold"),
            hint="Convert all .exr files in the folder to 16-bit sRGB PNGs",
        )
        if self._extract_running or not self.extract_folder:
            extract_button.update(enabled=False)
        # status line, styled like the service status text
        if self.extract_status_ok is True:
            status_color = colors["running"]
        elif self.extract_status_ok is False:
            status_color = colors["error"]
        else:
            status_color = colors["muted"]
        self.canvas.create_text(
            panel_x + PANEL_MARGIN, box_y + 154, anchor="w",
            text=self.extract_status_text or "Idle.",
            font=("Segoe UI", 10, "bold"), fill=status_color,
        )
        # scrollable grid with the PNGs of the latest extraction run
        self._draw_extract_grid(colors, panel_x)
    def browse_extract_folder(self):
        try:
            from tkinter import filedialog
        except Exception:
            return
        folder = filedialog.askdirectory(title="Pick a folder with .exr files")
        if not folder:
            return
        self.extract_folder = folder
        self.extract_status_text = "Folder selected."
        self.extract_status_ok = None
        if self.panel_expanded and self.tools_panel_open:
            self.draw_ui()


    def run_exr_extraction(self):
        if self._extract_running or not self.extract_folder:
            return
        folder = self.extract_folder
        exr_files = list_exr_files(folder)
        if not exr_files:
            self.extract_status_text = "Failed: no .exr files in the selected folder."
            self.extract_status_ok = False
            self.extract_lines = [f"No .exr files found in {folder}"]
            self.emit_log("EXR extraction failed: no .exr files in the selected folder.")
            if self.panel_expanded and self.tools_panel_open:
                self.draw_ui()
            return
        self._extract_running = True
        self.extract_status_text = "Extracting…"
        self.extract_status_ok = None
        self.extract_lines = []
        self.extract_pngs = []
        if self.panel_expanded and self.tools_panel_open:
            self.draw_ui()
        self.emit_log(f"Extracting {len(exr_files)} EXR file(s) from {folder}…")
        threading.Thread(
            target=self._extract_worker, args=(folder, exr_files), daemon=True,
        ).start()


    def _extract_worker(self, folder, exr_files):
        try:
            batch_dir = next_batch_dir(IMG_OUTPUTS_ROOT)
        except Exception as exc:
            self.events.put(("extract_done", f"Failed: cannot create output folder ({exc})", False, [f"ERROR: {exc}"], []))
            self.events.put(("tool_done",))
            self.emit_log(f"EXR extraction failed: {exc}")
            return
        total = len(exr_files)
        done = failed = 0
        lines = [f"Output folder: {batch_dir}"]
        pngs = []
        import time as _time
        last_progress = 0.0
        for src in exr_files:
            # Yield the GIL so the UI thread stays responsive during extraction
            _time.sleep(0.005)
            done += 1
            dst = batch_dir / (src.stem + ".png")
            ok, err = extract_exr_file(src, dst)
            if ok:
                line = f"[OK] {src.name} -> {dst.name}"
                pngs.append(str(dst))
                self.events.put(("extract_png", str(dst)))
            else:
                failed += 1
                line = f"[FAILED] {src.name}: {err}"
            lines.append(line)
            self.emit_log(f"EXR {line}")
            # Throttle progress events to ~5/second instead of every file
            now = _time.monotonic()
            if now - last_progress >= 0.2 or done == total:
                last_progress = now
                self.events.put(("extract_progress", f"{done}/{total}: {src.name}", done / total))
        success = total - failed
        if failed == 0:
            text = f"Success: {success}/{total} PNGs saved to IMG_outputs\\{batch_dir.name}"
        else:
            text = f"Failed: {failed} of {total} could not be converted ({success} saved to IMG_outputs\\{batch_dir.name})"
        self.events.put(("extract_done", text, failed == 0, lines, pngs))
        self.events.put(("tool_done",))
        self.emit_log(("EXR extraction succeeded: " if failed == 0 else "EXR extraction finished with errors: ") + text)


