"""Unit tests for persistent AppSettings, exclusions, and history log parsing."""

from pathlib import Path
import tempfile
import unittest

from cleaner.settings import AppSettings, load_settings, read_cleanup_history, save_settings
from cleaner.utils import format_bytes, parse_formatted_bytes


class TestSettingsAndHistory(unittest.TestCase):
    def test_settings_save_load_and_sanitization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "settings.json"
            s = AppSettings(
                theme="light",
                accent="orange",
                steam_path=r"D:\Steam",
                include_steam_cache=False,
                steam_crashdumps_only=True,
                include_launchers=False,
                include_anticheats=False,
                exclusions=[r"C:\Games\Keep", r"c:\games\keep", "  ", r"D:\Keep2"],
            )
            save_settings(s, cfg_path)
            loaded = load_settings(cfg_path)
            self.assertEqual(loaded.theme, "light")
            self.assertEqual(loaded.accent, "orange")
            self.assertEqual(loaded.steam_path, r"D:\Steam")
            self.assertFalse(loaded.include_steam_cache)
            self.assertTrue(loaded.steam_crashdumps_only)
            self.assertFalse(loaded.include_launchers)
            self.assertFalse(loaded.include_anticheats)
            # Case-insensitive deduplication
            self.assertEqual(len(loaded.exclusions), 2)

            bad = AppSettings.from_dict({"theme": "neon", "accent": "rainbow"})
            self.assertEqual(bad.theme, "system")
            self.assertEqual(bad.accent, "blue")

    def test_parse_formatted_bytes_roundtrip(self) -> None:
        self.assertEqual(parse_formatted_bytes(format_bytes(512)), 512)
        self.assertAlmostEqual(parse_formatted_bytes("2.50 МБ"), int(2.5 * 1024**2), delta=10)
        self.assertAlmostEqual(parse_formatted_bytes("1.25 ГБ"), int(1.25 * 1024**3), delta=100)

    def test_read_cleanup_history_aggregates_stats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "cleanup_history.log"
            log_file.write_text(
                "\n".join(
                    [
                        "[2026-12-01 10:00:00] [RECYCLE_BIN] Steam common (остатки игр) | 100.00 МБ | C:\\Steam\\OldGame",
                        "[2026-12-01 10:01:00] [PERMANENT] CrashDumps (дампы сбоев) | 50.00 МБ | C:\\Crash\\a.dmp",
                        "[2026-12-01 10:02:00] [REGISTRY] Реестр Windows (записи удаления) | 0 Б | HKLM\\...\\Steam App 570",
                        "[2026-12-01 10:03:00] [ERROR] C:\\Locked\\f.bin -> Отказано в доступе",
                    ]
                ),
                encoding="utf-8",
            )
            hist = read_cleanup_history([log_file])
            self.assertEqual(hist["total_deleted"], 3)
            self.assertEqual(hist["total_errors"], 1)
            self.assertAlmostEqual(hist["total_freed_bytes"], 150 * 1024**2, delta=1024)
            # Sorted newest first
            self.assertEqual(hist["entries"][0]["mode"], "ERROR")


if __name__ == "__main__":
    unittest.main()
