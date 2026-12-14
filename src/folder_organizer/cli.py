"""Akıllı Klasör Düzenleyici komut satırı arayüzü (CLI)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .categories import format_size
from .core import VALID_LANGUAGES, VALID_STRATEGIES, FolderOrganizer, OrganizeOptions, OrganizePlan


def _configure_console_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="klasor-duzenleyici",
        description=(
            "Akıllı, geri alınabilir (undo destekli), CLI ve masaüstü arayüzlü otomatik klasör düzenleyici."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Örnekler:\n"
            "  python main.py --gui                          Masaüstü arayüzünü açar\n"
            "  python main.py ./deneme --create-demo         Güvenli deneme dosyaları oluşturur\n"
            "  python main.py ./deneme --dry-run             Değişiklik yapmadan önizleme gösterir\n"
            "  python main.py ./deneme --duplicates          Kopyaları ayırarak klasörü düzenler\n"
            "  python main.py ./deneme --by date             Tarihe göre (YYYY/YYYY-AA) düzenler\n"
            "  python main.py ./deneme --undo                Son düzenleme işlemini geri alır\n"
        ),
    )

    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        help="Düzenlenecek hedef klasör yolu",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Masaüstü grafik arayüzünü (Tkinter) başlatır",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Dosyaları taşımadan yalnızca önizleme (simülasyon) yapar",
    )
    parser.add_argument(
        "-b",
        "--by",
        choices=VALID_STRATEGIES,
        default="category",
        help="Düzenleme stratejisi (varsayılan: category)",
    )
    parser.add_argument(
        "-l",
        "--lang",
        choices=VALID_LANGUAGES,
        default="tr",
        help="Oluşturulacak kategori klasörlerinin dili (varsayılan: tr)",
    )
    parser.add_argument(
        "-d",
        "--duplicates",
        action="store_true",
        help="SHA-256 ile birebir kopya dosyaları tespit edip ayrı klasöre taşır",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Alt klasörlerdeki dosyaları da tarar",
    )
    parser.add_argument(
        "-c",
        "--clean-empty",
        action="store_true",
        help="Düzenleme sonrası boş kalan alt klasörleri temizler",
    )
    parser.add_argument(
        "--include-hidden",
        action="store_true",
        help="Gizli dosyaları (nokta ile başlayanlar dahil) işleme dahil eder",
    )
    parser.add_argument(
        "--older-than",
        type=float,
        default=None,
        metavar="GUN",
        help="Yalnızca belirtilen gün sayısından daha eski dosyaları düzenler",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        metavar="DOSYA",
        help="Özel JSON kural dosyasının yolu (varsayılan: hedefteki .organizer.json)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help=".git içeren klasörlerde güvenlik korumasını devre dışı bırakır",
    )
    parser.add_argument(
        "-u",
        "--undo",
        action="store_true",
        help="Belirtilen klasördeki son düzenleme işlemini geri alır",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="Belirtilen klasördeki kayıtlı düzenleme geçmişini listeler",
    )
    parser.add_argument(
        "-w",
        "--watch",
        action="store_true",
        help="Klasörü sürekli izler ve yeni dosyaları otomatik düzenler",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=5.0,
        metavar="SANIYE",
        help="--watch modunda kontrol aralığı (varsayılan: 5.0 saniye)",
    )
    parser.add_argument(
        "--create-demo",
        action="store_true",
        help="Belirtilen klasörde güvenli test için örnek dosyalar oluşturur",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    return parser


def _print_plan(plan: OrganizePlan, dry_run: bool) -> None:
    mode_label = "ÖNİZLEME (Dry-Run)" if dry_run else "UYGULANDI"
    print("=" * 72)
    print(f"Mod      : {mode_label}")
    print(f"Klasör   : {plan.target_dir}")
    print(f"Strateji : {plan.strategy}")
    print("=" * 72)

    if not plan.actions:
        print(f"Taşınacak dosya bulunamadı. (Atlanan: {plan.skipped_count})")
        if plan.cleaned_dirs:
            print(f"Temizlenen boş klasör sayısı: {plan.cleaned_dirs}")
        return

    print(f"{'Kategori / Hedef':<32} | {'Dosya':>7} | {'Toplam Boyut':>14}")
    print("-" * 60)
    for category, (count, size_bytes) in plan.category_summary.items():
        print(f"{category:<32} | {count:>7} | {format_size(size_bytes):>14}")
    print("-" * 60)
    print(f"{'TOPLAM':<32} | {len(plan.actions):>7} | {format_size(plan.total_bytes):>14}")
    print()

    print("Dosya Hareketleri:")
    for action in plan.actions:
        src_rel = action.source.relative_to(plan.target_dir)
        dst_rel = action.destination.relative_to(plan.target_dir)
        badges: list[str] = []
        if action.is_duplicate:
            badges.append("[KOPYA]")
        if action.renamed_on_collision:
            badges.append("[YENI AD]")
        suffix = f" {' '.join(badges)}" if badges else ""
        print(f"  {src_rel} -> {dst_rel}{suffix}")

    if plan.errors:
        print("\nUyarılar / Hatalar:")
        for err in plan.errors:
            print(f"  ! {err}")

    print()
    print(f"Atlanan dosya: {plan.skipped_count}")
    if plan.cleaned_dirs:
        print(f"Temizlenen boş klasör: {plan.cleaned_dirs}")

    if dry_run:
        print("Not: --dry-run aktif olduğu için diskte hiçbir değişiklik yapılmadı.")
    elif plan.run_id:
        print(f"İşlem ID: {plan.run_id}")
        print(f'Geri almak için: python main.py "{plan.target_dir}" --undo')


def main(argv: list[str] | None = None) -> int:
    _configure_console_encoding()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from .gui import launch_gui

        launch_gui(initial_dir=args.path)
        return 0

    if args.path is None:
        parser.print_help()
        print("\nİpucu: Masaüstü arayüzü için 'python main.py --gui' komutunu çalıştırabilirsiniz.")
        return 0

    organizer = FolderOrganizer()

    try:
        if args.create_demo:
            created = organizer.create_demo_folder(args.path)
            print(f"{len(created)} adet örnek dosya oluşturuldu: {args.path.expanduser().resolve()}")
            print(f'Önizlemek için: python main.py "{args.path}" --dry-run --duplicates')
            return 0

        if args.history:
            runs = organizer.get_history(args.path)
            if not runs:
                print("Bu klasörde kayıtlı düzenleme geçmişi bulunamadı.")
                return 0
            print(f"Kayıtlı Düzenleme Geçmişi ({len(runs)} işlem):")
            print("-" * 68)
            print(f"{'ID':<10} | {'Tarih / Saat':<26} | {'Strateji':<14} | {'Dosya':>6}")
            print("-" * 68)
            for run in reversed(runs):
                print(
                    f"{run.get('run_id', '-'):<10} | "
                    f"{run.get('timestamp', '-'):<26} | "
                    f"{run.get('strategy', '-'):<14} | "
                    f"{len(run.get('moves', [])):>6}"
                )
            return 0

        if args.undo:
            result = organizer.undo_last(args.path)
            print("=" * 60)
            print(f"Geri Alınan İşlem ID : {result.run_id} ({result.timestamp})")
            print(f"Geri Taşınan Dosya   : {result.restored_count}")
            print(f"Atlanan Kayıt        : {result.skipped_count}")
            print(f"Silinen Boş Klasör   : {result.removed_empty_dirs}")
            print("=" * 60)
            return 0

        options = OrganizeOptions(
            strategy=args.by,
            lang=args.lang,
            dry_run=args.dry_run,
            detect_duplicates=args.duplicates,
            recursive=args.recursive,
            clean_empty_dirs=args.clean_empty,
            include_hidden=args.include_hidden,
            older_than_days=args.older_than,
            config_path=args.config,
            force_git_repo=args.force,
        )

        if args.watch:
            print(
                f"Klasör izleme başlatıldı: {args.path.expanduser().resolve()} "
                f"(Aralık: {args.interval} sn) — Durdurmak için Ctrl+C"
            )

            def _on_cycle(plan: OrganizePlan) -> None:
                if plan.actions:
                    _print_plan(plan, dry_run=options.dry_run)

            try:
                organizer.watch(args.path, options, interval=args.interval, on_cycle=_on_cycle)
            except KeyboardInterrupt:
                print("\nKlasör izleme kullanıcı tarafından durduruldu.")
            return 0

        plan = organizer.organize(args.path, options)
        _print_plan(plan, dry_run=options.dry_run)
        return 0

    except (FileNotFoundError, NotADirectoryError, PermissionError, ValueError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
