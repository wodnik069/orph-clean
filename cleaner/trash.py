"""Safe deletion utilities using Windows IFileOperation (COM) for Recycle Bin,
long paths (>260 chars), contents-only cache cleanup, registry backup, and dry-run.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field
from datetime import datetime
import os
from pathlib import Path
import shutil
import stat
import threading
from typing import Any, Callable, Iterable, Optional
import uuid

from .models import Finding
from .utils import dir_size_bytes, format_bytes, is_reparse_or_symlink

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows fallback
    winreg = None  # type: ignore[assignment]


# COM initialization flags
COINIT_APARTMENTTHREADED = 0x2
COINIT_DISABLE_OLE1DDE = 0x4
CLSCTX_INPROC_SERVER = 0x1
CLSCTX_LOCAL_SERVER = 0x4
CLSCTX_ALL = 0x17
RPC_E_CHANGED_MODE = 0x80010106

# IFileOperation flags (ShObjIdl_core.h)
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040
FOF_NOCONFIRMMKDIR = 0x0200
FOF_NOERRORUI = 0x0400
FOFX_RECYCLEONDELETE = 0x00080000
FOFX_EARLYFAILURE = 0x00100000
FOFX_ADDUNDORECORD = 0x20000000

RECYCLE_OPERATION_FLAGS = (
    FOF_ALLOWUNDO
    | FOF_NOCONFIRMATION
    | FOF_NOCONFIRMMKDIR
    | FOF_SILENT
    | FOF_NOERRORUI
    | FOFX_RECYCLEONDELETE
    | FOFX_EARLYFAILURE
    | FOFX_ADDUNDORECORD
)

# TRANSFER_SOURCE_FLAGS (ShObjIdl_core.h) passed to IFileOperationProgressSink::PreDeleteItem
TSF_DELETE_RECYCLE_IF_POSSIBLE = 0x0080
COPYENGINE_E_RECYCLE_FORCE_NUKE = 0x80270037
E_NOINTERFACE = 0x80004002

# Standard IFileOperation / Shell vtable slot indices (ShObjIdl_core.h)
_VTBL_RELEASE = 2
_VTBL_SET_OPERATION_FLAGS = 5
_VTBL_DELETE_ITEM = 18
_VTBL_PERFORM_OPERATIONS = 21
_VTBL_GET_ANY_OPERATIONS_ABORTED = 22

# Common COM / Win32 / COPYENGINE_E_* HRESULT codes mapped to clear Russian messages.
_HRESULT_ERRORS: dict[int, str] = {
    0x80070002: "Файл или папка не найдены",
    0x80070003: "Указанный путь не найден",
    0x80070005: "Отказано в доступе (возможно, требуются права администратора)",
    0x80070020: "Файл занят другим процессом (попробуйте закрыть Steam или игру)",
    0x80070021: "Файл заблокирован другим процессом",
    0x80070057: "Некорректный путь или параметр операции",
    0x800700B7: "Конфликт имени файла",
    0x800700CE: "Слишком длинный путь или имя файла",
    0x800704C7: "Операция отменена",
    0x80270000: "Операция отменена пользователем или системой",
    0x80270001: "Операция прервана Windows",
    0x80270002: "Требуются права администратора",
    0x80270006: "Невозможно переместить в Корзину: объект является системным или защищённым",
    0x80270016: "Файл занят другим процессом",
    0x80270017: "Файл занят другим процессом",
    0x80270023: "Отказано в доступе к файлу или папке",
    0x80270028: "Путь слишком глубокий для Корзины Windows",
    0x80270031: "Объект слишком велик для Корзины Windows",
    0x80270033: "Корзина Windows недоступна на этом диске",
    0x80270037: "Windows не может поместить объект в Корзину (путь длиннее 259 символов, превышен лимит или Корзина отключена) — используйте режим «Навсегда»",
}


class _GUID(ctypes.Structure):
    """128-bit Windows COM GUID / CLSID / IID structure."""

    _fields_ = [("data", ctypes.c_ubyte * 16)]

    @classmethod
    def from_str(cls, guid_text: str) -> "_GUID":
        raw = uuid.UUID(guid_text).bytes_le
        return cls((ctypes.c_ubyte * 16).from_buffer_copy(raw))


_CLSID_FILE_OPERATION = _GUID.from_str("{3AD05575-8857-4850-9277-11B85BDB8E09}")
_IID_IFILE_OPERATION = _GUID.from_str("{947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8}")
_IID_ISHELL_ITEM = _GUID.from_str("{43826D1E-E718-42EE-BC55-A1E261C37BFE}")
_IID_IUNKNOWN_BYTES = uuid.UUID("{00000000-0000-0000-C000-000000000046}").bytes_le
_IID_IFILE_OP_SINK_BYTES = uuid.UUID("{04B0F1A7-9490-44BC-96E1-4296A31252E2}").bytes_le


def _build_strict_recycle_sink() -> tuple[ctypes.c_void_p, list[Any]]:
    """Build an in-memory COM IFileOperationProgressSink that prevents silent permanent deletion.

    Windows' IFileOperation clears TSF_DELETE_RECYCLE_IF_POSSIBLE (0x0080) when an item
    cannot enter $Recycle.Bin (e.g. exceeds Recycle Bin quota, path > 259 chars, or Recycle
    Bin disabled). Returning COPYENGINE_E_RECYCLE_FORCE_NUKE aborts safely without data loss.
    Returns (sink_instance_ptr, keepalive_refs).
    """
    hr_nuke = ctypes.c_long(COPYENGINE_E_RECYCLE_FORCE_NUKE).value
    hr_noiface = ctypes.c_long(E_NOINTERFACE).value

    t_qi = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
    t_ar = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
    t_void = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)
    t_hr = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_long)
    t_pre_ren = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR)
    t_post_ren = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_long, ctypes.c_void_p)
    t_pre_mv = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, wintypes.LPCWSTR)
    t_post_mv = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_long, ctypes.c_void_p)
    t_pre_del = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
    t_post_del = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p)
    t_pre_new = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR)
    t_post_new = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_long, ctypes.c_void_p)
    t_prog = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.UINT, wintypes.UINT)

    def _qi(this: Any, riid: Any, ppv: Any) -> int:
        if not ppv:
            return ctypes.c_long(0x80004003).value  # E_POINTER
        if riid:
            raw = ctypes.string_at(riid, 16)
            if raw in (_IID_IUNKNOWN_BYTES, _IID_IFILE_OP_SINK_BYTES):
                ppv[0] = this
                return 0
        ppv[0] = None
        return hr_noiface

    def _addref_release(_this: Any) -> int:
        return 1

    def _s_ok(*_args: Any) -> int:
        return 0

    def _pre_delete(_this: Any, dw_flags: int, _psi_item: Any) -> int:
        if not (dw_flags & TSF_DELETE_RECYCLE_IF_POSSIBLE):
            return hr_nuke
        return 0

    cb_qi = t_qi(_qi)
    cb_ar = t_ar(_addref_release)
    cb_void = t_void(_s_ok)
    cb_hr = t_hr(_s_ok)
    cb_pre_ren = t_pre_ren(_s_ok)
    cb_post_ren = t_post_ren(_s_ok)
    cb_pre_mv = t_pre_mv(_s_ok)
    cb_post_mv = t_post_mv(_s_ok)
    cb_pre_del = t_pre_del(_pre_delete)
    cb_post_del = t_post_del(_s_ok)
    cb_pre_new = t_pre_new(_s_ok)
    cb_post_new = t_post_new(_s_ok)
    cb_prog = t_prog(_s_ok)

    # 19-slot IFileOperationProgressSink vtable (ShObjIdl_core.h)
    vtbl = (ctypes.c_void_p * 19)(
        ctypes.cast(cb_qi, ctypes.c_void_p),
        ctypes.cast(cb_ar, ctypes.c_void_p),
        ctypes.cast(cb_ar, ctypes.c_void_p),
        ctypes.cast(cb_void, ctypes.c_void_p),      # StartOperations
        ctypes.cast(cb_hr, ctypes.c_void_p),        # FinishOperations
        ctypes.cast(cb_pre_ren, ctypes.c_void_p),   # PreRenameItem
        ctypes.cast(cb_post_ren, ctypes.c_void_p),  # PostRenameItem
        ctypes.cast(cb_pre_mv, ctypes.c_void_p),    # PreMoveItem
        ctypes.cast(cb_post_mv, ctypes.c_void_p),   # PostMoveItem
        ctypes.cast(cb_pre_mv, ctypes.c_void_p),    # PreCopyItem
        ctypes.cast(cb_post_mv, ctypes.c_void_p),   # PostCopyItem
        ctypes.cast(cb_pre_del, ctypes.c_void_p),   # PreDeleteItem
        ctypes.cast(cb_post_del, ctypes.c_void_p),  # PostDeleteItem
        ctypes.cast(cb_pre_new, ctypes.c_void_p),   # PreNewItem
        ctypes.cast(cb_post_new, ctypes.c_void_p),  # PostNewItem
        ctypes.cast(cb_prog, ctypes.c_void_p),      # UpdateProgress
        ctypes.cast(cb_void, ctypes.c_void_p),      # ResetTimer
        ctypes.cast(cb_void, ctypes.c_void_p),      # PauseTimer
        ctypes.cast(cb_void, ctypes.c_void_p),      # ResumeTimer
    )
    obj = ctypes.c_void_p(ctypes.addressof(vtbl))
    keepalive = [
        cb_qi, cb_ar, cb_void, cb_hr, cb_pre_ren, cb_post_ren,
        cb_pre_mv, cb_post_mv, cb_pre_del, cb_post_del,
        cb_pre_new, cb_post_new, cb_prog, vtbl, obj,
    ]
    return ctypes.cast(ctypes.byref(obj), ctypes.c_void_p), keepalive


@dataclass
class CleanupResult:
    """Summary of executed cleanup operations."""

    deleted_items: list[Finding] = field(default_factory=list)
    partial_items: list[tuple[Finding, int, int]] = field(default_factory=list)  # (finding, freed, skipped_count)
    errors: list[tuple[Finding, str]] = field(default_factory=list)
    freed_bytes: int = 0
    dry_run: bool = False
    cancelled: bool = False
    registry_backup_path: Optional[str] = None


def _strip_extended_prefix(path_str: str) -> str:
    """Convert Windows extended-length path prefix back to a standard normalized path."""
    if path_str.startswith("\\\\?\\UNC\\"):
        return "\\\\" + path_str[8:]
    if path_str.startswith("\\\\?\\"):
        return path_str[4:]
    return path_str


def _normalize_win_path(path: Path) -> str:
    """Return an absolute Windows path without \\\\?\\ prefix, safe for >260 char paths."""
    raw = _strip_extended_prefix(str(path))
    try:
        resolved = str(path.resolve(strict=False))
        return _strip_extended_prefix(os.path.normpath(resolved))
    except OSError:
        return _strip_extended_prefix(os.path.normpath(os.path.abspath(raw)))


def _extended_path(path: Path) -> str:
    """Return Windows extended-length path (\\\\?\\...) when needed for paths >= 240 chars."""
    text = _normalize_win_path(path)
    if os.name == "nt" and len(text) >= 240:
        if text.startswith("\\\\"):
            return "\\\\?\\UNC\\" + text[2:]
        return "\\\\?\\" + text
    return text


def _path_exists_raw(path: Path) -> bool:
    """Check whether path exists (without following symlinks), supporting >260 char paths."""
    probe = _extended_path(path) if os.name == "nt" else str(path)
    try:
        os.lstat(probe)
        return True
    except OSError:
        return False


def format_hresult(hr: int) -> str:
    """Translate a signed or unsigned Windows HRESULT into a human-readable Russian error."""
    code = hr & 0xFFFFFFFF
    known = _HRESULT_ERRORS.get(code)
    if known:
        return f"{known} (HRESULT 0x{code:08X})"
    # FACILITY_WIN32 = 0x8007xxxx
    if (code & 0xFFFF0000) == 0x80070000 and os.name == "nt":
        win_err = code & 0xFFFF
        try:
            sys_msg = ctypes.FormatError(win_err).strip()
            if sys_msg:
                return f"{sys_msg} (HRESULT 0x{code:08X})"
        except Exception:
            pass
    return f"IFileOperation завершилась с ошибкой HRESULT 0x{code:08X}"


def _com_vtable(ptr: ctypes.c_void_p) -> Any:
    return ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents


def _com_release(ptr: ctypes.c_void_p) -> None:
    if ptr and ptr.value:
        vtbl = _com_vtable(ptr)
        fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[_VTBL_RELEASE])
        fn(ptr)
        ptr.value = None


def _get_short_path_win32(extended_path: str) -> Optional[str]:
    """Fallback helper for systems with LongPathsEnabled=0: obtain 8.3 short path if available."""
    try:
        k32 = ctypes.windll.kernel32
        k32.GetShortPathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
        k32.GetShortPathNameW.restype = wintypes.DWORD
        needed = k32.GetShortPathNameW(extended_path, None, 0)
        if needed == 0:
            return None
        buf = ctypes.create_unicode_buffer(needed)
        written = k32.GetShortPathNameW(extended_path, buf, needed)
        if 0 < written < needed:
            return _strip_extended_prefix(buf.value)
    except Exception:
        pass
    return None


def _create_shell_item(plain_path: str) -> tuple[ctypes.c_void_p, int]:
    """Create an IShellItem for a filesystem path (including >260 char Unicode paths)."""
    shell32 = ctypes.windll.shell32
    shell32.SHCreateItemFromParsingName.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    shell32.SHCreateItemFromParsingName.restype = ctypes.c_long

    item = ctypes.c_void_p()
    # SHCreateItemFromParsingName natively supports >260 char paths when given plain paths
    # (without the \\?\ prefix, which causes E_INVALIDARG 0x80070057).
    hr = int(
        shell32.SHCreateItemFromParsingName(
            plain_path, None, ctypes.byref(_IID_ISHELL_ITEM), ctypes.byref(item)
        )
    )
    if hr < 0 and (hr & 0xFFFFFFFF) in (0x800700CE, 0x80070003) and len(plain_path) >= 248:
        ext = (
            "\\\\?\\UNC\\" + plain_path[2:]
            if plain_path.startswith("\\\\")
            else "\\\\?\\" + plain_path
        )
        short = _get_short_path_win32(ext)
        if short and short != plain_path:
            item = ctypes.c_void_p()
            hr = int(
                shell32.SHCreateItemFromParsingName(
                    short, None, ctypes.byref(_IID_ISHELL_ITEM), ctypes.byref(item)
                )
            )
    return item, hr


def _recycle_via_ifileoperation_on_current_thread(
    plain_path: str,
    allow_permanent_fallback: bool = False,
) -> tuple[bool, str]:
    """Execute IFileOperation::DeleteItem + PerformOperations on an STA-initialized thread."""
    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None
    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoCreateInstance.restype = ctypes.c_long

    hr_init = int(
        ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE)
    )
    if (hr_init & 0xFFFFFFFF) == RPC_E_CHANGED_MODE:
        # Caller thread is already MTA (e.g. CLR worker thread) — run cleanly on a dedicated STA thread.
        box: list[tuple[bool, str]] = []

        def _sta_runner() -> None:
            box.append(
                _recycle_via_ifileoperation_on_current_thread(
                    plain_path, allow_permanent_fallback=allow_permanent_fallback
                )
            )

        t = threading.Thread(target=_sta_runner, daemon=True)
        t.start()
        t.join()
        return box[0] if box else (False, "Не удалось выполнить IFileOperation в STA-потоке")

    if hr_init < 0:
        return False, f"Ошибка инициализации COM: {format_hresult(hr_init)}"

    file_op = ctypes.c_void_p()
    shell_item = ctypes.c_void_p()
    sink_keepalive: list[Any] = []
    try:
        hr = int(
            ole32.CoCreateInstance(
                ctypes.byref(_CLSID_FILE_OPERATION),
                None,
                CLSCTX_ALL,
                ctypes.byref(_IID_IFILE_OPERATION),
                ctypes.byref(file_op),
            )
        )
        if hr < 0 or not file_op.value:
            return False, format_hresult(hr)

        vtbl = _com_vtable(file_op)
        set_flags = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.DWORD)(
            vtbl[_VTBL_SET_OPERATION_FLAGS]
        )
        delete_item = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
        )(vtbl[_VTBL_DELETE_ITEM])
        perform_ops = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(
            vtbl[_VTBL_PERFORM_OPERATIONS]
        )
        get_aborted = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL)
        )(vtbl[_VTBL_GET_ANY_OPERATIONS_ABORTED])

        hr = int(set_flags(file_op, RECYCLE_OPERATION_FLAGS))
        if hr < 0:
            return False, format_hresult(hr)

        shell_item, hr = _create_shell_item(plain_path)
        if hr < 0 or not shell_item.value:
            if (hr & 0xFFFFFFFF) in (0x80070002, 0x80070003):
                return True, ""
            return False, format_hresult(hr)

        sink_ptr: Optional[ctypes.c_void_p] = None
        if not allow_permanent_fallback:
            sink_ptr, sink_keepalive = _build_strict_recycle_sink()

        hr = int(delete_item(file_op, shell_item, sink_ptr))
        if hr < 0:
            return False, format_hresult(hr)

        hr = int(perform_ops(file_op))
        if hr < 0:
            return False, format_hresult(hr)

        aborted = wintypes.BOOL(False)
        hr_ab = int(get_aborted(file_op, ctypes.byref(aborted)))
        if hr_ab >= 0 and aborted.value:
            return (
                False,
                "Операция перемещения в Корзину была прервана Windows (возможно, файл занят или слишком велик)",
            )
        return True, ""
    finally:
        _com_release(shell_item)
        _com_release(file_op)
        sink_keepalive.clear()
        ole32.CoUninitialize()


def is_safe_target_path(path: Path) -> bool:
    """Validate that a filesystem path is not a critical system, user root, or Steam structure dir."""
    try:
        resolved = Path(_normalize_win_path(path))
    except OSError:
        return False

    if resolved == resolved.parent:
        return False

    parts = [p.lower() for p in resolved.parts]
    if len(parts) < 3:
        # Never allow deleting top-level directories directly under a drive root (e.g. C:\Windows, C:\Users).
        return False

    # Never allow deleting anything directly inside C:\Windows
    windir = os.environ.get("WINDIR") or os.environ.get("SYSTEMROOT")
    if windir:
        try:
            win_resolved = Path(_normalize_win_path(Path(windir)))
            if resolved == win_resolved or win_resolved in resolved.parents:
                return False
        except OSError:
            pass

    protected_exact: set[Path] = set()
    for env_key in (
        "WINDIR",
        "SYSTEMROOT",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMDATA",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "PUBLIC",
    ):
        val = os.environ.get(env_key)
        if val:
            try:
                p_val = Path(_normalize_win_path(Path(val)))
                protected_exact.add(p_val)
                if env_key in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
                    protected_exact.add(p_val / "Common Files")
            except OSError:
                pass

    user_home = Path(_normalize_win_path(Path.home()))
    protected_exact.update(
        {
            user_home,
            user_home / "Desktop",
            user_home / "Downloads",
            user_home / "Documents",
            user_home / "Documents" / "My Games",
            user_home / "Saved Games",
            user_home / "Pictures",
            user_home / "Videos",
            user_home / "Music",
            user_home / "AppData",
            user_home / "AppData" / "Local",
            user_home / "AppData" / "LocalLow",
            user_home / "AppData" / "Roaming",
            user_home / "AppData" / "Local" / "CrashDumps",
            user_home / "AppData" / "Local" / "Temp",
        }
    )

    if resolved in protected_exact:
        return False

    lower_name = resolved.name.lower()
    parent_name = resolved.parent.name.lower()
    if lower_name in {"steam", "steamapps", "userdata", "appcache"}:
        return False
    if parent_name == "steamapps" and lower_name in {
        "common",
        "shadercache",
        "workshop",
        "downloading",
        "temp",
        "compatdata",
    }:
        return False
    if lower_name in {"common", "shadercache", "workshop"} and parent_name != "common":
        return False

    return True


def move_to_recycle_bin(
    path: Path,
    *,
    allow_permanent_fallback: bool = False,
) -> tuple[bool, str]:
    """Move a file or directory to the Windows Recycle Bin using IFileOperation (COM).

    Supports Unicode paths longer than 260 characters (MAX_PATH) natively, records an
    Explorer Undo entry (FOFX_ADDUNDORECORD), and by default refuses silent permanent
    deletion via IFileOperationProgressSink when Windows $Recycle.Bin rejects an item
    (e.g. path > 259 chars, exceeds quota, or Recycle Bin disabled).
    """
    if os.name != "nt":
        return False, "Корзина Windows доступна только в Windows"

    if not _path_exists_raw(path):
        return True, ""

    try:
        plain_target = _normalize_win_path(path)
    except OSError as exc:
        return False, str(exc)

    ok, err = _recycle_via_ifileoperation_on_current_thread(
        plain_target, allow_permanent_fallback=allow_permanent_fallback
    )
    if not ok:
        return False, err

    if _path_exists_raw(path):
        return False, "Файл или папка не были перемещены в Корзину"
    return True, ""


def _remove_readonly_and_retry(func: Callable[[str], None], path_str: str, _exc: BaseException) -> None:
    os.chmod(path_str, stat.S_IWRITE)
    func(path_str)


def delete_permanently(path: Path) -> tuple[bool, str]:
    """Permanently remove a file or directory without moving it to Recycle Bin."""
    try:
        if not _path_exists_raw(path):
            return True, ""
        ext = _extended_path(path) if not is_reparse_or_symlink(path) else str(path)
        st = os.lstat(ext)
        is_reparse = bool(getattr(st, "st_file_attributes", 0) & 0x400) if os.name == "nt" else stat.S_ISLNK(st.st_mode)
        is_dir_flag = stat.S_ISDIR(st.st_mode)

        if is_reparse or not is_dir_flag:
            try:
                if is_dir_flag and is_reparse:
                    os.rmdir(ext)
                else:
                    os.unlink(ext)
            except PermissionError:
                os.chmod(ext, stat.S_IWRITE)
                os.unlink(ext)
        else:
            shutil.rmtree(ext, onexc=_remove_readonly_and_retry)
        return True, ""
    except PermissionError:
        return False, "Отказано в доступе или файл занят другим процессом"
    except OSError as exc:
        return False, str(exc)


def clear_directory_contents(
    folder: Path,
    permanent: bool = False,
    cancel_event: Optional[threading.Event] = None,
) -> tuple[bool, int, int, str]:
    """Delete files/subfolders inside a cache directory, gracefully skipping locked files.

    Returns (success, freed_bytes, skipped_count, error_message).
    """
    if not folder.is_dir() or is_reparse_or_symlink(folder):
        return True, 0, 0, ""

    freed = 0
    skipped = 0
    last_err = ""
    removed_any = False

    try:
        entries = list(folder.iterdir())
    except OSError as exc:
        return False, 0, 0, str(exc)

    for entry in entries:
        if cancel_event is not None and cancel_event.is_set():
            break
        if is_reparse_or_symlink(entry):
            continue
        if not is_safe_target_path(entry):
            continue

        entry_size = dir_size_bytes(entry)
        if permanent:
            ok, err = delete_permanently(entry)
        else:
            ok, err = move_to_recycle_bin(entry)

        if ok:
            freed += entry_size
            removed_any = True
        elif entry.is_dir():
            sub_ok, sub_freed, sub_skipped, sub_err = clear_directory_contents(
                entry, permanent=permanent, cancel_event=cancel_event
            )
            freed += sub_freed
            skipped += sub_skipped
            if sub_freed > 0:
                removed_any = True
            if sub_err:
                last_err = sub_err
            elif not sub_ok:
                skipped += 1
            try:
                if entry.exists() and not any(entry.iterdir()):
                    entry.rmdir()
            except OSError:
                pass
        else:
            skipped += 1
            last_err = err

    if removed_any or skipped == 0:
        return True, freed, skipped, ""
    return False, freed, skipped, last_err or "Все файлы в кэше сейчас заняты системой или Steam"


def _parse_steam_reg_path(full_reg_path: str) -> tuple[Optional[int], str, str, str]:
    """Validate and split a 'Steam App <id>' Uninstall registry path."""
    if winreg is None:
        return None, "", "", "Реестр недоступен на этой ОС"

    parts = full_reg_path.split("\\", 1)
    if len(parts) != 2:
        return None, "", "", "Некорректный путь в реестре"

    hive_label, subkey = parts
    hive_upper = hive_label.upper()
    hive_map = {
        "HKLM": (winreg.HKEY_LOCAL_MACHINE, "HKEY_LOCAL_MACHINE"),
        "HKCU": (winreg.HKEY_CURRENT_USER, "HKEY_CURRENT_USER"),
    }
    entry = hive_map.get(hive_upper)
    if entry is None:
        return None, "", "", f"Неподдерживаемый куст реестра: {hive_label}"

    # Safety guard: only permit Steam App <digits> keys under Uninstall.
    leaf = subkey.rsplit("\\", 1)[-1]
    app_id = leaf.removeprefix("Steam App ") if leaf.startswith("Steam App ") else ""
    if "\\Uninstall\\Steam App " not in subkey or not app_id.isdigit():
        return None, "", "", "Удаление разрешено только для ключей Steam App <id> в разделе Uninstall"

    return entry[0], entry[1], subkey, ""


def _format_reg_value(name: str, val: object, reg_type: int) -> Optional[str]:
    if winreg is None:
        return None
    escaped_name = "@" if name == "" else '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if reg_type == winreg.REG_SZ and isinstance(val, str):
        esc = val.replace("\\", "\\\\").replace('"', '\\"')
        return f'{escaped_name}="{esc}"'
    if reg_type == winreg.REG_DWORD and isinstance(val, int):
        return f"{escaped_name}=dword:{val & 0xFFFFFFFF:08x}"
    if isinstance(val, bytes):
        hex_bytes = ",".join(f"{b:02x}" for b in val)
        return f"{escaped_name}=hex({reg_type:x}):{hex_bytes}"
    return None


def export_registry_backup(reg_paths: Iterable[str], backup_dir: Path) -> Optional[Path]:
    """Export target Steam App Uninstall keys into a standard Windows .reg restore file."""
    if winreg is None:
        return None

    blocks: list[str] = ["Windows Registry Editor Version 5.00", ""]
    exported = 0

    def dump_key(hive: int, hive_full: str, subkey: str, depth: int = 0) -> None:
        nonlocal exported
        if depth > 3:
            return
        try:
            with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                blocks.append(f"[{hive_full}\\{subkey}]")
                sub_count, val_count, _ = winreg.QueryInfoKey(key)
                for i in range(val_count):
                    try:
                        vname, vval, vtype = winreg.EnumValue(key, i)
                        line = _format_reg_value(vname, vval, vtype)
                        if line:
                            blocks.append(line)
                    except OSError:
                        continue
                blocks.append("")
                exported += 1
                sub_names: list[str] = []
                for i in range(sub_count):
                    try:
                        sub_names.append(winreg.EnumKey(key, i))
                    except OSError:
                        break
                for sn in sub_names:
                    dump_key(hive, hive_full, f"{subkey}\\{sn}", depth + 1)
        except OSError:
            return

    for full_path in reg_paths:
        hive, hive_full, subkey, err = _parse_steam_reg_path(full_path)
        if hive is not None and not err:
            dump_key(hive, hive_full, subkey)

    if exported == 0:
        return None

    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = backup_dir / f"steam_uninstall_backup_{stamp}.reg"
        out_path.write_text("\r\n".join(blocks), encoding="utf-16")
        return out_path
    except OSError:
        return None


def _delete_key_recursive(hive: int, subkey: str, depth: int = 0) -> None:
    assert winreg is not None
    if depth > 3:
        raise OSError("Превышена максимальная глубина вложенности ключа реестра")
    with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        sub_count, _, _ = winreg.QueryInfoKey(key)
        children: list[str] = []
        for i in range(sub_count):
            children.append(winreg.EnumKey(key, i))
    for child in children:
        _delete_key_recursive(hive, f"{subkey}\\{child}", depth + 1)
    winreg.DeleteKey(hive, subkey)


def delete_steam_uninstall_registry_key(full_reg_path: str) -> tuple[bool, str]:
    """Delete an orphaned 'Steam App <id>' Uninstall key from Windows Registry."""
    hive, _hive_full, subkey, err = _parse_steam_reg_path(full_reg_path)
    if hive is None or err:
        return False, err

    assert winreg is not None
    try:
        _delete_key_recursive(hive, subkey)
        return True, ""
    except FileNotFoundError:
        return True, ""
    except PermissionError:
        return False, "Отказано в доступе — запустите Orph Clean от имени администратора"
    except OSError as exc:
        if getattr(exc, "winerror", None) == 5:
            return False, "Отказано в доступе — запустите Orph Clean от имени администратора"
        return False, str(exc)


def delete_findings(
    findings: Iterable[Finding],
    permanent: bool = False,
    dry_run: bool = False,
    log_path: Optional[Path] = None,
    backup_registry_dir: Optional[Path] = None,
    cancel_event: Optional[threading.Event] = None,
    progress: Optional[Callable[[str], None]] = None,
    progress_detail: Optional[Callable[[int, int, str], None]] = None,
) -> CleanupResult:
    """Delete selected findings safely and return an execution summary."""
    items = list(findings)
    total = len(items)
    result = CleanupResult(dry_run=dry_run)
    log_lines: list[str] = []
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Export .reg safety backup before touching any registry keys.
    if not dry_run and backup_registry_dir is not None:
        reg_paths = [it.path for it in items if it.is_registry]
        if reg_paths:
            if progress:
                progress("Создание резервной копии реестра (.reg)...")
            backup_file = export_registry_backup(reg_paths, backup_registry_dir)
            if backup_file is not None:
                result.registry_backup_path = str(backup_file)

    for idx, item in enumerate(items, start=1):
        if cancel_event is not None and cancel_event.is_set():
            result.cancelled = True
            break

        msg = f"Удаление ({idx}/{total}): {item.display_target}"
        if progress:
            progress(msg)
        if progress_detail:
            progress_detail(idx, total, msg)

        freed_this = item.size_bytes
        skipped_count = 0

        if item.is_registry:
            if dry_run:
                ok, err = True, ""
            else:
                ok, err = delete_steam_uninstall_registry_key(item.path)
        else:
            target = Path(item.path)
            if not is_safe_target_path(target):
                ok, err = False, "Заблокировано защитой от удаления системной или корневой папки"
            elif dry_run:
                ok, err = True, ""
            elif item.contents_only and target.is_dir():
                ok, freed_this, skipped_count, err = clear_directory_contents(
                    target, permanent=permanent, cancel_event=cancel_event
                )
            elif permanent:
                ok, err = delete_permanently(target)
            else:
                ok, err = move_to_recycle_bin(target)

        if ok:
            result.deleted_items.append(item)
            result.freed_bytes += freed_this
            if skipped_count > 0:
                result.partial_items.append((item, freed_this, skipped_count))
            mode_tag = (
                "DRY-RUN"
                if dry_run
                else (
                    "REGISTRY"
                    if item.is_registry
                    else ("PERMANENT" if permanent else "RECYCLE_BIN")
                )
            )
            log_lines.append(
                f"[{timestamp}] [{mode_tag}] {item.category.value} | {format_bytes(freed_this)} | {item.path}"
            )
        else:
            result.errors.append((item, err))
            log_lines.append(f"[{timestamp}] [ERROR] {item.path} -> {err}")

    if log_path is not None and log_lines and not dry_run:
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as f:
                f.write("\n".join(log_lines) + "\n")
        except OSError:
            pass

    return result
