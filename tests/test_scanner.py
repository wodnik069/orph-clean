"""Unit tests for OrphCleanScanner using temporary mock Steam & profile directories."""

import os
from pathlib import Path
import struct
import tempfile
import threading
import time
import unittest

from cleaner.models import Category, Confidence, Finding, group_findings_by_game
from cleaner.scanner import OrphCleanScanner, read_minidump_main_module


def _write_bytes(path: Path, size: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def _write_mock_mdmp(path: Path, module_exe_path: str) -> None:
    """Build a minimal valid Windows MDMP minidump containing ModuleListStream (type 4)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header_size = 32
    dir_rva = header_size
    mod_list_rva = dir_rva + 12
    name_rva = mod_list_rva + 4 + 108

    # Exact 32-byte MINIDUMP_HEADER: Sig(4), Ver(4), NumStreams(4), StreamDirRva(4), CheckSum(4), Time(4), Flags(8)
    hdr = b"MDMP" + struct.pack("<IIIIIQ", 0xA793, 1, dir_rva, 0, 0, 0)
    directory = struct.pack("<III", 4, 4 + 108, mod_list_rva)
    mod_count = struct.pack("<I", 1)
    # MINIDUMP_MODULE: BaseOfImage(8), SizeOfImage(4), CheckSum(4), TimeDateStamp(4), ModuleNameRva(4), pad(84)
    mod_entry = struct.pack("<QIIII", 0x140000000, 0x1000, 0, 0, name_rva) + (b"\x00" * 84)
    utf16 = module_exe_path.encode("utf-16-le")
    minidump_str = struct.pack("<I", len(utf16)) + utf16 + b"\x00\x00"
    path.write_bytes(hdr + directory + mod_count + mod_entry + minidump_str)


class TestOrphCleanScanner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.steam_root = self.root / "Steam"
        self.lib2 = self.root / "D_SteamLibrary"
        self.profile_docs = self.root / "Profile" / "Documents"
        self.profile_my_games = self.profile_docs / "My Games"
        self.local_app = self.root / "Profile" / "AppData" / "Local"
        self.local_low = self.root / "Profile" / "AppData" / "LocalLow"
        self.roaming_app = self.root / "Profile" / "AppData" / "Roaming"
        self.program_data = self.root / "ProgramData"
        self.program_files = self.root / "ProgramFiles"
        self.program_files_x86 = self.root / "ProgramFilesX86"

        for d in (
            self.steam_root / "steamapps" / "common",
            self.lib2 / "steamapps" / "common",
            self.profile_my_games,
            self.local_app,
            self.local_low,
            self.roaming_app,
            self.program_data,
            self.program_files,
            self.program_files_x86,
        ):
            d.mkdir(parents=True, exist_ok=True)

        # libraryfolders.vdf pointing to both Steam and D_SteamLibrary
        vdf = (
            '"libraryfolders"\n{\n'
            f'  "0" {{ "path" "{str(self.steam_root).replace(chr(92), chr(92)*2)}" }}\n'
            f'  "1" {{ "path" "{str(self.lib2).replace(chr(92), chr(92)*2)}" }}\n'
            '}\n'
        )
        (self.steam_root / "steamapps" / "libraryfolders.vdf").write_text(vdf, encoding="utf-8")

        # Installed game 100 in primary library
        (self.steam_root / "steamapps" / "appmanifest_100.acf").write_text(
            '"AppState"\n{\n  "appid" "100"\n  "name" "Active Game"\n  "installdir" "ActiveGame"\n  "StateFlags" "4"\n}\n',
            encoding="utf-8",
        )
        _write_bytes(self.steam_root / "steamapps" / "common" / "ActiveGame" / "game.exe", 1024)
        _write_bytes(self.steam_root / "steamapps" / "shadercache" / "100" / "cache.bin", 512)

        # Installed game 200 in secondary library (should protect its userdata in primary Steam!)
        (self.lib2 / "steamapps" / "appmanifest_200.acf").write_text(
            '"AppState"\n{\n  "appid" "200"\n  "name" "Second Drive Game"\n  "installdir" "SecondGame"\n  "StateFlags" "4"\n}\n',
            encoding="utf-8",
        )
        _write_bytes(self.lib2 / "steamapps" / "common" / "SecondGame" / "bin.dat", 1024)
        _write_bytes(self.steam_root / "userdata" / "12345" / "200" / "save.dat", 256)

        # Protected Steamworks Shared folder
        _write_bytes(
            self.steam_root / "steamapps" / "common" / "Steamworks Shared" / "vcredist.exe",
            2048,
        )

        # Protected AppID 228980 inside steamapps/temp (aged) must NOT be flagged
        temp_prot = self.steam_root / "steamapps" / "temp" / "228980"
        temp_prot.mkdir(parents=True, exist_ok=True)
        old_ts = time.time() - 3600
        os.utime(temp_prot, (old_ts, old_ts))

        # Orphans from uninstalled games
        _write_bytes(self.steam_root / "steamapps" / "common" / "DeadGame" / "mod.pak", 4096)
        _write_bytes(self.steam_root / "steamapps" / "shadercache" / "9999" / "dx.cache", 2048)
        _write_bytes(self.steam_root / "steamapps" / "workshop" / "content" / "9999" / "m.bin", 1024)
        _write_bytes(self.steam_root / "steamapps" / "workshop" / "appworkshop_9999.acf", 180)
        _write_bytes(self.steam_root / "steamapps" / "workshop" / "appworkshop_100.acf", 180)
        _write_bytes(self.steam_root / "steamapps" / "downloading" / "8888" / "part.tmp", 512)
        _write_bytes(self.steam_root / "userdata" / "12345" / "9999" / "remote.cfg", 300)

        # Steam client caches
        _write_bytes(self.local_app / "Steam" / "htmlcache" / "cache_01", 3000)
        _write_bytes(self.steam_root / "dumps" / "crash.dmp", 400)

        # Protected AppID 228980 in shadercache should NOT be flagged
        _write_bytes(self.steam_root / "steamapps" / "shadercache" / "228980" / "keep.bin", 100)

        # Windows profile leftovers (1-level & 2-level Publisher/Game) & protected folders
        _write_bytes(self.profile_my_games / "DeadGame" / "settings.ini", 128)
        _write_bytes(self.local_low / "IndieStudio" / "DeadGame" / "save.slot", 256)
        _write_bytes(self.profile_docs / "CD Projekt Red" / "Cyberpunk 2077" / "user.sav", 777)
        _write_bytes(self.local_app / "Microsoft" / "DeadGame" / "important.dat", 999)
        _write_bytes(self.local_app / "CrashDumps" / "game.exe.123.dmp", 600)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _make_scanner(self, exclusions: list[str] | None = None) -> OrphCleanScanner:
        return OrphCleanScanner(
            steam_root=self.steam_root,
            profile_roots=[self.profile_docs, self.profile_my_games, self.local_app, self.local_low],
            programdata_root=self.program_data,
            local_appdata_root=self.local_app,
            roaming_appdata_root=self.roaming_app,
            programfiles_root=self.program_files,
            programfiles_x86_root=self.program_files_x86,
            scan_registry=False,
            exclusions=exclusions,
        )

    def test_detects_orphans_and_protects_installed_and_system_dirs(self) -> None:
        scanner = self._make_scanner()
        findings = scanner.scan()
        paths = {Path(f.path).resolve() for f in findings}

        # Installed games and protected dirs must NOT appear
        self.assertNotIn((self.steam_root / "steamapps" / "common" / "ActiveGame").resolve(), paths)
        self.assertNotIn((self.steam_root / "steamapps" / "shadercache" / "100").resolve(), paths)
        self.assertNotIn((self.steam_root / "steamapps" / "workshop" / "appworkshop_100.acf").resolve(), paths)
        self.assertNotIn((self.lib2 / "steamapps" / "common" / "SecondGame").resolve(), paths)
        self.assertNotIn((self.steam_root / "userdata" / "12345" / "200").resolve(), paths)
        self.assertNotIn((self.steam_root / "steamapps" / "common" / "Steamworks Shared").resolve(), paths)
        self.assertNotIn((self.steam_root / "steamapps" / "shadercache" / "228980").resolve(), paths)
        self.assertNotIn((self.steam_root / "steamapps" / "temp" / "228980").resolve(), paths)
        self.assertNotIn((self.local_app / "Microsoft").resolve(), paths)
        # Never descend into protected vendor folder (Microsoft/DeadGame)
        self.assertNotIn((self.local_app / "Microsoft" / "DeadGame").resolve(), paths)

        # Orphaned items MUST appear (including 2-level Publisher/Game, workshop ACF, Steam cache)
        self.assertIn((self.steam_root / "steamapps" / "common" / "DeadGame").resolve(), paths)
        self.assertIn((self.steam_root / "steamapps" / "shadercache" / "9999").resolve(), paths)
        self.assertIn((self.steam_root / "steamapps" / "workshop" / "content" / "9999").resolve(), paths)
        self.assertIn((self.steam_root / "steamapps" / "workshop" / "appworkshop_9999.acf").resolve(), paths)
        self.assertIn((self.steam_root / "steamapps" / "downloading" / "8888").resolve(), paths)
        self.assertIn((self.steam_root / "userdata" / "12345" / "9999").resolve(), paths)
        self.assertIn((self.local_app / "CrashDumps" / "game.exe.123.dmp").resolve(), paths)
        self.assertIn((self.profile_my_games / "DeadGame").resolve(), paths)
        self.assertIn((self.local_low / "IndieStudio" / "DeadGame").resolve(), paths)
        self.assertIn((self.local_app / "Steam" / "htmlcache").resolve(), paths)
        self.assertIn((self.steam_root / "dumps").resolve(), paths)

        by_path = {Path(f.path).resolve(): f for f in findings}
        userdata_item = by_path[(self.steam_root / "userdata" / "12345" / "9999").resolve()]
        self.assertEqual(userdata_item.category, Category.USERDATA_ORPHAN)
        self.assertFalse(userdata_item.selected_by_default)
        self.assertEqual(userdata_item.confidence, Confidence.MEDIUM)

        profile_l2 = by_path[(self.local_low / "IndieStudio" / "DeadGame").resolve()]
        self.assertFalse(profile_l2.selected_by_default)

        htmlcache = by_path[(self.local_app / "Steam" / "htmlcache").resolve()]
        self.assertEqual(htmlcache.category, Category.STEAM_CACHE)
        self.assertTrue(htmlcache.contents_only)
        self.assertFalse(htmlcache.selected_by_default)

        dumps = by_path[(self.steam_root / "dumps").resolve()]
        self.assertTrue(dumps.selected_by_default)
        self.assertTrue(dumps.contents_only)

    def test_explicit_game_query_finds_nested_publisher_folder(self) -> None:
        scanner = self._make_scanner()
        findings = scanner.scan(game_query="Cyberpunk 2077")
        paths = {Path(f.path).resolve() for f in findings}
        self.assertIn((self.profile_docs / "CD Projekt Red" / "Cyberpunk 2077").resolve(), paths)

    def test_exclusions_filter_findings_and_track_count(self) -> None:
        excluded_path = str((self.steam_root / "steamapps" / "common" / "DeadGame").resolve())
        scanner = self._make_scanner(exclusions=[excluded_path])
        findings = scanner.scan()
        paths = {Path(f.path).resolve() for f in findings}
        self.assertNotIn(Path(excluded_path), paths)
        self.assertEqual(scanner.excluded_skipped_count, 1)

    def test_cancel_event_stops_scan(self) -> None:
        ev = threading.Event()
        ev.set()
        scanner = self._make_scanner()
        findings = scanner.scan(cancel_event=ev)
        self.assertTrue(scanner.cancelled)
        self.assertEqual(findings, [])

    def test_crashdumps_distinguish_steam_vs_third_party_and_filter(self) -> None:
        crash_dir = self.local_app / "CrashDumps"
        steam_client_dmp = crash_dir / "steamwebhelper.exe.101.dmp"
        _write_bytes(steam_client_dmp, 300)

        steam_game_dmp = crash_dir / "CrypticShipping.exe.202.dmp"
        game_exe = str(self.steam_root / "steamapps" / "common" / "ActiveGame" / "CrypticShipping.exe")
        _write_mock_mdmp(steam_game_dmp, game_exe)

        other_app_dmp = crash_dir / "ExampleTool.exe.303.dmp"
        other_exe = r"C:\Users\Test\AppData\Local\ExampleTool\ExampleTool.exe"
        _write_mock_mdmp(other_app_dmp, other_exe)

        self.assertEqual(read_minidump_main_module(steam_game_dmp), game_exe)
        self.assertEqual(read_minidump_main_module(other_app_dmp), other_exe)

        scanner = self._make_scanner()
        all_findings = scanner.scan(steam_crashdumps_only=False)
        by_path = {Path(f.path).resolve(): f for f in all_findings}

        f_client = by_path[steam_client_dmp.resolve()]
        self.assertTrue(f_client.is_steam_related)
        self.assertTrue(f_client.selected_by_default)
        self.assertEqual(f_client.confidence, Confidence.HIGH)

        f_game = by_path[steam_game_dmp.resolve()]
        self.assertTrue(f_game.is_steam_related)
        self.assertTrue(f_game.selected_by_default)
        self.assertEqual(f_game.source_exe, game_exe)

        f_other = by_path[other_app_dmp.resolve()]
        self.assertFalse(f_other.is_steam_related)
        self.assertFalse(f_other.selected_by_default)
        self.assertEqual(f_other.source_exe, other_exe)

        # Generic unverified dump from setUp is also marked non-Steam and deselected
        f_generic = by_path[(crash_dir / "game.exe.123.dmp").resolve()]
        self.assertFalse(f_generic.is_steam_related)
        self.assertFalse(f_generic.selected_by_default)

        # With steam_crashdumps_only=True, only Steam dumps remain
        only_steam = scanner.scan(steam_crashdumps_only=True)
        dump_paths = {Path(f.path).resolve() for f in only_steam if f.category == Category.CRASH_DUMPS}
        self.assertEqual(dump_paths, {steam_client_dmp.resolve(), steam_game_dmp.resolve()})

    def test_group_findings_by_game_unifies_categories_and_separates_system(self) -> None:
        items = [
            Finding(Category.COMMON_ORPHAN, "Until Dawn", r"C:\Steam\common\Until Dawn", 200, Confidence.HIGH, "", game_name="Until Dawn"),
            Finding(Category.USERDATA_ORPHAN, "Until Dawn™", r"C:\Steam\userdata\1\2172010", 50, Confidence.MEDIUM, "", app_id="2172010", game_name="Until Dawn™"),
            Finding(Category.PROFILE_LEFTOVER, "UntilDawn", r"C:\Users\U\AppData\Local\UntilDawn", 100, Confidence.MEDIUM, "", game_name="Until Dawn™"),
            Finding(Category.REGISTRY_ORPHAN, "Until Dawn™", r"HKLM\...\Steam App 2172010", 0, Confidence.HIGH, "", app_id="2172010", is_registry=True, game_name="Until Dawn™"),
            Finding(Category.REGISTRY_ORPHAN, "Portal", r"HKLM\...\Steam App 400", 0, Confidence.HIGH, "", app_id="400", is_registry=True, game_name="Portal"),
            Finding(Category.REGISTRY_ORPHAN, "Portal 2", r"HKLM\...\Steam App 620", 0, Confidence.HIGH, "", app_id="620", is_registry=True, game_name="Portal 2"),
            Finding(Category.GPU_CACHE, "NVIDIA DXCache", r"C:\Users\U\AppData\Local\NVIDIA\DXCache", 5000, Confidence.LOW, ""),
            Finding(Category.STEAM_CACHE, "htmlcache", r"C:\Users\U\AppData\Local\Steam\htmlcache", 1000, Confidence.LOW, ""),
        ]
        games, systems = group_findings_by_game(items)
        self.assertEqual(len(games), 3)
        by_name = {g.name: g for g in games}
        ud = by_name["Until Dawn™"]
        self.assertEqual(len(ud.items), 4)
        self.assertEqual(ud.total_bytes, 350)
        self.assertEqual(ud.app_id, "2172010")
        # Portal and Portal 2 must stay distinct
        self.assertIn("Portal", by_name)
        self.assertIn("Portal 2", by_name)
        # GPU & Steam caches are placed in separate system buckets
        self.assertEqual(len(systems), 2)
        self.assertEqual(sum(s.total_bytes for s in systems), 6000)

    def test_scans_other_launchers_and_anticheats_safely(self) -> None:
        # Epic Games NOT installed, with leftover EOS folder + 1 installed manifest + 1 orphaned game dir
        _write_bytes(self.local_app / "Epic Games" / "eos.log", 200)
        kept_epic = self.program_files / "Epic Games" / "KeptEpicGame"
        orphan_epic = self.program_files / "Epic Games" / "OldEpicGame"
        _write_bytes(kept_epic / "game.exe", 500)
        _write_bytes(orphan_epic / "leftover.pak", 800)
        mdir = self.program_data / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
        mdir.mkdir(parents=True, exist_ok=True)
        (mdir / "kept.item").write_text(
            f'{{"InstallLocation": "{str(kept_epic).replace(chr(92), chr(92)*2)}"}}',
            encoding="utf-8",
        )

        # EA App IS installed -> scan CEF cache (contents_only), preserve cookie.ini; plus legacy Origin
        _write_bytes(self.program_files / "Electronic Arts" / "EA Desktop" / "EA Desktop" / "EADesktop.exe", 100)
        ea_cef = self.local_app / "Electronic Arts" / "EA Desktop" / "CEF"
        _write_bytes(ea_cef / "cache.dat", 1024)
        _write_bytes(self.local_app / "Electronic Arts" / "EA Desktop" / "cookie.ini", 64)
        _write_bytes(self.local_app / "Origin" / "old.log", 128)

        # Ubisoft Connect IS installed -> scan cache only, never savegames
        _write_bytes(self.program_files_x86 / "Ubisoft" / "Ubisoft Game Launcher" / "UbisoftConnect.exe", 100)
        _write_bytes(self.local_app / "Ubisoft Game Launcher" / "cache" / "c.bin", 256)
        _write_bytes(self.local_app / "Ubisoft Game Launcher" / "savegames" / "1.sav", 512)

        # GOG Galaxy NOT installed -> leftover AppData
        _write_bytes(self.local_app / "GOG.com" / "Galaxy" / "config.json", 90)

        # BattlEye leftovers (pubg uninstalled, activegame installed!)
        _write_bytes(self.local_app / "BattlEye" / "pubg" / "be.bin", 300)
        _write_bytes(self.local_app / "BattlEye" / "activegame" / "keep.bin", 300)
        _write_bytes(self.program_files_x86 / "Common Files" / "BattlEye" / "BEService_pubg.exe", 400)

        # EasyAntiCheat present, no installed Steam game has EasyAntiCheat subdir -> flagged opt-in + admin
        _write_bytes(self.program_files_x86 / "EasyAntiCheat_EOS" / "EasyAntiCheat_EOS.exe", 700)

        scanner = self._make_scanner()
        findings = scanner.scan()
        by_path = {Path(f.path).resolve(): f for f in findings}

        # Launchers verified
        self.assertNotIn(kept_epic.resolve(), by_path)
        self.assertIn(orphan_epic.resolve(), by_path)
        self.assertEqual(by_path[orphan_epic.resolve()].category, Category.LAUNCHER_LEFTOVER)
        self.assertEqual(by_path[orphan_epic.resolve()].game_name, "OldEpicGame")
        self.assertIn(ea_cef.resolve(), by_path)
        self.assertTrue(by_path[ea_cef.resolve()].contents_only)
        self.assertNotIn((self.local_app / "Electronic Arts" / "EA Desktop").resolve(), by_path)
        self.assertIn((self.local_app / "Origin").resolve(), by_path)
        self.assertIn((self.local_app / "Ubisoft Game Launcher" / "cache").resolve(), by_path)
        self.assertNotIn((self.local_app / "Ubisoft Game Launcher" / "savegames").resolve(), by_path)
        self.assertIn((self.local_app / "GOG.com" / "Galaxy").resolve(), by_path)

        # Anti-cheats verified
        be_pubg = by_path[(self.local_app / "BattlEye" / "pubg").resolve()]
        self.assertEqual(be_pubg.category, Category.ANTICHEAT_LEFTOVER)
        self.assertEqual(be_pubg.game_name, "PUBG: BATTLEGROUNDS")
        self.assertFalse(be_pubg.selected_by_default)
        self.assertNotIn((self.local_app / "BattlEye" / "activegame").resolve(), by_path)

        be_svc = by_path[(self.program_files_x86 / "Common Files" / "BattlEye" / "BEService_pubg.exe").resolve()]
        self.assertTrue(be_svc.requires_admin)
        self.assertFalse(be_svc.selected_by_default)

        eac = by_path[(self.program_files_x86 / "EasyAntiCheat_EOS").resolve()]
        self.assertTrue(eac.requires_admin)
        self.assertFalse(eac.selected_by_default)

        # If an installed Steam game uses EasyAntiCheat, protect EAC automatically!
        (self.steam_root / "steamapps" / "common" / "ActiveGame" / "EasyAntiCheat").mkdir(parents=True, exist_ok=True)
        findings2 = scanner.scan()
        paths2 = {Path(f.path).resolve() for f in findings2}
        self.assertNotIn((self.program_files_x86 / "EasyAntiCheat_EOS").resolve(), paths2)


if __name__ == "__main__":
    unittest.main()
