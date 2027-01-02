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

    # Authentic HCMUE Sảnh B (Khu Tự Học) 60x60cm glossy cream porcelain tile texture (2x2 grid = 1.2m tile)
    tile_sz = 512
    tile = Image.new("RGB", (tile_sz, tile_sz), (232, 226, 212))
    td = ImageDraw.Draw(tile)
    rng_t = np.random.default_rng(2026)
    noise_arr = rng_t.normal(0.0, 2.6, (tile_sz, tile_sz, 1))
    base_arr = np.asarray(tile, dtype=np.float32) + noise_arr
    # Subtle warm marble veining patches
    yy, xx = np.mgrid[0:tile_sz, 0:tile_sz]
    vein = 4.2 * np.sin((xx * 0.025) + 1.8 * np.sin(yy * 0.018))
    base_arr[..., 0] = np.clip(base_arr[..., 0] + vein * 0.85, 195, 246)
    base_arr[..., 1] = np.clip(base_arr[..., 1] + vein * 0.82, 188, 242)
    base_arr[..., 2] = np.clip(base_arr[..., 2] + vein * 0.72, 174, 232)
    tile = Image.fromarray(base_arr.astype(np.uint8), mode="RGB")
    td = ImageDraw.Draw(tile)
    grout = (182, 174, 158)
    for gpos in (0, tile_sz // 2):
        td.line([(gpos, 0), (gpos, tile_sz)], fill=grout, width=3)
        td.line([(0, gpos), (tile_sz, gpos)], fill=grout, width=3)
    p_tile = out_dir / "sanhb_tile_cream.png"
    tile.save(p_tile, format="PNG", optimize=True)
    paths["sanhb_tile_cream"] = p_tile

    # Sảnh B Green-Bordered Column Rules Poster ("NỘI QUY KHU TỰ HỌC")
    nq = Image.new("RGB", (384, 576), (248, 250, 248))
    dn = ImageDraw.Draw(nq)
    dn.rectangle([6, 6, 377, 569], outline=(24, 134, 72), width=10)
    dn.rectangle([10, 10, 373, 104], fill=(22, 136, 72))
    dn.text((192, 42), "NỘI QUY KHU TỰ HỌC", fill=(255, 255, 255), font=_fit_font(dn, "NỘI QUY KHU TỰ HỌC", 336, 28), anchor="mm")
    dn.text((192, 78), "SẢNH B · ĐH SƯ PHẠM TP.HCM", fill=(226, 252, 232), font=_load_font(16), anchor="mm")
    for row_i in range(6):
        ry = 136 + row_i * 58
        dn.ellipse([30, ry - 9, 48, ry + 9], fill=(26, 146, 78))
        dn.rectangle([62, ry - 8, 344, ry + 4], fill=(72, 92, 84))
        dn.rectangle([62, ry + 12, 290 - (row_i % 3) * 32, ry + 20], fill=(142, 158, 150))
    dn.rectangle([30, 496, 354, 544], fill=(226, 246, 232), outline=(28, 144, 78), width=3)
    dn.text((192, 520), "GIỮ VỆ SINH & TRẬT TỰ CHUNG", fill=(18, 108, 56), font=_load_font(16), anchor="mm")
    p_nq = out_dir / "sign_sanhb_noiquy_green.png"
    nq.save(p_nq, format="PNG", optimize=True)
    paths["sign_sanhb_noiquy_green"] = p_nq

    # Sảnh B Dark-Blue Column Notice Board ("THÔNG BÁO SINH VIÊN")
    nb = Image.new("RGB", (384, 512), (20, 56, 128))
    db = ImageDraw.Draw(nb)
    db.rectangle([8, 8, 375, 503], outline=(232, 240, 252), width=6)
    db.rectangle([18, 18, 365, 92], fill=(14, 42, 102))
    db.text((192, 55), "THÔNG BÁO SINH VIÊN", fill=(255, 255, 255), font=_fit_font(db, "THÔNG BÁO SINH VIÊN", 320, 26), anchor="mm")
    for r_i in range(7):
        ry = 122 + r_i * 48
        db.rectangle([32, ry, 348, ry + 10], fill=(214, 228, 248))
        db.rectangle([32, ry + 18, 280 - (r_i % 2) * 44, ry + 26], fill=(154, 182, 224))
    p_nb = out_dir / "sign_sanhb_notice_blue.png"
    nb.save(p_nb, format="PNG", optimize=True)
    paths["sign_sanhb_notice_blue"] = p_nb

    # Sảnh B Freestanding Green-and-White "Grab" Digital Kiosk Screen
    gk = Image.new("RGB", (320, 640), (246, 250, 248))
    dg = ImageDraw.Draw(gk)
    dg.rectangle([0, 0, 320, 390], fill=(244, 250, 246))
    dg.rectangle([0, 390, 320, 640], fill=(0, 177, 79))
    dg.rectangle([16, 24, 304, 364], fill=(228, 246, 236), outline=(0, 162, 72), width=5)
    dg.text((160, 118), "HCMUE", fill=(18, 62, 132), font=_load_font(44), anchor="mm")
    dg.text((160, 184), "KHU TỰ HỌC", fill=(0, 148, 66), font=_load_font(30), anchor="mm")
    dg.rectangle([52, 232, 268, 294], fill=(0, 177, 79))
    dg.text((160, 263), "STUDENT ZONE", fill=(255, 255, 255), font=_load_font(22), anchor="mm")
    dg.text((160, 505), "Grab", fill=(255, 255, 255), font=_load_font(82), anchor="mm")
    p_gk = out_dir / "sign_grab_kiosk.png"
    gk.save(p_gk, format="PNG", optimize=True)
    paths["sign_grab_kiosk"] = p_gk

    # Sảnh B Illuminated Blue Vertical Campus Display Kiosk
    bk = Image.new("RGB", (320, 640), (18, 84, 188))
    dbk = ImageDraw.Draw(bk)
    dbk.rectangle([12, 12, 307, 627], outline=(186, 222, 255), width=5)
    dbk.rectangle([26, 30, 294, 130], fill=(246, 250, 255))
    dbk.text((160, 80), "HCMUE INFO", fill=(18, 64, 148), font=_load_font(32), anchor="mm")
    for k_i in range(5):
        ky = 166 + k_i * 78
        dbk.rectangle([32, ky, 288, ky + 56], fill=(32, 108, 212), outline=(146, 198, 252), width=3)
        dbk.rectangle([48, ky + 16, 240, ky + 28], fill=(236, 244, 255))
        dbk.rectangle([48, ky + 36, 190, ky + 44], fill=(176, 212, 252))
    p_bk = out_dir / "sign_blue_kiosk.png"
    bk.save(p_bk, format="PNG", optimize=True)
    paths["sign_blue_kiosk"] = p_bk

    # Sảnh B Iconic Emerald-Green Pepsi Vending Machine Front
    pg = Image.new("RGB", (320, 512), (16, 138, 68))
    dpg = ImageDraw.Draw(pg)
    dpg.rectangle([8, 8, 311, 503], outline=(230, 248, 236), width=5)
    dpg.rectangle([18, 18, 302, 100], fill=(12, 108, 54))
    dpg.ellipse([34, 28, 94, 88], fill=(214, 34, 42), outline=(255, 255, 255), width=4)
    dpg.pieslice([34, 28, 94, 88], 20, 175, fill=(18, 76, 178))
    dpg.text((196, 59), "PEPSI", fill=(255, 255, 255), font=_load_font(48), anchor="mm")
    dpg.rectangle([24, 114, 236, 358], fill=(228, 242, 248), outline=(28, 72, 54), width=5)
    can_cols = [(22, 84, 182), (208, 38, 42), (32, 152, 74), (242, 168, 26), (52, 178, 216)]
    for row in range(4):
        sy = 132 + row * 54
        dpg.rectangle([30, sy + 36, 230, sy + 44], fill=(76, 94, 108))
        for col_i in range(5):
            sx = 34 + col_i * 39
            dpg.rectangle([sx, sy, sx + 28, sy + 35], fill=can_cols[(row + col_i) % len(can_cols)], outline=(244, 248, 252), width=1)
    dpg.rectangle([248, 134, 298, 286], fill=(24, 30, 36), outline=(188, 212, 198), width=3)
    dpg.rectangle([258, 152, 288, 192], fill=(42, 196, 112))
    dpg.rectangle([42, 390, 274, 466], fill=(20, 26, 30), outline=(176, 196, 186), width=4)
    dpg.text((158, 428), "PUSH / LẤY NƯỚC", fill=(206, 236, 218), font=_load_font(20), anchor="mm")
    p_pg = out_dir / "sign_pepsi_green_front.png"
    pg.save(p_pg, format="PNG", optimize=True)
    paths["sign_pepsi_green_front"] = p_pg

    # Sảnh B Column-Mounted 55" Flatscreen TV Slide (bright crisp HCMUE campus screen)
    tv = Image.new("RGB", (512, 288), (20, 58, 128))
    dtv = ImageDraw.Draw(tv)
    dtv.rectangle([10, 10, 501, 277], fill=(240, 246, 254), outline=(18, 62, 136), width=8)
    dtv.rectangle([14, 14, 497, 84], fill=(18, 62, 136))
    dtv.text((256, 49), "TRƯỜNG ĐẠI HỌC SƯ PHẠM TP.HCM", fill=(255, 255, 255), font=_load_font(22), anchor="mm")
    dtv.text((256, 148), "KHU TỰ HỌC SẢNH B", fill=(18, 62, 136), font=_load_font(38), anchor="mm")
    dtv.rectangle([96, 198, 416, 244], fill=(0, 152, 74))
    dtv.text((256, 221), "CHÀO MỪNG SINH VIÊN HCMUE", fill=(255, 255, 255), font=_load_font(18), anchor="mm")
    p_tv = out_dir / "sign_tv_sanhb.png"
    tv.save(p_tv, format="PNG", optimize=True)
    paths["sign_tv_sanhb"] = p_tv

    # Sảnh B Glowing Green EXIT / LỐI THOÁT Sign (2025-2026 TikTok verified!)
    ex_im = Image.new("RGB", (384, 144), (10, 148, 64))
    dex = ImageDraw.Draw(ex_im)
    dex.rectangle([6, 6, 377, 137], outline=(242, 255, 246), width=6)
    dex.text((192, 52), "EXIT", fill=(255, 255, 255), font=_load_font(54), anchor="mm")
    dex.text((192, 108), "LỐI THOÁT HIỂM", fill=(224, 255, 232), font=_load_font(22), anchor="mm")
    p_ex = out_dir / "sign_sanhb_exit_green.png"
    ex_im.save(p_ex, format="PNG", optimize=True)
    paths["sign_sanhb_exit_green"] = p_ex

    # Sảnh B Red-and-White Fire Safety / Extinguisher Sign ("TIÊU LỆNH CHỮA CHÁY")
    fr_im = Image.new("RGB", (320, 440), (246, 246, 246))
    dfr = ImageDraw.Draw(fr_im)
    dfr.rectangle([6, 6, 313, 433], outline=(196, 24, 26), width=8)
    dfr.rectangle([10, 10, 309, 88], fill=(196, 24, 26))
    dfr.text((160, 49), "TIÊU LỆNH CHỮA CHÁY", fill=(255, 255, 255), font=_fit_font(dfr, "TIÊU LỆNH CHỮA CHÁY", 280, 22), anchor="mm")
    for r_i in range(4):
        ry = 120 + r_i * 74
        dfr.rectangle([26, ry, 80, ry + 50], fill=(208, 34, 34))
        dfr.text((53, ry + 25), str(r_i + 1), fill=(255, 255, 255), font=_load_font(28), anchor="mm")
        dfr.rectangle([94, ry + 8, 290, ry + 20], fill=(64, 68, 74))
        dfr.rectangle([94, ry + 28, 254, ry + 38], fill=(126, 132, 140))
    p_fr = out_dir / "sign_sanhb_fire_notice.png"
    fr_im.save(p_fr, format="PNG", optimize=True)
    paths["sign_sanhb_fire_notice"] = p_fr

    # V4 Authentic Sảnh B Elevator Alcove Cream-Beige Veined Marble Slabs (60x90cm polished grid)
    m_w, m_h = 512, 512
    rng_m = np.random.default_rng(4041)
    yy_m, xx_m = np.mgrid[0:m_h, 0:m_w]
    m_arr = np.zeros((m_h, m_w, 3), dtype=np.float32)
    m_arr[..., 0] = 224.0
    m_arr[..., 1] = 216.0
    m_arr[..., 2] = 200.0
    vein_m = (
        6.5 * np.sin(xx_m * 0.022 + 2.4 * np.sin(yy_m * 0.015))
        + 3.5 * np.cos((xx_m + yy_m) * 0.045)
        + rng_m.normal(0.0, 2.2, (m_h, m_w))
    )
    m_arr[..., 0] = np.clip(m_arr[..., 0] + vein_m * 0.90, 185, 242)
    m_arr[..., 1] = np.clip(m_arr[..., 1] + vein_m * 0.85, 178, 236)
    m_arr[..., 2] = np.clip(m_arr[..., 2] + vein_m * 0.78, 162, 222)
    m_img = Image.fromarray(m_arr.astype(np.uint8), mode="RGB")
    dm = ImageDraw.Draw(m_img)
    seam_c = (176, 166, 150)
    for gx in (0, m_w // 2):
        dm.line([(gx, 0), (gx, m_h)], fill=seam_c, width=2)
    for gy in (0, m_h // 2):
        dm.line([(0, gy), (m_w, gy)], fill=seam_c, width=2)
    p_marble = out_dir / "sanhb_elev_marble.png"
    m_img.save(p_marble, format="PNG", optimize=True)
    paths["sanhb_elev_marble"] = p_marble

    # V4.1 Bright Pale-Grey Speckled Terrazzo/Granite Stair Tread Texture (reads bright pale-grey even inside stairwells!)
    tz_sz = 512
    rng_tz = np.random.default_rng(4042)
    tz_base = np.full((tz_sz, tz_sz, 3), [218.0, 217.0, 213.0], dtype=np.float32)
    tz_noise = rng_tz.normal(0.0, 5.5, (tz_sz, tz_sz, 1))
    tz_base = np.clip(tz_base + tz_noise, 178, 240)
    # Fine salt-and-pepper mineral granite speckles
    dark_mask = rng_tz.random((tz_sz, tz_sz)) < 0.038
    light_mask = rng_tz.random((tz_sz, tz_sz)) < 0.045
    tz_base[dark_mask] = [118.0, 120.0, 122.0]
    tz_base[light_mask] = [242.0, 242.0, 240.0]
    p_tz = out_dir / "sanhb_terrazzo_stair.png"
    Image.fromarray(tz_base.astype(np.uint8), mode="RGB").save(p_tz, format="PNG", optimize=True)
    paths["sanhb_terrazzo_stair"] = p_tz

    # V4 Authentic Dark-Blue Headered "NỘI QUY KHU TỰ HỌC" Notice Board (verified truongduy0701!)
    nqb = Image.new("RGB", (384, 544), (247, 248, 250))
    dnb = ImageDraw.Draw(nqb)
    dnb.rectangle([4, 4, 379, 539], outline=(32, 64, 128), width=6)
    dnb.rectangle([8, 8, 375, 86], fill=(20, 56, 124))
    dnb.text((192, 34), "ĐẠI HỌC SƯ PHẠM TP.HCM", fill=(224, 236, 255), font=_load_font(15), anchor="mm")
    dnb.text((192, 62), "KHU TỰ HỌC SINH VIÊN", fill=(255, 255, 255), font=_load_font(22), anchor="mm")
    dnb.text((192, 118), "NỘI QUY SỬ DỤNG SẢNH B", fill=(192, 28, 32), font=_fit_font(dnb, "NỘI QUY SỬ DỤNG SẢNH B", 330, 22), anchor="mm")
    dnb.line([(32, 138), (352, 138)], fill=(192, 28, 32), width=2)
    for row_i in range(7):
        ry = 162 + row_i * 48
        dnb.rectangle([30, ry, 44, ry + 10], fill=(26, 72, 152))
        dnb.rectangle([56, ry, 348, ry + 10], fill=(74, 82, 94))
        dnb.rectangle([56, ry + 18, 294 - (row_i % 3) * 34, ry + 26], fill=(142, 148, 158))
    dnb.rectangle([28, 494, 356, 524], fill=(234, 240, 250))
    dnb.text((192, 509), "GIỮ TRẬT TỰ · VỆ SINH · AN TOÀN", fill=(24, 60, 128), font=_load_font(14), anchor="mm")
    p_nqb = out_dir / "sign_sanhb_noiquy_blue.png"
    nqb.save(p_nqb, format="PNG", optimize=True)
    paths["sign_sanhb_noiquy_blue"] = p_nqb

    # V4 Flush Portrait Black-Bezel Column LCD Ad Screens (verified bictienn_03 & cacrew17!)
    ad1 = Image.new("RGB", (320, 560), (242, 246, 250))
    da1 = ImageDraw.Draw(ad1)
    da1.rectangle([0, 0, 320, 180], fill=(18, 118, 66))
    da1.text((160, 62), "NĂNG LƯỢNG", fill=(255, 232, 86), font=_load_font(34), anchor="mm")
    da1.text((160, 116), "MỖI NGÀY TẠI HCMUE", fill=(255, 255, 255), font=_load_font(22), anchor="mm")
    da1.ellipse([86, 210, 234, 358], fill=(244, 186, 44), outline=(18, 118, 66), width=8)
    da1.text((160, 284), "MILO", fill=(16, 86, 46), font=_load_font(44), anchor="mm")
    da1.rectangle([24, 396, 296, 520], fill=(22, 68, 142))
    da1.text((160, 442), "SẢNH B · CAMPUS INFO", fill=(255, 255, 255), font=_load_font(20), anchor="mm")
    da1.text((160, 482), "280 AN DƯƠNG VƯƠNG", fill=(208, 228, 255), font=_load_font(17), anchor="mm")
    p_ad1 = out_dir / "sign_sanhb_ad_portrait_1.png"
    ad1.save(p_ad1, format="PNG", optimize=True)
    paths["sign_sanhb_ad_portrait_1"] = p_ad1

    ad2 = Image.new("RGB", (320, 560), (248, 244, 240))
    da2 = ImageDraw.Draw(ad2)
    da2.rectangle([0, 0, 320, 190], fill=(198, 28, 36))
    da2.text((160, 68), "SINH VIÊN", fill=(255, 255, 255), font=_load_font(36), anchor="mm")
    da2.text((160, 126), "ƯU ĐÃI CĂN TIN 1", fill=(255, 230, 118), font=_load_font(24), anchor="mm")
    da2.rectangle([34, 220, 286, 382], fill=(255, 255, 255), outline=(218, 168, 42), width=6)
    da2.text((160, 280), "TIMIX CAFE", fill=(168, 36, 28), font=_load_font(34), anchor="mm")
    da2.text((160, 336), "TRÀ SỮA · CÀ PHÊ", fill=(72, 54, 46), font=_load_font(22), anchor="mm")
    da2.rectangle([28, 420, 292, 520], fill=(24, 62, 132))
    da2.text((160, 470), "HCMUE STUDENT HUB", fill=(255, 255, 255), font=_load_font(22), anchor="mm")
    p_ad2 = out_dir / "sign_sanhb_ad_portrait_2.png"
    ad2.save(p_ad2, format="PNG", optimize=True)
    paths["sign_sanhb_ad_portrait_2"] = p_ad2

    # V4 Authentic Directional Plaques for Teachers' Dining Door, Basement Garage Stair, & Timix Passage
    paths["sign_sanhb_dining_door"] = _make_banner(
        out_dir / "sign_sanhb_dining_door.png",
        (640, 128),
        bg=(24, 60, 126),
        text="KHU PHÒNG ĂN GIÁO VIÊN  →",
        fg=(255, 255, 255),
        border=(232, 238, 248),
        border_w=6,
    )
    paths["sign_sanhb_basement_arrow"] = _make_banner(
        out_dir / "sign_sanhb_basement_arrow.png",
        (640, 144),
        bg=(20, 52, 114),
        text="↓  XUỐNG NHÀ XE (HẦM B1)",
        fg=(255, 255, 255),
        border=(246, 206, 62),
        border_w=6,
    )
    paths["sign_sanhb_timix_way"] = _make_banner(
        out_dir / "sign_sanhb_timix_way.png",
        (640, 128),
        bg=(244, 242, 236),
        text="NHÀ ĂN 1 · QUÁN TIMIX  →",
        fg=(162, 32, 28),
        border=(162, 32, 28),
        border_w=6,
    )

    # V4 Indoor Quán TIMIX Counter Sign & Red Coca-Cola Glass-Door Drink Fridge (verified wqf_096_130!)
    tmx = Image.new("RGB", (768, 224), (48, 34, 26))
    dtmx = ImageDraw.Draw(tmx)
    dtmx.rectangle([8, 8, 759, 215], outline=(232, 186, 98), width=6)
    dtmx.text((220, 96), "TIMIX", fill=(252, 244, 226), font=_load_font(86), anchor="mm")
    dtmx.text((220, 166), "COFFEE · TEA · JUICE", fill=(236, 194, 108), font=_load_font(22), anchor="mm")
    dtmx.line([(410, 28), (410, 196)], fill=(196, 152, 82), width=3)
    menu_items = ["CÀ PHÊ SỮA ĐÁ   18K", "TRÀ ĐÀO CAM SẢ  22K", "NƯỚC ÉP TƯƠI    20K", "TRÀ SỮA TRÂN CHÂU 25K"]
    for mi, mtxt in enumerate(menu_items):
        dtmx.text((434, 46 + mi * 42), mtxt, fill=(246, 238, 222), font=_load_font(20), anchor="lm")
    p_tmx = out_dir / "sign_timix_counter.png"
    tmx.save(p_tmx, format="PNG", optimize=True)
    paths["sign_timix_counter"] = p_tmx

    cc = Image.new("RGB", (320, 576), (196, 22, 28))
    dcc = ImageDraw.Draw(cc)
    dcc.rectangle([8, 8, 311, 567], outline=(244, 244, 244), width=5)
    dcc.rectangle([18, 18, 302, 102], fill=(176, 16, 22))
    dcc.text((160, 60), "Coca-Cola", fill=(255, 255, 255), font=_load_font(42, serif=True), anchor="mm")
    dcc.rectangle([26, 118, 294, 492], fill=(228, 240, 246), outline=(58, 62, 68), width=6)
    btl_cols = [(196, 24, 30), (24, 148, 72), (242, 142, 24), (22, 86, 178), (236, 196, 46)]
    for row in range(5):
        sy = 136 + row * 70
        dcc.rectangle([32, sy + 52, 288, sy + 58], fill=(92, 98, 106))
        for col_i in range(6):
            sx = 38 + col_i * 41
            dcc.rectangle([sx + 6, sy, sx + 22, sy + 14], fill=(210, 216, 222))
            dcc.rectangle([sx, sy + 12, sx + 28, sy + 50], fill=btl_cols[(row + col_i) % len(btl_cols)], outline=(244, 246, 248), width=1)
    dcc.rectangle([36, 512, 284, 554], fill=(32, 34, 38))
    p_cc = out_dir / "sign_cocacola_fridge.png"
    cc.save(p_cc, format="PNG", optimize=True)
    paths["sign_cocacola_fridge"] = p_cc

    # V4.2 Authentic Speckled Salt-and-Pepper Grey Granite for East Elevator Piers (verified ED Tour F6-F12!)
    gr_sz = 512
    rng_gr = np.random.default_rng(4201)
    gr_base = np.full((gr_sz, gr_sz, 3), [132.0, 128.0, 122.0], dtype=np.float32)
    gr_base = np.clip(gr_base + rng_gr.normal(0.0, 9.0, (gr_sz, gr_sz, 1)), 84, 178)
    gr_dark = rng_gr.random((gr_sz, gr_sz)) < 0.08
    gr_light = rng_gr.random((gr_sz, gr_sz)) < 0.06
    gr_base[gr_dark] = [58.0, 56.0, 54.0]
    gr_base[gr_light] = [194.0, 190.0, 184.0]
    gr_img = Image.fromarray(gr_base.astype(np.uint8), mode="RGB")
    dgr = ImageDraw.Draw(gr_img)
    for gx in (0, gr_sz // 2):
        dgr.line([(gx, 0), (gx, gr_sz)], fill=(96, 92, 86), width=2)
    for gy in (0, gr_sz // 2):
        dgr.line([(0, gy), (gr_sz, gy)], fill=(96, 92, 86), width=2)
    p_gr = out_dir / "sanhb_elev_granite_grey.png"
    gr_img.save(p_gr, format="PNG", optimize=True)
    paths["sanhb_elev_granite_grey"] = p_gr

    # V4.2 Authentic Dark Charcoal-Grey Speckled Granite for Protruding Staircase Treads (verified ED Tour blue box!)
    st_sz = 512
    rng_st = np.random.default_rng(4202)
    st_base = np.full((st_sz, st_sz, 3), [74.0, 76.0, 78.0], dtype=np.float32)
    st_base = np.clip(st_base + rng_st.normal(0.0, 7.0, (st_sz, st_sz, 1)), 42, 118)
    st_light = rng_st.random((st_sz, st_sz)) < 0.065
    st_base[st_light] = [148.0, 150.0, 152.0]
    p_st = out_dir / "sanhb_stair_charcoal.png"
    Image.fromarray(st_base.astype(np.uint8), mode="RGB").save(p_st, format="PNG", optimize=True)
    paths["sanhb_stair_charcoal"] = p_st

    # V4.2 Red "Mì Trộn Indomie" Vending Machine at South corner of East Elevator Wall (verified ED Tour F7-F8!)
    ind = Image.new("RGB", (320, 512), (186, 26, 28))
    dind = ImageDraw.Draw(ind)
    dind.rectangle([8, 8, 311, 503], outline=(248, 224, 92), width=5)
    dind.rectangle([18, 18, 302, 98], fill=(214, 34, 32))
    dind.text((160, 48), "INDOMIE", fill=(255, 232, 72), font=_load_font(44), anchor="mm")
    dind.text((160, 82), "MÌ TRỘN TỰ ĐỘNG", fill=(255, 255, 255), font=_load_font(18), anchor="mm")
    dind.rectangle([26, 114, 240, 356], fill=(242, 236, 224), outline=(112, 22, 22), width=5)
    cup_cols = [(214, 38, 32), (238, 174, 32), (28, 144, 68), (222, 92, 26)]
    for row in range(4):
        sy = 132 + row * 54
        dind.rectangle([32, sy + 36, 234, sy + 44], fill=(92, 82, 74))
        for col_i in range(4):
            sx = 38 + col_i * 48
            dind.rectangle([sx, sy, sx + 36, sy + 35], fill=cup_cols[(row + col_i) % len(cup_cols)], outline=(255, 250, 238), width=1)
    dind.rectangle([248, 134, 298, 284], fill=(26, 28, 32), outline=(238, 206, 98), width=3)
    dind.rectangle([40, 388, 276, 466], fill=(24, 24, 28), outline=(238, 206, 98), width=4)
    dind.text((158, 427), "LẤY MÌ / PUSH", fill=(255, 234, 142), font=_load_font(20), anchor="mm")
    p_ind = out_dir / "sign_indomie_vending.png"
    ind.save(p_ind, format="PNG", optimize=True)
    paths["sign_indomie_vending"] = p_ind

    # V4.2 Blue Illuminated Wall-Mounted LCD Info/Ad Screen on East Elevator Piers (verified ED Tour F6-F12!)
    elcd = Image.new("RGB", (384, 256), (22, 92, 194))
    delcd = ImageDraw.Draw(elcd)
    delcd.rectangle([8, 8, 375, 247], outline=(188, 224, 255), width=6)
    delcd.rectangle([20, 22, 364, 78], fill=(244, 249, 255))
    delcd.text((192, 50), "HCMUE · SẢNH B", fill=(18, 62, 142), font=_load_font(30), anchor="mm")
    delcd.text((192, 134), "THÔNG TIN SINH VIÊN", fill=(255, 255, 255), font=_load_font(24), anchor="mm")
    delcd.rectangle([58, 174, 326, 218], fill=(38, 142, 236))
    delcd.text((192, 196), "280 AN DƯƠNG VƯƠNG", fill=(236, 248, 255), font=_load_font(19), anchor="mm")
    p_elcd = out_dir / "sign_elev_lcd_blue.png"
    elcd.save(p_elcd, format="PNG", optimize=True)
    paths["sign_elev_lcd_blue"] = p_elcd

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

    paths = _collect_pbr_paths(pbr_dir)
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
    is_interior_clear = any(tok in lname for tok in ("canopy", "poly_cyan", "clear", "lobby"))
    is_poly = "poly" in lname

    tc, _ = _add_tex_coord_mapping(nt, 1.0)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-220, 220)
    lw.inputs["Blend"].default_value = 0.26 if is_interior_clear else 0.34

    mix_f = nt.nodes.new("ShaderNodeMix")
    mix_f.location = (80, 160)
    mix_f.data_type = "RGBA"
    mix_f.blend_type = "MIX"
    nt.links.new(lw.outputs["Fresnel"], mix_f.inputs["Factor"])

    if is_interior_clear:
        # Tier 1: Real-interior / portico / canopy transparent Fresnel glass
        mix_f.inputs["A"].default_value = (
            max(0.18, rgba[0] * 0.90),
            max(0.28, rgba[1] * 0.96),
            max(0.32, rgba[2] * 0.98),
            1.0,
        )
        mix_f.inputs["B"].default_value = (0.72, 0.86, 0.96, 1.0)
    else:
        # Tier 2: Upper-floor architectural dark-teal/slate reflective Fresnel glass (zero fake room texture)
        mix_f.inputs["A"].default_value = (
            max(0.03, rgba[0] * 0.44),
            max(0.06, rgba[1] * 0.50),
            max(0.08, rgba[2] * 0.56),
            1.0,
        )
        mix_f.inputs["B"].default_value = (0.58, 0.78, 0.94, 1.0)
    nt.links.new(mix_f.outputs["Result"], bsdf.inputs["Base Color"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-220, -140)
    noise.inputs["Scale"].default_value = 6.5 if is_interior_clear else 4.0
    noise.inputs["Detail"].default_value = 2.5
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.location = (60, -140)
    rmap.inputs["To Min"].default_value = 0.035
    rmap.inputs["To Max"].default_value = 0.14 if is_poly else (0.075 if is_interior_clear else 0.068)
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["IOR"].default_value = 1.50
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.88 if is_interior_clear else 0.94
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.70 if is_interior_clear else 0.88
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.025

    if is_interior_clear:
        bsdf.inputs["Metallic"].default_value = max(0.06, min(0.14, metallic))
        if "Transmission Weight" in bsdf.inputs and not is_poly:
            bsdf.inputs["Transmission Weight"].default_value = 0.52
        bsdf.inputs["Alpha"].default_value = 0.72 if is_poly else 0.42
    else:
        bsdf.inputs["Metallic"].default_value = max(0.24, min(0.38, metallic + 0.08))
        bsdf.inputs["Alpha"].default_value = 0.96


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
    if "sign_pepsi_green_front" in tex_paths:
        mats["mat_pepsi_green_front"] = _make_sign_material("mat_pepsi_green_front", tex_paths["sign_pepsi_green_front"], roughness=0.24, emission_strength=0.42)
    if "sign_sanhb_noiquy_green" in tex_paths:
        mats["mat_sign_sanhb_noiquy_green"] = _make_sign_material("mat_sign_sanhb_noiquy_green", tex_paths["sign_sanhb_noiquy_green"], roughness=0.38)
    if "sign_sanhb_notice_blue" in tex_paths:
        mats["mat_sign_sanhb_notice_blue"] = _make_sign_material("mat_sign_sanhb_notice_blue", tex_paths["sign_sanhb_notice_blue"], roughness=0.38)
    if "sign_grab_kiosk" in tex_paths:
        mats["mat_sign_grab_kiosk"] = _make_sign_material("mat_sign_grab_kiosk", tex_paths["sign_grab_kiosk"], roughness=0.20, emission_strength=0.52)
    if "sign_blue_kiosk" in tex_paths:
        mats["mat_sign_blue_kiosk"] = _make_sign_material("mat_sign_blue_kiosk", tex_paths["sign_blue_kiosk"], roughness=0.20, emission_strength=0.52)
    if "sign_tv_sanhb" in tex_paths:
        mats["mat_tv_sanhb"] = _make_sign_material("mat_tv_sanhb", tex_paths["sign_tv_sanhb"], roughness=0.14, emission_strength=0.46)
    if "sign_sanhb_exit_green" in tex_paths:
        mats["mat_sign_sanhb_exit_green"] = _make_sign_material("mat_sign_sanhb_exit_green", tex_paths["sign_sanhb_exit_green"], roughness=0.24, emission_strength=1.15)
    if "sign_sanhb_fire_notice" in tex_paths:
        mats["mat_sign_sanhb_fire_notice"] = _make_sign_material("mat_sign_sanhb_fire_notice", tex_paths["sign_sanhb_fire_notice"], roughness=0.38)
    if "sign_sanhb_noiquy_blue" in tex_paths:
        mats["mat_sign_sanhb_noiquy_blue"] = _make_sign_material("mat_sign_sanhb_noiquy_blue", tex_paths["sign_sanhb_noiquy_blue"], roughness=0.38)
    if "sign_sanhb_ad_portrait_1" in tex_paths:
        mats["mat_sign_sanhb_ad_1"] = _make_sign_material("mat_sign_sanhb_ad_1", tex_paths["sign_sanhb_ad_portrait_1"], roughness=0.18, emission_strength=0.38)
    if "sign_sanhb_ad_portrait_2" in tex_paths:
        mats["mat_sign_sanhb_ad_2"] = _make_sign_material("mat_sign_sanhb_ad_2", tex_paths["sign_sanhb_ad_portrait_2"], roughness=0.18, emission_strength=0.38)
    if "sign_sanhb_dining_door" in tex_paths:
        mats["mat_sign_sanhb_dining_door"] = _make_sign_material("mat_sign_sanhb_dining_door", tex_paths["sign_sanhb_dining_door"], roughness=0.34)
    if "sign_sanhb_basement_arrow" in tex_paths:
        mats["mat_sign_sanhb_basement_arrow"] = _make_sign_material("mat_sign_sanhb_basement_arrow", tex_paths["sign_sanhb_basement_arrow"], roughness=0.34)
    if "sign_sanhb_timix_way" in tex_paths:
        mats["mat_sign_sanhb_timix_way"] = _make_sign_material("mat_sign_sanhb_timix_way", tex_paths["sign_sanhb_timix_way"], roughness=0.36)
    if "sign_timix_counter" in tex_paths:
        mats["mat_sign_timix_counter"] = _make_sign_material("mat_sign_timix_counter", tex_paths["sign_timix_counter"], roughness=0.28, emission_strength=0.28)
    if "sign_cocacola_fridge" in tex_paths:
        mats["mat_sign_cocacola_fridge"] = _make_sign_material("mat_sign_cocacola_fridge", tex_paths["sign_cocacola_fridge"], roughness=0.22, emission_strength=0.36)
    if "sign_indomie_vending" in tex_paths:
        mats["mat_sign_indomie_vending"] = _make_sign_material("mat_sign_indomie_vending", tex_paths["sign_indomie_vending"], roughness=0.24, emission_strength=0.38)
    if "sign_elev_lcd_blue" in tex_paths:
        mats["mat_sign_elev_lcd_blue"] = _make_sign_material("mat_sign_elev_lcd_blue", tex_paths["sign_elev_lcd_blue"], roughness=0.16, emission_strength=0.58)
    if "sign_led_thth_j" in tex_paths:
        mats["mat_led_thth_j"] = _make_sign_material("mat_led_thth_j", tex_paths["sign_led_thth_j"], roughness=0.20, emission_strength=2.2)

    # V4.2 Authentic Speckled Salt-and-Pepper Grey Granite Cladding for East Elevator Piers (ED Tour verified!)
    if "sanhb_elev_granite_grey" in tex_paths:
        eg_mat = bpy.data.materials.get("mat_sanhb_elev_granite") or bpy.data.materials.new("mat_sanhb_elev_granite")
        eg_mat.diffuse_color = (0.48, 0.46, 0.44, 1.0)
        eg_mat.roughness = 0.28
        nt_eg, bsdf_eg, _ = _clear_and_init_bsdf(eg_mat)
        _, mp_eg = _add_tex_coord_mapping(nt_eg, (1.0 / 1.20, 1.0 / 1.60, 1.0))
        tex_eg = nt_eg.nodes.new("ShaderNodeTexImage")
        tex_eg.location = (-220, 100)
        tex_eg.image = _load_image_cached(tex_paths["sanhb_elev_granite_grey"], non_color=False)
        tex_eg.extension = "REPEAT"
        nt_eg.links.new(mp_eg.outputs["Vector"], tex_eg.inputs["Vector"])
        nt_eg.links.new(tex_eg.outputs["Color"], bsdf_eg.inputs["Base Color"])
        bsdf_eg.inputs["Roughness"].default_value = 0.28
        bsdf_eg.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf_eg.inputs:
            bsdf_eg.inputs["Coat Weight"].default_value = 0.30
        mats["mat_sanhb_elev_granite"] = eg_mat
    else:
        mats["mat_sanhb_elev_granite"] = _make_solid_material("mat_sanhb_elev_granite", (0.28, 0.27, 0.25, 1.0), roughness=0.28, coat_weight=0.30)

    # V4.2 Dark Charcoal-Grey Speckled Granite for Protruding Staircase Treads/Risers (ED Tour blue box!)
    if "sanhb_stair_charcoal" in tex_paths:
        sc_mat = bpy.data.materials.get("mat_sanhb_stair_charcoal") or bpy.data.materials.new("mat_sanhb_stair_charcoal")
        sc_mat.diffuse_color = (0.26, 0.27, 0.28, 1.0)
        sc_mat.roughness = 0.36
        nt_sc, bsdf_sc, _ = _clear_and_init_bsdf(sc_mat)
        _, mp_sc = _add_tex_coord_mapping(nt_sc, 1.0 / 0.80)
        tex_sc = nt_sc.nodes.new("ShaderNodeTexImage")
        tex_sc.location = (-220, 100)
        tex_sc.image = _load_image_cached(tex_paths["sanhb_stair_charcoal"], non_color=False)
        tex_sc.extension = "REPEAT"
        nt_sc.links.new(mp_sc.outputs["Vector"], tex_sc.inputs["Vector"])
        nt_sc.links.new(tex_sc.outputs["Color"], bsdf_sc.inputs["Base Color"])
        bsdf_sc.inputs["Roughness"].default_value = 0.36
        bsdf_sc.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf_sc.inputs:
            bsdf_sc.inputs["Coat Weight"].default_value = 0.20
        mats["mat_sanhb_stair_charcoal"] = sc_mat
    else:
        mats["mat_sanhb_stair_charcoal"] = _make_solid_material("mat_sanhb_stair_charcoal", (0.10, 0.105, 0.11, 1.0), roughness=0.36, coat_weight=0.20)

    # V4 Polished Cream-Beige Marble Slabs for Sảnh B Recessed Elevator Alcove
    if "sanhb_elev_marble" in tex_paths:
        em_mat = bpy.data.materials.get("mat_sanhb_elev_marble") or bpy.data.materials.new("mat_sanhb_elev_marble")
        em_mat.diffuse_color = (0.82, 0.78, 0.70, 1.0)
        em_mat.roughness = 0.24
        nt_em, bsdf_em, _ = _clear_and_init_bsdf(em_mat)
        _, mp_em = _add_tex_coord_mapping(nt_em, (1.0 / 1.20, 1.0 / 1.80, 1.0))
        tex_em = nt_em.nodes.new("ShaderNodeTexImage")
        tex_em.location = (-220, 100)
        tex_em.image = _load_image_cached(tex_paths["sanhb_elev_marble"], non_color=False)
        tex_em.extension = "REPEAT"
        nt_em.links.new(mp_em.outputs["Vector"], tex_em.inputs["Vector"])
        nt_em.links.new(tex_em.outputs["Color"], bsdf_em.inputs["Base Color"])
        bsdf_em.inputs["Roughness"].default_value = 0.24
        bsdf_em.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf_em.inputs:
            bsdf_em.inputs["Coat Weight"].default_value = 0.35
        mats["mat_sanhb_elev_marble"] = em_mat
    else:
        mats["mat_sanhb_elev_marble"] = _make_solid_material("mat_sanhb_elev_marble", (0.76, 0.71, 0.62, 1.0), roughness=0.24, coat_weight=0.35)

    # V4 Pale-Grey Speckled Terrazzo / Granite Treads for Sảnh B Dual Staircases & Elevator Alcove Floor
    if "sanhb_terrazzo_stair" in tex_paths:
        tz_mat = bpy.data.materials.get("mat_sanhb_terrazzo_stair") or bpy.data.materials.new("mat_sanhb_terrazzo_stair")
        tz_mat.diffuse_color = (0.72, 0.72, 0.70, 1.0)
        tz_mat.roughness = 0.36
        nt_tz, bsdf_tz, _ = _clear_and_init_bsdf(tz_mat)
        _, mp_tz = _add_tex_coord_mapping(nt_tz, 1.0 / 0.85)
        tex_tz = nt_tz.nodes.new("ShaderNodeTexImage")
        tex_tz.location = (-220, 100)
        tex_tz.image = _load_image_cached(tex_paths["sanhb_terrazzo_stair"], non_color=False)
        tex_tz.extension = "REPEAT"
        nt_tz.links.new(mp_tz.outputs["Vector"], tex_tz.inputs["Vector"])
        nt_tz.links.new(tex_tz.outputs["Color"], bsdf_tz.inputs["Base Color"])
        bsdf_tz.inputs["Roughness"].default_value = 0.36
        bsdf_tz.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf_tz.inputs:
            bsdf_tz.inputs["Coat Weight"].default_value = 0.22
        mats["mat_sanhb_terrazzo_stair"] = tz_mat
    else:
        mats["mat_sanhb_terrazzo_stair"] = _make_solid_material("mat_sanhb_terrazzo_stair", (0.58, 0.58, 0.56, 1.0), roughness=0.36, coat_weight=0.22)

    # Authentic HCMUE Sảnh B (Khu Tự Học) Glossy Cream 60x60cm Porcelain Floor & Linear-Calibrated Interior Materials
    if "sanhb_tile_cream" in tex_paths:
        floor_mat = bpy.data.materials.get("mat_sanhb_floor_cream") or bpy.data.materials.new("mat_sanhb_floor_cream")
        floor_mat.diffuse_color = (0.86, 0.83, 0.77, 1.0)
        floor_mat.roughness = 0.36
        nt_f, bsdf_f, _ = _clear_and_init_bsdf(floor_mat)
        _, mp_f = _add_tex_coord_mapping(nt_f, 1.0 / 1.20)
        tex_f = nt_f.nodes.new("ShaderNodeTexImage")
        tex_f.location = (-220, 100)
        tex_f.image = _load_image_cached(tex_paths["sanhb_tile_cream"], non_color=False)
        tex_f.extension = "REPEAT"
        nt_f.links.new(mp_f.outputs["Vector"], tex_f.inputs["Vector"])
        nt_f.links.new(tex_f.outputs["Color"], bsdf_f.inputs["Base Color"])
        bsdf_f.inputs["Roughness"].default_value = 0.36
        bsdf_f.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf_f.inputs:
            bsdf_f.inputs["Coat Weight"].default_value = 0.22
        if "Coat Roughness" in bsdf_f.inputs:
            bsdf_f.inputs["Coat Roughness"].default_value = 0.22
        mats["mat_sanhb_floor_cream"] = floor_mat
    else:
        mats["mat_sanhb_floor_cream"] = _make_solid_material("mat_sanhb_floor_cream", (0.86, 0.83, 0.77, 1.0), roughness=0.36, coat_weight=0.22)

    # Linear-RGB calibrated Sảnh B finishes (v4.2: warm tan lobby center, subtle border, red entrance mat, backlit stair window!)
    mats["mat_sanhb_tile_taupe"] = _make_solid_material("mat_sanhb_tile_taupe", (0.48, 0.43, 0.36, 1.0), roughness=0.34, coat_weight=0.24)
    mats["mat_sanhb_tile_tan_center"] = _make_solid_material("mat_sanhb_tile_tan_center", (0.58, 0.51, 0.42, 1.0), roughness=0.34, coat_weight=0.24)
    mats["mat_sanhb_mat_red"] = _make_solid_material("mat_sanhb_mat_red", (0.28, 0.035, 0.038, 1.0), roughness=0.88, metallic=0.0)
    mats["mat_sanhb_table_maroon"] = _make_solid_material("mat_sanhb_table_maroon", (0.24, 0.022, 0.022, 1.0), roughness=0.22, metallic=0.0, coat_weight=0.62)
    mats["mat_sanhb_elev_burgundy"] = _make_solid_material("mat_sanhb_elev_burgundy", (0.145, 0.014, 0.020, 1.0), roughness=0.24, metallic=0.0, coat_weight=0.42)
    mats["mat_sanhb_frame_silver"] = _make_solid_material("mat_sanhb_frame_silver", (0.48, 0.51, 0.55, 1.0), roughness=0.30, metallic=0.58)
    mats["mat_sanhb_pepsi_green"] = _make_solid_material("mat_sanhb_pepsi_green", (0.025, 0.34, 0.12, 1.0), roughness=0.28, metallic=0.20, coat_weight=0.36)
    mats["mat_sanhb_granite_dark"] = _make_solid_material("mat_sanhb_granite_dark", (0.11, 0.115, 0.125, 1.0), roughness=0.28, metallic=0.04, coat_weight=0.30)
    mats["mat_sanhb_ceiling_white"] = _make_solid_material("mat_sanhb_ceiling_white", (0.87, 0.85, 0.81, 1.0), roughness=0.88, metallic=0.0)
    mats["mat_sanhb_column_cream"] = _make_solid_material("mat_sanhb_column_cream", (0.83, 0.80, 0.75, 1.0), roughness=0.84, metallic=0.0)
    mats["mat_sanhb_skirting_taupe"] = _make_solid_material("mat_sanhb_skirting_taupe", (0.065, 0.068, 0.072, 1.0), roughness=0.42, metallic=0.0)
    mats["mat_sanhb_mat_charcoal"] = _make_solid_material("mat_sanhb_mat_charcoal", (0.04, 0.04, 0.045, 1.0), roughness=0.92, metallic=0.0)
    mats["mat_sanhb_wood_honey"] = _make_solid_material("mat_sanhb_wood_honey", (0.42, 0.23, 0.10, 1.0), roughness=0.44, metallic=0.0, coat_weight=0.22)
    mats["mat_sanhb_basement_void"] = _make_solid_material("mat_sanhb_basement_void", (0.008, 0.009, 0.011, 1.0), roughness=0.98, metallic=0.0)
    mats["mat_sanhb_wifi_blue"] = _make_solid_material("mat_sanhb_wifi_blue", (0.04, 0.28, 0.76, 1.0), roughness=0.34, metallic=0.0)
    mats["mat_sanhb_bin_green"] = _make_solid_material("mat_sanhb_bin_green", (0.04, 0.30, 0.10, 1.0), roughness=0.46, metallic=0.0)
    mats["mat_sanhb_fire_red"] = _make_solid_material("mat_sanhb_fire_red", (0.62, 0.025, 0.025, 1.0), roughness=0.22, metallic=0.35, coat_weight=0.45)
    # Soft backlit daylight window glow for the protruding staircase half-landing lightwell (ED Tour blue box!)
    swin = _make_solid_material("mat_sanhb_stair_window_day", (0.94, 0.98, 1.0, 1.0), roughness=0.18, metallic=0.0)
    bsdf_sw = swin.node_tree.nodes.get("Principled BSDF")
    if bsdf_sw is not None:
        bsdf_sw.inputs["Emission Color"].default_value = (0.92, 0.97, 1.0, 1.0)
        bsdf_sw.inputs["Emission Strength"].default_value = 1.25
    mats["mat_sanhb_stair_window_day"] = swin
    trof = _make_solid_material("mat_sanhb_troffer_led", (0.97, 0.99, 1.0, 1.0), roughness=0.18, metallic=0.0)
    bsdf_t = trof.node_tree.nodes.get("Principled BSDF")
    if bsdf_t is not None:
        bsdf_t.inputs["Emission Color"].default_value = (0.97, 0.99, 1.0, 1.0)
        bsdf_t.inputs["Emission Strength"].default_value = 1.30
    mats["mat_sanhb_troffer_led"] = trof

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
        ("Area_SanhB_West", (56.0, 82.0, 3.68), (16.0, 10.0), 620.0, (1.0, 0.97, 0.92), (0.0, 0.0, 0.0)),
        ("Area_SanhB_Core", (80.0, 82.5, 3.68), (14.0, 10.0), 720.0, (1.0, 0.97, 0.92), (0.0, 0.0, 0.0)),
        ("Area_SanhB_WideLobby", (96.8, 84.0, 3.68), (9.6, 13.0), 820.0, (1.0, 0.97, 0.93), (0.0, 0.0, 0.0)),
        ("Area_SanhB_Stairwell", (99.4, 94.8, 3.68), (4.6, 6.2), 540.0, (1.0, 0.98, 0.94), (0.0, 0.0, 0.0)),
        ("Area_SanhB_BasementPit", (100.62, 93.8, 2.35), (1.6, 3.6), 190.0, (0.95, 0.97, 1.0), (0.0, 0.0, 0.0)),
        ("Area_SanhB_Timix", (116.0, 78.6, 3.68), (16.0, 7.0), 680.0, (1.0, 0.95, 0.88), (0.0, 0.0, 0.0)),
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
