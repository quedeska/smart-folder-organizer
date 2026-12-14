"""Özel JSON kural yapılandırma yükleyici (.organizer.json / --config)."""

from __future__ import annotations

import fnmatch
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class PatternRule:
    """Dosya adı desenine göre hedef klasör eşleştirme kuralı."""

    pattern: str
    folder: str


@dataclass
class CustomConfig:
    """Kullanıcı tanımlı uzantı, dosya adı deseni ve hariç tutma kuralları."""

    extensions: dict[str, str] = field(default_factory=dict)
    patterns: list[PatternRule] = field(default_factory=list)
    ignore: list[str] = field(default_factory=list)


def _normalize_ext(ext: str) -> str:
    cleaned = ext.strip().lower()
    if not cleaned:
        raise ValueError("Yapılandırma dosyasında boş uzantı anahtarı kullanılamaz.")
    return cleaned if cleaned.startswith(".") else f".{cleaned}"


def load_config(config_path: Path | None, target_dir: Path) -> CustomConfig:
    """Açıkça verilen yapılandırma dosyasını veya hedef klasördeki .organizer.json dosyasını yükler."""
    resolved_path: Path | None = None
    if config_path is not None:
        resolved_path = Path(config_path)
        if not resolved_path.is_file():
            raise ValueError(f"Yapılandırma dosyası bulunamadı: {resolved_path}")
    else:
        default_config = target_dir / ".organizer.json"
        if default_config.is_file():
            resolved_path = default_config

    if resolved_path is None:
        return CustomConfig()

    try:
        raw_data = json.loads(resolved_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Geçersiz JSON yapılandırması ({resolved_path}): {exc}") from exc

    if not isinstance(raw_data, dict):
        raise ValueError("Yapılandırma dosyası üst düzeyde bir JSON nesnesi olmalıdır.")

    extensions: dict[str, str] = {}
    raw_extensions = raw_data.get("extensions", {})
    if not isinstance(raw_extensions, dict):
        raise ValueError("'extensions' alanı bir nesne (uzantı -> klasör) olmalıdır.")
    for ext, folder in raw_extensions.items():
        if not isinstance(ext, str) or not isinstance(folder, str) or not folder.strip():
            raise ValueError(f"Geçersiz uzantı kuralı: {ext!r} -> {folder!r}")
        extensions[_normalize_ext(ext)] = folder.strip()

    patterns: list[PatternRule] = []
    raw_patterns = raw_data.get("patterns", [])
    if not isinstance(raw_patterns, list):
        raise ValueError("'patterns' alanı bir liste olmalıdır.")
    for item in raw_patterns:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("pattern"), str)
            or not isinstance(item.get("folder"), str)
            or not item["pattern"].strip()
            or not item["folder"].strip()
        ):
            raise ValueError(
                f"Geçersiz desen kuralı: {item!r}. Her öğe 'pattern' ve 'folder' içermelidir."
            )
        patterns.append(PatternRule(pattern=item["pattern"].strip(), folder=item["folder"].strip()))

    ignore: list[str] = []
    raw_ignore = raw_data.get("ignore", [])
    if not isinstance(raw_ignore, list):
        raise ValueError("'ignore' alanı bir liste olmalıdır.")
    for item in raw_ignore:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"Geçersiz hariç tutma deseni: {item!r}")
        ignore.append(item.strip())

    return CustomConfig(extensions=extensions, patterns=patterns, ignore=ignore)


def match_pattern_rule(filename: str, rules: list[PatternRule]) -> str | None:
    """Dosya adını büyük/küçük harf duyarsız olarak desen kurallarıyla eşleştirir."""
    lower_name = filename.lower()
    for rule in rules:
        if fnmatch.fnmatchcase(lower_name, rule.pattern.lower()):
            return rule.folder
    return None


def is_ignored_by_config(filename: str, ignore_patterns: list[str]) -> bool:
    """Dosyanın kullanıcı hariç tutma desenlerinden biriyle eşleşip eşleşmediğini döndürür."""
    lower_name = filename.lower()
    return any(fnmatch.fnmatchcase(lower_name, pattern.lower()) for pattern in ignore_patterns)
