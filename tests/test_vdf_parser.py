"""Unit tests for the Valve KeyValues text (.vdf/.acf) and binary appinfo.vdf parser."""

from pathlib import Path
import struct
import tempfile
import unittest

from cleaner.vdf_parser import (
    parse_appinfo_vdf_bytes,
    parse_appinfo_vdf_names,
    parse_vdf,
)


def _pack_bvdf_str_v27(key: bytes, val: bytes) -> bytes:
    return b"\x01" + key + b"\x00" + val + b"\x00"


def _build_appinfo_v27_v28(magic: int, apps: list[tuple[int, str]]) -> bytes:
    out = bytearray(struct.pack("<II", magic, 1))
    extra_sha = b"\x00" * 20 if magic == 0x07564428 else b""
    for app_id, name in apps:
        bvdf = (
            b"\x00appinfo\x00"
            + b"\x02appid\x00" + struct.pack("<i", app_id)
            + b"\x00common\x00"
            + _pack_bvdf_str_v27(b"type", b"Game")
            + _pack_bvdf_str_v27(b"name", name.encode("utf-8"))
            + b"\x08"  # end common
            + b"\x00depots\x00\x07size\x00" + struct.pack("<Q", 999999) + b"\x08"
            + b"\x08"  # end appinfo
            + b"\x08"  # end root
        )
        meta = struct.pack("<IIQ", 2, 1700000000, 0) + (b"\x00" * 20) + struct.pack("<I", 42) + extra_sha
        payload = meta + bvdf
        out.extend(struct.pack("<II", app_id, len(payload)))
        out.extend(payload)
    out.extend(struct.pack("<I", 0))
    return bytes(out)


def _build_appinfo_v29(apps: list[tuple[int, str]]) -> bytes:
    strings = [b"appinfo", b"appid", b"common", b"type", b"name", b"depots", b"branches"]
    idx = {s: i for i, s in enumerate(strings)}
    body = bytearray()
    for app_id, name in apps:
        bvdf = (
            b"\x00" + struct.pack("<I", idx[b"appinfo"])
            + b"\x02" + struct.pack("<I", idx[b"appid"]) + struct.pack("<i", app_id)
            + b"\x00" + struct.pack("<I", idx[b"common"])
            + b"\x01" + struct.pack("<I", idx[b"type"]) + b"Game\x00"
            + b"\x01" + struct.pack("<I", idx[b"name"]) + name.encode("utf-8") + b"\x00"
            + b"\x08"
            + b"\x00" + struct.pack("<I", idx[b"depots"])
            + b"\x08"
            + b"\x08"
            + b"\x08"
        )
        meta = struct.pack("<IIQ", 2, 1700000000, 0) + (b"\x00" * 20) + struct.pack("<I", 7) + (b"\x00" * 20)
        payload = meta + bvdf
        body.extend(struct.pack("<II", app_id, len(payload)))
        body.extend(payload)
    body.extend(struct.pack("<I", 0))
    str_offset = 16 + len(body)
    header = struct.pack("<IIQ", 0x07564429, 1, str_offset)
    str_table = struct.pack("<I", len(strings)) + b"\x00".join(strings) + b"\x00"
    return header + bytes(body) + str_table


class TestVdfParser(unittest.TestCase):
    def test_parses_modern_libraryfolders_vdf(self) -> None:
        raw = r"""
        // Steam library configuration
        "libraryfolders"
        {
            "0"
            {
                "path"      "C:\\Program Files (x86)\\Steam"
                "label"     ""
                "apps"
                {
                    "730"   "35000000000"
                    "570"   "42000000000"
                }
            }
            "1"
            {
                "path"      "D:\\SteamLibrary"
                "apps"
                {
                    "1091500"   "75000000000"
                }
            }
        }
        """
        parsed = parse_vdf(raw)
        libs = parsed["libraryfolders"]
        self.assertEqual(libs["0"]["path"], r"C:\Program Files (x86)\Steam")
        self.assertIn("730", libs["0"]["apps"])
        self.assertEqual(libs["1"]["path"], r"D:\SteamLibrary")
        self.assertIn("1091500", libs["1"]["apps"])

    def test_parses_appmanifest_acf_with_escaped_quotes(self) -> None:
        raw = r"""
        "AppState"
        {
            "appid"     "1245620"
            "name"      "ELDEN RING \"Special\""
            "StateFlags"    "4"
            "installdir"    "ELDEN RING"
            "SizeOnDisk"    "52428800000"
        }
        """
        parsed = parse_vdf(raw)
        app = parsed["AppState"]
        self.assertEqual(app["appid"], "1245620")
        self.assertEqual(app["name"], 'ELDEN RING "Special"')
        self.assertEqual(app["installdir"], "ELDEN RING")
        self.assertEqual(app["StateFlags"], "4")

    def test_parses_binary_appinfo_v27_v28_and_v29(self) -> None:
        sample = [(400, "Portal"), (620, "Portal 2"), (292030, "The Witcher 3: Wild Hunt™")]
        for magic in (0x07564427, 0x07564428):
            raw = _build_appinfo_v27_v28(magic, sample)
            names = parse_appinfo_vdf_bytes(raw)
            self.assertEqual(names["400"], "Portal")
            self.assertEqual(names["620"], "Portal 2")
            self.assertEqual(names["292030"], "The Witcher 3: Wild Hunt™")

        raw_v29 = _build_appinfo_v29(sample)
        names_v29 = parse_appinfo_vdf_bytes(raw_v29)
        self.assertEqual(names_v29, {"400": "Portal", "620": "Portal 2", "292030": "The Witcher 3: Wild Hunt™"})

        # Selective target_app_ids filter
        subset = parse_appinfo_vdf_bytes(raw_v29, target_app_ids={"620"})
        self.assertEqual(subset, {"620": "Portal 2"})

    def test_binary_appinfo_file_cache_and_corrupt_input(self) -> None:
        self.assertEqual(parse_appinfo_vdf_bytes(b""), {})
        self.assertEqual(parse_appinfo_vdf_bytes(b"not a vdf file at all"), {})
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "appinfo.vdf"
            p.write_bytes(_build_appinfo_v29([(1203620, "Enshrouded")]))
            self.assertEqual(parse_appinfo_vdf_names(p), {"1203620": "Enshrouded"})
            # Second read hits mtime/size cache cleanly
            self.assertEqual(parse_appinfo_vdf_names(p), {"1203620": "Enshrouded"})


if __name__ == "__main__":
    unittest.main()
