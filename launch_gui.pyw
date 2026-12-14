"""Windowless double-click launcher for Smart Folder Organizer Desktop GUI."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from folder_organizer.gui import launch_gui  # noqa: E402

if __name__ == "__main__":
    launch_gui()
