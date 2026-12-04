"""Data models for Steam libraries, installed apps, and cleanup findings."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
from typing import Any, Iterable, Optional


class Confidence(str, Enum):
    """How certain the scanner is that the item is safe to remove."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Category(str, Enum):
    """Logical category of a discovered leftover item."""

    COMMON_ORPHAN = "Steam common (остатки игр)"
    SHADERCACHE_ORPHAN = "Shader Cache (шейдеры удалённых игр)"
    WORKSHOP_ORPHAN = "Workshop (мастерская удалённых игр)"
    DOWNLOADING_TEMP = "Steam downloading / temp"
    STEAM_CACHE = "Кэш клиента Steam"
    USERDATA_ORPHAN = "Steam userdata (сохранения/скриншоты)"
    CRASH_DUMPS = "CrashDumps (дампы сбоев)"
    GPU_CACHE = "Кэш видеодрайвера (NVIDIA/AMD/D3D)"
    PROFILE_LEFTOVER = "Профиль Windows (AppData/Документы)"
    PROGRAMDATA_LEFTOVER = "ProgramData (античиты/лаунчеры)"
    LAUNCHER_LEFTOVER = "Другие лаунчеры (Epic/EA/Ubisoft/GOG)"
    ANTICHEAT_LEFTOVER = "Античиты (EAC / BattlEye / EA AC)"
    REGISTRY_ORPHAN = "Реестр Windows (записи удаления)"

    @property
    def key(self) -> str:
        """Stable machine-readable identifier for UI filtering and JSON APIs."""
        return self.name.lower()

    @property
    def short_label(self) -> str:
        """Compact Apple-style label for sidebar and badges."""
        return _CATEGORY_SHORT_LABELS[self]

    @property
    def description(self) -> str:
        """Concise explanation of what this category contains."""
        return _CATEGORY_DESCRIPTIONS[self]

    @property
    def color(self) -> str:
        """Apple system color token used in storage bar and category badges."""
        return _CATEGORY_COLORS[self]


_CATEGORY_SHORT_LABELS: dict[Category, str] = {
    Category.COMMON_ORPHAN: "Остатки игр",
    Category.SHADERCACHE_ORPHAN: "Шейдеры Steam",
    Category.WORKSHOP_ORPHAN: "Мастерская",
    Category.DOWNLOADING_TEMP: "Загрузки и Temp",
    Category.STEAM_CACHE: "Кэш Steam",
    Category.USERDATA_ORPHAN: "Userdata (сейвы)",
    Category.CRASH_DUMPS: "Дампы сбоев",
    Category.GPU_CACHE: "Кэш GPU",
    Category.PROFILE_LEFTOVER: "Профиль Windows",
    Category.PROGRAMDATA_LEFTOVER: "ProgramData",
    Category.LAUNCHER_LEFTOVER: "Лаунчеры",
    Category.ANTICHEAT_LEFTOVER: "Античиты",
    Category.REGISTRY_ORPHAN: "Реестр Windows",
}

_CATEGORY_DESCRIPTIONS: dict[Category, str] = {
    Category.COMMON_ORPHAN: "Папки в steamapps/common от уже удалённых из Steam игр.",
    Category.SHADERCACHE_ORPHAN: "Скомпилированные шейдеры и compatdata удалённых игр.",
    Category.WORKSHOP_ORPHAN: "Моды, загрузки и манифесты Steam Workshop удалённых игр.",
    Category.DOWNLOADING_TEMP: "Зависшие незавершённые загрузки и старые временные файлы.",
    Category.STEAM_CACHE: "Кэш встроенного браузера Steam (htmlcache), httpcache, логи и дампы.",
    Category.USERDATA_ORPHAN: "Локальные сохранения, скриншоты и конфиги — проверьте перед удалением.",
    Category.CRASH_DUMPS: "Файлы дампов аварийного завершения приложений Windows (.dmp).",
    Category.GPU_CACHE: "Общий кэш шейдеров драйвера NVIDIA/AMD/Intel/D3D (пересоздаётся сам).",
    Category.PROFILE_LEFTOVER: "Папки удалённых игр в Documents, Saved Games и AppData (проверьте сейвы).",
    Category.PROGRAMDATA_LEFTOVER: "Остаточные каталоги игр и лаунчеров в ProgramData.",
    Category.LAUNCHER_LEFTOVER: "Кэши и остатки Epic Games, EA App / Origin, Ubisoft Connect и GOG Galaxy.",
    Category.ANTICHEAT_LEFTOVER: "Остаточные службы, кэши и файлы EasyAntiCheat, BattlEye и EA AntiCheat.",
    Category.REGISTRY_ORPHAN: "Пустые или осиротевшие записи удаления Steam App в реестре Windows.",
}

