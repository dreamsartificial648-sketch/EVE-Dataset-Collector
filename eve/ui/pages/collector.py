from __future__ import annotations

import re
import shutil
import threading
import tkinter as tk
import math
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ...collectors import CollectionControl, CollectionOptions, collect_webpage, search_browser_images, search_google, search_openverse, search_wikimedia
from ...core.images import import_folder
from ..components import Card, Page
from ..theme import text_widget


class CollectorPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.worker = None
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 10))
        ttk.Label(header, text="Dataset Collector", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="1. COLLECT", style="Section.TLabel").pack(side="right")

        command_card = Card(self)
        command_card.pack(fill="x")
        ttk.Label(command_card, text="Natural Language Command", style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(anchor="w")
        self.command = text_widget(command_card, height=3)
        self.command.pack(fill="x", pady=(7, 9))
        self.command.insert("1.0", "Collect 500 images of cyberpunk neon city streets at night")
        actions = ttk.Frame(command_card, style="Panel.TFrame")
        actions.pack(fill="x")
        ttk.Button(actions, text="Interpret Command", command=self.interpret).pack(side="left")
        ttk.Label(actions, text="Uses simple on-device parsing; no text is sent anywhere.", style="PanelMuted.TLabel").pack(side="left", padx=12)

        options = Card(self)
        options.pack(fill="x", pady=10)
        self.query = tk.StringVar()
        self.target = tk.IntVar(value=500)
        self.source = tk.StringVar(value="Openverse web image search")
        self.minimum = tk.IntVar(value=512)
        self.captions = tk.BooleanVar(value=True)
        self.duplicates = tk.BooleanVar(value=True)
        self.semantic = tk.BooleanVar(value=False)
        self.crawl_pages = tk.BooleanVar(value=True)
        self.page_limit = tk.IntVar(value=10)
        self.license_type = tk.StringVar(value="Any available result")
        self.broaden_google = tk.BooleanVar(value=True)
        self.browser_engine = tk.StringVar(value="Google")

        grid = ttk.Frame(options, style="Panel.TFrame")
        grid.pack(fill="x")
        labels = ["Search query or webpage URL", "Maximum images to add", "Source", "Minimum resolution"]
        for index, label in enumerate(labels):
            ttk.Label(grid, text=label, style="PanelMuted.TLabel").grid(row=0, column=index, sticky="w", padx=(0, 10))
            grid.columnconfigure(index, weight=2 if index in (0, 2) else 1)
        ttk.Entry(grid, textvariable=self.query).grid(row=1, column=0, sticky="ew", padx=(0, 10))
        ttk.Spinbox(grid, from_=1, to=1000000, textvariable=self.target).grid(row=1, column=1, sticky="ew", padx=(0, 10))
        ttk.Combobox(
            grid,
            textvariable=self.source,
            state="readonly",
            values=("Openverse web image search", "Browser image search (no API)", "Google Programmable Search", "Wikimedia Commons search", "Specific webpage / gallery URL", "Local folder import"),
        ).grid(row=1, column=2, sticky="ew", padx=(0, 10))
        ttk.Combobox(grid, textvariable=self.minimum, state="readonly", values=(128, 256, 384, 512, 768, 1024)).grid(row=1, column=3, sticky="ew")

        toggles = ttk.Frame(options, style="Panel.TFrame")
        toggles.pack(fill="x", pady=(14, 0))
        ttk.Checkbutton(toggles, text="Collect captions / tags", variable=self.captions, style="Panel.TCheckbutton").pack(side="left")
        ttk.Checkbutton(toggles, text="Filter exact duplicates", variable=self.duplicates, style="Panel.TCheckbutton").pack(side="left", padx=16)
        ttk.Checkbutton(toggles, text="Semantic filtering", variable=self.semantic, style="Panel.TCheckbutton").pack(side="left")
        web_options = ttk.Frame(options, style="Panel.TFrame")
        web_options.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(web_options, text="Follow same-site gallery links", variable=self.crawl_pages, style="Panel.TCheckbutton").pack(side="left", padx=(0, 6))
        ttk.Label(web_options, text="Page limit", style="PanelMuted.TLabel").pack(side="left")
        ttk.Spinbox(web_options, from_=1, to=100, textvariable=self.page_limit, width=5).pack(side="left", padx=5)
        ttk.Label(web_options, text="License", style="PanelMuted.TLabel").pack(side="left", padx=(12, 5))
        ttk.Combobox(
            web_options,
            textvariable=self.license_type,
            state="readonly",
            width=18,
            values=("Any available result", "Commercial use", "Commercial + modification"),
        ).pack(side="left")
        ttk.Checkbutton(
            web_options,
            text="Broaden Google queries for large targets",
            variable=self.broaden_google,
            style="Panel.TCheckbutton",
        ).pack(side="left", padx=(14, 0))
        ttk.Label(web_options, text="Browser source", style="PanelMuted.TLabel").pack(side="left", padx=(14, 5))
        ttk.Combobox(web_options, textvariable=self.browser_engine, state="readonly", width=8, values=("Google", "Bing")).pack(side="left")

        references = ttk.Frame(self)
        references.pack(fill="x")
        for column, (title, note) in enumerate((("Positive Reference", "What EVE should prefer"), ("Negative Reference", "What EVE should avoid"))):
            card = Card(references)
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 5) if column == 0 else (5, 0))
            references.columnconfigure(column, weight=1)
            ttk.Label(card, text=title, style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(anchor="w")
            ttk.Label(card, text=note, style="PanelMuted.TLabel").pack(anchor="w", pady=(2, 9))
            label = ttk.Label(card, text="No reference images added", style="PanelMuted.TLabel")
            label.pack(side="left")
            ttk.Button(card, text="＋ Add Images", command=lambda kind=title, target=label: self.add_references(kind, target)).pack(side="right")

        progress_card = Card(self)
        progress_card.pack(fill="both", expand=True, pady=(10, 0))
        title_row = ttk.Frame(progress_card, style="Panel.TFrame")
        title_row.pack(fill="x")
        ttk.Label(title_row, text="Collection Progress", style="Section.TLabel").pack(side="left")
        self.start_button = ttk.Button(title_row, text="Start Collection", style="Accent.TButton", command=self.start)
        self.start_button.pack(side="right")
        self.stop_button = ttk.Button(title_row, text="Stop", style="Danger.TButton", state="disabled", command=self.stop)
        self.stop_button.pack(side="right", padx=8)
        self.pause_button = ttk.Button(title_row, text="Pause", state="disabled", command=self.toggle_pause)
        self.pause_button.pack(side="right")

        self.metrics_frame = ttk.Frame(progress_card, style="Panel.TFrame")
        self.metrics_frame.pack(fill="x", pady=(17, 10))
        self.metric_vars = {
            key: tk.StringVar(value="0")
            for key in ("Requested", "Downloaded", "Accepted", "Uncertain", "Rejected", "Duplicates", "Failed", "Search Calls")
        }
        for index, (label, variable) in enumerate(self.metric_vars.items()):
            cell = ttk.Frame(self.metrics_frame, style="Panel.TFrame")
            cell.grid(row=0, column=index, sticky="ew")
            self.metrics_frame.columnconfigure(index, weight=1)
            ttk.Label(cell, text=label.upper(), style="PanelMuted.TLabel", font=("Segoe UI Semibold", 8)).pack(anchor="w")
            ttk.Label(cell, textvariable=variable, style="Metric.TLabel").pack(anchor="w")
        self.progress = ttk.Progressbar(progress_card, maximum=100)
        self.progress.pack(fill="x")
        self.progress_text = tk.StringVar(value="Ready to collect or import images.")
        ttk.Label(progress_card, textvariable=self.progress_text, style="PanelMuted.TLabel").pack(anchor="w", pady=(8, 0))

    def interpret(self) -> None:
        command = self.command.get("1.0", "end").strip()
        count = re.search(r"\b(\d[\d,]*)\s+(?:usable\s+)?images?\b", command, re.IGNORECASE)
        if count:
            self.target.set(int(count.group(1).replace(",", "")))
        query = re.sub(r"^\s*(?:collect|find|gather|download|import)\s+", "", command, flags=re.IGNORECASE)
        query = re.sub(r"^\d[\d,]*\s+(?:usable\s+)?images?\s+(?:of\s+)?", "", query, flags=re.IGNORECASE)
        self.query.set(query.strip(" ."))
        if "local" in command.lower() or "folder" in command.lower():
            self.source.set("Local folder import")
        elif url := re.search(r"https?://\S+", command, re.IGNORECASE):
            self.query.set(url.group(0).rstrip(".,)"))
            self.source.set("Specific webpage / gallery URL")
        else:
            self.source.set("Openverse web image search")
        self.progress_text.set("Command interpreted. Review the controls, then start collection.")

    def add_references(self, kind: str, label: ttk.Label) -> None:
        if not self.require_project():
            return
        files = filedialog.askopenfilenames(title=f"Add {kind}", filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")], parent=self)
        if not files:
            return
        destination = self.project.root / "references" / ("positive" if kind.startswith("Positive") else "negative")
        destination.mkdir(parents=True, exist_ok=True)
        imported = failed = 0
        for filename in files:
            source = Path(filename)
            target = destination / source.name
            try:
                shutil.copy2(source, target)
                imported += 1
            except OSError:
                failed += 1
        label.configure(text=f"{imported} reference image(s)" + (f" · {failed} failed" if failed else ""))
        if failed:
            messagebox.showwarning("Some references were skipped", f"EVE could not copy {failed} reference image(s).", parent=self)

    def start(self) -> None:
        if not self.require_project():
            return
        source = self.source.get()
        folder = None
        if source == "Local folder import":
            selected = filedialog.askdirectory(title="Choose a folder of images", parent=self)
            if not selected:
                return
            folder = Path(selected)
        elif not self.query.get().strip():
            messagebox.showinfo(
                "Enter a query or URL",
                "For Wikimedia Commons, enter what you want to find. For a webpage source, paste the complete page or gallery URL.",
                parent=self,
            )
            return
        google_api_key = google_cse_id = ""
        if source == "Google Programmable Search":
            try:
                google_api_key = self.app.settings_store.get_secret("google_api_key")
            except Exception as exc:
                messagebox.showerror("Could not read Google API key", str(exc), parent=self)
                return
            google_cse_id = str(self.app.settings_store.get("google_cse_id", "")).strip()
            if not google_api_key or not google_cse_id:
                messagebox.showinfo(
                    "Google setup required",
                    "Add your existing Google Custom Search JSON API key and Search Engine ID under Settings → Web Collection.",
                    parent=self,
                )
                return
            minimum_calls = math.ceil(max(1, int(self.target.get())) / 10)
            if not messagebox.askyesno(
                "Use Google search quota?",
                f"This target needs at least {minimum_calls} Google search API request(s), and may need more when images fail validation or repeat. "
                "Google provides 100 free requests per day to existing customers; usage beyond the free quota may be billed.\n\nContinue?",
                parent=self,
            ):
                return
        elif source == "Browser image search (no API)":
            if not messagebox.askyesno(
                "Open browser image search?",
                "EVE will open a visible Chrome window and collect image links that load in its Google or Bing results page. "
                "No API key is used. If the site asks you to verify something, complete it in the Chrome window; EVE does not bypass challenges.\n\nContinue?",
                parent=self,
            ):
                return
        if folder and self.semantic.get():
            messagebox.showinfo("Web filtering only", "Semantic reference scoring currently runs while collecting from web sources. Local imports remain Uncertain for manual review.", parent=self)

        self.stop_event.clear()
        self.pause_event.clear()
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.pause_button.configure(state="normal", text="Pause")
        self.progress.configure(value=0)
        self.metric_vars["Requested"].set(str(self.target.get()))
        for key in ("Downloaded", "Accepted", "Uncertain", "Rejected", "Duplicates", "Failed", "Search Calls"):
            self.metric_vars[key].set("0")
        self.progress_text.set("Scanning folder…" if folder else "Connecting to the source…")
        if folder:
            self.worker = threading.Thread(target=self._import_worker, args=(folder,), daemon=True)
        else:
            options = self._collection_options()
            semantic_enabled = bool(self.semantic.get())
            device_preference = str(self.app.settings_store.get("processing_device", "Auto"))
            self.worker = threading.Thread(
                target=self._web_worker,
                args=(source, self.query.get().strip(), options, semantic_enabled, device_preference, google_api_key, google_cse_id),
                daemon=True,
            )
        self.worker.start()

    def _collection_options(self) -> CollectionOptions:
        return CollectionOptions(
            target_usable=max(1, int(self.target.get())),
            minimum_resolution=max(1, int(self.minimum.get())),
            collect_captions=bool(self.captions.get()),
            filter_duplicates=bool(self.duplicates.get()),
            crawl_linked_pages=bool(self.crawl_pages.get()),
            page_limit=max(1, int(self.page_limit.get())),
            user_agent_contact=str(self.app.settings_store.get("web_contact", "")),
            license_type={
                "Any available result": "all",
                "Commercial use": "commercial",
                "Commercial + modification": "commercial,modification",
            }.get(self.license_type.get(), "all"),
            broaden_google_queries=bool(self.broaden_google.get()),
            browser_engine=self.browser_engine.get(),
            acceptance_threshold=float(self.app.settings_store.get("acceptance_threshold", 0.72)),
            uncertain_threshold=float(self.app.settings_store.get("uncertain_threshold", 0.45)),
        )

    def _import_worker(self, folder: Path) -> None:
        def progress(index, total, filename, result):
            self.after(0, self._show_local_progress, index, total, filename, result)
        try:
            result = import_folder(self.project, folder, progress=progress, stop_event=self.stop_event)
            self.after(0, self._finished, result, None)
        except Exception as exc:
            self.after(0, self._finished, None, str(exc))

    def _web_worker(
        self,
        source: str,
        query: str,
        options: CollectionOptions,
        semantic_enabled: bool,
        device_preference: str,
        google_api_key: str,
        google_cse_id: str,
    ) -> None:
        control = CollectionControl(self.stop_event, self.pause_event)
        scorer = None

        def progress(stage, current, total, label, result):
            self.after(0, self._show_web_progress, stage, current, total, label, result)
        try:
            if semantic_enabled:
                self.after(0, self.progress_text.set, "Loading the local CLIP model (the first use may download it once)…")
                from ...models import SemanticScorer

                positive = list((self.project.root / "references" / "positive").glob("*"))
                negative = list((self.project.root / "references" / "negative").glob("*"))
                query_text = query if source in {"Openverse web image search", "Browser image search (no API)", "Google Programmable Search", "Wikimedia Commons search"} else ""
                scorer = SemanticScorer(
                    query_text,
                    positive,
                    negative,
                    device_preference,
                )
                options.semantic_scorer = scorer
            if source == "Openverse web image search":
                result = search_openverse(self.project, query, options, control, progress)
            elif source == "Browser image search (no API)":
                result = search_browser_images(self.project, query, options, control, progress)
            elif source == "Google Programmable Search":
                result = search_google(self.project, query, options, control, google_api_key, google_cse_id, progress)
            elif source == "Wikimedia Commons search":
                result = search_wikimedia(self.project, query, options, control, progress)
            else:
                result = collect_webpage(self.project, query, options, control, progress)
            self.after(0, self._finished, result, None)
        except Exception as exc:
            self.after(0, self._finished, None, str(exc))
        finally:
            if scorer:
                scorer.close()

    def _show_local_progress(self, index, total, filename, result) -> None:
        self.progress.configure(value=(index / max(1, total)) * 100)
        self.metric_vars["Downloaded"].set(str(result["imported"]))
        self.metric_vars["Uncertain"].set(str(result["imported"]))
        self.metric_vars["Duplicates"].set(str(result["duplicates"]))
        self.metric_vars["Failed"].set(str(result["failed"]))
        self.progress_text.set(f"Processing {index} / {total}: {filename}")

    def _show_web_progress(self, stage, current, total, label, result) -> None:
        if stage == "download":
            self.progress.configure(value=(current / max(1, total)) * 100)
        if result:
            for key in ("downloaded", "accepted", "uncertain", "rejected", "duplicates", "failed"):
                self.metric_vars[key.title()].set(str(result.get(key, 0)))
            self.metric_vars["Search Calls"].set(str(result.get("api_requests", 0)))
        self.progress_text.set(label)

    def _finished(self, result, error) -> None:
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.pause_button.configure(state="disabled", text="Pause")
        self.pause_event.clear()
        self.app.refresh_project_summary()
        if error:
            self.progress_text.set("Collection stopped because of an error.")
            messagebox.showerror("Collection failed", error, parent=self)
            return
        reached_target = "imported" in result or result.get("downloaded", 0) >= max(1, int(self.target.get()))
        state = "stopped" if self.stop_event.is_set() else "complete" if reached_target else "ended (source exhausted)"
        if reached_target and not self.stop_event.is_set():
            self.progress.configure(value=100)
        if "imported" in result:
            self.progress_text.set(f"Import {state}: {result['imported']} added, {result['duplicates']} duplicate(s) flagged, {result['failed']} skipped.")
        else:
            self.progress_text.set(
                f"Collection {state}: {result['downloaded']} added ({result['accepted']} accepted, {result['uncertain']} uncertain, {result['rejected']} rejected), "
                f"{result['duplicates']} duplicate(s), {result['failed']} failed, {result.get('api_requests', 0)} search API call(s)."
            )

    def stop(self) -> None:
        self.stop_event.set()
        self.pause_event.clear()
        self.progress_text.set("Stopping safely after the current image…")

    def toggle_pause(self) -> None:
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.pause_button.configure(text="Pause")
            self.progress_text.set("Resuming collection…")
        else:
            self.pause_event.set()
            self.pause_button.configure(text="Resume")
            self.progress_text.set("Paused. Click Resume to continue.")

    def on_show(self) -> None:
        if self.project:
            self.app.set_status(f"Collecting into {self.project.name}")
