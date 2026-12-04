"""Pure-Python parser for Valve KeyValues text (.vdf/.acf) and binary appinfo.vdf files."""

from __future__ import annotations

from pathlib import Path
import struct
from typing import Any, Optional

# Valve binary appinfo.vdf magic versions
_APPINFO_MAGIC_V27 = 0x07564427
_APPINFO_MAGIC_V28 = 0x07564428
_APPINFO_MAGIC_V29 = 0x07564429
_SUPPORTED_APPINFO_MAGICS = (_APPINFO_MAGIC_V27, _APPINFO_MAGIC_V28, _APPINFO_MAGIC_V29)

# Binary KeyValues (BVDF) value type tags
_BVDF_NONE = 0x00
_BVDF_STRING = 0x01
_BVDF_INT32 = 0x02
_BVDF_FLOAT32 = 0x03
_BVDF_POINTER = 0x04
_BVDF_WIDESTRING = 0x05
_BVDF_COLOR = 0x06
_BVDF_UINT64 = 0x07
_BVDF_END = 0x08
_BVDF_INT64 = 0x0A

# Fixed-width BVDF scalar payload sizes
_BVDF_FIXED_SIZES: dict[int, int] = {
    _BVDF_INT32: 4,
    _BVDF_FLOAT32: 4,
    _BVDF_POINTER: 4,
    _BVDF_COLOR: 4,
    _BVDF_UINT64: 8,
    _BVDF_INT64: 8,
}

# Lightweight mtime/size cache for repeated GUI scans of the same appinfo.vdf
_APPINFO_CACHE: tuple[str, int, int, dict[str, str]] | None = None


def parse_vdf(text: str) -> dict[str, Any]:
    """Parse Valve KeyValues text format into nested Python dictionaries.

    Supports comments (`//`), quoted strings with escape sequences (`\\`, `\"`),
    unquoted tokens, and nested `{ ... }` blocks. Duplicate keys at the same
    level are preserved by keeping the latest value or merging dicts.
    """
    tokens = _tokenize(text)
    pos = 0
    length = len(tokens)

    def parse_block() -> dict[str, Any]:
        nonlocal pos
        result: dict[str, Any] = {}
        while pos < length:
            token = tokens[pos]
            if token == "}":
                pos += 1
                return result
            if token == "{":
                # Unexpected opening brace without key; skip block safely.
                pos += 1
                parse_block()
                continue

            key = token
            pos += 1
            if pos >= length:
                break

            next_tok = tokens[pos]
            if next_tok == "{":
                pos += 1
                val = parse_block()
                if key in result and isinstance(result[key], dict) and isinstance(val, dict):
                    result[key].update(val)
                else:
                    result[key] = val
            elif next_tok == "}":
                # Malformed trailing key before closing brace.
                break
            else:
                result[key] = next_tok
                pos += 1
        return result

    return parse_block()


def parse_vdf_file(path: Path) -> dict[str, Any]:
    """Read and parse a .vdf or .acf file using UTF-8 with lenient fallback."""
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        content = path.read_text(encoding="cp1251", errors="replace")
    return parse_vdf(content)


def _tokenize(text: str) -> list[str]:
    """Tokenize Valve KeyValues text into strings and brace symbols."""
    tokens: list[str] = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]

        if ch.isspace():
            i += 1
            continue

        # Line comment //
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            newline = text.find("\n", i)
            if newline == -1:
                break
            i = newline + 1
            continue

        if ch in ("{", "}"):
            tokens.append(ch)
            i += 1
            continue

        if ch == '"':
            i += 1
            chars: list[str] = []
            while i < n:
                c = text[i]
                if c == "\\":
                    if i + 1 < n:
                        nxt = text[i + 1]
                        if nxt == "n":
                            chars.append("\n")
                        elif nxt == "t":
                            chars.append("\t")
                        else:
                            chars.append(nxt)
                        i += 2
                        continue
                if c == '"':
                    i += 1
                    break
                chars.append(c)
                i += 1
            tokens.append("".join(chars))
            continue

        # Unquoted token
        start = i
        while i < n and not text[i].isspace() and text[i] not in ('"', "{", "}"):
            if text[i] == "/" and i + 1 < n and text[i + 1] == "/":
                break
            i += 1
        tokens.append(text[start:i])

    return tokens