# Authentic Apple system palette (works crisply in both Light & Dark appearances)
_CATEGORY_COLORS: dict[Category, str] = {
    Category.COMMON_ORPHAN: "#FF453A",       # System Red
    Category.SHADERCACHE_ORPHAN: "#FF9F0A",  # System Orange
    Category.WORKSHOP_ORPHAN: "#BF5AF2",     # System Purple
    Category.DOWNLOADING_TEMP: "#E6A800",    # System Amber
    Category.STEAM_CACHE: "#0A84FF",         # System Blue
    Category.USERDATA_ORPHAN: "#30D158",     # System Green
    Category.CRASH_DUMPS: "#FF375F",         # System Pink
    Category.GPU_CACHE: "#32ADE6",           # System Cyan
    Category.PROFILE_LEFTOVER: "#5E5CE6",    # System Indigo
    Category.PROGRAMDATA_LEFTOVER: "#AC8E68",# System Brown
    Category.LAUNCHER_LEFTOVER: "#00C7BE",   # System Mint
    Category.ANTICHEAT_LEFTOVER: "#DA62C4",  # System Orchid
    Category.REGISTRY_ORPHAN: "#8E8E93",     # System Gray
}


@dataclass
class InstalledGame:
    """Represents a Steam game currently listed in an appmanifest_*.acf file."""

    app_id: str
    name: str
    install_dir: str
    library_path: Path
    size_on_disk: int = 0
    state_flags: str = ""


@dataclass
class SteamLibrary:
    """Represents a configured Steam library folder."""

    path: Path
    steamapps_path: Path
    app_ids_in_vdf: set[str] = field(default_factory=set)
    installed_games: dict[str, InstalledGame] = field(default_factory=dict)
    disk_total_bytes: int = 0
    disk_free_bytes: int = 0


@dataclass
class Finding:
    """Represents a single leftover directory, file, or registry entry."""

    category: Category
    title: str
    path: str
    size_bytes: int
    confidence: Confidence
    reason: str
    app_id: Optional[str] = None
    is_registry: bool = False
    selected_by_default: bool = True
    requires_admin: bool = False
    contents_only: bool = False
    modified_ts: Optional[float] = None
    is_dir: bool = True
    is_steam_related: bool = True
    source_exe: Optional[str] = None
    game_name: Optional[str] = None

    @property
    def display_target(self) -> str:
        """Human-friendly identifier combining game title and AppID if available."""
        if self.app_id and self.title and self.app_id not in self.title:
            return f"{self.title} ({self.app_id})"
        return self.title or self.app_id or Path(self.path).name

    @property
    def group_key(self) -> Optional[str]:
        """Normalized grouping key unifying common/userdata/profile/registry for the same game."""
        raw = self.game_name
        if not raw:
            if self.category in (
                Category.GPU_CACHE,
                Category.STEAM_CACHE,
                Category.CRASH_DUMPS,
                Category.LAUNCHER_LEFTOVER,
                Category.ANTICHEAT_LEFTOVER,
            ):
                return None
            raw = self.title
        cleaned = re.sub(r"[™®©]", "", raw)
        cleaned = re.sub(r"[^a-zа-яё0-9]+", "", cleaned.lower())
        if cleaned and not cleaned.startswith(("appid", "steamapp")):
            return f"game:{cleaned}"
        if self.app_id:
            return f"app:{self.app_id}"
        return None

    def to_dict(self, selected: Optional[bool] = None) -> dict[str, Any]:
        """Serialize finding into a plain JSON-ready dictionary."""
        data: dict[str, Any] = {
            "category": self.category.value,
            "category_key": self.category.key,
            "category_short": self.category.short_label,
            "category_color": self.category.color,
            "title": self.title,
            "display_target": self.display_target,
            "app_id": self.app_id,
            "path": self.path,
            "size_bytes": self.size_bytes,
            "confidence": self.confidence.value,
            "reason": self.reason,
            "is_registry": self.is_registry,
            "selected_by_default": self.selected_by_default,
            "requires_admin": self.requires_admin,
            "contents_only": self.contents_only,
            "modified_ts": self.modified_ts,
            "is_dir": self.is_dir,
            "is_steam_related": self.is_steam_related,
            "source_exe": self.source_exe,
            "game_name": self.game_name,
            "group_key": self.group_key,
        }
        if selected is not None:
            data["selected"] = selected
        return data


