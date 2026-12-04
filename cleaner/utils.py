"""Shared formatting, path safety, OS integration, and filesystem traversal utilities."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import re
import shutil
import sys
import threading
from typing import Optional

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows fallback
    winreg = None  # type: ignore[assignment]


_SIZE_RE = re.compile(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(Б|КБ|МБ|ГБ|ТБ|B|KB|MB|GB|TB)\s*$", re.IGNORECASE)
_UNIT_MULT = {
    "Б": 1,
    "B": 1,
    "КБ": 1024,
    "KB": 1024,
    "МБ": 1024**2,
    "MB": 1024**2,
    "ГБ": 1024**3,
    "GB": 1024**3,
    "ТБ": 1024**4,
    "TB": 1024**4,
}


def format_bytes(num_bytes: int) -> str:
    """Format byte count into a human-readable string."""
    if num_bytes < 0:
        num_bytes = 0
    units = ["Б", "КБ", "МБ", "ГБ", "ТБ"]
    value = float(num_bytes)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "Б":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{num_bytes} Б"


def parse_formatted_bytes(text: str) -> int:
    """Parse a string produced by format_bytes() back into approximate bytes."""
    match = _SIZE_RE.match(text)
    if not match:
        return 0
    num = float(match.group(1).replace(",", "."))
    unit = match.group(2).upper()
    return int(round(num * _UNIT_MULT.get(unit, 1)))


_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
_IS_WIN = os.name == "nt"


def is_reparse_or_symlink(path_or_entry: Path | os.DirEntry[str]) -> bool:
    """Return True if path or DirEntry is a symlink or Windows NTFS junction.

    On Windows, uses cached WIN32_FIND_DATA file attributes for os.DirEntry
    to avoid extra kernel syscalls per file.
    """
    if _IS_WIN and isinstance(path_or_entry, os.DirEntry):
        try:
            st = path_or_entry.stat(follow_symlinks=False)
            return bool(getattr(st, "st_file_attributes", 0) & _FILE_ATTRIBUTE_REPARSE_POINT)
        except OSError:
            return True
    try:
        if path_or_entry.is_symlink():
            return True
    except OSError:
        return True
    is_junc = getattr(path_or_entry, "is_junction", None)
    if callable(is_junc):
        try:
            if is_junc():
                return True
        except OSError:
            return True
    return False


def get_mtime(path: Path) -> Optional[float]:
    """Safely return modification timestamp without following symlinks."""
    try:
        return path.lstat().st_mtime
    except OSError:
        return None


def get_disk_usage(path: Path) -> tuple[int, int]:
    """Return (total_bytes, free_bytes) for the volume hosting path."""
    try:
        usage = shutil.disk_usage(str(path))
        return int(usage.total), int(usage.free)
    except OSError:
        return 0, 0


def dir_size_bytes(path: Path, cancel_event: Optional[threading.Event] = None) -> int:
    """Compute total size in bytes of a file or directory without following symlinks/junctions."""
    try:
        st_root = os.lstat(path)
    except OSError:
        return 0

    if _IS_WIN and (getattr(st_root, "st_file_attributes", 0) & _FILE_ATTRIBUTE_REPARSE_POINT):
        return 0
    if not _IS_WIN and path.is_symlink():
        return 0

    mode = st_root.st_mode
    # stat.S_IFREG = 0o100000, stat.S_IFDIR = 0o040000
    if (mode & 0o170000) == 0o100000:
        return st_root.st_size
    if (mode & 0o170000) != 0o040000:
        return 0

    total = 0
    stack = [str(path)]
    scandir = os.scandir
    reparse_flag = _FILE_ATTRIBUTE_REPARSE_POINT
    is_win = _IS_WIN
    check_cancel = cancel_event.is_set if cancel_event is not None else None
    steps = 0

    while stack:
        if check_cancel is not None:
            steps += 1
            if (steps & 15) == 0 and check_cancel():
                return total
        current = stack.pop()
        try:
            with scandir(current) as it:
                for entry in it:
                    try:
                        if is_win:
                            st = entry.stat(follow_symlinks=False)
                            attrs = st.st_file_attributes
                            if attrs & reparse_flag:
                                continue
                            # FILE_ATTRIBUTE_DIRECTORY = 0x10
                            if attrs & 0x10:
                                stack.append(entry.path)
                            else:
                                total += st.st_size
                        else:
                            if entry.is_symlink():
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False):
                                total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def normalize_name(name: str) -> str:
    """Normalize a game or folder name for fuzzy comparison."""
    cleaned = re.sub(r"[™®©]", "", name)
    cleaned = re.sub(r"[^a-zа-яё0-9]+", "", cleaned.lower())
    return cleaned


def is_numeric_id(name: str) -> bool:
    """Return True if folder name is a Steam numeric AppID."""
    return name.isdigit() and len(name) >= 2


def get_resource_path(relative_path: str) -> Path:
    """Resolve bundled asset paths for both source runs and PyInstaller onefile EXE."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative_path
    return Path(__file__).resolve().parent.parent / relative_path


def get_app_data_dir() -> Path:
    """Return per-user Orph Clean data folder for settings, logs, and registry backups."""
    if os.name == "nt":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / "OrphClean"
    return Path.home() / ".orphclean"


def get_default_log_path() -> Path:
    """Return the primary cleanup history log file path."""
    return get_app_data_dir() / "cleanup_history.log"


def get_legacy_log_path() -> Path:
    """Return legacy cleanup_history.log next to the executable or repository root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "cleanup_history.log"
    return Path(__file__).resolve().parent.parent / "cleanup_history.log"


def get_registry_backup_dir() -> Path:
    """Return folder where automatic .reg backups are stored before registry cleanup."""
    return get_app_data_dir() / "registry_backups"


def is_admin() -> bool:
    """Return True if current process runs with Windows administrator privileges."""
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    """Trigger UAC prompt to restart the application with elevated privileges."""
    if os.name != "nt":
        return False
    try:
        if getattr(sys, "frozen", False):
            executable = sys.executable
            params = " ".join(f'"{a}"' for a in sys.argv[1:])
        else:
            executable = sys.executable
            script = str(Path(__file__).resolve().parent.parent / "main.py")
            params = " ".join([f'"{script}"'] + [f'"{a}"' for a in sys.argv[1:]])
        rc = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            executable,
            params,
            os.getcwd(),
            1,
        )
        return int(rc) > 32
    except Exception:
        return False


def get_windows_prefers_dark() -> bool:
    """Return True if Windows App theme is set to Dark Mode."""
    if winreg is None:
        return True
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return int(val) == 0
    except OSError:
        return True


def is_process_running(exe_name: str) -> bool:
    """Fast native Win32 check whether a process with given executable name is running."""
    if os.name != "nt":
        return False
    target = exe_name.lower()
    TH32CS_SNAPPROCESS = 0x00000002
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == INVALID_HANDLE_VALUE or not snapshot:
        return False
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if not kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            return False
        while True:
            if entry.szExeFile.lower() == target:
                return True
            if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                return False
    except Exception:
        return False
    finally:
        kernel32.CloseHandle(snapshot)


def is_steam_running() -> bool:
    """Return True if Steam client (steam.exe) is currently running."""
    return is_process_running("steam.exe")
