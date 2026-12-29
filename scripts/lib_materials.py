#!/usr/bin/env python3
"""Procedural PBR texture generator, Vietnamese signage atlas, and Blender 5.2 material/lighting setup."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import bpy
import numpy as np
from mathutils import Euler
from PIL import Image, ImageDraw, ImageFont

TEXTURES_DIR = Path(__file__).resolve().parents[1] / "models" / "textures"

FONT_SANS_CANDIDATES = [
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/gnu-free/FreeSansBold.ttf",
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    "/usr/share/fonts/noto/NotoSans-Bold.ttf",
]
FONT_SERIF_CANDIDATES = [
    "/usr/share/fonts/gnu-free/FreeSerifBold.ttf",
    "/usr/share/fonts/dejavu-serif-fonts/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
]


def _pick_font_path(candidates: list[str]) -> str:
    for p in candidates:
        if Path(p).is_file():
            return p
    raise FileNotFoundError(f"No Unicode font found in {candidates}")


def _load_font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    path = _pick_font_path(FONT_SERIF_CANDIDATES if serif else FONT_SANS_CANDIDATES)
    return ImageFont.truetype(path, size)


def _fit_font(draw: ImageDraw.ImageDraw, text: str, max_w: int, start_size: int, min_size: int = 12, serif: bool = False) -> ImageFont.FreeTypeFont:
    size = start_size
    while size >= min_size:
        font = _load_font(size, serif=serif)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_w:
            return font
        size -= 2
    return _load_font(min_size, serif=serif)


def _tileable_fbm(rng: np.random.Generator, size: int, sigmas: list[tuple[float, float]]) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    freqs = np.fft.fftfreq(size)
    fy, fx = np.meshgrid(freqs, freqs, indexing="ij")
    r2 = fx * fx + fy * fy
    for sigma, weight in sigmas:
        white = rng.standard_normal((size, size)).astype(np.float32)
        spectrum = np.fft.fft2(white)
        filt = np.exp(-2.0 * (math.pi ** 2) * r2 * (sigma ** 2))
        layer = np.fft.ifft2(spectrum * filt).real
        std = float(np.std(layer)) or 1.0
        acc += (layer / std) * weight
    acc -= float(np.min(acc))
    hi = float(np.max(acc)) or 1.0
    return acc / hi


def _save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> Path:
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode=mode)
    img.save(path, format="PNG", optimize=True)
    return path


def _save_gray(norm: np.ndarray, path: Path) -> Path:
    return _save_png(norm * 255.0, path, mode="L")


def _tint_rgb(base_rgb: tuple[float, float, float], mod: np.ndarray, strength: float = 0.22) -> np.ndarray:
    centered = (mod - 0.5) * 2.0 * strength
    out = np.empty((*mod.shape, 3), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.clip(base_rgb[c] * (1.0 + centered), 0.0, 1.0) * 255.0
    return out


def _generate_surface_textures(rng: np.random.Generator, out_dir: Path) -> dict[str, Path]:
    sz = 512
    paths: dict[str, Path] = {}
    yy, xx = np.meshgrid(np.linspace(0.0, 1.0, sz, endpoint=False), np.linspace(0.0, 1.0, sz, endpoint=False), indexing="ij")

    stucco = _tileable_fbm(rng, sz, [(14.0, 0.45), (5.0, 0.35), (1.8, 0.20)])
    paths["stucco_plaster"] = _save_png(_tint_rgb((0.96, 0.96, 0.95), stucco, 0.08), out_dir / "stucco_plaster.png")
    paths["stucco_bump"] = _save_gray(stucco, out_dir / "stucco_bump.png")

    rows = 16
    cols = 8
    ry = yy * rows
    row_idx = np.floor(ry).astype(np.int32)
    fy = ry - row_idx
    rx = (xx * cols + (row_idx % 2) * 0.5) % cols
    col_idx = np.floor(rx).astype(np.int32)
    fx = rx - col_idx
    mortar = ((fy < 0.08) | (fy > 0.95) | (fx < 0.04) | (fx > 0.97)).astype(np.float32)
    brick_hash = rng.uniform(0.84, 1.08, size=(rows, cols)).astype(np.float32)
    brick_var = brick_hash[row_idx % rows, col_idx % cols]
    fine = _tileable_fbm(rng, sz, [(3.5, 0.6), (1.2, 0.4)])
    brick_h = np.clip((1.0 - mortar) * (0.75 + 0.25 * fine) + mortar * 0.12, 0.0, 1.0)
    brick_rgb = np.empty((sz, sz, 3), dtype=np.float32)
    for c, base in enumerate((0.92, 0.72, 0.62)):
        body = base * brick_var * (0.90 + 0.18 * fine)
        mort_c = (0.78, 0.75, 0.70)[c]
        brick_rgb[..., c] = (body * (1.0 - mortar) + mort_c * mortar) * 255.0
    paths["terracotta_brick"] = _save_png(brick_rgb, out_dir / "terracotta_brick.png")
    paths["terracotta_bump"] = _save_gray(brick_h, out_dir / "terracotta_bump.png")

    slate_rows = 16
    slate_cols = 12
    sry = yy * slate_rows
    srow = np.floor(sry).astype(np.int32)
    sfy = sry - srow
    srx = (xx * slate_cols + (srow % 2) * 0.5) % slate_cols
    scol = np.floor(srx).astype(np.int32)
    sfx = srx - scol
    seam = ((sfy < 0.06) | (sfx < 0.035)).astype(np.float32)
    slate_var = rng.uniform(0.80, 1.06, size=(slate_rows, slate_cols)).astype(np.float32)[srow % slate_rows, scol % slate_cols]
    slate_noise = _tileable_fbm(rng, sz, [(8.0, 0.5), (2.0, 0.5)])
    slate_h = np.clip((1.0 - seam) * (0.45 + 0.35 * (1.0 - sfy) + 0.20 * slate_noise), 0.0, 1.0)
    slate_rgb = _tint_rgb((0.78, 0.74, 0.68), np.clip(slate_var * (0.86 + 0.18 * slate_noise) * (1.0 - 0.38 * seam), 0.0, 1.0), 0.22)
    paths["mansard_slate"] = _save_png(slate_rgb, out_dir / "mansard_slate.png")
    paths["mansard_bump"] = _save_gray(slate_h, out_dir / "mansard_bump.png")

    tile_ribs = 18
    tile_courses = 10
    rib_wave = 0.5 + 0.5 * np.cos(2.0 * math.pi * xx * tile_ribs)
    course_f = (yy * tile_courses) % 1.0
    course_idx = np.floor(yy * tile_courses).astype(np.int32)
    course_var = rng.uniform(0.86, 1.06, size=(tile_courses, tile_ribs)).astype(np.float32)[
        course_idx % tile_courses, np.floor(xx * tile_ribs).astype(np.int32) % tile_ribs
    ]
    lip = (course_f < 0.08).astype(np.float32)
    clay_h = np.clip(rib_wave * 0.65 + (1.0 - course_f) * 0.35 - lip * 0.25, 0.0, 1.0)
    clay_fine = _tileable_fbm(rng, sz, [(4.0, 0.6), (1.5, 0.4)])
    clay_rgb = np.empty((sz, sz, 3), dtype=np.float32)
    for c, base in enumerate((0.98, 0.54, 0.44)):
        shade = (0.76 + 0.24 * clay_h) * course_var * (0.92 + 0.14 * clay_fine) * (1.0 - 0.24 * lip)
        clay_rgb[..., c] = np.clip(base * shade, 0.0, 1.0) * 255.0
    paths["colonial_clay_tile"] = _save_png(clay_rgb, out_dir / "colonial_clay_tile.png")
    paths["colonial_clay_bump"] = _save_gray(clay_h, out_dir / "colonial_clay_bump.png")

    corr_wave = 0.5 + 0.5 * np.sin(2.0 * math.pi * xx * 24.0)
    corr_noise = _tileable_fbm(rng, sz, [(12.0, 0.6), (2.5, 0.4)])
    corr_h = np.clip(corr_wave * 0.88 + corr_noise * 0.12, 0.0, 1.0)
    corr_rgb = _tint_rgb((0.92, 0.94, 0.96), corr_h, 0.16)
    paths["corrugated_metal"] = _save_png(corr_rgb, out_dir / "corrugated_metal.png")
    paths["corrugated_bump"] = _save_gray(corr_h, out_dir / "corrugated_bump.png")

    paver_n = 8
    pfy = (yy * paver_n) % 1.0
    pfx = (xx * paver_n) % 1.0
    p_row = np.floor(yy * paver_n).astype(np.int32)
    p_col = np.floor(xx * paver_n).astype(np.int32)
    p_joint = ((pfy < 0.035) | (pfy > 0.98) | (pfx < 0.035) | (pfx > 0.98)).astype(np.float32)
    p_var = rng.uniform(0.91, 1.05, size=(paver_n, paver_n)).astype(np.float32)[p_row % paver_n, p_col % paver_n]
    speck = (rng.random((sz, sz)) > 0.92).astype(np.float32) * rng.uniform(-0.18, 0.14, size=(sz, sz)).astype(np.float32)
    t_noise = _tileable_fbm(rng, sz, [(10.0, 0.5), (2.2, 0.5)])
    t_val = np.clip(p_var * (0.93 + 0.10 * t_noise + speck) * (1.0 - 0.28 * p_joint), 0.0, 1.0)
    paths["saigon_terrazzo"] = _save_png(_tint_rgb((0.94, 0.93, 0.90), t_val, 0.16), out_dir / "saigon_terrazzo.png")
    paths["saigon_terrazzo_bump"] = _save_gray(np.clip((1.0 - p_joint) * (0.65 + 0.35 * t_noise), 0.0, 1.0), out_dir / "saigon_terrazzo_bump.png")

    asphalt = _tileable_fbm(rng, sz, [(18.0, 0.45), (3.0, 0.30), (0.9, 0.25)])
    grit = rng.uniform(-0.08, 0.08, size=(sz, sz)).astype(np.float32)
    asphalt_h = np.clip(asphalt * 0.85 + 0.1 + grit, 0.0, 1.0)
    paths["asphalt_road"] = _save_png(_tint_rgb((0.86, 0.86, 0.88), asphalt_h, 0.24), out_dir / "asphalt_road.png")
    paths["asphalt_bump"] = _save_gray(asphalt_h, out_dir / "asphalt_bump.png")

    gran_macro = _tileable_fbm(rng, sz, [(12.0, 0.5), (3.0, 0.5)])
    gran_speck = rng.uniform(-0.18, 0.18, size=(sz, sz)).astype(np.float32)
    gran_h = np.clip(0.55 + (gran_macro - 0.5) * 0.5 + gran_speck, 0.0, 1.0)
    paths["granite_stone"] = _save_png(_tint_rgb((0.92, 0.91, 0.89), gran_h, 0.20), out_dir / "granite_stone.png")
    paths["granite_bump"] = _save_gray(gran_h, out_dir / "granite_bump.png")

    conc = _tileable_fbm(rng, sz, [(20.0, 0.55), (5.0, 0.25), (1.5, 0.20)])
    exp_joint = (((yy * 4.0) % 1.0 < 0.014) | ((xx * 4.0) % 1.0 < 0.014)).astype(np.float32)
    conc_val = np.clip((0.90 + 0.14 * conc) * (1.0 - 0.24 * exp_joint), 0.0, 1.0)
    paths["concrete_slab"] = _save_png(_tint_rgb((0.94, 0.94, 0.94), conc_val, 0.14), out_dir / "concrete_slab.png")

    court = _tileable_fbm(rng, sz, [(16.0, 0.45), (3.5, 0.30), (1.0, 0.25)])
    paths["court_blue_acrylic"] = _save_png(_tint_rgb((0.92, 0.95, 1.0), court, 0.14), out_dir / "court_blue_acrylic.png")

    wood_grain = _tileable_fbm(rng, sz, [(24.0, 0.4), (3.0, 0.6)])
    wood_rings = 0.5 + 0.5 * np.sin(2.0 * math.pi * (yy * 14.0 + wood_grain * 0.65))
    slat_gap = ((yy * 8.0) % 1.0 < 0.06).astype(np.float32)
    wood_val = np.clip((0.78 + 0.22 * wood_rings) * (1.0 - 0.42 * slat_gap), 0.0, 1.0)
    paths["wood_slats"] = _save_png(_tint_rgb((0.96, 0.88, 0.78), wood_val, 0.22), out_dir / "wood_slats.png")

    grass_a = _tileable_fbm(rng, sz, [(14.0, 0.45), (4.0, 0.35), (1.1, 0.20)])
    grass_rgb = np.empty((sz, sz, 3), dtype=np.float32)
    grass_rgb[..., 0] = np.clip(0.70 + 0.26 * grass_a, 0.0, 1.0) * 255.0
    grass_rgb[..., 1] = np.clip(0.84 + 0.16 * grass_a, 0.0, 1.0) * 255.0
    grass_rgb[..., 2] = np.clip(0.62 + 0.18 * grass_a, 0.0, 1.0) * 255.0
    paths["grass_foliage"] = _save_png(grass_rgb, out_dir / "grass_foliage.png")

    bb = Image.new("RGB", (sz, sz), (218, 92, 34))
    draw = ImageDraw.Draw(bb)
    cell = sz // 8
    for r in range(8):
        for c in range(8):
            x0, y0 = c * cell, r * cell
            x1, y1 = x0 + cell, y0 + cell
            draw.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], fill=(228, 102, 42), outline=(168, 60, 20), width=2)
            mx, my = (x0 + x1) // 2, (y0 + y1) // 2
            pad = int(cell * 0.20)
            draw.ellipse([x0 + pad, y0 + pad, x1 - pad, y1 - pad], fill=(54, 34, 28), outline=(190, 76, 26), width=3)
            draw.polygon([(mx, y0 + 6), (x1 - 6, my), (mx, y1 - 6), (x0 + 6, my)], outline=(244, 128, 62), width=3)
            draw.ellipse([mx - 8, my - 8, mx + 8, my + 8], fill=(228, 102, 42))
    bb_path = out_dir / "breeze_block_orange.png"
    bb.save(bb_path, format="PNG", optimize=True)
    paths["breeze_block_orange"] = bb_path

    paths["sanh_a_compass_medallion"] = _generate_compass_medallion(out_dir / "sanh_a_compass_medallion.png")
    return paths


def _generate_compass_medallion(path: Path) -> Path:
    sz = 1024
    cx = cy = sz // 2
    img = Image.new("RGB", (sz, sz), (232, 224, 206))
    draw = ImageDraw.Draw(img)

    draw.ellipse([24, 24, sz - 24, sz - 24], fill=(214, 198, 168), outline=(72, 52, 34), width=14)
    draw.ellipse([66, 66, sz - 66, sz - 66], fill=(238, 232, 218), outline=(146, 46, 36), width=12)
    draw.ellipse([120, 120, sz - 120, sz - 120], fill=(242, 238, 226), outline=(42, 66, 108), width=8)
    draw.ellipse([142, 142, sz - 142, sz - 142], outline=(182, 144, 62), width=5)

    for i in range(4):
        ang = math.radians(45 + i * 90)
        tip = (cx + 310 * math.cos(ang), cy + 310 * math.sin(ang))
        l_pt = (cx + 76 * math.cos(ang - 0.50), cy + 76 * math.sin(ang - 0.50))
        r_pt = (cx + 76 * math.cos(ang + 0.50), cy + 76 * math.sin(ang + 0.50))
        draw.polygon([(cx, cy), l_pt, tip], fill=(176, 134, 52))
        draw.polygon([(cx, cy), tip, r_pt], fill=(118, 84, 30))

    for i in range(4):
        ang = math.radians(i * 90 - 90)
        tip = (cx + 388 * math.cos(ang), cy + 388 * math.sin(ang))
        l_pt = (cx + 92 * math.cos(ang - 0.45), cy + 92 * math.sin(ang - 0.45))
        r_pt = (cx + 92 * math.cos(ang + 0.45), cy + 92 * math.sin(ang + 0.45))
        draw.polygon([(cx, cy), l_pt, tip], fill=(32, 64, 120))
        draw.polygon([(cx, cy), tip, r_pt], fill=(142, 34, 30))

    draw.ellipse([cx - 88, cy - 88, cx + 88, cy + 88], fill=(184, 146, 62), outline=(66, 48, 28), width=8)
    draw.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(242, 236, 222), outline=(32, 64, 120), width=5)
    font = _load_font(44, serif=True)
    for label, lx, ly in [("N", cx, 92), ("S", cx, sz - 92), ("E", sz - 92, cy), ("W", 92, cy)]:
        draw.text((lx, ly), label, fill=(38, 46, 64), font=font, anchor="mm")

    img.save(path, format="PNG", optimize=True)
    return path


def _make_banner(
    path: Path,
    size: tuple[int, int],
    bg: tuple[int, int, int],
    text: str,
    fg: tuple[int, int, int],
    border: tuple[int, int, int] | None = None,
    border_w: int = 8,
    serif: bool = False,
    subtext: str | None = None,
    sub_fg: tuple[int, int, int] | None = None,
) -> Path:
    w, h = size
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    if border is not None:
        draw.rectangle([border_w // 2, border_w // 2, w - border_w // 2 - 1, h - border_w // 2 - 1], outline=border, width=border_w)
    if subtext:
        f_main = _fit_font(draw, text, int(w * 0.90), int(h * 0.42), serif=serif)
        f_sub = _fit_font(draw, subtext, int(w * 0.88), int(h * 0.24), serif=False)
        draw.text((w // 2, int(h * 0.36)), text, fill=fg, font=f_main, anchor="mm")
        draw.text((w // 2, int(h * 0.72)), subtext, fill=sub_fg or fg, font=f_sub, anchor="mm")
    else:
        f_main = _fit_font(draw, text, int(w * 0.92), int(h * 0.56), serif=serif)
        draw.text((w // 2, h // 2), text, fill=fg, font=f_main, anchor="mm")
    img.save(path, format="PNG", optimize=True)
    return path


def _generate_signage_textures(out_dir: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}

    paths["sign_gate1_title"] = _make_banner(
        out_dir / "sign_gate1_title.png",
        (2048, 128),
        bg=(246, 240, 224),
        text="TRƯỜNG ĐẠI HỌC SƯ PHẠM THÀNH PHỐ HỒ CHÍ MINH",
        fg=(196, 142, 24),
        border=(208, 174, 88),
        border_w=4,
        serif=False,
    )

    vn = Image.new("RGB", (512, 320), (218, 37, 29))
    dv = ImageDraw.Draw(vn)
    cx_f, cy_f = 256.0, 160.0
    r_out, r_in = 84.0, 32.0
    star_pts = []
    for i in range(10):
        ang = math.radians(-90.0 + i * 36.0)
        r = r_out if i % 2 == 0 else r_in
        star_pts.append((cx_f + r * math.cos(ang), cy_f + r * math.sin(ang)))
    dv.polygon(star_pts, fill=(255, 255, 0))
    p_vn = out_dir / "sign_vietnam_flag.png"
    vn.save(p_vn, format="PNG", optimize=True)
    paths["sign_vietnam_flag"] = p_vn

    g2 = Image.new("RGB", (1024, 192), (18, 62, 138))
    d = ImageDraw.Draw(g2)
    d.rectangle([0, 0, 1024, 96], fill=(186, 32, 32))
    d.rectangle([0, 92, 1024, 100], fill=(244, 206, 68))
    d.rectangle([4, 4, 1019, 187], outline=(248, 248, 248), width=6)
    f_top = _fit_font(d, "TRƯỜNG TRUNG HỌC THỰC HÀNH", 920, 48, serif=False)
    f_bot = _fit_font(d, "ĐẠI HỌC SƯ PHẠM TP. HỒ CHÍ MINH", 900, 38, serif=False)
    d.text((512, 48), "TRƯỜNG TRUNG HỌC THỰC HÀNH", fill=(255, 255, 255), font=f_top, anchor="mm")
    d.text((512, 144), "ĐẠI HỌC SƯ PHẠM TP. HỒ CHÍ MINH", fill=(255, 246, 204), font=f_bot, anchor="mm")
    p = out_dir / "sign_gate2_thth.png"
    g2.save(p, format="PNG", optimize=True)
    paths["sign_gate2_thth"] = p

    paths["sign_bookshop"] = _make_banner(
        out_dir / "sign_bookshop.png",
        (1024, 160),
        bg=(16, 56, 124),
        text="TRUNG TÂM PHÁT HÀNH SÁCH & THIẾT BỊ GIÁO DỤC",
        fg=(255, 255, 255),
        border=(236, 194, 58),
        border_w=6,
    )

    paths["sign_canteen"] = _make_banner(
        out_dir / "sign_canteen.png",
        (640, 160),
        bg=(248, 198, 52),
        text="CĂN TIN",
        fg=(196, 28, 24),
        border=(196, 28, 24),
        border_w=10,
    )

    paths["sign_library"] = _make_banner(
        out_dir / "sign_library.png",
        (640, 160),
        bg=(18, 58, 128),
        text="THƯ VIỆN",
        fg=(255, 255, 255),
        border=(255, 255, 255),
        border_w=6,
    )

    paths["sign_baobab"] = _make_banner(
        out_dir / "sign_baobab.png",
        (768, 224),
        bg=(88, 42, 118),
        text="CÂY BAO BÁP (1993)",
        fg=(255, 255, 255),
        border=(238, 222, 248),
        border_w=8,
        subtext="ADANSONIA DIGITATA",
        sub_fg=(244, 218, 120),
    )

    paths["sign_221_nvc"] = _make_banner(
        out_dir / "sign_221_nvc.png",
        (1024, 192),
        bg=(18, 56, 124),
        text="ĐẠI HỌC SƯ PHẠM TP.HCM",
        fg=(255, 255, 255),
        border=(236, 196, 62),
        border_w=8,
        subtext="CỔNG 221 NGUYỄN VĂN CỪ",
        sub_fg=(252, 232, 146),
    )

    ilh = Image.new("RGB", (640, 224), (248, 249, 252))
    d = ImageDraw.Draw(ilh)
    d.rectangle([8, 8, 631, 215], outline=(24, 68, 142), width=10)
    f_ilh = _load_font(96, serif=False)
    d.text((120, 112), "I", fill=(18, 56, 124), font=f_ilh, anchor="mm")
    hx, hy = 220, 108
    d.ellipse([hx - 40, hy - 34, hx + 4, hy + 8], fill=(214, 34, 38))
    d.ellipse([hx - 4, hy - 34, hx + 40, hy + 8], fill=(214, 34, 38))
    d.polygon([(hx - 38, hy - 2), (hx + 38, hy - 2), (hx, hy + 46)], fill=(214, 34, 38))
    d.text((442, 112), "HCMUE", fill=(18, 56, 124), font=_load_font(86, serif=False), anchor="mm")
    p = out_dir / "sign_i_love_hcmue.png"
    ilh.save(p, format="PNG", optimize=True)
    paths["sign_i_love_hcmue"] = p

    paths["sign_toxic_plant"] = _make_banner(
        out_dir / "sign_toxic_plant.png",
        (640, 224),
        bg=(248, 206, 36),
        text="KHU VỰC THÍ NGHIỆM",
        fg=(182, 24, 22),
        border=(182, 24, 22),
        border_w=12,
        subtext="CÂY CÓ ĐỘC",
        sub_fg=(28, 24, 20),
    )

    maj = Image.new("RGB", (768, 512), (242, 246, 252))
    d = ImageDraw.Draw(maj)
    d.rectangle([0, 0, 768, 86], fill=(18, 58, 130))
    d.rectangle([8, 8, 759, 503], outline=(18, 58, 130), width=8)
    f_hdr = _fit_font(d, "CÁC NGÀNH ĐÀO TẠO - HCMUE", 700, 38)
    d.text((384, 44), "CÁC NGÀNH ĐÀO TẠO - HCMUE", fill=(255, 255, 255), font=f_hdr, anchor="mm")
    for r in range(6):
        y = 104 + r * 64
        d.line([(28, y), (740, y)], fill=(196, 208, 226), width=3)
        for c in range(3):
            x0 = 36 + c * 238
            d.rectangle([x0, y + 12, x0 + 20, y + 32], fill=(24, 88, 176) if (r + c) % 2 == 0 else (206, 68, 38))
            d.rectangle([x0 + 30, y + 16, x0 + 200, y + 28], fill=(132, 148, 172))
    p = out_dir / "sign_majors_36.png"
    maj.save(p, format="PNG", optimize=True)
    paths["sign_majors_36"] = p

    letter_styles = {
        "a": ((244, 240, 230), (168, 36, 30), (168, 128, 38)),
        "b": ((18, 58, 128), (255, 255, 255), (236, 198, 66)),
        "c": ((18, 66, 134), (255, 255, 255), (218, 96, 44)),
        "h": ((246, 248, 250), (22, 62, 126), (22, 62, 126)),
        "j": ((246, 242, 226), (146, 42, 32), (186, 142, 52)),
    }
    for ch, (bg, fg, brd) in letter_styles.items():
        paths[f"sign_letter_{ch}"] = _make_banner(
            out_dir / f"sign_letter_{ch}.png",
            (256, 256),
            bg=bg,
            text=ch.upper(),
            fg=fg,
            border=brd,
            border_w=12,
            serif=(ch in ("a", "j")),
        )

    pep = Image.new("RGB", (320, 512), (16, 62, 152))
    d = ImageDraw.Draw(pep)
    d.rectangle([10, 10, 309, 501], outline=(240, 244, 252), width=6)
    d.rectangle([20, 22, 300, 96], fill=(208, 32, 42))
    d.text((160, 59), "PEPSI", fill=(255, 255, 255), font=_load_font(54), anchor="mm")
    d.rectangle([28, 114, 292, 356], fill=(224, 238, 250), outline=(44, 72, 116), width=5)
    can_colors = [(22, 84, 182), (206, 36, 42), (32, 148, 72), (236, 154, 28), (64, 178, 214)]
    for row in range(4):
        sy = 132 + row * 54
        d.rectangle([34, sy + 36, 286, sy + 44], fill=(82, 96, 118))
        for col in range(6):
            sx = 40 + col * 41
            cc = can_colors[(row + col) % len(can_colors)]
            d.rectangle([sx, sy, sx + 29, sy + 35], fill=cc, outline=(242, 244, 248), width=1)
    d.rectangle([52, 388, 268, 462], fill=(22, 28, 38), outline=(170, 184, 206), width=4)
    d.text((160, 425), "NƯỚC NGỌT", fill=(198, 218, 244), font=_load_font(22), anchor="mm")
    p = out_dir / "sign_pepsi_front.png"
    pep.save(p, format="PNG", optimize=True)
    paths["sign_pepsi_front"] = p

    paths["sign_led_thth_j"] = _make_banner(
        out_dir / "sign_led_thth_j.png",
        (1024, 128),
        bg=(16, 12, 14),
        text="TRƯỜNG TRUNG HỌC THỰC HÀNH ĐHSP TP.HCM",
        fg=(255, 58, 42),
        border=(52, 32, 32),
        border_w=6,
    )

    return paths


def generate_all_textures(out_dir: Path = TEXTURES_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(280)
    paths = _generate_surface_textures(rng, out_dir)
    paths.update(_generate_signage_textures(out_dir))
    return paths


def _load_image_cached(path: Path, non_color: bool = False) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return img


def _is_glass_material(name: str) -> bool:
    lname = name.lower()
    return any(tok in lname for tok in ("glass", "rotunda", "window", "polycarb", "poly_cyan", "canopy_glass"))


def _select_surface_preset(name: str) -> tuple[str, str | None, float, float]:
    lname = name.lower()
    if "asphalt" in lname or "campus_drive" in lname:
        return ("asphalt_road", "asphalt_bump", 0.30, 0.28)
    if "sidewalk" in lname:
        return ("saigon_terrazzo", "saigon_terrazzo_bump", 0.62, 0.22)
    if "canteen_patio" in lname:
        return ("saigon_terrazzo", "saigon_terrazzo_bump", 0.72, 0.20)
    if "marble" in lname or "granite" in lname or "stone_bench" in lname:
        return ("granite_stone", "granite_bump", 0.55, 0.14)
    if "court_blue" in lname:
        return ("court_blue_acrylic", None, 0.45, 0.0)
    if "grass" in lname or "foliage" in lname or "vine" in lname:
        return ("grass_foliage", None, 0.55, 0.0)
    if "terracotta" in lname and "roof" not in lname:
        return ("terracotta_brick", "terracotta_bump", 0.65, 0.26)
    if "red_runner" in lname:
        return ("terracotta_brick", "terracotta_bump", 0.75, 0.18)
    if "mansard" in lname:
        return ("mansard_slate", "mansard_bump", 0.50, 0.32)
    if "colonial_red_tile" in lname or ("roof_terracotta_tile" in lname):
        return ("colonial_clay_tile", "colonial_clay_bump", 0.58, 0.35)
    if "steel_green" in lname or "shed_blue" in lname or "ribbed" in lname:
        return ("corrugated_metal", "corrugated_bump", 0.60, 0.28)
    if "orange_lattice" in lname:
        return ("breeze_block_orange", None, 0.72, 0.0)
    if "wood" in lname or "bark" in lname:
        return ("wood_slats", None, 0.55, 0.0)
    if "concrete" in lname or "slab" in lname:
        return ("concrete_slab", "stucco_bump", 0.32, 0.16)
    return ("stucco_plaster", "stucco_bump", 0.42, 0.14)


def _clear_and_init_bsdf(mat: bpy.types.Material) -> tuple[bpy.types.NodeTree, bpy.types.Node, bpy.types.Node]:
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf, out


def _add_tex_coord_mapping(nt: bpy.types.NodeTree, uv_scale: float) -> bpy.types.Node:
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-780, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-560, 0)
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    return mp


def _make_sign_material(name: str, img_path: Path, roughness: float = 0.42, emission_strength: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.diffuse_color = (0.95, 0.95, 0.95, 1.0)
    mat.roughness = roughness
    nt, bsdf, _ = _clear_and_init_bsdf(mat)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-180, 80)
    tex.image = _load_image_cached(img_path, non_color=False)
    tex.extension = "CLIP"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if emission_strength > 0.0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _make_solid_material(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float,
    metallic: float = 0.0,
    coat_weight: float = 0.0,
    ior: float = 1.45,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.diffuse_color = rgba
    mat.roughness = roughness
    mat.metallic = metallic
    _, bsdf, _ = _clear_and_init_bsdf(mat)
    bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Alpha"].default_value = rgba[3]
    bsdf.inputs["IOR"].default_value = ior
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    return mat


def build_pbr_materials(
    mat_specs: dict[str, dict[str, Any]],
    tex_paths: dict[str, Path] | None = None,
) -> dict[str, bpy.types.Material]:
    if tex_paths is None:
        tex_paths = generate_all_textures()

    mats: dict[str, bpy.types.Material] = {}
    for name, cfg in mat_specs.items():
        rgba = cfg["rgba"]
        roughness = float(cfg.get("roughness", 0.75))
        metallic = float(cfg.get("metallic", 0.0))

        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
        mat.diffuse_color = (rgba[0], rgba[1], rgba[2], rgba[3])
        mat.roughness = roughness
        mat.metallic = metallic
        nt, bsdf, _ = _clear_and_init_bsdf(mat)

        if _is_glass_material(name):
            sky_tint = (
                rgba[0] * 0.72,
                rgba[1] * 0.80,
                rgba[2] * 0.90,
                1.0,
            )
            bsdf.inputs["Base Color"].default_value = sky_tint
            bsdf.inputs["Roughness"].default_value = max(0.05, min(0.11, roughness))
            bsdf.inputs["Metallic"].default_value = max(0.24, min(0.40, metallic + 0.12))
            bsdf.inputs["IOR"].default_value = 1.52
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.82
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.35
            bsdf.inputs["Alpha"].default_value = min(0.88, max(0.45, float(rgba[3])))
            mats[name] = mat
            continue

        albedo_key, bump_key, uv_scale, bump_strength = _select_surface_preset(name)
        mp = _add_tex_coord_mapping(nt, uv_scale)

        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.location = (-320, 120)
        tex_node.image = _load_image_cached(tex_paths[albedo_key], non_color=False)
        nt.links.new(mp.outputs["Vector"], tex_node.inputs["Vector"])

        if albedo_key == "breeze_block_orange":
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.location = (-20, 120)
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 0.78
            mix.inputs["A"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
            nt.links.new(tex_node.outputs["Color"], mix.inputs["B"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

        if bump_key and bump_key in tex_paths and bump_strength > 0.0:
            bump_tex = nt.nodes.new("ShaderNodeTexImage")
            bump_tex.location = (-320, -180)
            bump_tex.image = _load_image_cached(tex_paths[bump_key], non_color=True)
            nt.links.new(mp.outputs["Vector"], bump_tex.inputs["Vector"])

            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (0, -180)
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.03
            nt.links.new(bump_tex.outputs["Color"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = float(rgba[3])
        mats[name] = mat

    sign_keys = [
        "sign_gate1_title",
        "sign_vietnam_flag",
        "sign_gate2_thth",
        "sign_bookshop",
        "sign_canteen",
        "sign_library",
        "sign_baobab",
        "sign_221_nvc",
        "sign_i_love_hcmue",
        "sign_toxic_plant",
        "sign_majors_36",
        "sign_letter_a",
        "sign_letter_b",
        "sign_letter_c",
        "sign_letter_h",
        "sign_letter_j",
    ]
    for key in sign_keys:
        if key in tex_paths:
            mats[f"mat_{key}"] = _make_sign_material(f"mat_{key}", tex_paths[key], roughness=0.40)

    if "sanh_a_compass_medallion" in tex_paths:
        mats["mat_sanh_a_compass"] = _make_sign_material("mat_sanh_a_compass", tex_paths["sanh_a_compass_medallion"], roughness=0.28)
    if "sign_pepsi_front" in tex_paths:
        mats["mat_pepsi_front"] = _make_sign_material("mat_pepsi_front", tex_paths["sign_pepsi_front"], roughness=0.26, emission_strength=0.45)
    if "sign_led_thth_j" in tex_paths:
        mats["mat_led_thth_j"] = _make_sign_material("mat_led_thth_j", tex_paths["sign_led_thth_j"], roughness=0.20, emission_strength=2.2)

    mats["mat_chrome_inox"] = _make_solid_material("mat_chrome_inox", (0.86, 0.88, 0.91, 1.0), roughness=0.16, metallic=0.95)
    mats["mat_rubber_tire"] = _make_solid_material("mat_rubber_tire", (0.09, 0.09, 0.10, 1.0), roughness=0.88, metallic=0.0)
    mats["mat_headlight_glass"] = _make_solid_material("mat_headlight_glass", (0.96, 0.97, 0.90, 0.85), roughness=0.10, metallic=0.0, coat_weight=0.5, ior=1.52)
    mats["mat_taillight_red"] = _make_solid_material("mat_taillight_red", (0.82, 0.08, 0.08, 0.92), roughness=0.14, metallic=0.0, coat_weight=0.45, ior=1.50)
    mats["mat_bougainvillea"] = _make_solid_material("mat_bougainvillea", (0.84, 0.16, 0.48, 1.0), roughness=0.76, metallic=0.0)
    mats["mat_moto_blue"] = _make_solid_material("mat_moto_blue", (0.10, 0.30, 0.74, 1.0), roughness=0.26, metallic=0.25, coat_weight=0.45)
    mats["mat_moto_white"] = _make_solid_material("mat_moto_white", (0.94, 0.94, 0.95, 1.0), roughness=0.24, metallic=0.08, coat_weight=0.45)
    mats["mat_moto_red"] = _make_solid_material("mat_moto_red", (0.76, 0.12, 0.12, 1.0), roughness=0.26, metallic=0.22, coat_weight=0.45)
    mats["mat_moto_black"] = _make_solid_material("mat_moto_black", (0.10, 0.11, 0.13, 1.0), roughness=0.30, metallic=0.20, coat_weight=0.35)
    mats["mat_moto_silver"] = _make_solid_material("mat_moto_silver", (0.74, 0.77, 0.80, 1.0), roughness=0.24, metallic=0.70, coat_weight=0.35)
    return mats


def setup_saigon_lighting(scene: bpy.types.Scene, col: bpy.types.Collection) -> None:
    existing_sun = bpy.data.objects.get("Sun_Saigon_Morning")
    if existing_sun is not None:
        bpy.data.objects.remove(existing_sun, do_unlink=True)

    sun_data = bpy.data.lights.new(name="Sun_Saigon_Morning", type="SUN")
    sun_data.energy = 2.4
    sun_data.color = (1.0, 0.95, 0.88)
    sun_data.angle = math.radians(1.8)
    sun_obj = bpy.data.objects.new("Sun_Saigon_Morning", sun_data)
    sun_obj.location = (180.0, -70.0, 145.0)
    sun_obj.rotation_euler = Euler((math.radians(46.0), math.radians(16.0), math.radians(-30.0)), "XYZ")
    col.objects.link(sun_obj)

    world = bpy.data.worlds.get("HCMUE_Saigon_Sky") or bpy.data.worlds.new("HCMUE_Saigon_Sky")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (520, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (280, 0)
    bg.inputs["Strength"].default_value = 0.56

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-460, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-260, 0)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-20, 0)
    elems = ramp.color_ramp.elements
    elems[0].position = 0.0
    elems[0].color = (0.64, 0.78, 0.92, 1.0)
    elems[1].position = 0.42
    elems[1].color = (0.24, 0.50, 0.86, 1.0)
    e_hor = ramp.color_ramp.elements.new(0.06)
    e_hor.color = (0.76, 0.86, 0.97, 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    interior_lights = [
        ("Area_SanhA_Lobby", (76.5, 32.0, 17.6), (16.0, 11.0), 650.0, (1.0, 0.96, 0.90)),
        ("Area_SanhB_West", (56.0, 79.0, 3.82), (14.0, 9.0), 480.0, (1.0, 0.97, 0.92)),
        ("Area_SanhB_Core", (72.0, 79.5, 3.82), (14.0, 9.0), 620.0, (1.0, 0.97, 0.92)),
        ("Area_SanhB_East", (83.0, 77.0, 3.82), (12.0, 8.0), 460.0, (1.0, 0.97, 0.92)),
        ("Area_CanteenC_Hall", (132.0, 53.5, 3.72), (14.0, 10.0), 480.0, (1.0, 0.95, 0.88)),
        ("Area_GymTDTT_W", (135.86, 124.31, 7.55), (10.0, 10.0), 1250.0, (1.0, 0.97, 0.93)),
        ("Area_GymTDTT_E", (147.23, 124.06, 7.55), (10.0, 10.0), 1250.0, (1.0, 0.97, 0.93)),
    ]
    for lname, loc, (sx, sy), energy, color in interior_lights:
        old = bpy.data.objects.get(lname)
        if old is not None:
            bpy.data.objects.remove(old, do_unlink=True)
        ldata = bpy.data.lights.new(name=lname, type="AREA")
        ldata.shape = "RECTANGLE"
        ldata.size = sx
        ldata.size_y = sy
        ldata.energy = energy
        ldata.color = color
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = loc
        lobj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        col.objects.link(lobj)


def configure_eevee(scene: bpy.types.Scene) -> None:
    scene.render.engine = "BLENDER_EEVEE"
    eevee = scene.eevee
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = 32
    if hasattr(eevee, "use_shadows"):
        eevee.use_shadows = True
    if hasattr(eevee, "shadow_ray_count"):
        eevee.shadow_ray_count = 2
    if hasattr(eevee, "use_raytracing"):
        eevee.use_raytracing = False
    scene.view_settings.exposure = -0.48
    scene.view_settings.gamma = 1.0


def configure_cycles(scene: bpy.types.Scene, samples: int = 48) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 6
    if hasattr(scene.cycles, "use_denoising"):
        scene.cycles.use_denoising = True
    scene.view_settings.exposure = -0.65
    scene.view_settings.gamma = 1.0
