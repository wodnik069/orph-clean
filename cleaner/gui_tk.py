"""Lightweight Tkinter fallback GUI (used only when Edge WebView2 / pywebview is unavailable)."""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Optional

from .models import Category, Confidence, Finding
from .scanner import OrphCleanScanner, detect_steam_path
from .trash import delete_findings
from .ui_widgets import (
    ACCENT_ORANGE,
    ACCENT_ORANGE_SOFT,
    ACCENT_ORANGE_TEXT,
    BG_APP,
    BG_CARD,
    BG_ELEVATED,
    BG_INPUT,
    BORDER_FOCUS,
    BORDER_SUBTLE,
    DANGER_RED,
    SAFE_GREEN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    PillButton,
    ToggleChip,
    enable_dark_title_bar,
    get_resource_path,
)
from .utils import format_bytes, get_default_log_path, get_registry_backup_dir


CONFIDENCE_RU = {
    Confidence.HIGH: "Безопасно",
    Confidence.MEDIUM: "Проверить",
    Confidence.LOW: "Кэш",
}


def _enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class DarkModalDialog(tk.Toplevel):
    """Minimal dark modal dialog. Destructive dialogs never auto-confirm on Enter."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        heading: str,
        body: str,
        confirm_text: str = "ОК",
        cancel_text: Optional[str] = None,
        danger: bool = False,
    ) -> None:
        super().__init__(parent)
        self.result = False
        self.title(title)
        self.configure(bg=BG_CARD)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        ico = get_resource_path("assets/app_icon.ico")
        if ico.is_file():
            try:
                self.iconbitmap(default=str(ico))
            except tk.TclError:
                pass
        enable_dark_title_bar(self)

        wrap = tk.Frame(self, bg=BG_CARD, padx=24, pady=20)
        wrap.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            wrap,
            text=heading,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 13, "bold"),
            anchor="w",
            justify=tk.LEFT,
        ).pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            wrap,
            text=body,
            bg=BG_CARD,
            fg=TEXT_SECONDARY,
            font=("Segoe UI", 10),
            anchor="w",
            justify=tk.LEFT,
            wraplength=420,
        ).pack(fill=tk.X, pady=(0, 20))

        btn_row = tk.Frame(wrap, bg=BG_CARD)
        btn_row.pack(fill=tk.X)

        PillButton(
            btn_row,
            text=confirm_text,
            variant="danger" if danger else "primary",
            width=165,
            height=34,
            bg_parent=BG_CARD,
            command=self._on_confirm,
        ).pack(side=tk.RIGHT)

        if cancel_text:
            PillButton(
                btn_row,
                text=cancel_text,
                variant="secondary",
                width=110,
                height=34,
                bg_parent=BG_CARD,
                command=self._on_cancel,
            ).pack(side=tk.RIGHT, padx=(0, 10))

        self.bind("<Escape>", lambda _e: self._on_cancel())
        if not danger:
            self.bind("<Return>", lambda _e: self._on_confirm())
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")
        self.wait_window(self)

    def _on_confirm(self) -> None:
        self.result = True
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = False
        self.destroy()


class TkCleanerApp:
    """Fallback Tkinter desktop window with fixed bottom-dock packing order."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Orph Clean")
        self.root.geometry("1160x760")
        self.root.minsize(940, 600)
        self.root.configure(bg=BG_APP)

        ico = get_resource_path("assets/app_icon.ico")
        if ico.is_file():
            try:
                self.root.iconbitmap(default=str(ico))
            except tk.TclError:
                pass
        enable_dark_title_bar(self.root)
        self._configure_ttk_styles()

        detected = detect_steam_path()
        self.steam_path_var = tk.StringVar(value=str(detected) if detected else "")
        self.game_query_var = tk.StringVar()
        self.libraries_info_var = tk.StringVar(value="Готов к анализу библиотек Steam")
        self.status_var = tk.StringVar(value="Готово")
        self.detail_var = tk.StringVar(
            value="Выберите строку в таблице, чтобы посмотреть причину обнаружения и полный путь."
        )
        self.found_metric_var = tk.StringVar(value="0 Б")
        self.selected_metric_var = tk.StringVar(value="0 Б")
        self.selected_count_var = tk.StringVar(value="0 объектов выбрано")

        self.include_userdata_var = tk.BooleanVar(value=True)
        self.include_crashdumps_var = tk.BooleanVar(value=True)
        self.include_gpu_cache_var = tk.BooleanVar(value=True)
        self.include_steam_cache_var = tk.BooleanVar(value=True)
        self.include_profile_var = tk.BooleanVar(value=True)
        self.permanent_delete_var = tk.BooleanVar(value=False)

        self._findings: list[Finding] = []
        self._selected: list[bool] = []
        self._busy = False
        self._msg_queue: queue.Queue[tuple[str, object]] = queue.Queue()

        self._build_ui()
        self.root.after(80, self._poll_queue)

    def _configure_ttk_styles(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Dark.Treeview",
            background=BG_CARD,
            fieldbackground=BG_CARD,
            foreground=TEXT_PRIMARY,
            borderwidth=0,
            relief="flat",
            rowheight=30,
            font=("Segoe UI", 10),
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", ACCENT_ORANGE_SOFT)],
            foreground=[("selected", TEXT_PRIMARY)],
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=BG_ELEVATED,
            foreground=TEXT_SECONDARY,
            borderwidth=0,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 7),
        )
        style.map(
            "Dark.Treeview.Heading",
            background=[("active", "#24242B")],
            foreground=[("active", ACCENT_ORANGE_TEXT)],
        )

    def _make_card(self, parent: tk.Misc, padx: int = 16, pady: int = 12) -> tk.Frame:
        return tk.Frame(
            parent,
            bg=BG_CARD,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=padx,
            pady=pady,
        )

    def _make_input_box(self, parent: tk.Misc, variable: tk.StringVar) -> tuple[tk.Frame, tk.Entry]:
        box = tk.Frame(
            parent,
            bg=BG_INPUT,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=10,
            pady=6,
        )
        entry = tk.Entry(
            box,
            textvariable=variable,
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            insertbackground=ACCENT_ORANGE,
            relief="flat",
            bd=0,
            font=("Segoe UI", 10),
        )
        entry.pack(fill=tk.X, expand=True)
        entry.bind("<FocusIn>", lambda _e: box.configure(highlightbackground=BORDER_FOCUS))
        entry.bind("<FocusOut>", lambda _e: box.configure(highlightbackground=BORDER_SUBTLE))
        return box, entry

    def _build_ui(self) -> None:
        container = tk.Frame(self.root, bg=BG_APP, padx=20, pady=16)
        container.pack(fill=tk.BOTH, expand=True)

        # Header
        header = tk.Frame(container, bg=BG_APP)
        header.pack(side=tk.TOP, fill=tk.X, pady=(0, 12))
        tk.Label(
            header, text="Orph Clean", bg=BG_APP, fg=TEXT_PRIMARY, font=("Segoe UI", 17, "bold")
        ).pack(side=tk.LEFT)

        metrics = tk.Frame(header, bg=BG_APP)
        metrics.pack(side=tk.RIGHT)
        for lbl, var, col in (
            ("НАЙДЕНО", self.found_metric_var, TEXT_PRIMARY),
            ("К ОЧИСТКЕ", self.selected_metric_var, ACCENT_ORANGE),
        ):
            pill = self._make_card(metrics, padx=12, pady=5)
            pill.pack(side=tk.LEFT, padx=(8, 0))
            tk.Label(pill, text=lbl, bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="e")
            tk.Label(pill, textvariable=var, bg=BG_CARD, fg=col, font=("Segoe UI", 11, "bold")).pack(anchor="e")

        # Controls
        ctrl = self._make_card(container, padx=14, pady=12)
        ctrl.pack(side=tk.TOP, fill=tk.X, pady=(0, 10))
        row1 = tk.Frame(ctrl, bg=BG_CARD)
        row1.pack(fill=tk.X, pady=(0, 8))
        tk.Label(row1, text="Папка Steam", bg=BG_CARD, fg=TEXT_SECONDARY, width=13, anchor="w").pack(side=tk.LEFT)
        sb, _ = self._make_input_box(row1, self.steam_path_var)
        sb.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        PillButton(row1, "Обзор...", width=96, height=32, bg_parent=BG_CARD, command=self._browse_steam).pack(side=tk.LEFT, padx=(0, 8))
        self.scan_btn = PillButton(row1, "Сканировать", variant="primary", width=132, height=32, bg_parent=BG_CARD, command=self._start_scan)
        self.scan_btn.pack(side=tk.LEFT)

        row2 = tk.Frame(ctrl, bg=BG_CARD)
        row2.pack(fill=tk.X, pady=(0, 8))
        tk.Label(row2, text="Поиск по игре", bg=BG_CARD, fg=TEXT_SECONDARY, width=13, anchor="w").pack(side=tk.LEFT)
        qb, qe = self._make_input_box(row2, self.game_query_var)
        qb.pack(side=tk.LEFT, fill=tk.X, expand=True)
        qe.bind("<Return>", lambda _e: self._start_scan())

        row3 = tk.Frame(ctrl, bg=BG_CARD)
        row3.pack(fill=tk.X)
        for text, var in (
            ("Кэш Steam", self.include_steam_cache_var),
            ("userdata", self.include_userdata_var),
            ("CrashDumps", self.include_crashdumps_var),
            ("Кэш GPU", self.include_gpu_cache_var),
            ("Профиль Windows", self.include_profile_var),
        ):
            ToggleChip(row3, text, var, bg_parent=BG_CARD).pack(side=tk.LEFT, padx=(0, 6))
        tk.Label(row3, textvariable=self.libraries_info_var, bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 9)).pack(side=tk.RIGHT)

        # IMPORTANT: Pack Bottom Dock BEFORE expanding table_card so it is NEVER clipped!
        dock = self._make_card(container, padx=14, pady=10)
        dock.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        dock_left = tk.Frame(dock, bg=BG_CARD)
        dock_left.pack(side=tk.LEFT)
        tk.Label(dock_left, textvariable=self.selected_count_var, bg=BG_CARD, fg=TEXT_PRIMARY, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ToggleChip(
            dock_left, "Удалить навсегда (без Корзины)", self.permanent_delete_var,
            command=self._sync_delete_btn, height=28, bg_parent=BG_CARD,
        ).pack(anchor="w", pady=(4, 0))

        dock_right = tk.Frame(dock, bg=BG_CARD)
        dock_right.pack(side=tk.RIGHT)
        PillButton(dock_right, "Открыть папку", width=124, height=34, bg_parent=BG_CARD, command=self._open_selected).pack(side=tk.LEFT, padx=(0, 8))
        PillButton(dock_right, "Экспорт...", width=104, height=34, bg_parent=BG_CARD, command=self._export_report).pack(side=tk.LEFT, padx=(0, 8))
        self.delete_btn = PillButton(dock_right, "В Корзину", variant="primary", width=160, height=34, bg_parent=BG_CARD, command=self._start_delete)
        self.delete_btn.pack(side=tk.LEFT)

        # Expanding Findings Card
        table_card = self._make_card(container, padx=12, pady=10)
        table_card.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        tb = tk.Frame(table_card, bg=BG_CARD)
        tb.pack(side=tk.TOP, fill=tk.X, pady=(0, 8))
        PillButton(tb, "Безопасные", width=106, height=28, bg_parent=BG_CARD, command=self._select_safe).pack(side=tk.LEFT, padx=(0, 6))
        PillButton(tb, "Выбрать все", width=102, height=28, bg_parent=BG_CARD, command=self._select_all).pack(side=tk.LEFT, padx=(0, 6))
        PillButton(tb, "Снять выбор", width=106, height=28, bg_parent=BG_CARD, command=self._select_none).pack(side=tk.LEFT)
        tk.Label(tb, textvariable=self.status_var, bg=BG_CARD, fg=TEXT_SECONDARY, font=("Segoe UI", 9)).pack(side=tk.RIGHT)

        detail_lbl = tk.Label(table_card, textvariable=self.detail_var, bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 9), anchor="w")
        detail_lbl.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))
        table_card.bind("<Configure>", lambda e: detail_lbl.configure(wraplength=max(300, e.width - 32)))

        tree_wrap = tk.Frame(table_card, bg=BG_CARD)
        tree_wrap.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        cols = ("pick", "category", "target", "size", "confidence", "path")
        self.tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", style="Dark.Treeview", height=8)
        for cid, label, w, anc in (
            ("pick", "Выбр.", 54, tk.CENTER),
            ("category", "Категория", 160, tk.W),
            ("target", "Игра / AppID", 200, tk.W),
            ("size", "Размер", 100, tk.E),
            ("confidence", "Статус", 96, tk.CENTER),
            ("path", "Путь", 400, tk.W),
        ):
            self.tree.heading(cid, text=label)
            self.tree.column(cid, width=w, anchor=anc, stretch=(cid == "path"))

        ys = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ys.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<space>", self._on_toggle)
        self.tree.bind("<Double-1>", self._on_toggle)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

    def _sync_delete_btn(self) -> None:
        if self.permanent_delete_var.get():
            self.delete_btn.set_text("Удалить навсегда")
            self.delete_btn.set_variant("danger")
        else:
            self.delete_btn.set_text("В Корзину")
            self.delete_btn.set_variant("primary")

    def _browse_steam(self) -> None:
        chosen = filedialog.askdirectory(title="Выберите корневую папку Steam")
        if chosen:
            self.steam_path_var.set(chosen)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.scan_btn.set_enabled(not busy)
        self.delete_btn.set_enabled(not busy)

    def _start_scan(self) -> None:
        if self._busy:
            return
        txt = self.steam_path_var.get().strip()
        steam_root = Path(txt) if txt else None
        if steam_root and not steam_root.is_dir():
            DarkModalDialog(self.root, "Ошибка", "Папка Steam не найдена", str(steam_root))
            return
        self._set_busy(True)
        self.status_var.set("Сканирование...")

        def worker() -> None:
            try:
                sc = OrphCleanScanner(steam_root=steam_root)
                found = sc.scan(
                    game_query=self.game_query_var.get(),
                    include_userdata=self.include_userdata_var.get(),
                    include_gpu_cache=self.include_gpu_cache_var.get(),
                    include_steam_cache=self.include_steam_cache_var.get(),
                    include_crashdumps=self.include_crashdumps_var.get(),
                    include_profile_orphans=self.include_profile_var.get(),
                    progress=lambda m: self._msg_queue.put(("status", m)),
                )
                summary = f"Библиотек: {len(sc.libraries)} • Игр: {sum(len(l.installed_games) for l in sc.libraries)}"
                self._msg_queue.put(("scan_done", (found, summary)))
            except Exception as exc:
                self._msg_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _populate(self, findings: list[Finding]) -> None:
        self.tree.delete(*self.tree.get_children())
        self._findings = findings
        self._selected = [f.selected_by_default for f in findings]
        for i, f in enumerate(findings):
            self.tree.insert(
                "", tk.END, iid=str(i),
                values=("●" if self._selected[i] else "○", f.category.short_label, f.display_target, format_bytes(f.size_bytes), CONFIDENCE_RU[f.confidence], f.path),
            )
        self._refresh_summary()

    def _refresh_summary(self) -> None:
        self.found_metric_var.set(format_bytes(sum(f.size_bytes for f in self._findings)))
        sel = [f for f, s in zip(self._findings, self._selected) if s]
        self.selected_metric_var.set(format_bytes(sum(f.size_bytes for f in sel)))
        self.selected_count_var.set(f"Выбрано {len(sel)} из {len(self._findings)} объектов")

    def _on_click(self, e: tk.Event) -> None:
        if self.tree.identify_region(e.x, e.y) == "cell" and self.tree.identify_column(e.x) == "#1":
            rid = self.tree.identify_row(e.y)
            if rid:
                i = int(rid)
                self._selected[i] = not self._selected[i]
                self.tree.set(rid, "pick", "●" if self._selected[i] else "○")
                self._refresh_summary()

    def _on_toggle(self, _e: Optional[tk.Event] = None) -> None:
        rid = self.tree.focus()
        if rid:
            i = int(rid)
            self._selected[i] = not self._selected[i]
            self.tree.set(rid, "pick", "●" if self._selected[i] else "○")
            self._refresh_summary()

    def _on_select(self, _e: tk.Event) -> None:
        rid = self.tree.focus()
        if rid:
            f = self._findings[int(rid)]
            self.detail_var.set(f"{f.reason}  •  {f.path}")

    def _select_safe(self) -> None:
        for i, f in enumerate(self._findings):
            self._selected[i] = f.selected_by_default
            self.tree.set(str(i), "pick", "●" if self._selected[i] else "○")
        self._refresh_summary()

    def _select_all(self) -> None:
        for i in range(len(self._findings)):
            self._selected[i] = True
            self.tree.set(str(i), "pick", "●")
        self._refresh_summary()

    def _select_none(self) -> None:
        for i in range(len(self._findings)):
            self._selected[i] = False
            self.tree.set(str(i), "pick", "○")
        self._refresh_summary()

    def _open_selected(self) -> None:
        rid = self.tree.focus()
        if not rid:
            return
        f = self._findings[int(rid)]
        if f.is_registry:
            DarkModalDialog(self.root, "Реестр", "Ключ реестра Windows", f.path)
            return
        p = Path(f.path)
        if os.name == "nt" and p.exists():
            if p.is_file():
                subprocess.Popen(["explorer", f"/select,{p}"])
            else:
                os.startfile(str(p))  # type: ignore[attr-defined]

    def _export_report(self) -> None:
        if not self._findings:
            return
        fp = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json"), ("TXT", "*.txt")])
        if not fp:
            return
        out = Path(fp)
        data = [f.to_dict(selected=s) for f, s in zip(self._findings, self._selected)]
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        self.status_var.set(f"Сохранено: {out.name}")

    def _start_delete(self) -> None:
        if self._busy:
            return
        targets = [f for f, s in zip(self._findings, self._selected) if s]
        if not targets:
            return
        perm = self.permanent_delete_var.get()
        total = sum(f.size_bytes for f in targets)
        label = "Удалить навсегда" if perm else "Переместить в Корзину"
        dlg = DarkModalDialog(
            self.root, "Подтверждение", f"{label} ({format_bytes(total)})?",
            f"Объектов: {len(targets)}.", confirm_text=label, cancel_text="Отмена", danger=perm,
        )
        if not dlg.result:
            return
        self._set_busy(True)

        def worker() -> None:
            try:
                res = delete_findings(
                    targets, permanent=perm, log_path=get_default_log_path(),
                    backup_registry_dir=get_registry_backup_dir(),
                    progress=lambda m: self._msg_queue.put(("status", m)),
                )
                self._msg_queue.put(("delete_done", res))
            except Exception as exc:
                self._msg_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self._msg_queue.get_nowait()
                if kind == "status":
                    self.status_var.set(str(payload))
                elif kind == "scan_done":
                    found, summary = payload  # type: ignore[misc]
                    self.libraries_info_var.set(summary)
                    self._populate(found)
                    self.status_var.set("Сканирование завершено")
                    self._set_busy(False)
                elif kind == "delete_done":
                    res = payload
                    self._set_busy(False)
                    DarkModalDialog(
                        self.root, "Готово", "Очистка завершена",
                        f"Обработано: {len(res.deleted_items)}\nОсвобождено: {format_bytes(res.freed_bytes)}\nОшибок: {len(res.errors)}",
                    )
                    self._start_scan()
                elif kind == "error":
                    self._set_busy(False)
                    DarkModalDialog(self.root, "Ошибка", "Произошла ошибка", str(payload), danger=True)
        except queue.Empty:
            pass
        self.root.after(80, self._poll_queue)


def run_tk_gui() -> None:
    """Launch the fallback Tkinter application."""
    _enable_dpi_awareness()
    root = tk.Tk()
    TkCleanerApp(root)
    root.mainloop()
