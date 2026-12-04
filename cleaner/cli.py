"""Command-line interface for Orph Clean."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

from .models import Confidence, Finding
from .scanner import OrphCleanScanner
from .settings import load_settings
from .trash import delete_findings
from .utils import format_bytes, get_default_log_path, get_registry_backup_dir, is_admin


CONFIDENCE_LABELS = {
    Confidence.HIGH: "Высокая",
    Confidence.MEDIUM: "Средняя",
    Confidence.LOW: "Низкая",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="orph-clean",
        description="Orph Clean — поиск и безопасное удаление остаточных файлов игр, лаунчеров и античитов.",
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Запустить в консольном режиме (эквивалентно --scan без удаления).",
    )
    parser.add_argument(
        "--scan",
        action="store_true",
        help="Выполнить сканирование и вывести найденные остатки.",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Удалить найденные остатки (по умолчанию — в Корзину Windows).",
    )
    parser.add_argument(
        "--game",
        default="",
        help="Дополнительно искать следы конкретной игры по названию.",
    )
    parser.add_argument(
        "--steam-path",
        type=Path,
        default=None,
        help="Путь к корневой папке Steam (по умолчанию определяется автоматически).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="При --clean удалять все найденные элементы, включая userdata/кэш GPU/профиль.",
    )
    parser.add_argument(
        "--permanent",
        action="store_true",
        help="Удалять безвозвратно (минуя Корзину Windows).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать, что будет удалено, без фактического удаления.",
    )
    parser.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Не спрашивать подтверждение перед удалением.",
    )
    parser.add_argument(
        "--no-userdata",
        action="store_true",
        help="Не сканировать Steam userdata.",
    )
    parser.add_argument(
        "--no-gpu-cache",
        action="store_true",
        help="Не сканировать кэш видеодрайвера.",
    )
    parser.add_argument(
        "--no-steam-cache",
        action="store_true",
        help="Не сканировать кэш и логи клиента Steam.",
    )
    parser.add_argument(
        "--no-launchers",
        action="store_true",
        help="Не сканировать другие лаунчеры (Epic, EA App/Origin, Ubisoft, GOG).",
    )
    parser.add_argument(
        "--no-anticheats",
        action="store_true",
        help="Не сканировать остатки античитов (EasyAntiCheat, BattlEye, EA AntiCheat).",
    )
    parser.add_argument(
        "--no-registry",
        action="store_true",
        help="Не сканировать записи удаления в реестре Windows.",
    )
    parser.add_argument(
        "--steam-dumps-only",
        action="store_true",
        help="Показывать в CrashDumps только дампы Steam и игр Steam (скрывать сторонние программы).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Вывести результаты сканирования в формате JSON.",
    )
    return parser


def _print_findings(findings: list[Finding], scanner: OrphCleanScanner) -> None:
    print(f"Steam: {scanner.steam_root or 'не найден'}")
    print(f"Права администратора: {'да' if is_admin() else 'нет'}")
    print(f"Библиотек Steam: {len(scanner.libraries)}")
    for lib in scanner.libraries:
        print(f"  - {lib.path} (установлено игр: {len(lib.installed_games)})")
    print()

    if not findings:
        print("Остаточных файлов и хвостов не найдено.")
        return

    total_size = sum(f.size_bytes for f in findings)
    recommended = [f for f in findings if f.selected_by_default]
    rec_size = sum(f.size_bytes for f in recommended)

    for idx, item in enumerate(findings, start=1):
        mark = "[*]" if item.selected_by_default else "[ ]"
        conf = CONFIDENCE_LABELS[item.confidence]
        admin_tag = " [ADMIN]" if item.requires_admin and not is_admin() else ""
        non_steam_tag = (
            " [не Steam]"
            if item.category.key == "crash_dumps" and not item.is_steam_related
            else ""
        )
        print(
            f"{idx:3d}. {mark} {format_bytes(item.size_bytes):>10} | {conf:<7} | "
            f"{item.category.short_label} | {item.display_target}{non_steam_tag}{admin_tag}"
        )
        print(f"     Путь: {item.path}")
        print(f"     Причина: {item.reason}")

    print()
    print(f"Всего найдено: {len(findings)} объектов ({format_bytes(total_size)})")
    print(
        f"Рекомендовано к безопасной очистке [*]: {len(recommended)} объектов ({format_bytes(rec_size)})"
    )
    if scanner.excluded_skipped_count:
        print(f"Пропущено по списку исключений: {scanner.excluded_skipped_count}")


def run_cli(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = load_settings()

    scanner = OrphCleanScanner(
        steam_root=args.steam_path,
        scan_registry=not args.no_registry,
        exclusions=settings.exclusions,
    )
    findings = scanner.scan(
        game_query=args.game,
        include_userdata=not args.no_userdata,
        include_gpu_cache=not args.no_gpu_cache,
        include_steam_cache=not args.no_steam_cache,
        include_launchers=not args.no_launchers,
        include_anticheats=not args.no_anticheats,
        steam_crashdumps_only=args.steam_dumps_only or settings.steam_crashdumps_only,
    )

    if args.json:
        payload = {
            "steam_root": str(scanner.steam_root) if scanner.steam_root else None,
            "is_admin": is_admin(),
            "libraries": [str(lib.path) for lib in scanner.libraries],
            "excluded_skipped": scanner.excluded_skipped_count,
            "findings": [f.to_dict() for f in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    _print_findings(findings, scanner)

    if not args.clean:
        return 0

    targets = findings if args.all else [f for f in findings if f.selected_by_default]
    if not targets:
        print("\nНет выбранных элементов для удаления.")
        return 0

    total_target_bytes = sum(f.size_bytes for f in targets)
    mode_text = (
        "DRY-RUN (симуляция)"
        if args.dry_run
        else ("БЕЗВОЗВРАТНОЕ удаление" if args.permanent else "перемещение в Корзину Windows")
    )

    if not args.yes and not args.dry_run:
        answer = input(
            f"\nПодтвердите {mode_text} {len(targets)} объектов ({format_bytes(total_target_bytes)}) [y/N]: "
        ).strip().lower()
        if answer not in ("y", "yes", "д", "да"):
            print("Операция отменена.")
            return 0

    result = delete_findings(
        targets,
        permanent=args.permanent,
        dry_run=args.dry_run,
        log_path=get_default_log_path(),
        backup_registry_dir=get_registry_backup_dir() if settings.backup_registry else None,
    )

    print(
        f"\nГотово ({mode_text}): обработано {len(result.deleted_items)}, "
        f"освобождено {format_bytes(result.freed_bytes)}."
    )
    if result.registry_backup_path:
        print(f"Резервная копия реестра: {result.registry_backup_path}")
    if result.partial_items:
        print(f"Частично очищено (занятые файлы пропущены): {len(result.partial_items)}")
    if result.errors:
        print(f"Ошибок: {len(result.errors)}")
        for item, err in result.errors:
            print(f"  - {item.path}: {err}")
        return 1
    return 0
