from __future__ import annotations

import logging
import os
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import __version__
from .core.project import DatasetProject, ProjectError
from .core.settings import SettingsStore
from .ui.theme import COLORS, configure_theme


class EveApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("EVE Dataset Manager")
        self.geometry("1500x900")
        self.minsize(1100, 680)
        configure_theme(self)
        self.settings_store = SettingsStore()
        self.log_path = self._configure_logging()
        self.project: DatasetProject | None = None
        self.current_page = "Dashboard"
        self.nav_buttons: dict[str, ttk.Button] = {}
        self.pages: dict[str, ttk.Frame] = {}
        self._build_menu()
        self._build_shell()
        self._build_pages()
        self.show_page("Dashboard")

    @staticmethod
    def _configure_logging() -> Path:
        log_dir = Path(os.getenv("APPDATA", Path.home())) / "EVE Dataset Manager" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        path = log_dir / "eve.log"
        logging.basicConfig(
            filename=path,
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            encoding="utf-8",
        )
        logging.info("EVE Dataset Manager started")
        return path

    def report_callback_exception(self, exc, value, traceback) -> None:
        logging.getLogger("eve.ui").exception("Unhandled interface error", exc_info=(exc, value, traceback))
        messagebox.showerror(
            "EVE ran into a problem",
            f"The action could not be completed. Your technical log is here:\n{self.log_path}\n\n{value}",
            parent=self,
        )

    def _build_menu(self) -> None:
        menu = tk.Menu(self, tearoff=False, bg=COLORS["panel"], fg=COLORS["text"], activebackground=COLORS["purple_dark"], activeforeground="white")
        project_menu = tk.Menu(menu, tearoff=False, bg=COLORS["panel"], fg=COLORS["text"], activebackground=COLORS["purple_dark"], activeforeground="white")
        project_menu.add_command(label="New Dataset…", command=self.create_project)
        project_menu.add_command(label="Open Dataset…", command=self.open_project)
        project_menu.add_separator()
        project_menu.add_command(label="Rename Current Dataset…", command=self.rename_project)
        project_menu.add_command(label="Delete Current Dataset…", command=self.delete_project)
        project_menu.add_separator()
        project_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="Project", menu=project_menu)
        menu.add_command(label="Help", command=self.show_about)
        self.config(menu=menu)

    def _build_shell(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        sidebar = ttk.Frame(self, style="Sidebar.TFrame", width=226, padding=(13, 18))
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        ttk.Label(sidebar, text="◉  EVE", font=("Segoe UI Semibold", 25), background=COLORS["sidebar"], foreground=COLORS["text"]).pack(anchor="w", padx=7)
        ttk.Label(sidebar, text="Universal Dataset Workstation", font=("Segoe UI", 9), background=COLORS["sidebar"], foreground=COLORS["muted"]).pack(anchor="w", padx=9, pady=(0, 23))
        nav = [
            ("Dashboard", "⌂"),
            ("Dataset Collector", "⌕"),
            ("Dataset Browser", "▦"),
            ("EVE Filter", "▽"),
            ("Caption Manager", "▤"),
            ("Dataset Inspector", "◫"),
            ("Export Dataset", "⇧"),
            ("Settings", "⚙"),
        ]
        for name, icon in nav:
            button = ttk.Button(sidebar, text=f"{icon}   {name}", command=lambda value=name: self.show_page(value))
            button.pack(fill="x", pady=2)
            self.nav_buttons[name] = button
        ttk.Frame(sidebar, style="Sidebar.TFrame").pack(fill="both", expand=True)
        self.project_card = tk.Frame(sidebar, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["border"])
        self.project_card.pack(fill="x", pady=(14, 0))
        self.project_name_label = tk.Label(self.project_card, text="No project open", bg=COLORS["panel"], fg=COLORS["purple_soft"], font=("Segoe UI Semibold", 10), anchor="w", padx=11, pady=10)
        self.project_name_label.pack(fill="x")
        self.project_stats_label = tk.Label(self.project_card, text="Create or open a dataset\nto begin.", bg=COLORS["panel"], fg=COLORS["muted"], font=("Segoe UI", 9), justify="left", anchor="w", padx=11, pady=3)
        self.project_stats_label.pack(fill="x")
        card_actions = tk.Frame(self.project_card, bg=COLORS["panel"])
        card_actions.pack(fill="x", padx=8, pady=8)
        ttk.Button(card_actions, text="＋ New", command=self.create_project).pack(side="left", expand=True, fill="x", padx=(0, 3))
        ttk.Button(card_actions, text="Open", command=self.open_project).pack(side="left", expand=True, fill="x", padx=(3, 0))
        self.workspace = ttk.Frame(self)
        self.workspace.grid(row=0, column=1, sticky="nsew")
        self.workspace.rowconfigure(0, weight=1)
        self.workspace.columnconfigure(0, weight=1)
        self.status = tk.Frame(self, bg="#11151a", height=30, highlightthickness=1, highlightbackground=COLORS["border"])
        self.status.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.status_message = tk.StringVar(value="Ready")
        tk.Label(self.status, textvariable=self.status_message, bg="#11151a", fg=COLORS["muted"], font=("Segoe UI", 9)).pack(side="left", padx=14, pady=5)
        tk.Label(self.status, text=f"EVE Dataset Manager v{__version__}", bg="#11151a", fg=COLORS["dim"], font=("Segoe UI", 9)).pack(side="right", padx=14)

    def _build_pages(self) -> None:
        from .ui.pages.browser import BrowserPage
        from .ui.pages.captions import CaptionPage
        from .ui.pages.collector import CollectorPage
        from .ui.pages.dashboard import DashboardPage
        from .ui.pages.export import ExportPage
        from .ui.pages.filtering import FilterPage
        from .ui.pages.inspector import InspectorPage
        from .ui.pages.settings import SettingsPage

        classes = {
            "Dashboard": DashboardPage,
            "Dataset Collector": CollectorPage,
            "Dataset Browser": BrowserPage,
            "EVE Filter": FilterPage,
            "Caption Manager": CaptionPage,
            "Dataset Inspector": InspectorPage,
            "Export Dataset": ExportPage,
            "Settings": SettingsPage,
        }
        for name, cls in classes.items():
            page = cls(self.workspace, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[name] = page

    def show_page(self, name: str) -> None:
        self.current_page = name
        page = self.pages[name]
        page.tkraise()
        page.on_show()
        for nav_name, button in self.nav_buttons.items():
            button.configure(style="Accent.TButton" if nav_name == name else "TButton")

    def set_status(self, message: str) -> None:
        self.status_message.set(message)

    def create_project(self) -> None:
        name = simpledialog.askstring("New Dataset", "Name your dataset:", parent=self)
        if not name:
            return
        default = Path(self.settings_store.get("dataset_directory"))
        default.mkdir(parents=True, exist_ok=True)
        try:
            self.set_project(DatasetProject.create(default, name))
            self.show_page("Dataset Collector")
        except (ProjectError, OSError) as exc:
            messagebox.showerror("Could not create dataset", str(exc), parent=self)

    def open_project(self) -> None:
        folder = filedialog.askdirectory(title="Open EVE Dataset", initialdir=self.settings_store.get("dataset_directory"), parent=self)
        if not folder:
            return
        try:
            self.set_project(DatasetProject(Path(folder)))
            self.show_page("Dashboard")
        except ProjectError as exc:
            messagebox.showerror("Could not open dataset", str(exc), parent=self)

    def set_project(self, project: DatasetProject) -> None:
        self.project = project
        self.refresh_project_summary()
        self.set_status(f"Opened {project.name}")
        for page in self.pages.values():
            callback = getattr(page, "on_project_changed", None)
            if callback:
                callback()

    def refresh_project_summary(self) -> None:
        if not self.project:
            self.project_name_label.configure(text="No project open")
            self.project_stats_label.configure(text="Create or open a dataset\nto begin.")
            return
        stats = self.project.stats()
        self.project_name_label.configure(text=self.project.name)
        self.project_stats_label.configure(
            text=f"Total images     {stats.get('total', 0)}\nAccepted         {stats.get('accepted', 0)}\nUncertain        {stats.get('uncertain', 0)}\nRejected         {stats.get('rejected', 0)}\nDuplicates       {stats.get('duplicates', 0)}"
        )

    def rename_project(self) -> None:
        if not self.project:
            self.show_no_project_message()
            return
        name = simpledialog.askstring("Rename Dataset", "New display name:", initialvalue=self.project.name, parent=self)
        if name:
            try:
                self.project.rename(name)
                self.refresh_project_summary()
                self.pages[self.current_page].on_show()
            except ProjectError as exc:
                messagebox.showerror("Could not rename dataset", str(exc), parent=self)

    def delete_project(self) -> None:
        if not self.project:
            self.show_no_project_message()
            return
        project = self.project
        answer = messagebox.askyesno(
            "Delete Dataset",
            f"Permanently delete '{project.name}' and all files inside it?\n\nThis cannot be undone.",
            icon="warning",
            parent=self,
        )
        if not answer:
            return
        try:
            resolved = project.root.resolve()
            if not (resolved / "project.json").is_file() or resolved.parent == resolved:
                raise ProjectError("The project location failed the safety check.")
            shutil.rmtree(resolved)
            self.project = None
            self.refresh_project_summary()
            self.show_page("Dashboard")
        except (OSError, ProjectError) as exc:
            messagebox.showerror("Could not delete dataset", str(exc), parent=self)

    def show_no_project_message(self) -> None:
        if messagebox.askyesno("No Dataset Open", "Create a dataset project now?", parent=self):
            self.create_project()

    def show_about(self) -> None:
        messagebox.showinfo("About EVE", f"EVE Dataset Manager {__version__}\n\nA neutral master-dataset workstation.\nCollect → Review → Filter → Caption → Inspect → Export", parent=self)


def run() -> None:
    app = EveApp()
    app.mainloop()
