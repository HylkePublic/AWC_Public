"""ui_themes.py — color theme definitions for AI Workflow Center.
All theme palettes, theme ordering, and display labels. Imported by every
other UI module."""

from launcher_config import *  # constants, config files, crash logger, helpers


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


