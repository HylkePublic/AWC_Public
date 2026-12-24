"""ui_draw.py — canvas drawing helpers and SVG icon rasterizer.
Rounded rectangle geometry, SVG path parsing, and the stdlib-only SVG to
PhotoImage rasterizer used for the launch tile icons."""

import base64
import math
import struct
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import tkinter as tk
except Exception:
    tk = None

from launcher_config import *  # constants, config files, crash logger, helpers
from ui_themes import THEMES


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



