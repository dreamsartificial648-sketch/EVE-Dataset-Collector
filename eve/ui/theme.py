from __future__ import annotations

import tkinter as tk
from tkinter import ttk


COLORS = {
    "bg": "#0d1015",
    "sidebar": "#10141a",
    "panel": "#171b22",
    "panel_2": "#1d222a",
    "panel_hover": "#242a34",
    "border": "#303640",
    "text": "#f0f1f4",
    "muted": "#a5abb7",
    "dim": "#737b89",
    "purple": "#8b5cf6",
    "purple_dark": "#5732a8",
    "purple_soft": "#a985ff",
    "green": "#31d26b",
    "yellow": "#f4c21d",
    "red": "#ff515b",
    "blue": "#4fa3ff",
}


def configure_theme(root: tk.Tk) -> None:
    root.configure(bg=COLORS["bg"])
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    font = ("Segoe UI", 10)
    style.configure(".", font=font, background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Panel.TFrame", background=COLORS["panel"], relief="flat")
    style.configure("Sidebar.TFrame", background=COLORS["sidebar"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Panel.TLabel", background=COLORS["panel"], foreground=COLORS["text"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
    style.configure("PanelMuted.TLabel", background=COLORS["panel"], foreground=COLORS["muted"])
    style.configure("Title.TLabel", font=("Segoe UI Semibold", 19), foreground=COLORS["text"])
    style.configure("Section.TLabel", font=("Segoe UI Semibold", 11), foreground=COLORS["purple_soft"])
    style.configure("Hero.TLabel", font=("Segoe UI Semibold", 26), foreground=COLORS["purple_soft"])
    style.configure("Metric.TLabel", font=("Segoe UI Semibold", 20), background=COLORS["panel"])
    style.configure("TButton", padding=(12, 7), background=COLORS["panel_2"], foreground=COLORS["text"], bordercolor=COLORS["border"], focusthickness=1, focuscolor=COLORS["purple"])
    style.map("TButton", background=[("active", COLORS["panel_hover"]), ("pressed", COLORS["purple_dark"]), ("disabled", COLORS["panel"])], foreground=[("disabled", COLORS["dim"])])
    style.configure("Accent.TButton", background=COLORS["purple_dark"], foreground="#ffffff", bordercolor=COLORS["purple"])
    style.map("Accent.TButton", background=[("active", COLORS["purple"]), ("pressed", "#432782")])
    style.configure("Danger.TButton", background="#472126", foreground="#ffb4b8", bordercolor="#a63842")
    style.map("Danger.TButton", background=[("active", "#6a2830")])
    style.configure("Success.TButton", background="#174b2a", foreground="#b8f6cc", bordercolor="#2c9b52")
    style.map("Success.TButton", background=[("active", "#206638")])
    style.configure("TEntry", fieldbackground="#11151b", foreground=COLORS["text"], insertcolor=COLORS["text"], bordercolor=COLORS["border"], padding=7)
    style.configure("TCombobox", fieldbackground="#11151b", background=COLORS["panel_2"], foreground=COLORS["text"], arrowcolor=COLORS["muted"], bordercolor=COLORS["border"], padding=5)
    style.map("TCombobox", fieldbackground=[("readonly", "#11151b")], foreground=[("readonly", COLORS["text"])])
    style.configure("TSpinbox", fieldbackground="#11151b", foreground=COLORS["text"], arrowcolor=COLORS["muted"], bordercolor=COLORS["border"], padding=5)
    style.configure("TCheckbutton", background=COLORS["bg"], foreground=COLORS["text"], indicatorcolor="#11151b", indicatorrelief="flat")
    style.map("TCheckbutton", background=[("active", COLORS["bg"])], indicatorcolor=[("selected", COLORS["purple"])])
    style.configure("Panel.TCheckbutton", background=COLORS["panel"], foreground=COLORS["text"], indicatorcolor="#11151b")
    style.map("Panel.TCheckbutton", background=[("active", COLORS["panel"])], indicatorcolor=[("selected", COLORS["purple"])])
    style.configure("Horizontal.TProgressbar", troughcolor="#292e37", background=COLORS["purple"], bordercolor="#292e37", lightcolor=COLORS["purple"], darkcolor=COLORS["purple"])
    style.configure("Treeview", background=COLORS["panel"], fieldbackground=COLORS["panel"], foreground=COLORS["text"], rowheight=29, bordercolor=COLORS["border"])
    style.map("Treeview", background=[("selected", COLORS["purple_dark"])], foreground=[("selected", "white")])
    style.configure("Treeview.Heading", background=COLORS["panel_2"], foreground=COLORS["muted"], relief="flat", padding=(8, 7))
    style.map("Treeview.Heading", background=[("active", COLORS["panel_hover"])])
    root.option_add("*TCombobox*Listbox.background", COLORS["panel_2"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["purple_dark"])
    root.option_add("*TCombobox*Listbox.selectForeground", "white")


def text_widget(parent, **kwargs) -> tk.Text:
    defaults = dict(
        bg="#11151b",
        fg=COLORS["text"],
        insertbackground=COLORS["text"],
        selectbackground=COLORS["purple_dark"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        highlightcolor=COLORS["purple"],
        font=("Segoe UI", 10),
        padx=9,
        pady=7,
        wrap="word",
    )
    defaults.update(kwargs)
    return tk.Text(parent, **defaults)
