from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ...core.images import run_quality_scan
from ..components import Card, Page
from ..theme import COLORS


class FilterPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 10))
        ttk.Label(header, text="EVE Filter", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="3. FILTER", style="Section.TLabel").pack(side="right")
        intro = Card(self, padding=18)
        intro.pack(fill="x")
        ttk.Label(intro, text="Safe dataset cleaning", style="Section.TLabel").pack(anchor="w")
        ttk.Label(
            intro,
            text="Scans update flags and duplicate links in the neutral master metadata. Images are never deleted or rejected automatically.",
            style="PanelMuted.TLabel",
        ).pack(anchor="w", pady=(5, 0))
        tools = ttk.Frame(self)
        tools.pack(fill="x", pady=10)
        self.minimum = tk.IntVar(value=512)
        cards = [
            ("Exact duplicates", "Compares SHA-256 file fingerprints and links duplicate records.", "Included"),
            ("Corrupted files", "Re-opens and verifies supported image formats.", "Included"),
            ("Resolution", "Flags images below the minimum width or height.", "Included"),
            ("Aspect ratio", "Flags images wider or taller than a 3:1 ratio.", "Included"),
            ("Near duplicates", "Uses perceptual hashes to flag visually similar files for review.", "Included"),
            ("Blur suspicion", "Uses edge detail as a lightweight heuristic and only adds a review flag.", "Included"),
            ("Watermark suspicion", "Checks unusual edge concentration near the lower image border.", "Included"),
            ("Semantic similarity", "Requires an optional CLIP/SigLIP backend; no model is bundled.", "Optional backend"),
        ]
        for index, (title, body, tag) in enumerate(cards):
            card = Card(tools)
            card.grid(row=index // 3, column=index % 3, sticky="nsew", padx=5, pady=5)
            tools.columnconfigure(index % 3, weight=1)
            ttk.Label(card, text=title, font=("Segoe UI Semibold", 12), style="Panel.TLabel").pack(anchor="w")
            ttk.Label(card, text=body, style="PanelMuted.TLabel", wraplength=310).pack(anchor="w", pady=(5, 10))
            tk.Label(card, text=tag.upper(), bg=COLORS["purple_dark"] if tag == "Included" else COLORS["panel_2"], fg="white" if tag == "Included" else COLORS["muted"], font=("Segoe UI Semibold", 7), padx=6, pady=3).pack(anchor="w")
        run = Card(self, padding=18)
        run.pack(fill="both", expand=True)
        row = ttk.Frame(run, style="Panel.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Minimum image resolution", style="Panel.TLabel").pack(side="left")
        ttk.Combobox(row, textvariable=self.minimum, state="readonly", width=10, values=(128, 256, 384, 512, 768, 1024)).pack(side="left", padx=10)
        self.run_button = ttk.Button(row, text="Run Quality Scan", style="Accent.TButton", command=self.run_scan)
        self.run_button.pack(side="right")
        self.progress = ttk.Progressbar(run, mode="indeterminate")
        self.progress.pack(fill="x", pady=(18, 10))
        self.message = tk.StringVar(value="Ready. Run a scan after importing images.")
        ttk.Label(run, textvariable=self.message, style="PanelMuted.TLabel").pack(anchor="w")
        self.results = ttk.Frame(run, style="Panel.TFrame")
        self.results.pack(fill="x", pady=(24, 0))

    def run_scan(self) -> None:
        if not self.require_project():
            return
        if not self.project.records:
            messagebox.showinfo("Nothing to scan", "Import images before running a quality scan.", parent=self)
            return
        self.run_button.configure(state="disabled")
        self.progress.start(12)
        self.message.set("Inspecting image files and updating flags…")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            counts = run_quality_scan(
                self.project,
                self.minimum.get(),
                float(self.app.settings_store.get("duplicate_threshold", 0.94)),
            )
            self.after(0, self._finished, counts, None)
        except Exception as exc:
            self.after(0, self._finished, None, str(exc))

    def _finished(self, counts, error) -> None:
        self.progress.stop()
        self.run_button.configure(state="normal")
        if error:
            self.message.set("Scan failed. Your original images were not changed.")
            messagebox.showerror("Quality scan failed", error, parent=self)
            return
        for child in self.results.winfo_children():
            child.destroy()
        items = [
            ("Exact duplicates", counts["duplicates"], COLORS["purple_soft"]),
            ("Near duplicates", counts["near_duplicates"], COLORS["purple_soft"]),
            ("Low resolution", counts["low_resolution"], COLORS["yellow"]),
            ("Extreme ratio", counts["extreme_ratio"], COLORS["yellow"]),
            ("Potential blur", counts["blurry"], COLORS["yellow"]),
            ("Watermark flag", counts["watermark"], COLORS["yellow"]),
            ("Corrupted", counts["corrupt"], COLORS["red"]),
        ]
        for index, (label, value, color) in enumerate(items):
            cell = ttk.Frame(self.results, style="Panel.TFrame")
            cell.grid(row=0, column=index, sticky="ew")
            self.results.columnconfigure(index, weight=1)
            ttk.Label(cell, text=label.upper(), style="PanelMuted.TLabel").pack(anchor="w")
            tk.Label(cell, text=str(value), bg=COLORS["panel"], fg=color, font=("Segoe UI Semibold", 21)).pack(anchor="w")
        self.message.set("Quality scan complete. Review flagged images in Dataset Browser → Flagged.")
        self.app.refresh_project_summary()

    def on_show(self) -> None:
        self.minimum.set(int(self.app.settings_store.get("minimum_resolution", 512)))
