"""Core engine for Smart Folder Organizer (planning, moving, duplicate detection, and undo)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .categories import (
    DUPLICATE_LABELS,
    SYSTEM_FILENAMES,
    TEMP_EXTENSIONS,
    get_category_folder,
    get_size_folder,
)
from .config import CustomConfig, is_ignored_by_config, load_config, match_pattern_rule

VALID_STRATEGIES = ("category", "date", "category-date", "size")
VALID_LANGUAGES = ("en", "tr")
PROTECTED_INTERNAL_FILES = {".organizer_history.json", ".organizer.json"}


@dataclass
class OrganizeOptions:
    """Configuration options for an organization run."""

    strategy: str = "category"
    lang: str = "en"
    dry_run: bool = False
    detect_duplicates: bool = False
    recursive: bool = False
    clean_empty_dirs: bool = False
    include_hidden: bool = False
    older_than_days: float | None = None
    config_path: Path | None = None
    force_git_repo: bool = False


@dataclass
class MoveAction:
    """Represents a single planned or executed file move."""

    source: Path
    destination: Path
    category: str
    size_bytes: int
    is_duplicate: bool = False
    renamed_on_collision: bool = False


@dataclass
class OrganizePlan:
    """Result of planning or executing a folder organization run."""

    target_dir: Path
    strategy: str
    actions: list[MoveAction] = field(default_factory=list)
    skipped_count: int = 0
    total_bytes: int = 0
    category_summary: dict[str, tuple[int, int]] = field(default_factory=dict)
    executed: bool = False
    run_id: str | None = None
    cleaned_dirs: int = 0
    errors: list[str] = field(default_factory=list)


@dataclass
class UndoResult:
    """Summary of reverting the most recent organization run."""

    run_id: str
    timestamp: str
    restored_count: int
    skipped_count: int
    removed_empty_dirs: int


class FolderOrganizer:
    """Safe, previewable, and reversible folder organizer."""

    HISTORY_FILENAME = ".organizer_history.json"
    MAX_HISTORY_ENTRIES = 20

    def _validate_target(self, target_dir: Path, force_git_repo: bool) -> Path:
        resolved = Path(target_dir).expanduser().resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Target folder not found: {resolved}")
        if not resolved.is_dir():
            raise NotADirectoryError(f"Target path is not a directory: {resolved}")
        if (resolved / ".git").exists() and not force_git_repo:
            raise PermissionError(
                "Target folder is a Git repository (contains .git). "
                "Operation blocked for safety; pass --force to override."
            )
        return resolved

    @staticmethod
    def _is_hidden(file_path: Path, st_result: os.stat_result) -> bool:
        if file_path.name.startswith("."):
            return True
        attrs = getattr(st_result, "st_file_attributes", 0)
        hidden_flag = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2)
        return bool(attrs & hidden_flag)

    @staticmethod
    def _sha256_file(file_path: Path) -> str:
        digest = hashlib.sha256()
        with file_path.open("rb") as handle:
            while True:
                chunk = handle.read(65536)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()

    def _collect_candidates(
        self,
        target_dir: Path,
        options: OrganizeOptions,
        custom_config: CustomConfig,
    ) -> tuple[list[tuple[Path, os.stat_result]], int]:
        candidates: list[tuple[Path, os.stat_result]] = []
        skipped = 0
        now = time.time()
        min_age_seconds = (
            options.older_than_days * 86400.0 if options.older_than_days is not None else None
        )

        if options.recursive:
            raw_files: list[Path] = []
            for dirpath, dirnames, filenames in os.walk(target_dir):
                dirnames[:] = [d for d in dirnames if d != ".git"]
                current_dir = Path(dirpath)
                for name in filenames:
                    raw_files.append(current_dir / name)
        else:
            raw_files = [entry for entry in target_dir.iterdir() if entry.is_file() or entry.is_symlink()]

        raw_files.sort(key=lambda p: str(p.relative_to(target_dir)).lower())

        for file_path in raw_files:
            if file_path.is_symlink() or not file_path.is_file():
                skipped += 1
                continue

            lower_name = file_path.name.lower()
            if lower_name in PROTECTED_INTERNAL_FILES or lower_name in SYSTEM_FILENAMES:
                skipped += 1
                continue

            if file_path.suffix.lower() in TEMP_EXTENSIONS:
                skipped += 1
                continue

            try:
                st_res = file_path.stat()
            except OSError:
                skipped += 1
                continue

            if not options.include_hidden and self._is_hidden(file_path, st_res):
                skipped += 1
                continue

            if is_ignored_by_config(file_path.name, custom_config.ignore):
                skipped += 1
                continue

            if min_age_seconds is not None and (now - st_res.st_mtime) < min_age_seconds:
                skipped += 1
                continue

            candidates.append((file_path, st_res))

        return candidates, skipped

    def _find_duplicates(self, candidates: list[tuple[Path, os.stat_result]]) -> set[Path]:
        """Group files by size and hash only size-matching candidates with SHA-256."""
        size_buckets: dict[int, list[Path]] = defaultdict(list)
        for file_path, st_res in candidates:
            if st_res.st_size > 0:
                size_buckets[st_res.st_size].append(file_path)

        duplicates: set[Path] = set()
        for paths in size_buckets.values():
            if len(paths) < 2:
                continue
            seen_hashes: dict[str, Path] = {}
            for file_path in paths:
                try:
                    file_hash = self._sha256_file(file_path)
                except OSError:
                    continue
                if file_hash in seen_hashes:
                    duplicates.add(file_path)
                else:
                    seen_hashes[file_hash] = file_path
        return duplicates

    @staticmethod
    def _resolve_destination_dir(
        target_dir: Path,
        file_path: Path,
        st_res: os.stat_result,
        options: OrganizeOptions,
        custom_config: CustomConfig,
        is_duplicate: bool,
    ) -> tuple[Path, str]:
        if is_duplicate:
            dup_label = DUPLICATE_LABELS.get(options.lang, DUPLICATE_LABELS["en"])
            return target_dir / dup_label, dup_label

        pattern_folder = match_pattern_rule(file_path.name, custom_config.patterns)
        if pattern_folder:
            return target_dir / pattern_folder, pattern_folder

        mtime_dt = datetime.fromtimestamp(st_res.st_mtime)
        if options.strategy == "category":
            cat_folder = get_category_folder(
                file_path.suffix, lang=options.lang, custom_ext_map=custom_config.extensions
            )
            return target_dir / cat_folder, cat_folder

        if options.strategy == "date":
            year = mtime_dt.strftime("%Y")
            year_month = mtime_dt.strftime("%Y-%m")
            rel_label = f"{year}/{year_month}"
            return target_dir / year / year_month, rel_label

        if options.strategy == "category-date":
            cat_folder = get_category_folder(
                file_path.suffix, lang=options.lang, custom_ext_map=custom_config.extensions
            )
            year_month = mtime_dt.strftime("%Y-%m")
            rel_label = f"{cat_folder}/{year_month}"
            return target_dir / cat_folder / year_month, rel_label

        if options.strategy == "size":
            size_folder = get_size_folder(st_res.st_size, lang=options.lang)
            return target_dir / size_folder, size_folder

        raise ValueError(
            f"Invalid organization strategy: {options.strategy!r}. "
            f"Supported: {', '.join(VALID_STRATEGIES)}"
        )

    @staticmethod
    def _resolve_collision(
        dest_dir: Path,
        filename: str,
        reserved_paths: set[Path],
    ) -> tuple[Path, bool]:
        candidate = dest_dir / filename
        if not candidate.exists() and candidate not in reserved_paths:
            reserved_paths.add(candidate)
            return candidate, False

        stem = Path(filename).stem
        suffix = Path(filename).suffix
        counter = 1
        while True:
            numbered = dest_dir / f"{stem} ({counter}){suffix}"
            if not numbered.exists() and numbered not in reserved_paths:
                reserved_paths.add(numbered)
                return numbered, True
            counter += 1

    def build_plan(self, target_dir: Path, options: OrganizeOptions) -> OrganizePlan:
        """Compute the organization plan without making any disk changes."""
        if options.strategy not in VALID_STRATEGIES:
            raise ValueError(
                f"Invalid organization strategy: {options.strategy!r}. "
                f"Supported: {', '.join(VALID_STRATEGIES)}"
            )
        if options.lang not in VALID_LANGUAGES:
            raise ValueError(
                f"Invalid language: {options.lang!r}. "
                f"Supported: {', '.join(VALID_LANGUAGES)}"
            )

        resolved_target = self._validate_target(target_dir, options.force_git_repo)
        custom_config = load_config(options.config_path, resolved_target)
        candidates, skipped = self._collect_candidates(resolved_target, options, custom_config)

        duplicate_paths = self._find_duplicates(candidates) if options.detect_duplicates else set()

        actions: list[MoveAction] = []
        reserved_paths: set[Path] = set()
        summary_counts: dict[str, int] = defaultdict(int)
        summary_bytes: dict[str, int] = defaultdict(int)
        total_bytes = 0

        for file_path, st_res in candidates:
            is_dup = file_path in duplicate_paths
            dest_dir, category_label = self._resolve_destination_dir(
                resolved_target, file_path, st_res, options, custom_config, is_dup
            )

            if file_path.parent.resolve() == dest_dir.resolve():
                skipped += 1
                continue

            dest_path, renamed = self._resolve_collision(dest_dir, file_path.name, reserved_paths)
            actions.append(
                MoveAction(
                    source=file_path,
                    destination=dest_path,
                    category=category_label,
                    size_bytes=st_res.st_size,
                    is_duplicate=is_dup,
                    renamed_on_collision=renamed,
                )
            )
            total_bytes += st_res.st_size
            summary_counts[category_label] += 1
            summary_bytes[category_label] += st_res.st_size

        category_summary = {
            cat: (summary_counts[cat], summary_bytes[cat])
            for cat in sorted(summary_counts.keys())
        }

        return OrganizePlan(
            target_dir=resolved_target,
            strategy=options.strategy,
            actions=actions,
            skipped_count=skipped,
            total_bytes=total_bytes,
            category_summary=category_summary,
            executed=False,
        )

    def _history_path(self, target_dir: Path) -> Path:
        return target_dir / self.HISTORY_FILENAME

    def get_history(self, target_dir: Path) -> list[dict]:
        """Return saved organization run history for target_dir."""
        resolved = Path(target_dir).expanduser().resolve()
        history_file = self._history_path(resolved)
        if not history_file.is_file():
            return []
        try:
            data = json.loads(history_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if isinstance(data, dict) and isinstance(data.get("runs"), list):
            return data["runs"]
        return []

    def _save_history(self, target_dir: Path, runs: list[dict]) -> None:
        history_file = self._history_path(target_dir)
        trimmed = runs[-self.MAX_HISTORY_ENTRIES :]
        if not trimmed:
            if history_file.exists():
                history_file.unlink()
            return
        payload = {"version": 1, "runs": trimmed}
        history_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _clean_empty_subdirectories(target_dir: Path) -> int:
        removed = 0
        for dirpath, _dirnames, _filenames in os.walk(target_dir, topdown=False):
            current = Path(dirpath)
            if current.resolve() == target_dir.resolve():
                continue
            if ".git" in current.relative_to(target_dir).parts:
                continue
            try:
                if not any(current.iterdir()):
                    current.rmdir()
                    removed += 1
            except OSError:
                continue
        return removed

    def organize(self, target_dir: Path, options: OrganizeOptions) -> OrganizePlan:
        """Build the plan and, unless dry_run is True, move files and record undo history."""
        plan = self.build_plan(target_dir, options)
        if options.dry_run:
            return plan

        completed_moves: list[dict[str, str]] = []
        executed_actions: list[MoveAction] = []

        for action in plan.actions:
            try:
                action.destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(action.source), str(action.destination))
                completed_moves.append(
                    {
                        "src": str(action.source.relative_to(plan.target_dir)),
                        "dst": str(action.destination.relative_to(plan.target_dir)),
                    }
                )
                executed_actions.append(action)
            except OSError as exc:
                plan.errors.append(f"{action.source.name}: {exc}")

        if completed_moves:
            run_id = uuid.uuid4().hex[:8]
            timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
            runs = self.get_history(plan.target_dir)
            runs.append(
                {
                    "run_id": run_id,
                    "timestamp": timestamp,
                    "strategy": options.strategy,
                    "moves": completed_moves,
                }
            )
            self._save_history(plan.target_dir, runs)
            plan.run_id = run_id

        plan.actions = executed_actions
        plan.executed = True

        if options.clean_empty_dirs:
            plan.cleaned_dirs = self._clean_empty_subdirectories(plan.target_dir)

        return plan

    @staticmethod
    def _resolve_restore_collision(original_path: Path) -> Path:
        if not original_path.exists():
            return original_path
        stem = original_path.stem
        suffix = original_path.suffix
        counter = 1
        while True:
            candidate = original_path.parent / f"{stem} (restored {counter}){suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def undo_last(self, target_dir: Path) -> UndoResult:
        """Safely revert the most recent recorded organization run in target_dir."""
        resolved = Path(target_dir).expanduser().resolve()
        if not resolved.is_dir():
            raise FileNotFoundError(f"Target folder not found: {resolved}")

        runs = self.get_history(resolved)
        if not runs:
            raise ValueError(f"No recorded organization run found to undo in: {resolved}")

        last_run = runs.pop()
        moves = last_run.get("moves", [])
        restored_count = 0
        skipped_count = 0
        touched_dirs: set[Path] = set()

        for move in reversed(moves):
            src_rel = move.get("src")
            dst_rel = move.get("dst")
            if not src_rel or not dst_rel:
                skipped_count += 1
                continue

            src_path = resolved / src_rel
            dst_path = resolved / dst_rel

            if not dst_path.exists():
                skipped_count += 1
                continue

            touched_dirs.add(dst_path.parent)
            target_restore = self._resolve_restore_collision(src_path)
            target_restore.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst_path), str(target_restore))
            restored_count += 1

        # Clean up emptied destination folders
        removed_dirs = 0
        for folder in sorted(touched_dirs, key=lambda p: len(p.parts), reverse=True):
            current = folder
            while current != resolved and resolved in current.parents:
                try:
                    if current.exists() and not any(current.iterdir()):
                        current.rmdir()
                        removed_dirs += 1
                    else:
                        break
                except OSError:
                    break
                current = current.parent

        self._save_history(resolved, runs)

        return UndoResult(
            run_id=str(last_run.get("run_id", "")),
            timestamp=str(last_run.get("timestamp", "")),
            restored_count=restored_count,
            skipped_count=skipped_count,
            removed_empty_dirs=removed_dirs,
        )

    def create_demo_folder(self, demo_dir: Path) -> list[Path]:
        """Generate realistic sample files so users can safely test the organizer."""
        resolved = Path(demo_dir).expanduser().resolve()
        if (resolved / ".git").exists():
            raise PermissionError("Cannot create demo files inside a Git repository.")

        resolved.mkdir(parents=True, exist_ok=True)
        duplicate_content = b"Sample file created to demonstrate SHA-256 duplicate detection.\n"
        sample_files: dict[str, bytes] = {
            "vacation_photo.jpg": b"\xff\xd8\xff\xe0demo-jpg",
            "screenshot_01.png": b"\x89PNG\r\n\x1a\ndemo-png",
            "project_report.pdf": b"%PDF-1.4\ndemo pdf",
            "invoice_2026_12.pdf": b"%PDF-1.4\nmonthly invoice",
            "budget_2026.xlsx": b"PK\x03\x04demo-xlsx",
            "pitch_deck.pptx": b"PK\x03\x04demo-pptx",
            "promo_video.mp4": b"\x00\x00\x00\x18ftypmp42",
            "podcast_episode_1.mp3": b"ID3demo-mp3",
            "backup_archive.zip": b"PK\x03\x04demo-zip",
            "automation_script.py": b"print('Hello World!')\n",
            "app_installer.exe": b"MZdemo-installer",
            "python_guide.epub": b"PK\x03\x04demo-epub",
            "logo_design.psd": b"8BPSdemo-psd",
            "notes_original.txt": duplicate_content,
            "notes_copy.txt": duplicate_content,
            "unfinished_download.crdownload": b"active-download-must-be-skipped",
        }

        created: list[Path] = []
        for filename, content in sample_files.items():
            file_path = resolved / filename
            file_path.write_bytes(content)
            created.append(file_path)

        return created

    def watch(
        self,
        target_dir: Path,
        options: OrganizeOptions,
        interval: float = 5.0,
        on_cycle: Callable[[OrganizePlan], None] | None = None,
        max_cycles: int | None = None,
    ) -> None:
        """Continuously poll target_dir and organize newly completed files."""
        resolved = self._validate_target(target_dir, options.force_git_repo)
        cycles = 0
        while True:
            plan = self.organize(resolved, options)
            if on_cycle is not None:
                on_cycle(plan)
            cycles += 1
            if max_cycles is not None and cycles >= max_cycles:
                break
            time.sleep(max(0.5, interval))
