"""Pure-Python supersampled generator for the macOS-style squircle app icon (.ico and .png)."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import zlib


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def _clamp01(v: float) -> float:
    return 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else v)


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = _clamp01((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def _sample_pixel(nx: float, ny: float, px_size: float) -> tuple[float, float, float, float]:
    """Evaluate premultiplied RGBA (0..1) at normalized coords nx, ny in [-1, 1]."""
    # macOS Big Sur / Sequoia superellipse (n = 5.0)
    scale = 0.89
    ax = abs(nx) / scale
    ay = abs(ny) / scale
    # Avoid overflow/zero precision issues
    p = 5.0
    if ax > 1.25 or ay > 1.25:
        return (0.0, 0.0, 0.0, 0.0)

    r_se = (ax**p + ay**p) ** (1.0 / p)
    # Approximate Euclidean SDF to superellipse border
    grad_approx = max(0.001, (ax ** (2 * p - 2) + ay ** (2 * p - 2)) ** 0.5 * (r_se ** (1.0 - p)) / scale)
    sdf = (r_se - 1.0) / grad_approx

    aa = max(px_size * 1.15, 0.006)
    alpha = 1.0 - _smoothstep(-aa * 0.5, aa * 0.5, sdf)
    if alpha <= 0.001:
        return (0.0, 0.0, 0.0, 0.0)

    # Vertical gradient: Deep Space Black / Graphite Titanium (#2B2D35 -> #111217)
    ty = _clamp01((ny / scale + 1.0) * 0.5)
    bg_r = (42.0 * (1.0 - ty) + 15.0 * ty) / 255.0
    bg_g = (45.0 * (1.0 - ty) + 16.0 * ty) / 255.0
    bg_b = (56.0 * (1.0 - ty) + 22.0 * ty) / 255.0

    # Soft cool ambient radial glow behind emblem (top-left biased like macOS icons)
    glow_d = math.hypot(nx + 0.12, ny + 0.28)
    glow = math.exp(-glow_d * glow_d * 2.2) * 0.24
    bg_r += glow * 0.12
    bg_g += glow * 0.48
    bg_b += glow * 1.0

    # Bottom warm-indigo bounce light
    b_glow_d = math.hypot(nx - 0.18, ny - 0.52)
    b_glow = math.exp(-b_glow_d * b_glow_d * 3.0) * 0.12
    bg_r += b_glow * 0.35
    bg_g += b_glow * 0.28
    bg_b += b_glow * 0.90

    # Inner specular bevel highlight along the squircle rim (stronger at top)
    rim = _smoothstep(-0.045, -0.004, sdf) * (1.0 - _smoothstep(-0.004, 0.006, sdf))
    rim_strength = 0.28 * (1.0 - ty) + 0.07 * ty
    bg_r += rim * rim_strength
    bg_g += rim * rim_strength * 1.03
    bg_b += rim * rim_strength * 1.10

    r, g, b = bg_r, bg_g, bg_b

    # Subtle recessed dark track ring (like Apple Storage / Fitness rings)
    rad = math.hypot(nx, ny)
    ring_mid = 0.44
    ring_half_w = 0.098
    track_sdf = abs(rad - ring_mid) - ring_half_w
    track_cov = 1.0 - _smoothstep(-aa, aa, track_sdf)
    if track_cov > 0.0:
        r = r * (1.0 - track_cov * 0.35) + 0.03 * track_cov * 0.35
        g = g * (1.0 - track_cov * 0.35) + 0.04 * track_cov * 0.35
        b = b * (1.0 - track_cov * 0.35) + 0.06 * track_cov * 0.35
        # Subtle inner glass groove edge
        groove = _smoothstep(-0.02, 0.0, track_sdf) * (1.0 - _smoothstep(0.0, 0.018, track_sdf))
        r += groove * 0.08
        g += groove * 0.09
        b += groove * 0.12

    # Active luminous Apple Blue -> Cyan sweep arc with rounded caps (275 deg sweep)
    ang = math.atan2(ny, nx)  # -pi..pi, 0 is right, -pi/2 is top
    # Sweep clockwise from -130 deg to +145 deg (gap on left-top? Let's put clean gap at top-right -50..+15 deg)
    # Gap centered at -28 deg (-0.49 rad), half-width 36 deg (0.63 rad)
    start_a = math.radians(10.0)    # bottom-right
    end_a = math.radians(296.0)     # top-right (286 deg clockwise sweep)
    ang_pos = ang % (2.0 * math.pi)
    in_sweep = start_a <= ang_pos <= end_a

    # Distance to arc caps (rounded capsule ends)
    sx, sy = ring_mid * math.cos(start_a), ring_mid * math.sin(start_a)
    ex, ey = ring_mid * math.cos(end_a), ring_mid * math.sin(end_a)
    d_cap_s = math.hypot(nx - sx, ny - sy) - ring_half_w
    d_cap_e = math.hypot(nx - ex, ny - ey) - ring_half_w

    if in_sweep:
        arc_sdf = track_sdf
        t_arc = (ang_pos - start_a) / (end_a - start_a)
    else:
        arc_sdf = min(d_cap_s, d_cap_e)
        t_arc = 0.0 if d_cap_s < d_cap_e else 1.0

    # Soft halo glow around active arc
    if arc_sdf > -0.02 and arc_sdf < 0.24:
        halo = math.exp(-max(0.0, arc_sdf) * 14.0) * 0.22
        r += halo * 0.08
        g += halo * 0.56
        b += halo * 1.0

    arc_cov = 1.0 - _smoothstep(-aa, aa, arc_sdf)
    if arc_cov > 0.0:
        # Smooth gradient: Indigo (#5E5CE6) -> Apple Blue (#0A84FF) -> Sky Cyan (#5AC8FA)
        if t_arc < 0.5:
            u = t_arc * 2.0
            ar = (94 * (1 - u) + 10 * u) / 255.0
            ag = (92 * (1 - u) + 132 * u) / 255.0
            ab = (230 * (1 - u) + 255 * u) / 255.0
        else:
            u = (t_arc - 0.5) * 2.0
            ar = (10 * (1 - u) + 100 * u) / 255.0
            ag = (132 * (1 - u) + 210 * u) / 255.0
            ab = (255 * (1 - u) + 255 * u) / 255.0
        # Slight 3D cylindrical sheen across ring width
        sheen = _clamp01(1.0 - abs(rad - (ring_mid - 0.02)) / ring_half_w) * 0.16
        ar = _clamp01(ar + sheen)
        ag = _clamp01(ag + sheen)
        ab = _clamp01(ab + sheen)
        r = r * (1.0 - arc_cov) + ar * arc_cov
        g = g * (1.0 - arc_cov) + ag * arc_cov
        b = b * (1.0 - arc_cov) + ab * arc_cov

    # Four-point Apple-clean sparkle in the top-right arc gap (signals "clean / smart sweep")
    sp_cx, sp_cy = ring_mid * math.cos(math.radians(-27.0)), ring_mid * math.sin(math.radians(-27.0))
    sdx = abs(nx - sp_cx) / 0.14
    sdy = abs(ny - sp_cy) / 0.14
    if sdx < 1.3 and sdy < 1.3:
        sp_val = (sdx**0.58 + sdy**0.58) ** (1.0 / 0.58)
        sp_sdf = (sp_val - 1.0) * 0.055
        sp_cov = 1.0 - _smoothstep(-aa, aa, sp_sdf)
        if sp_cov > 0.0:
            r = r * (1.0 - sp_cov) + 0.94 * sp_cov
            g = g * (1.0 - sp_cov) + 0.97 * sp_cov
            b = b * (1.0 - sp_cov) + 1.00 * sp_cov

    # Minimal crisp central machined hub / core glyph (frosted white-silver glass)
    core_r = 0.165
    core_sdf = rad - core_r
    core_cov = 1.0 - _smoothstep(-aa, aa, core_sdf)
    if core_cov > 0.0:
        ct = _clamp01((ny + core_r) / (2.0 * core_r))
        cr = 0.96 * (1.0 - ct) + 0.78 * ct
        cg = 0.97 * (1.0 - ct) + 0.84 * ct
        cb = 1.00 * (1.0 - ct) + 0.94 * ct
        r = r * (1.0 - core_cov) + cr * core_cov
        g = g * (1.0 - core_cov) + cg * core_cov
        b = b * (1.0 - core_cov) + cb * core_cov

    return (_clamp01(r), _clamp01(g), _clamp01(b), _clamp01(alpha))


def _render_rgba(size: int) -> list[tuple[int, int, int, int]]:
    """Render top-down RGBA pixel list of the macOS squircle icon."""
    ss = 2 if size <= 64 else 1
    pixels: list[tuple[int, int, int, int]] = []
    inv_half = 2.0 / size
    px_size = inv_half

    for y in range(size):
        for x in range(size):
            if ss == 1:
                nx = (x + 0.5) * inv_half - 1.0
                ny = (y + 0.5) * inv_half - 1.0
                r, g, b, a = _sample_pixel(nx, ny, px_size)
            else:
                acc_r = acc_g = acc_b = acc_a = 0.0
                step = 1.0 / ss
                for sy in range(ss):
                    for sx in range(ss):
                        nx = (x + (sx + 0.5) * step) * inv_half - 1.0
                        ny = (y + (sy + 0.5) * step) * inv_half - 1.0
                        sr, sg, sb, sa = _sample_pixel(nx, ny, px_size * 0.65)
                        acc_r += sr * sa
                        acc_g += sg * sa
                        acc_b += sb * sa
                        acc_a += sa
                count = float(ss * ss)
                a = acc_a / count
                if a > 1e-4:
                    r = acc_r / acc_a
                    g = acc_g / acc_a
                    b = acc_b / acc_a
                else:
                    r = g = b = 0.0

            pixels.append((
                int(round(_clamp01(r) * 255)),
                int(round(_clamp01(g) * 255)),
                int(round(_clamp01(b) * 255)),
                int(round(_clamp01(a) * 255)),
            ))
    return pixels


def _encode_png(size: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Encode top-down RGBA pixels as an 8-bit RGBA PNG."""
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        row_start = y * size
        for r, g, b, a in pixels[row_start:row_start + size]:
            rows.extend((r, g, b, a))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _encode_ico_dib(size: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Encode top-down RGBA pixels as a standard Windows 32-bit BGRA ICO DIB (XOR + AND mask)."""
    xor_buf = bytearray()
    mask_stride = ((size + 31) // 32) * 4
    and_buf = bytearray(mask_stride * size)

    # Bottom-up row order required by Windows BITMAPINFOHEADER inside .ico
    for dst_row, y in enumerate(range(size - 1, -1, -1)):
        row_start = y * size
        mask_row_off = dst_row * mask_stride
        for x in range(size):
            r, g, b, a = pixels[row_start + x]
            xor_buf.extend((b, g, r, a))
            if a == 0:
                and_buf[mask_row_off + (x >> 3)] |= 0x80 >> (x & 7)

    bih = struct.pack(
        "<IiiHHIIiiII",
        40,                       # biSize
        size,                     # biWidth
        size * 2,                 # biHeight (XOR + AND)
        1,                        # biPlanes
        32,                       # biBitCount
        0,                        # biCompression (BI_RGB)
        len(xor_buf) + len(and_buf),
        0,
        0,
        0,
        0,
    )
    return bih + bytes(xor_buf) + bytes(and_buf)


def build_ico(output_path: Path, png_preview_path: Path | None = None) -> None:
    """Create a multi-resolution Windows .ico file (PNG for 256px, standard 32-bit BGRA DIB for <=128px)."""
    sizes = [256, 128, 64, 48, 32, 16]
    rendered = [(s, _render_rgba(s)) for s in sizes]
    images = [
        _encode_png(s, px) if s >= 256 else _encode_ico_dib(s, px)
        for s, px in rendered
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = bytearray()

    for size, img_data in zip(sizes, images):
        w_byte = 0 if size >= 256 else size
        h_byte = 0 if size >= 256 else size
        entries.extend(
            struct.pack(
                "<BBBBHHII",
                w_byte,
                h_byte,
                0,
                0,
                1,
                32,
                len(img_data),
                offset,
            )
        )
        offset += len(img_data)

    output_path.write_bytes(header + bytes(entries) + b"".join(images))
    if png_preview_path is not None:
        png_preview_path.parent.mkdir(parents=True, exist_ok=True)
        png_preview_path.write_bytes(images[0])


if __name__ == "__main__":
    assets = Path(__file__).resolve().parent / "assets"
    ico_target = assets / "app_icon.ico"
    png_target = assets / "app_icon.png"
    build_ico(ico_target, png_target)
    print(f"Generated {ico_target} ({ico_target.stat().st_size} bytes)")
    print(f"Generated {png_target} ({png_target.stat().st_size} bytes)")
