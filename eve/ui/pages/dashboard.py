from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..components import Card, Page, empty_state
from ..theme import COLORS


class DashboardPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.empty = None
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 12))
        ttk.Label(header, text="Dashboard", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Open Dataset", command=app.open_project).pack(side="right")
        ttk.Button(header, text="New Dataset", style="Accent.TButton", command=app.create_project).pack(side="right", padx=8)
        self.content = ttk.Frame(self)
        self.content.pack(fill="both", expand=True)

    def on_show(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()
        if not self.project:
            empty_state(self.content, "Welcome to EVE", "Create a neutral master dataset, then collect, clean, caption,\ninspect, and export it for any training workflow.", self.app.create_project)
            return
        top = ttk.Frame(self.content)
        top.pack(fill="x")
        stats = self.project.stats()
        metrics = [
            ("TOTAL IMAGES", stats.get("total", 0), COLORS["text"]),
            ("ACCEPTED", stats.get("accepted", 0), COLORS["green"]),
            ("UNCERTAIN", stats.get("uncertain", 0), COLORS["yellow"]),
            ("REJECTED", stats.get("rejected", 0), COLORS["red"]),
            ("DUPLICATES", stats.get("duplicates", 0), COLORS["purple_soft"]),
        ]
        for index, (label, value, color) in enumerate(metrics):
            card = Card(top)
            card.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 5, 0 if index == len(metrics) - 1 else 5))
            top.columnconfigure(index, weight=1)
            ttk.Label(card, text=label, style="PanelMuted.TLabel", font=("Segoe UI Semibold", 8)).pack(anchor="w")
            tk.Label(card, text=str(value), bg=COLORS["panel"], fg=color, font=("Segoe UI Semibold", 24)).pack(anchor="w", pady=(4, 0))
        flow = Card(self.content, padding=18)
        flow.pack(fill="x", pady=12)
        ttk.Label(flow, text="MASTER DATASET WORKFLOW", style="Section.TLabel").pack(anchor="w")
        row = ttk.Frame(flow, style="Panel.TFrame")
        row.pack(fill="x", pady=(14, 2))
        steps = [
            ("1", "Collect", "Dataset Collector"),
            ("2", "Review", "Dataset Browser"),
            ("3", "Filter", "EVE Filter"),
            ("4", "Caption", "Caption Manager"),
            ("5", "Inspect", "Dataset Inspector"),
            ("6", "Export", "Export Dataset"),
        ]
        for index, (number, label, page) in enumerate(steps):
            button = ttk.Button(row, text=f"{number}  {label}", command=lambda value=page: self.app.show_page(value))
            button.grid(row=0, column=index * 2, sticky="ew")
            row.columnconfigure(index * 2, weight=1)
            if index < len(steps) - 1:
                ttk.Label(row, text="→", style="PanelMuted.TLabel").grid(row=0, column=index * 2 + 1, padx=8)
        lower = ttk.Frame(self.content)
        lower.pack(fill="both", expand=True)
        project_card = Card(lower, padding=18)
        project_card.pack(side="left", fill="both", expand=True, padx=(0, 6))
        ttk.Label(project_card, text="CURRENT PROJECT", style="Section.TLabel").pack(anchor="w")
        ttk.Label(project_card, text=self.project.name, font=("Segoe UI Semibold", 18), style="Panel.TLabel").pack(anchor="w", pady=(15, 3))
        ttk.Label(project_card, text=str(self.project.root), style="PanelMuted.TLabel", wraplength=540).pack(anchor="w")
        ttk.Separator(project_card).pack(fill="x", pady=16)
        updated = self.project.info.get("updated_at", "Unknown")
        ttk.Label(project_card, text=f"Last updated  {updated}", style="PanelMuted.TLabel").pack(anchor="w")
        tips = Card(lower, padding=18)
        tips.pack(side="left", fill="both", expand=True, padx=(6, 0))
        ttk.Label(tips, text="NEXT BEST STEP", style="Section.TLabel").pack(anchor="w")
        if not stats.get("total"):
            title, body, page = "Import your first images", "Use Local Folder Import to add images while preserving their original files and source details.", "Dataset Collector"
        elif stats.get("uncertain"):
            title, body, page = "Review uncertain images", "Assign accepted or rejected status before exporting your dataset.", "Dataset Browser"
        else:
            title, body, page = "Inspect your dataset", "Run a quality scan and review the dataset summary before creating an export copy.", "Dataset Inspector"
        ttk.Label(tips, text=title, font=("Segoe UI Semibold", 14), style="Panel.TLabel").pack(anchor="w", pady=(15, 5))
        ttk.Label(tips, text=body, style="PanelMuted.TLabel", wraplength=420).pack(anchor="w")
        ttk.Button(tips, text="Continue", style="Accent.TButton", command=lambda: self.app.show_page(page)).pack(anchor="w", pady=(18, 0))
