"""Akıllı Klasör Düzenleyici birim ve uçtan uca CLI testleri."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from folder_organizer import FolderOrganizer, OrganizeOptions  # noqa: E402
from folder_organizer.cli import main as cli_main  # noqa: E402


class TestFolderOrganizer(unittest.TestCase):
    def setUp(self) -> None:
        self.organizer = FolderOrganizer()

    def test_category_organization_tr_and_en(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tr_dir = Path(tmp) / "tr_case"
            en_dir = Path(tmp) / "en_case"
            tr_dir.mkdir()
            en_dir.mkdir()

            for folder in (tr_dir, en_dir):
                (folder / "foto.jpg").write_bytes(b"img")
                (folder / "rapor.pdf").write_bytes(b"pdf")
                (folder / "script.py").write_text("print(1)", encoding="utf-8")
                (folder / "bilinmeyen.xyz").write_text("?", encoding="utf-8")

            tr_plan = self.organizer.organize(tr_dir, OrganizeOptions(strategy="category", lang="tr"))
            self.assertTrue(tr_plan.executed)
            self.assertEqual(len(tr_plan.actions), 4)
            self.assertTrue((tr_dir / "Görseller" / "foto.jpg").is_file())
            self.assertTrue((tr_dir / "Belgeler" / "rapor.pdf").is_file())
            self.assertTrue((tr_dir / "Kod ve Veri" / "script.py").is_file())
            self.assertTrue((tr_dir / "Diğer" / "bilinmeyen.xyz").is_file())

            en_plan = self.organizer.organize(en_dir, OrganizeOptions(strategy="category", lang="en"))
            self.assertEqual(len(en_plan.actions), 4)
            self.assertTrue((en_dir / "Images" / "foto.jpg").is_file())
            self.assertTrue((en_dir / "Documents" / "rapor.pdf").is_file())
            self.assertTrue((en_dir / "Code & Data" / "script.py").is_file())
            self.assertTrue((en_dir / "Others" / "bilinmeyen.xyz").is_file())

    def test_dry_run_does_not_modify_disk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample = root / "belge.pdf"
            sample.write_bytes(b"content")

            plan = self.organizer.organize(root, OrganizeOptions(dry_run=True))
            self.assertFalse(plan.executed)
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue(sample.is_file())
            self.assertFalse((root / "Belgeler").exists())
            self.assertFalse((root / FolderOrganizer.HISTORY_FILENAME).exists())

    def test_collision_safe_renaming(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "Belgeler"
            docs.mkdir()
            (docs / "rapor.pdf").write_bytes(b"eski-icerik")
            (root / "rapor.pdf").write_bytes(b"yeni-icerik")

            plan = self.organizer.organize(root, OrganizeOptions(strategy="category", lang="tr"))
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue(plan.actions[0].renamed_on_collision)
            self.assertEqual((docs / "rapor.pdf").read_bytes(), b"eski-icerik")
            self.assertEqual((docs / "rapor (1).pdf").read_bytes(), b"yeni-icerik")

    def test_skips_temp_downloads_and_system_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "aktif.crdownload").write_bytes(b"downloading")
            (root / "parca.part").write_bytes(b"partial")
            (root / "desktop.ini").write_text("[.ShellClassInfo]", encoding="utf-8")
            (root / ".gizli_dosya.txt").write_text("secret", encoding="utf-8")
            (root / "normal.txt").write_text("hello", encoding="utf-8")

            plan = self.organizer.organize(root, OrganizeOptions())
            self.assertEqual(len(plan.actions), 1)
            self.assertEqual(plan.skipped_count, 4)
            self.assertTrue((root / "aktif.crdownload").is_file())
            self.assertTrue((root / "parca.part").is_file())
            self.assertTrue((root / "desktop.ini").is_file())
            self.assertTrue((root / ".gizli_dosya.txt").is_file())
            self.assertTrue((root / "Belgeler" / "normal.txt").is_file())

    def test_duplicate_detection_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a_orijinal.txt").write_bytes(b"ABCDEF123456")
            (root / "b_kopya.txt").write_bytes(b"ABCDEF123456")
            # Aynı uzunlukta ama farklı içerik — kopya sayılmamalı
            (root / "c_farkli.txt").write_bytes(b"ZZZZZZ999999")

            plan = self.organizer.organize(root, OrganizeOptions(detect_duplicates=True, lang="tr"))
            self.assertEqual(len(plan.actions), 3)
            self.assertTrue((root / "Belgeler" / "a_orijinal.txt").is_file())
            self.assertTrue((root / "Kopyalar" / "b_kopya.txt").is_file())
            self.assertTrue((root / "Belgeler" / "c_farkli.txt").is_file())

    def test_undo_restores_files_and_cleans_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "muzik.mp3").write_bytes(b"ID3")
            (root / "arsiv.zip").write_bytes(b"PK")

            plan = self.organizer.organize(root, OrganizeOptions())
            self.assertIsNotNone(plan.run_id)
            self.assertTrue((root / "Ses ve Müzik" / "muzik.mp3").is_file())
            self.assertTrue((root / "Arşivler" / "arsiv.zip").is_file())

            undo = self.organizer.undo_last(root)
            self.assertEqual(undo.restored_count, 2)
            self.assertEqual(undo.skipped_count, 0)
            self.assertEqual(undo.removed_empty_dirs, 2)
            self.assertTrue((root / "muzik.mp3").is_file())
            self.assertTrue((root / "arsiv.zip").is_file())
            self.assertFalse((root / "Ses ve Müzik").exists())
            self.assertFalse((root / "Arşivler").exists())

    def test_strategies_date_category_date_and_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixed_ts = datetime(2025, 6, 15, 12, 0, 0).timestamp()

            # 1. date stratejisi
            d1 = Path(tmp) / "date_case"
            d1.mkdir()
            f1 = d1 / "foto.png"
            f1.write_bytes(b"png")
            os.utime(f1, (fixed_ts, fixed_ts))
            self.organizer.organize(d1, OrganizeOptions(strategy="date"))
            self.assertTrue((d1 / "2025" / "2025-06" / "foto.png").is_file())

            # 2. category-date stratejisi
            d2 = Path(tmp) / "cat_date_case"
            d2.mkdir()
            f2 = d2 / "foto.png"
            f2.write_bytes(b"png")
            os.utime(f2, (fixed_ts, fixed_ts))
            self.organizer.organize(d2, OrganizeOptions(strategy="category-date", lang="tr"))
            self.assertTrue((d2 / "Görseller" / "2025-06" / "foto.png").is_file())

            # 3. size stratejisi
            d3 = Path(tmp) / "size_case"
            d3.mkdir()
            (d3 / "kucuk.txt").write_bytes(b"x" * 100)
            (d3 / "orta.bin").write_bytes(b"x" * (2 * 1024 * 1024))
            self.organizer.organize(d3, OrganizeOptions(strategy="size", lang="en"))
            self.assertTrue((d3 / "Small (Under 1 MB)" / "kucuk.txt").is_file())
            self.assertTrue((d3 / "Medium (1 MB - 100 MB)" / "orta.bin").is_file())

    def test_custom_config_patterns_extensions_and_ignore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "rules.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "extensions": {".customext": "Özel Uzantılar"},
                        "patterns": [{"pattern": "*fatura*", "folder": "Faturalar"}],
                        "ignore": ["*.bak", "rules.json"],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (root / "elektrik_fatura_2026.pdf").write_bytes(b"pdf")
            (root / "veri.customext").write_bytes(b"data")
            (root / "yedek.bak").write_bytes(b"bak")

            self.organizer.organize(root, OrganizeOptions(config_path=cfg_path))
            self.assertTrue((root / "Faturalar" / "elektrik_fatura_2026.pdf").is_file())
            self.assertTrue((root / "Özel Uzantılar" / "veri.customext").is_file())
            self.assertTrue((root / "yedek.bak").is_file())

    def test_older_than_filter_and_clean_empty_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "eski_klasor"
            sub.mkdir()

            old_file = sub / "eski.txt"
            old_file.write_text("old", encoding="utf-8")
            old_ts = time.time() - (10 * 86400)
            os.utime(old_file, (old_ts, old_ts))

            new_file = root / "yeni.txt"
            new_file.write_text("new", encoding="utf-8")

            plan = self.organizer.organize(
                root,
                OrganizeOptions(older_than_days=5, recursive=True, clean_empty_dirs=True),
            )
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue((root / "Belgeler" / "eski.txt").is_file())
            self.assertTrue(new_file.is_file())
            self.assertFalse(sub.exists())
            self.assertEqual(plan.cleaned_dirs, 1)

    def test_git_repo_safety_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "not.txt").write_text("test", encoding="utf-8")

            with self.assertRaises(PermissionError):
                self.organizer.organize(root, OrganizeOptions())

            plan = self.organizer.organize(root, OrganizeOptions(force_git_repo=True))
            self.assertEqual(len(plan.actions), 1)
            self.assertTrue((root / "Belgeler" / "not.txt").is_file())

    def test_recursive_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "karisik"
            sub.mkdir()
            (sub / "foto.jpg").write_bytes(b"img")
            (root / "not.txt").write_text("txt", encoding="utf-8")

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

            self.assertTrue((demo_dir / "notlar_orijinal.txt").is_file())
            self.assertTrue((demo_dir / "notlar_kopya.txt").is_file())
            self.assertTrue((demo_dir / "yarim_kalan_indirme.crdownload").is_file())
            self.assertFalse((demo_dir / "Kopyalar").exists())


if __name__ == "__main__":
    unittest.main()
