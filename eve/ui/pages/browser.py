from __future__ import annotations

import os
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from ..components import Card, Page
from ..theme import COLORS, text_widget


STATUS_COLOR = {"accepted": COLORS["green"], "uncertain": COLORS["yellow"], "rejected": COLORS["red"]}


class BrowserPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.selected: set[str] = set()
        self.photos: dict[str, ImageTk.PhotoImage] = {}
        self.cards: dict[str, tk.Frame] = {}
        self.status_labels: dict[str, tk.Label] = {}
        self.visible_records = []
        self.rendered_ids: set[str] = set()
        self.page_size = 48
        self.loaded_signature = None
        self.status_filter = tk.StringVar(value="All Images")
        self.search = tk.StringVar()
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 9))
        ttk.Label(header, text="Dataset Browser", style="Title.TLabel").pack(side="left")
        self.count_label = ttk.Label(header, text="0 images", style="Muted.TLabel")
        self.count_label.pack(side="left", padx=12)
        toolbar = Card(self, padding=10)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="View", style="PanelMuted.TLabel").pack(side="left", padx=(0, 6))
        combo = ttk.Combobox(toolbar, textvariable=self.status_filter, state="readonly", width=15, values=("All Images", "Accepted", "Uncertain", "Rejected", "Duplicates", "Flagged"))
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Label(toolbar, text="Search", style="PanelMuted.TLabel").pack(side="left", padx=(18, 6))
        entry = ttk.Entry(toolbar, textvariable=self.search, width=36)
        entry.pack(side="left")
        entry.bind("<Return>", lambda _e: self.refresh())
        ttk.Button(toolbar, text="Apply", command=self.refresh).pack(side="left", padx=7)
        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(side="right")
        self.load_more_button = ttk.Button(toolbar, text="Load More", command=self.load_more, state="disabled")
        self.load_more_button.pack(side="right", padx=7)
        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, pady=(10, 8))
        browser = Card(body, padding=0)
        details = Card(body, padding=13, width=300)
        body.add(browser, weight=5)
        body.add(details, weight=2)
        self.canvas = tk.Canvas(browser, bg=COLORS["bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(browser, orient="vertical", command=self.canvas.yview)
        self.grid_frame = tk.Frame(self.canvas, bg=COLORS["bg"])
        self.grid_window = self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        scrollbar.pack(side="right", fill="y")
        self.grid_frame.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._canvas_resize)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
        ttk.Label(details, text="PREVIEW", style="Section.TLabel").pack(anchor="w")
        self.preview = tk.Label(details, text="Select an image", bg="#0e1218", fg=COLORS["muted"], height=12)
        self.preview.pack(fill="x", pady=(8, 12))
        self.details_text = tk.Text(details, bg=COLORS["panel"], fg=COLORS["muted"], relief="flat", font=("Segoe UI", 9), height=18, wrap="word", state="disabled")
        self.details_text.pack(fill="both", expand=True)
        ttk.Label(details, text="CAPTION", style="Section.TLabel").pack(anchor="w", pady=(10, 4))
        self.caption = text_widget(details, height=4)
        self.caption.pack(fill="x")
        ttk.Button(details, text="Save Caption", command=self.save_caption).pack(fill="x", pady=(8, 0))
        bottom = Card(self, padding=10)
        bottom.pack(fill="x")
        self.selection_label = ttk.Label(bottom, text="0 selected", style="PanelMuted.TLabel")
        self.selection_label.pack(side="left", padx=(2, 16))
        ttk.Button(bottom, text="Accept", style="Success.TButton", command=lambda: self.set_status("accepted")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Uncertain", command=lambda: self.set_status("uncertain")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Reject", style="Danger.TButton", command=lambda: self.set_status("rejected")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Delete", command=self.delete_selected).pack(side="left", padx=(15, 3))
        ttk.Button(bottom, text="Open Image", command=self.open_image).pack(side="right", padx=3)
        ttk.Button(bottom, text="Open Source", command=self.open_source).pack(side="right", padx=3)
        ttk.Button(bottom, text="Rename", command=self.rename_image).pack(side="right", padx=3)

    def _canvas_resize(self, event):
        self.canvas.itemconfigure(self.grid_window, width=event.width)

    def filtered_records(self):
        if not self.project:
            return []
        records = self.project.records
        view = self.status_filter.get().lower()
        if view in {"accepted", "uncertain", "rejected"}:
            records = [record for record in records if record.status == view]
        elif view == "duplicates":
            records = [record for record in records if record.duplicate_of or record.near_duplicate_of]
        elif view == "flagged":
            records = [record for record in records if record.quality_flags]
        query = self.search.get().strip().lower()
        if query:
            records = [record for record in records if query in " ".join([record.filename, record.caption, " ".join(record.tags), record.source]).lower()]
        return records

    def refresh(self) -> None:
        for child in self.grid_frame.winfo_children():
            child.destroy()
        self.photos.clear()
        self.cards.clear()
        self.status_labels.clear()
        self.rendered_ids.clear()
        if not self.project:
            tk.Label(self.grid_frame, text="Create or open a dataset to browse images.", bg=COLORS["bg"], fg=COLORS["muted"], font=("Segoe UI", 12)).pack(pady=80)
            self.count_label.configure(text="No project")
            self.loaded_signature = None
            return
        self.visible_records = self.filtered_records()
        self.loaded_signature = self._project_signature()
        if not self.visible_records:
            self.count_label.configure(text="0 images")
            tk.Label(self.grid_frame, text="No images match this view.\nImport images in Dataset Collector or change the filters.", bg=COLORS["bg"], fg=COLORS["muted"], font=("Segoe UI", 11), justify="center").pack(pady=80)
            self.load_more_button.configure(state="disabled")
            return
        columns = 4
        for column in range(columns):
            self.grid_frame.grid_columnconfigure(column, weight=1, uniform="browser")
        self.load_more()
        self._update_selection()

    def _project_signature(self):
        if not self.project:
            return None
        try:
            modified = self.project.dataset_file.stat().st_mtime_ns
        except OSError:
            modified = 0
        return str(self.project.root), len(self.project.records), modified

    def load_more(self) -> None:
        if not self.project:
            return
        pending = [record for record in self.visible_records if record.id not in self.rendered_ids]
        for record in pending[: self.page_size]:
            self._create_card(record)
        self._update_count_and_paging()

    def _create_card(self, record) -> None:
        index = len(self.rendered_ids)
        columns = 4
        card = tk.Frame(self.grid_frame, bg=COLORS["panel"], highlightthickness=2, highlightbackground=COLORS["purple"] if record.id in self.selected else COLORS["border"], cursor="hand2")
        card.grid(row=index // columns, column=index % columns, sticky="nsew", padx=4, pady=4)
        self.cards[record.id] = card
        self.rendered_ids.add(record.id)
        image_box = tk.Label(card, bg="#0a0d12", height=9)
        image_box.pack(fill="both", expand=True, padx=1, pady=1)
        try:
            photo = self._thumbnail_photo(record)
            self.photos[record.id] = photo
            image_box.configure(image=photo, height=145)
        except OSError:
            image_box.configure(text="Preview unavailable", fg=COLORS["muted"])
        meta = tk.Frame(card, bg=COLORS["panel"])
        meta.pack(fill="x", padx=7, pady=6)
        tk.Label(meta, text=record.filename, bg=COLORS["panel"], fg=COLORS["text"], font=("Segoe UI", 9), anchor="w").pack(fill="x")
        lower = tk.Frame(meta, bg=COLORS["panel"])
        lower.pack(fill="x", pady=(3, 0))
        tk.Label(lower, text=f"{record.width}×{record.height}", bg=COLORS["panel"], fg=COLORS["muted"], font=("Segoe UI", 8)).pack(side="left")
        status_label = tk.Label(lower, text=record.status.upper()[:1], bg=STATUS_COLOR.get(record.status, COLORS["dim"]), fg="#101215", font=("Segoe UI Semibold", 8), padx=4)
        status_label.pack(side="right")
        self.status_labels[record.id] = status_label
        if record.duplicate_of:
            tk.Label(lower, text="DUP", bg=COLORS["purple_dark"], fg="white", font=("Segoe UI Semibold", 7), padx=3).pack(side="right", padx=3)
        elif record.near_duplicate_of:
            tk.Label(lower, text="NEAR", bg=COLORS["purple_dark"], fg="white", font=("Segoe UI Semibold", 7), padx=3).pack(side="right", padx=3)
        self._bind_click(card, record.id)

    def _thumbnail_photo(self, record) -> ImageTk.PhotoImage:
        source = self.project.image_path(record)
        cache_dir = self.project.root / "metadata" / "thumbnails"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached = cache_dir / f"{record.id}.jpg"
        if not cached.exists() or cached.stat().st_mtime_ns < source.stat().st_mtime_ns:
            with Image.open(source) as image:
                image.thumbnail((230, 145), Image.Resampling.LANCZOS)
                if image.mode != "RGB":
                    background = Image.new("RGB", image.size, "#0a0d12")
                    if "A" in image.getbands():
                        background.paste(image, mask=image.getchannel("A"))
                    else:
                        background.paste(image.convert("RGB"))
                    image = background
                image.save(cached, "JPEG", quality=82, optimize=True)
        with Image.open(cached) as image:
            return ImageTk.PhotoImage(image.copy())

    def _update_count_and_paging(self) -> None:
        total = len(self.visible_records)
        shown = sum(record.id in self.rendered_ids for record in self.visible_records)
        suffix = f" · showing {shown}" if shown < total else ""
        self.count_label.configure(text=f"{total} image{'s' if total != 1 else ''}{suffix}")
        self.load_more_button.configure(state="normal" if shown < total else "disabled")

    def _bind_click(self, widget, record_id: str) -> None:
        widget.bind("<Button-1>", lambda event, value=record_id: self.select(value, event.state))
        for child in widget.winfo_children():
            self._bind_click(child, record_id)

    def select(self, record_id: str, state: int = 0) -> None:
        ctrl = bool(state & 0x0004)
        if ctrl:
            if record_id in self.selected:
                self.selected.remove(record_id)
            else:
                self.selected.add(record_id)
        else:
            self.selected = {record_id}
        for value, card in self.cards.items():
            card.configure(highlightbackground=COLORS["purple"] if value in self.selected else COLORS["border"])
        self._update_selection()
        self.show_details(record_id)

    def _update_selection(self) -> None:
        self.selection_label.configure(text=f"{len(self.selected)} selected")

    def show_details(self, record_id: str) -> None:
        record = self.project.get(record_id) if self.project else None
        if not record:
            return
        try:
            with Image.open(self.project.image_path(record)) as image:
                image.thumbnail((330, 250), Image.Resampling.LANCZOS)
                self.preview_photo = ImageTk.PhotoImage(image.copy())
            self.preview.configure(image=self.preview_photo, text="", height=250)
        except OSError:
            self.preview.configure(image="", text="Preview unavailable")
        duplicate = self.project.get(record.duplicate_of) if record.duplicate_of else None
        near_duplicate = self.project.get(record.near_duplicate_of) if record.near_duplicate_of else None
        score = "Not scored" if record.eve_score is None else f"{record.eve_score:.2f}"
        query_score = "Not scored" if record.query_similarity is None else f"{record.query_similarity:.2f}"
        positive_score = "Not scored" if record.positive_similarity is None else f"{record.positive_similarity:.2f}"
        negative_score = "Not scored" if record.negative_similarity is None else f"{record.negative_similarity:.2f}"
        details = (
            f"Filename:  {record.filename}\n"
            f"Status:  {record.status.title()}\n"
            f"Resolution:  {record.width} × {record.height}\n"
            f"Format:  {record.format}\n"
            f"Size:  {record.file_size / 1024:.1f} KB\n"
            f"Source:  {record.source}\n"
            f"Source title:  {record.source_title or 'Not available'}\n"
            f"Author:  {record.author or 'Not available'}\n"
            f"License:  {record.license_name or 'Not specified'}\n"
            f"EVE score:  {score}\n"
            f"Query similarity:  {query_score}\n"
            f"Positive similarity:  {positive_score}\n"
            f"Negative similarity:  {negative_score}\n"
            f"Duplicate:  {duplicate.filename if duplicate else 'No'}\n"
            f"Near duplicate:  {near_duplicate.filename if near_duplicate else 'No'}\n"
            f"Flags:  {', '.join(record.quality_flags) or 'None'}\n"
            f"Imported:  {record.imported_at}"
        )
        self.details_text.configure(state="normal")
        self.details_text.delete("1.0", "end")
        self.details_text.insert("1.0", details)
        self.details_text.configure(state="disabled")
        self.caption.delete("1.0", "end")
        self.caption.insert("1.0", record.caption)

    def set_status(self, status: str) -> None:
        if not self.project or not self.selected:
            return
        changed_ids = set(self.selected)
        for record_id in changed_ids:
            record = self.project.get(record_id)
            if record:
                record.status = status
        self.project.save()
        self.loaded_signature = self._project_signature()
        self.app.refresh_project_summary()
        self.app.set_status(f"Moved {len(changed_ids)} image(s) to {status.title()}")
        active_view = self.status_filter.get().lower()
        for record_id in changed_ids:
            label = self.status_labels.get(record_id)
            if label:
                label.configure(text=status.upper()[:1], bg=STATUS_COLOR.get(status, COLORS["dim"]))
            if active_view in {"accepted", "uncertain", "rejected"} and active_view != status:
                card = self.cards.pop(record_id, None)
                if card:
                    card.destroy()
                self.status_labels.pop(record_id, None)
                self.photos.pop(record_id, None)
                self.rendered_ids.discard(record_id)
        self.selected.clear()
        self.visible_records = self.filtered_records()
        self._reflow_cards()
        for card in self.cards.values():
            card.configure(highlightbackground=COLORS["border"])
        self._update_selection()
        self._update_count_and_paging()

    def _reflow_cards(self) -> None:
        ordered = [record.id for record in self.visible_records if record.id in self.cards]
        for index, record_id in enumerate(ordered):
            self.cards[record_id].grid_configure(row=index // 4, column=index % 4)

    def save_caption(self) -> None:
        if not self.project or len(self.selected) != 1:
            messagebox.showinfo("Select one image", "Select one image before saving its caption.", parent=self)
            return
        record = self.project.get(next(iter(self.selected)))
        if record:
            self.project.set_caption(record, self.caption.get("1.0", "end").strip())
            self.app.set_status(f"Saved caption for {record.filename}")

    def delete_selected(self) -> None:
        if not self.project or not self.selected:
            return
        if not messagebox.askyesno(
            "Remove Images",
            f"Remove {len(self.selected)} selected image(s) from the master dataset?\n\nA recovery copy will be kept in the project's metadata/trash folder.",
            icon="warning",
            parent=self,
        ):
            return
        try:
            count = self.project.remove_records(self.selected)
        except Exception as exc:
            messagebox.showerror("Could not delete images", str(exc), parent=self)
            return
        self.selected.clear()
        self.app.refresh_project_summary()
        self.app.set_status(f"Removed {count} image(s); recovery copies are in metadata/trash")
        self.refresh()

    def _one_record(self):
        if not self.project or len(self.selected) != 1:
            messagebox.showinfo("Select one image", "Select exactly one image for this action.", parent=self)
            return None
        return self.project.get(next(iter(self.selected)))

    def open_image(self) -> None:
        record = self._one_record()
        if record:
            os.startfile(self.project.image_path(record))

    def open_source(self) -> None:
        record = self._one_record()
        if not record:
            return
        if record.source_page or record.source_url:
            webbrowser.open(record.source_page or record.source_url)
        elif record.source_page and Path(record.source_page).exists():
            os.startfile(record.source_page)
        else:
            messagebox.showinfo("Source unavailable", "This image has no source URL or accessible source folder.", parent=self)

    def rename_image(self) -> None:
        record = self._one_record()
        if not record:
            return
        name = simpledialog.askstring("Rename Image", "New filename:", initialvalue=record.filename, parent=self)
        if not name or name == record.filename:
            return
        clean = Path(name).name
        if not Path(clean).suffix:
            clean += Path(record.filename).suffix
        target = self.project.root / "images" / clean
        if target.exists():
            messagebox.showerror("Name already used", "An image with that filename already exists.", parent=self)
            return
        try:
            old_caption = self.project.caption_path(record)
            self.project.image_path(record).rename(target)
            record.filename = clean
            new_caption = self.project.caption_path(record)
            if old_caption.exists():
                old_caption.rename(new_caption)
            self.project.save()
            self.refresh()
        except OSError as exc:
            messagebox.showerror("Could not rename image", str(exc), parent=self)

    def on_show(self) -> None:
        if self.loaded_signature != self._project_signature():
            self.refresh()

    def on_project_changed(self) -> None:
        self.selected.clear()
        self.current_id = None
        self.loaded_signature = None
        self.caption.delete("1.0", "end")
