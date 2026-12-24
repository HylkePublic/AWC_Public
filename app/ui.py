"""ui.py — the whole presentation layer of AI Workflow Center: color themes,
canvas widgets (rounded rects, buttons, scrollbar), the stdlib SVG icon
rasterizer, the progress popup, the main panel (draw_ui), the two side
panels (Extra's and Tools) and the matrix easter egg. LauncherApp in
AI_Launcher.py combines the mixins defined here."""

"""launcher_config.py — paths, constants, version string, changelog, crash logging
and log archiving for AI Workflow Center, plus the small shared helpers
(color blending, uptime formatting, process creation flags).
Imported (star) by every other launcher module."""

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


# Paths and folder layout
from launcher_config import *  # constants, config files, crash logger, helpers
from tools_backend import (summarize_media_lines, list_exr_files,
                          next_batch_dir, extract_exr_file)

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None


THEMES = {
    # Dark: graphite with a subtle blue tint (less blue than the old dark blue)
    "dark": {
        "bg": "#14161B",
        "panel": "#1C2027",
        "log": "#0F1116",
        "glow": "#363C48",
        "fg": "#F2F4F8",
        "muted": "#96A0B4",
        "accent": "#8FA0C0",
        "launch": "#232833",
        "launch_hover": "#2D3442",
        "launch_fg": "#FFFFFF",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#20242D",
        "button_hover": "#2A303C",
        "border": "#2E3542",
        "running": "#42D39A",
        "starting": "#F2C14E",
        "error": "#FF7070",
        "danger": "#7E2F2F",
        "danger_hover": "#9A3B3B",
        "white": "#FFFFFF",
        "input_bg": "#0C0E13",
    },
    # Light theme: light blue accent as the counter-theme to the dark one. No pure
    # white. (The window itself stays opaque so drag & drop keeps working.)
    "light": {
        "bg": "#B7D2EF",
        "panel": "#CFE1F8",
        "log": "#C0D8F4",
        "glow": "#8FB8EA",
        "fg": "#12233A",
        "muted": "#4A6486",
        "accent": "#2F66D0",
        "launch": "#9DBDE9",
        "launch_hover": "#8FB2E4",
        "launch_fg": "#12233A",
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
    # Medieval: dark brown with warm amber accents
    "medieval": {
        "bg": "#1A120B",
        "panel": "#2A1D12",
        "log": "#140D07",
        "glow": "#5A3A1A",
        "fg": "#F0E2CC",
        "muted": "#A98F6F",
        "accent": "#D08A3E",
        "launch": "#3A2412",
        "launch_hover": "#54331A",
        "launch_fg": "#FFFFFF",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#2E2013",
        "button_hover": "#3E2C1A",
        "border": "#4A3520",
        "running": "#7BC96F",
        "starting": "#E0A84E",
        "error": "#FF7070",
        "danger": "#7E2F2F",
        "danger_hover": "#9A3B3B",
        "white": "#FFFFFF",
        "input_bg": "#120B06",
        "alpha": 0.97,
    },
    # Bloodmoon: darker, more saturated blood red with pale rose text
    "bloodmoon": {
        "bg": "#120409",
        "panel": "#1C070F",
        "log": "#0D0306",
        "glow": "#4A1019",
        "fg": "#F8D8DC",
        "muted": "#B07880",
        "accent": "#F0304E",
        "launch": "#2A0A12",
        "launch_hover": "#430F1D",
        "launch_fg": "#FFFFFF",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#220810",
        "button_hover": "#300B18",
        "border": "#3A0E18",
        "running": "#6FCF97",
        "starting": "#E8A34E",
        "error": "#FF5050",
        "danger": "#6E2428",
        "danger_hover": "#8A2E33",
        "white": "#FFFFFF",
        "input_bg": "#0A0205",
        "alpha": 0.97,
    },
    # Voilet Respawn: dark purple with a violet accent
    "voilet_respawn": {
        "bg": "#0E0918",
        "panel": "#191029",
        "log": "#0A0613",
        "glow": "#332052",
        "fg": "#EAE3FA",
        "muted": "#9C8CC4",
        "accent": "#A06BFF",
        "launch": "#241543",
        "launch_hover": "#33205E",
        "launch_fg": "#FFFFFF",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#1B1233",
        "button_hover": "#271A47",
        "border": "#382763",
        "running": "#5CE8A4",
        "starting": "#E8C15A",
        "error": "#FF6B81",
        "danger": "#5E2440",
        "danger_hover": "#7A2E55",
        "white": "#FFFFFF",
        "input_bg": "#090512",
        "alpha": 0.97,
    },
    # Galaxy: one smooth multi-colour vertical gradient background (bg_stops,
    # drawn in draw_ui), gradient container borders (border2), no glow blobs
    # Matrix: pure black with terminal green
    "matrix": {
        "bg": "#000000",
        "panel": "#031007",
        "log": "#010A03",
        "glow": "#0A3D16",
        "fg": "#7CFF9E",
        "muted": "#3E9E58",
        "accent": "#22FF66",
        "launch": "#062B10",
        "launch_hover": "#0A4218",
        "launch_fg": "#FFFFFF",
        "gold": "#fcc602",
        "gold_hover": "#e0b002",
        "gold_fg": "#171204",
        "button": "#04180A",
        "button_hover": "#07240F",
        "border": "#0F5522",
        "running": "#39FF6E",
        "starting": "#D4FF4E",
        "error": "#FF5555",
        "danger": "#5A1F1F",
        "danger_hover": "#7A2A2A",
        "white": "#EFFFF2",
        "input_bg": "#000800",
        "alpha": 0.97,
    },
}


# Theme cycle order used by the settings theme button.
THEME_ORDER = ("dark", "light", "medieval", "bloodmoon", "voilet_respawn", "matrix")


# Display labels for the theme dropdown and the theme button.
THEME_LABELS = {
    "dark": "Dark",
    "light": "Light",
    "medieval": "Medieval",
    "bloodmoon": "Bloodmoon",
    "voilet_respawn": "Voilet Respawn",
    "matrix": "Matrix",
}



def theme_label(name):
    return THEME_LABELS.get(name, name)










try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None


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



def draw_rounded(canvas, x, y, box_width, box_height, radius, outline2=None, **kwargs):
    # gradient border (Galaxy): outline2 may be a single colour or a tuple/list
    # of border gradient colours. The box is filled once without a border, then
    # a few thin concentric 1px outlines in the gradient colours are drawn
    # (outermost first), giving a slim multi-colour edge like the webpage's
    stops = None
    if outline2 and kwargs.get("outline"):
        if isinstance(outline2, (tuple, list)):
            stops = [c for c in outline2 if c] + [kwargs["outline"]]
        else:
            stops = [outline2, kwargs["outline"]]
    if stops and len(stops) >= 2:
        tags = kwargs.get("tags")
        filled = dict(kwargs)
        filled["outline"] = ""
        canvas.create_polygon(
            rounded_points(x, y, box_width, box_height, radius),
            smooth=True, splinesteps=24, **filled,
        )
        passes = min(len(stops), 2)  # thin: at most 2px of gradient border
        for j in range(passes):
            inset = j
            extra = {"tags": tags} if tags else {}
            canvas.create_polygon(
                rounded_points(x + inset, y + inset, box_width - 2 * inset,
                               box_height - 2 * inset, max(1, radius - inset)),
                smooth=True, splinesteps=24, fill="",
                outline=stops[j], width=1, **extra,
            )
        return None
    return canvas.create_polygon(
        rounded_points(x, y, box_width, box_height, radius),
        smooth=True,
        splinesteps=24,
        **kwargs,
    )



def _mat_mul(m1, m2):
    """Compose two 2D affine matrices (m1 applied after m2).
    Matrix (a, b, c, d, e, f): x' = a*x + c*y + e, y' = b*x + d*y + f."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )



def _mat_apply(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)



def _svg_transform_matrix(text):
    """Parse an SVG transform attribute into a single affine matrix."""
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not text:
        return m
    for name, args in re.findall(r"([A-Za-z]+)\s*\(([^)]*)\)", text):
        vals = [float(v) for v in re.split(r"[\s,]+", args.strip()) if v]
        if name == "translate" and vals:
            t = (1.0, 0.0, 0.0, 1.0, vals[0], vals[1] if len(vals) > 1 else 0.0)
        elif name == "scale" and vals:
            t = (vals[0], 0.0, 0.0, vals[1] if len(vals) > 1 else vals[0], 0.0, 0.0)
        elif name == "rotate" and vals:
            a = math.radians(vals[0])
            t = (math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 0.0, 0.0)
            if len(vals) >= 3:
                cx, cy = vals[1], vals[2]
                t = _mat_mul(_mat_mul((1, 0, 0, 1, cx, cy), t), (1, 0, 0, 1, -cx, -cy))
        elif name == "matrix" and len(vals) >= 6:
            t = tuple(float(v) for v in vals[:6])
        elif name == "skewX" and vals:
            t = (1.0, 0.0, math.tan(math.radians(vals[0])), 1.0, 0.0, 0.0)
        elif name == "skewY" and vals:
            t = (1.0, math.tan(math.radians(vals[0])), 0.0, 1.0, 0.0, 0.0)
        else:
            continue
        m = _mat_mul(m, t)
    return m



_SVG_CACHE = {}



def _svg_tokens(data):
    """Split an SVG path 'd' string into command letters and number tokens."""
    tokens = []
    i, n = 0, len(data)
    while i < n:
        ch = data[i]
        if ch.isspace() or ch == ",":
            i += 1
            continue
        if ch.isalpha():
            tokens.append(ch)
            i += 1
            continue
        j = i + 1 if ch in "+-" else i
        while j < n and data[j].isdigit():
            j += 1
        if j < n and data[j] == ".":
            j += 1
            while j < n and data[j].isdigit():
                j += 1
        if j == i or (j == i + 1 and data[i] in "+-"):
            i += 1
            continue
        tokens.append(data[i:j])
        i = j
    return tokens



def _cubic_points(p0, p1, p2, p3, segments=10):
    pts = []
    for k in range(1, segments + 1):
        t = k / segments
        mt = 1.0 - t
        pts.append((
            mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
            mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return pts



def _quad_points(p0, p1, p2, segments=8):
    pts = []
    for k in range(1, segments + 1):
        t = k / segments
        mt = 1.0 - t
        pts.append((
            mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
            mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1],
        ))
    return pts



def _arc_points(x1, y1, rx, ry, phi_deg, large, sweep, x2, y2, segments=12):
    """SVG elliptical arc (endpoint parameterization) flattened to points."""
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [(x2, y2)]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(phi_deg)
    dx, dy = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = math.cos(phi) * dx + math.sin(phi) * dy
    y1p = -math.sin(phi) * dx + math.cos(phi) * dy
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if bool(large) == bool(sweep):
        co = -co
    cxp = co * rx * y1p / ry
    cyp = -co * ry * x1p / rx
    cx = math.cos(phi) * cxp - math.sin(phi) * cyp + (x1 + x2) / 2.0
    cy = math.sin(phi) * cxp + math.cos(phi) * cyp + (y1 + y2) / 2.0

    def angle(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        norm = math.sqrt((ux * ux + uy * uy) * (vx * vx + vy * vy))
        a = math.acos(max(-1.0, min(1.0, dot / norm if norm else 1.0)))
        return -a if ux * vy - uy * vx < 0 else a

    theta1 = angle(1.0, 0.0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dtheta = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dtheta > 0:
        dtheta -= 2 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2 * math.pi
    pts = []
    for k in range(1, segments + 1):
        t = theta1 + dtheta * k / segments
        pts.append((
            math.cos(phi) * rx * math.cos(t) - math.sin(phi) * ry * math.sin(t) + cx,
            math.sin(phi) * rx * math.cos(t) + math.cos(phi) * ry * math.sin(t) + cy,
        ))
    return pts



def _svg_path_polylines(d):
    """Flatten an SVG path 'd' string into a list of polylines [(x, y), ...]."""
    tokens = _svg_tokens(d)
    polylines = []
    current = None
    x = y = 0.0
    sx = sy = 0.0
    prev_c2 = None
    prev_q = None
    i = 0
    cmd = None

    def take():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    def ensure():
        nonlocal current
        if current is None:
            current = [(x, y)]

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd.upper() == "Z":
                if current:
                    current.append((sx, sy))
                    if len(current) > 1:
                        polylines.append(current)
                    current = None
                x, y = sx, sy
                prev_c2 = prev_q = None
                cmd = None
                continue
        if cmd is None:
            i += 1
            continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            nx, ny = take(), take()
            if rel:
                nx += x
                ny += y
            if current and len(current) > 1:
                polylines.append(current)
            current = [(nx, ny)]
            x, y = nx, ny
            sx, sy = nx, ny
            cmd = "l" if rel else "L"
            prev_c2 = prev_q = None
        elif c == "L":
            nx, ny = take(), take()
            if rel:
                nx += x
                ny += y
            ensure()
            current.append((nx, ny))
            x, y = nx, ny
            prev_c2 = prev_q = None
        elif c == "H":
            nx = take() + (x if rel else 0.0)
            ensure()
            current.append((nx, y))
            x = nx
            prev_c2 = prev_q = None
        elif c == "V":
            ny = take() + (y if rel else 0.0)
            ensure()
            current.append((x, ny))
            y = ny
            prev_c2 = prev_q = None
        elif c == "C":
            x1, y1, x2, y2, nx, ny = (take() for _ in range(6))
            if rel:
                x1 += x; y1 += y; x2 += x; y2 += y; nx += x; ny += y
            ensure()
            current.extend(_cubic_points((x, y), (x1, y1), (x2, y2), (nx, ny)))
            prev_c2 = (x2, y2)
            prev_q = None
            x, y = nx, ny
        elif c == "S":
            x2, y2, nx, ny = (take() for _ in range(4))
            if rel:
                x2 += x; y2 += y; nx += x; ny += y
            x1, y1 = (2 * x - prev_c2[0], 2 * y - prev_c2[1]) if prev_c2 else (x, y)
            ensure()
            current.extend(_cubic_points((x, y), (x1, y1), (x2, y2), (nx, ny)))
            prev_c2 = (x2, y2)
            prev_q = None
            x, y = nx, ny
        elif c == "Q":
            x1, y1, nx, ny = (take() for _ in range(4))
            if rel:
                x1 += x; y1 += y; nx += x; ny += y
            ensure()
            current.extend(_quad_points((x, y), (x1, y1), (nx, ny)))
            prev_q = (x1, y1)
            prev_c2 = None
            x, y = nx, ny
        elif c == "T":
            nx, ny = take(), take()
            if rel:
                nx += x
                ny += y
            x1, y1 = (2 * x - prev_q[0], 2 * y - prev_q[1]) if prev_q else (x, y)
            ensure()
            current.extend(_quad_points((x, y), (x1, y1), (nx, ny)))
            prev_q = (x1, y1)
            prev_c2 = None
            x, y = nx, ny
        elif c == "A":
            rx, ry, rot, large, sweep, nx, ny = (take() for _ in range(7))
            if rel:
                nx += x
                ny += y
            ensure()
            current.extend(_arc_points(x, y, rx, ry, rot, large, sweep, nx, ny))
            x, y = nx, ny
            prev_c2 = prev_q = None
        else:
            i += 1
    if current and len(current) > 1:
        polylines.append(current)
    return polylines



def svg_icon_shapes(path, box_x, box_y, box_w, box_h):
    """Parse a stroke-based SVG icon into drawable polylines scaled to fit
    the given box. Handles viewBox scaling, transform attributes on any
    element, and <use href="#id"> references, so Material-style icons wrapped
    in <defs><g transform="...">...</g></defs><use .../> render at full size
    too. Returns [(points, stroke_width), ...]; the stroke color is applied
    by the caller so icons follow the theme. Cached per box."""
    key = (str(path), box_x, box_y, box_w, box_h)
    if key in _SVG_CACHE:
        return _SVG_CACHE[key]
    shapes = []
    try:
        import xml.etree.ElementTree as ET
        root = ET.parse(str(path)).getroot()
        vb = (root.get("viewBox") or "0 0 24 24").split()
        vb_x, vb_y, vb_w, vb_h = (float(v) for v in vb)
        scale = min(box_w / vb_w if vb_w else 1.0, box_h / vb_h if vb_h else 1.0)
        ox = box_x + (box_w - vb_w * scale) / 2.0 - vb_x * scale
        oy = box_y + (box_h - vb_h * scale) / 2.0 - vb_y * scale

        def tr(pts):
            return [(ox + px * scale, oy + py * scale) for px, py in pts]

        def walk(elem, sw, mat, seen):
            tag = elem.tag.split("}")[-1]
            if tag in ("defs", "symbol", "metadata", "title", "desc"):
                return  # not rendered directly, only through <use>
            sw = float(elem.get("stroke-width", sw))
            m = _mat_mul(mat, _svg_transform_matrix(elem.get("transform")))
            m_scale = math.sqrt(abs(m[0] * m[3] - m[1] * m[2])) or 1.0

            def tp(pts):
                return tr([_mat_apply(m, px, py) for px, py in pts])

            if tag == "path":
                for line in _svg_path_polylines(elem.get("d", "")):
                    if len(line) > 1:
                        shapes.append((tp(line), sw * m_scale * scale))
            elif tag == "circle":
                cx, cy, r = float(elem.get("cx", 0)), float(elem.get("cy", 0)), float(elem.get("r", 0))
                pts = [(cx + r * math.cos(2 * math.pi * k / 24.0),
                        cy + r * math.sin(2 * math.pi * k / 24.0)) for k in range(25)]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "ellipse":
                cx, cy = float(elem.get("cx", 0)), float(elem.get("cy", 0))
                rx, ry = float(elem.get("rx", 0)), float(elem.get("ry", 0))
                pts = [(cx + rx * math.cos(2 * math.pi * k / 24.0),
                        cy + ry * math.sin(2 * math.pi * k / 24.0)) for k in range(25)]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "line":
                pts = [(float(elem.get("x1", 0)), float(elem.get("y1", 0))),
                       (float(elem.get("x2", 0)), float(elem.get("y2", 0)))]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "rect":
                rx, ry = float(elem.get("x", 0)), float(elem.get("y", 0))
                w, h = float(elem.get("width", 0)), float(elem.get("height", 0))
                pts = [(rx, ry), (rx + w, ry), (rx + w, ry + h), (rx, ry + h), (rx, ry)]
                shapes.append((tp(pts), sw * m_scale * scale))
            elif tag in ("polygon", "polyline"):
                raw = elem.get("points", "").replace(",", " ").split()
                pts = [(float(raw[k]), float(raw[k + 1])) for k in range(0, len(raw) - 1, 2)]
                if tag == "polygon" and pts:
                    pts.append(pts[0])
                if len(pts) > 1:
                    shapes.append((tp(pts), sw * m_scale * scale))
            elif tag == "use":
                href = elem.get("href") or elem.get("{http://www.w3.org/1999/xlink}href") or ""
                ref = href.lstrip("#")
                if ref and ref not in seen:
                    target = None
                    for cand in root.iter():
                        if cand.get("id") == ref:
                            target = cand
                            break
                    if target is not None:
                        ux = float(elem.get("x", 0) or 0)
                        uy = float(elem.get("y", 0) or 0)
                        walk(target, sw, _mat_mul(m, (1.0, 0.0, 0.0, 1.0, ux, uy)), seen | {ref})
            for child in elem:
                walk(child, sw, m, seen)

        walk(root, float(root.get("stroke-width", "2")), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), set())
    except Exception:
        shapes = []
    _SVG_CACHE[key] = shapes
    return shapes



def _hex_rgb(color):
    d = color.lstrip("#")
    return int(d[0:2], 16), int(d[2:4], 16), int(d[4:6], 16)



def _png_rgba(width, height, rgba):
    """Encode raw RGBA bytes as a PNG (pure stdlib, alpha channel included)."""
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type 0 (none)
        raw += rgba[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))



_SVG_ALPHA_CACHE = {}



def _svg_icon_alpha(path, box_w, box_h, supersample):
    """Per-pixel coverage alpha (bytearray of box_w*box_h) for a stroke SVG
    icon, supersampled. Cached per (file, size, factor) because coverage
    does not depend on color; recoloring only reuses this alpha channel."""
    key = (str(path), box_w, box_h, supersample)
    cached = _SVG_ALPHA_CACHE.get(key)
    if cached is not None:
        return cached
    ss = supersample
    w, h = box_w * ss, box_h * ss
    shapes = svg_icon_shapes(path, 0, 0, w, h)
    cov = [0.0] * (w * h)
    for pts, sw in shapes:
        half = sw / 2.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            seg2 = dx * dx + dy * dy
            minx = max(0, int(math.floor(min(x0, x1) - half - 1)))
            maxx = min(w - 1, int(math.ceil(max(x0, x1) + half + 1)))
            miny = max(0, int(math.floor(min(y0, y1) - half - 1)))
            maxy = min(h - 1, int(math.ceil(max(y0, y1) + half + 1)))
            for py in range(miny, maxy + 1):
                row = py * w
                for px in range(minx, maxx + 1):
                    if seg2 == 0:
                        d = math.hypot(px - x0, py - y0)
                    else:
                        t = ((px - x0) * dx + (py - y0) * dy) / seg2
                        t = max(0.0, min(1.0, t))
                        d = math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
                    a = half + 0.5 - d
                    if a > 0.0:
                        idx = row + px
                        v = a if a < 1.0 else 1.0
                        if v > cov[idx]:
                            cov[idx] = v
    alpha = bytearray(box_w * box_h)
    for y in range(box_h):
        for x in range(box_w):
            s = 0.0
            for sy in range(ss):
                base = (y * ss + sy) * w + x * ss
                for sx in range(ss):
                    s += cov[base + sx]
            alpha[y * box_w + x] = int(round(255 * s / (ss * ss)))
    _SVG_ALPHA_CACHE[key] = alpha
    return alpha



_SVG_IMG_CACHE = {}



def svg_icon_photo(path, box_w, box_h, color, supersample=8):
    """Rasterize a stroke SVG icon into an anti-aliased tk.PhotoImage of
    box_w x box_h in the given color. The canvas cannot anti-alias line
    items, so the icon is supersampled (8x), coverage-tested per pixel
    against every segment, downsampled, and encoded as an RGBA PNG that
    tk.PhotoImage reads natively (Tk 8.6). The alpha channel is cached per
    (file, size, factor) and only recolored per color, so theme/hover
    recolors are cheap."""
    key = (str(path), box_w, box_h, color, supersample)
    cached = _SVG_IMG_CACHE.get(key)
    if cached is not None:
        return cached
    alpha = _svg_icon_alpha(path, box_w, box_h, supersample)
    r, g, b = _hex_rgb(color)
    rgba = bytearray(box_w * box_h * 4)
    for i, a in enumerate(alpha):
        o = i * 4
        rgba[o] = r
        rgba[o + 1] = g
        rgba[o + 2] = b
        rgba[o + 3] = a
    png = _png_rgba(box_w, box_h, rgba)
    photo = tk.PhotoImage(data=base64.b64encode(png).decode("ascii"), format="png")
    _SVG_IMG_CACHE[key] = photo
    return photo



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
        """Matrix sequence: a quick fade to black, then the classic green letter
        rain on black, then a fade out into the matrix-themed panel. The fade-in
        plus rain are hard-capped at MATRIX_MAX_FRAMES (3 seconds); any click or
        theme switch skips the effect."""
        self.cancel_matrix_egg()
        self._matrix_active = True
        self._matrix_phase = "fadein"
        self._matrix_redraw = False
        self._matrix_from_color = self.theme()["bg"]
        width = self._forced_width or self.current_window_width()
        # rain: a column every 8px (about a third fewer letters than the 5px
        # version) with a wide head start and varied speeds, so the drops are
        # spread out over time instead of all falling at once; some never reach
        # the bottom before the outro fades them out
        self._matrix_cols = [
            {"x": x, "y": -random.randint(0, 700), "speed": random.randint(8, 24)}
            for x in range(6, width, 8)
        ]
        self._matrix_frames = 0
        self._matrix_outro_frames = 0
        # hide the embedded widgets (dropdown, log viewer, live tail, scrollbars)
        # from the very first frame; faded redraws re-hide them (see _draw_ui_faded)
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
        self._show_window_items()
        # if the egg was cut short (click/switch), the picked matrix theme
        # still applies
        pending = getattr(self, "_matrix_pending_theme", None)
        if pending:
            self._matrix_pending_theme = None
            self.theme_name = pending
            try:
                self.apply_window_alpha()
            except Exception:
                pass


    def _set_window_items_hidden(self, hidden):
        # Canvas window items (embedded widgets) always render above polygon
        # items, so they must be explicitly hidden while the rain overlay covers
        # the panel; the next draw_ui recreates them visible again.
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
        """Redraw the whole panel with every theme color blended toward black by
        `amount` (0 = full theme colors, 1 = black). Used for the matrix egg's
        fade-to-black and fade-to-matrix phases."""
        base_theme = self.theme  # bound method (or test double), captured before shadowing

        def faded_theme():
            colors = base_theme()
            return {
                key: (blend_colors(value, "#000000", amount)
                      if isinstance(value, str) and value.startswith("#") else value)
                for key, value in colors.items()
            }

        self.theme = faded_theme  # instance attribute shadows the method
        try:
            self._matrix_redraw = True
            self.draw_ui()
            if getattr(self, "_matrix_phase", None) == "fadein":
                # draw_ui recreated the embedded widgets visible; hide them
                # again so the fade-to-black shows no dropdown/tail
                self._hide_window_items()
        finally:
            self._matrix_redraw = False
            self.__dict__.pop("theme", None)  # restore the real theme()


    @staticmethod
    def _matrix_shades():
        return ("#E2FFE9", "#A8FFC4", "#6EFF9E", "#39FF6E", "#1FCC57", "#12A03E",
                "#0B7A2E", "#07571F", "#054016", "#03300F", "#02220A", "#011605")


    def _draw_matrix_rain(self, fade_to_black, advance=True):
        """Draw one rain frame; fade_to_black blends every letter toward
        black (the outro fades the letters out with the black while they keep
        falling). Returns True while any drop is still above the bottom."""
        shades = self._matrix_shades()
        still_falling = False
        for col in self._matrix_cols:
            if advance:
                col["y"] += col["speed"]
            for i, shade in enumerate(shades):
                yy = col["y"] - i * 14
                if 0 <= yy < WINDOW_HEIGHT:
                    fill = blend_colors(shade, "#000000", fade_to_black) if fade_to_black else shade
                    self.canvas.create_text(
                        col["x"], yy, anchor="nw", text=random.choice(MATRIX_CHARS),
                        font=("Segoe UI Symbol", 12, "bold"), fill=fill,
                        tags=("matrix_egg",),
                    )
            if col["y"] - (len(shades) - 1) * 14 < WINDOW_HEIGHT:
                still_falling = True
        # destroy drops that have fully fallen out of view, so they stop
        # costing redraw work for the rest of the effect
        self._matrix_cols = [c for c in self._matrix_cols if c["y"] < WINDOW_HEIGHT + 40]
        return still_falling


    def _matrix_frame(self):
        if not self._matrix_active or self._closed:
            return
        width = self._forced_width or self.current_window_width()
        phase = getattr(self, "_matrix_phase", "rain")

        if phase == "fadein":
            # quick fade to black: redraw the current theme blending to black
            self._matrix_frames += 1
            amount = min(1.0, self._matrix_frames / MATRIX_FADE_FRAMES)
            self._draw_ui_faded(amount)
            if amount >= 1.0:
                # black is fully opaque now: switch to the matrix theme here,
                # in the middle of the transition, so it can be seen switching
                pending = getattr(self, "_matrix_pending_theme", None)
                if pending:
                    self._matrix_pending_theme = None
                    self.theme_name = pending
                    self.apply_window_alpha()
                self._matrix_phase = "rain"
                self._hide_window_items()
            self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            return

        if phase == "rain":
            # letter rain on pure black; the overlay covers the panel and the
            # embedded widgets were hidden when the rain started
            self.canvas.delete("matrix_egg")
            self.canvas.create_rectangle(0, 0, width, WINDOW_HEIGHT,
                                         fill="#000000", outline="", tags=("matrix_egg",))
            still_falling = self._draw_matrix_rain(0.0)
            self._matrix_frames += 1
            # rain budget: stop while letters are still on screen so the outro
            # can fade them out; hard cap: fade-in + rain never exceed 3 seconds
            rain_frames = self._matrix_frames - MATRIX_FADE_FRAMES
            if still_falling and rain_frames < MATRIX_RAIN_FRAMES and self._matrix_frames < MATRIX_MAX_FRAMES:
                self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            else:
                self._matrix_phase = "outro"
                self._matrix_outro_frames = 0
                self._matrix_anim_id = self.safe_after(30, self._matrix_frame)
            return

        # outro: fade from black into the matrix-themed panel while the rain
        # keeps falling and fades out WITH the black, so no letters pop at
        # full brightness once the black has faded out
        self._matrix_outro_frames += 1
        t = min(1.0, self._matrix_outro_frames / MATRIX_OUTRO_FRAMES)
        self._draw_ui_faded(1.0 - t)
        if t < 1.0:
            self._draw_matrix_rain(t)
        if t >= 1.0:
            # settled: full matrix theme, effect over; wipe any leftover
            # rain letters before the final repaint
            self._matrix_active = False
            self._matrix_phase = None
            self._matrix_anim_id = None
            self.canvas.delete("matrix_egg")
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


__all__ = [n for n in dir() if not n.startswith("__")]
