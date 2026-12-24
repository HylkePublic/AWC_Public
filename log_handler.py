"""log_handler.py — LogHandlerMixin: the Launcher Activity log (live tail in
the main panel), the Log Viewer tail with error highlighting + pause,
log-source dropdown, the command input bar, and session log export/archive."""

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

from launcher_config import *  # constants, crash logger, shared helpers

class LogHandlerMixin:
    """Mixin: see AI_Launcher.py for the app-level overview."""

    def emit_log(self, message):
        self.events.put(("log", message))


    def emit_status(self, name, state):
        self.events.put(("status", name, state))


    def write_log(self, message):
        line = f"{time.strftime('%H:%M:%S')}  {message}\n"
        # keep the on-disk Launcher Activity log live (flushed per line) so the
        # webpage's Launcher activity view sees messages immediately
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with (LOG_DIR / "launcher-activity.log").open("a", encoding="utf-8") as handle:
                handle.write(line)
        except Exception:
            pass
        if self.log_text is None:
            # main panel not drawn yet (startup): buffer until it is
            self._log_buffer.append(line)
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", line)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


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
        if not self.panel_expanded or not self.log_panel_open or self.live_log_text is None:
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
            # the live lines are already on disk (write_log flushes per line);
            # only append the session-end marker here
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with (LOG_DIR / "launcher-activity.log").open("a", encoding="utf-8") as handle:
                handle.write(f"# Launcher Activity, session ended {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        except Exception:
            pass

    # ----- Resizable window (Settings toggle) -----


    def clear_input_placeholder(self, _event):
        if self.log_input is not None and self.log_input.get().strip() == INPUT_PLACEHOLDER:
            self.log_input.delete(0, "end")


    def handle_log_command(self):
        if self.log_input is None:
            return
        raw = self.log_input.get().strip()
        if raw and raw != INPUT_PLACEHOLDER:
            self.emit_log(f"> {raw}")
        self.log_input.delete(0, "end")
        self.log_input.insert(0, INPUT_PLACEHOLDER_PAD)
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

