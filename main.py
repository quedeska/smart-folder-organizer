"""Akıllı Klasör Düzenleyici doğrudan çalıştırma giriş noktası."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from folder_organizer.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
