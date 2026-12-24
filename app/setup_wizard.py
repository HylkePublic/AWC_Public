"""setup_wizard.py — first-run setup dialog for AI Workflow Center.
Shown when service .bat paths are missing. Lets the user browse for each
service's .bat file or skip. Styled to match the main app's theme.
Pure Tkinter, no canvas — a simple Toplevel dialog."""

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


class SetupWizard:
    """Modal first-run dialog for configuring service .bat paths.

    Usage:
        wizard = SetupWizard(root, cfg, theme_colors)
        result = wizard.show()  # blocks until closed
        # result is True if user clicked Continue, False if Exit
    """

    def __init__(self, root, cfg, colors, save_callback=None):
        self.root = root
        self.cfg = cfg
        self.colors = colors
        self.save_callback = save_callback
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
        self.dialog.grab_set()

        # Center on screen
        self.dialog.update_idletasks()
        sw = self.dialog.winfo_screenwidth()
        sh = self.dialog.winfo_screenheight()
        x = (sw - 620) // 2
        y = (sh - 580) // 2
        self.dialog.geometry(f"620x580+{x}+{y}")

        self._build_ui()

        self.dialog.protocol("WM_DELETE_WINDOW", self._on_exit)
        self.dialog.wait_window()
        return self.result

    def _build_ui(self):
        c = self.colors
        pad = 20

        # Header
        header = tk.Frame(self.dialog, bg=c["bg"])
        header.pack(fill="x", padx=pad, pady=(pad, 8))

        tk.Label(
            header, text="First-Time Setup",
            bg=c["bg"], fg=c["fg"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")

        tk.Label(
            header,
            text="AI Workflow Center needs the paths to your service .bat files.\n"
                 "We scanned common locations — fill in any that weren't found.",
            bg=c["bg"], fg=c["muted"],
            font=("Segoe UI", 9),
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        # Separator
        tk.Frame(self.dialog, bg=c["border"], height=1).pack(fill="x", padx=pad, pady=(0, 12))

        # Service rows
        services_frame = tk.Frame(self.dialog, bg=c["bg"])
        services_frame.pack(fill="both", expand=True, padx=pad)

        for key, info in SERVICE_INFO.items():
            self._build_service_row(services_frame, key, info)

        # Bottom buttons
        tk.Frame(self.dialog, bg=c["border"], height=1).pack(fill="x", padx=pad, pady=(12, 0))

        btn_frame = tk.Frame(self.dialog, bg=c["bg"])
        btn_frame.pack(fill="x", padx=pad, pady=(12, pad))

        tk.Button(
            btn_frame, text="Exit",
            command=self._on_exit,
            bg=c["button"], fg=c["fg"],
            activebackground=c["button_hover"], activeforeground=c["fg"],
            relief="flat", font=("Segoe UI", 9, "bold"),
            padx=24, pady=8, cursor="hand2",
        ).pack(side="left")

        tk.Button(
            btn_frame, text="Continue →",
            command=self._on_continue,
            bg=c["accent"], fg=c["white"],
            activebackground=c["button_hover"], activeforeground=c["white"],
            relief="flat", font=("Segoe UI", 9, "bold"),
            padx=24, pady=8, cursor="hand2",
        ).pack(side="right")

        tk.Label(
            btn_frame,
            text="You can change these later in Settings",
            bg=c["bg"], fg=c["muted"],
            font=("Segoe UI", 8),
        ).pack(side="right", padx=(0, 16))

    def _build_service_row(self, parent, key, info):
        c = self.colors
        current = self.cfg.get(key, "")
        found = bool(current and Path(current).is_file())

        row = tk.Frame(parent, bg=c["panel"], highlightbackground=c["border"],
                       highlightthickness=1)
        row.pack(fill="x", pady=(0, 6))

        inner = tk.Frame(row, bg=c["panel"])
        inner.pack(fill="x", padx=12, pady=6)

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
        ).pack(anchor="w")

        status_label = tk.Label(
            left, text=status_text,
            bg=c["panel"], fg=status_color,
            font=("Segoe UI", 8, "bold"),
        )
        status_label.pack(anchor="w", pady=(2, 0))
        self.status_labels[key] = status_label

        # Path display
        path_var = tk.StringVar(value=current if current else "(not set)")
        self.path_vars[key] = path_var

        path_label = tk.Label(
            left, textvariable=path_var,
            bg=c["panel"], fg=c["muted"],
            font=("Segoe UI", 8),
            wraplength=340, justify="left",
        )
        path_label.pack(anchor="w", pady=(2, 0))

        # Browse button
        tk.Button(
            inner, text="Browse…",
            command=lambda k=key: self._browse(k),
            bg=c["button"], fg=c["fg"],
            activebackground=c["button_hover"], activeforeground=c["fg"],
            relief="flat", font=("Segoe UI", 9),
            padx=16, pady=6, cursor="hand2",
        ).pack(side="right", padx=(8, 0))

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
