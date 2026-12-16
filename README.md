![Smart Folder Organizer Banner](docs/images/banner.jpg)

# Smart Folder Organizer

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib)-10B981)
![License](https://img.shields.io/badge/License-MIT-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-6B7280)
[![Release](https://img.shields.io/github/v/release/quedeska/smart-folder-organizer?label=Release&color=2563eb)](https://github.com/quedeska/smart-folder-organizer/releases/latest)

A **zero-dependency**, **previewable (Dry-Run)**, and **one-click reversible (Undo)** Python utility to automatically organize messy **Downloads**, **Desktop**, or archive folders — via either a modern **Desktop GUI** or a full-featured **CLI**.

---

## Key Features

- **Desktop GUI + CLI:** Use the dark-themed Tkinter desktop app (`--gui`) or automate directly from the command line.
- **Dry-Run Preview (`--dry-run`):** Inspect every planned file move and category size summary before moving a single byte.
- **One-Click / One-Command Undo (`--undo`):** Every run is saved to `.organizer_history.json` (last 20 runs) so you can restore files and clean up created folders instantly.
- **SHA-256 Exact Duplicate Detection (`--duplicates`):** Groups candidates by file size first and hashes only size-matching files to isolate exact duplicates into `Duplicates/`.
- **4 Organization Strategies:**
  - `category`: 12+ built-in file categories (`Images`, `Documents`, `Videos`, `Audio`, `Archives`, `Code & Data`, etc.)
  - `date`: Modification date folders (`YYYY/YYYY-MM`)
  - `category-date`: Category + month (`Images/2026-12`)
  - `size`: 4 size tiers (`Under 1 MB`, `1 MB - 100 MB`, `100 MB - 1 GB`, `Over 1 GB`)
- **Custom JSON Rules (`.organizer.json` / `--config`):** Route files by glob patterns (e.g., `*invoice*.pdf -> Invoices`, `Screenshot* -> Screenshots`), custom extensions, and ignore lists.
- **Safety Guards:**
  - Never overwrites existing files — automatically renames collisions (`report (1).pdf`).
  - Automatically skips active browser downloads (`.crdownload`, `.part`, `.tmp`), OS metadata (`desktop.ini`, `Thumbs.db`, `.DS_Store`), and hidden files.
  - Protects Git repositories (`.git`) unless `--force` is explicitly provided.
- **Live Watch Mode (`--watch`):** Continuously monitors a folder and organizes newly completed files automatically.
- **Safe Demo Mode (`--create-demo`):** Generates sample files in any test directory so you can try everything safely without touching personal files.

---

## Before & After

| Before (Messy Folder) | After (Organized) |
| :---: | :---: |
| ![Before Organizing](docs/images/before-explorer.png) | ![After Organizing](docs/images/after-explorer.png) |

---

## Desktop GUI Preview

![Smart Folder Organizer Desktop GUI](docs/images/gui-preview.jpg)

---

## Workflow

```mermaid
flowchart LR
    A["Scan Folder"] --> B["Safety Filter<br/>(.crdownload, system, .git)"]
    B --> C["Duplicates & Custom Rules<br/>(SHA-256 / JSON Patterns)"]
    C --> D{"Dry-Run?"}
    D -- "Yes" --> E["Preview Table"]
    D -- "No" --> F["Collision-Safe Move"]
    F --> G[".organizer_history.json<br/>(Reversible via --undo)"]
```

---

## Quick Start

> **No Python installed?** Download the ready-to-run standalone app for **Windows (`.exe`)**, **macOS (`.app`)**, or **Linux** from the [Releases](https://github.com/quedeska/smart-folder-organizer/releases/latest) page (each release includes `SHA256SUMS.txt` for file verification).
>
> *Note:* Because release binaries are built transparently on GitHub Actions without a paid code-signing certificate, Windows SmartScreen may show an *Unknown Publisher* prompt on first launch (**More info** -> **Run anyway**), and macOS may require **Control-click -> Open**. You can also run directly from Python source below.

No `pip install` required — Python 3.10+ is all you need.

```bash
git clone https://github.com/quedeska/smart-folder-organizer.git
cd smart-folder-organizer
```

### 1. Launch Desktop GUI
```bash
python main.py --gui
```

### 2. Safe CLI Demo
```bash
# Create sample files in a temporary demo folder
python main.py "./demo_folder" --create-demo

# Preview moves without touching disk
python main.py "./demo_folder" --dry-run --duplicates

# Organize files
python main.py "./demo_folder" --duplicates

# Undo the run in one command
python main.py "./demo_folder" --undo
```

### Optional: Install as a System Command
```bash
pip install -e .
folder-organizer --help
folder-organizer-gui
```

---

## CLI Reference

| Flag | Description |
| :--- | :--- |
| `path` | Target folder path to organize |
| `--gui` | Launch the Tkinter desktop GUI |
| `-n`, `--dry-run` | Preview planned moves without modifying files |
| `-b`, `--by` | Strategy: `category` (default), `date`, `category-date`, `size` |
| `-l`, `--lang` | Generated folder name language: `en` (default) or `tr` |
| `-d`, `--duplicates` | Isolate exact SHA-256 duplicates into `Duplicates/` |
| `-r`, `--recursive` | Scan files inside subdirectories as well |
| `-c`, `--clean-empty` | Remove empty subdirectories after organizing |
| `--older-than DAYS` | Only organize files older than N days |
| `--include-hidden` | Include hidden/dot files |
| `--config FILE` | Path to a custom JSON rules file |
| `--force` | Override the `.git` repository safety guard |
| `-u`, `--undo` | Revert the most recent run in the target folder |
| `--history` | List recorded runs in the target folder |
| `-w`, `--watch` | Continuously watch the folder for new files |
| `--interval SECONDS` | Polling interval for `--watch` (default: `5.0`) |
| `--create-demo` | Generate realistic sample files for testing |
| `-v`, `--version` | Show version number |

---

## Default Categories

| Folder Name (`en`) | Turkish (`--lang tr`) | Example Extensions |
| :--- | :--- | :--- |
| `Images` | `Görseller` | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`, `.heic`, `.avif` |
| `Documents` | `Belgeler` | `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf`, `.odt`, `.md` |
| `Spreadsheets` | `Tablolar` | `.xls`, `.xlsx`, `.csv`, `.ods`, `.tsv` |
| `Presentations` | `Sunumlar` | `.ppt`, `.pptx`, `.odp`, `.key` |
| `Videos` | `Videolar` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.wmv` |
| `Audio` | `Ses ve Müzik` | `.mp3`, `.wav`, `.flac`, `.aac`, `.ogg`, `.m4a` |
| `Archives` | `Arşivler` | `.zip`, `.rar`, `.7z`, `.tar`, `.gz`, `.iso` |
| `Code & Data` | `Kod ve Veri` | `.py`, `.js`, `.ts`, `.html`, `.css`, `.json`, `.sql`, `.yaml`, `.ps1` |
| `Installers` | `Kurulum Dosyaları` | `.exe`, `.msi`, `.apk`, `.dmg`, `.deb` |
| `E-Books` | `E-Kitaplar` | `.epub`, `.mobi`, `.azw3`, `.djvu` |
| `Fonts` | `Fontlar` | `.ttf`, `.otf`, `.woff`, `.woff2` |
| `Design & 3D` | `Tasarım ve 3D` | `.psd`, `.ai`, `.fig`, `.sketch`, `.blend`, `.stl`, `.obj` |
| `Others` | `Diğer` | Any unrecognized extension |

---

## Custom JSON Rules

Drop a `.organizer.json` file in any target folder, or pass `--config examples/custom_rules.json`:

```json
{
  "extensions": {
    ".fig": "Design",
    ".psd": "Design",
    ".torrent": "Torrents"
  },
  "patterns": [
    { "pattern": "*invoice*", "folder": "Invoices" },
    { "pattern": "Screenshot*", "folder": "Screenshots" },
    { "pattern": "*cv*", "folder": "Career" }
  ],
  "ignore": [
    "*.bak",
    "important_keep_here.txt"
  ]
}
```

---

## Project Structure

```text
smart-folder-organizer/
├── .github/workflows/
│   ├── ci.yml                    # Cross-platform CI (Windows, macOS, Linux)
│   └── release.yml               # Automated multi-platform Release builds
├── docs/images/                  # README banner and GUI preview images
├── examples/custom_rules.json    # Sample custom JSON rules
├── src/folder_organizer/
│   ├── __init__.py               # Package exports and version
│   ├── categories.py             # Categories, localization, size formatting
│   ├── config.py                 # JSON custom rules loader
│   ├── core.py                   # Planning, SHA-256, moving, undo, watch engine
│   ├── cli.py                    # Command-line interface
│   └── gui.py                    # Dark-themed Tkinter desktop GUI
├── tests/test_organizer.py       # Unit & end-to-end CLI tests
├── main.py                       # Main entry point
├── pyproject.toml                # Package & script configuration
├── CONTRIBUTING.md               # Contribution guide
├── LICENSE                       # MIT License
└── README.md
```

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## License

Licensed under the [MIT License](LICENSE).
