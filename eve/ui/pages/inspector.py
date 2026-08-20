from __future__ import annotations

import json
import tkinter as tk
from collections import Counter
from tkinter import messagebox, ttk

from ..components import Card, Page
from ..theme import COLORS


class InspectorPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 10))
        ttk.Label(header, text="Dataset Inspector", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="5. INSPECT", style="Section.TLabel").pack(side="right")
        action = Card(self, padding=14)
        action.pack(fill="x")
        left = ttk.Frame(action, style="Panel.TFrame")
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="Analyze the current master dataset", style="Panel.TLabel", font=("Segoe UI Semibold", 12)).pack(anchor="w")
        ttk.Label(left, text="Summarizes review status, resolution, formats, flags, captions, and duplicate groups.", style="PanelMuted.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Button(action, text="Analyze Dataset", style="Accent.TButton", command=self.analyze).pack(side="right")
        self.content = ttk.Frame(self)
        self.content.pack(fill="both", expand=True, pady=(10, 0))

    def analyze(self) -> None:
        if not self.require_project():
            return
        for child in self.content.winfo_children():
            child.destroy()
        records = self.project.records
        stats = self.project.stats()
        distributions = Counter()
        formats = Counter()
        flag_counts = Counter()
        captioned = 0
        unique_hashes = set()
        for record in records:
            shortest = min(record.width, record.height)
            if shortest < 256:
                distributions["Under 256 px"] += 1
            elif shortest < 512:
                distributions["256–511 px"] += 1
            elif shortest < 1024:
                distributions["512–1023 px"] += 1
            else:
                distributions["1024 px+"] += 1
            formats[record.format or "Unknown"] += 1
            flag_counts.update(record.quality_flags)
            captioned += bool(record.caption)
            if record.perceptual_hash:
                unique_hashes.add(record.perceptual_hash)
        diversity_ratio = len(unique_hashes) / max(1, len(records))
        diversity = "High" if diversity_ratio >= 0.8 else "Medium" if diversity_ratio >= 0.55 else "Low"
        top = ttk.Frame(self.content)
        top.pack(fill="x")
        metrics = [
            ("Images", stats.get("total", 0), COLORS["text"]),
            ("Accepted", stats.get("accepted", 0), COLORS["green"]),
            ("Uncertain", stats.get("uncertain", 0), COLORS["yellow"]),
            ("Rejected", stats.get("rejected", 0), COLORS["red"]),
            ("Captioned", captioned, COLORS["blue"]),
        ]
        for index, (label, value, color) in enumerate(metrics):
            card = Card(top)
            card.grid(row=0, column=index, sticky="ew", padx=4)
            top.columnconfigure(index, weight=1)
            ttk.Label(card, text=label.upper(), style="PanelMuted.TLabel").pack(anchor="w")
            tk.Label(card, text=str(value), bg=COLORS["panel"], fg=color, font=("Segoe UI Semibold", 21)).pack(anchor="w")
        columns = ttk.Frame(self.content)
        columns.pack(fill="both", expand=True, pady=10)
        left = Card(columns, padding=18)
        center = Card(columns, padding=18)
        right = Card(columns, padding=18)
        left.pack(side="left", fill="both", expand=True, padx=(0, 5))
        center.pack(side="left", fill="both", expand=True, padx=5)
        right.pack(side="left", fill="both", expand=True, padx=(5, 0))
        self._section(left, "RESOLUTION DISTRIBUTION", distributions)
        self._section(center, "IMAGE FORMATS", formats)
        quality = Counter(flag_counts)
        quality["Exact duplicates"] = stats.get("duplicates", 0)
        if not quality:
            quality["No quality flags"] = len(records)
        self._section(right, "QUALITY FLAGS", quality)
        summary = Card(self.content, padding=18)
        summary.pack(fill="x")
        ttk.Label(summary, text="HEURISTIC SUMMARY", style="Section.TLabel").pack(anchor="w")
        summary_row = ttk.Frame(summary, style="Panel.TFrame")
        summary_row.pack(fill="x", pady=(12, 0))
        ttk.Label(summary_row, text="Estimated visual diversity", style="PanelMuted.TLabel").pack(side="left")
        tk.Label(summary_row, text=diversity, bg=COLORS["panel"], fg=COLORS["green"] if diversity == "High" else COLORS["yellow"], font=("Segoe UI Semibold", 14)).pack(side="left", padx=12)
        ttk.Label(summary_row, text="Based on stored perceptual hashes; this is a rough heuristic, not a scientific measurement.", style="PanelMuted.TLabel").pack(side="left")
        ttk.Button(summary_row, text="Save Report", command=lambda: self.save_report(stats, distributions, formats, flag_counts, captioned, diversity)).pack(side="right")
        self.app.set_status(f"Analyzed {len(records)} image(s)")

    @staticmethod
    def _section(parent, title, values: Counter) -> None:
        ttk.Label(parent, text=title, style="Section.TLabel").pack(anchor="w", pady=(0, 12))
        if not values:
            ttk.Label(parent, text="No data", style="PanelMuted.TLabel").pack(anchor="w")
        for label, value in values.items():
            row = ttk.Frame(parent, style="Panel.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=str(label), style="PanelMuted.TLabel").pack(side="left")
            ttk.Label(row, text=str(value), style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(side="right")

    def save_report(self, stats, distributions, formats, flags, captioned, diversity) -> None:
        report = {
            "dataset": self.project.name,
            "statistics": stats,
            "resolution_distribution": dict(distributions),
            "formats": dict(formats),
            "quality_flags": dict(flags),
            "captioned": captioned,
            "estimated_diversity": diversity,
            "diversity_note": "Heuristic based on stored perceptual hashes.",
        }
        path = self.project.root / "metadata" / self.project.report_filename()
        try:
            path.write_text(json.dumps(report, indent=2), encoding="utf-8")
            messagebox.showinfo("Report saved", f"Saved to:\n{path}", parent=self)
        except OSError as exc:
            messagebox.showerror("Could not save report", str(exc), parent=self)

    def on_show(self) -> None:
        if self.project:
            self.analyze()
        else:
            for child in self.content.winfo_children():
                child.destroy()
