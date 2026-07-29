from __future__ import annotations

from tkinter import ttk


def apply_styles(root) -> None:
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")
    style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
    style.configure("Hint.TLabel", foreground="#555555")
    style.configure("TButton", padding=(10, 6))
