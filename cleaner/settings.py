"""Persistent user settings, exclusions, and cleanup history log parser."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Optional

from .utils import (
    get_app_data_dir,
    get_default_log_path,
    get_legacy_log_path,
    parse_formatted_bytes,
)

VALID_THEMES = {"system", "dark", "light"}
VALID_ACCENTS = {"blue", "orange", "graphite", "indigo", "green"}

_LOG_OK_RE = re.compile(
    r"^\[([^\]]+)\]\s+\[([^\]]+)\]\s+(.+?)\s+\|\s+([^|]+?)\s+\|\s+(.+)$"
)
_LOG_ERR_RE = re.compile(
    r"^\[([^\]]+)\]\s+\[ERROR\]\s+(.+?)\s+->\s+(.+)$"
)


@dataclass
class AppSettings:
    """User preferences persisted in %APPDATA%\\OrphClean\\settings.json."""

    theme: str = "system"
    accent: str = "blue"
    steam_path: str = ""
    include_userdata: bool = True
    include_crashdumps: bool = True
    steam_crashdumps_only: bool = False
    include_gpu_cache: bool = True
    include_steam_cache: bool = True
    include_profile: bool = True
    include_launchers: bool = True
    include_anticheats: bool = True
    include_registry: bool = True
    auto_scan: bool = True
    backup_registry: bool = True
    exclusions: list[str] = field(default_factory=list)

    def normalized_exclusions(self) -> set[str]:
        return {p.strip().lower() for p in self.exclusions if p.strip()}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppSettings":
        theme = str(data.get("theme", "system")).lower()
        if theme not in VALID_THEMES:
            theme = "system"
        accent = str(data.get("accent", "blue")).lower()
        if accent not in VALID_ACCENTS:
            accent = "blue"
        raw_excl = data.get("exclusions", [])
        exclusions: list[str] = []
        seen: set[str] = set()
        if isinstance(raw_excl, list):
            for item in raw_excl:
                s = str(item).strip()
                key = s.lower()
                if s and key not in seen:
                    seen.add(key)
                    exclusions.append(s)

        return cls(
            theme=theme,
            accent=accent,
            steam_path=str(data.get("steam_path", "") or "").strip(),
            include_userdata=bool(data.get("include_userdata", True)),
            include_crashdumps=bool(data.get("include_crashdumps", True)),
            steam_crashdumps_only=bool(data.get("steam_crashdumps_only", False)),
            include_gpu_cache=bool(data.get("include_gpu_cache", True)),
            include_steam_cache=bool(data.get("include_steam_cache", True)),
            include_profile=bool(data.get("include_profile", True)),
            include_launchers=bool(data.get("include_launchers", True)),
            include_anticheats=bool(data.get("include_anticheats", True)),
            include_registry=bool(data.get("include_registry", True)),
            auto_scan=bool(data.get("auto_scan", True)),
            backup_registry=bool(data.get("backup_registry", True)),
            exclusions=exclusions,
        )


def get_settings_path() -> Path:
    return get_app_data_dir() / "settings.json"


def load_settings(path: Optional[Path] = None) -> AppSettings:
    """Load persisted settings, returning defaults if missing or invalid."""
    target = path or get_settings_path()
    if not target.is_file():
        return AppSettings()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return AppSettings.from_dict(raw)
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return AppSettings()


def save_settings(settings: AppSettings, path: Optional[Path] = None) -> None:
    """Atomically save user settings to disk."""
    target = path or get_settings_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(settings.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(target)
    except OSError:
        pass


@dataclass
class HistoryEntry:
    """Single parsed row from cleanup_history.log."""

    timestamp: str
    mode: str
    category: str
    size_text: str
    size_bytes: int
    path: str
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def read_cleanup_history(
    paths: Optional[list[Path]] = None,
    limit: int = 400,
) -> dict[str, Any]:
    """Read and parse cleanup logs from default and legacy locations."""
    if paths is None:
        primary = get_default_log_path()
        legacy = get_legacy_log_path()
        paths = [primary]
        if legacy.resolve() != primary.resolve():
            paths.append(legacy)

    entries: list[HistoryEntry] = []
    seen_lines: set[str] = set()
    total_freed = 0
    total_deleted = 0
    total_errors = 0

    for log_file in paths:
        if not log_file.is_file():
            continue
        try:
            text = log_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or line in seen_lines:
                continue
            seen_lines.add(line)

            err_match = _LOG_ERR_RE.match(line)
            if err_match:
                ts, item_path, err_msg = err_match.groups()
                total_errors += 1
                entries.append(
                    HistoryEntry(
                        timestamp=ts,
                        mode="ERROR",
                        category="Ошибка",
                        size_text="0 Б",
                        size_bytes=0,
                        path=item_path.strip(),
                        error=err_msg.strip(),
                    )
                )
                continue

            ok_match = _LOG_OK_RE.match(line)
            if ok_match:
                ts, mode, category, size_text, item_path = ok_match.groups()
                size_bytes = parse_formatted_bytes(size_text)
                if mode not in ("DRY-RUN", "ERROR"):
                    total_freed += size_bytes
                    total_deleted += 1
                entries.append(
                    HistoryEntry(
                        timestamp=ts,
                        mode=mode.strip(),
                        category=category.strip(),
                        size_text=size_text.strip(),
                        size_bytes=size_bytes,
                        path=item_path.strip(),
                    )
                )

    entries.sort(key=lambda e: e.timestamp, reverse=True)
    return {
        "entries": [e.to_dict() for e in entries[:limit]],
        "total_entries": len(entries),
        "total_freed_bytes": total_freed,
        "total_deleted": total_deleted,
        "total_errors": total_errors,
    }
