"""Akıllı Klasör Düzenleyici (Smart Folder Organizer)."""

from .config import CustomConfig, PatternRule, load_config
from .core import (
    FolderOrganizer,
    MoveAction,
    OrganizeOptions,
    OrganizePlan,
    UndoResult,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "CustomConfig",
    "PatternRule",
    "load_config",
    "FolderOrganizer",
    "OrganizeOptions",
    "OrganizePlan",
    "MoveAction",
    "UndoResult",
]
