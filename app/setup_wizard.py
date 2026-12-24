"""setup_wizard.py — first-run setup dialog for AI Workflow Center.
Shown when service .bat paths are missing. Lets the user browse for each
service's .bat file or skip. Replicates the main app's window chrome:
DWM dark title bar, per-theme window alpha, favicon, and flat themed
widgets matching the canvas-drawn UI."""

import os
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None


SERVICE_INFO = {
    "llama_bat": {
        "label": "llama server",
        "hint": "The .bat file that starts your llama.cpp server",
        "filetypes": [("Batch files", "*.bat"), ("All files", "*.*")],
    },
    "openwebui_bat": {
        "label": "OpenWebUI",
        "hint": "The .bat file that starts OpenWebUI",
        "filetypes": [("Batch files", "*.bat"), ("All files", "*.*")],
    },
    "comfy_bat": {
        "label": "ComfyUI",
        "hint": "The .bat file that starts ComfyUI (e.g. run_nvidia_gpu.bat)",
        "filetypes": [("Batch files", "*.bat"), ("All files", "*.*")],
    },
}


def _apply_window_chrome(win, colors, dark, icons_dir):
    """Apply the main app's window chrome to any Tk window:
    DWM dark title bar (caption=panel, text=fg, border=border), per-theme
    window alpha, and the favicon. Best effort — fails silently off Windows.
    Mirrors WindowMixin.style_title_bar / apply_window_alpha in ui.py."""
    # Window icon
    try:
        ico = Path(icons_dir) / "favicon.ico"
        if ico.exists():
            win.iconbitmap(str(ico))
    except Exception:
        pass

    # Window transparency (same per-theme alpha as the main app)
    try:
        alpha = colors.get("alpha", 0.97 if dark else 0.90)
        win.wm_attributes("-alpha", max(0.5, alpha))
    except Exception:
        pass

    # DWM title bar coloring (Windows only)
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes
        hwnd = None
        try:
            frame = win.wm_frame()
            if frame:
                hwnd = int(frame, 16)
        except Exception:
            pass
        if not hwnd:
            hwnd = win.winfo_id()

        def colorref(hex_color):
            digits = hex_color.lstrip("#")
            r, g, b = (int(digits[i:i + 2], 16) for i in (0, 2, 4))
            return wintypes.COLORREF(r | (g << 8) | (b << 16))

        dwm = ctypes.windll.dwmapi
        dark_mode = wintypes.BOOL(1 if dark else 0)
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


def _flat_button(parent, text, command, colors, role="secondary", font=None,
                 padx=20, pady=8):
    """A flat Tk button styled like the main app's canvas buttons:
    theme fill, no border, hover color swap via Enter/Leave bindings."""
    role_colors = {
        "secondary": ("button", "button_hover", "fg"),
        "ghost": ("panel", "button_hover", "muted"),
        "primary": ("accent", "button_hover", "white"),
        "launch": ("launch", "launch_hover", "launch_fg"),
        "danger": ("danger", "danger_hover", "white"),
        "gold": ("gold", "gold_hover", "gold_fg"),
    }
    fill_key, hover_key, fg_key = role_colors.get(role, role_colors["secondary"])
    fill = colors.get(fill_key, colors["button"])
    hover = colors.get(hover_key, colors["button_hover"])
    fg = colors.get(fg_key, colors["fg"])

    btn = tk.Button(
        parent, text=text, command=command,
        bg=fill, fg=fg,
        activebackground=hover, activeforeground=fg,
        relief="flat", bd=0,
        font=font or ("Segoe UI", 10, "bold"),
        padx=padx, pady=pady, cursor="hand2",
        highlightthickness=0,
    )
    btn.bind("<Enter>", lambda _e: btn.configure(bg=hover))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=fill))
    return btn


