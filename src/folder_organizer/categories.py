"""File categories, localized folder names, and size formatting helpers."""

from __future__ import annotations

CATEGORY_EXTENSIONS: dict[str, set[str]] = {
    "images": {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
        ".bmp", ".ico", ".tiff", ".tif", ".heic", ".raw", ".avif",
    },
    "documents": {
        ".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".md", ".tex", ".log",
    },
    "spreadsheets": {
        ".xls", ".xlsx", ".csv", ".ods", ".tsv",
    },
    "presentations": {
        ".ppt", ".pptx", ".odp", ".key",
    },
    "videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
        ".webm", ".m4v", ".mpeg", ".mpg",
    },
    "audio": {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma", ".opus",
    },
    "archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".tgz",
    },
    "code": {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".json",
        ".xml", ".yaml", ".yml", ".sql", ".sh", ".ps1", ".bat", ".c",
        ".cpp", ".h", ".cs", ".java", ".go", ".rs", ".php", ".rb",
        ".ipynb", ".toml", ".ini",
    },
    "installers": {
        ".exe", ".msi", ".apk", ".dmg", ".pkg", ".deb", ".rpm", ".appimage",
    },
    "ebooks": {
        ".epub", ".mobi", ".azw3", ".djvu", ".cbr", ".cbz",
    },
    "fonts": {
        ".ttf", ".otf", ".woff", ".woff2", ".eot",
    },
    "design": {
        ".psd", ".ai", ".xd", ".fig", ".sketch", ".blend",
        ".stl", ".obj", ".fbx", ".dwg",
    },
}

CATEGORY_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "images": "Images",
        "documents": "Documents",
        "spreadsheets": "Spreadsheets",
        "presentations": "Presentations",
        "videos": "Videos",
        "audio": "Audio",
        "archives": "Archives",
        "code": "Code & Data",
        "installers": "Installers",
        "ebooks": "E-Books",
        "fonts": "Fonts",
        "design": "Design & 3D",
        "others": "Others",
    },
    "tr": {
        "images": "Görseller",
        "documents": "Belgeler",
        "spreadsheets": "Tablolar",
        "presentations": "Sunumlar",
        "videos": "Videolar",
        "audio": "Ses ve Müzik",
        "archives": "Arşivler",
        "code": "Kod ve Veri",
        "installers": "Kurulum Dosyaları",
        "ebooks": "E-Kitaplar",
        "fonts": "Fontlar",
        "design": "Tasarım ve 3D",
        "others": "Diğer",
    },
}

DUPLICATE_LABELS: dict[str, str] = {
    "en": "Duplicates",
    "tr": "Kopyalar",
}

SIZE_TIER_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "small": "Small (Under 1 MB)",
        "medium": "Medium (1 MB - 100 MB)",
        "large": "Large (100 MB - 1 GB)",
        "huge": "Huge (Over 1 GB)",
    },
    "tr": {
        "small": "Küçük (1 MB altı)",
        "medium": "Orta (1 MB - 100 MB)",
        "large": "Büyük (100 MB - 1 GB)",
        "huge": "Çok Büyük (1 GB üstü)",
    },
}

TEMP_EXTENSIONS: set[str] = {
    ".crdownload",
    ".part",
    ".tmp",
    ".partial",
    ".opdownload",
    ".download",
    ".temp",
}

SYSTEM_FILENAMES: set[str] = {
    "desktop.ini",
    "thumbs.db",
    ".ds_store",
    ".organizer_history.json",
    ".organizer.json",
}

# Fast extension -> category lookup map
_EXTENSION_TO_CATEGORY: dict[str, str] = {
    ext: category
    for category, extensions in CATEGORY_EXTENSIONS.items()
    for ext in extensions
}

MB = 1024 * 1024
GB = 1024 * 1024 * 1024


def get_category_folder(
    extension: str,
    lang: str = "en",
    custom_ext_map: dict[str, str] | None = None,
) -> str:
    """Return the destination category folder name for a given file extension."""
    ext = extension.lower()
    if ext and not ext.startswith("."):
        ext = f".{ext}"

    if custom_ext_map and ext in custom_ext_map:
        return custom_ext_map[ext]

    labels = CATEGORY_LABELS.get(lang, CATEGORY_LABELS["en"])
    category_key = _EXTENSION_TO_CATEGORY.get(ext, "others")
    return labels[category_key]


def get_size_folder(size_bytes: int, lang: str = "en") -> str:
    """Return the destination folder name for a given file size."""
    labels = SIZE_TIER_LABELS.get(lang, SIZE_TIER_LABELS["en"])
    if size_bytes < MB:
        return labels["small"]
    if size_bytes < 100 * MB:
        return labels["medium"]
    if size_bytes < GB:
        return labels["large"]
    return labels["huge"]


def format_size(size_bytes: int) -> str:
    """Format a byte count into a human-readable string."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    value = float(size_bytes)
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024.0
        if value < 1024.0 or unit == "TB":
            return f"{value:.2f} {unit}"
    return f"{size_bytes} B"