def _find_utf16le_nul(data: bytes, start: int, end: int) -> int:
    """Locate 2-byte aligned UTF-16LE NUL terminator within [start, end)."""
    pos = start
    limit = end - 1
    while pos < limit:
        if data[pos] == 0 and data[pos + 1] == 0:
            return pos
        pos += 2
    return -1


def _extract_common_name_bvdf(
    data: bytes,
    start: int,
    end: int,
    *,
    is_v29: bool,
    idx_appinfo: int = -1,
    idx_common: int = -1,
    idx_name: int = -1,
) -> Optional[str]:
    """Fast streaming scan of a single appinfo BVDF payload for `appinfo.common.name`.

    Exits immediately once `common.name` is read so the remaining ~99% of depot/branch
    metadata in each record is skipped untouched.
    """
    pos = start
    unpack_u32 = struct.unpack_from
    find_byte = data.find

    # Track whether each open nesting level is on the `appinfo -> common` path:
    # depth 0: top-level inside payload (expects key "appinfo" or directly "common")
    # state values: 0 = skip subtree, 1 = inside "appinfo", 2 = inside "common"
    stack: list[int] = []
    cur_state = 0
    top_level = True

    while pos < end:
        tag = data[pos]
        pos += 1

        if tag == _BVDF_END:
            if not stack:
                break
            cur_state = stack.pop()
            top_level = not stack
            continue

        # Read key (v29 uses 4-byte index into trailing string table; v27/v28 use C-string)
        if is_v29:
            if pos + 4 > end:
                return None
            key_idx = unpack_u32("<I", data, pos)[0]
            pos += 4
            key_bytes = b""
        else:
            nul = find_byte(0, pos, end)
            if nul == -1:
                return None
            key_bytes = data[pos:nul]
            pos = nul + 1
            key_idx = -1

        if tag == _BVDF_NONE:
            stack.append(cur_state)
            if top_level:
                if (is_v29 and key_idx == idx_appinfo) or (not is_v29 and key_bytes == b"appinfo"):
                    cur_state = 1
                elif (is_v29 and key_idx == idx_common) or (not is_v29 and key_bytes == b"common"):
                    cur_state = 2
                else:
                    cur_state = 0
                top_level = False
            elif cur_state == 1 and (
                (is_v29 and key_idx == idx_common) or (not is_v29 and key_bytes == b"common")
            ):
                cur_state = 2
            else:
                cur_state = 0
            continue

        if tag == _BVDF_STRING:
            nul = find_byte(0, pos, end)
            if nul == -1:
                return None
            if cur_state == 2 and (
                (is_v29 and key_idx == idx_name) or (not is_v29 and key_bytes == b"name")
            ):
                title = data[pos:nul].decode("utf-8", errors="replace").strip()
                return title or None
            pos = nul + 1
            continue

        fixed = _BVDF_FIXED_SIZES.get(tag)
        if fixed is not None:
            pos += fixed
            if pos > end:
                return None
            continue

        if tag == _BVDF_WIDESTRING:
            nul = _find_utf16le_nul(data, pos, end)
            if nul == -1:
                return None
            if cur_state == 2 and (
                (is_v29 and key_idx == idx_name) or (not is_v29 and key_bytes == b"name")
            ):
                title = data[pos:nul].decode("utf-16-le", errors="replace").strip()
                return title or None
            pos = nul + 2
            continue

        # Unknown / future BVDF type tag: safely stop scanning this single record.
        return None

    return None


