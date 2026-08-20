from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .theme import COLORS


class Card(ttk.Frame):
    def __init__(self, parent, padding=14, **kwargs):
        super().__init__(parent, style="Panel.TFrame", padding=padding, **kwargs)


class Page(ttk.Frame):
    page_title = ""

    def __init__(self, parent, app):
        super().__init__(parent, padding=(12, 10))
        self.app = app

    @property
    def project(self):
        return self.app.project

    def on_show(self) -> None:
        pass

    def require_project(self) -> bool:
        if self.project:
            return True
        self.app.show_no_project_message()
        return False


class ScrollableFrame(ttk.Frame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.body = ttk.Frame(self.canvas)
        self.window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.body.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.canvas.bind_all("<MouseWheel>", self._wheel, add="+")

    def _wheel(self, event):
        if self.winfo_ismapped():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")


def field(parent, label: str, variable, row: int, values=None, width=24, state="normal"):
    ttk.Label(parent, text=label, style="PanelMuted.TLabel").grid(row=row, column=0, sticky="w", pady=(0, 5))
    if values is not None:
        widget = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", width=width)
    else:
        widget = ttk.Entry(parent, textvariable=variable, width=width, state=state)
    widget.grid(row=row + 1, column=0, sticky="ew", pady=(0, 12))
    return widget


def empty_state(parent, title: str, message: str, command=None):
    box = Card(parent, padding=34)
    box.place(relx=0.5, rely=0.45, anchor="center")
    ttk.Label(box, text="◉", style="Hero.TLabel").pack(pady=(0, 8))
    ttk.Label(box, text=title, font=("Segoe UI Semibold", 15), style="Panel.TLabel").pack()
    ttk.Label(box, text=message, style="PanelMuted.TLabel", justify="center").pack(pady=(6, 16))
    if command:
        ttk.Button(box, text="Create Dataset Project", style="Accent.TButton", command=command).pack()
    return box
