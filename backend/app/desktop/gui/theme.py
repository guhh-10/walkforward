"""A small, consistent visual theme for the desktop app."""

from __future__ import annotations

import contextlib
import tkinter as tk
from tkinter import ttk

BACKGROUND = "#0f172a"
SURFACE = "#1e293b"
SURFACE_ALT = "#273549"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
ACCENT = "#38bdf8"
POSITIVE = "#4ade80"
NEGATIVE = "#f87171"

FONT = "Segoe UI"


def apply_theme(root: tk.Misc) -> None:
    """Configure ttk styles once, so every view looks the same."""
    style = ttk.Style(root)
    # The "clam" theme is not available on every platform; keep the default then.
    with contextlib.suppress(tk.TclError):
        style.theme_use("clam")

    root.configure(background=BACKGROUND)

    style.configure("TFrame", background=BACKGROUND)
    style.configure("Card.TFrame", background=SURFACE)
    style.configure("TLabel", background=BACKGROUND, foreground=TEXT, font=(FONT, 10))
    style.configure(
        "Title.TLabel",
        background=BACKGROUND,
        foreground=TEXT,
        font=(FONT, 16, "bold"),
    )
    style.configure(
        "Subtitle.TLabel",
        background=BACKGROUND,
        foreground=MUTED,
        font=(FONT, 10),
    )
    style.configure(
        "CardValue.TLabel",
        background=SURFACE,
        foreground=TEXT,
        font=(FONT, 15, "bold"),
    )
    style.configure(
        "CardLabel.TLabel", background=SURFACE, foreground=MUTED, font=(FONT, 9)
    )
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="#04263a",
        font=(FONT, 10, "bold"),
        borderwidth=0,
        padding=6,
    )
    style.map("Accent.TButton", background=[("active", "#7dd3fc")])
    style.configure("TButton", font=(FONT, 10), padding=6)
    style.configure("TEntry", fieldbackground=SURFACE_ALT, foreground=TEXT)
    style.configure("TCombobox", fieldbackground=SURFACE_ALT, foreground=TEXT)
    style.configure(
        "Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=TEXT,
        rowheight=26,
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background=SURFACE_ALT,
        foreground=MUTED,
        font=(FONT, 10, "bold"),
    )
    style.map("Treeview", background=[("selected", ACCENT)])
    style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
    style.configure("TNotebook.Tab", font=(FONT, 10), padding=(14, 8))
