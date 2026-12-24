"""ui_widgets.py — canvas-drawn widget classes.
CanvasButton (rounded rect + text + optional SVG icon, with hover/press
states) and CanvasScrollbar (themed scrollbar drawn on the canvas)."""

import math
import random

try:
    import tkinter as tk
except Exception:
    tk = None

from launcher_config import *  # constants, config files, crash logger, helpers
from ui_themes import THEMES
from ui_draw import rounded_points, draw_rounded, svg_icon_photo


class CanvasButton:
    def __init__(self, app, x, y, width, height, text, command, role="secondary", font=None, radius=BUTTON_RADIUS, icon=None, icon_size=44, fg_override=None, outline_override=None, hint=None):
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
        self.hint = hint  # hover tooltip text
        self.text_dy = 0  # vertical nudge for glyphs that render off-center (×)
        self._applied_dy = 0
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

    def update(self, text=None, role=None, enabled=None, font=None, fg_override=None, text_dy=None):
        if fg_override is not None:
            self.fg_override = fg_override
        if text_dy is not None:
            self.text_dy = text_dy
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
        dy = getattr(self, "text_dy", 0)
        if dy != getattr(self, "_applied_dy", 0):
            self.canvas.coords(
                self.text_item, self.x + self.width / 2, self.y + self.height / 2 + dy,
            )
            self._applied_dy = dy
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
        # `first` ranges over 0..(1-span), so normalize it to 0..1 of the
        # travel for the thumb position; otherwise the thumb stops short
        # of the bottom of the trough
        denom = max(1.0 - span, 1e-9)
        top = self.y + travel * max(0.0, min(1.0, first / denom))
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
        first, last = self._view()
        span = max(0.0, min(1.0, last - first))
        fraction = (y - self._drag_offset - self.y) / travel
        fraction = max(0.0, min(1.0, fraction))
        try:
            # yview_moveto expects 0..(1-span), not 0..1
            self.text.yview_moveto(fraction * max(0.0, 1.0 - span))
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




