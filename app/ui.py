"""ui.py — backward-compatible re-export of the split UI modules.
The original 4000-line monolith was split into:
  ui_themes.py     — THEMES, THEME_ORDER, THEME_LABELS, theme_label
  ui_draw.py       — rounded_points, draw_rounded, SVG rasterizer
  ui_widgets.py    — CanvasButton, CanvasScrollbar
  ui_window.py     — WindowMixin (chrome, events, popups)
  ui_main_panel.py — MainPanelMixin (dashboard)
  ui_panels.py     — PanelsMixin (side panels, tools, matrix egg)

This module re-exports everything so existing imports
(`from ui import *`, `from ui import WindowMixin`) keep working,
including the launcher_config and tools_backend names the original
ui.py re-exported via its own star imports."""

from launcher_config import *  # re-export: original ui.py did this
from tools_backend import (summarize_media_lines, list_exr_files,
                          next_batch_dir, extract_exr_file)
from ui_themes import *  # THEMES, THEME_ORDER, THEME_LABELS, theme_label
from ui_draw import *  # rounded_points, draw_rounded, svg_icon_photo, etc.
from ui_widgets import *  # CanvasButton, CanvasScrollbar
from ui_window import WindowMixin
from ui_main_panel import MainPanelMixin
from ui_panels import PanelsMixin

# Re-export tkinter handles for code that does `from ui import *` then uses tk
try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None


__all__ = [n for n in dir() if not n.startswith("__")]
