"""Apple macOS-inspired Edge WebView2 GUI for Orph Clean.

Automatically falls back to the fixed Tkinter interface (`cleaner.gui_tk`) if
pywebview or the Windows WebView2 runtime is unavailable.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any, Optional

from . import __version__
from .models import Finding
from .scanner import OrphCleanScanner, detect_steam_path
from .settings import AppSettings, load_settings, read_cleanup_history, save_settings
from .trash import delete_findings
from .utils import (
    format_bytes,
    get_app_data_dir,
    get_default_log_path,
    get_registry_backup_dir,
    get_resource_path,
    get_windows_prefers_dark,
    is_admin,
    is_steam_running,
    normalize_name,
    relaunch_as_admin,
)


def _rgb_to_colorref(r: int, g: int, b: int) -> int:
    """Convert RGB bytes to Windows COLORREF (0x00BBGGRR)."""
    return (b << 16) | (g << 8) | r


def _find_window_hwnd(window: Any) -> int:
    """Resolve the native Win32 HWND for a pywebview window safely."""
    native = getattr(window, "native", None)
    if native is not None:
        handle = getattr(native, "Handle", None)
        if handle is not None:
            try:
                return int(handle.ToInt64())
            except Exception:
                try:
                    return int(handle)
                except Exception:
                    pass

    if os.name != "nt":
        return 0

    pid = os.getpid()
    found_hwnd = 0
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def enum_cb(hwnd: int, _lparam: int) -> bool:
        nonlocal found_hwnd
        proc_id = wintypes.DWORD(0)
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value == pid and ctypes.windll.user32.IsWindowVisible(hwnd):
            length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
                if "Orph Clean" in buf.value:
                    found_hwnd = hwnd
                    return False
        return True

    try:
        ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    except Exception:
        pass
    return found_hwnd


def apply_windows_titlebar_theme(window: Any, dark: bool) -> None:
    """Sync Windows 10/11 DWM title bar appearance, caption color, and rounded corners."""
    if os.name != "nt":
        return
    hwnd = _find_window_hwnd(window)
    if not hwnd:
        return

    try:
        dwm = ctypes.windll.dwmapi
        dark_val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark_val), ctypes.sizeof(dark_val))

        # Windows 11 rounded corners (DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2)
        corner = ctypes.c_int(2)
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))

        # Seamless caption color matching macOS dark/light top surface
        caption = ctypes.c_int(
            _rgb_to_colorref(22, 22, 24) if dark else _rgb_to_colorref(245, 245, 247)
        )
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))

        text_color = ctypes.c_int(
            _rgb_to_colorref(235, 235, 240) if dark else _rgb_to_colorref(29, 29, 31)
        )
        dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))
    except Exception:
        pass


def _apply_winforms_icon(window: Any, ico_path: Path) -> None:
    """Set the native WinForms window/taskbar icon when running on EdgeChromium."""
    if os.name != "nt" or not ico_path.is_file():
        return
    native = getattr(window, "native", None)
    if native is None:
        return
    try:
        import System.Drawing  # type: ignore[import-not-found]
        icon = System.Drawing.Icon(str(ico_path))
        native.Icon = icon
    except Exception:
        pass


def _load_icon_data_uri() -> str:
    """Embed assets/app_icon.png as a base64 data URI for reliable display in WebView2."""
    png_path = get_resource_path("assets/app_icon.png")
    if png_path.is_file():
        try:
            encoded = base64.b64encode(png_path.read_bytes()).decode("ascii")
            return f"data:image/png;base64,{encoded}"
        except OSError:
            pass
    return ""


def _set_clipboard_text_win32(text: str) -> bool:
    """Write Unicode text directly to the Windows clipboard via ctypes."""
    if os.name != "nt":
        return False
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.restype = ctypes.c_void_p
    data = text.encode("utf-16-le") + b"\x00\x00"
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            return False
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(hmem)
        user32.SetClipboardData(CF_UNICODETEXT, hmem)
        return True
    finally:
        user32.CloseClipboard()


class CleanerApi:
    """JS-to-Python API bridge exposed to the WebView2 frontend.

    Internal attributes are prefixed with `_` so pywebview doesn't expose them to JS.
    """

    def __init__(self, settings: AppSettings) -> None:
        self._window: Any = None
        self._webview_mod: Any = None
        self._settings = settings
        self._findings: list[Finding] = []
        self._search_findings: list[Finding] = []
        self._cancel_event: Optional[threading.Event] = None
        self._lock = threading.Lock()
        self._icon_uri = _load_icon_data_uri()
        self._last_progress_ts: float = 0.0
        self._ui_ready: bool = False
        self._pending_scan_payload: Optional[dict[str, Any]] = None
        self._scan_in_flight: bool = False

    def _attach(self, window: Any, webview_mod: Any) -> None:
        self._window = window
        self._webview_mod = webview_mod

    def _push_js(self, fn_name: str, payload: Any) -> None:
        win = self._window
        if win is None or not self._ui_ready:
            return
        try:
            encoded = json.dumps(payload, ensure_ascii=False)
            win.evaluate_js(f"window.{fn_name} && window.{fn_name}({encoded});")
        except Exception:
            pass

    def _push_progress(self, message: str, current: int = 0, total: int = 0, force: bool = False) -> None:
        """Throttle IPC progress pushes to avoid stalling WebView2 COM bridge."""
        now = time.monotonic()
        if not force and total > 0 and current < total and (now - self._last_progress_ts) < 0.075:
            return
        if not force and total == 0 and (now - self._last_progress_ts) < 0.09:
            return
        self._last_progress_ts = now
        self._push_js("__scOnProgress", {"message": message, "current": current, "total": total})

    def _prewarm_scan(self) -> None:
        """Start read-only auto-scan in parallel while WebView2 initializes."""
        if not self._settings.auto_scan:
            return
        steam_text = self._settings.steam_path.strip()
        if steam_text and not Path(steam_text).is_dir():
            return
        self.start_scan()

    def get_initial_state(self) -> dict[str, Any]:
        detected = detect_steam_path()
        with self._lock:
            self._ui_ready = True
            initial_scan = self._pending_scan_payload
            self._pending_scan_payload = None
            scanning = self._scan_in_flight
        return {
            "version": __version__,
            "settings": self._settings.to_dict(),
            "is_admin": is_admin(),
            "steam_running": is_steam_running(),
            "system_dark": get_windows_prefers_dark(),
            "detected_steam": str(detected) if detected else "",
            "data_dir": str(get_app_data_dir()),
            "history": read_cleanup_history(),
            "icon_data_uri": self._icon_uri,
            "initial_scan": initial_scan,
            "scan_in_flight": scanning,
        }

    def check_environment(self) -> dict[str, Any]:
        return {
            "is_admin": is_admin(),
            "steam_running": is_steam_running(),
            "system_dark": get_windows_prefers_dark(),
        }

    def sync_titlebar(self, resolved_theme: str) -> bool:
        if self._window is not None:
            apply_windows_titlebar_theme(self._window, dark=(resolved_theme == "dark"))
            return True
        return False

    def update_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._settings = AppSettings.from_dict(data)
            save_settings(self._settings)
            return self._settings.to_dict()

    def get_history(self) -> dict[str, Any]:
        return read_cleanup_history()

    def cancel_operation(self) -> bool:
        ev = self._cancel_event
        if ev is not None:
            ev.set()
            return True
        return False

    def start_scan(self) -> dict[str, Any]:
        steam_text = self._settings.steam_path.strip()
        steam_root = Path(steam_text) if steam_text else None
        if steam_root is not None and not steam_root.is_dir():
            return {"error": f"Указанная папка Steam не существует:\n{steam_root}"}

        with self._lock:
            if self._scan_in_flight:
                return {"started": True}
            self._scan_in_flight = True
            self._pending_scan_payload = None

        cancel_ev = threading.Event()
        self._cancel_event = cancel_ev
        cfg = AppSettings.from_dict(self._settings.to_dict())

        def worker() -> None:
            try:
                scanner = OrphCleanScanner(
                    steam_root=steam_root,
                    scan_registry=cfg.include_registry,
                    exclusions=cfg.exclusions,
                )
                findings = scanner.scan(
                    include_userdata=cfg.include_userdata,
                    include_gpu_cache=cfg.include_gpu_cache,
                    include_steam_cache=cfg.include_steam_cache,
                    include_crashdumps=cfg.include_crashdumps,
                    steam_crashdumps_only=False,  # Filtered reactively in UI for instant ON/OFF toggle
                    include_profile_orphans=cfg.include_profile,
                    include_launchers=cfg.include_launchers,
                    include_anticheats=cfg.include_anticheats,
                    include_registry=cfg.include_registry,
                    cancel_event=cancel_ev,
                    progress=lambda msg: self._push_progress(msg),
                )
                libs_payload = [
                    {
                        "path": str(lib.path),
                        "installed_count": len(lib.installed_games),
                        "disk_total_bytes": lib.disk_total_bytes,
                        "disk_free_bytes": lib.disk_free_bytes,
                    }
                    for lib in scanner.libraries
                ]
                payload = {
                    "findings": [f.to_dict() for f in findings],
                    "libraries": libs_payload,
                    "uninstalled_games": scanner.uninstalled_game_names,
                    "excluded_skipped": scanner.excluded_skipped_count,
                    "cancelled": scanner.cancelled,
                    "steam_running": is_steam_running(),
                    "is_admin": is_admin(),
                }
                with self._lock:
                    self._findings = findings
                    self._scan_in_flight = False
                    should_push = self._ui_ready
                    if not should_push:
                        self._pending_scan_payload = payload
                if should_push:
                    self._push_js("__scOnScanDone", payload)
            except Exception as exc:
                with self._lock:
                    self._scan_in_flight = False
                self._push_js("__scOnError", f"Ошибка сканирования: {exc}")
            finally:
                if self._cancel_event is cancel_ev:
                    self._cancel_event = None

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    def start_game_search(self, query: str) -> dict[str, Any]:
        q = (query or "").strip()
        if not q:
            return {"error": "Введите название игры"}

        steam_text = self._settings.steam_path.strip()
        steam_root = Path(steam_text) if steam_text else None
        if steam_root is not None and not steam_root.is_dir():
            steam_root = None

        cancel_ev = threading.Event()
        self._cancel_event = cancel_ev
        cfg = AppSettings.from_dict(self._settings.to_dict())

        def worker() -> None:
            try:
                scanner = OrphCleanScanner(
                    steam_root=steam_root,
                    scan_registry=cfg.include_registry,
                    exclusions=cfg.exclusions,
                )
                all_found = scanner.scan(
                    game_query=q,
                    include_userdata=True,
                    include_gpu_cache=False,
                    include_steam_cache=False,
                    include_crashdumps=False,
                    include_profile_orphans=False,
                    include_launchers=True,
                    include_anticheats=True,
                    include_registry=cfg.include_registry,
                    cancel_event=cancel_ev,
                    progress=lambda msg: self._push_progress(msg),
                )
                nq = normalize_name(q)
                q_low = q.lower()
                matched: list[Finding] = []
                for item in all_found:
                    nt = normalize_name(item.title)
                    np_name = normalize_name(Path(item.path).name)
                    if (
                        (nq and (nq in nt or nq in np_name or (len(np_name) >= 5 and np_name in nq)))
                        or q_low in item.reason.lower()
                        or (item.app_id and item.app_id == q)
                    ):
                        matched.append(item)

                matched.sort(key=lambda f: f.size_bytes, reverse=True)
                with self._lock:
                    self._search_findings = matched

                self._push_js(
                    "__scOnSearchDone",
                    {
                        "query": q,
                        "findings": [f.to_dict() for f in matched],
                    },
                )
            except Exception as exc:
                self._push_js("__scOnError", f"Ошибка поиска: {exc}")
            finally:
                if self._cancel_event is cancel_ev:
                    self._cancel_event = None

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    def start_delete(
        self,
        paths: list[str],
        permanent: bool = False,
        dry_run: bool = False,
        source: str = "main",
    ) -> dict[str, Any]:
        wanted = {str(p).lower() for p in (paths or [])}
        with self._lock:
            pool = self._search_findings if source == "search" else self._findings
            targets = [f for f in pool if f.path.lower() in wanted]

        if not targets:
            return {"error": "Не найдены выбранные объекты"}

        cancel_ev = threading.Event()
        self._cancel_event = cancel_ev
        backup_dir = get_registry_backup_dir() if self._settings.backup_registry else None
        log_path = get_default_log_path()

        def worker() -> None:
            try:
                result = delete_findings(
                    targets,
                    permanent=bool(permanent),
                    dry_run=bool(dry_run),
                    log_path=log_path,
                    backup_registry_dir=backup_dir,
                    cancel_event=cancel_ev,
                    progress_detail=lambda cur, tot, msg: self._push_progress(
                        msg, current=cur, total=tot, force=(cur == tot)
                    ),
                )
                self._push_js(
                    "__scOnDeleteDone",
                    {
                        "dry_run": result.dry_run,
                        "cancelled": result.cancelled,
                        "deleted_count": len(result.deleted_items),
                        "freed_bytes": result.freed_bytes,
                        "registry_backup_path": result.registry_backup_path,
                        "partial_items": [
                            {"path": f.path, "freed": freed, "skipped": skipped}
                            for f, freed, skipped in result.partial_items
                        ],
                        "errors": [
                            {"path": f.path, "error": err}
                            for f, err in result.errors
                        ],
                        "history": read_cleanup_history(),
                    },
                )
            except Exception as exc:
                self._push_js("__scOnError", f"Ошибка удаления: {exc}")
            finally:
                if self._cancel_event is cancel_ev:
                    self._cancel_event = None

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    def browse_folder(self, title: str = "Выберите папку") -> str:
        if self._window is None or self._webview_mod is None:
            return ""
        try:
            fd_enum = getattr(self._webview_mod, "FileDialog", None)
            dialog_type = fd_enum.FOLDER if fd_enum is not None else self._webview_mod.FOLDER_DIALOG
            res = self._window.create_file_dialog(dialog_type)
            if res and len(res) > 0:
                return str(res[0])
        except Exception:
            pass
        return ""

    def export_report(self, selected_paths: list[str], source: str = "main") -> dict[str, Any]:
        if self._window is None or self._webview_mod is None:
            return {"error": "Окно недоступно"}
        with self._lock:
            pool = list(self._search_findings if source == "search" else self._findings)
        if not pool:
            return {"error": "Список пуст — нечего экспортировать"}

        sel_set = {str(p).lower() for p in (selected_paths or [])}
        try:
            fd_enum = getattr(self._webview_mod, "FileDialog", None)
            dialog_type = fd_enum.SAVE if fd_enum is not None else self._webview_mod.SAVE_DIALOG
            res = self._window.create_file_dialog(
                dialog_type,
                save_filename="orph_clean_report.json",
                file_types=("JSON отчёт (*.json)", "Текстовый отчёт (*.txt)"),
            )
            if not res:
                return {"saved": False}
            out_str = res[0] if isinstance(res, (list, tuple)) else str(res)
            if not out_str:
                return {"saved": False}
            out = Path(out_str)
            if out.suffix.lower() == ".txt":
                lines = [
                    f"{'[x]' if f.path.lower() in sel_set else '[ ]'} {format_bytes(f.size_bytes):>10} | "
                    f"{f.category.value} | {f.display_target} | {f.path}"
                    for f in pool
                ]
                out.write_text("\n".join(lines), encoding="utf-8")
            else:
                if out.suffix.lower() != ".json":
                    out = out.with_suffix(".json")
                data = [f.to_dict(selected=(f.path.lower() in sel_set)) for f in pool]
                out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            return {"saved": True, "name": out.name, "path": str(out)}
        except Exception as exc:
            return {"error": f"Не удалось сохранить отчёт: {exc}"}

    def open_in_explorer(self, path_str: str, is_registry: bool = False) -> dict[str, Any]:
        if is_registry:
            _set_clipboard_text_win32(path_str)
            return {"error": "Путь ключа реестра скопирован в буфер обмена"}
        target = Path(path_str)
        open_path = target if target.exists() else target.parent
        if not open_path.exists():
            return {"error": "Объект уже отсутствует на диске"}
        if os.name == "nt":
            try:
                if target.is_file():
                    subprocess.Popen(["explorer", f"/select,{target}"])
                else:
                    os.startfile(str(open_path))  # type: ignore[attr-defined]
            except OSError as exc:
                return {"error": str(exc)}
        return {"ok": True}

    def open_data_folder(self, backups: bool = False) -> dict[str, Any]:
        target = get_registry_backup_dir() if backups else get_app_data_dir()
        try:
            target.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            return {"ok": True}
        except OSError as exc:
            return {"error": str(exc)}

    def copy_to_clipboard(self, text: str) -> bool:
        return _set_clipboard_text_win32(text)

    def relaunch_admin(self) -> dict[str, Any]:
        if is_admin():
            return {"ok": True}
        started = relaunch_as_admin()
        if not started:
            return {"error": "Запрос прав администратора отменён"}
        win = self._window
        if win is not None:
            threading.Timer(0.25, win.destroy).start()
        return {"ok": True}


def _launch_fallback_or_notify(err_text: str = "") -> None:
    """Fall back to Tkinter when available (source runs), otherwise show native Win32 notice."""
    try:
        from .gui_tk import run_tk_gui
        run_tk_gui()
    except Exception:
        if os.name == "nt":
            msg = (
                "Не удалось запустить Microsoft Edge WebView2 Runtime.\n"
                "Установите WebView2 с официального сайта Microsoft или запустите из исходников с флагом --tk."
            )
            if err_text:
                msg += f"\n\nПодробности: {err_text}"
            ctypes.windll.user32.MessageBoxW(None, msg, "Orph Clean", 0x10)


def run_gui(force_tk: bool = False, on_ready_hook: Optional[Any] = None) -> None:
    """Launch the desktop application (Apple-style WebView2 with Tkinter fallback)."""
    if force_tk:
        _launch_fallback_or_notify()
        return

    settings = load_settings()
    api = CleanerApi(settings)
    # Start read-only auto-scan in parallel while Edge WebView2 initializes.
    api._prewarm_scan()

    try:
        import webview  # type: ignore[import-untyped]
    except Exception as exc:
        _launch_fallback_or_notify(str(exc))
        return

    ui_index = get_resource_path("cleaner/ui/index.html")
    if not ui_index.is_file():
        _launch_fallback_or_notify("UI assets missing")
        return

    start_dark = (
        True
        if settings.theme == "dark"
        else (False if settings.theme == "light" else get_windows_prefers_dark())
    )
    bg_hex = "#161618" if start_dark else "#F5F5F7"

    window = webview.create_window(
        title="Orph Clean",
        url=ui_index.as_uri(),
        js_api=api,
        width=1200,
        height=760,
        min_size=(940, 600),
        resizable=True,
        background_color=bg_hex,
        text_select=False,
    )
    api._attach(window, webview)

    ico_path = get_resource_path("assets/app_icon.ico")
    cache_dir = get_app_data_dir() / "webview_cache"
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

    def on_started(win: Any) -> None:
        apply_windows_titlebar_theme(win, dark=start_dark)
        _apply_winforms_icon(win, ico_path)
        if callable(on_ready_hook):
            on_ready_hook(win, api)

    try:
        webview.start(
            on_started,
            window,
            gui="edgechromium" if os.name == "nt" else None,
            debug=False,
            private_mode=False,
            storage_path=str(cache_dir),
            icon=str(ico_path) if ico_path.is_file() else None,
        )
    except Exception as exc:
        _launch_fallback_or_notify(str(exc))
