from __future__ import annotations

import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..components import Card, Page, ScrollableFrame


class SettingsPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 10))
        ttk.Label(header, text="Settings", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Save Settings", style="Accent.TButton", command=self.save).pack(side="right")
        scroll = ScrollableFrame(self)
        scroll.pack(fill="both", expand=True)
        body = scroll.body
        self.variables = {
            "dataset_directory": tk.StringVar(),
            "export_directory": tk.StringVar(),
            "acceptance_threshold": tk.DoubleVar(),
            "uncertain_threshold": tk.DoubleVar(),
            "duplicate_threshold": tk.DoubleVar(),
            "default_image_format": tk.StringVar(),
            "jpeg_quality": tk.IntVar(),
            "minimum_resolution": tk.IntVar(),
            "processing_device": tk.StringVar(),
            "model_backend": tk.StringVar(),
            "web_contact": tk.StringVar(),
            "google_cse_id": tk.StringVar(),
            "google_api_key": tk.StringVar(),
        }
        storage = Card(body, padding=18)
        storage.pack(fill="x", pady=(0, 10))
        ttk.Label(storage, text="STORAGE", style="Section.TLabel").pack(anchor="w", pady=(0, 12))
        self._path_row(storage, "Default dataset directory", "dataset_directory")
        self._path_row(storage, "Default export directory", "export_directory")
        filtering = Card(body, padding=18)
        filtering.pack(fill="x", pady=(0, 10))
        ttk.Label(filtering, text="FILTERING", style="Section.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        self._control(filtering, "Acceptance threshold", "acceptance_threshold", 1, 0, values=(0.50, 0.60, 0.65, 0.70, 0.72, 0.75, 0.80, 0.85, 0.90))
        self._control(filtering, "Uncertain threshold", "uncertain_threshold", 1, 1, values=(0.20, 0.30, 0.40, 0.45, 0.50, 0.55, 0.60))
        self._control(filtering, "Duplicate threshold", "duplicate_threshold", 1, 2, values=(0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.00))
        self._control(filtering, "Default minimum resolution", "minimum_resolution", 1, 3, values=(128, 256, 384, 512, 768, 1024))
        exporting = Card(body, padding=18)
        exporting.pack(fill="x", pady=(0, 10))
        ttk.Label(exporting, text="EXPORT DEFAULTS", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        self._control(exporting, "Default image format", "default_image_format", 1, 0, values=("Keep Original", "PNG", "JPG", "JPEG", "WEBP", "BMP"))
        self._control(exporting, "JPEG quality", "jpeg_quality", 1, 1, values=(70, 75, 80, 85, 90, 92, 95, 100))
        web = Card(body, padding=18)
        web.pack(fill="x", pady=(0, 10))
        ttk.Label(web, text="WEB COLLECTION", style="Section.TLabel").pack(anchor="w", pady=(0, 12))
        ttk.Label(
            web,
            text="Wikimedia contact identifier (email, website, or Wikimedia User:name)",
            style="PanelMuted.TLabel",
        ).pack(anchor="w", pady=(0, 5))
        ttk.Entry(web, textvariable=self.variables["web_contact"]).pack(fill="x")
        ttk.Label(
            web,
            text="Wikimedia requires automated tools to identify their operator. Openverse and ordinary webpage collection do not require this field.",
            style="PanelMuted.TLabel",
        ).pack(anchor="w", pady=(7, 0))
        ttk.Separator(web).pack(fill="x", pady=14)
        google_header = ttk.Frame(web, style="Panel.TFrame")
        google_header.pack(fill="x")
        ttk.Label(google_header, text="Google Programmable Search (existing customers)", style="Panel.TLabel", font=("Segoe UI Semibold", 11)).pack(side="left")
        ttk.Button(
            google_header,
            text="Official Setup Guide",
            command=lambda: webbrowser.open("https://developers.google.com/custom-search/v1/overview"),
        ).pack(side="right")
        google_fields = ttk.Frame(web, style="Panel.TFrame")
        google_fields.pack(fill="x", pady=(9, 0))
        google_fields.columnconfigure(0, weight=1)
        google_fields.columnconfigure(1, weight=1)
        ttk.Label(google_fields, text="Search engine ID (cx)", style="PanelMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(google_fields, text="API key (encrypted for your Windows account)", style="PanelMuted.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Entry(google_fields, textvariable=self.variables["google_cse_id"]).grid(row=1, column=0, sticky="ew", pady=(5, 0))
        ttk.Entry(google_fields, textvariable=self.variables["google_api_key"], show="●").grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(5, 0))
        ttk.Label(
            web,
            text="Google closed this API to new customers. Existing customers can use it until January 1, 2027; EVE never writes the plaintext key into a dataset project.",
            style="PanelMuted.TLabel",
        ).pack(anchor="w", pady=(8, 0))
        compute = Card(body, padding=18)
        compute.pack(fill="x", pady=(0, 16))
        ttk.Label(compute, text="OPTIONAL MODEL BACKENDS", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        self._control(compute, "Processing preference", "processing_device", 1, 0, values=("Auto", "GPU (CUDA)", "CPU"))
        self._control(compute, "Model / backend", "model_backend", 1, 1, values=("Built-in (no AI model)", "Local CLIP (Transformers)"))
        ttk.Label(body, text="Optional models are lazy-loaded only by adapters that are explicitly installed. The stable core does not require a GPU.", style="Muted.TLabel").pack(anchor="w", padx=8, pady=(0, 18))

    def _path_row(self, parent, label, key):
        row = ttk.Frame(parent, style="Panel.TFrame")
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, style="PanelMuted.TLabel", width=28).pack(side="left")
        ttk.Entry(row, textvariable=self.variables[key]).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="Browse", command=lambda: self.browse(key)).pack(side="right")

    def _control(self, parent, label, key, row, column, values):
        frame = ttk.Frame(parent, style="Panel.TFrame")
        frame.grid(row=row, column=column, sticky="ew", padx=6, pady=4)
        parent.columnconfigure(column, weight=1)
        ttk.Label(frame, text=label, style="PanelMuted.TLabel").pack(anchor="w", pady=(0, 5))
        ttk.Combobox(frame, textvariable=self.variables[key], values=values, state="readonly").pack(fill="x")

    def browse(self, key):
        folder = filedialog.askdirectory(initialdir=self.variables[key].get(), parent=self)
        if folder:
            self.variables[key].set(folder)

    def on_show(self) -> None:
        for key, variable in self.variables.items():
            if key == "google_api_key":
                try:
                    variable.set(self.app.settings_store.get_secret(key))
                except Exception:
                    variable.set("")
            else:
                variable.set(self.app.settings_store.get(key))

    def save(self) -> None:
        values = {key: variable.get() for key, variable in self.variables.items() if key != "google_api_key"}
        if not 0 <= values["uncertain_threshold"] <= values["acceptance_threshold"] <= 1:
            messagebox.showerror("Invalid thresholds", "The uncertain threshold must not exceed the acceptance threshold.", parent=self)
            return
        for key in ("dataset_directory", "export_directory"):
            try:
                Path(values[key]).expanduser().mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                messagebox.showerror("Invalid directory", str(exc), parent=self)
                return
        try:
            self.app.settings_store.set_secret("google_api_key", self.variables["google_api_key"].get().strip())
            self.app.settings_store.update(values)
        except Exception as exc:
            messagebox.showerror("Could not store API key", str(exc), parent=self)
            return
        self.app.set_status("Settings saved")
        messagebox.showinfo("Settings saved", "Your EVE settings will be used for future sessions.", parent=self)
