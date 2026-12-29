#!/usr/bin/env python3
"""Photo-scanned CC0 PBR material loader, Vietnamese signage atlas, and Saigon lighting setup."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import bpy
import numpy as np
from mathutils import Euler
from PIL import Image, ImageDraw, ImageFont

TEXTURES_DIR = Path(__file__).resolve().parents[1] / "models" / "textures"
PBR_DIR = TEXTURES_DIR / "pbr"

FONT_SANS_CANDIDATES = [
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/gnu-free/FreeSansBold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/noto/NotoSans-Bold.ttf",
]
FONT_SERIF_CANDIDATES = [
    "/usr/share/fonts/gnu-free/FreeSerifBold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
    "/usr/share/fonts/dejavu-serif-fonts/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

PBR_SET_NAMES = (
    "plaster_stucco",
    "concrete_weathered",
    "asphalt_road",
    "terrazzo_paver",
    "granite_marble",
    "clay_roof_tiles",
    "slate_roof",
    "corrugated_metal",
    "terracotta_brick",
    "wood_planks",
    "tree_bark_smooth",
    "tree_bark_rough",
    "foliage_grass",
)

PBR_TUNING: dict[str, dict[str, float]] = {
    "plaster_stucco": {"sat": 0.35, "val": 1.18, "mix": 0.72, "nor": 0.42, "r_spread": 0.14, "weather": 0.34},
    "concrete_weathered": {"sat": 0.25, "val": 1.65, "mix": 0.56, "nor": 0.55, "r_spread": 0.16, "weather": 0.36},
    "asphalt_road": {"sat": 0.35, "val": 1.35, "mix": 0.72, "nor": 0.65, "r_spread": 0.16, "weather": 0.32},
    "terrazzo_paver": {"sat": 0.35, "val": 1.25, "mix": 0.68, "nor": 0.50, "r_spread": 0.15, "weather": 0.26},
    "granite_marble": {"sat": 0.25, "val": 1.75, "mix": 0.52, "nor": 0.45, "r_spread": 0.18, "weather": 0.18},
    "clay_roof_tiles": {"sat": 0.90, "val": 1.45, "mix": 0.70, "nor": 0.80, "r_spread": 0.16, "weather": 0.28},
    "slate_roof": {"sat": 0.45, "val": 1.55, "mix": 0.68, "nor": 0.78, "r_spread": 0.18, "weather": 0.26},
    "corrugated_metal": {"sat": 0.30, "val": 1.22, "mix": 0.68, "nor": 0.68, "r_spread": 0.18, "weather": 0.20},
    "terracotta_brick": {"sat": 0.80, "val": 1.42, "mix": 0.68, "nor": 0.75, "r_spread": 0.15, "weather": 0.30},
    "wood_planks": {"sat": 0.65, "val": 1.32, "mix": 0.70, "nor": 0.62, "r_spread": 0.16, "weather": 0.22},
    "tree_bark_smooth": {"sat": 0.75, "val": 1.50, "mix": 0.74, "nor": 0.82, "r_spread": 0.14, "weather": 0.25},
    "tree_bark_rough": {"sat": 0.75, "val": 1.50, "mix": 0.74, "nor": 0.85, "r_spread": 0.14, "weather": 0.25},
    "foliage_grass": {"sat": 0.85, "val": 1.35, "mix": 0.72, "nor": 0.65, "r_spread": 0.15, "weather": 0.18},
}


def _pick_font_path(candidates: list[str]) -> str:
    for p in candidates:
        if Path(p).is_file():
            return p
    raise FileNotFoundError(f"No Unicode font found in {candidates}")


def _load_font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    path = _pick_font_path(FONT_SERIF_CANDIDATES if serif else FONT_SANS_CANDIDATES)
    return ImageFont.truetype(path, size)


def _fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_w: int,
    start_size: int,
    min_size: int = 12,
    serif: bool = False,
) -> ImageFont.FreeTypeFont:
    size = start_size
    while size >= min_size:
        font = _load_font(size, serif=serif)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_w:
            return font
        size -= 2
    return _load_font(min_size, serif=serif)


def _generate_interior_room_atlas(rng: np.random.Generator, path: Path) -> Path:
    sz = 1024
    grid = 4
    cell = sz // grid
    img = Image.new("RGB", (sz, sz), (28, 34, 38))
    draw = ImageDraw.Draw(img)

    wall_palettes = [
        (178, 174, 162),
        (156, 168, 164),
        (184, 172, 150),
        (142, 152, 158),
    ]
    light_colors = [
        (248, 250, 240),
        (255, 240, 206),
        (224, 242, 255),
    ]

    for row in range(grid):
        for col in range(grid):
            x0, y0 = col * cell, row * cell
            x1, y1 = x0 + cell, y0 + cell
            lit = rng.random() > 0.28
            dim = float(rng.uniform(0.68, 1.0)) if lit else float(rng.uniform(0.28, 0.46))
            base_w = wall_palettes[(row * grid + col) % len(wall_palettes)]

            ceil_h = int(cell * 0.22)
            floor_y = y0 + int(cell * 0.78)
            ceil_col = tuple(int(c * dim * 0.85) for c in (195, 198, 202))
            wall_col = tuple(int(c * dim) for c in base_w)
            floor_col = tuple(int(c * dim * 0.65) for c in (98, 94, 88))

            draw.rectangle([x0, y0, x1, y0 + ceil_h], fill=ceil_col)
            draw.rectangle([x0, y0 + ceil_h, x1, floor_y], fill=wall_col)
            draw.rectangle([x0, floor_y, x1, y1], fill=floor_col)

            for gx in range(x0 + 32, x1, 48):
                draw.line([(gx, y0), (gx, y0 + ceil_h)], fill=tuple(int(c * 0.82) for c in ceil_col), width=1)

            if lit:
                lc = light_colors[(row + col) % len(light_colors)]
                for lx0, lx1 in ((x0 + 28, x0 + cell // 2 - 12), (x0 + cell // 2 + 12, x1 - 28)):
                    draw.rectangle([lx0, y0 + 14, lx1, y0 + 26], fill=lc)
                    glow = tuple(min(255, int(c * 0.85)) for c in lc)
                    draw.rectangle([lx0 - 4, y0 + 26, lx1 + 4, y0 + 32], fill=glow)

            room_kind = (row * 3 + col) % 3
            if room_kind == 0:
                bx0, by0 = x0 + 36, y0 + ceil_h + 18
                bx1, by1 = x1 - 36, y0 + ceil_h + 74
                board_col = tuple(int(c * dim) for c in (42, 76, 58))
                frame_col = tuple(int(c * dim) for c in (122, 86, 52))
                draw.rectangle([bx0, by0, bx1, by1], fill=board_col, outline=frame_col, width=3)
            elif room_kind == 1:
                shelf_col = tuple(int(c * dim) for c in (96, 68, 44))
                sx0, sy0 = x0 + 20, y0 + ceil_h + 14
                sx1, sy1 = x0 + int(cell * 0.52), floor_y - 4
                draw.rectangle([sx0, sy0, sx1, sy1], fill=shelf_col)
                book_cols = [(146, 52, 46), (48, 84, 132), (176, 146, 64), (54, 112, 74), (192, 186, 174)]
                for sy in range(sy0 + 16, sy1 - 8, 22):
                    draw.rectangle([sx0 + 3, sy, sx1 - 3, sy + 4], fill=tuple(int(c * 0.7) for c in shelf_col))
                    bx = sx0 + 6
                    while bx < sx1 - 12:
                        bw = int(rng.integers(6, 14))
                        bc = tuple(int(c * dim) for c in book_cols[int(rng.integers(0, len(book_cols)))])
                        draw.rectangle([bx, sy - 14, min(bx + bw, sx1 - 5), sy], fill=bc)
                        bx += bw + 2
            else:
                cab_col = tuple(int(c * dim) for c in (118, 124, 130))
                draw.rectangle([x1 - 76, y0 + ceil_h + 26, x1 - 22, floor_y - 2], fill=cab_col, outline=(52, 56, 62), width=2)
                for dy in range(y0 + ceil_h + 48, floor_y - 10, 26):
                    draw.line([(x1 - 74, dy), (x1 - 24, dy)], fill=(64, 68, 74), width=2)

            desk_col = tuple(int(c * dim) for c in (128, 84, 48))
            leg_col = tuple(int(c * dim) for c in (42, 46, 52))
            for dk in range(2):
                dx0 = x0 + 22 + dk * 112
                dx1 = min(dx0 + 92, x1 - 18)
                dy_top = floor_y - 18
                draw.rectangle([dx0, dy_top, dx1, dy_top + 9], fill=desk_col)
                draw.rectangle([dx0 + 6, dy_top + 9, dx0 + 12, y1 - 8], fill=leg_col)
                draw.rectangle([dx1 - 12, dy_top + 9, dx1 - 6, y1 - 8], fill=leg_col)

            blind_side = (row + col) % 3
            blind_col = tuple(int(c * (0.72 + 0.25 * dim)) for c in (212, 214, 206))
            blind_shadow = tuple(int(c * 0.78) for c in blind_col)
            if blind_side == 0:
                bw = int(cell * rng.uniform(0.22, 0.42))
                for bx in range(x0, x0 + bw, 9):
                    draw.rectangle([bx, y0, bx + 6, y1], fill=blind_col)
                    draw.rectangle([bx + 6, y0, bx + 9, y1], fill=blind_shadow)
            elif blind_side == 1:
                bw = int(cell * rng.uniform(0.20, 0.38))
                for bx in range(x1 - bw, x1, 9):
                    draw.rectangle([bx, y0, bx + 6, y1], fill=blind_col)
                    draw.rectangle([bx + 6, y0, bx + 9, y1], fill=blind_shadow)
            else:
                bh = int(cell * rng.uniform(0.24, 0.44))
                for by in range(y0, y0 + bh, 8):
                    draw.rectangle([x0, by, x1, by + 5], fill=blind_col)
                    draw.rectangle([x0, by + 5, x1, by + 8], fill=blind_shadow)

            draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(24, 30, 34), width=5)

    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.meshgrid(np.linspace(0.0, 1.0, cell), np.linspace(0.0, 1.0, cell), indexing="ij")
    vig = 0.76 + 0.24 * np.sin(math.pi * xx) * np.sin(math.pi * yy)
    vig_full = np.tile(vig, (grid, grid))[..., None]
    arr = np.clip(arr * vig_full, 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGB").save(path, format="JPEG", quality=85, optimize=True)
    return path


def _generate_breeze_block(path: Path) -> Path:
    sz = 512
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
    bb.save(path, format="PNG", optimize=True)
    return path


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


def _collect_pbr_paths(pbr_dir: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for set_name in PBR_SET_NAMES:
        for channel in ("diff", "nor", "rough"):
            candidate = pbr_dir / f"{set_name}_{channel}.jpg"
            if candidate.is_file():
                paths[f"{set_name}_{channel}"] = candidate
    hdri = pbr_dir / "saigon_sky.hdr"
    if hdri.is_file():
        paths["saigon_sky_hdri"] = hdri
    return paths


def generate_all_textures(out_dir: Path = TEXTURES_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    pbr_dir = out_dir / "pbr"
    pbr_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(280)
    paths = _collect_pbr_paths(pbr_dir)
    paths["interior_room_atlas"] = _generate_interior_room_atlas(rng, pbr_dir / "interior_room_atlas.jpg")
    paths["breeze_block_orange"] = _generate_breeze_block(out_dir / "breeze_block_orange.png")
    paths["sanh_a_compass_medallion"] = _generate_compass_medallion(out_dir / "sanh_a_compass_medallion.png")
    paths.update(_generate_signage_textures(out_dir))
    return paths


def _load_image_cached(path: Path, non_color: bool = False) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    elif path.suffix.lower() not in (".hdr", ".exr"):
        img.colorspace_settings.name = "sRGB"
    return img


def _is_glass_material(name: str) -> bool:
    lname = name.lower()
    return any(tok in lname for tok in ("glass", "rotunda", "window", "polycarb", "poly_cyan", "canopy_glass"))


def _is_foliage_material(name: str) -> bool:
    lname = name.lower()
    return "foliage" in lname or "vine" in lname


def _select_pbr_set(name: str) -> tuple[str, float]:
    lname = name.lower()
    if "asphalt" in lname or "campus_drive" in lname or "court_line" in lname or "line_yellow" in lname:
        return ("asphalt_road", 0.30)
    if "sidewalk" in lname:
        return ("terrazzo_paver", 0.58)
    if "canteen_patio" in lname:
        return ("terrazzo_paver", 0.68)
    if "marble" in lname or "granite" in lname or "stone_bench" in lname:
        return ("granite_marble", 0.52)
    if "court_blue" in lname:
        return ("concrete_weathered", 0.42)
    if "grass" in lname:
        return ("foliage_grass", 0.55)
    if "terracotta" in lname and "roof" not in lname:
        return ("terracotta_brick", 0.62)
    if "red_runner" in lname:
        return ("terracotta_brick", 0.72)
    if "mansard" in lname:
        return ("slate_roof", 0.48)
    if "colonial_red_tile" in lname or "roof_terracotta_tile" in lname:
        return ("clay_roof_tiles", 0.56)
    if "steel_green" in lname or "shed_blue" in lname or "ribbed" in lname:
        return ("corrugated_metal", 0.58)
    if "orange_lattice" in lname:
        return ("breeze_block_orange", 0.72)
    if "bark" in lname:
        return ("tree_bark_smooth", 0.65)
    if "wood" in lname or "table_maroon" in lname:
        return ("wood_planks", 0.55)
    if "concrete" in lname or "slab" in lname or "curb" in lname or "louver" in lname:
        return ("concrete_weathered", 0.34)
    return ("plaster_stucco", 0.42)


def _clear_and_init_bsdf(mat: bpy.types.Material) -> tuple[bpy.types.NodeTree, bpy.types.Node, bpy.types.Node]:
    if hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (760, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf, out


def _add_tex_coord_mapping(nt: bpy.types.NodeTree, uv_scale: tuple[float, float, float] | float) -> tuple[bpy.types.Node, bpy.types.Node]:
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-920, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-700, 0)
    if isinstance(uv_scale, (int, float)):
        mp.inputs["Scale"].default_value = (float(uv_scale), float(uv_scale), float(uv_scale))
    else:
        mp.inputs["Scale"].default_value = uv_scale
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    return tc, mp


def _attach_saigon_weathering(
    nt: bpy.types.NodeTree,
    tc: bpy.types.Node,
    color_socket: bpy.types.NodeSocket,
    strength: float,
    ao_dist: float = 1.1,
) -> bpy.types.NodeSocket:
    if strength <= 0.0:
        return color_socket

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-120, 360)
    ao.samples = 8
    ao.inputs["Distance"].default_value = ao_dist

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-360, 360)
    noise.inputs["Scale"].default_value = 0.42
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    n_range = nt.nodes.new("ShaderNodeMapRange")
    n_range.location = (-120, 520)
    n_range.inputs["From Min"].default_value = 0.25
    n_range.inputs["From Max"].default_value = 0.80
    n_range.inputs["To Min"].default_value = 0.82
    n_range.inputs["To Max"].default_value = 1.02
    nt.links.new(noise.outputs["Fac"], n_range.inputs["Value"])

    mul_w = nt.nodes.new("ShaderNodeMath")
    mul_w.location = (60, 420)
    mul_w.operation = "MULTIPLY"
    mul_w.use_clamp = True
    nt.links.new(ao.outputs["AO"], mul_w.inputs[0])
    nt.links.new(n_range.outputs["Result"], mul_w.inputs[1])

    grime_mix = nt.nodes.new("ShaderNodeMix")
    grime_mix.location = (220, 180)
    grime_mix.data_type = "RGBA"
    grime_mix.blend_type = "MULTIPLY"
    grime_mix.inputs["Factor"].default_value = strength
    nt.links.new(color_socket, grime_mix.inputs["A"])
    nt.links.new(mul_w.outputs["Value"], grime_mix.inputs["B"])
    return grime_mix.outputs["Result"]


def _build_glass_material(
    mat: bpy.types.Material,
    name: str,
    rgba: list[float],
    roughness: float,
    metallic: float,
    tex_paths: dict[str, Path],
) -> None:
    nt, bsdf, _ = _clear_and_init_bsdf(mat)
    lname = name.lower()
    is_canopy = "canopy" in lname or "poly_cyan" in lname

    sky_tint = (
        max(0.04, rgba[0] * 0.72),
        max(0.08, rgba[1] * 0.84),
        max(0.10, rgba[2] * 0.94),
        1.0,
    )

    if is_canopy or "interior_room_atlas" not in tex_paths:
        tc, _ = _add_tex_coord_mapping(nt, 1.0)
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.location = (-220, 220)
        lw.inputs["Blend"].default_value = 0.25

        mix_f = nt.nodes.new("ShaderNodeMix")
        mix_f.location = (80, 160)
        mix_f.data_type = "RGBA"
        mix_f.blend_type = "MIX"
        nt.links.new(lw.outputs["Fresnel"], mix_f.inputs["Factor"])
        mix_f.inputs["A"].default_value = (rgba[0] * 0.85, rgba[1] * 0.92, rgba[2] * 0.96, 1.0)
        mix_f.inputs["B"].default_value = (0.68, 0.84, 0.96, 1.0)
        nt.links.new(mix_f.outputs["Result"], bsdf.inputs["Base Color"])

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-220, -140)
        noise.inputs["Scale"].default_value = 8.0
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.location = (60, -140)
        rmap.inputs["To Min"].default_value = 0.04
        rmap.inputs["To Max"].default_value = 0.12 if "poly" in lname else 0.08
        nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

        bsdf.inputs["Metallic"].default_value = max(0.08, metallic)
        bsdf.inputs["IOR"].default_value = 1.48
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.85
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.65
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.03
        bsdf.inputs["Alpha"].default_value = min(0.78, max(0.48, float(rgba[3])))
        return

    tc, mp = _add_tex_coord_mapping(nt, (0.09, 0.11, 0.10))

    atlas = nt.nodes.new("ShaderNodeTexImage")
    atlas.location = (-420, 160)
    atlas.image = _load_image_cached(tex_paths["interior_room_atlas"], non_color=False)
    nt.links.new(mp.outputs["Vector"], atlas.inputs["Vector"])

    tint_mix = nt.nodes.new("ShaderNodeMix")
    tint_mix.location = (-120, 160)
    tint_mix.data_type = "RGBA"
    tint_mix.blend_type = "MULTIPLY"
    tint_mix.inputs["Factor"].default_value = 0.62
    nt.links.new(atlas.outputs["Color"], tint_mix.inputs["A"])
    tint_mix.inputs["B"].default_value = (
        min(1.0, rgba[0] * 1.35 + 0.18),
        min(1.0, rgba[1] * 1.35 + 0.22),
        min(1.0, rgba[2] * 1.35 + 0.24),
        1.0,
    )

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-120, 360)
    lw.inputs["Blend"].default_value = 0.28

    fresnel_mix = nt.nodes.new("ShaderNodeMix")
    fresnel_mix.location = (160, 180)
    fresnel_mix.data_type = "RGBA"
    fresnel_mix.blend_type = "MIX"
    nt.links.new(lw.outputs["Fresnel"], fresnel_mix.inputs["Factor"])
    nt.links.new(tint_mix.outputs["Result"], fresnel_mix.inputs["A"])
    fresnel_mix.inputs["B"].default_value = sky_tint
    nt.links.new(fresnel_mix.outputs["Result"], bsdf.inputs["Base Color"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-420, -160)
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.location = (-120, -160)
    rmap.inputs["To Min"].default_value = 0.04
    rmap.inputs["To Max"].default_value = 0.08
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = max(0.18, min(0.32, metallic + 0.06))
    bsdf.inputs["IOR"].default_value = 1.48
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.88
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.65
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.03

    nt.links.new(atlas.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.14
    bsdf.inputs["Alpha"].default_value = min(0.94, max(0.84, float(rgba[3]) + 0.10))


def _build_foliage_material(
    mat: bpy.types.Material,
    name: str,
    rgba: list[float],
    roughness: float,
    tex_paths: dict[str, Path],
) -> None:
    nt, bsdf, _ = _clear_and_init_bsdf(mat)
    is_vine = "vine" in name.lower()
    tc, mp = _add_tex_coord_mapping(nt, 1.8 if is_vine else 1.4)

    macro_noise = nt.nodes.new("ShaderNodeTexNoise")
    macro_noise.location = (-520, 260)
    macro_noise.inputs["Scale"].default_value = 2.2 if is_vine else 1.25
    macro_noise.inputs["Detail"].default_value = 5.0
    macro_noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], macro_noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-240, 260)
    elems = ramp.color_ramp.elements
    elems[0].position = 0.24
    elems[0].color = (0.05, 0.20, 0.05, 1.0)
    elems[1].position = 0.78
    elems[1].color = (0.30, 0.54, 0.14, 1.0) if not is_vine else (0.26, 0.58, 0.16, 1.0)
    mid = ramp.color_ramp.elements.new(0.52)
    mid.color = (max(0.08, rgba[0] * 0.88), max(0.28, rgba[1] * 0.90), max(0.08, rgba[2] * 0.72), 1.0)
    nt.links.new(macro_noise.outputs["Fac"], ramp.inputs["Fac"])

    color_out = ramp.outputs["Color"]
    if "foliage_grass_diff" in tex_paths:
        diff_tex = nt.nodes.new("ShaderNodeTexImage")
        diff_tex.location = (-440, 20)
        diff_tex.image = _load_image_cached(tex_paths["foliage_grass_diff"], non_color=False)
        nt.links.new(mp.outputs["Vector"], diff_tex.inputs["Vector"])

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.location = (-180, 20)
        hsv.inputs["Saturation"].default_value = 0.85
        hsv.inputs["Value"].default_value = 1.45
        nt.links.new(diff_tex.outputs["Color"], hsv.inputs["Color"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.location = (60, 140)
        mix_c.data_type = "RGBA"
        mix_c.blend_type = "MULTIPLY"
        mix_c.inputs["Factor"].default_value = 0.45
        nt.links.new(color_out, mix_c.inputs["A"])
        nt.links.new(hsv.outputs["Color"], mix_c.inputs["B"])
        color_out = mix_c.outputs["Result"]

    nt.links.new(color_out, bsdf.inputs["Base Color"])

    if "foliage_grass_rough" in tex_paths:
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.location = (-440, -200)
        r_tex.image = _load_image_cached(tex_paths["foliage_grass_rough"], non_color=True)
        nt.links.new(mp.outputs["Vector"], r_tex.inputs["Vector"])

        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.location = (-120, -200)
        rmap.inputs["To Min"].default_value = 0.46
        rmap.inputs["To Max"].default_value = min(0.84, roughness)
        nt.links.new(r_tex.outputs["Color"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.64

    if "foliage_grass_nor" in tex_paths:
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.location = (-440, -440)
        n_tex.image = _load_image_cached(tex_paths["foliage_grass_nor"], non_color=True)
        nt.links.new(mp.outputs["Vector"], n_tex.inputs["Vector"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-100, -440)
        nmap.inputs["Strength"].default_value = 0.62
        nt.links.new(n_tex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.24
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.04
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = float(rgba[3])


def _build_pbr_surface_material(
    mat: bpy.types.Material,
    name: str,
    rgba: list[float],
    roughness: float,
    metallic: float,
    tex_paths: dict[str, Path],
) -> None:
    nt, bsdf, _ = _clear_and_init_bsdf(mat)
    pbr_set, uv_scale = _select_pbr_set(name)
    tc, mp = _add_tex_coord_mapping(nt, uv_scale)

    if pbr_set == "breeze_block_orange" and "breeze_block_orange" in tex_paths:
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.location = (-360, 120)
        tex_node.image = _load_image_cached(tex_paths["breeze_block_orange"], non_color=False)
        nt.links.new(mp.outputs["Vector"], tex_node.inputs["Vector"])
        col_out = _attach_saigon_weathering(nt, tc, tex_node.outputs["Color"], strength=0.25, ao_dist=0.8)
        nt.links.new(col_out, bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = float(rgba[3])
        return

    diff_key = f"{pbr_set}_diff"
    nor_key = f"{pbr_set}_nor"
    rough_key = f"{pbr_set}_rough"
    tune = PBR_TUNING.get(pbr_set, PBR_TUNING["plaster_stucco"])

    color_out: bpy.types.NodeSocket | None = None
    if diff_key in tex_paths:
        diff_tex = nt.nodes.new("ShaderNodeTexImage")
        diff_tex.location = (-440, 140)
        diff_tex.image = _load_image_cached(tex_paths[diff_key], non_color=False)
        nt.links.new(mp.outputs["Vector"], diff_tex.inputs["Vector"])

        tex_color = diff_tex.outputs["Color"]

        if pbr_set == "tree_bark_smooth" and "tree_bark_rough_diff" in tex_paths:
            rough_bark = nt.nodes.new("ShaderNodeTexImage")
            rough_bark.location = (-440, 380)
            rough_bark.image = _load_image_cached(tex_paths["tree_bark_rough_diff"], non_color=False)
            nt.links.new(mp.outputs["Vector"], rough_bark.inputs["Vector"])

            bark_noise = nt.nodes.new("ShaderNodeTexNoise")
            bark_noise.location = (-440, 560)
            bark_noise.inputs["Scale"].default_value = 1.6
            nt.links.new(tc.outputs["Object"], bark_noise.inputs["Vector"])

            bark_mix = nt.nodes.new("ShaderNodeMix")
            bark_mix.location = (-220, 260)
            bark_mix.data_type = "RGBA"
            bark_mix.blend_type = "MIX"
            nt.links.new(bark_noise.outputs["Fac"], bark_mix.inputs["Factor"])
            nt.links.new(diff_tex.outputs["Color"], bark_mix.inputs["A"])
            nt.links.new(rough_bark.outputs["Color"], bark_mix.inputs["B"])
            tex_color = bark_mix.outputs["Result"]

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.location = (-160, 140)
        hsv.inputs["Saturation"].default_value = tune["sat"]
        hsv.inputs["Value"].default_value = tune["val"]
        nt.links.new(tex_color, hsv.inputs["Color"])

        mix = nt.nodes.new("ShaderNodeMix")
        mix.location = (40, 140)
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = tune["mix"]
        mix.inputs["A"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        nt.links.new(hsv.outputs["Color"], mix.inputs["B"])
        color_out = mix.outputs["Result"]

    lname = name.lower()
    skip_weather = any(tok in lname for tok in ("gold", "car_", "motorbike", "bleacher", "lamp", "line_", "sign_"))
    if color_out is not None:
        if not skip_weather and tune["weather"] > 0.0:
            ao_dist = 1.2 if "wall" in lname or "pillar" in lname else 0.7
            color_out = _attach_saigon_weathering(nt, tc, color_out, strength=tune["weather"], ao_dist=ao_dist)
        nt.links.new(color_out, bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)

    if rough_key in tex_paths:
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.location = (-440, -140)
        r_tex.image = _load_image_cached(tex_paths[rough_key], non_color=True)
        nt.links.new(mp.outputs["Vector"], r_tex.inputs["Vector"])

        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.location = (-100, -140)
        rmap.clamp = True
        spread = tune["r_spread"]
        rmap.inputs["To Min"].default_value = max(0.06, roughness - spread)
        rmap.inputs["To Max"].default_value = min(0.98, roughness + spread)
        nt.links.new(r_tex.outputs["Color"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = roughness

    if nor_key in tex_paths:
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.location = (-440, -400)
        n_tex.image = _load_image_cached(tex_paths[nor_key], non_color=True)
        nt.links.new(mp.outputs["Vector"], n_tex.inputs["Vector"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-80, -400)
        nmap.inputs["Strength"].default_value = 0.20 if skip_weather else tune["nor"]
        nt.links.new(n_tex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Alpha"].default_value = float(rgba[3])
    if "lamp_globe" in lname:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.95, 0.82, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.80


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

        if _is_glass_material(name):
            _build_glass_material(mat, name, rgba, roughness, metallic, tex_paths)
        elif _is_foliage_material(name):
            _build_foliage_material(mat, name, rgba, roughness, tex_paths)
        else:
            _build_pbr_surface_material(mat, name, rgba, roughness, metallic, tex_paths)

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
    sun_data.energy = 2.2
    sun_data.color = (1.0, 0.95, 0.87)
    sun_data.angle = math.radians(1.6)
    sun_obj = bpy.data.objects.new("Sun_Saigon_Morning", sun_data)
    sun_obj.location = (180.0, -70.0, 145.0)
    sun_obj.rotation_euler = Euler((math.radians(46.0), math.radians(16.0), math.radians(-30.0)), "XYZ")
    col.objects.link(sun_obj)

    world = bpy.data.worlds.get("HCMUE_Saigon_Sky") or bpy.data.worlds.new("HCMUE_Saigon_Sky")
    if hasattr(world, "use_nodes"):
        world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (560, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (300, 0)

    hdri_path = PBR_DIR / "saigon_sky.hdr"
    if hdri_path.is_file():
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-560, 0)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-340, 0)
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(-35.0))
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.location = (-60, 0)
        env.image = _load_image_cached(hdri_path, non_color=False)
        bg.inputs["Strength"].default_value = 0.95
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Strength"].default_value = 0.65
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
        ("Area_SanhA_Lobby", (76.5, 32.0, 12.6), (14.0, 9.0), 4200.0, (1.0, 0.96, 0.89), (0.0, 0.0, 0.0)),
        ("Area_SanhA_HonorFill", (76.5, 30.5, 8.5), (10.0, 5.0), 2600.0, (1.0, 0.96, 0.90), (math.radians(52.0), 0.0, 0.0)),
        ("Area_SanhB_West", (56.0, 79.0, 3.82), (14.0, 9.0), 580.0, (1.0, 0.97, 0.92), (0.0, 0.0, 0.0)),
        ("Area_SanhB_Core", (72.0, 79.5, 3.82), (14.0, 9.0), 750.0, (1.0, 0.97, 0.92), (0.0, 0.0, 0.0)),
        ("Area_SanhB_East", (83.0, 77.0, 3.82), (12.0, 8.0), 560.0, (1.0, 0.97, 0.92), (0.0, 0.0, 0.0)),
        ("Area_CanteenC_Hall", (132.0, 53.5, 3.72), (14.0, 10.0), 580.0, (1.0, 0.95, 0.88), (0.0, 0.0, 0.0)),
        ("Area_GymTDTT_W", (135.86, 124.31, 7.20), (10.0, 10.0), 2400.0, (1.0, 0.97, 0.93), (0.0, 0.0, 0.0)),
        ("Area_GymTDTT_E", (147.23, 124.06, 7.20), (10.0, 10.0), 2400.0, (1.0, 0.97, 0.93), (0.0, 0.0, 0.0)),
    ]
    for lname, loc, (sx, sy), energy, color, rot in interior_lights:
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
        lobj.rotation_euler = Euler(rot, "XYZ")
        col.objects.link(lobj)


def configure_eevee(scene: bpy.types.Scene) -> None:
    engine_items = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_items else "BLENDER_EEVEE"
    eevee = scene.eevee
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = 32
    if hasattr(eevee, "use_shadows"):
        eevee.use_shadows = True
    if hasattr(eevee, "shadow_ray_count"):
        eevee.shadow_ray_count = 2
    if hasattr(eevee, "use_raytracing"):
        eevee.use_raytracing = False
    scene.view_settings.exposure = -0.58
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
    scene.view_settings.exposure = -0.55
    scene.view_settings.gamma = 1.0
