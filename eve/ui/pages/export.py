from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ...core.exporter import export_project
from ..components import Card, Page, ScrollableFrame
from ..theme import COLORS


class ExportPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.stop_event = threading.Event()
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 10))
        ttk.Label(header, text="Export Dataset", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="6. EXPORT", style="Section.TLabel").pack(side="right")
        scroll = ScrollableFrame(self)
        scroll.pack(fill="both", expand=True)
        body = scroll.body
        self.preset = tk.StringVar(value="Universal")
        self.format = tk.StringVar(value="Keep Original")
        self.resolution_mode = tk.StringVar(value="Keep Original Resolution")
        self.resolution_value = tk.IntVar(value=512)
        self.custom_width = tk.IntVar(value=512)
        self.custom_height = tk.IntVar(value=512)
        self.preserve_aspect = tk.BooleanVar(value=True)
        self.jpeg_quality = tk.IntVar(value=92)
        self.jpeg_background = tk.StringVar(value="#ffffff")
        self.captions = tk.BooleanVar(value=True)
        self.metadata = tk.BooleanVar(value=True)
        self.sequential = tk.BooleanVar(value=True)
        self.caption_extension = tk.StringVar(value=".txt")
        self.image_folder = tk.StringVar(value="images")
        self.destination = tk.StringVar()
        self.export_name = tk.StringVar()
        basics = Card(body, padding=18)
        basics.pack(fill="x", pady=(0, 10))
        ttk.Label(basics, text="EXPORT COPY", style="Section.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        self._combo(basics, "Preset", self.preset, ("Universal", "DDPM", "Flow Matching", "APVD", "LoRA", "DreamBooth", "Custom"), 1, 0)
        self._combo(basics, "Image format", self.format, ("Keep Original", "PNG", "JPG", "JPEG", "WEBP", "BMP"), 1, 1)
        self._combo(basics, "Resolution", self.resolution_mode, ("Keep Original Resolution", "Resize longest side", "Fixed square", "Custom width / height"), 1, 2)
        self._combo(basics, "Size preset", self.resolution_value, (128, 256, 384, 512, 768, 1024), 1, 3)
        resize = Card(body, padding=18)
        resize.pack(fill="x", pady=(0, 10))
        ttk.Label(resize, text="CONVERSION OPTIONS", style="Section.TLabel").grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 12))
        ttk.Label(resize, text="Custom width", style="PanelMuted.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Spinbox(resize, from_=1, to=16384, textvariable=self.custom_width, width=12).grid(row=2, column=0, sticky="ew", padx=(0, 8))
        ttk.Label(resize, text="Custom height", style="PanelMuted.TLabel").grid(row=1, column=1, sticky="w")
        ttk.Spinbox(resize, from_=1, to=16384, textvariable=self.custom_height, width=12).grid(row=2, column=1, sticky="ew", padx=8)
        ttk.Label(resize, text="JPEG quality", style="PanelMuted.TLabel").grid(row=1, column=2, sticky="w")
        ttk.Spinbox(resize, from_=1, to=100, textvariable=self.jpeg_quality, width=12).grid(row=2, column=2, sticky="ew", padx=8)
        ttk.Label(resize, text="Transparency background", style="PanelMuted.TLabel").grid(row=1, column=3, sticky="w")
        ttk.Entry(resize, textvariable=self.jpeg_background, width=14).grid(row=2, column=3, sticky="ew", padx=8)
        toggles = ttk.Frame(resize, style="Panel.TFrame")
        toggles.grid(row=1, column=4, rowspan=2, columnspan=2, sticky="w", padx=(16, 0))
        ttk.Checkbutton(toggles, text="Preserve aspect ratio", variable=self.preserve_aspect, style="Panel.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(toggles, text="Caption .txt beside images", variable=self.captions, style="Panel.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(toggles, text="Include dataset.json", variable=self.metadata, style="Panel.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(toggles, text="Sequential filenames", variable=self.sequential, style="Panel.TCheckbutton").pack(anchor="w")
        custom = Card(body, padding=18)
        custom.pack(fill="x", pady=(0, 10))
        ttk.Label(custom, text="LOCATION & CUSTOM LAYOUT", style="Section.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        ttk.Label(custom, text="Export directory", style="PanelMuted.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Entry(custom, textvariable=self.destination).grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 8))
        ttk.Button(custom, text="Browse", command=self.browse).grid(row=2, column=2, padx=(0, 15))
        ttk.Label(custom, text="Export name (optional)", style="PanelMuted.TLabel").grid(row=1, column=3, sticky="w")
        ttk.Entry(custom, textvariable=self.export_name).grid(row=2, column=3, sticky="ew")
        ttk.Label(custom, text="Image folder name", style="PanelMuted.TLabel").grid(row=3, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(custom, textvariable=self.image_folder).grid(row=4, column=0, sticky="ew", padx=(0, 8))
        ttk.Label(custom, text="Caption extension", style="PanelMuted.TLabel").grid(row=3, column=1, sticky="w", pady=(12, 0))
        ttk.Combobox(custom, textvariable=self.caption_extension, state="readonly", values=(".txt", ".caption", ".text")).grid(row=4, column=1, sticky="ew", padx=(0, 8))
        custom.columnconfigure(0, weight=2)
        custom.columnconfigure(1, weight=2)
        custom.columnconfigure(3, weight=2)
        summary = Card(body, padding=18)
        summary.pack(fill="x", pady=(0, 10))
        title = ttk.Frame(summary, style="Panel.TFrame")
        title.pack(fill="x")
        ttk.Label(title, text="EXPORT SUMMARY", style="Section.TLabel").pack(side="left")
        ttk.Button(title, text="Refresh Summary", command=self.refresh_summary).pack(side="right")
        self.summary_text = tk.StringVar(value="Open a project to preview export settings.")
        ttk.Label(summary, textvariable=self.summary_text, style="PanelMuted.TLabel", justify="left").pack(anchor="w", pady=(12, 0))
        action = Card(body, padding=14)
        action.pack(fill="x", pady=(0, 18))
        self.progress = ttk.Progressbar(action, maximum=100)
        self.progress.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.progress_text = tk.StringVar(value="Ready")
        ttk.Label(action, textvariable=self.progress_text, style="PanelMuted.TLabel").pack(side="left", padx=(0, 12))
        self.stop_button = ttk.Button(action, text="Cancel", style="Danger.TButton", state="disabled", command=self.cancel)
        self.stop_button.pack(side="right")
        self.export_button = ttk.Button(action, text="Create Export Copy", style="Accent.TButton", command=self.start_export)
        self.export_button.pack(side="right", padx=8)
        for variable in (self.preset, self.format, self.resolution_mode, self.resolution_value, self.captions, self.metadata):
            variable.trace_add("write", lambda *_args: self.after_idle(self.refresh_summary))

    @staticmethod
    def _combo(parent, label, variable, values, row, column):
        frame = ttk.Frame(parent, style="Panel.TFrame")
        frame.grid(row=row, column=column, sticky="ew", padx=5)
        parent.columnconfigure(column, weight=1)
        ttk.Label(frame, text=label, style="PanelMuted.TLabel").pack(anchor="w", pady=(0, 5))
        ttk.Combobox(frame, textvariable=variable, values=values, state="readonly").pack(fill="x")

    def browse(self):
        folder = filedialog.askdirectory(initialdir=self.destination.get(), parent=self)
        if folder:
            self.destination.set(folder)

    def refresh_summary(self) -> None:
        if not self.project:
            self.summary_text.set("Open a project to preview export settings.")
            return
        accepted = [record for record in self.project.records if record.status == "accepted"]
        total_bytes = sum(record.file_size for record in accepted)
        if self.format.get() != "Keep Original" or self.resolution_mode.get() != "Keep Original Resolution":
            total_bytes = int(total_bytes * 0.85)
        warning = "None" if accepted else "No accepted images. Review images before exporting."
        self.summary_text.set(
            f"Dataset:  {self.project.name}\n"
            f"Images:  {len(accepted)} accepted\n"
            f"Preset:  {self.preset.get()}\n"
            f"Format:  {self.format.get()}\n"
            f"Resolution:  {self.resolution_mode.get()}"
            + (f" ({self.resolution_value.get()} px)" if self.resolution_mode.get() not in ("Keep Original Resolution", "Custom width / height") else "")
            + f"\nCaptions:  {'TXT beside image' if self.captions.get() else 'Not included'}\n"
            f"Estimated output size:  approximately {total_bytes / (1024 ** 2):.1f} MB\n"
            f"Warnings:  {warning}"
        )

    def options(self):
        return {
            "name": self.export_name.get().strip(),
            "preset": self.preset.get(),
            "format": self.format.get(),
            "resolution_mode": self.resolution_mode.get(),
            "resolution_value": int(self.resolution_value.get()),
            "custom_width": int(self.custom_width.get()),
            "custom_height": int(self.custom_height.get()),
            "preserve_aspect": bool(self.preserve_aspect.get()),
            "jpeg_quality": int(self.jpeg_quality.get()),
            "jpeg_background": self.jpeg_background.get(),
            "captions": bool(self.captions.get()),
            "metadata": bool(self.metadata.get()),
            "sequential": bool(self.sequential.get()),
            "caption_extension": self.caption_extension.get(),
            "image_folder": self.image_folder.get().strip() or "images",
        }

    def start_export(self) -> None:
        if not self.require_project():
            return
        accepted = [record for record in self.project.records if record.status == "accepted"]
        if not accepted:
            messagebox.showwarning("No accepted images", "Move usable images to Accepted in Dataset Browser before exporting.", parent=self)
            return
        destination = Path(self.destination.get()).expanduser()
        try:
            destination.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Invalid export directory", str(exc), parent=self)
            return
        self.stop_event.clear()
        self.export_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.progress.configure(value=0)
        self.progress_text.set("Preparing export copy…")
        threading.Thread(target=self._worker, args=(destination, self.options()), daemon=True).start()

    def _worker(self, destination, options):
        def progress(index, total, filename, failures):
            self.after(0, self._progress, index, total, filename, failures)
        try:
            path, result = export_project(self.project, destination, options, progress=progress, stop_event=self.stop_event)
            self.after(0, self._finished, path, result, None)
        except Exception as exc:
            self.after(0, self._finished, None, None, str(exc))

    def _progress(self, index, total, filename, failures):
        self.progress.configure(value=index / max(1, total) * 100)
        self.progress_text.set(f"{index} / {total} · {filename}" + (f" · {failures} failed" if failures else ""))

    def _finished(self, path, result, error):
        self.export_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        if error:
            self.progress_text.set("Export failed")
            messagebox.showerror("Export failed", f"The master dataset was not modified.\n\n{error}", parent=self)
            return
        self.progress_text.set("Export cancelled" if result["cancelled"] else "Export complete")
        messagebox.showinfo(
            "Export finished",
            f"Created a separate export copy at:\n{path}\n\nExported: {result['exported']}\nFailed: {result['failed']}\nCancelled: {'Yes' if result['cancelled'] else 'No'}",
            parent=self,
        )
        self.app.set_status(f"Exported {result['exported']} image(s) without modifying the master dataset")

    def cancel(self):
        self.stop_event.set()
        self.progress_text.set("Stopping safely after the current image…")

    def on_show(self) -> None:
        self.destination.set(self.app.settings_store.get("export_directory"))
        self.format.set(self.app.settings_store.get("default_image_format", "Keep Original"))
        self.jpeg_quality.set(int(self.app.settings_store.get("jpeg_quality", 92)))
        self.refresh_summary()
