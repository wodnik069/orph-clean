"""Scanner for orphaned Steam files, client/GPU caches, registry entries, and Windows game leftovers."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import struct
import threading
import time
from typing import Callable, Iterable, Optional

from .models import Category, Confidence, Finding, InstalledGame, SteamLibrary
from .utils import (
    dir_size_bytes,
    get_disk_usage,
    get_mtime,
    is_admin,
    is_numeric_id,
    is_reparse_or_symlink,
    normalize_name,
)
from .vdf_parser import parse_appinfo_vdf_names, parse_vdf_file

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows fallback
    winreg = None  # type: ignore[assignment]


# Steam internal/runtime AppIDs that should never be flagged as game orphans.
PROTECTED_APP_IDS: set[str] = {
    "7",        # Steam Client
    "760",      # Steam Screenshots / Cloud
    "228980",   # Steamworks Common Redistributables
    "241100",   # Steam Controller Configs
    "1070560",  # Steam Linux Runtime - Soldier
    "1391110",  # Steam Linux Runtime - Sniper
    "1628350",  # Steam Linux Runtime 3.0
    "1493710",  # Proton Experimental
    "1887720",  # Proton 7.0
    "2180100",  # Proton Hotfix
    "2348590",  # Proton 8.0
    "2805730",  # Proton 9.0
    "3658110",  # Proton 10.0
}

# Folders inside steamapps/common that belong to Steam itself, not a single game.
PROTECTED_COMMON_DIRS: set[str] = {
    "steamworks shared",
    "steam controller configs",
    "steamlinuxruntime",
    "steamlinuxruntime_soldier",
    "steamlinuxruntime_sniper",
    "steamvr",
}

# System / vendor / runtime folders that must never be flagged or descended into during profile scans.
PROTECTED_PROFILE_NAMES: set[str] = {
    "microsoft",
    "windows",
    "windowsapps",
    "packages",
    "google",
    "mozilla",
    "firefox",
    "chrome",
    "chromium",
    "edge",
    "opera",
    "yandex",
    "brave",
    "vivaldi",
    "adobe",
    "valve",
    "steam",
    "nvidia",
    "nvidia corporation",
    "amd",
    "intel",
    "python",
    "pythoncore",
    "pip",
    "jetbrains",
    "vscode",
    "code",
    "cursor",
    "programs",
    "temp",
    "tmp",
    "crashdumps",
    "d3dscache",
    "appdata",
    "desktop",
    "downloads",
    "music",
    "pictures",
    "videos",
    "onedrive",
    "dropbox",
    "icloud",
    "common",
    "package cache",
    "directx",
    "dotnet",
    "antigravity",
    "node_modules",
    ".git",
    "discord",
    "telegram desktop",
    "spotify",
    "obsidian",
    "git",
    "npm",
    "npm-cache",
    "yarn",
    "pnpm",
    "cargo",
    "rustup",
    "docker",
    "wsl",
    "orphclean",
}

# Overly generic normalized names that shouldn't auto-match unrelated folders in AppData/Documents.
GENERIC_GAME_NAMES_NORM: set[str] = {
    "game",
    "games",
    "data",
    "temp",
    "logs",
    "cache",
    "test",
    "demo",
    "save",
    "saves",
    "beta",
    "play",
    "home",
    "user",
    "work",
    "docs",
    "files",
    "backup",
    "config",
    "settings",
    "system",
    "common",
    "shared",
    "public",
    "default",
    "update",
    "setup",
    "install",
    "launcher",
    "client",
    "server",
    "studio",
    "studios",
    "engine",
    "tools",
    "audio",
    "video",
    "shader",
    "shaders",
    "mods",
}


# Known Steam client / VR / overlay executables (lowercased stem without .exe)
STEAM_CLIENT_EXE_STEMS: set[str] = {
    "steam",
    "steamwebhelper",
    "steamservice",
    "steamerrorreporter",
    "steamcmd",
    "gameoverlayui",
    "gameoverlayui64",
    "streaming_client",
    "fossilize_replay",
    "vrmonitor",
    "vrserver",
    "vrcompositor",
    "vrdashboard",
    "steamvr",
    "steamxboxutil",
    "steamxboxutil64",
    "write_minidump",
    "gldriverquery",
    "gldriverquery64",
    "vulkandriverquery",
    "vulkandriverquery64",
}

_DUMP_STEM_RE = re.compile(r"^(.+?)(?:\.exe)?(?:\.\d+)?\.dmp$", re.IGNORECASE)
_MDMP_CACHE: dict[str, tuple[int, int, Optional[str]]] = {}


def read_minidump_main_module(path: Path) -> Optional[str]:
    """Read module[0] executable path from a Windows MDMP minidump header (reads <2 KB)."""
    try:
        st = path.stat()
    except OSError:
        return None

    key = str(path).lower()
    cached = _MDMP_CACHE.get(key)
    if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]

    result: Optional[str] = None
    try:
        with path.open("rb") as f:
            hdr = f.read(32)
            if len(hdr) >= 20 and hdr[:4] == b"MDMP":
                _, _, num_streams, dir_rva = struct.unpack_from("<4I", hdr, 0)
                if 0 < num_streams <= 128 and dir_rva < st.st_size:
                    f.seek(dir_rva)
                    directory = f.read(num_streams * 12)
                    for i in range(min(num_streams, len(directory) // 12)):
                        stype, _data_size, rva = struct.unpack_from("<3I", directory, i * 12)
                        if stype == 4:  # ModuleListStream
                            f.seek(rva)
                            mod_hdr = f.read(32)
                            if len(mod_hdr) >= 28:
                                num_mods = struct.unpack_from("<I", mod_hdr, 0)[0]
                                if num_mods > 0:
                                    # MINIDUMP_MODULE: BaseOfImage(8)+Size(4)+CheckSum(4)+TimeDate(4)+ModuleNameRva(4)
                                    name_rva = struct.unpack_from("<I", mod_hdr, 4 + 20)[0]
                                    f.seek(name_rva)
                                    slen_raw = f.read(4)
                                    if len(slen_raw) == 4:
                                        slen = struct.unpack_from("<I", slen_raw, 0)[0]
                                        if 0 < slen <= 2048:
                                            raw_name = f.read(slen)
                                            decoded = raw_name.decode("utf-16-le", errors="replace").rstrip("\x00").strip()
                                            if decoded:
                                                result = decoded
                            break
    except OSError:
        result = None

    _MDMP_CACHE[key] = (st.st_mtime_ns, st.st_size, result)
    return result


def _extract_dump_exe_stem(filename: str) -> str:
    match = _DUMP_STEM_RE.match(filename)
    if match:
        return match.group(1).strip().lower()
    return Path(filename).stem.lower()


def _is_steam_crashdump(
    filename: str,
    module_path: Optional[str],
    steam_prefixes: list[str],
    known_game_norms: set[str],
) -> bool:
    """Classify whether a Windows .dmp crash dump belongs to Steam or a Steam game."""
    stem = _extract_dump_exe_stem(filename)
    if stem in STEAM_CLIENT_EXE_STEMS:
        return True

    if module_path:
        norm_mod = module_path.replace("/", "\\").lower()
        mod_stem = Path(module_path).stem.lower()
        if mod_stem in STEAM_CLIENT_EXE_STEMS:
            return True
        if "\\steamapps\\common\\" in norm_mod or "\\steamapps\\workshop\\" in norm_mod:
            return True
        for prefix in steam_prefixes:
            if norm_mod.startswith(prefix):
                return True
        # Definitive executable path outside Steam directories -> non-Steam app dump
        return False

    # Fallback when MDMP module stream is absent: match exe name against known Steam games
    norm_stem = normalize_name(stem)
    if len(norm_stem) >= 4 and norm_stem not in GENERIC_GAME_NAMES_NORM:
        if norm_stem in known_game_norms:
            return True
        if len(norm_stem) >= 6:
            for gnorm in known_game_norms:
                if len(gnorm) >= 6 and (norm_stem.startswith(gnorm) or gnorm.startswith(norm_stem)):
                    return True
    return False


# Known BattlEye short tags -> canonical game title (for clear display & "By Games" grouping)
BATTLEYE_TAG_TITLES: dict[str, str] = {
    "pubg": "PUBG: BATTLEGROUNDS",
    "tsl": "PUBG: BATTLEGROUNDS",
    "wt": "War Thunder",
    "dune": "Dune: Awakening",
    "r6": "Tom Clancy's Rainbow Six Siege",
    "r6s": "Tom Clancy's Rainbow Six Siege",
    "dayz": "DayZ",
    "arma3": "Arma 3",
    "arma2": "Arma 2",
    "arma2oa": "Arma 2: Operation Arrowhead",
    "ark": "ARK: Survival Evolved",
    "asa": "ARK: Survival Ascended",
    "eft": "Escape from Tarkov",
    "eftarena": "Escape from Tarkov: Arena",
    "d2": "Destiny 2",
    "destiny2": "Destiny 2",
    "fortnite": "Fortnite",
    "gta5": "Grand Theft Auto V",
    "gtav": "Grand Theft Auto V",
    "h1z1": "Z1 Battle Royale",
    "insurgency": "Insurgency",
    "unt": "Unturned",
    "unturned": "Unturned",
    "planet": "PlanetSide 2",
    "ps2": "PlanetSide 2",
    "tibia": "Tibia",
    "ghostrecon": "Ghost Recon",
    "crew": "The Crew",
    "crew2": "The Crew 2",
    "crewmf": "The Crew Motorfest",
    "mountandblade": "Mount & Blade II: Bannerlord",
}

EPIC_PROTECTED_DIRS: set[str] = {
    "launcher",
    "directxredist",
    "ue_5",
    "online services",
    "epiconlineservices",
}

ProgressCallback = Callable[[str], None]


def detect_steam_path() -> Optional[Path]:
    """Detect the primary Steam installation directory on Windows."""
    candidates: list[Path] = []

    if winreg is not None:
        reg_locations = [
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        ]
        for hive, subkey, value_name in reg_locations:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    val, _ = winreg.QueryValueEx(key, value_name)
                    if isinstance(val, str) and val.strip():
                        candidates.append(Path(val))
            except OSError:
                continue

    for env_var in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(env_var)
        if base:
            candidates.append(Path(base) / "Steam")

    candidates.extend([Path("C:/Steam"), Path("D:/Steam"), Path("E:/Steam"), Path("F:/Steam")])

    for candidate in candidates:
        try:
            if candidate.exists() and (candidate / "steamapps").is_dir():
                return candidate.resolve()
        except OSError:
            continue
    return None


def discover_libraries(steam_root: Path) -> list[SteamLibrary]:
    """Parse libraryfolders.vdf and appmanifest_*.acf across all Steam libraries."""
    libraries_by_key: dict[str, SteamLibrary] = {}

    def add_library(lib_path: Path, app_ids: Optional[set[str]] = None) -> None:
        try:
            resolved = lib_path.resolve()
        except OSError:
            resolved = lib_path
        steamapps = resolved / "steamapps"
        if not steamapps.is_dir():
            return
        key = str(resolved).lower()
        if key not in libraries_by_key:
            total_b, free_b = get_disk_usage(resolved)
            libraries_by_key[key] = SteamLibrary(
                path=resolved,
                steamapps_path=steamapps,
                app_ids_in_vdf=set(app_ids or set()),
                disk_total_bytes=total_b,
                disk_free_bytes=free_b,
            )
        elif app_ids:
            libraries_by_key[key].app_ids_in_vdf.update(app_ids)

    add_library(steam_root)

    for vdf_path in (
        steam_root / "steamapps" / "libraryfolders.vdf",
        steam_root / "config" / "libraryfolders.vdf",
    ):
        if vdf_path.is_file():
            try:
                data = parse_vdf_file(vdf_path)
                root_block = data.get("libraryfolders") or data.get("LibraryFolders") or data
                if isinstance(root_block, dict):
                    for key, val in root_block.items():
                        if isinstance(val, dict) and "path" in val:
                            apps_dict = val.get("apps")
                            app_ids = (
                                {str(k) for k in apps_dict.keys()}
                                if isinstance(apps_dict, dict)
                                else set()
                            )
                            add_library(Path(str(val["path"])), app_ids)
                        elif str(key).isdigit() and isinstance(val, str):
                            add_library(Path(val))
            except Exception:
                pass

    for library in libraries_by_key.values():
        _load_installed_manifests(library)

    return list(libraries_by_key.values())


def _load_installed_manifests(library: SteamLibrary) -> None:
    """Populate installed_games for a SteamLibrary from appmanifest_*.acf files."""
    try:
        entries = list(library.steamapps_path.glob("appmanifest_*.acf"))
    except OSError:
        return

    for manifest in entries:
        try:
            parsed = parse_vdf_file(manifest)
            app_state = parsed.get("AppState") or parsed.get("appstate") or parsed
            if not isinstance(app_state, dict):
                continue
            app_id = str(app_state.get("appid") or "").strip()
            if not app_id:
                match = re.search(r"appmanifest_(\d+)\.acf$", manifest.name)
                app_id = match.group(1) if match else ""
            if not app_id:
                continue

            name = str(app_state.get("name") or f"App {app_id}").strip()
            install_dir = str(app_state.get("installdir") or "").strip()
            size_raw = str(app_state.get("SizeOnDisk") or "0").strip()
            size_on_disk = int(size_raw) if size_raw.isdigit() else 0
            state_flags = str(app_state.get("StateFlags") or "").strip()

            library.installed_games[app_id] = InstalledGame(
                app_id=app_id,
                name=name,
                install_dir=install_dir,
                library_path=library.path,
                size_on_disk=size_on_disk,
                state_flags=state_flags,
            )
        except Exception:
            continue


def collect_local_app_names(steam_root: Optional[Path] = None) -> dict[str, str]:
    """Collect known AppID -> game title mappings from local Windows registry and Steam logs."""
    names: dict[str, str] = {
        "228980": "Steamworks Common Redistributables",
    }

    if winreg is not None:
        # HKCU\Software\Valve\Steam\Apps\<appid>
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam\Apps") as apps_key:
                idx = 0
                while True:
                    try:
                        sub_name = winreg.EnumKey(apps_key, idx)
                        idx += 1
                    except OSError:
                        break
                    if sub_name.isdigit():
                        try:
                            with winreg.OpenKey(apps_key, sub_name) as app_key:
                                title, _ = winreg.QueryValueEx(app_key, "Name")
                                if isinstance(title, str) and title.strip():
                                    names[sub_name] = title.strip()
                        except OSError:
                            continue
        except OSError:
            pass

        # Uninstall registry keys for Steam App <appid>
        for hive, reg_path in _uninstall_registry_paths():
            try:
                with winreg.OpenKey(hive, reg_path) as u_key:
                    idx = 0
                    while True:
                        try:
                            sub_name = winreg.EnumKey(u_key, idx)
                            idx += 1
                        except OSError:
                            break
                        if sub_name.startswith("Steam App "):
                            app_id = sub_name.removeprefix("Steam App ").strip()
                            if app_id.isdigit():
                                try:
                                    with winreg.OpenKey(u_key, sub_name) as item_key:
                                        display, _ = winreg.QueryValueEx(item_key, "DisplayName")
                                        if isinstance(display, str) and display.strip():
                                            names.setdefault(app_id, display.strip())
                                except OSError:
                                    continue
            except OSError:
                continue

    if steam_root:
        logs_dir = steam_root / "logs"
        for log_name in ("content_log.txt", "content_log.previous.txt"):
            content_log = logs_dir / log_name
            if content_log.is_file():
                try:
                    # Cap read to last 4 MB if huge
                    size = content_log.stat().st_size
                    with content_log.open("r", encoding="utf-8", errors="ignore") as f:
                        if size > 4 * 1024 * 1024:
                            f.seek(size - 4 * 1024 * 1024)
                        text = f.read()
                    for match in re.finditer(r"AppID\s+(\d+)\s+\(([^)\r\n]+)\)", text):
                        title = match.group(2).strip()
                        if title and not title.isdigit():
                            names.setdefault(match.group(1), title)
                except OSError:
                    pass

    return names


def _uninstall_registry_paths() -> list[tuple[int, str]]:
    if winreg is None:
        return []
    return [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]


def get_default_profile_roots() -> list[Path]:
    """Return standard Windows user profile directories where games store data."""
    roots: list[Path] = []
    user_profile = Path(os.environ.get("USERPROFILE", Path.home()))
    local_app = Path(os.environ.get("LOCALAPPDATA", user_profile / "AppData" / "Local"))
    roaming_app = Path(os.environ.get("APPDATA", user_profile / "AppData" / "Roaming"))
    local_low = user_profile / "AppData" / "LocalLow"
    documents = user_profile / "Documents"
    my_games = documents / "My Games"
    saved_games = user_profile / "Saved Games"

    for candidate in (
        my_games,
        documents,
        saved_games,
        local_app,
        local_low,
        roaming_app,
    ):
        if candidate.is_dir():
            roots.append(candidate)
    return roots


def get_default_programdata_root() -> Optional[Path]:
    """Return Windows ProgramData directory if it exists."""
    pd = Path(os.environ.get("PROGRAMDATA", "C:/ProgramData"))
    return pd if pd.is_dir() else None


class OrphCleanScanner:
    """Scans Steam libraries and Windows profile folders for leftover game data."""

    def __init__(
        self,
        steam_root: Optional[Path] = None,
        profile_roots: Optional[list[Path]] = None,
        programdata_root: Optional[Path] = None,
        local_appdata_root: Optional[Path] = None,
        roaming_appdata_root: Optional[Path] = None,
        programfiles_root: Optional[Path] = None,
        programfiles_x86_root: Optional[Path] = None,
        scan_registry: bool = True,
        exclusions: Optional[Iterable[str]] = None,
        elevated: Optional[bool] = None,
    ) -> None:
        self.steam_root = steam_root or detect_steam_path()
        self.profile_roots = (
            profile_roots if profile_roots is not None else get_default_profile_roots()
        )
        self.programdata_root = (
            programdata_root
            if programdata_root is not None
            else get_default_programdata_root()
        )
        user_profile = Path(os.environ.get("USERPROFILE", Path.home()))
        if local_appdata_root is not None:
            self.local_appdata_root = local_appdata_root
        else:
            self.local_appdata_root = Path(
                os.environ.get("LOCALAPPDATA", user_profile / "AppData" / "Local")
            )
        if roaming_appdata_root is not None:
            self.roaming_appdata_root = roaming_appdata_root
        else:
            self.roaming_appdata_root = Path(
                os.environ.get("APPDATA", user_profile / "AppData" / "Roaming")
            )
        if programfiles_root is not None:
            self.programfiles_root = programfiles_root
        else:
            self.programfiles_root = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        if programfiles_x86_root is not None:
            self.programfiles_x86_root = programfiles_x86_root
        else:
            self.programfiles_x86_root = Path(
                os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")
            )
        self.scan_registry = scan_registry
        self.exclusions: set[str] = {p.strip().lower() for p in (exclusions or ()) if p.strip()}
        self.elevated: bool = is_admin() if elevated is None else elevated
        self.libraries: list[SteamLibrary] = []
        self.app_names: dict[str, str] = {}
        self.uninstalled_game_names: list[str] = []
        self.excluded_skipped_count: int = 0
        self.cancelled: bool = False

    def scan(
        self,
        game_query: str = "",
        include_userdata: bool = True,
        include_gpu_cache: bool = True,
        include_steam_cache: bool = True,
        include_crashdumps: bool = True,
        steam_crashdumps_only: bool = False,
        include_profile_orphans: bool = True,
        include_launchers: bool = True,
        include_anticheats: bool = True,
        include_registry: Optional[bool] = None,
        cancel_event: Optional[threading.Event] = None,
        progress: Optional[ProgressCallback] = None,
    ) -> list[Finding]:
        """Run a full read-only scan and return discovered leftover findings."""
        findings: list[Finding] = []
        seen_paths: set[str] = set()
        self.excluded_skipped_count = 0
        self.cancelled = False

        def is_cancelled() -> bool:
            if cancel_event is not None and cancel_event.is_set():
                self.cancelled = True
                return True
            return False

        def add_finding(item: Finding) -> None:
            norm = item.path.lower()
            if norm in self.exclusions:
                self.excluded_skipped_count += 1
                return
            if norm in seen_paths:
                return
            seen_paths.add(norm)
            findings.append(item)

        if progress:
            progress("Поиск библиотек Steam...")

        self.app_names = collect_local_app_names(self.steam_root)
        # Keep played/known history IDs separate before merging full appinfo.vdf metadata
        # so Spotlight suggestions only show games previously on this PC, not all cached store items.
        history_app_ids: set[str] = set(self.app_names.keys())

        if self.steam_root:
            appinfo_path = self.steam_root / "appcache" / "appinfo.vdf"
            if appinfo_path.is_file():
                for aid, title in parse_appinfo_vdf_names(appinfo_path).items():
                    self.app_names.setdefault(aid, title)

        all_installed_ids: set[str] = set()
        installed_names_norm: set[str] = set()

        if self.steam_root and self.steam_root.is_dir():
            self.libraries = discover_libraries(self.steam_root)
            for lib in self.libraries:
                for app_id, game in lib.installed_games.items():
                    all_installed_ids.add(app_id)
                    self.app_names[app_id] = game.name
                    if game.name:
                        installed_names_norm.add(normalize_name(game.name))
                    if game.install_dir:
                        installed_names_norm.add(normalize_name(game.install_dir))
        else:
            self.libraries = []

        if is_cancelled():
            return findings

        orphan_name_hints: set[str] = set()

        # Populate known uninstalled game suggestions from HKCU/Steam logs (plus resolved orphans below)
        uninstalled_suggestions: list[str] = []
        seen_sugg: set[str] = set()
        for app_id in history_app_ids:
            title = self.app_names.get(app_id, "")
            if not title or app_id in all_installed_ids or app_id in PROTECTED_APP_IDS:
                continue
            nt = normalize_name(title)
            if len(nt) >= 3 and nt not in installed_names_norm and nt not in seen_sugg:
                seen_sugg.add(nt)
                uninstalled_suggestions.append(title)

        # 1. Scan each Steam library
        for lib in self.libraries:
            if is_cancelled():
                return findings
            if progress:
                progress(f"Сканирование библиотеки: {lib.path}")
            self._scan_common_orphans(lib, orphan_name_hints, add_finding, cancel_event)
            self._scan_appid_folder(
                folder=lib.steamapps_path / "shadercache",
                category=Category.SHADERCACHE_ORPHAN,
                reason="Кэш шейдеров от удалённой из Steam игры",
                all_installed_ids=all_installed_ids,
                selected_by_default=True,
                confidence=Confidence.HIGH,
                add_finding=add_finding,
                orphan_name_hints=orphan_name_hints,
                cancel_event=cancel_event,
            )
            self._scan_appid_folder(
                folder=lib.steamapps_path / "compatdata",
                category=Category.SHADERCACHE_ORPHAN,
                reason="Данные совместимости (compatdata) удалённой игры",
                all_installed_ids=all_installed_ids,
                selected_by_default=False,
                confidence=Confidence.MEDIUM,
                add_finding=add_finding,
                orphan_name_hints=orphan_name_hints,
                cancel_event=cancel_event,
            )
            self._scan_workshop_orphans(lib, all_installed_ids, add_finding, orphan_name_hints, cancel_event)
            self._scan_downloading_and_temp(lib, all_installed_ids, add_finding, cancel_event)

        if is_cancelled():
            return findings

        # 2. Scan Steam client caches (htmlcache, httpcache, dumps, logs)
        if include_steam_cache and self.steam_root:
            if progress:
                progress("Проверка кэша и логов клиента Steam...")
            self._scan_steam_client_caches(add_finding, cancel_event)

        if is_cancelled():
            return findings

        # 3. Scan Steam userdata
        if include_userdata and self.steam_root:
            if progress:
                progress("Проверка Steam userdata...")
            self._scan_userdata_orphans(all_installed_ids, add_finding, orphan_name_hints, cancel_event)

        if is_cancelled():
            return findings

        # 4. CrashDumps and GPU caches
        if include_crashdumps:
            if progress:
                progress("Проверка дампов сбоев Windows...")
            known_game_norms = set(installed_names_norm)
            for aid in history_app_ids:
                t = self.app_names.get(aid, "")
                if t:
                    nt = normalize_name(t)
                    if len(nt) >= 4 and nt not in GENERIC_GAME_NAMES_NORM:
                        known_game_norms.add(nt)
            for h in orphan_name_hints:
                nh = normalize_name(h)
                if len(nh) >= 4 and nh not in GENERIC_GAME_NAMES_NORM:
                    known_game_norms.add(nh)
            self._scan_crashdumps(
                add_finding,
                known_game_norms=known_game_norms,
                steam_only=steam_crashdumps_only,
            )

        if is_cancelled():
            return findings

        if include_gpu_cache:
            if progress:
                progress("Проверка кэша видеодрайвера...")
            self._scan_gpu_caches(add_finding, cancel_event)

        if is_cancelled():
            return findings

        # 4b. Other launchers (Epic Games, EA App / Origin, Ubisoft Connect, GOG Galaxy)
        if include_launchers:
            if progress:
                progress("Проверка лаунчеров (Epic, EA, Ubisoft, GOG)...")
            self._scan_other_launchers(add_finding, cancel_event)

        if is_cancelled():
            return findings

        # 4c. Anti-cheats (EasyAntiCheat, BattlEye, EA AntiCheat)
        if include_anticheats:
            if progress:
                progress("Проверка античитов (EAC, BattlEye, EA AC)...")
            self._scan_anticheats(installed_names_norm, add_finding, cancel_event)

        if is_cancelled():
            return findings

        # 5. Registry Steam App uninstall orphans
        should_scan_reg = self.scan_registry if include_registry is None else (self.scan_registry and include_registry)
        if should_scan_reg and winreg is not None:
            if progress:
                progress("Проверка записей Steam в реестре Windows...")
            self._scan_registry_orphans(all_installed_ids, orphan_name_hints, add_finding)

        if is_cancelled():
            return findings

        # Include resolved orphan game names (e.g. decoded via binary appinfo.vdf) in Spotlight suggestions
        for hint in orphan_name_hints:
            nh = normalize_name(hint)
            if len(nh) >= 3 and nh not in installed_names_norm and nh not in seen_sugg:
                seen_sugg.add(nh)
                uninstalled_suggestions.append(hint)
        self.uninstalled_game_names = sorted(uninstalled_suggestions, key=str.lower)

        # 6. Profile leftovers matching discovered orphan names (1-level and 2-level Publisher/Game)
        if include_profile_orphans and orphan_name_hints:
            if progress:
                progress("Поиск следов в AppData и Документах...")
            self._scan_profile_matches(
                queries=orphan_name_hints,
                installed_names_norm=installed_names_norm,
                from_user_query=False,
                add_finding=add_finding,
                cancel_event=cancel_event,
            )

        if is_cancelled():
            return findings

        if game_query.strip():
            if progress:
                progress(f"Глубокий поиск игры «{game_query.strip()}»...")
            self._scan_explicit_game_query(
                query=game_query.strip(),
                installed_names_norm=installed_names_norm,
                add_finding=add_finding,
                cancel_event=cancel_event,
            )

        findings.sort(key=lambda item: (item.size_bytes, 1 if item.confidence == Confidence.HIGH else 0), reverse=True)
        return findings

    @staticmethod
    def _parallel_dir_sizes(
        paths: list[Path],
        cancel_event: Optional[threading.Event] = None,
    ) -> list[int]:
        """Compute sizes for multiple directories concurrently to saturate NVMe/SSD queue depth."""
        count = len(paths)
        if count == 0:
            return []
        if count == 1:
            return [dir_size_bytes(paths[0], cancel_event)]
        workers = min(8, count, max(2, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(lambda p: dir_size_bytes(p, cancel_event), paths))

    def _scan_common_orphans(
        self,
        lib: SteamLibrary,
        orphan_name_hints: set[str],
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        common_dir = lib.steamapps_path / "common"
        if not common_dir.is_dir():
            return

        installed_dirs = {
            game.install_dir.lower()
            for game in lib.installed_games.values()
            if game.install_dir
        }

        try:
            entries = list(common_dir.iterdir())
        except OSError:
            return

        candidates: list[Path] = []
        for entry in entries:
            if cancel_event is not None and cancel_event.is_set():
                return
            if not entry.is_dir() or is_reparse_or_symlink(entry):
                continue
            lower_name = entry.name.lower()
            if lower_name in installed_dirs:
                continue
            if lower_name in PROTECTED_COMMON_DIRS or lower_name.startswith("proton"):
                continue
            if str(entry).lower() in self.exclusions:
                self.excluded_skipped_count += 1
                continue
            orphan_name_hints.add(entry.name)
            candidates.append(entry)

        if not candidates or (cancel_event is not None and cancel_event.is_set()):
            return
        sizes = self._parallel_dir_sizes(candidates, cancel_event)
        for entry, size in zip(candidates, sizes):
            add_finding(
                Finding(
                    category=Category.COMMON_ORPHAN,
                    title=entry.name,
                    path=str(entry),
                    size_bytes=size,
                    confidence=Confidence.HIGH,
                    reason="Папка осталась в steamapps/common, но игра не установлена",
                    selected_by_default=True,
                    modified_ts=get_mtime(entry),
                    is_dir=True,
                    game_name=entry.name,
                )
            )

    def _scan_appid_folder(
        self,
        folder: Path,
        category: Category,
        reason: str,
        all_installed_ids: set[str],
        selected_by_default: bool,
        confidence: Confidence,
        add_finding: Callable[[Finding], None],
        orphan_name_hints: Optional[set[str]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        if not folder.is_dir():
            return
        try:
            entries = list(folder.iterdir())
        except OSError:
            return

        for entry in entries:
            if cancel_event is not None and cancel_event.is_set():
                return
            if not entry.is_dir() or is_reparse_or_symlink(entry):
                continue
            app_id = entry.name
            if not is_numeric_id(app_id):
                continue
            if app_id in all_installed_ids or app_id in PROTECTED_APP_IDS:
                continue
            size = dir_size_bytes(entry, cancel_event)
            known_title = self.app_names.get(app_id)
            title = known_title or f"AppID {app_id}"
            if known_title and orphan_name_hints is not None:
                orphan_name_hints.add(known_title)
            add_finding(
                Finding(
                    category=category,
                    title=title,
                    path=str(entry),
                    size_bytes=size,
                    confidence=confidence,
                    reason=reason,
                    app_id=app_id,
                    selected_by_default=selected_by_default,
                    modified_ts=get_mtime(entry),
                    is_dir=True,
                    game_name=known_title or title,
                )
            )

    def _scan_workshop_orphans(
        self,
        lib: SteamLibrary,
        all_installed_ids: set[str],
        add_finding: Callable[[Finding], None],
        orphan_name_hints: set[str],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        workshop_dir = lib.steamapps_path / "workshop"
        if not workshop_dir.is_dir():
            return
        for sub in ("content", "downloads", "temp"):
            self._scan_appid_folder(
                folder=workshop_dir / sub,
                category=Category.WORKSHOP_ORPHAN,
                reason=f"Файлы Steam Workshop ({sub}) от удалённой игры",
                all_installed_ids=all_installed_ids,
                selected_by_default=True,
                confidence=Confidence.HIGH,
                add_finding=add_finding,
                orphan_name_hints=orphan_name_hints,
                cancel_event=cancel_event,
            )

        # Also detect orphaned appworkshop_<appid>.acf manifest files
        try:
            for acf in workshop_dir.glob("appworkshop_*.acf"):
                if not acf.is_file() or is_reparse_or_symlink(acf):
                    continue
                match = re.match(r"^appworkshop_(\d+)\.acf$", acf.name, re.IGNORECASE)
                if not match:
                    continue
                app_id = match.group(1)
                if app_id in all_installed_ids or app_id in PROTECTED_APP_IDS:
                    continue
                title = self.app_names.get(app_id, f"AppID {app_id}")
                try:
                    size = acf.stat().st_size
                except OSError:
                    size = 0
                add_finding(
                    Finding(
                        category=Category.WORKSHOP_ORPHAN,
                        title=f"{title} (манифест)",
                        path=str(acf),
                        size_bytes=size,
                        confidence=Confidence.HIGH,
                        reason="Осиротевший манифест Steam Workshop (appworkshop_*.acf) удалённой игры",
                        app_id=app_id,
                        selected_by_default=True,
                        modified_ts=get_mtime(acf),
                        is_dir=False,
                        game_name=title,
                    )
                )
        except OSError:
            pass

    def _scan_downloading_and_temp(
        self,
        lib: SteamLibrary,
        all_installed_ids: set[str],
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        downloading = lib.steamapps_path / "downloading"
        if downloading.is_dir():
            try:
                for entry in downloading.iterdir():
                    if cancel_event is not None and cancel_event.is_set():
                        return
                    if is_reparse_or_symlink(entry):
                        continue
                    name = entry.name
                    if name in PROTECTED_APP_IDS:
                        continue
                    # If an appmanifest exists and StateFlags != "4", Steam may be actively updating it.
                    if name in lib.installed_games:
                        game = lib.installed_games[name]
                        if game.state_flags and game.state_flags != "4":
                            continue
                    size = dir_size_bytes(entry, cancel_event)
                    if size == 0 and entry.is_file():
                        continue
                    title = self.app_names.get(name, f"AppID {name}") if is_numeric_id(name) else name
                    app_id = name if is_numeric_id(name) else None
                    is_installed = name in all_installed_ids
                    add_finding(
                        Finding(
                            category=Category.DOWNLOADING_TEMP,
                            title=title,
                            path=str(entry),
                            size_bytes=size,
                            confidence=Confidence.MEDIUM if is_installed else Confidence.HIGH,
                            reason=(
                                "Зависшие файлы загрузки Steam"
                                if not is_installed
                                else "Незавершённые временные файлы обновления"
                            ),
                            app_id=app_id,
                            selected_by_default=not is_installed,
                            modified_ts=get_mtime(entry),
                            is_dir=entry.is_dir(),
                        )
                    )
            except OSError:
                pass

        temp_dir = lib.steamapps_path / "temp"
        if temp_dir.is_dir():
            cutoff = time.time() - 600
            try:
                for entry in temp_dir.iterdir():
                    if cancel_event is not None and cancel_event.is_set():
                        return
                    if is_reparse_or_symlink(entry):
                        continue
                    name = entry.name
                    if name in PROTECTED_APP_IDS:
                        continue
                    # Skip actively updating installed apps
                    if name in lib.installed_games:
                        game = lib.installed_games[name]
                        if game.state_flags and game.state_flags != "4":
                            continue
                    try:
                        if entry.stat().st_mtime > cutoff:
                            continue
                    except OSError:
                        continue
                    size = dir_size_bytes(entry, cancel_event)
                    app_id = name if is_numeric_id(name) else None
                    title = self.app_names.get(name, f"AppID {name}") if app_id else name
                    is_installed = name in all_installed_ids
                    add_finding(
                        Finding(
                            category=Category.DOWNLOADING_TEMP,
                            title=title,
                            path=str(entry),
                            size_bytes=size,
                            confidence=Confidence.MEDIUM if is_installed else Confidence.HIGH,
                            reason=(
                                "Пустая или старая временная папка установленной игры (steamapps/temp)"
                                if is_installed
                                else "Временные файлы Steam (steamapps/temp)"
                            ),
                            app_id=app_id,
                            selected_by_default=not is_installed,
                            modified_ts=get_mtime(entry),
                            is_dir=entry.is_dir(),
                        )
                    )
            except OSError:
                pass

    def _scan_steam_client_caches(
        self,
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        assert self.steam_root is not None
        targets: list[tuple[str, Path, Confidence, bool, str]] = [
            (
                "Steam Browser Cache (htmlcache)",
                self.local_appdata_root / "Steam" / "htmlcache",
                Confidence.LOW,
                False,
                "Кэш встроенного браузера Steam (Chromium). Очищается содержимое; пересоздаётся автоматически.",
            ),
            (
                "Steam HTTP Cache (httpcache)",
                self.steam_root / "appcache" / "httpcache",
                Confidence.LOW,
                False,
                "Кэш HTTP-запросов клиента Steam. Очищается содержимое; пересоздаётся автоматически.",
            ),
            (
                "Steam Crash Dumps (dumps)",
                self.steam_root / "dumps",
                Confidence.HIGH,
                True,
                "Дампы аварийного завершения клиента Steam (.dmp). Безопасны к удалению.",
            ),
            (
                "Steam Client Logs (logs)",
                self.steam_root / "logs",
                Confidence.LOW,
                False,
                "Журналы работы клиента Steam. Занятые активным процессом файлы будут пропущены.",
            ),
        ]
        candidates: list[tuple[str, Path, Confidence, bool, str]] = [
            item
            for item in targets
            if item[1].is_dir() and not is_reparse_or_symlink(item[1])
        ]
        if not candidates or (cancel_event is not None and cancel_event.is_set()):
            return
        sizes = self._parallel_dir_sizes([c[1] for c in candidates], cancel_event)
        for (label, target, confidence, default_sel, reason), size in zip(candidates, sizes):
            if size > 0:
                add_finding(
                    Finding(
                        category=Category.STEAM_CACHE,
                        title=label,
                        path=str(target),
                        size_bytes=size,
                        confidence=confidence,
                        reason=reason,
                        selected_by_default=default_sel,
                        contents_only=True,
                        modified_ts=get_mtime(target),
                        is_dir=True,
                    )
                )

    def _scan_userdata_orphans(
        self,
        all_installed_ids: set[str],
        add_finding: Callable[[Finding], None],
        orphan_name_hints: set[str],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        assert self.steam_root is not None
        userdata_dir = self.steam_root / "userdata"
        if not userdata_dir.is_dir():
            return
        try:
            user_dirs = [d for d in userdata_dir.iterdir() if d.is_dir() and not is_reparse_or_symlink(d)]
        except OSError:
            return

        for user_dir in user_dirs:
            self._scan_appid_folder(
                folder=user_dir,
                category=Category.USERDATA_ORPHAN,
                reason="Локальные сохранения, скриншоты или настройки контроллера (проверьте перед удалением!)",
                all_installed_ids=all_installed_ids,
                selected_by_default=False,
                confidence=Confidence.MEDIUM,
                add_finding=add_finding,
                orphan_name_hints=orphan_name_hints,
                cancel_event=cancel_event,
            )

    def _scan_crashdumps(
        self,
        add_finding: Callable[[Finding], None],
        known_game_norms: Optional[set[str]] = None,
        steam_only: bool = False,
    ) -> None:
        crash_dir = self.local_appdata_root / "CrashDumps"
        if not crash_dir.is_dir():
            return

        steam_prefixes: list[str] = []
        if self.steam_root:
            steam_prefixes.append(str(self.steam_root).replace("/", "\\").rstrip("\\").lower() + "\\")
        for lib in self.libraries:
            pref = str(lib.path).replace("/", "\\").rstrip("\\").lower() + "\\"
            if pref not in steam_prefixes:
                steam_prefixes.append(pref)
        game_norms = known_game_norms or set()

        try:
            for entry in crash_dir.iterdir():
                if entry.is_file() and not is_reparse_or_symlink(entry) and entry.suffix.lower() == ".dmp":
                    try:
                        st = entry.stat()
                        size = st.st_size
                        mtime = st.st_mtime
                    except OSError:
                        size = 0
                        mtime = None

                    module_path = read_minidump_main_module(entry)
                    is_steam = _is_steam_crashdump(entry.name, module_path, steam_prefixes, game_norms)
                    if steam_only and not is_steam:
                        continue

                    if is_steam:
                        confidence = Confidence.HIGH
                        default_sel = True
                        reason = "Дамп аварийного завершения Steam или игры Steam (.dmp)"
                    else:
                        confidence = Confidence.MEDIUM
                        default_sel = False
                        proc_label = Path(module_path).name if module_path else _extract_dump_exe_stem(entry.name)
                        reason = f"Дамп сторонней программы ({proc_label}, не Steam) — снят с автовыбора"

                    dump_game_name: Optional[str] = None
                    if is_steam and module_path:
                        m_common = re.search(r"\\steamapps\\common\\([^\\]+)\\", module_path.replace("/", "\\"), re.IGNORECASE)
                        if m_common:
                            dump_game_name = m_common.group(1)

                    add_finding(
                        Finding(
                            category=Category.CRASH_DUMPS,
                            title=entry.name,
                            path=str(entry),
                            size_bytes=size,
                            confidence=confidence,
                            reason=reason,
                            selected_by_default=default_sel,
                            modified_ts=mtime,
                            is_dir=False,
                            is_steam_related=is_steam,
                            source_exe=module_path,
                            game_name=dump_game_name,
                        )
                    )
        except OSError:
            pass

    def _scan_gpu_caches(
        self,
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        cache_targets = [
            ("D3DSCache", self.local_appdata_root / "D3DSCache"),
            ("NVIDIA DXCache", self.local_appdata_root / "NVIDIA" / "DXCache"),
            ("NVIDIA GLCache", self.local_appdata_root / "NVIDIA" / "GLCache"),
            ("NVIDIA NV_Cache", self.local_appdata_root / "NVIDIA Corporation" / "NV_Cache"),
            ("AMD DxCache", self.local_appdata_root / "AMD" / "DxCache"),
            ("AMD DxcCache", self.local_appdata_root / "AMD" / "DxcCache"),
            ("AMD GLCache", self.local_appdata_root / "AMD" / "GLCache"),
            ("AMD VkCache", self.local_appdata_root / "AMD" / "VkCache"),
            ("Intel ShaderCache", self.local_appdata_root / "Intel" / "ShaderCache"),
        ]
        if self.programdata_root and self.programdata_root.is_dir():
            cache_targets.append(
                ("NVIDIA Global NV_Cache", self.programdata_root / "NVIDIA Corporation" / "NV_Cache")
            )

        gpu_candidates = [
            (label, target)
            for label, target in cache_targets
            if target.is_dir() and not is_reparse_or_symlink(target)
        ]
        if not gpu_candidates or (cancel_event is not None and cancel_event.is_set()):
            return
        sizes = self._parallel_dir_sizes([t for _, t in gpu_candidates], cancel_event)
        for (label, target), size in zip(gpu_candidates, sizes):
            if size > 0:
                add_finding(
                    Finding(
                        category=Category.GPU_CACHE,
                        title=label,
                        path=str(target),
                        size_bytes=size,
                        confidence=Confidence.LOW,
                        reason="Общий кэш шейдеров драйвера (очищается содержимое, занятые файлы пропускаются, пересоздастся сам)",
                        selected_by_default=False,
                        contents_only=True,
                        modified_ts=get_mtime(target),
                        is_dir=True,
                    )
                )

    def _is_under_program_files(self, path: Path) -> bool:
        norm = str(path).replace("/", "\\").lower()
        for root in (self.programfiles_root, self.programfiles_x86_root):
            pref = str(root).replace("/", "\\").rstrip("\\").lower() + "\\"
            if norm.startswith(pref):
                return True
        return False

    def _scan_other_launchers(
        self,
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        """Scan rebuildable caches and uninstalled leftovers of Epic, EA App/Origin, Ubisoft, and GOG."""
        local = self.local_appdata_root
        roaming = self.roaming_appdata_root
        pd = self.programdata_root
        pf = self.programfiles_root
        pf86 = self.programfiles_x86_root

        # Candidate tuples: (title, path, confidence, contents_only, reason, requires_admin, game_name)
        dir_candidates: list[tuple[str, Path, Confidence, bool, str, bool, Optional[str]]] = []

        def queue_dir(
            title: str,
            path: Path,
            confidence: Confidence,
            contents_only: bool,
            reason: str,
            *,
            requires_admin: Optional[bool] = None,
            game_name: Optional[str] = None,
        ) -> None:
            if not path.is_dir() or is_reparse_or_symlink(path):
                return
            if str(path).lower() in self.exclusions:
                self.excluded_skipped_count += 1
                return
            req_adm = self._is_under_program_files(path) if requires_admin is None else requires_admin
            dir_candidates.append((title, path, confidence, contents_only, reason, req_adm, game_name))

        # --- 1. Epic Games Launcher ---
        epic_installed = any(
            exe.is_file()
            for exe in (
                pf86 / "Epic Games" / "Launcher" / "Portal" / "Binaries" / "Win64" / "EpicGamesLauncher.exe",
                pf86 / "Epic Games" / "Launcher" / "Portal" / "Binaries" / "Win32" / "EpicGamesLauncher.exe",
                pf / "Epic Games" / "Launcher" / "Portal" / "Binaries" / "Win64" / "EpicGamesLauncher.exe",
            )
        )
        epic_saved = local / "EpicGamesLauncher" / "Saved"
        if epic_installed:
            if epic_saved.is_dir():
                try:
                    for e in epic_saved.iterdir():
                        if e.is_dir() and e.name.lower().startswith("webcache"):
                            queue_dir(
                                f"Epic Games WebCache ({e.name})",
                                e,
                                Confidence.LOW,
                                True,
                                "Кэш встроенного браузера Epic Games Launcher (пересоздастся автоматически)",
                            )
                except OSError:
                    pass
                queue_dir(
                    "Epic Games Logs",
                    epic_saved / "Logs",
                    Confidence.LOW,
                    True,
                    "Журналы работы Epic Games Launcher",
                )
                queue_dir(
                    "Epic Games Crashes",
                    epic_saved / "Crashes",
                    Confidence.HIGH,
                    True,
                    "Отчёты и дампы сбоев Epic Games Launcher",
                )
            if pd:
                queue_dir(
                    "Epic Games VaultCache",
                    pd / "Epic" / "EpicGamesLauncher" / "VaultCache",
                    Confidence.LOW,
                    True,
                    "Кэш загрузок/хранилища Epic Games (проверьте, если используете Unreal Engine)",
                )
        else:
            queue_dir(
                "Epic Games Launcher (остатки AppData)",
                local / "EpicGamesLauncher",
                Confidence.MEDIUM,
                False,
                "Лаунчер Epic Games не установлен — остаточная папка в AppData\\Local",
            )
            queue_dir(
                "Epic Games / EOS (остатки AppData)",
                local / "Epic Games",
                Confidence.MEDIUM,
                False,
                "Лаунчер Epic Games не установлен — остаточные данные EOS в AppData\\Local",
            )

        # Orphaned Epic game folders compared against Manifests/*.item
        epic_manifest_dirs: set[str] = set()
        if pd:
            mdir = pd / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
            if mdir.is_dir():
                try:
                    for item_file in mdir.glob("*.item"):
                        try:
                            meta = json.loads(item_file.read_text(encoding="utf-8", errors="ignore"))
                            loc = str(meta.get("InstallLocation") or "").strip()
                            if loc:
                                epic_manifest_dirs.add(str(Path(loc)).replace("/", "\\").rstrip("\\").lower())
                        except (OSError, ValueError):
                            continue
                except OSError:
                    pass

        for epic_games_root in (pf / "Epic Games", pf86 / "Epic Games"):
            if epic_games_root.is_dir():
                try:
                    for e in epic_games_root.iterdir():
                        if not e.is_dir() or is_reparse_or_symlink(e):
                            continue
                        low = e.name.lower()
                        if low in EPIC_PROTECTED_DIRS or low.startswith("ue_"):
                            continue
                        norm_e = str(e).replace("/", "\\").rstrip("\\").lower()
                        if norm_e in epic_manifest_dirs:
                            continue
                        queue_dir(
                            f"{e.name} (Epic)",
                            e,
                            Confidence.MEDIUM,
                            False,
                            "Папка в Epic Games отсутствует среди установленных манифестов (.item) — проверьте вручную",
                            game_name=e.name,
                        )
                except OSError:
                    pass

        # --- 2. EA App & Legacy Origin ---
        ea_installed = any(
            exe.is_file()
            for exe in (
                pf / "Electronic Arts" / "EA Desktop" / "EA Desktop" / "EADesktop.exe",
                pf / "Electronic Arts" / "EA Desktop" / "EADesktop.exe",
                pf86 / "Electronic Arts" / "EA Desktop" / "EA Desktop" / "EADesktop.exe",
            )
        )
        ea_local = local / "Electronic Arts" / "EA Desktop"
        if ea_installed:
            for sub, lbl, rsn in (
                ("CEF", "EA App Browser Cache (CEF)", "Кэш встроенного браузера EA App (пересоздастся автоматически)"),
                ("IGOCache", "EA App Overlay Cache (IGOCache)", "Кэш внутриигрового оверлея EA App"),
                ("OfflineCache", "EA App Offline Cache", "Оффлайн-кэш клиента EA App"),
                ("SplashArtwork", "EA App Splash Artwork Cache", "Кэш обложек и заставок EA App"),
                ("Logs", "EA App Logs", "Журналы работы клиента EA App"),
                ("cache", "EA App Cache", "Общий кэш клиента EA App"),
            ):
                queue_dir(lbl, ea_local / sub, Confidence.LOW, True, rsn)
        else:
            queue_dir(
                "EA App (остатки AppData)",
                ea_local,
                Confidence.MEDIUM,
                False,
                "EA App не установлен — остаточные данные клиента в AppData\\Local",
            )
            queue_dir(
                "EA Desktop (остатки EADesktop)",
                local / "EADesktop",
                Confidence.MEDIUM,
                False,
                "EA App не установлен — остаточная папка EADesktop",
            )
            if pd:
                queue_dir(
                    "EA Desktop (остатки ProgramData)",
                    pd / "EA Desktop",
                    Confidence.MEDIUM,
                    False,
                    "EA App не установлен — остаточные данные в ProgramData",
                )

        # Deprecated Origin leftovers (only if Origin.exe is not installed)
        origin_installed = any(
            exe.is_file()
            for exe in (pf86 / "Origin" / "Origin.exe", pf / "Origin" / "Origin.exe")
        )
        if not origin_installed:
            queue_dir(
                "Origin (устаревший лаунчер, Local)",
                local / "Origin",
                Confidence.MEDIUM,
                False,
                "Устаревший лаунчер EA Origin не установлен — остатки в AppData\\Local",
            )
            queue_dir(
                "Origin (устаревший лаунчер, Roaming)",
                roaming / "Origin",
                Confidence.MEDIUM,
                False,
                "Устаревший лаунчер EA Origin не установлен — остатки в AppData\\Roaming",
            )
            if pd:
                queue_dir(
                    "Origin (устаревший лаунчер, ProgramData)",
                    pd / "Origin",
                    Confidence.MEDIUM,
                    False,
                    "Устаревший лаунчер EA Origin не установлен — остатки в ProgramData",
                )

        # --- 3. Ubisoft Connect ---
        ubi_pf = pf86 / "Ubisoft" / "Ubisoft Game Launcher"
        ubi_installed = any(
            exe.is_file()
            for exe in (
                ubi_pf / "UbisoftConnect.exe",
                ubi_pf / "upc.exe",
                pf / "Ubisoft" / "Ubisoft Game Launcher" / "UbisoftConnect.exe",
            )
        )
        ubi_local = local / "Ubisoft Game Launcher"
        if ubi_installed:
            for base, tag in ((ubi_local, "Local"), (ubi_pf, "Program Files")):
                for sub, lbl in (
                    ("cache", f"Ubisoft Connect Cache ({tag})"),
                    ("logs", f"Ubisoft Connect Logs ({tag})"),
                    ("crashes", f"Ubisoft Connect Crashes ({tag})"),
                ):
                    queue_dir(
                        lbl,
                        base / sub,
                        Confidence.HIGH if sub == "crashes" else Confidence.LOW,
                        True,
                        "Кэш/логи Ubisoft Connect (папка savegames не затрагивается)",
                    )
        else:
            queue_dir(
                "Ubisoft Connect (остатки AppData)",
                ubi_local,
                Confidence.MEDIUM,
                False,
                "Ubisoft Connect не установлен — остаточная папка (проверьте наличие savegames!)",
            )

        # --- 4. GOG Galaxy ---
        gog_installed = any(
            exe.is_file()
            for exe in (
                pf86 / "GOG Galaxy" / "GalaxyClient.exe",
                pf / "GOG Galaxy" / "GalaxyClient.exe",
            )
        )
        gog_local = local / "GOG.com" / "Galaxy"
        gog_pd = (pd / "GOG.com" / "Galaxy") if pd else None
        if gog_installed:
            for base, tag in ((gog_local, "Local"), (gog_pd, "ProgramData")):
                if base is None:
                    continue
                for sub, lbl in (
                    ("webcache", f"GOG Galaxy WebCache ({tag})"),
                    ("logs", f"GOG Galaxy Logs ({tag})"),
                    ("crashdumps", f"GOG Galaxy CrashDumps ({tag})"),
                ):
                    queue_dir(
                        lbl,
                        base / sub,
                        Confidence.HIGH if sub == "crashdumps" else Confidence.LOW,
                        True,
                        "Кэш, логи или дампы клиента GOG Galaxy",
                    )
        else:
            queue_dir(
                "GOG Galaxy (остатки AppData)",
                gog_local,
                Confidence.MEDIUM,
                False,
                "GOG Galaxy не установлен — остаточные данные в AppData\\Local",
            )
            if gog_pd is not None:
                queue_dir(
                    "GOG Galaxy (остатки ProgramData)",
                    gog_pd,
                    Confidence.MEDIUM,
                    False,
                    "GOG Galaxy не установлен — остаточные данные в ProgramData",
                )

        if not dir_candidates or (cancel_event is not None and cancel_event.is_set()):
            return

        sizes = self._parallel_dir_sizes([c[1] for c in dir_candidates], cancel_event)
        for (title, path, conf, contents_only, reason, req_adm, gname), size in zip(dir_candidates, sizes):
            if size == 0:
                continue
            final_reason = reason
            if req_adm and not self.elevated:
                final_reason += " (для удаления нужны права администратора)"
            add_finding(
                Finding(
                    category=Category.LAUNCHER_LEFTOVER,
                    title=title,
                    path=str(path),
                    size_bytes=size,
                    confidence=conf,
                    reason=final_reason,
                    selected_by_default=False,
                    requires_admin=req_adm,
                    contents_only=contents_only,
                    modified_ts=get_mtime(path),
                    is_dir=True,
                    is_steam_related=False,
                    game_name=gname,
                )
            )

    def _has_installed_steam_game_with_subdir(self, subdir_names: set[str]) -> bool:
        """Fast shallow check whether any currently installed Steam game contains a given anti-cheat folder."""
        targets = {n.lower() for n in subdir_names}
        for lib in self.libraries:
            common_dir = lib.steamapps_path / "common"
            for game in lib.installed_games.values():
                if not game.install_dir:
                    continue
                gpath = common_dir / game.install_dir
                if not gpath.is_dir():
                    continue
                try:
                    with os.scandir(gpath) as it:
                        for entry in it:
                            if entry.name.lower() in targets:
                                return True
                except OSError:
                    continue
        return False

    def _scan_anticheats(
        self,
        installed_names_norm: set[str],
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        """Scan leftover caches, logs, and per-game services of BattlEye, EasyAntiCheat, and EA AntiCheat."""
        local = self.local_appdata_root
        roaming = self.roaming_appdata_root
        pd = self.programdata_root
        pf = self.programfiles_root
        pf86 = self.programfiles_x86_root

        dir_items: list[tuple[str, Path, Confidence, bool, str, bool, Optional[str]]] = []

        def is_tag_installed(tag: str, mapped_title: Optional[str]) -> bool:
            nt = normalize_name(tag)
            if nt and nt in installed_names_norm:
                return True
            if mapped_title and normalize_name(mapped_title) in installed_names_norm:
                return True
            return False

        # --- 1. BattlEye (per-game LocalAppData\BattlEye\<tag> + Common Files\BattlEye\BEService_<tag>.exe) ---
        be_local = local / "BattlEye"
        if be_local.is_dir() and not is_reparse_or_symlink(be_local):
            try:
                for entry in be_local.iterdir():
                    if not entry.is_dir() or is_reparse_or_symlink(entry):
                        continue
                    tag = entry.name.lower()
                    mapped = BATTLEYE_TAG_TITLES.get(tag)
                    if is_tag_installed(tag, mapped):
                        continue
                    if str(entry).lower() in self.exclusions:
                        self.excluded_skipped_count += 1
                        continue
                    label = f"BattlEye — {mapped}" if mapped else f"BattlEye ({entry.name})"
                    dir_items.append((
                        label,
                        entry,
                        Confidence.MEDIUM,
                        False,
                        "Кэш/файлы античита BattlEye от игры, не найденной в Steam (проверьте игры вне Steam)",
                        False,
                        mapped,
                    ))
            except OSError:
                pass

        be_common = pf86 / "Common Files" / "BattlEye"
        if be_common.is_dir() and not is_reparse_or_symlink(be_common):
            try:
                for entry in be_common.iterdir():
                    if not entry.is_file() or is_reparse_or_symlink(entry):
                        continue
                    m = re.match(r"^BEService_(.+)\.exe$", entry.name, re.IGNORECASE)
                    if not m:
                        continue
                    tag = m.group(1).lower()
                    mapped = BATTLEYE_TAG_TITLES.get(tag)
                    if is_tag_installed(tag, mapped):
                        continue
                    try:
                        st = entry.stat()
                        size = st.st_size
                        mtime: Optional[float] = st.st_mtime
                    except OSError:
                        size = 0
                        mtime = None
                    label = f"BattlEye Service — {mapped}" if mapped else f"BattlEye Service ({entry.name})"
                    reason = "Служба античита BattlEye для игры, не установленной в Steam (проверьте игры вне Steam)"
                    if not self.elevated:
                        reason += " (для удаления нужны права администратора)"
                    add_finding(
                        Finding(
                            category=Category.ANTICHEAT_LEFTOVER,
                            title=label,
                            path=str(entry),
                            size_bytes=size,
                            confidence=Confidence.MEDIUM,
                            reason=reason,
                            selected_by_default=False,
                            requires_admin=True,
                            modified_ts=mtime,
                            is_dir=False,
                            is_steam_related=False,
                            game_name=mapped,
                        )
                    )
            except OSError:
                pass

        # --- 2. EasyAntiCheat (Classic & EOS) ---
        eac_in_use_by_steam = self._has_installed_steam_game_with_subdir(
            {"easyanticheat", "easyanticheat_eos"}
        )
        if not eac_in_use_by_steam:
            for label, target, req_adm, contents_only, rsn in (
                (
                    "EasyAntiCheat (Roaming кэш)",
                    roaming / "EasyAntiCheat",
                    False,
                    False,
                    "Кэш и логи EasyAntiCheat (проверьте, что игры вне Steam не используют EAC)",
                ),
                (
                    "EasyAntiCheat (Program Files)",
                    pf86 / "EasyAntiCheat",
                    True,
                    False,
                    "Установленный модуль EasyAntiCheat (среди игр Steam не найден — проверьте игры вне Steam)",
                ),
                (
                    "EasyAntiCheat EOS (Program Files)",
                    pf86 / "EasyAntiCheat_EOS",
                    True,
                    False,
                    "Модуль EasyAntiCheat EOS (среди игр Steam не найден — проверьте игры вне Steam)",
                ),
            ):
                if target.is_dir() and not is_reparse_or_symlink(target):
                    if str(target).lower() in self.exclusions:
                        self.excluded_skipped_count += 1
                        continue
                    dir_items.append((label, target, Confidence.MEDIUM, contents_only, rsn, req_adm, None))

            if pd:
                eac_pd = pd / "EasyAntiCheat"
                if eac_pd.is_dir() and not is_reparse_or_symlink(eac_pd):
                    dir_items.append((
                        "EasyAntiCheat (ProgramData)",
                        eac_pd,
                        Confidence.MEDIUM,
                        False,
                        "Данные EasyAntiCheat в ProgramData (проверьте игры вне Steam)",
                        True,
                        None,
                    ))

        # --- 3. EA AntiCheat (Javelin) ---
        if pd:
            ea_ac_dumps = pd / "eaanticheat" / "Crashdumps"
            if ea_ac_dumps.is_dir() and not is_reparse_or_symlink(ea_ac_dumps):
                dir_items.append((
                    "EA AntiCheat Crashdumps",
                    ea_ac_dumps,
                    Confidence.HIGH,
                    True,
                    "Дампы сбоев EA AntiCheat (безопасны к очистке)",
                    False,
                    None,
                ))

        ea_ac_in_use = self._has_installed_steam_game_with_subdir({"__installer", "eaanticheat"})
        ea_ac_pf = pf / "EA" / "AC"
        if not ea_ac_in_use and ea_ac_pf.is_dir() and not is_reparse_or_symlink(ea_ac_pf):
            if str(ea_ac_pf).lower() in self.exclusions:
                self.excluded_skipped_count += 1
            else:
                dir_items.append((
                    "EA AntiCheat (Program Files\\EA\\AC)",
                    ea_ac_pf,
                    Confidence.MEDIUM,
                    False,
                    "Модуль EA AntiCheat — удаляйте, только если не играете в игры EA (EA FC, Battlefield и др.)",
                    True,
                    None,
                ))

        if not dir_items or (cancel_event is not None and cancel_event.is_set()):
            return

        sizes = self._parallel_dir_sizes([d[1] for d in dir_items], cancel_event)
        for (title, path, conf, contents_only, reason, req_adm, gname), size in zip(dir_items, sizes):
            if size == 0:
                continue
            final_reason = reason
            if req_adm and not self.elevated:
                final_reason += " (для удаления нужны права администратора)"
            add_finding(
                Finding(
                    category=Category.ANTICHEAT_LEFTOVER,
                    title=title,
                    path=str(path),
                    size_bytes=size,
                    confidence=conf,
                    reason=final_reason,
                    selected_by_default=False,
                    requires_admin=req_adm,
                    contents_only=contents_only,
                    modified_ts=get_mtime(path),
                    is_dir=True,
                    is_steam_related=False,
                    game_name=gname,
                )
            )

    def _scan_registry_orphans(
        self,
        all_installed_ids: set[str],
        orphan_name_hints: set[str],
        add_finding: Callable[[Finding], None],
    ) -> None:
        assert winreg is not None
        hive_names = {
            winreg.HKEY_LOCAL_MACHINE: "HKLM",
            winreg.HKEY_CURRENT_USER: "HKCU",
        }
        for hive, reg_path in _uninstall_registry_paths():
            requires_admin = hive == winreg.HKEY_LOCAL_MACHINE
            try:
                with winreg.OpenKey(hive, reg_path) as u_key:
                    idx = 0
                    while True:
                        try:
                            sub_name = winreg.EnumKey(u_key, idx)
                            idx += 1
                        except OSError:
                            break
                        if not sub_name.startswith("Steam App "):
                            continue
                        app_id = sub_name.removeprefix("Steam App ").strip()
                        if not app_id.isdigit() or app_id in all_installed_ids or app_id in PROTECTED_APP_IDS:
                            continue
                        try:
                            with winreg.OpenKey(u_key, sub_name) as item_key:
                                sub_count, val_count, _ = winreg.QueryInfoKey(item_key)
                                display_name = ""
                                try:
                                    val, _ = winreg.QueryValueEx(item_key, "DisplayName")
                                    if isinstance(val, str) and val.strip():
                                        display_name = val.strip()
                                except OSError:
                                    pass

                                # Fallback to HKCU\Software\Valve\Steam\Apps and Steam logs!
                                if not display_name:
                                    display_name = self.app_names.get(app_id, "")

                                if display_name:
                                    orphan_name_hints.add(display_name)
                                    title = display_name
                                else:
                                    title = sub_name

                                is_empty_key = sub_count == 0 and val_count == 0
                                reason = (
                                    "Пустой остаточный ключ удаления Steam в реестре"
                                    if is_empty_key
                                    else "Запись удаления Steam в реестре от удалённой игры"
                                )
                                if requires_admin and not self.elevated:
                                    reason += " (для удаления нужны права администратора)"

                                full_reg_path = f"{hive_names.get(hive, 'REG')}\\{reg_path}\\{sub_name}"
                                add_finding(
                                    Finding(
                                        category=Category.REGISTRY_ORPHAN,
                                        title=title,
                                        path=full_reg_path,
                                        size_bytes=0,
                                        confidence=Confidence.HIGH,
                                        reason=reason,
                                        app_id=app_id,
                                        is_registry=True,
                                        selected_by_default=(not requires_admin) or self.elevated,
                                        requires_admin=requires_admin,
                                        is_dir=False,
                                        game_name=display_name or title,
                                    )
                                )
                        except OSError:
                            continue
            except OSError:
                continue

    def _scan_profile_matches(
        self,
        queries: Iterable[str],
        installed_names_norm: set[str],
        from_user_query: bool,
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        norm_queries_map: dict[str, str] = {}
        min_len = 3 if from_user_query else 4
        for q in queries:
            nq = normalize_name(q)
            if len(nq) < min_len or nq in installed_names_norm:
                continue
            if not from_user_query and nq in GENERIC_GAME_NAMES_NORM:
                continue
            norm_queries_map.setdefault(nq, q)

        if not norm_queries_map:
            return

        norm_queries = [(raw, nq) for nq, raw in norm_queries_map.items()]

        roots: list[tuple[Path, Category]] = [
            (root, Category.PROFILE_LEFTOVER) for root in self.profile_roots
        ]
        if self.programdata_root and self.programdata_root.is_dir():
            roots.append((self.programdata_root, Category.PROGRAMDATA_LEFTOVER))

        root_resolved_set: set[str] = set()
        for r, _ in roots:
            try:
                root_resolved_set.add(str(r.resolve()).lower())
            except OSError:
                root_resolved_set.add(str(r).lower())

        def match_folder_name(norm_entry: str) -> Optional[str]:
            if len(norm_entry) < 3 or norm_entry in installed_names_norm:
                return None
            if from_user_query:
                for raw_q, nq in norm_queries:
                    if nq in norm_entry or (len(norm_entry) >= 5 and norm_entry in nq):
                        return raw_q
                return None
            return norm_queries_map.get(norm_entry)

        matched_entries: list[tuple[Path, Category, str, Optional[float]]] = []
        matched_seen: set[str] = set()

        def queue_match(entry_path: str, category: Category, matched_query: str, mtime: Optional[float]) -> None:
            key = entry_path.lower()
            if key in matched_seen:
                return
            if key in self.exclusions:
                matched_seen.add(key)
                self.excluded_skipped_count += 1
                return
            matched_seen.add(key)
            matched_entries.append((Path(entry_path), category, matched_query, mtime))

        is_win = os.name == "nt"
        for root, category in roots:
            if cancel_event is not None and cancel_event.is_set():
                return
            if not root.is_dir():
                continue
            try:
                with os.scandir(root) as it:
                    entries = list(it)
            except OSError:
                continue

            for entry in entries:
                if cancel_event is not None and cancel_event.is_set():
                    return
                try:
                    if is_win:
                        st = entry.stat(follow_symlinks=False)
                        attrs = st.st_file_attributes
                        if (attrs & 0x400) or not (attrs & 0x10):
                            continue
                        entry_mtime: Optional[float] = st.st_mtime
                    else:
                        if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                            continue
                        entry_mtime = entry.stat(follow_symlinks=False).st_mtime
                except OSError:
                    continue

                lower_name = entry.name.lower()
                if lower_name in PROTECTED_PROFILE_NAMES or lower_name.startswith("."):
                    continue

                if entry.path.lower() in root_resolved_set:
                    continue

                norm_entry = normalize_name(entry.name)
                matched = match_folder_name(norm_entry)
                if matched is not None:
                    queue_match(entry.path, category, matched, entry_mtime)
                    continue

                # Level-2 scan for Publisher/Game folders (e.g. CD Projekt Red\Cyberpunk 2077, Paradox Interactive\Victoria 3)
                try:
                    with os.scandir(entry.path) as sub_it:
                        for sub in sub_it:
                            try:
                                if is_win:
                                    sst = sub.stat(follow_symlinks=False)
                                    sattrs = sst.st_file_attributes
                                    if (sattrs & 0x400) or not (sattrs & 0x10):
                                        continue
                                    sub_mtime: Optional[float] = sst.st_mtime
                                else:
                                    if sub.is_symlink() or not sub.is_dir(follow_symlinks=False):
                                        continue
                                    sub_mtime = sub.stat(follow_symlinks=False).st_mtime
                            except OSError:
                                continue
                            sub_lower = sub.name.lower()
                            if sub_lower in PROTECTED_PROFILE_NAMES or sub_lower.startswith("."):
                                continue
                            sub_norm = normalize_name(sub.name)
                            sub_matched = match_folder_name(sub_norm)
                            if sub_matched is not None:
                                queue_match(sub.path, category, sub_matched, sub_mtime)
                except OSError:
                    continue

        if not matched_entries or (cancel_event is not None and cancel_event.is_set()):
            return

        sizes = self._parallel_dir_sizes([m[0] for m in matched_entries], cancel_event)
        for (entry_path, category, matched_query, mtime), size in zip(matched_entries, sizes):
            add_finding(
                Finding(
                    category=category,
                    title=entry_path.name,
                    path=str(entry_path),
                    size_bytes=size,
                    confidence=Confidence.MEDIUM,
                    reason=(
                        f"Найдено по запросу «{matched_query}» (проверьте сохранения перед удалением!)"
                        if from_user_query
                        else f"Совпадение с удалённой игрой «{matched_query}» (проверьте сохранения!)"
                    ),
                    selected_by_default=False,
                    modified_ts=mtime,
                    is_dir=True,
                    game_name=matched_query,
                )
            )

    def _scan_explicit_game_query(
        self,
        query: str,
        installed_names_norm: set[str],
        add_finding: Callable[[Finding], None],
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        self._scan_profile_matches(
            queries=[query],
            installed_names_norm=installed_names_norm,
            from_user_query=True,
            add_finding=add_finding,
            cancel_event=cancel_event,
        )

        norm_q = normalize_name(query)
        if not norm_q:
            return

        for lib in self.libraries:
            common_dir = lib.steamapps_path / "common"
            if not common_dir.is_dir():
                continue
            try:
                for entry in common_dir.iterdir():
                    if not entry.is_dir() or is_reparse_or_symlink(entry):
                        continue
                    if entry.name.lower() in PROTECTED_COMMON_DIRS:
                        continue
                    norm_entry = normalize_name(entry.name)
                    if norm_q in norm_entry and norm_entry not in installed_names_norm:
                        add_finding(
                            Finding(
                                category=Category.COMMON_ORPHAN,
                                title=entry.name,
                                path=str(entry),
                                size_bytes=dir_size_bytes(entry, cancel_event),
                                confidence=Confidence.HIGH,
                                reason=f"Найдено по запросу «{query}»",
                                selected_by_default=True,
                                modified_ts=get_mtime(entry),
                                is_dir=True,
                            )
                        )
            except OSError:
                continue
