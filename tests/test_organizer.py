"""Unit and end-to-end CLI tests for Smart Folder Organizer."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from folder_organizer import FolderOrganizer, OrganizeOptions  # noqa: E402
from folder_organizer.cli import main as cli_main  # noqa: E402
from folder_organizer.gui import _compute_ui_scale, _enable_high_dpi_awareness  # noqa: E402


class TestFolderOrganizer(unittest.TestCase):
    def setUp(self) -> None:
        self.organizer = FolderOrganizer()

    def test_category_organization_default_en_and_optional_tr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            en_dir = Path(tmp) / "en_default"
            tr_dir = Path(tmp) / "tr_optional"
            en_dir.mkdir()
            tr_dir.mkdir()

            for folder in (en_dir, tr_dir):
                (folder / "photo.jpg").write_bytes(b"img")
                (folder / "report.pdf").write_bytes(b"pdf")
                (folder / "script.py").write_text("print(1)", encoding="utf-8")
                (folder / "unknown.xyz").write_text("?", encoding="utf-8")

            # Default options must produce English folder names
            en_plan = self.organizer.organize(en_dir, OrganizeOptions())
            self.assertTrue(en_plan.executed)
            self.assertEqual(len(en_plan.actions), 4)
            self.assertTrue((en_dir / "Images" / "photo.jpg").is_file())
            self.assertTrue((en_dir / "Documents" / "report.pdf").is_file())
            self.assertTrue((en_dir / "Code & Data" / "script.py").is_file())
            self.assertTrue((en_dir / "Others" / "unknown.xyz").is_file())

            # Explicit Turkish option still supported
            tr_plan = self.organizer.organize(tr_dir, OrganizeOptions(strategy="category", lang="tr"))
            self.assertEqual(len(tr_plan.actions), 4)
            self.assertTrue((tr_dir / "Görseller" / "photo.jpg").is_file())
            self.assertTrue((tr_dir / "Belgeler" / "report.pdf").is_file())
            self.assertTrue((tr_dir / "Kod ve Veri" / "script.py").is_file())
            self.assertTrue((tr_dir / "Diğer" / "unknown.xyz").is_file())

    def test_dry_run_does_not_modify_disk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample = root / "document.pdf"
            sample.write_bytes(b"content")

            plan = self.organizer.organize(root, OrganizeOptions(dry_run=True))
            self.assertFalse(plan.executed)
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue(sample.is_file())
            self.assertFalse((root / "Documents").exists())
            self.assertFalse((root / FolderOrganizer.HISTORY_FILENAME).exists())

    def test_collision_safe_renaming(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "Documents"
            docs.mkdir()
            (docs / "report.pdf").write_bytes(b"old-content")
            (root / "report.pdf").write_bytes(b"new-content")

            plan = self.organizer.organize(root, OrganizeOptions())
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue(plan.actions[0].renamed_on_collision)
            self.assertEqual((docs / "report.pdf").read_bytes(), b"old-content")
            self.assertEqual((docs / "report (1).pdf").read_bytes(), b"new-content")

    def test_skips_temp_downloads_and_system_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "active.crdownload").write_bytes(b"downloading")
            (root / "chunk.part").write_bytes(b"partial")
            (root / "desktop.ini").write_text("[.ShellClassInfo]", encoding="utf-8")
            (root / ".hidden_file.txt").write_text("secret", encoding="utf-8")
            (root / "normal.txt").write_text("hello", encoding="utf-8")

            plan = self.organizer.organize(root, OrganizeOptions())
            self.assertEqual(len(plan.actions), 1)
            self.assertEqual(plan.skipped_count, 4)
            self.assertTrue((root / "active.crdownload").is_file())
            self.assertTrue((root / "chunk.part").is_file())
            self.assertTrue((root / "desktop.ini").is_file())
            self.assertTrue((root / ".hidden_file.txt").is_file())
            self.assertTrue((root / "Documents" / "normal.txt").is_file())

    def test_duplicate_detection_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a_original.txt").write_bytes(b"ABCDEF123456")
            (root / "b_copy.txt").write_bytes(b"ABCDEF123456")
            # Same byte length but different content — must NOT be flagged as duplicate
            (root / "c_different.txt").write_bytes(b"ZZZZZZ999999")

            plan = self.organizer.organize(root, OrganizeOptions(detect_duplicates=True))
            self.assertEqual(len(plan.actions), 3)
            self.assertTrue((root / "Documents" / "a_original.txt").is_file())
            self.assertTrue((root / "Duplicates" / "b_copy.txt").is_file())
            self.assertTrue((root / "Documents" / "c_different.txt").is_file())

    def test_undo_restores_files_and_cleans_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "music.mp3").write_bytes(b"ID3")
            (root / "archive.zip").write_bytes(b"PK")

            plan = self.organizer.organize(root, OrganizeOptions())
            self.assertIsNotNone(plan.run_id)
            self.assertTrue((root / "Audio" / "music.mp3").is_file())
            self.assertTrue((root / "Archives" / "archive.zip").is_file())

            undo = self.organizer.undo_last(root)
            self.assertEqual(undo.restored_count, 2)
            self.assertEqual(undo.skipped_count, 0)
            self.assertEqual(undo.removed_empty_dirs, 2)
            self.assertTrue((root / "music.mp3").is_file())
            self.assertTrue((root / "archive.zip").is_file())
            self.assertFalse((root / "Audio").exists())
            self.assertFalse((root / "Archives").exists())

    def test_strategies_date_category_date_and_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixed_ts = datetime(2025, 6, 15, 12, 0, 0).timestamp()

            # 1. date strategy
            d1 = Path(tmp) / "date_case"
            d1.mkdir()
            f1 = d1 / "photo.png"
            f1.write_bytes(b"png")
            os.utime(f1, (fixed_ts, fixed_ts))
            self.organizer.organize(d1, OrganizeOptions(strategy="date"))
            self.assertTrue((d1 / "2025" / "2025-06" / "photo.png").is_file())

            # 2. category-date strategy (English default)
            d2 = Path(tmp) / "cat_date_case"
            d2.mkdir()
            f2 = d2 / "photo.png"
            f2.write_bytes(b"png")
            os.utime(f2, (fixed_ts, fixed_ts))
            self.organizer.organize(d2, OrganizeOptions(strategy="category-date"))
            self.assertTrue((d2 / "Images" / "2025-06" / "photo.png").is_file())

            # 3. size strategy (English default)
            d3 = Path(tmp) / "size_case"
            d3.mkdir()
            (d3 / "small.txt").write_bytes(b"x" * 100)
            (d3 / "medium.bin").write_bytes(b"x" * (2 * 1024 * 1024))
            self.organizer.organize(d3, OrganizeOptions(strategy="size"))
            self.assertTrue((d3 / "Small (Under 1 MB)" / "small.txt").is_file())
            self.assertTrue((d3 / "Medium (1 MB - 100 MB)" / "medium.bin").is_file())

    def test_custom_config_patterns_extensions_and_ignore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "rules.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "extensions": {".customext": "Custom Files"},
                        "patterns": [{"pattern": "*invoice*", "folder": "Invoices"}],
                        "ignore": ["*.bak", "rules.json"],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (root / "electric_invoice_2026.pdf").write_bytes(b"pdf")
            (root / "data.customext").write_bytes(b"data")
            (root / "backup.bak").write_bytes(b"bak")

            self.organizer.organize(root, OrganizeOptions(config_path=cfg_path))
            self.assertTrue((root / "Invoices" / "electric_invoice_2026.pdf").is_file())
            self.assertTrue((root / "Custom Files" / "data.customext").is_file())
            self.assertTrue((root / "backup.bak").is_file())

    def test_older_than_filter_and_clean_empty_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "old_folder"
            sub.mkdir()

            old_file = sub / "old.txt"
            old_file.write_text("old", encoding="utf-8")
            old_ts = time.time() - (10 * 86400)
            os.utime(old_file, (old_ts, old_ts))

            new_file = root / "new.txt"
            new_file.write_text("new", encoding="utf-8")

            plan = self.organizer.organize(
                root,
                OrganizeOptions(older_than_days=5, recursive=True, clean_empty_dirs=True),
            )
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue((root / "Documents" / "old.txt").is_file())
            self.assertTrue(new_file.is_file())
            self.assertFalse(sub.exists())
            self.assertEqual(plan.cleaned_dirs, 1)

    def test_git_repo_safety_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "note.txt").write_text("test", encoding="utf-8")

            with self.assertRaises(PermissionError):
                self.organizer.organize(root, OrganizeOptions())

            plan = self.organizer.organize(root, OrganizeOptions(force_git_repo=True))
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue((root / "Documents" / "note.txt").is_file())

    def test_recursive_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "mixed"
            sub.mkdir()
            (sub / "photo.jpg").write_bytes(b"img")
            (root / "note.txt").write_text("txt", encoding="utf-8")

            first = self.organizer.organize(root, OrganizeOptions(recursive=True, clean_empty_dirs=True))
            self.assertEqual(len(first.actions), 2)

            second = self.organizer.organize(root, OrganizeOptions(recursive=True))
            self.assertEqual(len(second.actions), 0)

    def test_cli_demo_organize_and_undo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            demo_dir = Path(tmp) / "demo"
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(cli_main([str(demo_dir), "--create-demo"]), 0)
                self.assertEqual(cli_main([str(demo_dir), "--dry-run", "--duplicates"]), 0)
                self.assertEqual(cli_main([str(demo_dir), "--duplicates"]), 0)
                self.assertEqual(cli_main([str(demo_dir), "--history"]), 0)
                self.assertEqual(cli_main([str(demo_dir), "--undo"]), 0)

            self.assertTrue((demo_dir / "notes_original.txt").is_file())
            self.assertTrue((demo_dir / "notes_copy.txt").is_file())
            self.assertTrue((demo_dir / "unfinished_download.crdownload").is_file())
            self.assertFalse((demo_dir / "Duplicates").exists())

    def test_cli_missing_path_with_flag_returns_error(self) -> None:
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            code = cli_main(["--dry-run"])
        self.assertEqual(code, 1)
        self.assertIn("Target folder path is required", err_buf.getvalue())

    def test_cli_no_args_prints_help(self) -> None:
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            code = cli_main([])
        self.assertEqual(code, 0)
        self.assertIn("usage: folder-organizer", out_buf.getvalue())

    def test_frozen_executable_zero_args_launches_gui(self) -> None:
        with patch.object(sys, "frozen", True, create=True):
            with patch("folder_organizer.gui.launch_gui") as mock_gui:
                self.assertEqual(cli_main([]), 0)
                mock_gui.assert_called_once_with(initial_dir=None)

            with patch("folder_organizer.gui.launch_gui") as mock_gui:
                self.assertEqual(cli_main(["-psn_0_12345"]), 0)
                mock_gui.assert_called_once_with(initial_dir=None)

    def test_high_dpi_scaling_helpers(self) -> None:
        self.assertEqual(_compute_ui_scale(96.0), 1.0)
        self.assertEqual(_compute_ui_scale(120.0), 1.25)
        self.assertEqual(_compute_ui_scale(144.0), 1.5)
        self.assertEqual(_compute_ui_scale(72.0), 1.0)
        _enable_high_dpi_awareness()


if __name__ == "__main__":
    unittest.main()