class SetupWizard:
    """Modal first-run dialog for configuring service .bat paths.

    Usage:
        wizard = SetupWizard(root, cfg, theme_colors, icons_dir, dark)
        result = wizard.show()  # blocks until closed
        # result is True if user clicked Continue, False if Exit
    """

    def __init__(self, root, cfg, colors, save_callback=None,
                 icons_dir=None, dark=True):
        self.root = root
        self.cfg = cfg
        self.colors = colors
        self.save_callback = save_callback
        self.icons_dir = icons_dir
        self.dark = dark
        self.result = False
        self.dialog = None
        self.path_vars = {}
        self.status_labels = {}

    def show(self):
        """Show the dialog modally. Returns True if Continue, False if Exit.
        The dialog is standalone (not transient) so the main app window can
        stay hidden during setup."""
        self.dialog = tk.Toplevel(self.root)
        self.dialog.title("AI Workflow Center — First-Time Setup")
        self.dialog.geometry("620x580")
        self.dialog.resizable(False, False)
        self.dialog.configure(bg=self.colors["bg"])
        # No transient() — root stays withdrawn, dialog is independent

        # Apply the same window chrome as the main app: DWM dark title bar,
        # window alpha, favicon. Must be called after the window is mapped.
        self.dialog.update_idletasks()
        if self.icons_dir:
            _apply_window_chrome(self.dialog, self.colors, self.dark, self.icons_dir)

        # Center on screen
        sw = self.dialog.winfo_screenwidth()
        sh = self.dialog.winfo_screenheight()
        x = (sw - 620) // 2
        y = (sh - 580) // 2
        self.dialog.geometry(f"620x580+{x}+{y}")

        self._build_ui()

        self.dialog.protocol("WM_DELETE_WINDOW", self._on_exit)
        self.dialog.grab_set()
        self.dialog.wait_window()
        return self.result

    def _build_ui(self):
        c = self.colors
        pad = 20

        # Header — matches the main app's header typography
        header = tk.Frame(self.dialog, bg=c["bg"])
        header.pack(fill="x", padx=pad, pady=(pad, 4))

        tk.Label(
            header, text="First-Time Setup",
            bg=c["bg"], fg=c["fg"],
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w")

        tk.Label(
            header,
            text="AI Workflow Center needs the paths to your service .bat files.\n"
                 "We scanned common locations — fill in any that weren't found.",
            bg=c["bg"], fg=c["muted"],
            font=("Segoe UI", 9),
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

        # Service rows — each in a panel box like the main app's sections
        services_frame = tk.Frame(self.dialog, bg=c["bg"])
        services_frame.pack(fill="both", expand=True, padx=pad, pady=(14, 0))

        for key, info in SERVICE_INFO.items():
            self._build_service_row(services_frame, key, info)

        # Bottom bar — matches the main app's footer separation
        tk.Frame(self.dialog, bg=c["border"], height=1).pack(fill="x", padx=pad, pady=(14, 0))

        btn_frame = tk.Frame(self.dialog, bg=c["bg"])
        btn_frame.pack(fill="x", padx=pad, pady=(14, pad))

        _flat_button(
            btn_frame, "Exit", self._on_exit, c, role="ghost",
            font=("Segoe UI", 9, "bold"), padx=24, pady=8,
        ).pack(side="left")

        tk.Label(
            btn_frame,
            text="You can change these later in Settings",
            bg=c["bg"], fg=c["muted"],
            font=("Segoe UI", 8),
        ).pack(side="right", padx=(0, 4))

        _flat_button(
            btn_frame, "Continue", self._on_continue, c, role="launch",
            font=("Segoe UI", 9, "bold"), padx=24, pady=8,
        ).pack(side="right", padx=(0, 12))

    def _build_service_row(self, parent, key, info):
        c = self.colors
        current = self.cfg.get(key, "")
        found = bool(current and Path(current).is_file())

        # Panel box with border — same visual as the main app's section boxes
        row = tk.Frame(parent, bg=c["panel"], highlightbackground=c["border"],
                       highlightthickness=1)
        row.pack(fill="x", pady=(0, 10))

        inner = tk.Frame(row, bg=c["panel"])
        inner.pack(fill="x", padx=14, pady=10)

        # Service name + status
        left = tk.Frame(inner, bg=c["panel"])
        left.pack(side="left", fill="x", expand=True)

        status_color = c["running"] if found else c["error"]
        status_text = "✓ Found" if found else "✗ Not found"

        tk.Label(
            left, text=info["label"],
            bg=c["panel"], fg=c["fg"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")

        tk.Label(
            left, text=info["hint"],
            bg=c["panel"], fg=c["muted"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(1, 0))

        status_label = tk.Label(
            left, text=status_text,
            bg=c["panel"], fg=status_color,
            font=("Segoe UI", 8, "bold"),
        )
        status_label.pack(anchor="w", pady=(3, 0))
        self.status_labels[key] = status_label

        # Path display
        path_var = tk.StringVar(value=current if current else "(not set)")
        self.path_vars[key] = path_var

        path_label = tk.Label(
            left, textvariable=path_var,
            bg=c["panel"], fg=c["muted"],
            font=("Segoe UI", 8),
            wraplength=380, justify="left",
        )
        path_label.pack(anchor="w", pady=(3, 0))

        # Browse button — ghost role like the main app's settings buttons
        _flat_button(
            inner, "Browse…", lambda k=key: self._browse(k), c,
            role="secondary", font=("Segoe UI", 9, "bold"), padx=16, pady=6,
        ).pack(side="right", padx=(10, 0))

    def _browse(self, key):
        info = SERVICE_INFO[key]
        path = filedialog.askopenfilename(
            parent=self.dialog,
            title=f"Select {info['label']} .bat file",
            filetypes=info["filetypes"],
        )
        if path:
            self.cfg[key] = path
            self.path_vars[key].set(path)
            found = Path(path).is_file()
            self.status_labels[key].configure(
                text="✓ Found" if found else "✗ Not found",
                fg=self.colors["running"] if found else self.colors["error"],
            )
            if self.save_callback:
                self.save_callback(self.cfg)

    def _on_continue(self):
        self.result = True
        if self.save_callback:
            self.save_callback(self.cfg)
        self.dialog.destroy()

    def _on_exit(self):
        self.result = False
        self.dialog.destroy()



def needs_setup(cfg):
    """Check if any service .bat path is missing or invalid."""
    for key in SERVICE_INFO:
        path = cfg.get(key, "")
        if not path or not Path(path).is_file():
            return True
    return False
