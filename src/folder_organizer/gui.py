"""Desktop graphical user interface (Tkinter / TTK) for Smart Folder Organizer."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .categories import format_size
from .core import FolderOrganizer, OrganizeOptions, OrganizePlan

STRATEGY_OPTIONS: list[tuple[str, str]] = [
    ("By Category", "category"),
    ("By Date (YYYY/YYYY-MM)", "date"),
    ("By Category + Date", "category-date"),
    ("By File Size", "size"),
]

LANGUAGE_OPTIONS: list[tuple[str, str]] = [
    ("English", "en"),
    ("Turkish", "tr"),
]


def _enable_high_dpi_awareness() -> None:
    """Enable native High-DPI rendering on Windows before Tk initializes."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        # Windows 10 1703+: DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (-4)
        try:
            if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
                return
        except (AttributeError, OSError):
            pass

        # Windows 8.1+: PROCESS_PER_MONITOR_DPI_AWARE (2), fallback SYSTEM_DPI_AWARE (1)
        try:
            if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
                return
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            return
        except (AttributeError, OSError):
            pass

        # Legacy Windows fallback
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _compute_ui_scale(dpi: float) -> float:
    """Compute a clamped UI pixel scaling factor relative to 96 DPI."""
    if dpi <= 0:
        return 1.0
    return max(1.0, min(3.0, round(dpi / 96.0, 2)))


def _default_font_family() -> str:
    """Return a crisp, native UI font family for the current OS."""
    if sys.platform == "win32":
        return "Segoe UI"
    if sys.platform == "darwin":
        return "Helvetica Neue"
    return "DejaVu Sans"


