"""Command-line interface (CLI) for Smart Folder Organizer."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .categories import format_size
from .core import VALID_LANGUAGES, VALID_STRATEGIES, FolderOrganizer, OrganizeOptions, OrganizePlan


def _configure_console_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="folder-organizer",
        description=(
            "Smart, reversible (Undo-enabled) automatic folder organizer with CLI and Desktop GUI."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py                                Launch Desktop GUI directly\n"
            "  python main.py --gui                          Launch Desktop GUI\n"
            "  python main.py ./demo --create-demo           Create safe sample files\n"
            "  python main.py ./demo --dry-run               Preview moves without changing files\n"
            "  python main.py ./demo --duplicates            Organize files and isolate duplicates\n"
            "  python main.py ./demo --by date               Organize by date (YYYY/YYYY-MM)\n"
            "  python main.py ./demo --undo                  Undo the most recent run\n"
        ),
    )

    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        help="Target folder path to organize",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch the Tkinter desktop GUI",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Simulate organization and show preview without moving files",
    )
    parser.add_argument(
        "-b",
        "--by",
        choices=VALID_STRATEGIES,
        default="category",
        help="Organization strategy (default: category)",
    )
    parser.add_argument(
        "-l",
        "--lang",
        choices=VALID_LANGUAGES,
        default="en",
        help="Language for generated category folder names (default: en)",
    )
    parser.add_argument(
        "-d",
        "--duplicates",
        action="store_true",
        help="Detect exact SHA-256 duplicates and isolate them into Duplicates/",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Scan files inside subdirectories as well",
    )
    parser.add_argument(
        "-c",
        "--clean-empty",
        action="store_true",
        help="Remove empty subdirectories left behind after organizing",
    )
    parser.add_argument(
        "--include-hidden",
        action="store_true",
        help="Include hidden/dot files during scanning",
    )
    parser.add_argument(
        "--older-than",
        type=float,
        default=None,
        metavar="DAYS",
        help="Only organize files older than the specified number of days",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        metavar="FILE",
        help="Path to custom JSON rules file (default: .organizer.json in target folder)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow organizing a folder that contains .git",
    )
    parser.add_argument(
        "-u",
        "--undo",
        action="store_true",
        help="Undo the most recent organization run in the target folder",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="List recorded organization runs in the target folder",
    )
    parser.add_argument(
        "-w",
        "--watch",
        action="store_true",
        help="Continuously watch the target folder and organize new files",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=5.0,
        metavar="SECONDS",
        help="Polling interval in seconds for --watch mode (default: 5.0)",
    )
    parser.add_argument(
        "--create-demo",
        action="store_true",
        help="Create realistic sample files in the target folder for safe testing",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    return parser


def _print_plan(plan: OrganizePlan, dry_run: bool) -> None:
    mode_label = "PREVIEW (Dry-Run)" if dry_run else "APPLIED"
    print("=" * 72)
    print(f"Mode     : {mode_label}")
    print(f"Folder   : {plan.target_dir}")
    print(f"Strategy : {plan.strategy}")
    print("=" * 72)

    if not plan.actions:
        print(f"No files to move. (Skipped: {plan.skipped_count})")
        if plan.cleaned_dirs:
            print(f"Cleaned empty folders: {plan.cleaned_dirs}")
        return

    print(f"{'Category / Target':<32} | {'Files':>7} | {'Total Size':>14}")
    print("-" * 60)
    for category, (count, size_bytes) in plan.category_summary.items():
        print(f"{category:<32} | {count:>7} | {format_size(size_bytes):>14}")
    print("-" * 60)
    print(f"{'TOTAL':<32} | {len(plan.actions):>7} | {format_size(plan.total_bytes):>14}")
    print()

    print("File Moves:")
    for action in plan.actions:
        src_rel = action.source.relative_to(plan.target_dir)
        dst_rel = action.destination.relative_to(plan.target_dir)
        badges: list[str] = []
        if action.is_duplicate:
            badges.append("[DUPLICATE]")
        if action.renamed_on_collision:
            badges.append("[RENAMED]")
        suffix = f" {' '.join(badges)}" if badges else ""
        print(f"  {src_rel} -> {dst_rel}{suffix}")

    if plan.errors:
        print("\nWarnings / Errors:")
        for err in plan.errors:
            print(f"  ! {err}")

    print()
    print(f"Skipped files: {plan.skipped_count}")
    if plan.cleaned_dirs:
        print(f"Cleaned empty folders: {plan.cleaned_dirs}")

    if dry_run:
        print("Note: --dry-run is active; no changes were made on disk.")
    elif plan.run_id:
        print(f"Run ID: {plan.run_id}")
        print(f'To undo: python main.py "{plan.target_dir}" --undo')


def main(argv: list[str] | None = None) -> int:
    _configure_console_encoding()
    raw_argv = sys.argv[1:] if argv is None else list(argv)
    parser = build_parser()
    args = parser.parse_args(raw_argv)

    if args.gui:
        from .gui import launch_gui

        launch_gui(initial_dir=args.path)
        return 0

    if len(raw_argv) == 0:
        try:
            import tkinter as tk
            from .gui import launch_gui

            launch_gui(initial_dir=None)
            return 0
        except (ImportError, tk.TclError):
            parser.print_help()
            return 0

    if args.path is None:
        print(
            "Error: Target folder path is required for CLI commands "
            "(or run with --gui / no arguments to open the desktop app).",
            file=sys.stderr,
        )
        return 1

    organizer = FolderOrganizer()

    try:
        if args.create_demo:
            created = organizer.create_demo_folder(args.path)
            print(f"Created {len(created)} sample files in: {args.path.expanduser().resolve()}")
            print(f'Preview with: python main.py "{args.path}" --dry-run --duplicates')
            return 0

        if args.history:
            runs = organizer.get_history(args.path)
            if not runs:
                print("No recorded organization history found in this folder.")
                return 0
            print(f"Recorded Organization History ({len(runs)} run(s)):")
            print("-" * 68)
            print(f"{'ID':<10} | {'Timestamp':<26} | {'Strategy':<14} | {'Files':>6}")
            print("-" * 68)
            for run in reversed(runs):
                print(
                    f"{run.get('run_id', '-'):<10} | "
                    f"{run.get('timestamp', '-'):<26} | "
                    f"{run.get('strategy', '-'):<14} | "
                    f"{len(run.get('moves', [])):>6}"
                )
            return 0

        if args.undo:
            result = organizer.undo_last(args.path)
            print("=" * 60)
            print(f"Reverted Run ID       : {result.run_id} ({result.timestamp})")
            print(f"Restored Files        : {result.restored_count}")
            print(f"Skipped Entries       : {result.skipped_count}")
            print(f"Removed Empty Folders : {result.removed_empty_dirs}")
            print("=" * 60)
            return 0

        options = OrganizeOptions(
            strategy=args.by,
            lang=args.lang,
            dry_run=args.dry_run,
            detect_duplicates=args.duplicates,
            recursive=args.recursive,
            clean_empty_dirs=args.clean_empty,
            include_hidden=args.include_hidden,
            older_than_days=args.older_than,
            config_path=args.config,
            force_git_repo=args.force,
        )

        if args.watch:
            print(
                f"Watching folder: {args.path.expanduser().resolve()} "
                f"(Interval: {args.interval}s) - Press Ctrl+C to stop"
            )

            def _on_cycle(plan: OrganizePlan) -> None:
                if plan.actions:
                    _print_plan(plan, dry_run=options.dry_run)

            try:
                organizer.watch(args.path, options, interval=args.interval, on_cycle=_on_cycle)
            except KeyboardInterrupt:
                print("\nFolder watching stopped by user.")
            return 0

        plan = organizer.organize(args.path, options)
        _print_plan(plan, dry_run=options.dry_run)
        return 0

    except (FileNotFoundError, NotADirectoryError, PermissionError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
