from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ..components import Card, Page
from ..theme import text_widget


class CaptionPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.current_id = None
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(2, 10))
        ttk.Label(header, text="Caption Manager", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="4. CAPTION", style="Section.TLabel").pack(side="right")
        toolbar = Card(self, padding=10)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Caption mode", style="PanelMuted.TLabel").pack(side="left")
        self.mode = tk.StringVar(value="Manual caption")
        ttk.Combobox(toolbar, textvariable=self.mode, state="readonly", width=24, values=("Keep source tags", "Automatic caption (backend required)", "Simple training caption", "Manual caption", "No caption")).pack(side="left", padx=8)
        ttk.Label(toolbar, text="Captions are stored as sidecar .txt files and in EVE metadata.", style="PanelMuted.TLabel").pack(side="left", padx=10)
        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, pady=10)
        list_card = Card(body, padding=8)
        editor = Card(body, padding=14)
        body.add(list_card, weight=3)
        body.add(editor, weight=4)
        self.tree = ttk.Treeview(list_card, columns=("status", "caption"), show="headings", selectmode="extended")
        self.tree.heading("status", text="Status")
        self.tree.heading("caption", text="Filename / caption")
        self.tree.column("status", width=90, anchor="center")
        self.tree.column("caption", width=500)
        scrollbar = ttk.Scrollbar(list_card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.load_selected)
        ttk.Label(editor, text="EDIT CAPTION", style="Section.TLabel").pack(anchor="w")
        self.filename = ttk.Label(editor, text="Select an image", style="Panel.TLabel", font=("Segoe UI Semibold", 12))
        self.filename.pack(anchor="w", pady=(8, 5))
        self.caption = text_widget(editor, height=8)
        self.caption.pack(fill="x")
        buttons = ttk.Frame(editor, style="Panel.TFrame")
        buttons.pack(fill="x", pady=(8, 18))
        ttk.Button(buttons, text="Save Caption", style="Accent.TButton", command=self.save).pack(side="left")
        ttk.Button(buttons, text="Use Source Tags", command=self.use_tags).pack(side="left", padx=8)
        ttk.Label(editor, text="BULK EDIT SELECTED IMAGES", style="Section.TLabel").pack(anchor="w", pady=(5, 8))
        self.bulk_text = tk.StringVar()
        ttk.Entry(editor, textvariable=self.bulk_text).pack(fill="x")
        bulk = ttk.Frame(editor, style="Panel.TFrame")
        bulk.pack(fill="x", pady=8)
        ttk.Button(bulk, text="Add to Beginning", command=lambda: self.bulk("prefix")).pack(side="left", padx=(0, 5))
        ttk.Button(bulk, text="Add to End", command=lambda: self.bulk("suffix")).pack(side="left", padx=5)
        ttk.Button(bulk, text="Remove Text", command=lambda: self.bulk("remove")).pack(side="left", padx=5)
        ttk.Button(bulk, text="Clear Captions", style="Danger.TButton", command=lambda: self.bulk("clear")).pack(side="left", padx=5)
        ttk.Label(editor, text="Tip: use Ctrl or Shift in the list to select multiple images.", style="PanelMuted.TLabel").pack(anchor="w", pady=(3, 0))

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        if not self.project:
            return
        for record in self.project.records:
            summary = record.caption if record.caption else "— no caption —"
            self.tree.insert("", "end", iid=record.id, values=(record.status.title(), f"{record.filename}   ·   {summary}"))

    def load_selected(self, _event=None) -> None:
        selection = self.tree.selection()
        if not self.project or not selection:
            return
        self.current_id = selection[-1]
        record = self.project.get(self.current_id)
        if record:
            self.filename.configure(text=record.filename)
            self.caption.delete("1.0", "end")
            self.caption.insert("1.0", record.caption)

    def save(self) -> None:
        if not self.project or not self.current_id:
            return
        record = self.project.get(self.current_id)
        if record:
            self.project.set_caption(record, self.caption.get("1.0", "end").strip())
            self.refresh()
            self.tree.selection_set(record.id)
            self.app.set_status(f"Saved caption for {record.filename}")

    def use_tags(self) -> None:
        if not self.project or not self.current_id:
            return
        record = self.project.get(self.current_id)
        if record:
            self.caption.delete("1.0", "end")
            self.caption.insert("1.0", ", ".join(record.tags))

    def bulk(self, operation: str) -> None:
        if not self.project:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Nothing selected", "Select one or more images in the list first.", parent=self)
            return
        value = self.bulk_text.get()
        if operation != "clear" and not value:
            return
        for record_id in selection:
            record = self.project.get(record_id)
            if not record:
                continue
            if operation == "prefix":
                caption = f"{value}{', ' if record.caption else ''}{record.caption}"
            elif operation == "suffix":
                caption = f"{record.caption}{', ' if record.caption else ''}{value}"
            elif operation == "remove":
                caption = record.caption.replace(value, "").replace("  ", " ").strip(" ,")
            else:
                caption = ""
            self.project.set_caption(record, caption)
        self.refresh()
        self.app.set_status(f"Updated {len(selection)} caption(s)")

    def on_show(self) -> None:
        self.refresh()

    def on_project_changed(self) -> None:
        self.current_id = None
        self.caption.delete("1.0", "end")
        self.filename.configure(text="Select an image")