class OrganizerApp(tk.Tk):
    """Modern dark-themed desktop application for Smart Folder Organizer."""

    BG_DARK = "#111827"
    BG_CARD = "#1f2937"
    BG_INPUT = "#0f172a"
    FG_PRIMARY = "#f9fafb"
    FG_MUTED = "#9ca3af"
    ACCENT = "#3b82f6"
    ACCENT_HOVER = "#2563eb"
    SUCCESS = "#10b981"

    def __init__(self, initial_dir: Path | None = None) -> None:
        _enable_high_dpi_awareness()
        super().__init__()
        self.organizer = FolderOrganizer()

        dpi = float(self.winfo_fpixels("1i"))
        if dpi > 0:
            self.tk.call("tk", "scaling", dpi / 72.0)
        self.ui_scale = _compute_ui_scale(dpi)
        self.font_family = _default_font_family()

        self.title(f"Smart Folder Organizer v{__version__}")

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(self._px(960), int(screen_w * 0.92))
        win_h = min(self._px(640), int(screen_h * 0.88))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(
            min(self._px(800), int(screen_w * 0.85)),
            min(self._px(540), int(screen_h * 0.80)),
        )
        self.configure(bg=self.BG_DARK)

        self.folder_var = tk.StringVar(
            value=str(initial_dir.expanduser().resolve()) if initial_dir else ""
        )
        self.strategy_label_var = tk.StringVar(value=STRATEGY_OPTIONS[0][0])
        self.lang_label_var = tk.StringVar(value=LANGUAGE_OPTIONS[0][0])
        self.duplicates_var = tk.BooleanVar(value=True)
        self.recursive_var = tk.BooleanVar(value=False)
        self.clean_empty_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(
            value="Ready. Select a folder and click 'Preview (Dry-Run)'."
        )

        self._configure_styles()
        self._build_ui()

    def _px(self, value: int) -> int:
        """Scale a 96-DPI base pixel value for the active monitor DPI."""
        return int(round(value * self.ui_scale))

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        f_family = self.font_family
        self.option_add("*TCombobox*Listbox.font", (f_family, 10))
        self.option_add("*TCombobox*Listbox.background", self.BG_INPUT)
        self.option_add("*TCombobox*Listbox.foreground", self.FG_PRIMARY)
        self.option_add("*TCombobox*Listbox.selectBackground", self.ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", self.FG_PRIMARY)

        style.configure("App.TFrame", background=self.BG_DARK)
        style.configure("Card.TFrame", background=self.BG_CARD)
        style.configure(
            "Title.TLabel",
            background=self.BG_DARK,
            foreground=self.FG_PRIMARY,
            font=(f_family, 17, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=self.BG_DARK,
            foreground=self.FG_MUTED,
            font=(f_family, 10),
        )
        style.configure(
            "Card.TLabel",
            background=self.BG_CARD,
            foreground=self.FG_PRIMARY,
            font=(f_family, 10, "bold"),
        )
        style.configure(
            "Card.TCheckbutton",
            background=self.BG_CARD,
            foreground=self.FG_PRIMARY,
            font=(f_family, 10),
        )
        style.map("Card.TCheckbutton", background=[("active", self.BG_CARD)])

        style.configure(
            "Dark.TCombobox",
            fieldbackground=self.BG_INPUT,
            background="#334155",
            foreground=self.FG_PRIMARY,
            arrowcolor=self.FG_PRIMARY,
            borderwidth=0,
            padding=(self._px(8), self._px(4)),
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", self.BG_INPUT)],
            foreground=[("readonly", self.FG_PRIMARY)],
            selectbackground=[("readonly", self.BG_INPUT)],
            selectforeground=[("readonly", self.FG_PRIMARY)],
        )

        style.configure(
            "Primary.TButton",
            background=self.ACCENT,
            foreground=self.FG_PRIMARY,
            font=(f_family, 10, "bold"),
            padding=(self._px(14), self._px(7)),
            borderwidth=0,
        )
        style.map("Primary.TButton", background=[("active", self.ACCENT_HOVER)])

        style.configure(
            "Success.TButton",
            background=self.SUCCESS,
            foreground="#06281e",
            font=(f_family, 10, "bold"),
            padding=(self._px(14), self._px(7)),
            borderwidth=0,
        )
        style.map("Success.TButton", background=[("active", "#059669")])

        style.configure(
            "Secondary.TButton",
            background="#374151",
            foreground=self.FG_PRIMARY,
            font=(f_family, 10),
            padding=(self._px(12), self._px(7)),
            borderwidth=0,
        )
        style.map("Secondary.TButton", background=[("active", "#4b5563")])

        style.configure(
            "Treeview",
            background=self.BG_INPUT,
            foreground=self.FG_PRIMARY,
            fieldbackground=self.BG_INPUT,
            rowheight=self._px(30),
            font=(f_family, 10),
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background="#334155",
            foreground=self.FG_PRIMARY,
            font=(f_family, 10, "bold"),
            relief="flat",
            padding=(self._px(6), self._px(5)),
        )
        style.map("Treeview", background=[("selected", "#1d4ed8")])

    def _build_ui(self) -> None:
        container = ttk.Frame(self, style="App.TFrame", padding=self._px(18))
        container.pack(fill=tk.BOTH, expand=True)

        # Header
        header = ttk.Frame(container, style="App.TFrame")
        header.pack(fill=tk.X, pady=(0, self._px(12)))
        ttk.Label(header, text="Smart Folder Organizer", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            header,
            text="Safe file organizer with Dry-Run preview, SHA-256 duplicate detection, and one-click Undo",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(self._px(2), 0))

        # Target Folder Card
        folder_card = ttk.Frame(container, style="Card.TFrame", padding=self._px(14))
        folder_card.pack(fill=tk.X, pady=(0, self._px(10)))
        ttk.Label(folder_card, text="Target Folder", style="Card.TLabel").pack(
            anchor=tk.W, pady=(0, self._px(6))
        )

        folder_row = ttk.Frame(folder_card, style="Card.TFrame")
        folder_row.pack(fill=tk.X)

        folder_entry = tk.Entry(
            folder_row,
            textvariable=self.folder_var,
            bg=self.BG_INPUT,
            fg=self.FG_PRIMARY,
            insertbackground=self.FG_PRIMARY,
            relief=tk.FLAT,
            font=(self.font_family, 10),
        )
        folder_entry.pack(
            side=tk.LEFT, fill=tk.X, expand=True, ipady=self._px(6), padx=(0, self._px(8))
        )

        ttk.Button(
            folder_row, text="Browse...", style="Secondary.TButton", command=self._browse_folder
        ).pack(side=tk.LEFT, padx=(0, self._px(6)))
        ttk.Button(
            folder_row,
            text="Create Demo Files",
            style="Secondary.TButton",
            command=self._create_demo,
        ).pack(side=tk.LEFT)

        # Settings Card
        opts_card = ttk.Frame(container, style="Card.TFrame", padding=self._px(14))
        opts_card.pack(fill=tk.X, pady=(0, self._px(10)))

        row1 = ttk.Frame(opts_card, style="Card.TFrame")
        row1.pack(fill=tk.X, pady=(0, self._px(10)))

        ttk.Label(row1, text="Organize Mode:", style="Card.TLabel").pack(
            side=tk.LEFT, padx=(0, self._px(8))
        )
        strategy_box = ttk.Combobox(
            row1,
            textvariable=self.strategy_label_var,
            values=[label for label, _ in STRATEGY_OPTIONS],
            state="readonly",
            width=26,
            font=(self.font_family, 10),
            style="Dark.TCombobox",
        )
        strategy_box.pack(side=tk.LEFT, padx=(0, self._px(20)))

        ttk.Label(row1, text="Folder Language:", style="Card.TLabel").pack(
            side=tk.LEFT, padx=(0, self._px(8))
        )
        lang_box = ttk.Combobox(
            row1,
            textvariable=self.lang_label_var,
            values=[label for label, _ in LANGUAGE_OPTIONS],
            state="readonly",
            width=14,
            font=(self.font_family, 10),
            style="Dark.TCombobox",
        )
        lang_box.pack(side=tk.LEFT)

        row2 = ttk.Frame(opts_card, style="Card.TFrame")
        row2.pack(fill=tk.X)

        ttk.Checkbutton(
            row2,
            text="Isolate Exact Duplicates (SHA-256)",
            variable=self.duplicates_var,
            style="Card.TCheckbutton",
        ).pack(side=tk.LEFT, padx=(0, self._px(16)))
        ttk.Checkbutton(
            row2,
            text="Scan Subfolders (Recursive)",
            variable=self.recursive_var,
            style="Card.TCheckbutton",
        ).pack(side=tk.LEFT, padx=(0, self._px(16)))
        ttk.Checkbutton(
            row2,
            text="Remove Empty Folders",
            variable=self.clean_empty_var,
            style="Card.TCheckbutton",
        ).pack(side=tk.LEFT)

        # Action Buttons
        actions_row = ttk.Frame(container, style="App.TFrame")
        actions_row.pack(fill=tk.X, pady=(0, self._px(10)))

        ttk.Button(
            actions_row,
            text="Preview (Dry-Run)",
            style="Primary.TButton",
            command=self._run_preview,
        ).pack(side=tk.LEFT, padx=(0, self._px(8)))

        ttk.Button(
            actions_row,
            text="Organize Now",
            style="Success.TButton",
            command=self._run_organize,
        ).pack(side=tk.LEFT, padx=(0, self._px(8)))

        ttk.Button(
            actions_row,
            text="Undo Last Run",
            style="Secondary.TButton",
            command=self._run_undo,
        ).pack(side=tk.RIGHT)

        # Preview / Results Table
        table_frame = ttk.Frame(container, style="Card.TFrame", padding=self._px(2))
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("file", "size", "target", "status")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        self.tree.heading("file", text="File")
        self.tree.heading("size", text="Size")
        self.tree.heading("target", text="Destination")
        self.tree.heading("status", text="Status")

        self.tree.column("file", width=self._px(270), anchor=tk.W)
        self.tree.column("size", width=self._px(105), anchor=tk.E)
        self.tree.column("target", width=self._px(360), anchor=tk.W)
        self.tree.column("status", width=self._px(155), anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Status Bar
        status_bar = ttk.Label(
            container,
            textvariable=self.status_var,
            style="Subtitle.TLabel",
            padding=(0, self._px(8), 0, 0),
        )
        status_bar.pack(fill=tk.X)

    def _browse_folder(self) -> None:
        chosen = filedialog.askdirectory(title="Select folder to organize")
        if chosen:
            self.folder_var.set(chosen)
            self.status_var.set(f"Selected folder: {chosen}")

    def _get_options(self, dry_run: bool) -> OrganizeOptions:
        strategy_map = dict(STRATEGY_OPTIONS)
        lang_map = dict(LANGUAGE_OPTIONS)
        return OrganizeOptions(
            strategy=strategy_map.get(self.strategy_label_var.get(), "category"),
            lang=lang_map.get(self.lang_label_var.get(), "en"),
            dry_run=dry_run,
            detect_duplicates=self.duplicates_var.get(),
            recursive=self.recursive_var.get(),
            clean_empty_dirs=self.clean_empty_var.get(),
        )

    def _get_target_path(self) -> Path | None:
        raw = self.folder_var.get().strip()
        if not raw:
            messagebox.showwarning("No Folder Selected", "Please select a target folder first.")
            return None
        return Path(raw)

    def _populate_table(self, plan: OrganizePlan, mode_tag: str) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)

        for action in plan.actions:
            src_rel = str(action.source.relative_to(plan.target_dir))
            dst_rel = str(action.destination.relative_to(plan.target_dir))
            tags: list[str] = [mode_tag]
            if action.is_duplicate:
                tags.append("Duplicate")
            if action.renamed_on_collision:
                tags.append("Renamed")
            self.tree.insert(
                "",
                tk.END,
                values=(src_rel, format_size(action.size_bytes), dst_rel, " / ".join(tags)),
            )

    def _create_demo(self) -> None:
        raw = self.folder_var.get().strip()
        if not raw:
            chosen = filedialog.askdirectory(title="Select folder for demo files")
            if not chosen:
                return
            self.folder_var.set(chosen)
            target = Path(chosen)
        else:
            target = Path(raw)

        try:
            created = self.organizer.create_demo_folder(target)
        except Exception as exc:
            messagebox.showerror("Error", str(exc))
            return

        self.status_var.set(
            f"Created {len(created)} demo files. Preview loaded below."
        )
        self._run_preview()

    def _run_preview(self) -> None:
        target = self._get_target_path()
        if target is None:
            return
        try:
            plan = self.organizer.build_plan(target, self._get_options(dry_run=True))
        except Exception as exc:
            messagebox.showerror("Preview Error", str(exc))
            return

        self._populate_table(plan, mode_tag="Preview")
        self.status_var.set(
            f"Preview: {len(plan.actions)} file(s) to move "
            f"({format_size(plan.total_bytes)}), {plan.skipped_count} skipped."
        )

    def _run_organize(self) -> None:
        target = self._get_target_path()
        if target is None:
            return
        try:
            plan = self.organizer.organize(target, self._get_options(dry_run=False))
        except Exception as exc:
            messagebox.showerror("Organize Error", str(exc))
            return

        self._populate_table(plan, mode_tag="Moved")
        if not plan.actions:
            self.status_var.set(
                f"No files to move. ({plan.skipped_count} file(s) skipped.)"
            )
            return

        self.status_var.set(
            f"Completed (ID: {plan.run_id}): organized {len(plan.actions)} file(s) "
            f"({format_size(plan.total_bytes)}), removed {plan.cleaned_dirs} empty folder(s)."
        )

    def _run_undo(self) -> None:
        target = self._get_target_path()
        if target is None:
            return
        try:
            result = self.organizer.undo_last(target)
        except Exception as exc:
            messagebox.showerror("Undo Error", str(exc))
            return

        for row in self.tree.get_children():
            self.tree.delete(row)

        self.status_var.set(
            f"Undone (ID: {result.run_id}): restored {result.restored_count} file(s), "
            f"removed {result.removed_empty_dirs} empty folder(s)."
        )


def launch_gui(initial_dir: Path | None = None) -> None:
    """Launch the Tkinter desktop application."""
    app = OrganizerApp(initial_dir=initial_dir)
    app.mainloop()
