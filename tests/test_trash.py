"""Unit tests for safe deletion, path guards, contents-only cache cleanup, and registry safety."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cleaner.models import Category, Confidence, Finding
from cleaner.trash import (
    _strip_extended_prefix,
    delete_findings,
    delete_steam_uninstall_registry_key,
    format_hresult,
    is_safe_target_path,
    move_to_recycle_bin,
)


class TestTrashAndSafety(unittest.TestCase):
    def test_rejects_critical_or_root_paths(self) -> None:
        self.assertFalse(is_safe_target_path(Path("C:\\")))
        self.assertFalse(is_safe_target_path(Path("C:\\Windows")))
        self.assertFalse(is_safe_target_path(Path("\\\\?\\C:\\Windows")))
        self.assertFalse(is_safe_target_path(Path("C:\\Windows\\System32")))
        self.assertFalse(is_safe_target_path(Path("\\\\?\\C:\\Windows\\System32")))
        self.assertFalse(is_safe_target_path(Path.home()))
        self.assertFalse(is_safe_target_path(Path.home() / "Documents"))
        self.assertFalse(is_safe_target_path(Path("D:\\SteamLibrary\\steamapps")))
        self.assertFalse(is_safe_target_path(Path("D:\\SteamLibrary\\steamapps\\common")))
        self.assertFalse(is_safe_target_path(Path("D:\\SteamLibrary\\steamapps\\shadercache")))

    def test_dry_run_does_not_delete_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Steam" / "steamapps" / "common" / "OldGame"
            target.mkdir(parents=True)
            data_file = target / "big.pak"
            data_file.write_bytes(b"a" * 2048)

            finding = Finding(
                category=Category.COMMON_ORPHAN,
                title="OldGame",
                path=str(target),
                size_bytes=2048,
                confidence=Confidence.HIGH,
                reason="test",
            )
            result = delete_findings([finding], permanent=True, dry_run=True)
            self.assertEqual(len(result.deleted_items), 1)
            self.assertEqual(result.freed_bytes, 2048)
            self.assertTrue(data_file.exists())

    def test_permanent_delete_and_log_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Steam" / "steamapps" / "common" / "OldGame"
            target.mkdir(parents=True)
            (target / "file.bin").write_bytes(b"b" * 512)
            log_path = Path(tmp) / "cleanup_history.log"

            finding = Finding(
                category=Category.COMMON_ORPHAN,
                title="OldGame",
                path=str(target),
                size_bytes=512,
                confidence=Confidence.HIGH,
                reason="test",
            )
            result = delete_findings([finding], permanent=True, dry_run=False, log_path=log_path)
            self.assertEqual(len(result.deleted_items), 1)
            self.assertEqual(result.errors, [])
            self.assertFalse(target.exists())
            self.assertTrue(log_path.is_file())
            self.assertIn("PERMANENT", log_path.read_text(encoding="utf-8"))

    def test_default_delete_calls_recycle_bin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Steam" / "steamapps" / "common" / "OldGame"
            target.mkdir(parents=True)
            finding = Finding(
                category=Category.COMMON_ORPHAN,
                title="OldGame",
                path=str(target),
                size_bytes=100,
                confidence=Confidence.HIGH,
                reason="test",
            )
            with patch("cleaner.trash.move_to_recycle_bin", return_value=(True, "")) as mock_rb:
                result = delete_findings([finding], permanent=False, dry_run=False)
                mock_rb.assert_called_once()
                self.assertEqual(len(result.deleted_items), 1)
                self.assertEqual(result.errors, [])

    def test_contents_only_keeps_folder_and_skips_locked_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "CacheRoot" / "DXCache"
            cache_dir.mkdir(parents=True)
            free_file = cache_dir / "shader_old.bin"
            locked_file = cache_dir / "shader_in_use.bin"
            free_file.write_bytes(b"x" * 1024)
            locked_file.write_bytes(b"y" * 512)

            finding = Finding(
                category=Category.GPU_CACHE,
                title="DXCache",
                path=str(cache_dir),
                size_bytes=1536,
                confidence=Confidence.LOW,
                reason="cache",
                contents_only=True,
            )

            real_perm = __import__("cleaner.trash", fromlist=["delete_permanently"]).delete_permanently

            def fake_perm(p: Path) -> tuple[bool, str]:
                if p.name == "shader_in_use.bin":
                    return False, "locked"
                return real_perm(p)

            with patch("cleaner.trash.delete_permanently", side_effect=fake_perm):
                result = delete_findings([finding], permanent=True, dry_run=False)

            self.assertTrue(cache_dir.is_dir())
            self.assertFalse(free_file.exists())
            self.assertTrue(locked_file.exists())
            self.assertEqual(len(result.deleted_items), 1)
            self.assertEqual(result.freed_bytes, 1024)
            self.assertEqual(len(result.partial_items), 1)
            self.assertEqual(result.partial_items[0][2], 1)

    def test_registry_guard_rejects_invalid_keys(self) -> None:
        ok1, _ = delete_steam_uninstall_registry_key(r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run")
        ok2, _ = delete_steam_uninstall_registry_key(r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App notanumber")
        ok3, _ = delete_steam_uninstall_registry_key(r"HKCR\Software\Uninstall\Steam App 730")
        self.assertFalse(ok1)
        self.assertFalse(ok2)
        self.assertFalse(ok3)

    def test_format_hresult_and_extended_prefix_helpers(self) -> None:
        self.assertIn("администратора", format_hresult(-0x7FF8FFFB))  # 0x80070005 E_ACCESSDENIED
        self.assertIn("занят", format_hresult(0x80070020))
        self.assertIn("велик", format_hresult(0x80270031))
        self.assertEqual(_strip_extended_prefix(r"\\?\C:\Games\Old"), r"C:\Games\Old")
        self.assertEqual(_strip_extended_prefix(r"\\?\UNC\server\share\dir"), r"\\server\share\dir")

    def test_move_to_recycle_bin_missing_path_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "Steam" / "does_not_exist.bin"
            ok, err = move_to_recycle_bin(missing)
            self.assertTrue(ok)
            self.assertEqual(err, "")

    def test_move_to_recycle_bin_strips_extended_prefix_for_com(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deep = Path(tmp)
            for i in range(6):
                deep = deep / f"long_steam_folder_segment_{i:02d}_abcdefghijkl"
            deep_ext = "\\\\?\\" + str(deep.resolve())
            import os
            os.makedirs(deep_ext)
            target_file = Path(deep_ext) / "orphan.bin"
            with open(str(target_file), "wb") as f:
                f.write(b"z" * 16)
            plain_str = _strip_extended_prefix(str(target_file))
            self.assertGreater(len(plain_str), 260)
            self.assertTrue(is_safe_target_path(target_file))

            captured: list[str] = []

            def fake_com(p: str, allow_permanent_fallback: bool = False) -> tuple[bool, str]:
                captured.append(p)
                self.assertFalse(allow_permanent_fallback)
                os.unlink("\\\\?\\" + p)
                return True, ""

            with patch("cleaner.trash._recycle_via_ifileoperation_on_current_thread", side_effect=fake_com):
                ok, err = move_to_recycle_bin(target_file)
            self.assertTrue(ok, err)
            self.assertEqual(len(captured), 1)
            self.assertFalse(captured[0].startswith("\\\\?\\"))
            self.assertGreater(len(captured[0]), 260)


if __name__ == "__main__":
    unittest.main()