def parse_appinfo_vdf_bytes(
    data: bytes,
    target_app_ids: Optional[set[str]] = None,
) -> dict[str, str]:
    """Parse Steam binary `appinfo.vdf` bytes (v27, v28, v29) into `{app_id: name}`.

    When `target_app_ids` is provided, only those numeric AppIDs have their BVDF payload
    scanned; all other records are skipped in O(1) via their declared byte size.
    """
    n = len(data)
    if n < 12:
        return {}

    magic, _universe = struct.unpack_from("<II", data, 0)
    if magic not in _SUPPORTED_APPINFO_MAGICS:
        return {}

    is_v29 = magic == _APPINFO_MAGIC_V29
    # Header bytes between `size` field and BVDF start:
    # info_state(4) + last_updated(4) + pics_token(8) + text_sha1(20) + change_num(4) = 40
    # v28/v29 add binary_sha1(20) = 60
    rec_meta_size = 40 if magic == _APPINFO_MAGIC_V27 else 60

    idx_appinfo = idx_common = idx_name = -1
    records_end = n

    if is_v29:
        if n < 16:
            return {}
        str_table_offset = struct.unpack_from("<Q", data, 8)[0]
        if str_table_offset < 16 or str_table_offset + 4 > n:
            return {}
        records_end = str_table_offset
        str_count = struct.unpack_from("<I", data, str_table_offset)[0]
        raw_strings = data[str_table_offset + 4:].split(b"\x00", str_count)
        table_len = min(str_count, len(raw_strings))
        for idx in range(table_len):
            token = raw_strings[idx]
            if token == b"appinfo" and idx_appinfo == -1:
                idx_appinfo = idx
            elif token == b"common" and idx_common == -1:
                idx_common = idx
            elif token == b"name" and idx_name == -1:
                idx_name = idx
            if idx_appinfo != -1 and idx_common != -1 and idx_name != -1:
                break
        if idx_common == -1 or idx_name == -1:
            return {}
        pos = 16
    else:
        pos = 8

    target_ints: Optional[set[int]] = None
    if target_app_ids is not None:
        target_ints = {int(aid) for aid in target_app_ids if aid.isdigit()}
        if not target_ints:
            return {}

    names: dict[str, str] = {}
    unpack_u32 = struct.unpack_from
    unpack_two = struct.Struct("<II").unpack_from

    while pos + 4 <= records_end:
        app_id_int = unpack_u32("<I", data, pos)[0]
        if app_id_int == 0:
            break
        if pos + 8 > records_end:
            break
        _, rec_size = unpack_two(data, pos)
        payload_anchor = pos + 8
        next_pos = payload_anchor + rec_size
        if next_pos > records_end or rec_size <= rec_meta_size:
            break

        if target_ints is None or app_id_int in target_ints:
            bvdf_start = payload_anchor + rec_meta_size
            title = _extract_common_name_bvdf(
                data,
                bvdf_start,
                next_pos,
                is_v29=is_v29,
                idx_appinfo=idx_appinfo,
                idx_common=idx_common,
                idx_name=idx_name,
            )
            if title:
                names[str(app_id_int)] = title
                if target_ints is not None and len(names) >= len(target_ints):
                    break

        pos = next_pos

    return names


def parse_appinfo_vdf_names(
    path: Path,
    target_app_ids: Optional[set[str]] = None,
) -> dict[str, str]:
    """Read and parse Steam's binary `appcache/appinfo.vdf` with mtime/size caching."""
    global _APPINFO_CACHE
    try:
        st = path.stat()
    except OSError:
        return {}

    if not path.is_file() or st.st_size < 12:
        return {}

    cache_key = str(path).lower()
    cached = _APPINFO_CACHE
    if (
        target_app_ids is None
        and cached is not None
        and cached[0] == cache_key
        and cached[1] == st.st_mtime_ns
        and cached[2] == st.st_size
    ):
        return dict(cached[3])

    try:
        raw = path.read_bytes()
    except OSError:
        return {}

    parsed = parse_appinfo_vdf_bytes(raw, target_app_ids=target_app_ids)
    if target_app_ids is None:
        _APPINFO_CACHE = (cache_key, st.st_mtime_ns, st.st_size, parsed)
        return dict(parsed)
    return parsed
