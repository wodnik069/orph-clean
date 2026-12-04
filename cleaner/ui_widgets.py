"""Custom Apple-inspired dark UI widgets and Windows DWM helpers for Tkinter."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import sys
import tkinter as tk
from typing import Callable, Optional


# Apple Dark Mode x Obsidian & Orange Palette
BG_APP = "#0A0A0C"
BG_CARD = "#141417"
BG_ELEVATED = "#1C1C21"
BG_INPUT = "#18181D"
BORDER_SUBTLE = "#27272E"
BORDER_FOCUS = "#FF7A00"

TEXT_PRIMARY = "#F5F5F7"
TEXT_SECONDARY = "#98989F"
TEXT_MUTED = "#636369"

ACCENT_ORANGE = "#FF7A00"
ACCENT_ORANGE_HOVER = "#FF9224"
ACCENT_ORANGE_PRESS = "#D96500"
ACCENT_ORANGE_SOFT = "#2B1908"
ACCENT_ORANGE_TEXT = "#FFA348"

DANGER_RED = "#FF453A"
DANGER_RED_HOVER = "#FF645B"
SAFE_GREEN = "#30D158"


def get_resource_path(relative_path: str) -> Path:
    """Resolve bundled asset paths for both source runs and PyInstaller onefile EXE."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative_path
    return Path(__file__).resolve().parent.parent / relative_path


def enable_dark_title_bar(window: tk.Misc) -> None:
    """Enable Windows 10/11 immersive dark mode on the native window title bar."""
    if os.name != "nt":
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        value = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


def _draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    fill: str,
    outline: str = "",
    width: int = 1,
) -> int:
    """Draw a smooth rounded rectangle on a Tkinter Canvas."""
    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(
        points,
        smooth=True,
        splinesteps=24,
        fill=fill,
        outline=outline,
        width=width if outline else 0,
    )


class PillButton(tk.Canvas):
    """Sleek Apple-style rounded pill button with hover, press, and disabled states."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Optional[Callable[[], None]] = None,
        variant: str = "secondary",
        width: int = 148,
        height: int = 36,
        radius: int = 18,
        font: tuple[str, int, str] = ("Segoe UI", 10, "bold"),
        bg_parent: str = BG_CARD,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=bg_parent,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._text = text
        self._command = command
        self._variant = variant
        self._btn_w = width
        self._btn_h = height
        self._r = radius
        self._font = font
        self._enabled = True
        self._hovered = False
        self._pressed = False

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._redraw()

    def set_text(self, text: str) -> None:
        self._text = text
        self._redraw()

    def set_variant(self, variant: str) -> None:
        self._variant = variant
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._redraw()

    def _colors(self) -> tuple[str, str, str]:
        if not self._enabled:
            return ("#1A1A1F", "#25252C", TEXT_MUTED)
        if self._variant == "primary":
            if self._pressed:
                return (ACCENT_ORANGE_PRESS, ACCENT_ORANGE_PRESS, "#0A0A0C")
            if self._hovered:
                return (ACCENT_ORANGE_HOVER, ACCENT_ORANGE_HOVER, "#0A0A0C")
            return (ACCENT_ORANGE, ACCENT_ORANGE, "#0A0A0C")
        if self._variant == "danger":
            if self._pressed:
                return ("#C9342B", "#C9342B", "#FFFFFF")
            if self._hovered:
                return (DANGER_RED_HOVER, DANGER_RED_HOVER, "#FFFFFF")
            return (DANGER_RED, DANGER_RED, "#FFFFFF")
        # secondary / ghost
        if self._pressed:
            return ("#282830", "#3A3A45", TEXT_PRIMARY)
        if self._hovered:
            return ("#23232A", "#383842", TEXT_PRIMARY)
        return (BG_ELEVATED, BORDER_SUBTLE, TEXT_PRIMARY)

    def _redraw(self) -> None:
        self.delete("all")
        fill, outline, fg = self._colors()
        _draw_rounded_rect(
            self,
            1,
            1,
            self._btn_w - 1,
            self._btn_h - 1,
            self._r,
            fill=fill,
            outline=outline,
            width=1,
        )
        self.create_text(
            self._btn_w / 2,
            self._btn_h / 2,
            text=self._text,
            fill=fg,
            font=self._font,
        )

    def _on_enter(self, _e: tk.Event) -> None:
        self._hovered = True
        self._redraw()

    def _on_leave(self, _e: tk.Event) -> None:
        self._hovered = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _e: tk.Event) -> None:
        if not self._enabled:
            return
        self._pressed = True
        self._redraw()

    def _on_release(self, e: tk.Event) -> None:
        if not self._enabled:
            return
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        if was_pressed and 0 <= e.x <= self._btn_w and 0 <= e.y <= self._btn_h:
            if self._command:
                self._command()


class ToggleChip(tk.Canvas):
    """Apple-inspired selectable pill chip backed by a tk.BooleanVar."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        variable: tk.BooleanVar,
        command: Optional[Callable[[], None]] = None,
        height: int = 30,
        bg_parent: str = BG_CARD,
    ) -> None:
        # Measure approximate width cleanly for Segoe UI 9pt
        est_width = max(92, len(text) * 7 + 34)
        super().__init__(
            parent,
            width=est_width,
            height=height,
            bg=bg_parent,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._text = text
        self._var = variable
        self._command = command
        self._chip_w = est_width
        self._chip_h = height
        self._hovered = False

        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<Button-1>", self._toggle)
        self._var.trace_add("write", lambda *_: self._redraw())
        self._redraw()

    def _set_hover(self, hovered: bool) -> None:
        self._hovered = hovered
        self._redraw()

    def _toggle(self, _e: tk.Event) -> None:
        self._var.set(not self._var.get())
        if self._command:
            self._command()

    def _redraw(self) -> None:
        self.delete("all")
        active = bool(self._var.get())
        if active:
            fill = "#2E1B0A" if not self._hovered else "#3A220D"
            outline = ACCENT_ORANGE
            dot_fill = ACCENT_ORANGE
            text_fg = ACCENT_ORANGE_TEXT
        else:
            fill = BG_ELEVATED if not self._hovered else "#25252C"
            outline = BORDER_SUBTLE
            dot_fill = "#4A4A54"
            text_fg = TEXT_SECONDARY

        _draw_rounded_rect(
            self,
            1,
            1,
            self._chip_w - 1,
            self._chip_h - 1,
            self._chip_h / 2,
            fill=fill,
            outline=outline,
            width=1,
        )
        cx = 14
        cy = self._chip_h / 2
        self.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=dot_fill, outline="")
        self.create_text(
            24,
            cy,
            text=self._text,
            anchor="w",
            fill=text_fg,
            font=("Segoe UI", 9, "bold" if active else "normal"),
        )