@dataclass
class GameGroup:
    """Findings unified under a single uninstalled game or shared system bucket."""

    key: str
    name: str
    is_system: bool = False
    app_id: Optional[str] = None
    items: list[Finding] = field(default_factory=list)

    @property
    def total_bytes(self) -> int:
        return sum(it.size_bytes for it in self.items)


def _title_quality_score(finding: Finding, candidate: str) -> tuple[int, int, int, int]:
    """Prefer canonical human-readable titles (with spaces/AppID/case) over compressed folder names."""
    has_app_id = 1 if finding.app_id else 0
    not_placeholder = 0 if candidate.lower().startswith(("steam app ", "appid ")) else 1
    has_spaces = 1 if " " in candidate else 0
    return (not_placeholder, has_app_id, has_spaces, len(candidate))


def group_findings_by_game(findings: Iterable[Finding]) -> tuple[list[GameGroup], list[GameGroup]]:
    """Group findings into `(game_groups, system_groups)` sorted by total size descending."""
    games_map: dict[str, GameGroup] = {}
    best_score: dict[str, tuple[int, int, int, int]] = {}
    app_id_to_key: dict[str, str] = {}
    system_map: dict[str, GameGroup] = {}

    items = list(findings)

    # First pass: index known app_id -> normalized name key so `app:<id>` merges if named elsewhere.
    for f in items:
        gkey = f.group_key
        if f.app_id and gkey and gkey.startswith("game:"):
            app_id_to_key.setdefault(f.app_id, gkey)

    for f in items:
        gkey = f.group_key
        if gkey and gkey.startswith("app:") and f.app_id and f.app_id in app_id_to_key:
            gkey = app_id_to_key[f.app_id]

        if not gkey:
            skey = f"sys:{f.category.key}"
            grp = system_map.get(skey)
            if grp is None:
                grp = GameGroup(key=skey, name=f.category.short_label, is_system=True)
                system_map[skey] = grp
            grp.items.append(f)
            continue

        cand_name = (f.game_name or f.title).strip()
        score = _title_quality_score(f, cand_name)
        grp = games_map.get(gkey)
        if grp is None:
            grp = GameGroup(key=gkey, name=cand_name, is_system=False, app_id=f.app_id)
            games_map[gkey] = grp
            best_score[gkey] = score
        else:
            if score > best_score[gkey]:
                grp.name = cand_name
                best_score[gkey] = score
            if not grp.app_id and f.app_id:
                grp.app_id = f.app_id
        grp.items.append(f)

    for grp in list(games_map.values()) + list(system_map.values()):
        grp.items.sort(key=lambda x: (x.size_bytes, not x.is_registry), reverse=True)

    game_groups = sorted(
        games_map.values(),
        key=lambda g: (g.total_bytes, len(g.items), g.name.lower()),
        reverse=True,
    )
    system_groups = sorted(
        system_map.values(),
        key=lambda g: (g.total_bytes, len(g.items)),
        reverse=True,
    )
    return game_groups, system_groups
