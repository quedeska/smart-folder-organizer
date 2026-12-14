# Akıllı Klasör Düzenleyici (Smart Folder Organizer)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Zero Dependencies](https://img.shields.io/badge/Bağımlılık-Sıfır%20(Stdlib)-10B981)
![License](https://img.shields.io/badge/Lisans-MIT-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-6B7280)

Dağınık **İndirilenler**, **Masaüstü** veya arşiv klasörlerinizi tek komutla ya da modern masaüstü arayüzüyle güvenle düzenleyen, **sıfır harici bağımlılıklı**, **önizlemeli (Dry-Run)** ve **tek tıkla geri alınabilir (Undo)** Python aracı.

---

## Öne Çıkan Özellikler

- **Masaüstü Arayüzü (GUI) + Komut Satırı (CLI):** İster koyu temalı Tkinter arayüzüyle (`--gui`), ister terminalden ve otomasyon betiklerinden kullanın.
- **Önizleme Modu (`--dry-run`):** Tek bir dosyayı bile taşımadan hangi dosyanın nereye gideceğini ve kategori bazlı boyut özetini görün.
- **Tek Komutla Geri Alma (`--undo`):** Her düzenleme işlemi `.organizer_history.json` dosyasına kaydedilir (son 20 işlem). Yanlış klasörü düzenlerseniz tek komutla her şeyi eski yerine döndürün.
- **SHA-256 Birebir Kopya Tespiti (`--duplicates`):** Önce dosya boyutlarını karşılaştırıp yalnızca eşleşenlerde SHA-256 hesaplayarak birebir kopya dosyaları `Kopyalar/` (`Duplicates/`) klasörüne ayırır.
- **4 Farklı Düzenleme Stratejisi:**
  - `category`: Uzantıya göre 12+ kategori (Türkçe veya İngilizce klasör adları)
  - `date`: Değiştirilme tarihine göre `YYYY/YYYY-AA`
  - `category-date`: Kategori + ay (`Görseller/2026-12`)
  - `size`: Dosya boyutuna göre 4 katman (`< 1 MB`, `1-100 MB`, `100 MB-1 GB`, `> 1 GB`)
- **Özel JSON Kuralları (`.organizer.json` / `--config`):** `*fatura*.pdf -> Faturalar` gibi dosya adı desenleri, özel uzantılar ve hariç tutma kuralları tanımlayın.
- **Güvenlik Korumaları:**
  - Var olan dosyaların üzerine **asla** yazmaz (`rapor (1).pdf` şeklinde otomatik adlandırır).
  - Yarım kalan tarayıcı indirmelerini (`.crdownload`, `.part`, `.tmp`), sistem dosyalarını (`desktop.ini`, `Thumbs.db`, `.DS_Store`) ve gizli dosyaları otomatik korur.
  - `.git` içeren yazılım depolarını yanlışlıkla bozmamak için `--force` olmadan durdurur.
- **Canlı Klasör İzleme (`--watch`):** İndirilenler klasörünü arka planda izleyip tamamlanan yeni dosyaları otomatik düzenler.
- **Güvenli Demo Modu (`--create-demo`):** Kendi dosyalarınıza dokunmadan aracı 5 saniyede deneyebileceğiniz örnek test klasörü oluşturur.

---

## Çalışma Akışı

```mermaid
flowchart LR
    A["Klasör Tara"] --> B["Güvenlik Filtresi<br/>(.crdownload, sistem, .git)"]
    B --> C["Kopya & Özel Kural<br/>(SHA-256 / JSON Desenleri)"]
    C --> D{"Dry-Run?"}
    D -- "Evet" --> E["Önizleme Tablosu"]
    D -- "Hayır" --> F["Çakışmasız Taşıma"]
    F --> G[".organizer_history.json<br/>(--undo ile Geri Alınabilir)"]
```

---

## Hızlı Başlangıç

Harici paket kurulumu gerektirmez — Python 3.10+ yeterlidir.

```bash
git clone https://github.com/quedeska/klasor-duzenleyici.git
cd klasor-duzenleyici
```

### 1. Masaüstü Arayüzünü Açma
```bash
python main.py --gui
```

### 2. Güvenli Demo Klasörüyle Deneme (CLI)
```bash
# Örnek dosyalar oluştur
python main.py "./deneme_klasoru" --create-demo

# Değişiklik yapmadan önizle
python main.py "./deneme_klasoru" --dry-run --duplicates

# Klasörü düzenle
python main.py "./deneme_klasoru" --duplicates

# İstersen son işlemi tek komutla geri al
python main.py "./deneme_klasoru" --undo
```

### İsteğe Bağlı: Sistem Komutu Olarak Kurma
```bash
pip install -e .
klasor-duzenleyici --gui
```

---

## CLI Parametreleri

| Parametre | Açıklama |
| :--- | :--- |
| `path` | Düzenlenecek hedef klasör yolu |
| `--gui` | Tkinter masaüstü arayüzünü açar |
| `-n`, `--dry-run` | Dosyaları taşımadan yalnızca önizleme tablosu gösterir |
| `-b`, `--by` | Strateji seçimi: `category` (varsayılan), `date`, `category-date`, `size` |
| `-l`, `--lang` | Klasör adlarının dili: `tr` (varsayılan) veya `en` |
| `-d`, `--duplicates` | SHA-256 ile birebir kopyaları tespit edip `Kopyalar/` klasörüne ayırır |
| `-r`, `--recursive` | Alt klasörlerdeki dosyaları da tarar |
| `-c`, `--clean-empty` | Düzenleme sonrası boş kalan alt klasörleri temizler |
| `--older-than GUN` | Yalnızca belirtilen gün sayısından daha eski dosyaları düzenler |
| `--include-hidden` | Gizli dosyaları da işleme dahil eder |
| `--config DOSYA` | Özel JSON kural dosyası yolunu belirtir |
| `--force` | `.git` içeren klasörlerde güvenlik kilidini kaldırır |
| `-u`, `--undo` | Hedef klasördeki son düzenleme işlemini geri alır |
| `--history` | Klasördeki kayıtlı düzenleme geçmişini listeler |
| `-w`, `--watch` | Klasörü sürekli izler ve yeni dosyaları otomatik düzenler |
| `--interval SANIYE` | `--watch` modundaki kontrol aralığı (varsayılan: `5.0`) |
| `--create-demo` | Hedef yolda güvenli test için örnek dosyalar oluşturur |
| `-v`, `--version` | Sürüm bilgisini gösterir |

---

## Desteklenen Varsayılan Kategoriler

| Türkçe Klasör | İngilizce Klasör | Örnek Uzantılar |
| :--- | :--- | :--- |
| `Görseller` | `Images` | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`, `.heic`, `.avif` |
| `Belgeler` | `Documents` | `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf`, `.odt`, `.md` |
| `Tablolar` | `Spreadsheets` | `.xls`, `.xlsx`, `.csv`, `.ods`, `.tsv` |
| `Sunumlar` | `Presentations` | `.ppt`, `.pptx`, `.odp`, `.key` |
| `Videolar` | `Videos` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.wmv` |
| `Ses ve Müzik` | `Audio` | `.mp3`, `.wav`, `.flac`, `.aac`, `.ogg`, `.m4a` |
| `Arşivler` | `Archives` | `.zip`, `.rar`, `.7z`, `.tar`, `.gz`, `.iso` |
| `Kod ve Veri` | `Code & Data` | `.py`, `.js`, `.ts`, `.html`, `.css`, `.json`, `.sql`, `.yaml`, `.ps1` |
| `Kurulum Dosyaları` | `Installers` | `.exe`, `.msi`, `.apk`, `.dmg`, `.deb` |
| `E-Kitaplar` | `E-Books` | `.epub`, `.mobi`, `.azw3`, `.djvu` |
| `Fontlar` | `Fonts` | `.ttf`, `.otf`, `.woff`, `.woff2` |
| `Tasarım ve 3D` | `Design & 3D` | `.psd`, `.ai`, `.fig`, `.sketch`, `.blend`, `.stl`, `.obj` |
| `Diğer` | `Others` | Listede olmayan tüm diğer uzantılar |

---

## Özel JSON Kuralları

Herhangi bir klasörün içine `.organizer.json` dosyası bırakabilir veya `--config examples/custom_rules.json` ile özel kurallarınızı uygulayabilirsiniz:

```json
{
  "extensions": {
    ".fig": "Tasarım",
    ".psd": "Tasarım",
    ".torrent": "Torrentler"
  },
  "patterns": [
    { "pattern": "*fatura*", "folder": "Faturalar" },
    { "pattern": "Screenshot*", "folder": "Ekran Görüntüleri" },
    { "pattern": "*cv*", "folder": "Kariyer" }
  ],
  "ignore": [
    "*.bak",
    "important_keep_here.txt"
  ]
}
```

---

## Proje Yapısı

```text
klasor-duzenleyici/
├── .github/workflows/ci.yml      # Windows, macOS ve Linux CI testleri
├── examples/custom_rules.json    # Örnek özel JSON kuralları
├── src/folder_organizer/
│   ├── __init__.py               # Paket dışa aktarımları ve sürüm
│   ├── categories.py             # Kategori, dil ve boyut tanımları
│   ├── config.py                 # JSON kural yükleyici
│   ├── core.py                   # Planlama, SHA-256, taşıma, undo ve watch motoru
│   ├── cli.py                    # Komut satırı arayüzü
│   └── gui.py                    # Koyu temalı Tkinter masaüstü uygulaması
├── tests/test_organizer.py       # Kapsamlı birim ve CLI testleri
├── main.py                       # Doğrudan çalıştırma giriş noktası
├── pyproject.toml                # Paket ve CLI giriş noktası yapılandırması
├── CONTRIBUTING.md               # Katkı rehberi
├── LICENSE                       # MIT Lisansı
└── README.md
```

---

## Testleri Çalıştırma

```bash
python -m unittest discover -s tests -v
```

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
