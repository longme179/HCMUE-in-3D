#!/usr/bin/env python3
"""Build 500m District 5 urban context around HCMUE (280 An Duong Vuong, HCMC)
with high architectural detail on the 3 iconic neighboring campuses:
  1. Truong Dai hoc Sai Gon (SGU - 273 An Duong Vuong)
  2. Truong Dai hoc Khoa hoc Tu nhien (HCMUS - 227 Nguyen Van Cu)
  3. Truong THPT Chuyen Le Hong Phong (235 Nguyen Van Cu)
plus Ho Boi Lam Son, The Everrich Infinity, Nowzone, Hotel Nikko Saigon,
Nha tho Cho Quan, TH Thuc hanh Sai Gon, and the full 500m OSM District 5
building & road network.

Outputs:
  - models/city_context_500m.blend
  - models/city_context_500m.glb (Draco compressed)
  - <video-factory>/assets/three_studio/stages/city_context_500m.glb
  - renders/11_city_context_500m_aerial.png
  - renders/12_neighbors_sgu_hcmus_lhp.png
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from PIL import Image, ImageDraw, ImageFont

OSM_PATH = REPO_ROOT / "research" / "raw" / "osm_district5_500m.json"
MICRO_PATH = REPO_ROOT / "data" / "campus_micro_data.json"
MODELS_DIR = REPO_ROOT / "models"
RENDERS_DIR = REPO_ROOT / "renders"
TEX_DIR = MODELS_DIR / "textures"
VF_STAGES_DIR = Path("/home/kimhoanglong/video-factory/assets/three_studio/stages")

# Exact 1:1 HCMUE coordinate frame (verified max error < 0.18m vs boundaryPolygonM)
LAT0 = 10.7606554
LON0 = 106.6816503
ROT_DEG = 22.32
RAD = math.radians(ROT_DEG)
COS_R = math.cos(RAD)
SIN_R = math.sin(RAD)
M_PER_DEG_LAT = (
    111132.92
    - 559.82 * math.cos(2.0 * math.radians(LAT0))
    + 1.175 * math.cos(4.0 * math.radians(LAT0))
)
M_PER_DEG_LON = (
    111412.84 * math.cos(math.radians(LAT0))
    - 93.5 * math.cos(3.0 * math.radians(LAT0))
)

CAMPUS_CX = 86.1
CAMPUS_CY = 137.3
CITY_RADIUS_M = 540.0

# Already modeled inside HCMUE campus_full.glb (must exclude to prevent overlap)
HCMUE_EXCLUDED_WAYS = {
    140703173,
    1085632348,  # Enclave #9 (HCMUS Nuclear Physics West)
    1184231460,  # Enclave #10 (HCMUS Nuclear Lab)
    1042586778,  # HCMUE Colonial THTH mid
    1085632340,  # HCMUE Block J
    1085632341,  # HCMUE Block I
    1085632339,  # HCMUE Block H
}

HERO_CAMPUS_IDS = {
    "SGU": 152993734,
    "HCMUS": 140703186,
    "LHP": 140703181,
    "LAM_SON_POOL": 140703177,
    "LAM_SON_FIELD": 140703175,
    "THTH_SG": 140703185,
}


def latlon_to_xy(lat: float, lon: float) -> tuple[float, float]:
    e = (lon - LON0) * M_PER_DEG_LON
    n = (lat - LAT0) * M_PER_DEG_LAT
    return (e * COS_R + n * SIN_R, -e * SIN_R + n * COS_R)


def pt_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi
        ):
            inside = not inside
        j = i
    return inside


def poly_area_signed(pts: list[tuple[float, float]]) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def ensure_ccw(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    clean = list(pts)
    if len(clean) >= 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-3:
        clean.pop()
    # Deduplicate consecutive points
    out: list[tuple[float, float]] = []
    for p in clean:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 0.08:
            out.append(p)
    if len(out) >= 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 0.08:
        out.pop()
    if len(out) >= 3 and poly_area_signed(out) < 0.0:
        out.reverse()
    return out


def poly_bbox(pts: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def poly_centroid(pts: list[tuple[float, float]]) -> tuple[float, float]:
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def det_hash(key: Any) -> float:
    h = hashlib.md5(str(key).encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big") / float(0xFFFFFFFF)


# ---------------------------------------------------------------------------
# Material & Signage Builder
# ---------------------------------------------------------------------------
FONT_CANDIDATES = [
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/gnu-free/FreeSansBold.ttf",
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    "/usr/share/fonts/noto/NotoSans-Bold.ttf",
]


def _pick_font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _make_sign_material(
    name: str,
    filename: str,
    lines: list[tuple[str, int, tuple[int, int, int]]],
    bg_rgb: tuple[int, int, int],
    border_rgb: tuple[int, int, int] | None = None,
    size_px: tuple[int, int] = (1024, 256),
) -> bpy.types.Material:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    out_path = TEX_DIR / filename
    img = Image.new("RGB", size_px, bg_rgb)
    draw = ImageDraw.Draw(img)
    w, h = size_px
    if border_rgb is not None:
        draw.rectangle([6, 6, w - 7, h - 7], outline=border_rgb, width=6)

    total_h = 0
    rendered: list[tuple[str, ImageFont.FreeTypeFont, tuple[int, int, int], int, int]] = []
    for txt, sz, col in lines:
        font = _pick_font(sz)
        bb = draw.textbbox((0, 0), txt, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        while tw > w - 48 and sz > 16:
            sz -= 4
            font = _pick_font(sz)
            bb = draw.textbbox((0, 0), txt, font=font)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
        rendered.append((txt, font, col, tw, th))
        total_h += th + 12

    y_cur = max(12, (h - total_h) // 2)
    for txt, font, col, tw, th in rendered:
        draw.text(((w - tw) // 2, y_cur), txt, font=font, fill=col)
        y_cur += th + 12
    img.save(out_path, format="PNG", optimize=True)

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.42
    tex = nt.nodes.new("ShaderNodeTexImage")
    bpy_img = bpy.data.images.load(str(out_path), check_existing=True)
    bpy_img.pack()
    tex.image = bpy_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_pbr_mat(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.72,
    metallic: float = 0.0,
    coat: float = 0.0,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def build_city_materials() -> dict[str, bpy.types.Material]:
    m: dict[str, bpy.types.Material] = {}
    # Heritage & Hero Campus Walls
    m["sgu_ochre"] = _make_pbr_mat("city_sgu_ochre", (0.76, 0.56, 0.22, 1.0), 0.78)
    m["sgu_plinth_sage"] = _make_pbr_mat("city_sgu_plinth_sage", (0.34, 0.44, 0.34, 1.0), 0.82)
    m["sgu_modern_cream"] = _make_pbr_mat("city_sgu_modern_cream", (0.86, 0.82, 0.70, 1.0), 0.74)
    m["sgu_royal_blue"] = _make_pbr_mat("city_sgu_royal_blue", (0.07, 0.23, 0.58, 1.0), 0.42, coat=0.18)

    m["hcmus_terracotta"] = _make_pbr_mat("city_hcmus_terracotta", (0.72, 0.31, 0.16, 1.0), 0.72)
    m["hcmus_tower_white"] = _make_pbr_mat("city_hcmus_tower_white", (0.86, 0.85, 0.81, 1.0), 0.68)
    m["hcmus_tan_spandrel"] = _make_pbr_mat("city_hcmus_tan_spandrel", (0.71, 0.66, 0.57, 1.0), 0.66)
    m["hcmus_butter_yellow"] = _make_pbr_mat("city_hcmus_butter_yellow", (0.82, 0.68, 0.34, 1.0), 0.76)
    m["hcmus_wing_beige"] = _make_pbr_mat("city_hcmus_wing_beige", (0.80, 0.76, 0.67, 1.0), 0.76)
    m["hcmus_louver_grey"] = _make_pbr_mat("city_hcmus_louver_grey", (0.36, 0.39, 0.42, 1.0), 0.48, metallic=0.25)

    m["lhp_ivory"] = _make_pbr_mat("city_lhp_ivory", (0.89, 0.84, 0.72, 1.0), 0.74)
    m["lhp_mustard"] = _make_pbr_mat("city_lhp_mustard", (0.78, 0.59, 0.24, 1.0), 0.76)
    m["lhp_shutter_green"] = _make_pbr_mat("city_lhp_shutter_green", (0.14, 0.26, 0.16, 1.0), 0.64)
    m["lhp_plinth_charcoal"] = _make_pbr_mat("city_lhp_plinth_charcoal", (0.20, 0.21, 0.22, 1.0), 0.84)

    # Shared Architectural Trims, Roofs, Glass, Metal
    m["trim_white"] = _make_pbr_mat("city_trim_white", (0.93, 0.92, 0.89, 1.0), 0.62)
    m["clay_tile_red"] = _make_pbr_mat("city_clay_tile_red", (0.64, 0.20, 0.11, 1.0), 0.68)
    m["clay_tile_bright"] = _make_pbr_mat("city_clay_tile_bright", (0.72, 0.25, 0.12, 1.0), 0.64)
    m["wood_brown"] = _make_pbr_mat("city_wood_brown", (0.24, 0.14, 0.08, 1.0), 0.74)
    m["iron_dark"] = _make_pbr_mat("city_iron_dark", (0.11, 0.12, 0.13, 1.0), 0.42, metallic=0.65)
    m["gold_accent"] = _make_pbr_mat("city_gold_accent", (0.86, 0.68, 0.22, 1.0), 0.30, metallic=0.78)
    m["glass_dark"] = _make_pbr_mat("city_glass_dark", (0.09, 0.18, 0.24, 1.0), 0.14, metallic=0.18, coat=0.4)
    m["glass_sky"] = _make_pbr_mat("city_glass_sky", (0.18, 0.34, 0.46, 1.0), 0.12, metallic=0.22, coat=0.5)
    m["roof_concrete"] = _make_pbr_mat("city_roof_concrete", (0.50, 0.51, 0.50, 1.0), 0.88)
    m["roof_metal_blue"] = _make_pbr_mat("city_roof_metal_blue", (0.14, 0.32, 0.54, 1.0), 0.46, metallic=0.35)
    m["roof_metal_red"] = _make_pbr_mat("city_roof_metal_red", (0.54, 0.18, 0.15, 1.0), 0.48, metallic=0.30)
    m["roof_dark"] = _make_pbr_mat("city_roof_dark", (0.18, 0.20, 0.23, 1.0), 0.68)

    # Saigon Urban Fabric Palettes (500m surroundings)
    m["urban_cream"] = _make_pbr_mat("city_urban_cream", (0.84, 0.80, 0.72, 1.0), 0.80)
    m["urban_ochre"] = _make_pbr_mat("city_urban_ochre", (0.80, 0.70, 0.50, 1.0), 0.80)
    m["urban_mint"] = _make_pbr_mat("city_urban_mint", (0.68, 0.78, 0.73, 1.0), 0.80)
    m["urban_pale_blue"] = _make_pbr_mat("city_urban_pale_blue", (0.69, 0.76, 0.82, 1.0), 0.78)
    m["urban_rose"] = _make_pbr_mat("city_urban_rose", (0.82, 0.70, 0.66, 1.0), 0.80)
    m["urban_grey"] = _make_pbr_mat("city_urban_grey", (0.66, 0.67, 0.68, 1.0), 0.78)
    m["nowzone_orange"] = _make_pbr_mat("city_nowzone_orange", (0.85, 0.36, 0.10, 1.0), 0.44, coat=0.2)

    # Ground, Roads, Water, Foliage
    m["asphalt_road"] = _make_pbr_mat("city_asphalt_road", (0.16, 0.17, 0.18, 1.0), 0.90)
    m["sidewalk_paver"] = _make_pbr_mat("city_sidewalk_paver", (0.58, 0.56, 0.52, 1.0), 0.86)
    m["campus_yard"] = _make_pbr_mat("city_campus_yard", (0.62, 0.60, 0.55, 1.0), 0.84)
    m["city_apron"] = _make_pbr_mat("city_apron_ground", (0.38, 0.39, 0.37, 1.0), 0.94)
    m["grass_lawn"] = _make_pbr_mat("city_grass_lawn", (0.20, 0.44, 0.18, 1.0), 0.90)
    m["pool_water"] = _make_pbr_mat("city_pool_water", (0.06, 0.54, 0.78, 1.0), 0.12, coat=0.6)
    m["tree_foliage_a"] = _make_pbr_mat("city_tree_foliage_a", (0.16, 0.38, 0.14, 1.0), 0.84)
    m["tree_foliage_b"] = _make_pbr_mat("city_tree_foliage_b", (0.22, 0.44, 0.17, 1.0), 0.84)
    m["tree_trunk"] = _make_pbr_mat("city_tree_trunk", (0.28, 0.20, 0.14, 1.0), 0.90)

    # Signage Textures
    m["sign_sgu_gate"] = _make_sign_material(
        "city_sign_sgu_gate",
        "city_sign_sgu_gate.png",
        [
            ("ỦY BAN NHÂN DÂN THÀNH PHỐ HỒ CHÍ MINH", 28, (235, 245, 255)),
            ("TRƯỜNG ĐẠI HỌC SÀI GÒN", 62, (255, 255, 255)),
            ("SAIGON UNIVERSITY • 273 AN DƯƠNG VƯƠNG", 26, (255, 224, 120)),
        ],
        bg_rgb=(16, 56, 148),
        border_rgb=(245, 245, 245),
    )
    m["sign_hcmus_gate"] = _make_sign_material(
        "city_sign_hcmus_gate",
        "city_sign_hcmus_gate.png",
        [
            ("ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH", 28, (230, 242, 255)),
            ("TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN", 54, (255, 255, 255)),
            ("HCMUS • UNIVERSITY OF SCIENCE • 227 NGUYỄN VĂN CỪ", 24, (255, 215, 110)),
        ],
        bg_rgb=(12, 66, 152),
        border_rgb=(255, 255, 255),
    )
    m["sign_lhp_gate"] = _make_sign_material(
        "city_sign_lhp_gate",
        "city_sign_lhp_gate.png",
        [
            ("SỞ GIÁO DỤC VÀ ĐÀO TẠO THÀNH PHỐ HỒ CHÍ MINH", 26, (240, 248, 255)),
            ("TRƯỜNG THPT CHUYÊN LÊ HỒNG PHONG", 54, (255, 248, 215)),
            ("235 NGUYỄN VĂN CỪ • THÀNH LẬP 1927", 26, (255, 225, 140)),
        ],
        bg_rgb=(14, 92, 118),
        border_rgb=(245, 232, 180),
    )
    m["sign_nowzone"] = _make_sign_material(
        "city_sign_nowzone",
        "city_sign_nowzone.png",
        [("NOWZONE FASHION MALL", 64, (255, 255, 255))],
        bg_rgb=(220, 86, 20),
        border_rgb=(255, 255, 255),
        size_px=(1024, 192),
    )
    m["sign_nikko"] = _make_sign_material(
        "city_sign_nikko",
        "city_sign_nikko.png",
        [("HOTEL NIKKO SAIGON", 58, (255, 255, 255))],
        bg_rgb=(24, 34, 52),
        border_rgb=(205, 180, 120),
        size_px=(1024, 192),
    )
    return m


# ---------------------------------------------------------------------------
# Fast Material-Batched BMesh Accumulator (keeps GLB ~30 draw calls!)
# ---------------------------------------------------------------------------
class CityBatcher:
    """Accumulates geometry into per-material BMesh buckets so the final
    500m city exports as ~30 clean merged meshes with 100% box-projected UVs."""

    def __init__(self, materials: dict[str, bpy.types.Material]) -> None:
        self.materials = materials
        self.buckets: dict[str, bmesh.types.BMesh] = {}

    def _bm(self, mat_key: str) -> bmesh.types.BMesh:
        bm = self.buckets.get(mat_key)
        if bm is None:
            bm = bmesh.new()
            self.buckets[mat_key] = bm
        return bm

    def add_box(
        self,
        mat_key: str,
        cx: float,
        cy: float,
        z0: float,
        sx: float,
        sy: float,
        sz: float,
        yaw_rad: float = 0.0,
    ) -> None:
        if sx <= 0.01 or sy <= 0.01 or sz <= 0.01:
            return
        bm = self._bm(mat_key)
        m = (
            Matrix.Translation((cx, cy, z0 + sz * 0.5))
            @ Matrix.Rotation(yaw_rad, 4, "Z")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)

    def add_cylinder(
        self,
        mat_key: str,
        cx: float,
        cy: float,
        z0: float,
        r1: float,
        r2: float,
        h: float,
        segs: int = 10,
    ) -> None:
        if h <= 0.01:
            return
        bm = self._bm(mat_key)
        m = Matrix.Translation((cx, cy, z0 + h * 0.5))
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r1,
            radius2=r2,
            depth=h,
            matrix=m,
        )

    def add_pyramid(
        self,
        mat_key: str,
        cx: float,
        cy: float,
        z0: float,
        sx: float,
        sy: float,
        h: float,
        top_scale: float = 0.04,
        yaw_rad: float = 0.0,
    ) -> None:
        bm = self._bm(mat_key)
        rot = Matrix.Rotation(yaw_rad, 4, "Z")
        t = Matrix.Translation((cx, cy, z0))
        hx, hy = sx * 0.5, sy * 0.5
        tx, ty = hx * top_scale, hy * top_scale
        b_pts = [(-hx, -hy, 0.0), (hx, -hy, 0.0), (hx, hy, 0.0), (-hx, hy, 0.0)]
        t_pts = [(-tx, -ty, h), (tx, -ty, h), (tx, ty, h), (-tx, ty, h)]
        vb = [bm.verts.new(t @ rot @ Vector(p)) for p in b_pts]
        vt = [bm.verts.new(t @ rot @ Vector(p)) for p in t_pts]
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
        bm.faces.new((vt[0], vt[1], vt[2], vt[3]))
        bm.faces.new((vb[3], vb[2], vb[1], vb[0]))

    def add_hipped_roof(
        self,
        mat_key: str,
        cx: float,
        cy: float,
        z0: float,
        sx: float,
        sy: float,
        h: float,
        overhang: float = 0.65,
        yaw_rad: float = 0.0,
        gable: bool = False,
    ) -> None:
        """Steep Indochine/colonial hipped or gabled roof box with overhang."""
        bm = self._bm(mat_key)
        rot = Matrix.Rotation(yaw_rad, 4, "Z")
        t = Matrix.Translation((cx, cy, z0))
        hx = sx * 0.5 + overhang
        hy = sy * 0.5 + overhang
        # Ridge runs along longer axis
        if sx >= sy:
            rx = hx if gable else max(0.25, hx - hy * 0.85)
            ry = 0.08
        else:
            rx = 0.08
            ry = hy if gable else max(0.25, hy - hx * 0.85)
        b_pts = [(-hx, -hy, 0.0), (hx, -hy, 0.0), (hx, hy, 0.0), (-hx, hy, 0.0)]
        t_pts = [(-rx, -ry, h), (rx, -ry, h), (rx, ry, h), (-rx, ry, h)]
        vb = [bm.verts.new(t @ rot @ Vector(p)) for p in b_pts]
        vt = [bm.verts.new(t @ rot @ Vector(p)) for p in t_pts]
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
        bm.faces.new((vt[0], vt[1], vt[2], vt[3]))
        bm.faces.new((vb[3], vb[2], vb[1], vb[0]))

    def add_prism_poly(
        self,
        mat_key: str,
        pts_2d: list[tuple[float, float]],
        z0: float,
        z1: float,
    ) -> None:
        pts = ensure_ccw(pts_2d)
        if len(pts) < 3 or z1 <= z0 + 0.01:
            return
        bm = self._bm(mat_key)
        vb = [bm.verts.new((x, y, z0)) for x, y in pts]
        vt = [bm.verts.new((x, y, z1)) for x, y in pts]
        n = len(pts)
        for i in range(n):
            ni = (i + 1) % n
            try:
                bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
            except ValueError:
                pass
        # Top cap via earclip triangulation so concave polygons never glitch
        try:
            top_f = bm.faces.new(vt)
            bmesh.ops.triangulate(bm, faces=[top_f])
        except ValueError:
            pass

    def add_flat_poly(
        self,
        mat_key: str,
        pts_2d: list[tuple[float, float]],
        z: float,
    ) -> None:
        pts = ensure_ccw(pts_2d)
        if len(pts) < 3:
            return
        bm = self._bm(mat_key)
        verts = [bm.verts.new((x, y, z)) for x, y in pts]
        try:
            f = bm.faces.new(verts)
            bmesh.ops.triangulate(bm, faces=[f])
        except ValueError:
            pass

    def add_road_strip(
        self,
        mat_key: str,
        pts_2d: list[tuple[float, float]],
        width: float,
        z: float,
    ) -> None:
        if len(pts_2d) < 2:
            return
        bm = self._bm(mat_key)
        hw = width * 0.5
        for i in range(len(pts_2d) - 1):
            x0, y0 = pts_2d[i]
            x1, y1 = pts_2d[i + 1]
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy)
            if L < 0.25:
                continue
            nx, ny = -dy / L * hw, dx / L * hw
            # Slight overlap along segment ends to seal corners
            ex, ey = dx / L * (hw * 0.45), dy / L * (hw * 0.45)
            v0 = bm.verts.new((x0 - ex - nx, y0 - ey - ny, z))
            v1 = bm.verts.new((x1 + ex - nx, y1 + ey - ny, z))
            v2 = bm.verts.new((x1 + ex + nx, y1 + ey + ny, z))
            v3 = bm.verts.new((x0 - ex + nx, y0 - ey + ny, z))
            try:
                bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                pass

    def add_tree(
        self,
        x: float,
        y: float,
        z0: float = 0.0,
        scale: float = 1.0,
        variant: int = 0,
    ) -> None:
        trunk_h = 3.2 * scale
        self.add_cylinder("tree_trunk", x, y, z0, 0.24 * scale, 0.16 * scale, trunk_h, segs=6)
        fol = "tree_foliage_a" if variant % 2 == 0 else "tree_foliage_b"
        bm = self._bm(fol)
        r = 2.45 * scale
        m1 = Matrix.Translation((x, y, z0 + trunk_h + r * 0.62)) @ Matrix.Diagonal((r * 1.15, r * 1.10, r * 0.82, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m1)
        m2 = Matrix.Translation((x + r * 0.45, y - r * 0.30, z0 + trunk_h + r * 0.35)) @ Matrix.Diagonal((r * 0.72, r * 0.70, r * 0.62, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m2)

    def add_arch_colonnade_row(
        self,
        wall_mat: str,
        trim_mat: str,
        recess_mat: str,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        z0: float,
        h: float,
        n_bays: int,
        depth: float = 0.55,
        outward_sign: float = 1.0,
    ) -> None:
        """Builds a rhythmic row of piers + curved-head spandrel arches + white trim
        + recessed shadow/shutter openings along any arbitrary line (x0,y0)->(x1,y1)."""
        dx, dy = x1 - x0, y1 - y0
        total_len = math.hypot(dx, dy)
        if total_len < 1.0 or n_bays < 1:
            return
        yaw = math.atan2(dy, dx)
        # Normal pointing outward
        nx = (-dy / total_len) * outward_sign
        ny = (dx / total_len) * outward_sign
        bay_w = total_len / n_bays
        pier_w = max(0.32, min(0.55, bay_w * 0.22))
        spandrel_h = h * 0.26
        arch_z_mid = z0 + h - spandrel_h

        # Continuous recessed shutter/void backing slightly behind piers
        mx, my = (x0 + x1) * 0.5 - nx * (depth * 0.55), (y0 + y1) * 0.5 - ny * (depth * 0.55)
        self.add_box(recess_mat, mx, my, z0 + 0.15, total_len - 0.3, 0.22, h - 0.25, yaw_rad=yaw)

        # Piers
        for i in range(n_bays + 1):
            t = i / n_bays
            px = x0 + dx * t
            py = y0 + dy * t
            self.add_box(wall_mat, px, py, z0, pier_w, depth, h, yaw_rad=yaw)
            # Crisp white base plinth & capital impost
            self.add_box(trim_mat, px, py, z0, pier_w + 0.10, depth + 0.08, 0.32, yaw_rad=yaw)
            self.add_box(trim_mat, px, py, arch_z_mid - 0.10, pier_w + 0.12, depth + 0.10, 0.18, yaw_rad=yaw)

        # Continuous top entablature & white cornice
        cx_line = (x0 + x1) * 0.5
        cy_line = (y0 + y1) * 0.5
        self.add_box(wall_mat, cx_line, cy_line, arch_z_mid + spandrel_h * 0.42, total_len + 0.1, depth, spandrel_h * 0.58, yaw_rad=yaw)
        self.add_box(trim_mat, cx_line, cy_line, z0 + h - 0.14, total_len + 0.25, depth + 0.18, 0.20, yaw_rad=yaw)

        # Stepped arch haunches inside each bay (reads crisply as semicircular Romanesque arches!)
        for i in range(n_bays):
            t_mid = (i + 0.5) / n_bays
            bx = x0 + dx * t_mid
            by = y0 + dy * t_mid
            clear_w = max(0.4, bay_w - pier_w)
            ux, uy = dx / total_len, dy / total_len
            # Left & right curved haunch blocks
            for sgn in (-1.0, 1.0):
                hx1 = bx + ux * sgn * (clear_w * 0.38)
                hy1 = by + uy * sgn * (clear_w * 0.38)
                self.add_box(wall_mat, hx1, hy1, arch_z_mid, clear_w * 0.25, depth, spandrel_h * 0.55, yaw_rad=yaw)
                self.add_box(trim_mat, hx1, hy1, arch_z_mid - 0.04, clear_w * 0.27, depth + 0.08, 0.10, yaw_rad=yaw)
                hx2 = bx + ux * sgn * (clear_w * 0.22)
                hy2 = by + uy * sgn * (clear_w * 0.22)
                self.add_box(wall_mat, hx2, hy2, arch_z_mid + spandrel_h * 0.28, clear_w * 0.20, depth, spandrel_h * 0.28, yaw_rad=yaw)

    def add_sign_panel(
        self,
        mat_key: str,
        cx: float,
        cy: float,
        cz: float,
        width: float,
        height: float,
        yaw_rad: float,
        collection: bpy.types.Collection,
        obj_name: str,
    ) -> None:
        """Creates a dedicated UV-mapped textured sign quad facing +Y rotated by yaw_rad."""
        mesh = bpy.data.meshes.new(obj_name)
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        hw, hh = width * 0.5, height * 0.5
        # Local plane in XZ facing -Y (or +Y): we create front & back so readable from both sides!
        v0 = bm.verts.new((-hw, 0.0, -hh))
        v1 = bm.verts.new((hw, 0.0, -hh))
        v2 = bm.verts.new((hw, 0.0, hh))
        v3 = bm.verts.new((-hw, 0.0, hh))
        f_front = bm.faces.new((v0, v1, v2, v3))
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for loop, uv in zip(f_front.loops, uvs):
            loop[uv_layer].uv = uv
        # Back face slightly offset so both sides are textured cleanly
        b0 = bm.verts.new((hw, 0.08, -hh))
        b1 = bm.verts.new((-hw, 0.08, -hh))
        b2 = bm.verts.new((-hw, 0.08, hh))
        b3 = bm.verts.new((hw, 0.08, hh))
        f_back = bm.faces.new((b0, b1, b2, b3))
        for loop, uv in zip(f_back.loops, uvs):
            loop[uv_layer].uv = uv
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(obj_name, mesh)
        obj.location = (cx, cy, cz)
        obj.rotation_euler = (0.0, 0.0, yaw_rad)
        obj.data.materials.append(self.materials[mat_key])
        collection.objects.link(obj)

    def finalize_into_collection(self, collection: bpy.types.Collection) -> list[bpy.types.Object]:
        objs: list[bpy.types.Object] = []
        for mat_key, bm in self.buckets.items():
            if len(bm.verts) == 0 or len(bm.faces) == 0:
                bm.free()
                continue
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            # World-space metric box-projected UVs (100% UV coverage for Three.js PBR)
            uv_layer = bm.loops.layers.uv.verify()
            scale = 0.25
            for face in bm.faces:
                n = face.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in face.loops:
                    co = loop.vert.co
                    if az >= ax and az >= ay:
                        u, v = co.x * scale, co.y * scale
                    elif ax >= ay:
                        u, v = co.y * scale, co.z * scale
                    else:
                        u, v = co.x * scale, co.z * scale
                    loop[uv_layer].uv = (u, v)

            mesh = bpy.data.meshes.new(f"City500m_{mat_key}")
            bm.to_mesh(mesh)
            bm.free()
            obj = bpy.data.objects.new(f"City500m_{mat_key}", mesh)
            obj.data.materials.append(self.materials[mat_key])
            collection.objects.link(obj)
            objs.append(obj)
        return objs


# ---------------------------------------------------------------------------
# Hero Campus 1: SGU (Truong Dai hoc Sai Gon - 273 An Duong Vuong)
# ---------------------------------------------------------------------------
def build_sgu_campus(
    batch: CityBatcher,
    ways: dict[int, dict[str, Any]],
    nodes: dict[int, tuple[float, float]],
    sign_col: bpy.types.Collection,
    handled_ways: set[int],
) -> None:
    sgu_id = HERO_CAMPUS_IDS["SGU"]
    if sgu_id not in ways:
        return
    campus_pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[sgu_id]["nodes"] if nid in nodes])
    batch.add_flat_poly("campus_yard", campus_pts, -0.02)

    # Perimeter street fence along An Duong Vuong (North edge of SGU at Y ~ -28.5)
    # Main axial gate sits around X = 22..36 facing HCMUE Block A directly across ADV!
    gate_cx, gate_y = 28.0, -28.8
    # Fence west & east of gate
    for seg_x0, seg_x1 in [(-120.0, gate_cx - 7.5), (gate_cx + 7.5, 165.0)]:
        seg_len = seg_x1 - seg_x0
        batch.add_box("sgu_modern_cream", (seg_x0 + seg_x1) * 0.5, gate_y, 0.0, seg_len, 0.35, 0.95)
        batch.add_box("iron_dark", (seg_x0 + seg_x1) * 0.5, gate_y, 0.95, seg_len, 0.12, 1.45)
        n_posts = max(2, int(seg_len / 6.0))
        for k in range(n_posts + 1):
            px = seg_x0 + seg_len * (k / n_posts)
            batch.add_box("sgu_modern_cream", px, gate_y, 0.0, 0.52, 0.52, 2.65)
            batch.add_box("trim_white", px, gate_y, 2.65, 0.62, 0.62, 0.18)

    # Grand SGU Main Gate Pillars + Royal-Blue Overhead Sign Board + Guardhouse
    for sx in (-6.5, 6.5):
        batch.add_box("sgu_modern_cream", gate_cx + sx, gate_y, 0.0, 1.35, 1.35, 5.6)
        batch.add_box("trim_white", gate_cx + sx, gate_y, 5.6, 1.55, 1.55, 0.28)
    # Royal-blue sign fascia beam
    batch.add_box("sgu_royal_blue", gate_cx, gate_y, 4.15, 15.2, 0.72, 1.95)
    batch.add_sign_panel("sign_sgu_gate", gate_cx, gate_y + 0.42, 5.12, 14.6, 1.80, math.pi, sign_col, "Sign_SGU_MainGate")
    # Black iron gate leaves (partially open)
    batch.add_box("iron_dark", gate_cx - 4.4, gate_y - 0.1, 0.1, 3.6, 0.10, 2.6)
    batch.add_box("iron_dark", gate_cx + 4.4, gate_y - 0.1, 0.1, 3.6, 0.10, 2.6)
    # 1-story red clay-tile guardhouse inside on the right (West when entering South)
    batch.add_box("sgu_ochre", gate_cx - 9.2, gate_y - 4.2, 0.0, 4.6, 3.8, 3.1)
    batch.add_box("sgu_plinth_sage", gate_cx - 9.2, gate_y - 4.2, 0.0, 4.75, 3.95, 0.65)
    batch.add_hipped_roof("clay_tile_red", gate_cx - 9.2, gate_y - 4.2, 3.1, 4.6, 3.8, 1.65, overhang=0.55)

    # Helper to build authentic 2F French-Chinese Colonial Heritage Wing (Toa C & Toa B)
    def build_sgu_colonial_block(wid: int, has_clock_tower: bool) -> None:
        if wid not in ways:
            return
        handled_ways.add(wid)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        w, d = x1 - x0, y1 - y0
        h_g, h_2 = 4.4, 4.0
        h_tot = h_g + h_2

        # Sage-green lower plinth + Ochre-yellow 2F main volume + White floor stringcourse & cornice
        batch.add_box("sgu_plinth_sage", cx, cy, 0.0, w + 0.3, d + 0.3, 1.05)
        batch.add_box("sgu_ochre", cx, cy, 1.0, w - 0.6, d - 0.6, h_tot - 1.0)
        batch.add_box("trim_white", cx, cy, h_g - 0.15, w + 0.35, d + 0.35, 0.32)
        batch.add_box("trim_white", cx, cy, h_tot - 0.20, w + 0.50, d + 0.50, 0.36)

        # Ground-floor arched colonnades on BOTH North & South facades + 2F veranda balustrade & shutters
        n_bays = max(10, int(w / 5.2))
        batch.add_arch_colonnade_row("sgu_ochre", "trim_white", "wood_brown", x0 + 1.0, y1, x1 - 1.0, y1, 0.0, h_g, n_bays, depth=0.65, outward_sign=-1.0)
        batch.add_arch_colonnade_row("sgu_ochre", "trim_white", "wood_brown", x0 + 1.0, y0, x1 - 1.0, y0, 0.0, h_g, n_bays, depth=0.65, outward_sign=1.0)
        # Red clay-tile pent-roof overhang over courtyard ground arcade
        batch.add_box("clay_tile_red", cx, y0 - 0.85, h_g - 0.35, w + 0.4, 1.9, 0.38)
        # 2F rhythmic dark wooden shuttered windows + white pilasters + veranda balustrade
        for i in range(n_bays):
            bx = x0 + 1.0 + (w - 2.0) * ((i + 0.5) / n_bays)
            for fy in (y1 + 0.05, y0 - 0.05):
                batch.add_box("wood_brown", bx, fy, h_g + 0.95, 1.65, 0.30, 2.35)
                batch.add_box("trim_white", bx, fy, h_g + 0.85, 1.95, 0.36, 0.16)
                batch.add_box("trim_white", bx, fy, h_g + 3.30, 1.95, 0.36, 0.18)
                # 2F baluster parapet
                batch.add_box("iron_dark", bx, fy, h_g + 0.18, 2.4, 0.14, 0.85)
        # Steep red clay-tile hipped roof + dark brown wooden eave bracket band
        batch.add_box("wood_brown", cx, cy, h_tot + 0.05, w + 1.4, d + 1.4, 0.24)
        batch.add_hipped_roof("clay_tile_red", cx, cy, h_tot + 0.18, w, d, 4.6, overhang=1.05)

        # Rooftop dormer windows along both slopes
        for k in (-3, -2, -1, 1, 2, 3):
            dx_d = cx + k * (w * 0.125)
            for dy_s in (-d * 0.26, d * 0.26):
                batch.add_box("trim_white", dx_d, cy + dy_s, h_tot + 1.2, 1.85, 1.8, 1.9)
                batch.add_box("wood_brown", dx_d, cy + dy_s + (0.85 if dy_s > 0 else -0.85), h_tot + 1.45, 1.15, 0.25, 1.25)
                batch.add_hipped_roof("clay_tile_red", dx_d, cy + dy_s, h_tot + 3.1, 1.95, 1.9, 0.95, overhang=0.28)

        # Central arched pediment + iconic SGU square clock tower / cupola & spire!
        if has_clock_tower:
            # Curved/arched gable pediment facing ADV (+Y)
            batch.add_box("sgu_ochre", cx, y1 + 0.45, h_tot - 0.2, 11.5, 1.6, 3.6)
            batch.add_box("trim_white", cx, y1 + 0.65, h_tot + 3.35, 12.2, 1.8, 0.45)
            batch.add_cylinder("trim_white", cx, y1 + 0.55, h_tot + 1.5, 2.8, 2.8, 0.35, segs=12)
            # Circular blue-white SGU emblem on front pediment
            batch.add_box("sgu_royal_blue", cx, y1 + 1.32, h_tot + 0.95, 2.1, 0.22, 2.1)
            batch.add_box("trim_white", cx, y1 + 1.42, h_tot + 1.35, 1.3, 0.16, 1.3)
            # Raised square clock tower cupola
            tw = 6.2
            z_tw = h_tot + 3.2
            batch.add_box("sgu_ochre", cx, cy + 1.5, z_tw, tw, tw, 5.2)
            batch.add_box("trim_white", cx, cy + 1.5, z_tw + 5.1, tw + 0.55, tw + 0.55, 0.38)
            # Clock faces on all 4 sides
            for ox, oy in ((0, tw * 0.52), (0, -tw * 0.52), (tw * 0.52, 0), (-tw * 0.52, 0)):
                batch.add_box("trim_white", cx + ox, cy + 1.5 + oy, z_tw + 1.7, 2.2 if oy != 0 else 0.24, 0.24 if oy != 0 else 2.2, 2.2)
                batch.add_box("iron_dark", cx + ox * 1.03, cy + 1.5 + oy * 1.03, z_tw + 2.45, 0.18 if oy != 0 else 0.28, 0.28 if oy != 0 else 0.18, 0.78)
            # Pyramidal red clay-tile roof + spire finial
            batch.add_pyramid("clay_tile_red", cx, cy + 1.5, z_tw + 5.45, tw + 1.5, tw + 1.5, 4.4, top_scale=0.06)
            batch.add_cylinder("gold_accent", cx, cy + 1.5, z_tw + 9.8, 0.14, 0.04, 2.4, segs=8)

    build_sgu_colonial_block(1043347160, has_clock_tower=True)   # Toa C (Central Heritage w/ Clock Tower)
    build_sgu_colonial_block(1043347159, has_clock_tower=False)  # Toa B (South Heritage Wing)

    # 3F Perpendicular Ochre Gable Wing (Trung tam KLF - way 1043347158)
    if 1043347158 in ways:
        handled_ways.add(1043347158)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1043347158]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_box("sgu_plinth_sage", cx, cy, 0.0, w + 0.2, d + 0.2, 0.9)
        batch.add_box("sgu_ochre", cx, cy, 0.9, w, d, 11.4)
        for fl_z in (4.0, 8.0, 12.1):
            batch.add_box("trim_white", cx, cy, fl_z, w + 0.35, d + 0.35, 0.26)
        # 3 arched 3rd-floor windows facing West courtyard
        for ky in (-4.8, 0.0, 4.8):
            batch.add_box("wood_brown", x0 - 0.12, cy + ky, 8.8, 0.28, 2.0, 2.6)
            batch.add_box("trim_white", x0 - 0.14, cy + ky, 11.35, 0.34, 2.3, 0.24)
            batch.add_box("wood_brown", x0 - 0.12, cy + ky, 4.8, 0.28, 2.0, 2.3)
        # Ground-floor red clay-tile entrance canopy
        batch.add_box("clay_tile_red", x0 - 1.3, cy, 3.6, 2.6, 7.5, 0.42)
        batch.add_hipped_roof("clay_tile_red", cx, cy, 12.3, w, d, 3.8, overhang=0.75, gable=True)

    # Modern Gate-Side 5F Blocks: Toa hieu bo (1043347161) & Toa D (1043347162)
    def build_sgu_modern_block(wid: int, floors: int, add_royal_blue_tower: bool = False) -> None:
        if wid not in ways:
            return
        handled_ways.add(wid)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        fh = 3.5
        h_tot = floors * fh
        batch.add_prism_poly("sgu_modern_cream", pts, 0.0, h_tot)
        # Horizontal white trim bands & dark tinted ribbon windows per floor
        for fl in range(floors):
            zf = fl * fh
            batch.add_box("trim_white", cx, cy, zf + fh - 0.24, w + 0.35, d + 0.35, 0.26)
            if fl >= 1:
                batch.add_box("glass_dark", cx, y1 + 0.05, zf + 0.95, w - 2.4, 0.22, 1.75)
                batch.add_box("glass_dark", cx, y0 - 0.05, zf + 0.95, w - 2.4, 0.22, 1.75)
                batch.add_box("glass_dark", x0 - 0.05, cy, zf + 0.95, 0.22, d - 2.4, 1.75)
                batch.add_box("glass_dark", x1 + 0.05, cy, zf + 0.95, 0.22, d - 2.4, 1.75)
        batch.add_prism_poly("roof_concrete", pts, h_tot, h_tot + 0.45)
        # Prominent royal-blue vertical corner stair tower visible right beside SGU gate!
        if add_royal_blue_tower:
            batch.add_box("sgu_royal_blue", x1 - 3.6, y1 - 2.8, 0.0, 7.6, 6.4, h_tot + 2.8)
            batch.add_box("glass_sky", x1 - 3.6, y1 + 0.45, 2.0, 3.8, 0.28, h_tot - 1.5)
            batch.add_box("trim_white", x1 - 3.6, y1 - 2.8, h_tot + 2.8, 8.0, 6.8, 0.35)

    build_sgu_modern_block(1043347162, 5, add_royal_blue_tower=True)   # Toa D (right beside SGU gate!)
    build_sgu_modern_block(1043347161, 5, add_royal_blue_tower=False)  # Toa hieu bo (left beside SGU gate)
    build_sgu_modern_block(1043347156, 9, add_royal_blue_tower=False)  # Toa E (9F tower)
    build_sgu_modern_block(1043347155, 5, add_royal_blue_tower=False)  # Toa hoi truong A
    build_sgu_modern_block(1043358637, 4, add_royal_blue_tower=False)  # Toa A (93.6m south wing)

    # Remaining secondary SGU buildings
    for wid, fls, roof_m in [
        (1417141539, 2, "roof_metal_red"),
        (1043347163, 3, "clay_tile_red"),
        (1043347165, 3, "clay_tile_red"),
        (1043347167, 2, "clay_tile_red"),
        (1043347168, 4, "roof_concrete"),
        (1043358635, 3, "roof_concrete"),
        (1043358639, 3, "roof_concrete"),
        (1043358640, 2, "roof_concrete"),
        (1417141537, 2, "roof_concrete"),
        (1417141540, 1, "roof_metal_blue"),
        (1417141541, 1, "roof_metal_blue"),
    ]:
        if wid in ways and wid not in handled_ways:
            handled_ways.add(wid)
            pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
            h = fls * 3.4
            batch.add_prism_poly("sgu_modern_cream" if fls >= 3 else "sgu_ochre", pts, 0.0, h)
            batch.add_prism_poly(roof_m, pts, h, h + 0.45)

    # Central SGU courtyard shade trees + flagpole + lawns
    batch.add_box("grass_lawn", 22.0, -120.0, -0.01, 28.0, 22.0, 0.06)
    batch.add_cylinder("trim_white", 28.0, -118.0, 0.0, 0.10, 0.06, 11.0, segs=8)
    for tx, ty, sc in [
        (14.0, -56.0, 1.35), (36.0, -58.0, 1.25), (26.0, -76.0, 1.40),
        (10.0, -114.0, 1.50), (36.0, -122.0, 1.30), (20.0, -172.0, 1.35),
        (-38.0, -96.0, 1.25), (90.0, -95.0, 1.30),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, variant=int(abs(tx + ty)))


# ---------------------------------------------------------------------------
# Hero Campus 2: HCMUS (Truong Dai hoc Khoa hoc Tu nhien - 227 Nguyen Van Cu)
# ---------------------------------------------------------------------------
def build_hcmus_campus(
    batch: CityBatcher,
    ways: dict[int, dict[str, Any]],
    nodes: dict[int, tuple[float, float]],
    sign_col: bpy.types.Collection,
    handled_ways: set[int],
) -> None:
    hcmus_id = HERO_CAMPUS_IDS["HCMUS"]
    if hcmus_id not in ways:
        return
    campus_pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[hcmus_id]["nodes"] if nid in nodes])
    batch.add_flat_poly("campus_yard", campus_pts, -0.02)

    # Real 227 Nguyen Van Cu Streetfront Fence (East edge X ~ 176.8, Y = 140..230)
    # Cream posts with gold finials, low terracotta curb, black iron railings, dark-green iron gate,
    # terracotta concrete street sign + royal-blue/white HCMUS monument sign (NO curved Linh Trung canopy!)
    fx = 176.9
    gate_cy = 186.0
    for y_a, y_b in [(141.0, gate_cy - 6.0), (gate_cy + 6.0, 232.0)]:
        seg_l = y_b - y_a
        batch.add_box("hcmus_terracotta", fx, (y_a + y_b) * 0.5, 0.0, 0.40, seg_l, 0.85)
        batch.add_box("iron_dark", fx, (y_a + y_b) * 0.5, 0.85, 0.12, seg_l, 1.55)
        n_p = max(2, int(seg_l / 5.5))
        for k in range(n_p + 1):
            py = y_a + seg_l * (k / n_p)
            batch.add_box("hcmus_tower_white", fx, py, 0.0, 0.52, 0.52, 2.75)
            batch.add_pyramid("gold_accent", fx, py, 2.75, 0.46, 0.46, 0.36)
    # Dark-green iron main gate + Royal-blue & white HCMUS monument sign
    for sy in (-6.2, 6.2):
        batch.add_box("hcmus_tower_white", fx, gate_cy + sy, 0.0, 1.05, 1.05, 3.8)
        batch.add_pyramid("gold_accent", fx, gate_cy + sy, 3.8, 0.90, 0.90, 0.55)
    batch.add_box("lhp_shutter_green", fx - 0.15, gate_cy - 3.8, 0.1, 0.14, 3.8, 2.6)
    batch.add_box("lhp_shutter_green", fx - 0.15, gate_cy + 3.8, 0.1, 0.14, 3.8, 2.6)
    # Monument sign facing Nguyen Van Cu (+X)
    batch.add_box("sgu_royal_blue", fx + 0.65, gate_cy + 10.5, 0.0, 0.55, 7.6, 2.65)
    batch.add_box("hcmus_terracotta", fx + 0.65, gate_cy - 10.5, 0.0, 0.55, 5.2, 2.1)
    batch.add_sign_panel("sign_hcmus_gate", fx + 1.05, gate_cy + 10.5, 1.45, 7.2, 2.15, math.pi * 0.5, sign_col, "Sign_HCMUS_227NVC")

    # 1. Iconic 11-Story Tower I (way 330262016)
    if 330262016 in ways:
        handled_ways.add(330262016)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[330262016]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        h_base = 8.4       # 2-story terracotta base portico
        h_upper = 9 * 3.6  # 9 upper floors (levels 3-11) => 40.8m total!
        h_tot = h_base + h_upper

        # Base 2-story body + iconic bold TERRACOTTA-ORANGE 4-column projecting front portico (East, facing NVC)
        batch.add_box("hcmus_tower_white", cx, cy, 0.0, w - 1.5, d - 1.2, h_base)
        # Gray entrance steps + 4 monumental terracotta columns + bold terracotta frieze
        px_e = x1 + 1.8
        batch.add_box("roof_concrete", x1 + 1.5, cy, 0.0, 4.2, d * 0.72, 0.9)
        col_ys = [cy - d * 0.28, cy - d * 0.10, cy + d * 0.10, cy + d * 0.28]
        for cy_c in col_ys:
            batch.add_box("hcmus_terracotta", px_e, cy_c, 0.9, 1.15, 1.15, h_base - 0.9)
        batch.add_box("hcmus_terracotta", x1 + 0.8, cy, h_base - 1.75, 4.2, d * 0.74, 1.85)
        # Gold frieze accent lettering bar on terracotta portico
        batch.add_box("gold_accent", px_e + 1.15, cy, h_base - 1.05, 0.18, d * 0.62, 0.55)
        # White X-lattice decorative screens across 2nd portico level
        for idx in range(3):
            ym = 0.5 * (col_ys[idx] + col_ys[idx + 1])
            batch.add_box("trim_white", px_e - 0.15, ym, 4.3, 0.18, 4.8, 2.2)
            batch.add_box("glass_dark", px_e - 0.32, ym, 4.5, 0.16, 4.2, 1.8)

        # Upper Tower (Floors 3-11): Solid off-white flanking piers framing a gently bowed
        # 3-bay central curtain facade with pale-tan spandrels, dark tinted glass & HORIZONTAL gray louvers!
        pier_d = d * 0.22
        batch.add_box("hcmus_tower_white", cx, y0 + pier_d * 0.5, h_base, w, pier_d, h_upper)
        batch.add_box("hcmus_tower_white", cx, y1 - pier_d * 0.5, h_base, w, pier_d, h_upper)
        # Core behind bowed curtain wall
        mid_d = d - 2.0 * pier_d + 0.6
        batch.add_box("hcmus_tower_white", cx, cy, h_base, w - 1.0, mid_d, h_upper)

        # Gently bowed 3-bay curtain facade on East (+X) and West (-X) faces
        bay_d = mid_d / 3.0
        for side_x, sgn in ((x1, 1.0), (x0, -1.0)):
            for b_i, bow_out in enumerate((0.55, 1.25, 0.55)):
                by_c = (y0 + pier_d) + (b_i + 0.5) * bay_d
                # Dark tinted glass vertical curtain panel
                batch.add_box("glass_dark", side_x + sgn * (bow_out * 0.5), by_c, h_base, bow_out + 0.35, bay_d - 0.45, h_upper - 0.4)
                # Pale-tan spandrel bands & horizontal gray sunshade louvers per floor!
                for fl in range(9):
                    zf = h_base + fl * 3.6
                    batch.add_box("hcmus_tan_spandrel", side_x + sgn * (bow_out + 0.08), by_c, zf, 0.45, bay_d - 0.25, 1.05)
                    batch.add_box("hcmus_louver_grey", side_x + sgn * (bow_out + 0.38), by_c, zf + 2.55, 0.58, bay_d - 0.30, 0.16)
                    batch.add_box("hcmus_louver_grey", side_x + sgn * (bow_out + 0.34), by_c, zf + 3.05, 0.52, bay_d - 0.30, 0.14)
        # North & South narrow window columns on flanking piers
        for fl in range(9):
            zf = h_base + fl * 3.6
            batch.add_box("hcmus_tan_spandrel", cx, cy, zf, w + 0.25, d + 0.25, 0.32)
            for bx in (cx - w * 0.26, cx, cx + w * 0.26):
                batch.add_box("glass_dark", bx, y0 - 0.06, zf + 1.0, 4.2, 0.20, 1.75)
                batch.add_box("glass_dark", bx, y1 + 0.06, zf + 1.0, 4.2, 0.20, 1.75)

        # Dark curved central roof cap crowning Tower I
        batch.add_box("hcmus_tower_white", cx, cy, h_tot, w + 0.4, d + 0.4, 0.9)
        batch.add_box("roof_dark", cx, cy, h_tot + 0.8, w * 0.72, mid_d * 0.92, 2.2)
        batch.add_box("roof_dark", cx, cy, h_tot + 2.8, w * 0.56, mid_d * 0.72, 1.1)

    # 2. Classic Day A (way 1042586776): 3F butter/ochre-yellow, white horizontal bands,
    # dark wooden shutters, ground red clay-tile pent-roof veranda, pitched red clay-tile roof!
    if 1042586776 in ways:
        handled_ways.add(1042586776)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1042586776]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        h = 11.4
        batch.add_box("hcmus_butter_yellow", cx, cy, 0.0, w, d, h)
        for zf in (3.8, 7.6, 11.2):
            batch.add_box("trim_white", cx, cy, zf, w + 0.45, d + 0.45, 0.30)
        # Ground-floor red clay-tile pent-roof veranda on South courtyard side
        batch.add_box("clay_tile_red", cx, y0 - 1.1, 3.35, w + 0.5, 2.3, 0.38)
        n_w = 10
        for i in range(n_w):
            wx = x0 + 2.0 + (w - 4.0) * (i / max(1, n_w - 1))
            for fl in range(3):
                zf = fl * 3.8 + 0.95
                batch.add_box("wood_brown", wx, y0 - 0.08, zf, 1.65, 0.24, 2.15)
                batch.add_box("wood_brown", wx, y1 + 0.08, zf, 1.65, 0.24, 2.15)
        batch.add_hipped_roof("clay_tile_red", cx, cy, h + 0.1, w, d, 3.2, overhang=0.75)

    # 3. Flanking / Rear Open-Corridor Wings (Blocks B, C, E, F, Lecture Hall 1, Canteen)
    def build_hcmus_corridor_wing(wid: int, floors: int, pitched_roof: bool = False) -> None:
        if wid not in ways or wid in handled_ways:
            return
        handled_ways.add(wid)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        fh = 3.55
        h = floors * fh
        # Ochre-yellow ground-level wall + cream-beige upper floors with solid balcony parapets
        batch.add_prism_poly("hcmus_butter_yellow", pts, 0.0, fh)
        if floors > 1:
            batch.add_prism_poly("hcmus_wing_beige", pts, fh, h)
        for fl in range(1, floors + 1):
            zf = fl * fh
            batch.add_box("trim_white", cx, cy, zf - 0.22, w + 0.35, d + 0.35, 0.28)
            if fl < floors:
                # Open-corridor recessed dark band + square columns
                if w >= d:
                    batch.add_box("glass_dark", cx, y0 - 0.06, zf + 1.05, w - 1.8, 0.22, 1.8)
                    batch.add_box("glass_dark", cx, y1 + 0.06, zf + 1.05, w - 1.8, 0.22, 1.8)
                    n_c = max(4, int(w / 5.0))
                    for k in range(n_c + 1):
                        px = x0 + 0.8 + (w - 1.6) * (k / n_c)
                        batch.add_box("hcmus_wing_beige", px, y0 - 0.14, zf, 0.45, 0.45, fh)
                        batch.add_box("hcmus_wing_beige", px, y1 + 0.14, zf, 0.45, 0.45, fh)
                else:
                    batch.add_box("glass_dark", x0 - 0.06, cy, zf + 1.05, 0.22, d - 1.8, 1.8)
                    batch.add_box("glass_dark", x1 + 0.06, cy, zf + 1.05, 0.22, d - 1.8, 1.8)
                    n_c = max(4, int(d / 5.5))
                    for k in range(n_c + 1):
                        py = y0 + 0.8 + (d - 1.6) * (k / n_c)
                        batch.add_box("hcmus_wing_beige", x1 + 0.14, py, zf, 0.45, 0.45, fh)
        if pitched_roof:
            batch.add_hipped_roof("clay_tile_red", cx, cy, h, w, d, 2.5, overhang=0.6)
        else:
            batch.add_prism_poly("roof_concrete", pts, h, h + 0.45)

    build_hcmus_corridor_wing(1193181472, 4, pitched_roof=False)  # Block B
    build_hcmus_corridor_wing(1085632345, 4, pitched_roof=False)  # Block C
    build_hcmus_corridor_wing(1193181471, 4, pitched_roof=False)  # Block E
    build_hcmus_corridor_wing(1042586777, 4, pitched_roof=False)  # Block F (111.6m spine!)
    build_hcmus_corridor_wing(1042586775, 2, pitched_roof=True)   # Lecture hall 1 (2F cream colonnade near front!)
    build_hcmus_corridor_wing(1193181474, 2, pitched_roof=False)  # Canteen

    # Central courtyard flagpole & lush trees
    batch.add_cylinder("trim_white", 104.0, 190.5, 0.0, 0.10, 0.05, 11.5, segs=8)
    for tx, ty, sc in [
        (92.0, 189.0, 1.35), (114.0, 191.0, 1.30), (132.0, 195.0, 1.25),
        (164.0, 175.0, 1.25), (165.0, 198.0, 1.35), (96.0, 165.0, 1.15),
        (106.0, 236.0, 1.30),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, variant=int(tx + ty))


# ---------------------------------------------------------------------------
# Hero Campus 3: THPT Chuyen Le Hong Phong (235 Nguyen Van Cu - Ernest Hebrard 1928)
# ---------------------------------------------------------------------------
def build_le_hong_phong_campus(
    batch: CityBatcher,
    ways: dict[int, dict[str, Any]],
    nodes: dict[int, tuple[float, float]],
    sign_col: bpy.types.Collection,
    handled_ways: set[int],
) -> None:
    lhp_id = HERO_CAMPUS_IDS["LHP"]
    if lhp_id not in ways:
        return
    campus_pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[lhp_id]["nodes"] if nid in nodes])
    batch.add_flat_poly("campus_yard", campus_pts, -0.02)

    # Mark Khu A outer/inner ways as handled so generic OSM pass never overwrites them!
    handled_ways.update({1184231452, 1184231453})

    # Exact coordinates of Khu A (rel 16007682):
    # Outer: X[56.3, 172.2], Y[280.9, 365.8]  |  Inner courtyard: X[72.3, 134.9], Y[303.5, 348.1]
    # Note: Front cross-wing faces Nguyen Van Cu on the East (+X around X = 154..172)
    # Wait: Let's verify exact geometry of Khu A wings from outer & inner bboxes:
    # - East Front Cross-Wing (facing NVC): X[151.0, 165.5], Y[283.0, 364.0] (1-story iconic arcade + central clock tower!)
    # - Front NE & SE 2-story flanking End-Pavilions projecting slightly East to X=172.0
    # - North Rear Wing: X[57.5, 165.5], Y[348.5, 365.0] (2-story arched courtyard wing)
    # - South Rear Wing: X[57.5, 165.5], Y[281.5, 302.5] (2-story arched courtyard wing)
    # - West Rear Wing:  X[57.0, 72.5],  Y[298.0, 352.0] (2-story arched courtyard wing)
    cy_mid = 323.5

    # 1. Front 1-Story East Cross-Wing (facing Nguyen Van Cu) — 6 semicircular arches each side!
    x_front = 161.5
    w_front = 11.5
    h_1f = 5.1
    # Charcoal lower plinth + Warm ivory-cream body + continuous 1F pitched terracotta Indochine roof
    batch.add_box("lhp_plinth_charcoal", x_front, cy_mid, 0.0, w_front + 0.3, 56.0, 0.85)
    batch.add_box("lhp_ivory", x_front - 0.8, cy_mid, 0.8, w_front - 1.4, 54.0, h_1f - 0.8)
    # North & South 6-arch Romanesque arcades flanking the central portico (facing +X toward NVC!)
    batch.add_arch_colonnade_row(
        "lhp_ivory", "trim_white", "lhp_shutter_green",
        x_front + w_front * 0.5, cy_mid + 6.5,
        x_front + w_front * 0.5, cy_mid + 27.5,
        0.0, h_1f, 6, depth=0.72, outward_sign=1.0,
    )
    batch.add_arch_colonnade_row(
        "lhp_ivory", "trim_white", "lhp_shutter_green",
        x_front + w_front * 0.5, cy_mid - 27.5,
        x_front + w_front * 0.5, cy_mid - 6.5,
        0.0, h_1f, 6, depth=0.72, outward_sign=1.0,
    )
    # Rear (courtyard-facing) arcade on the 1F cross-wing
    batch.add_arch_colonnade_row(
        "lhp_ivory", "trim_white", "lhp_shutter_green",
        x_front - w_front * 0.5, cy_mid - 26.5,
        x_front - w_front * 0.5, cy_mid + 26.5,
        0.0, h_1f, 12, depth=0.65, outward_sign=-1.0,
    )
    # Continuous terracotta-orange-red Indochine pitched roof + dark wood eave brackets
    batch.add_box("wood_brown", x_front, cy_mid, h_1f, w_front + 1.8, 58.0, 0.24)
    batch.add_hipped_roof("clay_tile_bright", x_front, cy_mid, h_1f + 0.16, w_front, 56.5, 3.8, overhang=1.15)

    # 2. Iconic Central Pavilion & 2-Tier Square Clock Tower (Ernest Hebrard Centerpiece!)
    px_c = x_front + 2.0
    # 1F dual-pilaster projecting portico + curved teal/blue arch sign + 4 Art Deco frieze vents
    batch.add_box("lhp_plinth_charcoal", px_c, cy_mid, 0.0, 13.5, 13.6, 0.90)
    batch.add_box("lhp_ivory", px_c, cy_mid, 0.85, 13.0, 13.0, 6.45)
    batch.add_box("trim_white", px_c, cy_mid, 7.20, 13.7, 13.7, 0.42)
    # Dual front pilasters framing central grand arch
    for sy in (-5.2, -3.9, 3.9, 5.2):
        batch.add_box("trim_white", px_c + 6.55, cy_mid + sy, 0.8, 0.55, 0.65, 6.4)
    # Recessed grand portal arch + teal/royal-blue curved sign
    batch.add_box("lhp_shutter_green", px_c + 5.9, cy_mid, 0.85, 1.2, 6.6, 4.9)
    batch.add_sign_panel("sign_lhp_gate", px_c + 6.82, cy_mid, 5.1, 6.4, 1.55, math.pi * 0.5, sign_col, "Sign_LHP_Portico")
    # 4 vertical Art Deco frieze vents above arch
    for vy in (-1.8, -0.6, 0.6, 1.8):
        batch.add_box("lhp_plinth_charcoal", px_c + 6.62, cy_mid + vy, 6.15, 0.25, 0.35, 0.85)
    # Lower flared terracotta skirt around base of clock tower
    batch.add_pyramid("clay_tile_bright", px_c, cy_mid, 7.55, 14.8, 14.8, 2.2, top_scale=0.68)

    # 2nd-tier square Clock Tower + Round White Clock Face + Asian-lattice medallions + Flared Pyramidal Indochine Roof!
    tw_lhp = 8.4
    z_clk = 9.55
    batch.add_box("lhp_ivory", px_c, cy_mid, z_clk, tw_lhp, tw_lhp, 6.6)
    # Corner pilasters & white cornice
    for cx_s in (-3.9, 3.9):
        for cy_s in (-3.9, 3.9):
            batch.add_box("trim_white", px_c + cx_s, cy_mid + cy_s, z_clk, 0.95, 0.95, 6.6)
    batch.add_box("trim_white", px_c, cy_mid, z_clk + 6.45, tw_lhp + 0.75, tw_lhp + 0.75, 0.45)
    # Large round white clock face on East (+X) & West (-X) faces
    for fx_c in (px_c + tw_lhp * 0.52, px_c - tw_lhp * 0.52):
        batch.add_box("trim_white", fx_c, cy_mid, z_clk + 2.0, 0.28, 3.1, 3.1)
        batch.add_box("iron_dark", fx_c + (0.14 if fx_c > px_c else -0.14), cy_mid, z_clk + 3.4, 0.12, 0.18, 1.15)
        batch.add_box("iron_dark", fx_c + (0.14 if fx_c > px_c else -0.14), cy_mid + 0.45, z_clk + 3.4, 0.12, 0.85, 0.18)
    # Circular Asian-lattice medallions on North/South sides of clock tower
    for fy_c in (cy_mid - tw_lhp * 0.52, cy_mid + tw_lhp * 0.52):
        batch.add_box("trim_white", px_c, fy_c, z_clk + 2.3, 2.5, 0.24, 2.5)
        batch.add_box("lhp_shutter_green", px_c, fy_c, z_clk + 2.65, 1.8, 0.30, 1.8)
    # Multi-tiered flared overhanging square pyramidal terracotta Indochine roof + pinnacle!
    batch.add_box("wood_brown", px_c, cy_mid, z_clk + 6.85, tw_lhp + 2.4, tw_lhp + 2.4, 0.28)
    batch.add_pyramid("clay_tile_bright", px_c, cy_mid, z_clk + 7.05, tw_lhp + 3.0, tw_lhp + 3.0, 2.8, top_scale=0.56)
    batch.add_pyramid("clay_tile_bright", px_c, cy_mid, z_clk + 9.80, (tw_lhp + 3.0) * 0.58, (tw_lhp + 3.0) * 0.58, 3.6, top_scale=0.06)
    batch.add_cylinder("gold_accent", px_c, cy_mid, z_clk + 13.35, 0.16, 0.04, 1.8, segs=8)

    # 3. Two 2-Story Flanking End-Pavilions (NE & SE corners) + Projecting 1F Balcony Porches
    h_2f = 9.4
    for y_pav in (356.5, 290.5):
        batch.add_box("lhp_plinth_charcoal", 163.5, y_pav, 0.0, 17.5, 17.5, 0.90)
        batch.add_box("lhp_ivory", 163.5, y_pav, 0.85, 17.0, 17.0, h_2f - 0.85)
        batch.add_box("trim_white", 163.5, y_pav, 4.7, 17.5, 17.5, 0.32)
        batch.add_box("trim_white", 163.5, y_pav, h_2f - 0.20, 17.8, 17.8, 0.38)
        # Projecting 1F square-pillared balcony porch facing NVC (+X)
        batch.add_box("lhp_ivory", 173.4, y_pav, 0.0, 3.4, 11.5, 4.75)
        batch.add_box("trim_white", 173.4, y_pav, 4.75, 3.7, 12.0, 1.05)  # Perforated upper terrace balustrade
        # Green louvered doors/shutters on 2F
        for sy in (-4.0, 0.0, 4.0):
            batch.add_box("lhp_shutter_green", 172.05, y_pav + sy, 5.5, 0.28, 1.85, 2.75)
            batch.add_box("trim_white", 172.10, y_pav + sy, 8.25, 0.34, 2.15, 0.22)
        # Multi-tiered stepped Indochine half-hipped terracotta roof!
        batch.add_box("wood_brown", 163.5, y_pav, h_2f + 0.08, 19.2, 19.2, 0.28)
        batch.add_pyramid("clay_tile_bright", 163.5, y_pav, h_2f + 0.24, 19.6, 19.6, 2.4, top_scale=0.66)
        batch.add_hipped_roof("clay_tile_bright", 163.5, y_pav, h_2f + 2.55, 12.2, 12.2, 3.2, overhang=0.85)

    # 4. Rear 2-Story Inner Courtyard Wings (North, South, West arms of Khu A) with 2-story arched arcades!
    def build_lhp_rear_wing(x0: float, x1: float, y0: float, y1: float, arcade_side: str) -> None:
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_box("lhp_plinth_charcoal", cx, cy, 0.0, w + 0.2, d + 0.2, 0.85)
        batch.add_box("lhp_ivory", cx, cy, 0.8, w - 0.5, d - 0.5, h_2f - 0.8)
        batch.add_box("trim_white", cx, cy, 4.7, w + 0.35, d + 0.35, 0.32)
        batch.add_box("trim_white", cx, cy, h_2f - 0.20, w + 0.50, d + 0.50, 0.36)
        # Continuous 2-story arched arcades facing inner courtyard!
        if arcade_side == "south":
            n_b = max(12, int(w / 5.2))
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y0, x1 - 1.0, y0, 0.0, 4.7, n_b, depth=0.62, outward_sign=1.0)
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y0, x1 - 1.0, y0, 4.7, 4.7, n_b, depth=0.62, outward_sign=1.0)
        elif arcade_side == "north":
            n_b = max(12, int(w / 5.2))
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y1, x1 - 1.0, y1, 0.0, 4.7, n_b, depth=0.62, outward_sign=-1.0)
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y1, x1 - 1.0, y1, 4.7, 4.7, n_b, depth=0.62, outward_sign=-1.0)
        elif arcade_side == "east":
            n_b = max(8, int(d / 5.2))
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x1, y0 + 1.0, x1, y1 - 1.0, 0.0, 4.7, n_b, depth=0.62, outward_sign=1.0)
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x1, y0 + 1.0, x1, y1 - 1.0, 4.7, 4.7, n_b, depth=0.62, outward_sign=1.0)
        batch.add_box("wood_brown", cx, cy, h_2f + 0.06, w + 1.5, d + 1.5, 0.24)
        batch.add_hipped_roof("clay_tile_bright", cx, cy, h_2f + 0.20, w, d, 4.2, overhang=1.05)

    build_lhp_rear_wing(57.5, 156.5, 348.5, 365.2, "south")  # North wing
    build_lhp_rear_wing(57.5, 156.5, 281.2, 302.5, "north")  # South wing
    build_lhp_rear_wing(57.0, 72.5, 298.5, 352.0, "east")    # West wing

    # 5. Art Deco Stepped Ochre-Yellow & White Main Gate on Nguyen Van Cu + Formal Forecourt
    gx_lhp = 178.8
    # Terracotta-red brick & iron street wall along NVC (Y = 250..405)
    for y_a, y_b in [(252.0, cy_mid - 7.5), (cy_mid + 7.5, 405.0)]:
        seg_l = y_b - y_a
        batch.add_box("hcmus_terracotta", gx_lhp, (y_a + y_b) * 0.5, 0.0, 0.42, seg_l, 0.95)
        batch.add_box("iron_dark", gx_lhp, (y_a + y_b) * 0.5, 0.95, 0.12, seg_l, 1.45)
    # Stepped ochre-yellow gate piers with white recessed panels + overhead lintel
    for sy in (-6.8, 6.8):
        batch.add_box("lhp_mustard", gx_lhp, cy_mid + sy, 0.0, 1.45, 1.65, 5.4)
        batch.add_box("trim_white", gx_lhp + 0.12, cy_mid + sy, 1.2, 1.35, 1.05, 3.2)
        batch.add_box("trim_white", gx_lhp, cy_mid + sy, 5.4, 1.70, 1.90, 0.32)
    batch.add_box("lhp_mustard", gx_lhp, cy_mid, 4.45, 0.85, 15.6, 1.45)
    batch.add_sign_panel("sign_lhp_gate", gx_lhp + 0.52, cy_mid, 5.18, 14.2, 1.35, math.pi * 0.5, sign_col, "Sign_LHP_MainGate")
    # Formal Forecourt: symmetrical boxwood hedge parterres + bust monument on circular white plinth!
    for sy in (-13.5, 13.5):
        batch.add_box("grass_lawn", 172.5, cy_mid + sy, 0.0, 7.5, 12.0, 0.38)
    batch.add_cylinder("trim_white", 173.2, cy_mid + 12.5, 0.0, 1.8, 1.5, 0.65, segs=12)
    batch.add_cylinder("lhp_plinth_charcoal", 173.2, cy_mid + 12.5, 0.65, 0.55, 0.45, 1.85, segs=10)

    # 6. Supporting LHP Campus Buildings (Khu D 6F, Khu C 3F, Khu B 2F, 4F mustard annex, Canteen)
    for wid, fls, wall_m, pitched in [
        (1184231454, 6, "lhp_mustard", False),  # Khu D (6F modern warm mustard-yellow)
        (1184231455, 3, "lhp_ivory", True),     # Khu C (3F heritage yellow/ivory + red roof)
        (1184231458, 2, "lhp_ivory", True),     # Khu B (2F heritage + red roof)
        (1184231457, 4, "lhp_mustard", True),   # 4F classroom annex
        (1447254331, 3, "lhp_mustard", True),   # SE annex near HCMUS
        (1184231456, 2, "lhp_ivory", False),    # Can Tin Ngoc Hue
    ]:
        if wid in ways and wid not in handled_ways:
            handled_ways.add(wid)
            pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
            x0, x1, y0, y1 = poly_bbox(pts)
            cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
            h = fls * 3.55
            batch.add_prism_poly(wall_m, pts, 0.0, h)
            for fl in range(1, fls + 1):
                batch.add_box("trim_white", cx, cy, fl * 3.55 - 0.22, w + 0.35, d + 0.35, 0.26)
                if fl < fls:
                    batch.add_box("lhp_shutter_green", cx, y0 - 0.05, fl * 3.55 + 0.9, w - 2.4, 0.22, 1.8)
                    batch.add_box("lhp_shutter_green", cx, y1 + 0.05, fl * 3.55 + 0.9, w - 2.4, 0.22, 1.8)
            if pitched:
                batch.add_hipped_roof("clay_tile_bright", cx, cy, h, w, d, 2.8, overhang=0.7)
            else:
                batch.add_prism_poly("roof_concrete", pts, h, h + 0.45)

    # Inner courtyard & forecourt mature trees
    batch.add_box("grass_lawn", 104.0, 325.0, -0.01, 42.0, 26.0, 0.06)
    for tx, ty, sc in [
        (88.0, 316.0, 1.45), (118.0, 316.0, 1.40), (88.0, 336.0, 1.35), (118.0, 336.0, 1.45),
        (171.5, 304.0, 1.25), (171.5, 344.0, 1.25), (104.0, 325.0, 1.55),
        (36.0, 354.0, 1.35), (120.0, 386.0, 1.30),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, variant=int(tx * 3 + ty))


# ---------------------------------------------------------------------------
# Secondary District 5 Landmarks (Lam Son Pool, Everrich 25F, Nowzone, Nikko 23F, Cho Quan Church)
# ---------------------------------------------------------------------------
def build_secondary_landmarks(
    batch: CityBatcher,
    ways: dict[int, dict[str, Any]],
    nodes: dict[int, tuple[float, float]],
    sign_col: bpy.types.Collection,
    handled_ways: set[int],
) -> None:
    # 1. Ho Boi Lam Son + Lam Son Football Field + Nha thi dau Lam Son
    if 140703177 in ways:
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[140703177]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        batch.add_flat_poly("sidewalk_paver", pts, -0.01)
        # 50m Olympic pool + lane lines + white deck + spectator grandstand roof
        batch.add_box("pool_water", cx - 2.0, cy - 1.0, 0.02, 24.0, 46.0, 0.12)
        for lx in (-8.0, -4.0, 0.0, 4.0, 8.0):
            batch.add_box("trim_white", cx - 2.0 + lx, cy - 1.0, 0.14, 0.18, 45.0, 0.05)
        batch.add_box("hcmus_tower_white", x1 - 4.5, cy, 0.0, 6.5, 44.0, 4.2)
        batch.add_box("roof_metal_blue", x1 - 5.2, cy, 4.4, 9.5, 45.0, 0.45)

    if 140703175 in ways:
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[140703175]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        batch.add_flat_poly("grass_lawn", pts, -0.01)
        # White pitch boundary markings
        batch.add_box("trim_white", cx - 18.0, cy, 0.02, 92.0, 0.35, 0.04)

    if 1447254330 in ways:
        handled_ways.add(1447254330)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1447254330]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_prism_poly("hcmus_tower_white", pts, 0.0, 10.5)
        batch.add_hipped_roof("roof_metal_blue", cx, cy, 10.5, w, d, 3.6, overhang=0.8)

    # 2. The Everrich Infinity (25F luxury high-rise right West of HCMUE Gate 2!)
    if 585932577 in ways:
        handled_ways.add(585932577)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[585932577]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        # 5F Podium + 20F U-shaped/Twin Residential Tower rising to ~82m!
        batch.add_prism_poly("urban_cream", pts, 0.0, 18.0)
        batch.add_box("glass_dark", cx, y0 - 0.1, 1.5, w - 4.0, 0.3, 14.0)
        # Main 80m residential slab + side wings
        batch.add_box("urban_cream", cx, cy + d * 0.14, 18.0, w * 0.88, d * 0.44, 64.0)
        batch.add_box("urban_cream", x0 + w * 0.18, cy - d * 0.16, 18.0, w * 0.28, d * 0.42, 62.0)
        batch.add_box("urban_cream", x1 - w * 0.18, cy - d * 0.16, 18.0, w * 0.28, d * 0.42, 62.0)
        for fl in range(6, 25):
            zf = fl * 3.3
            batch.add_box("glass_sky", cx, cy + d * 0.14, zf, w * 0.89, d * 0.45, 1.6)
            batch.add_box("trim_white", cx, cy + d * 0.14, zf + 2.8, w * 0.90, d * 0.46, 0.35)
        batch.add_box("roof_dark", cx, cy + d * 0.14, 82.0, w * 0.82, d * 0.38, 2.2)

    # 3. Trung Tam Mua Sam Nowzone (way 289968620 - 5F Mall w/ vibrant orange-glass facade!)
    if 289968620 in ways:
        handled_ways.add(289968620)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[289968620]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_prism_poly("hcmus_tower_white", pts, 0.0, 22.0)
        batch.add_box("glass_sky", x0 - 0.15, cy, 2.0, 0.35, d * 0.78, 17.5)
        batch.add_box("nowzone_orange", x0 - 0.35, cy, 17.5, 0.65, d * 0.82, 4.5)
        batch.add_sign_panel("sign_nowzone", x0 - 0.75, cy, 19.8, 16.0, 3.2, -math.pi * 0.5, sign_col, "Sign_Nowzone")
        batch.add_prism_poly("roof_concrete", pts, 22.0, 22.8)

    # 4. Khach san Nikko Saigon (way 289968621 - 23F 5-star modern glass & stone tower ~78m!)
    if 289968621 in ways:
        handled_ways.add(289968621)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[289968621]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_prism_poly("urban_grey", pts, 0.0, 16.0)
        batch.add_box("urban_grey", cx, cy, 16.0, w * 0.76, d * 0.74, 62.0)
        for fl in range(5, 23):
            zf = fl * 3.35
            batch.add_box("glass_sky", cx, cy, zf, w * 0.775, d * 0.755, 1.85)
        batch.add_box("roof_dark", cx, cy, 78.0, w * 0.72, d * 0.70, 2.6)
        batch.add_sign_panel("sign_nikko", cx - w * 0.39, cy, 75.5, 20.0, 3.6, -math.pi * 0.5, sign_col, "Sign_Nikko")

    # 5. Nha tho Cho Quan (way 39619657 - Historic Gothic-Romanesque church + tall bell tower!)
    if 39619657 in ways:
        handled_ways.add(39619657)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[39619657]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_box("lhp_ivory", cx, cy, 0.0, w * 0.85, d * 0.72, 13.5)
        batch.add_hipped_roof("clay_tile_red", cx, cy, 13.5, w * 0.85, d * 0.72, 6.2, overhang=0.6, gable=True)
        # Tall square Gothic bell tower + spire + gold cross
        tx = x1 - 6.0
        batch.add_box("lhp_ivory", tx, cy, 0.0, 8.2, 8.2, 26.0)
        batch.add_box("trim_white", tx, cy, 14.0, 8.8, 8.8, 0.5)
        batch.add_box("trim_white", tx, cy, 25.8, 8.8, 8.8, 0.55)
        batch.add_pyramid("clay_tile_red", tx, cy, 26.3, 8.4, 8.4, 11.5, top_scale=0.04)
        batch.add_box("gold_accent", tx, cy, 37.8, 0.35, 0.35, 3.2)
        batch.add_box("gold_accent", tx, cy, 39.6, 0.35, 1.8, 0.35)

    # 6. Truong TH Thuc hanh Sai Gon (way 140703185 + building 1293362922 right West of HCMUE)
    if 140703185 in ways:
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[140703185]["nodes"] if nid in nodes])
        batch.add_flat_poly("campus_yard", pts, -0.02)
    if 1293362922 in ways:
        handled_ways.add(1293362922)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1293362922]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_prism_poly("sgu_modern_cream", pts, 0.0, 14.0)
        for fl in range(1, 4):
            batch.add_box("trim_white", cx, cy, fl * 3.5, w + 0.3, d + 0.3, 0.24)
            batch.add_box("glass_dark", cx, y0 - 0.05, fl * 3.5 - 2.4, w - 2.0, 0.22, 1.65)
        batch.add_hipped_roof("clay_tile_red", cx, cy, 14.0, w, d, 2.8, overhang=0.6)


# ---------------------------------------------------------------------------
# 500m District 5 Roads, Saigon Shophouses & Surrounding Urban Fabric
# ---------------------------------------------------------------------------
ROAD_WIDTHS = {
    "primary": 16.5,
    "primary_link": 11.0,
    "secondary": 13.5,
    "secondary_link": 9.5,
    "tertiary": 10.5,
    "residential": 7.2,
    "unclassified": 6.5,
    "service": 4.4,
    "living_street": 5.0,
}

URBAN_WALL_PALETTE = [
    "urban_cream",
    "urban_ochre",
    "urban_mint",
    "urban_pale_blue",
    "urban_rose",
    "urban_grey",
    "hcmus_tower_white",
]
URBAN_ROOF_PALETTE = [
    "roof_concrete",
    "roof_metal_blue",
    "roof_metal_red",
    "clay_tile_red",
    "roof_dark",
]


def build_district5_roads_and_buildings(
    batch: CityBatcher,
    ways: dict[int, dict[str, Any]],
    relations: list[dict[str, Any]],
    nodes: dict[int, tuple[float, float]],
    hcmue_poly: list[tuple[float, float]],
    handled_ways: set[int],
) -> tuple[int, int]:
    # 1. Ground Apron Ring (Z = -0.35m) with generous cutout around HCMUE + outer ADV/NVC street apron
    # so it NEVER Z-fights with HCMUE campus_full.glb even from 400m aerial views!
    R = CITY_RADIUS_M + 40.0
    hx0, hx1, hy0, hy1 = -28.0, 196.0, -24.0, 278.0
    # 4 surrounding apron quads around HCMUE cutout
    apron_quads = [
        [(CAMPUS_CX - R, CAMPUS_CY - R), (CAMPUS_CX + R, CAMPUS_CY - R), (CAMPUS_CX + R, hy0), (CAMPUS_CX - R, hy0)],  # South
        [(CAMPUS_CX - R, hy1), (CAMPUS_CX + R, hy1), (CAMPUS_CX + R, CAMPUS_CY + R), (CAMPUS_CX - R, CAMPUS_CY + R)],  # North
        [(CAMPUS_CX - R, hy0), (hx0, hy0), (hx0, hy1), (CAMPUS_CX - R, hy1)],                                           # West
        [(hx1, hy0), (CAMPUS_CX + R, hy0), (CAMPUS_CX + R, hy1), (hx1, hy1)],                                           # East
    ]
    for q in apron_quads:
        batch.add_flat_poly("city_apron", q, -0.35)

    # 2. All OSM Road Corridors within 540m (Z = -0.20m, cleanly below HCMUE streets at Z=0.0!)
    road_count = 0
    for w in ways.values():
        hw = w.get("tags", {}).get("highway")
        if hw not in ROAD_WIDTHS:
            continue
        pts = [latlon_to_xy(*nodes[nid]) for nid in w.get("nodes", []) if nid in nodes]
        if len(pts) < 2:
            continue
        # Keep only segments outside HCMUE + local ADV/NVC apron so ZERO Z-fighting occurs
        clipped: list[tuple[float, float]] = []
        for p in pts:
            in_hcmue_apron = (-22.0 <= p[0] <= 192.0 and -21.0 <= p[1] <= 275.0)
            if math.hypot(p[0] - CAMPUS_CX, p[1] - CAMPUS_CY) <= CITY_RADIUS_M + 35.0 and not in_hcmue_apron and not pt_in_poly(p[0], p[1], hcmue_poly):
                clipped.append(p)
            else:
                if len(clipped) >= 2:
                    batch.add_road_strip("asphalt_road", clipped, ROAD_WIDTHS[hw], -0.20)
                    road_count += 1
                clipped = []
        if len(clipped) >= 2:
            batch.add_road_strip("asphalt_road", clipped, ROAD_WIDTHS[hw], -0.20)
            road_count += 1

    # 3. Remaining Multipolygon Building Relations (skipping LHP Khu A rel 16007682 already hand-crafted!)
    bldg_count = 0
    for rel in relations:
        if rel["id"] == 16007682:
            continue
        tags = rel.get("tags", {})
        if "building" not in tags:
            continue
        for mem in rel.get("members", []):
            if mem.get("type") == "way" and mem.get("role") == "outer" and mem["ref"] in ways:
                wid = mem["ref"]
                if wid in handled_ways or wid in HCMUE_EXCLUDED_WAYS:
                    continue
                handled_ways.add(wid)
                pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
                if len(pts) < 3:
                    continue
                cx, cy = poly_centroid(pts)
                if pt_in_poly(cx, cy, hcmue_poly) or math.hypot(cx - CAMPUS_CX, cy - CAMPUS_CY) > CITY_RADIUS_M:
                    continue
                h = 14.0
                batch.add_prism_poly("urban_cream", pts, 0.0, h)
                batch.add_prism_poly("roof_concrete", pts, h, h + 0.4)
                bldg_count += 1

    # 4. All Remaining OSM Buildings within 540m (Saigon shophouses, apartments, offices)
    for wid, w in ways.items():
        if wid in handled_ways or wid in HCMUE_EXCLUDED_WAYS:
            continue
        tags = w.get("tags", {})
        if "building" not in tags:
            continue
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in w.get("nodes", []) if nid in nodes])
        if len(pts) < 3:
            continue
        cx, cy = poly_centroid(pts)
        # Skip anything inside HCMUE boundary or beyond 540m radius
        if pt_in_poly(cx, cy, hcmue_poly):
            continue
        if math.hypot(cx - CAMPUS_CX, cy - CAMPUS_CY) > CITY_RADIUS_M:
            continue

        x0, x1, y0, y1 = poly_bbox(pts)
        bw, bd = x1 - x0, y1 - y0
        area = abs(poly_area_signed(pts))
        if area < 8.0:
            continue

        # Estimate realistic Saigon District 5 height
        h_val = 0.0
        if "height" in tags:
            try:
                h_val = float(str(tags["height"]).replace("m", "").strip())
            except ValueError:
                h_val = 0.0
        if h_val <= 1.0 and "building:levels" in tags:
            try:
                h_val = float(tags["building:levels"]) * 3.45
            except ValueError:
                h_val = 0.0
        if h_val <= 1.0:
            r_h = det_hash(wid)
            name_low = tags.get("name", "").lower()
            if "chung cư" in name_low or "hotel" in name_low or "khách sạn" in name_low:
                h_val = 26.0 + r_h * 18.0
            elif area > 800.0:
                h_val = 14.0 + r_h * 14.0
            elif area > 220.0:
                h_val = 10.5 + r_h * 9.0
            else:
                # Classic Saigon 3-5 floor tube-house / shophouse
                h_val = 9.5 + r_h * 8.5

        wall_m = URBAN_WALL_PALETTE[int(det_hash(f"w_{wid}") * len(URBAN_WALL_PALETTE)) % len(URBAN_WALL_PALETTE)]
        roof_m = URBAN_ROOF_PALETTE[int(det_hash(f"r_{wid}") * len(URBAN_ROOF_PALETTE)) % len(URBAN_ROOF_PALETTE)]
        batch.add_prism_poly(wall_m, pts, 0.0, h_val)
        batch.add_prism_poly(roof_m, pts, h_val, h_val + 0.42)
        # Add crisp dark window bands on buildings within 260m so skyline reads richly!
        if math.hypot(cx - CAMPUS_CX, cy - CAMPUS_CY) < 280.0 and bw > 5.0 and bd > 5.0:
            n_fl = min(8, max(2, int(h_val / 3.6)))
            for fl in range(1, n_fl):
                zf = fl * 3.4
                batch.add_box("glass_dark", cx, cy, zf, bw * 0.84, bd + 0.16, 1.35)
                batch.add_box("glass_dark", cx, cy, zf, bw + 0.16, bd * 0.84, 1.35)
        bldg_count += 1

    # 5. Fill realistic Saigon streetfront shophouse strips in unmapped OSM blocks East of Nguyen Van Cu
    # (Y = -120..240, X = 198..340) & West of Tran Binh Trong (X = -260..-175) so horizon never looks bare!
    fill_zones = [
        # (x_start, x_end, y_start, y_end, step_x, step_y)
        (202.0, 310.0, -90.0, 225.0, 18.0, 22.0),   # East of Nguyen Van Cu (District 1 / 5 border)
        (204.0, 345.0, -250.0, -110.0, 20.0, 22.0), # SE beyond ADV / NVC junction
        (-285.0, -172.0, -180.0, 185.0, 20.0, 22.0), # West beyond Everrich / THTH SG
        (-130.0, 165.0, 422.0, 500.0, 20.0, 22.0),   # North beyond Le Hong Phong (Tran Phu / Ly Thai To)
    ]
    # Collect existing building centers to avoid placing synthetic fill on top of OSM buildings
    existing_bbs: list[tuple[float, float, float, float]] = []
    for wid, w in ways.items():
        if "building" in w.get("tags", {}):
            pts = [latlon_to_xy(*nodes[nid]) for nid in w.get("nodes", []) if nid in nodes]
            if len(pts) >= 3:
                existing_bbs.append(poly_bbox(pts))

    synth_count = 0
    for fx0, fx1, fy0, fy1, sx, sy in fill_zones:
        x = fx0
        while x < fx1:
            y = fy0
            while y < fy1:
                if math.hypot(x - CAMPUS_CX, y - CAMPUS_CY) <= CITY_RADIUS_M - 30.0:
                    # Skip if near any existing OSM building or hero campus
                    overlaps = False
                    for bx0, bx1, by0, by1 in existing_bbs:
                        if (bx0 - 8.0) <= x <= (bx1 + 8.0) and (by0 - 8.0) <= y <= (by1 + 8.0):
                            overlaps = True
                            break
                    if not overlaps:
                        h1 = det_hash(f"fill_{x:.0f}_{y:.0f}")
                        h2 = det_hash(f"fill2_{x:.0f}_{y:.0f}")
                        bw = 10.5 + h1 * 5.0
                        bd = 12.0 + h2 * 6.0
                        bh = 10.0 + ((h1 * 7.3 + h2 * 5.1) % 1.0) * 12.0
                        wm = URBAN_WALL_PALETTE[int(h1 * 100) % len(URBAN_WALL_PALETTE)]
                        rm = URBAN_ROOF_PALETTE[int(h2 * 100) % len(URBAN_ROOF_PALETTE)]
                        batch.add_box(wm, x, y, 0.0, bw, bd, bh)
                        batch.add_box(rm, x, y, bh, bw + 0.3, bd + 0.3, 0.45)
                        synth_count += 1
                y += sy
            x += sx

    # 6. Avenue Shade Trees lining An Duong Vuong & Nguyen Van Cu outside HCMUE
    for ax in range(-140, 260, 22):
        batch.add_tree(float(ax), -26.5, 0.0, scale=1.15, variant=abs(ax))
    for ay in range(-120, 410, 24):
        batch.add_tree(194.5, float(ay), 0.0, scale=1.20, variant=abs(ay))

    print(f"[City500m] Roads={road_count}, OSM buildings={bldg_count}, Synth Saigon fill={synth_count}")
    return road_count, bldg_count + synth_count


# ---------------------------------------------------------------------------
# QA Render Cameras (EEVEE Next + AgX)
# ---------------------------------------------------------------------------
def setup_qa_scene_lighting() -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        pass
    scene.view_settings.exposure = -1.65

    world = bpy.data.worlds.new("City500m_Sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.25
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(44.0)
    sky.sun_rotation = math.radians(-35.0)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Sun_Saigon", type="SUN")
    sun_data.energy = 2.6
    sun_data.angle = math.radians(1.0)
    sun_obj = bpy.data.objects.new("Sun_Saigon", sun_data)
    sun_obj.rotation_euler = (math.radians(42.0), math.radians(14.0), math.radians(-38.0))
    scene.collection.objects.link(sun_obj)


def render_camera(name: str, loc: tuple[float, float, float], target: tuple[float, float, float], lens: float, out_path: Path) -> None:
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = 2500.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_qa_previews(out_aerial: Path, out_grid: Path) -> None:
    """Renders 1) full 500m aerial with HCMUE linked in for exact alignment proof,
    and 2) 3-panel hero close-up collage of SGU, HCMUS, and Le Hong Phong!"""
    setup_qa_scene_lighting()

    # Temporarily link HCMUE campus_full.glb just for visual alignment QA (we export city_context BEFORE calling this!)
    campus_glb = MODELS_DIR / "hcmue_campus_3d.glb"
    if campus_glb.is_file():
        bpy.ops.import_scene.gltf(filepath=str(campus_glb))

    # 1. Full 500m Aerial Overview (SE looking NW over SGU -> HCMUE -> HCMUS -> Le Hong Phong -> Everrich!)
    render_camera(
        "Cam_Aerial500m",
        loc=(340.0, -255.0, 265.0),
        target=(65.0, 145.0, 8.0),
        lens=30.0,
        out_path=out_aerial,
    )

    # 2. 3 Hero Neighbor Close-up Panels combined into 1 crisp contact sheet
    tmp_sgu = RENDERS_DIR / "_tmp_sgu.png"
    tmp_hcmus = RENDERS_DIR / "_tmp_hcmus.png"
    tmp_lhp = RENDERS_DIR / "_tmp_lhp.png"

    # SGU (273 ADV): looking South from ADV across SGU royal-blue gate toward Toa C Clock Tower + Toa D Royal-Blue Tower!
    render_camera("Cam_SGU", loc=(28.0, 10.0, 22.0), target=(24.0, -90.0, 9.0), lens=26.0, out_path=tmp_sgu)
    # HCMUS (227 NVC): looking West from NVC across Gate 227 toward 11F Tower I + Day A yellow heritage wing!
    render_camera("Cam_HCMUS", loc=(228.0, 178.0, 32.0), target=(125.0, 178.0, 16.0), lens=28.0, out_path=tmp_hcmus)
    # Le Hong Phong (235 NVC): looking West from NVC across Art Deco Gate toward Ernest Hebrard Clock Tower & 1F Arcade!
    render_camera("Cam_LHP", loc=(238.0, 323.5, 34.0), target=(145.0, 323.5, 10.0), lens=28.0, out_path=tmp_lhp)

    # Stitch 3 hero panels into 1920x1080 annotated sheet
    sheet = Image.new("RGB", (1920, 1080), (18, 22, 28))
    draw = ImageDraw.Draw(sheet)
    font_h = _pick_font(23)
    panels = [
        (tmp_sgu, (16, 56, 948, 530), "1. ĐẠI HỌC SÀI GÒN (SGU — 273 An Dương Vương)"),
        (tmp_hcmus, (972, 56, 1904, 530), "2. ĐH KHOA HỌC TỰ NHIÊN (HCMUS — 227 Nguyễn Văn Cừ)"),
        (tmp_lhp, (420, 586, 1500, 1064), "3. THPT CHUYÊN LÊ HỒNG PHONG (235 Nguyễn Văn Cừ — 1928)"),
    ]
    for p_path, box, title in panels:
        if p_path.is_file():
            im = Image.open(p_path).convert("RGB").resize((box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)
            sheet.paste(im, (box[0], box[1]))
            draw.text((box[0], box[1] - 36), title, font=font_h, fill=(255, 232, 145))
            p_path.unlink(missing_ok=True)
    sheet.save(out_grid, format="PNG", optimize=True)


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    osm = json.loads(OSM_PATH.read_text(encoding="utf-8"))
    micro = json.loads(MICRO_PATH.read_text(encoding="utf-8"))
    hcmue_poly = [(float(p[0]), float(p[1])) for p in micro["campusGeometry"]["boundaryPolygonM"]]

    nodes = {el["id"]: (el["lat"], el["lon"]) for el in osm["elements"] if el["type"] == "node"}
    ways = {el["id"]: el for el in osm["elements"] if el["type"] == "way"}
    relations = [el for el in osm["elements"] if el["type"] == "relation"]

    col_city = bpy.data.collections.new("CityContext_500m_District5")
    bpy.context.scene.collection.children.link(col_city)

    materials = build_city_materials()
    batch = CityBatcher(materials)
    handled_ways: set[int] = set(HCMUE_EXCLUDED_WAYS)

    # 1. Build 3 Ultra-Detailed Neighboring Hero Campuses
    build_sgu_campus(batch, ways, nodes, col_city, handled_ways)
    build_hcmus_campus(batch, ways, nodes, col_city, handled_ways)
    build_le_hong_phong_campus(batch, ways, nodes, col_city, handled_ways)

    # 2. Build Iconic Secondary District 5 Landmarks
    build_secondary_landmarks(batch, ways, nodes, col_city, handled_ways)

    # 3. Build 500m Roads + Remaining OSM Buildings + Saigon Urban Fabric
    build_district5_roads_and_buildings(batch, ways, relations, nodes, hcmue_poly, handled_ways)

    # 4. Finalize Merged Meshes (with 100% world-space UVs)
    objs = batch.finalize_into_collection(col_city)
    total_polys = sum(len(o.data.polygons) for o in objs)
    print(f"[City500m] Finalized {len(objs)} material meshes ({total_polys:,} polys)")

    # 5. Save clean .blend & Export Draco .glb (WITHOUT HCMUE campus inside!)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    blend_out = MODELS_DIR / "city_context_500m.blend"
    glb_out = MODELS_DIR / "city_context_500m.glb"

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    bpy.ops.export_scene.gltf(
        filepath=str(glb_out),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
    )
    glb_mb = glb_out.stat().st_size / (1024 * 1024)
    print(f"[City500m] Saved {blend_out.name} & {glb_out.name} ({glb_mb:.2f} MB)")

    # Sync directly into video-factory/assets/three_studio/stages/city_context_500m.glb
    if VF_STAGES_DIR.is_dir():
        dst = VF_STAGES_DIR / "city_context_500m.glb"
        shutil.copy2(glb_out, dst)
        print(f"[City500m] Synced -> {dst} ({dst.stat().st_size / (1024*1024):.2f} MB)")

    # 6. Render QA Previews (Aerial 500m aligned with HCMUE + 3-Campus Hero Close-up Sheet)
    render_qa_previews(
        RENDERS_DIR / "11_city_context_500m_aerial.png",
        RENDERS_DIR / "12_neighbors_sgu_hcmus_lhp.png",
    )
    print("[City500m] QA renders complete!")


if __name__ == "__main__":
    main()
