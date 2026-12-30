#!/usr/bin/env python3
"""Build photoreal 500m District 5 urban context around HCMUE (280 An Duong Vuong, HCMC)
with high architectural detail, CC0 PBR textures, and real instanced CC0 tropical trees
on the 3 iconic neighboring campuses:
  1. Truong Dai hoc Sai Gon (SGU - 273 An Duong Vuong)
  2. Truong Dai hoc Khoa hoc Tu nhien (HCMUS - 227 Nguyen Van Cu)
  3. Truong THPT Chuyen Le Hong Phong (235 Nguyen Van Cu - Ernest Hebrard 1928)
plus Cau vuot bo hanh Nguyen Van Cu, Ho Boi Lam Son, The Everrich Infinity, Nowzone,
Hotel Nikko Saigon, Nha tho Cho Quan, TH Thuc hanh Sai Gon, and 500m District 5 roads/blocks.

Outputs:
  - models/city_context_500m.blend
  - models/city_context_500m.glb (Draco compressed, light-free & camera-free for Three.js)
  - <video-factory>/assets/three_studio/stages/city_context_500m.glb
  - renders/11_city_context_500m_aerial.png
  - renders/12_neighbors_sgu_hcmus_lhp.png (6-panel multi-angle neighbor showcase)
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
PBR_DIR = TEX_DIR / "pbr"
TREES_DIR = MODELS_DIR / "trees_realistic"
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
    1085632339,  # HCMUE True Library Tower G (11F)
    1085632347,  # HCMUE 3F West Annex beside Hall D
    1085632342,  # HCMUE Block K
    1085632343,  # HCMUE Block H West Wing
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
# CC0 PBR Material & Vietnamese Signage Builder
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


def _load_pbr_img(path: Path, colorspace: str = "sRGB") -> bpy.types.Image | None:
    if not path.is_file():
        return None
    img = bpy.data.images.load(str(path), check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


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
    pbr_set: str | None = None,
    uv_scale: float = 1.0,
    tex_mix: float = 0.42,
    nor_strength: float = 0.45,
) -> bpy.types.Material:
    """Create a glTF/Three.js-compatible Principled BSDF wired with real CC0 PBR textures."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat

    if pbr_set:
        diff_img = _load_pbr_img(PBR_DIR / f"{pbr_set}_diff.jpg", "sRGB")
        nor_img = _load_pbr_img(PBR_DIR / f"{pbr_set}_nor.jpg", "Non-Color")
        rough_img = _load_pbr_img(PBR_DIR / f"{pbr_set}_rough.jpg", "Non-Color")

        if diff_img or nor_img or rough_img:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
            nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

            if diff_img:
                td = nt.nodes.new("ShaderNodeTexImage")
                td.image = diff_img
                nt.links.new(mp.outputs["Vector"], td.inputs["Vector"])
                # Desaturate source slightly and multiply with target hue for authentic Saigon stucco/tile variation
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = 0.45 if pbr_set != "clay_roof_tiles" else 0.85
                hsv.inputs["Value"].default_value = 1.28
                nt.links.new(td.outputs["Color"], hsv.inputs["Color"])

                mix_c = nt.nodes.new("ShaderNodeMix")
                mix_c.data_type = "RGBA"
                mix_c.blend_type = "MULTIPLY"
                mix_c.inputs["Factor"].default_value = tex_mix
                mix_c.inputs["A"].default_value = rgba
                nt.links.new(hsv.outputs["Color"], mix_c.inputs["B"])
                nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

            if rough_img:
                tr = nt.nodes.new("ShaderNodeTexImage")
                tr.image = rough_img
                nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])
                mr = nt.nodes.new("ShaderNodeMapRange")
                mr.inputs["From Min"].default_value = 0.0
                mr.inputs["From Max"].default_value = 1.0
                mr.inputs["To Min"].default_value = max(0.15, roughness - 0.14)
                mr.inputs["To Max"].default_value = min(0.98, roughness + 0.12)
                nt.links.new(tr.outputs["Color"], mr.inputs["Value"])
                nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

            if nor_img:
                tn = nt.nodes.new("ShaderNodeTexImage")
                tn.image = nor_img
                nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = nor_strength
                nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_city_materials() -> dict[str, bpy.types.Material]:
    m: dict[str, bpy.types.Material] = {}
    # Heritage & Hero Campus Walls (with real CC0 stucco & masonry PBR maps!)
    m["sgu_ochre"] = _make_pbr_mat("city_sgu_ochre", (0.86, 0.64, 0.22, 1.0), 0.76, pbr_set="plaster_stucco", uv_scale=0.65, tex_mix=0.45, nor_strength=0.38)
    m["sgu_plinth_sage"] = _make_pbr_mat("city_sgu_plinth_sage", (0.40, 0.50, 0.38, 1.0), 0.80, pbr_set="concrete_weathered", uv_scale=0.75, tex_mix=0.42, nor_strength=0.45)
    m["sgu_modern_cream"] = _make_pbr_mat("city_sgu_modern_cream", (0.88, 0.85, 0.76, 1.0), 0.72, pbr_set="plaster_stucco", uv_scale=0.55, tex_mix=0.36, nor_strength=0.32)
    m["sgu_royal_blue"] = _make_pbr_mat("city_sgu_royal_blue", (0.06, 0.24, 0.62, 1.0), 0.38, coat=0.22, pbr_set="corrugated_metal", uv_scale=0.8, tex_mix=0.22, nor_strength=0.25)

    m["hcmus_terracotta"] = _make_pbr_mat("city_hcmus_terracotta", (0.76, 0.31, 0.16, 1.0), 0.72, pbr_set="terracotta_brick", uv_scale=0.75, tex_mix=0.48, nor_strength=0.46)
    m["hcmus_tower_white"] = _make_pbr_mat("city_hcmus_tower_white", (0.89, 0.88, 0.85, 1.0), 0.66, pbr_set="plaster_stucco", uv_scale=0.5, tex_mix=0.34, nor_strength=0.30)
    m["hcmus_tan_spandrel"] = _make_pbr_mat("city_hcmus_tan_spandrel", (0.73, 0.68, 0.59, 1.0), 0.64, pbr_set="concrete_weathered", uv_scale=0.6, tex_mix=0.36, nor_strength=0.32)
    m["hcmus_butter_yellow"] = _make_pbr_mat("city_hcmus_butter_yellow", (0.88, 0.72, 0.34, 1.0), 0.75, pbr_set="plaster_stucco", uv_scale=0.65, tex_mix=0.44, nor_strength=0.38)
    m["hcmus_wing_beige"] = _make_pbr_mat("city_hcmus_wing_beige", (0.83, 0.79, 0.70, 1.0), 0.74, pbr_set="plaster_stucco", uv_scale=0.6, tex_mix=0.40, nor_strength=0.34)
    m["hcmus_louver_grey"] = _make_pbr_mat("city_hcmus_louver_grey", (0.36, 0.40, 0.44, 1.0), 0.42, metallic=0.35)

    m["lhp_ivory"] = _make_pbr_mat("city_lhp_ivory", (0.91, 0.87, 0.76, 1.0), 0.74, pbr_set="plaster_stucco", uv_scale=0.65, tex_mix=0.40, nor_strength=0.36)
    m["lhp_mustard"] = _make_pbr_mat("city_lhp_mustard", (0.84, 0.63, 0.23, 1.0), 0.75, pbr_set="plaster_stucco", uv_scale=0.65, tex_mix=0.44, nor_strength=0.38)
    m["lhp_shutter_green"] = _make_pbr_mat("city_lhp_shutter_green", (0.14, 0.28, 0.17, 1.0), 0.62, pbr_set="wood_planks", uv_scale=1.2, tex_mix=0.40, nor_strength=0.42)
    m["lhp_shutter_bluegrey"] = _make_pbr_mat("city_lhp_shutter_bluegrey", (0.42, 0.50, 0.54, 1.0), 0.60, pbr_set="wood_planks", uv_scale=1.2, tex_mix=0.36, nor_strength=0.38)
    m["lhp_plinth_charcoal"] = _make_pbr_mat("city_lhp_plinth_charcoal", (0.24, 0.25, 0.26, 1.0), 0.82, pbr_set="concrete_weathered", uv_scale=0.8, tex_mix=0.45, nor_strength=0.48)

    # Shared Architectural Trims, Roofs, Glass, Metal
    m["trim_white"] = _make_pbr_mat("city_trim_white", (0.94, 0.93, 0.90, 1.0), 0.60, pbr_set="plaster_stucco", uv_scale=0.8, tex_mix=0.22, nor_strength=0.22)
    m["clay_tile_red"] = _make_pbr_mat("city_clay_tile_red", (0.68, 0.21, 0.11, 1.0), 0.66, pbr_set="clay_roof_tiles", uv_scale=1.35, tex_mix=0.62, nor_strength=0.72)
    m["clay_tile_bright"] = _make_pbr_mat("city_clay_tile_bright", (0.76, 0.25, 0.12, 1.0), 0.62, pbr_set="clay_roof_tiles", uv_scale=1.35, tex_mix=0.62, nor_strength=0.72)
    m["wood_brown"] = _make_pbr_mat("city_wood_brown", (0.26, 0.15, 0.08, 1.0), 0.72, pbr_set="wood_planks", uv_scale=1.0, tex_mix=0.48, nor_strength=0.48)
    m["iron_dark"] = _make_pbr_mat("city_iron_dark", (0.11, 0.12, 0.14, 1.0), 0.38, metallic=0.70)
    m["gold_accent"] = _make_pbr_mat("city_gold_accent", (0.88, 0.69, 0.20, 1.0), 0.26, metallic=0.82)
    m["flag_vn_red"] = _make_pbr_mat("city_flag_vn_red", (0.84, 0.09, 0.10, 1.0), 0.65)
    m["clock_green_dial"] = _make_pbr_mat("city_clock_green_dial", (0.12, 0.34, 0.26, 1.0), 0.32, coat=0.3)
    m["glass_dark"] = _make_pbr_mat("city_glass_dark", (0.09, 0.20, 0.26, 1.0), 0.10, metallic=0.22, coat=0.55)
    m["glass_sky"] = _make_pbr_mat("city_glass_sky", (0.16, 0.36, 0.48, 1.0), 0.09, metallic=0.24, coat=0.60)
    m["roof_concrete"] = _make_pbr_mat("city_roof_concrete", (0.52, 0.53, 0.52, 1.0), 0.86, pbr_set="concrete_weathered", uv_scale=0.45, tex_mix=0.52, nor_strength=0.46)
    m["roof_metal_blue"] = _make_pbr_mat("city_roof_metal_blue", (0.13, 0.34, 0.58, 1.0), 0.44, metallic=0.38, pbr_set="corrugated_metal", uv_scale=0.9, tex_mix=0.45, nor_strength=0.55)
    m["roof_metal_red"] = _make_pbr_mat("city_roof_metal_red", (0.56, 0.18, 0.15, 1.0), 0.46, metallic=0.32, pbr_set="corrugated_metal", uv_scale=0.9, tex_mix=0.45, nor_strength=0.55)
    m["roof_dark"] = _make_pbr_mat("city_roof_dark", (0.18, 0.20, 0.24, 1.0), 0.64, pbr_set="concrete_weathered", uv_scale=0.6, tex_mix=0.40, nor_strength=0.38)
    m["skybridge_steel"] = _make_pbr_mat("city_skybridge_steel", (0.22, 0.44, 0.68, 1.0), 0.36, metallic=0.55)

    # Saigon Urban Fabric Palettes (500m surroundings)
    m["urban_cream"] = _make_pbr_mat("city_urban_cream", (0.85, 0.81, 0.73, 1.0), 0.80, pbr_set="plaster_stucco", uv_scale=0.4, tex_mix=0.38, nor_strength=0.30)
    m["urban_ochre"] = _make_pbr_mat("city_urban_ochre", (0.81, 0.70, 0.50, 1.0), 0.80, pbr_set="plaster_stucco", uv_scale=0.4, tex_mix=0.38, nor_strength=0.30)
    m["urban_mint"] = _make_pbr_mat("city_urban_mint", (0.69, 0.79, 0.74, 1.0), 0.80, pbr_set="plaster_stucco", uv_scale=0.4, tex_mix=0.35, nor_strength=0.28)
    m["urban_pale_blue"] = _make_pbr_mat("city_urban_pale_blue", (0.70, 0.77, 0.83, 1.0), 0.78, pbr_set="plaster_stucco", uv_scale=0.4, tex_mix=0.35, nor_strength=0.28)
    m["urban_rose"] = _make_pbr_mat("city_urban_rose", (0.82, 0.70, 0.66, 1.0), 0.80, pbr_set="plaster_stucco", uv_scale=0.4, tex_mix=0.36, nor_strength=0.28)
    m["urban_grey"] = _make_pbr_mat("city_urban_grey", (0.67, 0.68, 0.70, 1.0), 0.78, pbr_set="concrete_weathered", uv_scale=0.4, tex_mix=0.40, nor_strength=0.32)
    m["nowzone_orange"] = _make_pbr_mat("city_nowzone_orange", (0.86, 0.36, 0.10, 1.0), 0.40, coat=0.25)

    # Ground, Roads, Water, Curbs, Foliage
    m["asphalt_road"] = _make_pbr_mat("city_asphalt_road", (0.18, 0.19, 0.21, 1.0), 0.88, pbr_set="asphalt_road", uv_scale=0.55, tex_mix=0.58, nor_strength=0.55)
    m["road_line_white"] = _make_pbr_mat("city_road_line_white", (0.94, 0.94, 0.92, 1.0), 0.62)
    m["road_line_yellow"] = _make_pbr_mat("city_road_line_yellow", (0.94, 0.76, 0.14, 1.0), 0.62)
    m["curb_red"] = _make_pbr_mat("city_curb_red", (0.78, 0.18, 0.14, 1.0), 0.72)
    m["sidewalk_paver"] = _make_pbr_mat("city_sidewalk_paver", (0.62, 0.60, 0.56, 1.0), 0.82, pbr_set="terrazzo_paver", uv_scale=0.85, tex_mix=0.52, nor_strength=0.42)
    m["campus_yard"] = _make_pbr_mat("city_campus_yard", (0.65, 0.63, 0.59, 1.0), 0.80, pbr_set="terrazzo_paver", uv_scale=0.65, tex_mix=0.52, nor_strength=0.40)
    m["granite_steps"] = _make_pbr_mat("city_granite_steps", (0.58, 0.58, 0.60, 1.0), 0.55, pbr_set="granite_marble", uv_scale=0.9, tex_mix=0.48, nor_strength=0.35)
    m["veranda_tile"] = _make_pbr_mat("city_veranda_tile", (0.72, 0.34, 0.24, 1.0), 0.65, pbr_set="terracotta_brick", uv_scale=1.1, tex_mix=0.50, nor_strength=0.35)
    m["city_apron"] = _make_pbr_mat("city_apron_ground", (0.38, 0.39, 0.37, 1.0), 0.94, pbr_set="concrete_weathered", uv_scale=0.25, tex_mix=0.40, nor_strength=0.35)
    m["grass_lawn"] = _make_pbr_mat("city_grass_lawn", (0.21, 0.46, 0.18, 1.0), 0.88, pbr_set="foliage_grass", uv_scale=0.85, tex_mix=0.58, nor_strength=0.48)
    m["pool_water"] = _make_pbr_mat("city_pool_water", (0.06, 0.56, 0.80, 1.0), 0.10, coat=0.65)
    m["pot_terracotta"] = _make_pbr_mat("city_pot_terracotta", (0.68, 0.30, 0.18, 1.0), 0.76)
    m["shrub_green"] = _make_pbr_mat("city_shrub_green", (0.15, 0.40, 0.14, 1.0), 0.86, pbr_set="foliage_grass", uv_scale=1.5, tex_mix=0.45, nor_strength=0.40)
    m["lamp_globe"] = _make_pbr_mat("city_lamp_globe", (0.98, 0.96, 0.86, 1.0), 0.25)

    # Specialized Materials for Verified District 5 Surroundings (EverRich, Lam Son, Zone 3/4)
    m["everrich_teal_glass"] = _make_pbr_mat("city_everrich_teal_glass", (0.08, 0.38, 0.40, 1.0), 0.08, metallic=0.25, coat=0.68)
    m["everrich_dark_spandrel"] = _make_pbr_mat("city_everrich_dark_spandrel", (0.24, 0.20, 0.18, 1.0), 0.62, pbr_set="concrete_weathered", uv_scale=0.6, tex_mix=0.35, nor_strength=0.30)
    m["everrich_red_logo"] = _make_pbr_mat("city_everrich_red_logo", (0.78, 0.10, 0.12, 1.0), 0.35, coat=0.25)
    m["lamson_turf_dark"] = _make_pbr_mat("city_lamson_turf_dark", (0.13, 0.40, 0.14, 1.0), 0.88, pbr_set="foliage_grass", uv_scale=1.1, tex_mix=0.55, nor_strength=0.44)
    m["lamson_turf_light"] = _make_pbr_mat("city_lamson_turf_light", (0.21, 0.50, 0.19, 1.0), 0.88, pbr_set="foliage_grass", uv_scale=1.1, tex_mix=0.55, nor_strength=0.44)
    m["lamson_court_red"] = _make_pbr_mat("city_lamson_court_red", (0.68, 0.23, 0.17, 1.0), 0.72, pbr_set="concrete_weathered", uv_scale=0.8, tex_mix=0.30, nor_strength=0.25)
    m["lamson_court_blue"] = _make_pbr_mat("city_lamson_court_blue", (0.15, 0.37, 0.64, 1.0), 0.72, pbr_set="concrete_weathered", uv_scale=0.8, tex_mix=0.30, nor_strength=0.25)
    m["lamson_tan_roof"] = _make_pbr_mat("city_lamson_tan_roof", (0.75, 0.47, 0.30, 1.0), 0.48, metallic=0.28, pbr_set="corrugated_metal", uv_scale=0.9, tex_mix=0.46, nor_strength=0.56)
    m["lamson_maroon_trim"] = _make_pbr_mat("city_lamson_maroon_trim", (0.44, 0.12, 0.12, 1.0), 0.56, pbr_set="plaster_stucco", uv_scale=0.7, tex_mix=0.30, nor_strength=0.28)
    m["lamson_bleacher_yellow"] = _make_pbr_mat("city_lamson_bleacher_yellow", (0.88, 0.69, 0.15, 1.0), 0.54)
    m["lamson_bleacher_red"] = _make_pbr_mat("city_lamson_bleacher_red", (0.76, 0.16, 0.14, 1.0), 0.54)
    m["saigon_petro_green"] = _make_pbr_mat("city_saigon_petro_green", (0.05, 0.46, 0.22, 1.0), 0.36, coat=0.26)
    m["saigon_petro_yellow"] = _make_pbr_mat("city_saigon_petro_yellow", (0.94, 0.78, 0.10, 1.0), 0.36, coat=0.22)
    m["texas_charcoal"] = _make_pbr_mat("city_texas_charcoal", (0.20, 0.21, 0.23, 1.0), 0.66, pbr_set="concrete_weathered", uv_scale=0.7, tex_mix=0.40, nor_strength=0.36)
    m["shop_awning_blue"] = _make_pbr_mat("city_shop_awning_blue", (0.10, 0.38, 0.76, 1.0), 0.46, metallic=0.24, pbr_set="corrugated_metal", uv_scale=1.1, tex_mix=0.35, nor_strength=0.45)
    m["shop_awning_yellow"] = _make_pbr_mat("city_shop_awning_yellow", (0.88, 0.66, 0.12, 1.0), 0.48, pbr_set="corrugated_metal", uv_scale=1.1, tex_mix=0.35, nor_strength=0.40)
    m["median_curb"] = _make_pbr_mat("city_median_curb", (0.76, 0.76, 0.74, 1.0), 0.78, pbr_set="concrete_weathered", uv_scale=0.8, tex_mix=0.42, nor_strength=0.36)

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
    m["sign_sgu_toa_c"] = _make_sign_material(
        "city_sign_sgu_toa_c",
        "city_sign_sgu_toa_c.png",
        [
            ("TRƯỜNG ĐẠI HỌC SÀI GÒN", 58, (24, 52, 118)),
            ("SAIGON UNIVERSITY", 30, (60, 82, 128)),
        ],
        bg_rgb=(244, 240, 226),
        border_rgb=(205, 178, 108),
        size_px=(1024, 192),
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
    m["sign_hcmus_tower_i"] = _make_sign_material(
        "city_sign_hcmus_tower_i",
        "city_sign_hcmus_tower_i.png",
        [
            ("TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN", 54, (255, 242, 200)),
        ],
        bg_rgb=(182, 74, 38),
        border_rgb=(235, 196, 122),
        size_px=(1024, 160),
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
    m["sign_saigon_petro"] = _make_sign_material(
        "city_sign_saigon_petro",
        "city_sign_saigon_petro.png",
        [("SAIGON PETRO", 66, (255, 230, 60)), ("TRẠM XĂNG DẦU & SẠC XE ĐIỆN", 26, (240, 255, 240))],
        bg_rgb=(12, 114, 52),
        border_rgb=(245, 210, 40),
        size_px=(1024, 224),
    )
    m["sign_texas"] = _make_sign_material(
        "city_sign_texas",
        "city_sign_texas.png",
        [("TEXAS CHICKEN", 68, (255, 214, 48)), ("217 NGUYỄN VĂN CỪ", 28, (255, 255, 255))],
        bg_rgb=(42, 44, 48),
        border_rgb=(235, 148, 28),
        size_px=(1024, 224),
    )
    m["sign_everrich"] = _make_sign_material(
        "city_sign_everrich",
        "city_sign_everrich.png",
        [("THE EVERRICH INFINITY", 56, (255, 246, 220)), ("290 AN DƯƠNG VƯƠNG • PHÁT ĐẠT", 26, (220, 232, 245))],
        bg_rgb=(28, 36, 48),
        border_rgb=(210, 178, 104),
        size_px=(1024, 200),
    )
    return m


# ---------------------------------------------------------------------------
# Real Instanced CC0 Botanical Tree Library (Replaces ALL Low-Poly Icospheres!)
# ---------------------------------------------------------------------------
class CityTreeLibrary:
    """Loads optimized CC0 GLB tropical trees once and instances shared Mesh datablocks
    so 70+ photoreal trees add <0.5 MB to city_context_500m.glb!"""

    def __init__(self, target_col: bpy.types.Collection) -> None:
        self.col = target_col
        self.templates: dict[str, tuple[bpy.types.Mesh, float]] = {}
        self.count = 0
        self._load_template("shade_a", TREES_DIR / "ph_island_tree_01_opt.glb", target_h=9.6)
        self._load_template("shade_b", TREES_DIR / "ph_jacaranda_tree_opt.glb", target_h=9.2)
        self._load_template("shade_c", TREES_DIR / "ph_island_tree_02_opt.glb", target_h=8.4)
        self._load_template("palm", TREES_DIR / "hcmue_royal_palm_opt.glb", target_h=10.5)

    def _load_template(self, key: str, glb_path: Path, target_h: float) -> None:
        if not glb_path.is_file():
            return
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        added = [o for o in bpy.data.objects if o not in before]
        mesh_objs = [o for o in added if o.type == "MESH"]
        if not mesh_objs:
            for o in added:
                bpy.data.objects.remove(o, do_unlink=True)
            return

        # Bake world transforms and merge into 1 clean shared template mesh normalized to Z_min=0, height=target_h
        bpy.ops.object.select_all(action="DESELECT")
        for o in mesh_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = mesh_objs[0]
        if len(mesh_objs) > 1:
            bpy.ops.object.join()
        merged = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        # Normalize base to origin (0,0,0) and height to target_h
        verts = merged.data.vertices
        if len(verts) > 0:
            xs = [v.co.x for v in verts]
            ys = [v.co.y for v in verts]
            zs = [v.co.z for v in verts]
            cx = (min(xs) + max(xs)) * 0.5
            cy = (min(ys) + max(ys)) * 0.5
            z0 = min(zs)
            cur_h = max(0.5, max(zs) - z0)
            sc = target_h / cur_h
            for v in verts:
                v.co.x = (v.co.x - cx) * sc
                v.co.y = (v.co.y - cy) * sc
                v.co.z = (v.co.z - z0) * sc
            merged.data.update()

        mesh_data = merged.data
        mesh_data.name = f"CityTreeMesh_{key}"
        mesh_data.use_fake_user = True
        # Ensure clean PBR foliage roughness & zero accidental emissive glow
        for mat in mesh_data.materials:
            if mat and mat.use_nodes and mat.node_tree:
                bsdf = mat.node_tree.nodes.get("Principled BSDF")
                if bsdf:
                    if "Emission Strength" in bsdf.inputs:
                        bsdf.inputs["Emission Strength"].default_value = 0.0
                    if "Roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
                        bsdf.inputs["Roughness"].default_value = max(0.68, bsdf.inputs["Roughness"].default_value)

        # Remove temporary imported objects (keep mesh_data alive!)
        for o in added:
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        self.templates[key] = (mesh_data, target_h)

    def place(self, x: float, y: float, z0: float = 0.0, scale: float = 1.0, kind: str | None = None, yaw_deg: float | None = None) -> None:
        if not self.templates:
            return
        if kind is None or kind not in self.templates:
            keys = [k for k in ("shade_a", "shade_b", "shade_c") if k in self.templates]
            if not keys:
                keys = list(self.templates.keys())
            kind = keys[int(det_hash(f"tk_{x:.1f}_{y:.1f}") * len(keys)) % len(keys)]
        mesh_data, _ = self.templates[kind]
        obj = bpy.data.objects.new(f"CityTree_{kind}_{self.count:03d}", mesh_data)
        obj.location = (x, y, z0)
        yaw = yaw_deg if yaw_deg is not None else det_hash(f"ty_{x:.1f}_{y:.1f}") * 360.0
        obj.rotation_euler = (0.0, 0.0, math.radians(yaw))
        obj.scale = (scale, scale, scale)
        self.col.objects.link(obj)
        self.count += 1


# ---------------------------------------------------------------------------
# Fast Material-Batched BMesh Accumulator (keeps GLB clean & fast for Three.js!)
# ---------------------------------------------------------------------------
class CityBatcher:
    def __init__(self, materials: dict[str, bpy.types.Material], trees: CityTreeLibrary | None = None) -> None:
        self.materials = materials
        self.trees = trees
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
        pitch_rad: float = 0.0,
        roll_rad: float = 0.0,
    ) -> None:
        if sx <= 0.01 or sy <= 0.01 or sz <= 0.01:
            return
        bm = self._bm(mat_key)
        m = (
            Matrix.Translation((cx, cy, z0 + sz * 0.5))
            @ Matrix.Rotation(yaw_rad, 4, "Z")
            @ Matrix.Rotation(pitch_rad, 4, "Y")
            @ Matrix.Rotation(roll_rad, 4, "X")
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
        segs: int = 12,
        rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        if h <= 0.01:
            return
        bm = self._bm(mat_key)
        m = Matrix.Translation((cx, cy, z0 + h * 0.5)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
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
        bm = self._bm(mat_key)
        rot = Matrix.Rotation(yaw_rad, 4, "Z")
        t = Matrix.Translation((cx, cy, z0))
        hx = sx * 0.5 + overhang
        hy = sy * 0.5 + overhang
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

    def add_prism_poly(self, mat_key: str, pts_2d: list[tuple[float, float]], z0: float, z1: float) -> None:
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
        try:
            top_f = bm.faces.new(vt)
            bmesh.ops.triangulate(bm, faces=[top_f])
        except ValueError:
            pass

    def add_flat_poly(self, mat_key: str, pts_2d: list[tuple[float, float]], z: float) -> None:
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

    def add_road_strip(self, mat_key: str, pts_2d: list[tuple[float, float]], width: float, z: float) -> None:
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
            ex, ey = dx / L * (hw * 0.45), dy / L * (hw * 0.45)
            v0 = bm.verts.new((x0 - ex - nx, y0 - ey - ny, z))
            v1 = bm.verts.new((x1 + ex - nx, y1 + ey - ny, z))
            v2 = bm.verts.new((x1 + ex + nx, y1 + ey + ny, z))
            v3 = bm.verts.new((x0 - ex + nx, y0 - ey + ny, z))
            try:
                bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                pass

    def add_flagpole(self, x: float, y: float, z0: float = 0.0, height: float = 11.5, flag_dir_rad: float = 0.2) -> None:
        self.add_box("trim_white", x, y, z0, 1.35, 1.35, 0.55)
        self.add_cylinder("trim_white", x, y, z0 + 0.55, 0.09, 0.045, height - 0.55, segs=10)
        self.add_cylinder("gold_accent", x, y, z0 + height, 0.11, 0.11, 0.22, segs=10)
        # Vietnamese red flag with golden star centered!
        fw, fh = 2.4, 1.6
        fx = x + math.cos(flag_dir_rad) * (fw * 0.5 + 0.06)
        fy = y + math.sin(flag_dir_rad) * (fw * 0.5 + 0.06)
        fz = z0 + height - fh - 0.15
        self.add_box("flag_vn_red", fx, fy, fz, fw, 0.05, fh, yaw_rad=flag_dir_rad)
        self.add_box("gold_accent", fx, fy, fz + fh * 0.34, 0.52, 0.08, 0.52, yaw_rad=flag_dir_rad)

    def add_potted_bonsai(self, x: float, y: float, z0: float = 0.0, scale: float = 1.0) -> None:
        self.add_cylinder("pot_terracotta", x, y, z0, 0.36 * scale, 0.44 * scale, 0.58 * scale, segs=10)
        self.add_cylinder("wood_brown", x, y, z0 + 0.55 * scale, 0.08 * scale, 0.06 * scale, 0.65 * scale, segs=8)
        self.add_cylinder("shrub_green", x, y, z0 + 0.95 * scale, 0.58 * scale, 0.34 * scale, 0.72 * scale, segs=10)

    def add_streetlamp(self, x: float, y: float, z0: float = 0.0, arm_yaw_rad: float = 0.0) -> None:
        self.add_box("roof_concrete", x, y, z0, 0.42, 0.42, 0.32)
        self.add_cylinder("iron_dark", x, y, z0 + 0.32, 0.08, 0.05, 7.6, segs=8)
        ax = x + math.cos(arm_yaw_rad) * 0.95
        ay = y + math.sin(arm_yaw_rad) * 0.95
        self.add_box("iron_dark", ax, ay, z0 + 7.75, 1.9, 0.08, 0.08, yaw_rad=arm_yaw_rad)
        lx = x + math.cos(arm_yaw_rad) * 1.75
        ly = y + math.sin(arm_yaw_rad) * 1.75
        self.add_box("lamp_globe", lx, ly, z0 + 7.58, 0.45, 0.24, 0.14, yaw_rad=arm_yaw_rad)

    def add_tree(self, x: float, y: float, z0: float = 0.0, scale: float = 1.0, variant: int = 0, kind: str | None = None) -> None:
        if self.trees is not None and self.trees.templates:
            if kind is None:
                kind = ("shade_a", "shade_b", "shade_c")[variant % 3]
            self.trees.place(x, y, z0, scale=scale, kind=kind)
            return
        # Fallback only if GLB dir missing
        self.add_cylinder("wood_brown", x, y, z0, 0.24 * scale, 0.16 * scale, 3.2 * scale, segs=6)
        self.add_cylinder("shrub_green", x, y, z0 + 3.0 * scale, 2.2 * scale, 1.6 * scale, 3.5 * scale, segs=10)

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
        depth: float = 0.62,
        outward_sign: float = 1.0,
    ) -> None:
        """High-detail semicircular Romanesque arch colonnade with smooth 5-step spandrel curve,
        impost capitals, molded plinth bases, recessed arched shutters, and continuous white cornice."""
        dx, dy = x1 - x0, y1 - y0
        total_len = math.hypot(dx, dy)
        if total_len < 1.0 or n_bays < 1:
            return
        yaw = math.atan2(dy, dx)
        ux, uy = dx / total_len, dy / total_len
        nx = (-uy) * outward_sign
        ny = ux * outward_sign
        bay_w = total_len / n_bays
        pier_w = max(0.36, min(0.62, bay_w * 0.24))
        clear_w = max(0.5, bay_w - pier_w)
        arch_r = min(clear_w * 0.5, h * 0.30)
        z_spring = z0 + h - arch_r - 0.55

        # Recessed inner backing wall behind arches
        mx, my = (x0 + x1) * 0.5 - nx * (depth * 0.62), (y0 + y1) * 0.5 - ny * (depth * 0.62)
        self.add_box(recess_mat, mx, my, z0 + 0.12, total_len - 0.3, 0.24, h - 0.22, yaw_rad=yaw)

        # Piers + Plinths + Impost Capitals
        for i in range(n_bays + 1):
            t = i / n_bays
            px = x0 + dx * t
            py = y0 + dy * t
            self.add_box(wall_mat, px, py, z0, pier_w, depth, h, yaw_rad=yaw)
            self.add_box(trim_mat, px, py, z0, pier_w + 0.12, depth + 0.10, 0.38, yaw_rad=yaw)
            self.add_box(trim_mat, px, py, z_spring - 0.10, pier_w + 0.14, depth + 0.12, 0.18, yaw_rad=yaw)

        # Continuous top entablature & crisp molded cornice
        cx_l, cy_l = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        self.add_box(wall_mat, cx_l, cy_l, z_spring + arch_r, total_len + 0.1, depth, (z0 + h) - (z_spring + arch_r), yaw_rad=yaw)
        self.add_box(trim_mat, cx_l, cy_l, z0 + h - 0.16, total_len + 0.28, depth + 0.22, 0.22, yaw_rad=yaw)

        # Smooth multi-stepped semicircular arch curve spandrels inside each bay
        n_slices = 5
        for i in range(n_bays):
            bx = x0 + dx * ((i + 0.5) / n_bays)
            by = y0 + dy * ((i + 0.5) / n_bays)
            for s_idx in range(n_slices):
                ang0 = (math.pi * 0.5) * (s_idx / n_slices)
                ang1 = (math.pi * 0.5) * ((s_idx + 1) / n_slices)
                z_lo = z_spring + arch_r * math.sin(ang0)
                z_hi = z_spring + arch_r * math.sin(ang1)
                x_edge = (clear_w * 0.5) * math.cos((ang0 + ang1) * 0.5)
                seg_w = max(0.08, (clear_w * 0.5) - x_edge)
                seg_h = max(0.08, (z_spring + arch_r) - z_lo)
                for sgn in (-1.0, 1.0):
                    off = sgn * (clear_w * 0.5 - seg_w * 0.5)
                    self.add_box(wall_mat, bx + ux * off, by + uy * off, z_lo, seg_w, depth, seg_h, yaw_rad=yaw)
                    # Crisp white archivolt edge ring
                    ring_off = sgn * x_edge
                    self.add_box(trim_mat, bx + ux * ring_off, by + uy * ring_off, z_lo, 0.12, depth + 0.08, max(0.10, z_hi - z_lo + 0.04), yaw_rad=yaw)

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
        mesh = bpy.data.meshes.new(obj_name)
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        hw, hh = width * 0.5, height * 0.5
        v0 = bm.verts.new((-hw, 0.0, -hh))
        v1 = bm.verts.new((hw, 0.0, -hh))
        v2 = bm.verts.new((hw, 0.0, hh))
        v3 = bm.verts.new((-hw, 0.0, hh))
        f_front = bm.faces.new((v0, v1, v2, v3))
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for loop, uv in zip(f_front.loops, uvs):
            loop[uv_layer].uv = uv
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

    # SGU Sidewalk along South side of An Duong Vuong (Y = -28.8..-24.0) + Red-White Saigon Curb!
    batch.add_box("sidewalk_paver", 24.0, -26.4, -0.10, 290.0, 4.8, 0.16)
    x_c = -120.0
    ci = 0
    while x_c < 168.0:
        batch.add_box("curb_red" if ci % 2 == 0 else "trim_white", x_c + 0.75, -24.1, -0.04, 1.46, 0.28, 0.16)
        x_c += 1.5
        ci += 1

    # Perimeter street fence along An Duong Vuong (North edge of SGU at Y = -28.8)
    gate_cx, gate_y = 28.0, -28.8
    for seg_x0, seg_x1 in [(-120.0, gate_cx - 8.2), (gate_cx + 8.2, 165.0)]:
        seg_len = seg_x1 - seg_x0
        batch.add_box("sgu_modern_cream", (seg_x0 + seg_x1) * 0.5, gate_y, 0.0, seg_len, 0.36, 0.95)
        batch.add_box("iron_dark", (seg_x0 + seg_x1) * 0.5, gate_y, 0.95, seg_len, 0.10, 1.50)
        batch.add_box("iron_dark", (seg_x0 + seg_x1) * 0.5, gate_y, 2.42, seg_len, 0.14, 0.08)
        n_posts = max(2, int(seg_len / 5.5))
        for k in range(n_posts + 1):
            px = seg_x0 + seg_len * (k / n_posts)
            batch.add_box("sgu_modern_cream", px, gate_y, 0.0, 0.54, 0.54, 2.75)
            batch.add_box("trim_white", px, gate_y, 2.75, 0.66, 0.66, 0.18)

    # Grand SGU Main Gate Pillars + Sleek Royal-Blue Overhead Sign Beam (100% unobstructed!)
    for sx in (-7.4, 7.4):
        batch.add_box("sgu_modern_cream", gate_cx + sx, gate_y, 0.0, 1.45, 1.45, 5.8)
        batch.add_box("trim_white", gate_cx + sx, gate_y, 0.0, 1.65, 1.65, 0.45)
        batch.add_box("trim_white", gate_cx + sx, gate_y, 5.8, 1.70, 1.70, 0.32)
    batch.add_box("sgu_royal_blue", gate_cx, gate_y, 4.35, 16.8, 0.72, 1.95)
    batch.add_sign_panel("sign_sgu_gate", gate_cx, gate_y + 0.44, 5.32, 15.8, 1.80, math.pi, sign_col, "Sign_SGU_MainGate")
    # Open iron sliding gate leaves tucked cleanly to sides
    batch.add_box("iron_dark", gate_cx - 5.4, gate_y - 0.15, 0.1, 3.0, 0.10, 2.7)
    batch.add_box("iron_dark", gate_cx + 5.4, gate_y - 0.15, 0.1, 3.0, 0.10, 2.7)
    # Heritage 1-story guardhouse inside to the West
    batch.add_box("sgu_ochre", gate_cx - 10.6, gate_y - 4.4, 0.0, 4.8, 3.8, 3.2)
    batch.add_box("sgu_plinth_sage", gate_cx - 10.6, gate_y - 4.4, 0.0, 4.95, 3.95, 0.70)
    batch.add_hipped_roof("clay_tile_red", gate_cx - 10.6, gate_y - 4.4, 3.2, 4.8, 3.8, 1.7, overhang=0.58)

    # Paved axial forecourt plaza markings & stone benches
    batch.add_box("granite_steps", gate_cx, -56.0, -0.01, 24.0, 48.0, 0.04)
    for bx in (gate_cx - 12.5, gate_cx + 12.5):
        for by in (-46.0, -58.0, -70.0):
            batch.add_box("trim_white", bx, by, 0.0, 0.55, 1.8, 0.48)
            batch.add_potted_bonsai(bx, by - 1.5, 0.0, scale=0.95)

    # Helper to build authentic 2F French-Chinese Colonial Heritage Wing (Toa C & Toa B — matches Jul 2025 photo!)
    def build_sgu_colonial_block(wid: int, has_clock_tower: bool) -> None:
        if wid not in ways:
            return
        handled_ways.add(wid)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        w, d = x1 - x0, y1 - y0
        h_g, h_2 = 4.5, 4.2
        h_tot = h_g + h_2

        # Sage-green masonry plinth + vibrant golden-yellow 2F walls + white molded belt courses
        batch.add_box("sgu_plinth_sage", cx, cy, 0.0, w + 0.35, d + 0.35, 1.05)
        batch.add_box("sgu_ochre", cx, cy, 1.0, w - 0.6, d - 0.6, h_tot - 1.0)
        batch.add_box("trim_white", cx, cy, h_g - 0.16, w + 0.42, d + 0.42, 0.34)
        batch.add_box("trim_white", cx, cy, h_tot - 0.22, w + 0.56, d + 0.56, 0.38)

        # Ground-floor smooth semicircular Romanesque arched colonnades on North & South facades
        # Note: for x0->x1 (+X), normal (-uy, ux) = (0, +1) = NORTH (+Y).
        # So outward_sign=+1.0 on North (y1) pushes recessed backing SOUTH (inside building!),
        # and outward_sign=-1.0 on South (y0) pushes recessed backing NORTH (inside building!).
        n_bays = max(12, int(w / 4.8))
        batch.add_arch_colonnade_row("sgu_ochre", "trim_white", "wood_brown", x0 + 1.0, y1, x1 - 1.0, y1, 0.0, h_g, n_bays, depth=0.72, outward_sign=1.0)
        batch.add_arch_colonnade_row("sgu_ochre", "trim_white", "wood_brown", x0 + 1.0, y0, x1 - 1.0, y0, 0.0, h_g, n_bays, depth=0.72, outward_sign=-1.0)
        batch.add_box("clay_tile_red", cx, y0 - 0.90, h_g - 0.35, w + 0.4, 2.0, 0.38)

        # 2F projecting balustraded French balconies + dark-green arched shutters + pilasters
        for i in range(n_bays):
            bx = x0 + 1.0 + (w - 2.0) * ((i + 0.5) / n_bays)
            for fy, sgn in ((y1 + 0.08, 1.0), (y0 - 0.08, -1.0)):
                # Skip center pediment bay on North face if clock tower present
                if has_clock_tower and sgn > 0 and abs(bx - cx) < 6.4:
                    continue
                batch.add_box("lhp_shutter_green", bx, fy, h_g + 0.95, 1.65, 0.32, 2.55)
                batch.add_box("trim_white", bx, fy, h_g + 0.85, 2.05, 0.38, 0.16)
                batch.add_box("trim_white", bx, fy, h_g + 3.50, 2.15, 0.42, 0.22)
                # Turned yellow classical balustrade railing across 2F windows
                batch.add_box("sgu_ochre", bx, fy + sgn * 0.26, h_g + 0.12, 2.6, 0.24, 0.16)
                batch.add_box("sgu_ochre", bx, fy + sgn * 0.26, h_g + 0.92, 2.6, 0.22, 0.14)
                for bk in (-0.95, -0.48, 0.0, 0.48, 0.95):
                    batch.add_box("sgu_ochre", bx + bk, fy + sgn * 0.26, h_g + 0.28, 0.14, 0.14, 0.64)
            # Vertical pilasters between bays
            px = x0 + 1.0 + (w - 2.0) * (i / n_bays)
            batch.add_box("sgu_ochre", px, y1 + 0.18, h_g, 0.52, 0.42, h_2)
            batch.add_box("trim_white", px, y1 + 0.22, h_tot - 0.42, 0.64, 0.48, 0.24)

        # Steep red clay-tile hipped roof + carved dark-brown wooden eave bracket fascia
        batch.add_box("wood_brown", cx, cy, h_tot + 0.05, w + 1.6, d + 1.6, 0.28)
        batch.add_hipped_roof("clay_tile_red", cx, cy, h_tot + 0.20, w, d, 4.8, overhang=1.15)

        # Classic rooftop dormer windows along both slopes
        for k in (-3, -2, -1, 1, 2, 3):
            dx_d = cx + k * (w * 0.125)
            for dy_s in (-d * 0.26, d * 0.26):
                batch.add_box("trim_white", dx_d, cy + dy_s, h_tot + 1.3, 1.85, 1.8, 1.95)
                batch.add_box("wood_brown", dx_d, cy + dy_s + (0.85 if dy_s > 0 else -0.85), h_tot + 1.55, 1.15, 0.25, 1.25)
                batch.add_hipped_roof("clay_tile_red", dx_d, cy + dy_s, h_tot + 3.25, 1.95, 1.9, 0.95, overhang=0.28)

        # Iconic SGU Central Pavilion, Pointed Red-Tile Pediment, Blue SGU Crest & Green-Dial Clock Tower!
        if has_clock_tower:
            # Projecting frontispiece bay (11.8m wide, full height + pitched gable pediment!)
            batch.add_box("sgu_ochre", cx, y1 + 0.85, 0.0, 12.2, 2.2, h_tot + 3.6)
            batch.add_box("sgu_plinth_sage", cx, y1 + 0.95, 0.0, 12.5, 2.4, 1.05)
            # Flanking paired pilasters on central pavilion
            for sx_p in (-5.6, -4.6, 4.6, 5.6):
                batch.add_box("sgu_ochre", cx + sx_p, y1 + 2.02, 0.0, 0.65, 0.55, h_tot + 2.6)
                batch.add_box("trim_white", cx + sx_p, y1 + 2.08, h_g - 0.1, 0.82, 0.65, 0.26)
                batch.add_box("trim_white", cx + sx_p, y1 + 2.08, h_tot - 0.1, 0.82, 0.65, 0.28)
            # Grand rectangular ground entrance passage + inner shadow + potted bonsai flanking door
            batch.add_box("wood_brown", cx, y1 + 1.45, 0.0, 4.4, 1.4, 3.85)
            batch.add_box("trim_white", cx, y1 + 2.05, 3.85, 5.6, 0.45, 1.05)
            batch.add_sign_panel("sign_sgu_toa_c", cx, y1 + 2.34, 4.38, 5.2, 0.86, math.pi, sign_col, "Sign_SGU_ToaC_Portal")
            batch.add_potted_bonsai(cx - 3.3, y1 + 2.8, 0.0, scale=1.15)
            batch.add_potted_bonsai(cx + 3.3, y1 + 2.8, 0.0, scale=1.15)
            # 4 iconic slender arched sage-green louvered shutters on central 2F bay!
            for sx_w in (-2.25, -0.75, 0.75, 2.25):
                batch.add_box("lhp_shutter_bluegrey", cx + sx_w, y1 + 2.02, h_g + 0.85, 1.05, 0.26, 2.85)
                batch.add_box("trim_white", cx + sx_w, y1 + 2.08, h_g + 3.72, 1.18, 0.30, 0.18)
            # Iconic arched fanlight & circular royal-blue SGU crest medallion at apex of pediment!
            batch.add_cylinder("trim_white", cx, y1 + 2.08, h_tot + 0.35, 1.48, 1.48, 0.22, segs=18, rot_euler=(math.pi * 0.5, 0.0, 0.0))
            batch.add_cylinder("sgu_royal_blue", cx, y1 + 2.18, h_tot + 0.52, 1.18, 1.18, 0.20, segs=18, rot_euler=(math.pi * 0.5, 0.0, 0.0))
            batch.add_box("trim_white", cx, y1 + 2.30, h_tot + 1.55, 1.10, 0.08, 0.34)
            # Pointed triangular red clay-tile pediment gable roof crowning the frontispiece!
            batch.add_hipped_roof("clay_tile_red", cx, y1 + 0.85, h_tot + 3.55, 12.6, 3.6, 2.8, overhang=0.75, gable=True)
            batch.add_box("wood_brown", cx, y1 + 2.05, h_tot + 3.45, 13.4, 0.45, 0.26)

            # Raised square SGU Clock Tower Cupola (elevated clearly above pediment gable!) + Green-Dial Clocks!
            tw = 5.4
            z_tw = h_tot + 5.1
            batch.add_box("sgu_ochre", cx, cy + 2.4, z_tw - 1.6, tw, tw, 7.0)
            for sx_c in (-tw * 0.48, tw * 0.48):
                for sy_c in (-tw * 0.48, tw * 0.48):
                    batch.add_box("trim_white", cx + sx_c, cy + 2.4 + sy_c, z_tw - 1.2, 0.65, 0.65, 6.6)
            batch.add_box("wood_brown", cx, cy + 2.4, z_tw + 5.35, tw + 2.4, tw + 2.4, 0.38)
            # Round green clock dials on all 4 faces with crisp white bezel & hands!
            for ox, oy, rot_e in (
                (0.0, tw * 0.52, (math.pi * 0.5, 0.0, 0.0)),
                (0.0, -tw * 0.52, (math.pi * 0.5, 0.0, 0.0)),
                (tw * 0.52, 0.0, (0.0, math.pi * 0.5, 0.0)),
                (-tw * 0.52, 0.0, (0.0, math.pi * 0.5, 0.0)),
            ):
                batch.add_cylinder("trim_white", cx + ox, cy + 2.4 + oy, z_tw + 1.55, 1.44, 1.44, 0.20, segs=18, rot_euler=rot_e)
                batch.add_cylinder("clock_green_dial", cx + ox * 1.04, cy + 2.4 + oy * 1.04, z_tw + 1.72, 1.22, 1.22, 0.20, segs=18, rot_euler=rot_e)
                batch.add_box("trim_white", cx + ox * 1.09, cy + 2.4 + oy * 1.09, z_tw + 2.80, 0.10 if oy != 0 else 0.18, 0.18 if oy != 0 else 0.10, 0.80)
                batch.add_box("trim_white", cx + ox * 1.09 + (0.30 if oy != 0 else 0.0), cy + 2.4 + oy * 1.09 + (0.0 if oy != 0 else 0.30), z_tw + 2.95, 0.62 if oy != 0 else 0.18, 0.18 if oy != 0 else 0.62, 0.10)
            batch.add_pyramid("clay_tile_red", cx, cy + 2.4, z_tw + 5.70, tw + 2.7, tw + 2.7, 4.4, top_scale=0.05)
            batch.add_cylinder("gold_accent", cx, cy + 2.4, z_tw + 10.1, 0.14, 0.04, 2.2, segs=8)

    build_sgu_colonial_block(1043347160, has_clock_tower=True)   # Toa C (Central Heritage Clock Tower)
    build_sgu_colonial_block(1043347159, has_clock_tower=False)  # Toa B (South Heritage Wing)

    # 3F Perpendicular Ochre Gable Wing (Trung tam KLF - way 1043347158)
    if 1043347158 in ways:
        handled_ways.add(1043347158)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1043347158]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_box("sgu_plinth_sage", cx, cy, 0.0, w + 0.24, d + 0.24, 0.95)
        batch.add_box("sgu_ochre", cx, cy, 0.95, w, d, 11.4)
        for fl_z in (4.1, 8.1, 12.2):
            batch.add_box("trim_white", cx, cy, fl_z, w + 0.38, d + 0.38, 0.28)
        for ky in (-4.8, 0.0, 4.8):
            batch.add_box("lhp_shutter_green", x0 - 0.12, cy + ky, 8.9, 0.28, 2.0, 2.6)
            batch.add_box("trim_white", x0 - 0.14, cy + ky, 11.45, 0.34, 2.3, 0.24)
            batch.add_box("lhp_shutter_green", x0 - 0.12, cy + ky, 4.9, 0.28, 2.0, 2.3)
        batch.add_box("clay_tile_red", x0 - 1.35, cy, 3.65, 2.7, 7.6, 0.42)
        batch.add_hipped_roof("clay_tile_red", cx, cy, 12.4, w, d, 3.8, overhang=0.78, gable=True)

    # Modern Gate-Side 5F Blocks: Toa hieu bo (1043347161) & Toa D (1043347162)
    def build_sgu_modern_block(wid: int, floors: int, add_royal_blue_tower: bool = False) -> None:
        if wid not in ways:
            return
        handled_ways.add(wid)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        fh = 3.55
        h_tot = floors * fh
        batch.add_prism_poly("sgu_modern_cream", pts, 0.0, h_tot)
        for fl in range(floors):
            zf = fl * fh
            batch.add_box("trim_white", cx, cy, zf + fh - 0.24, w + 0.40, d + 0.40, 0.28)
            # Subtle aluminum sun-breaker ledges & crisp tinted glass ribbons
            if fl >= 1:
                batch.add_box("glass_dark", cx, y1 + 0.06, zf + 0.95, w - 2.4, 0.24, 1.85)
                batch.add_box("glass_dark", cx, y0 - 0.06, zf + 0.95, w - 2.4, 0.24, 1.85)
                batch.add_box("glass_dark", x0 - 0.06, cy, zf + 0.95, 0.24, d - 2.4, 1.85)
                batch.add_box("glass_dark", x1 + 0.06, cy, zf + 0.95, 0.24, d - 2.4, 1.85)
                batch.add_box("hcmus_louver_grey", cx, y1 + 0.24, zf + 2.82, w - 2.2, 0.36, 0.10)
        batch.add_prism_poly("roof_concrete", pts, h_tot, h_tot + 0.55)
        # Rooftop parapet & stair penthouse
        batch.add_box("trim_white", cx, cy, h_tot + 0.55, w * 0.28, d * 0.28, 2.2)
        if add_royal_blue_tower:
            batch.add_box("sgu_royal_blue", x1 - 3.6, y1 - 2.8, 0.0, 7.6, 6.4, h_tot + 3.0)
            batch.add_box("glass_sky", x1 - 3.6, y1 + 0.46, 2.0, 3.9, 0.28, h_tot - 1.2)
            for fl_t in range(1, floors + 1):
                batch.add_box("trim_white", x1 - 3.6, y1 + 0.56, fl_t * fh, 4.1, 0.16, 0.18)
            batch.add_box("trim_white", x1 - 3.6, y1 - 2.8, h_tot + 3.0, 8.1, 6.9, 0.38)

    build_sgu_modern_block(1043347162, 5, add_royal_blue_tower=True)   # Toa D (right beside SGU gate!)
    build_sgu_modern_block(1043347161, 5, add_royal_blue_tower=False)  # Toa hieu bo (left beside SGU gate)
    build_sgu_modern_block(1043347156, 9, add_royal_blue_tower=False)  # Toa E (9F tower)
    build_sgu_modern_block(1043347155, 5, add_royal_blue_tower=False)  # Toa hoi truong A
    build_sgu_modern_block(1043358637, 4, add_royal_blue_tower=False)  # Toa A (south wing)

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
            h = fls * 3.45
            batch.add_prism_poly("sgu_modern_cream" if fls >= 3 else "sgu_ochre", pts, 0.0, h)
            batch.add_prism_poly(roof_m, pts, h, h + 0.45)

    # Central SGU courtyard flagpole + lawns + carefully framed real CC0 trees (clear of Gate 273 & Clock Tower vista!)
    batch.add_box("grass_lawn", 22.0, -120.0, -0.01, 28.0, 22.0, 0.08)
    batch.add_flagpole(28.0, -68.0, 0.0, height=11.5, flag_dir_rad=0.15)
    for tx, ty, sc, tk in [
        (10.5, -56.0, 1.15, "shade_a"), (44.5, -56.0, 1.10, "shade_b"),
        (12.0, -76.0, 1.20, "shade_c"), (44.0, -76.0, 1.15, "shade_a"),
        (10.0, -116.0, 1.35, "shade_b"), (40.0, -122.0, 1.25, "shade_a"),
        (20.0, -172.0, 1.30, "shade_c"), (-38.0, -96.0, 1.20, "shade_a"),
        (90.0, -95.0, 1.25, "shade_b"),
        (17.5, -31.5, 0.95, "palm"), (38.5, -31.5, 0.95, "palm"),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, kind=tk)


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

    # Sidewalk & Saigon Red-White Curb along West side of Nguyen Van Cu (X = 176.9..182.0, Y = 140..255)
    batch.add_box("sidewalk_paver", 179.5, 197.5, -0.10, 5.2, 118.0, 0.16)
    y_c = 140.0
    ci = 0
    while y_c < 254.0:
        batch.add_box("curb_red" if ci % 2 == 0 else "trim_white", 182.0, y_c + 0.75, -0.04, 0.28, 1.46, 0.16)
        y_c += 1.5
        ci += 1

    # Authentic 227 Nguyen Van Cu Streetfront Fence & Main Gate
    fx = 176.9
    gate_cy = 186.5
    for y_a, y_b in [(141.0, gate_cy - 6.5), (gate_cy + 6.5, 234.0)]:
        seg_l = y_b - y_a
        batch.add_box("hcmus_terracotta", fx, (y_a + y_b) * 0.5, 0.0, 0.42, seg_l, 0.88)
        batch.add_box("iron_dark", fx, (y_a + y_b) * 0.5, 0.88, 0.10, seg_l, 1.55)
        n_p = max(2, int(seg_l / 5.5))
        for k in range(n_p + 1):
            py = y_a + seg_l * (k / n_p)
            batch.add_box("hcmus_tower_white", fx, py, 0.0, 0.54, 0.54, 2.80)
            batch.add_pyramid("gold_accent", fx, py, 2.80, 0.48, 0.48, 0.36)
    # Monumental crisp white gate piers with stepped moldings & gold finial caps
    for sy in (-6.6, 6.6):
        batch.add_box("hcmus_tower_white", fx, gate_cy + sy, 0.0, 1.25, 1.25, 4.1)
        batch.add_box("trim_white", fx, gate_cy + sy, 3.85, 1.45, 1.45, 0.28)
        batch.add_pyramid("gold_accent", fx, gate_cy + sy, 4.13, 0.96, 0.96, 0.56)
    batch.add_box("lhp_shutter_green", fx - 0.15, gate_cy - 4.4, 0.1, 0.14, 3.2, 2.6)
    batch.add_box("lhp_shutter_green", fx - 0.15, gate_cy + 4.4, 0.1, 0.14, 3.2, 2.6)
    # Royal-blue HCMUS monument sign & terracotta address wall facing Nguyen Van Cu (+X)
    batch.add_box("sgu_royal_blue", fx + 0.65, gate_cy + 11.2, 0.0, 0.58, 8.2, 2.85)
    batch.add_box("trim_white", fx + 0.65, gate_cy + 11.2, 2.85, 0.72, 8.5, 0.18)
    batch.add_sign_panel("sign_hcmus_gate", fx + 1.05, gate_cy + 11.2, 1.50, 7.6, 2.30, math.pi * 0.5, sign_col, "Sign_HCMUS_227NVC")
    batch.add_box("hcmus_terracotta", fx + 0.65, gate_cy - 10.5, 0.0, 0.55, 5.4, 2.2)

    # 1. Iconic 11-Story Tower I (way 330262016) — matched to real 227 NVC photos!
    if 330262016 in ways:
        handled_ways.add(330262016)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[330262016]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        h_base = 8.6       # 2-story monumental terracotta portico
        h_upper = 9 * 3.6  # 9 upper floors => 41.0m total
        h_tot = h_base + h_upper

        batch.add_box("hcmus_tower_white", cx, cy, 0.0, w - 1.4, d - 1.0, h_base)
        # Wide stepped granite grand entrance stairs + 4 bold fluted terracotta columns!
        px_e = x1 + 2.4
        for st_i in range(5):
            st_z = st_i * 0.22
            st_w = 5.4 - st_i * 0.55
            batch.add_box("granite_steps", x1 + 1.8 + (5 - st_i) * 0.22, cy, st_z, st_w, d * 0.74, 0.22)
        col_ys = [cy - d * 0.30, cy - d * 0.10, cy + d * 0.10, cy + d * 0.30]
        for cy_c in col_ys:
            batch.add_box("granite_steps", px_e, cy_c, 1.05, 1.45, 1.45, 0.45)
            batch.add_box("hcmus_terracotta", px_e, cy_c, 1.50, 1.25, 1.25, h_base - 1.50)
            batch.add_box("trim_white", px_e, cy_c, h_base - 1.85, 1.40, 1.40, 0.20)
        # Bold Terracotta Entablature Beam + "TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN" Sign!
        batch.add_box("hcmus_terracotta", x1 + 1.2, cy, h_base - 1.75, 4.6, d * 0.78, 1.95)
        batch.add_box("trim_white", x1 + 1.2, cy, h_base + 0.18, 4.8, d * 0.80, 0.22)
        batch.add_sign_panel("sign_hcmus_tower_i", px_e + 1.18, cy, h_base - 0.78, d * 0.68, 1.35, math.pi * 0.5, sign_col, "Sign_HCMUS_TowerI_Portico")

        # Signature white decorative X-cross lattice balustrade (`con tiện chữ X`) on L2 portico balcony!
        for idx in range(3):
            y_lo, y_hi = col_ys[idx] + 0.65, col_ys[idx + 1] - 0.65
            ym = 0.5 * (y_lo + y_hi)
            span = y_hi - y_lo
            batch.add_box("trim_white", px_e - 0.12, ym, 4.15, 0.22, span, 0.22)
            batch.add_box("trim_white", px_e - 0.12, ym, 5.55, 0.22, span, 0.18)
            n_x = 5
            for kx in range(n_x):
                yk = y_lo + span * ((kx + 0.5) / n_x)
                batch.add_box("trim_white", px_e - 0.12, yk, 4.35, 0.16, 0.14, 1.22, yaw_rad=0.0, pitch_rad=0.0)
                batch.add_box("trim_white", px_e - 0.12, yk - 0.22, 4.85, 0.14, 0.95, 0.12)
                batch.add_box("trim_white", px_e - 0.12, yk + 0.22, 4.55, 0.14, 0.95, 0.12)
            batch.add_box("glass_dark", x1 - 0.2, ym, 4.3, 0.35, span, 2.6)

        # Upper Tower (L3-L11): Solid white flanking wings + bowed 3-bay dark-teal glass + metallic louvers!
        pier_d = d * 0.22
        batch.add_box("hcmus_tower_white", cx, y0 + pier_d * 0.5, h_base, w, pier_d, h_upper)
        batch.add_box("hcmus_tower_white", cx, y1 - pier_d * 0.5, h_base, w, pier_d, h_upper)
        mid_d = d - 2.0 * pier_d + 0.6
        batch.add_box("hcmus_tower_white", cx, cy, h_base, w - 1.0, mid_d, h_upper)

        bay_d = mid_d / 3.0
        for side_x, sgn in ((x1, 1.0), (x0, -1.0)):
            for b_i, bow_out in enumerate((0.62, 1.38, 0.62)):
                by_c = (y0 + pier_d) + (b_i + 0.5) * bay_d
                batch.add_box("glass_sky", side_x + sgn * (bow_out * 0.5), by_c, h_base, bow_out + 0.35, bay_d - 0.42, h_upper - 0.4)
                for fl in range(9):
                    zf = h_base + fl * 3.6
                    batch.add_box("hcmus_tan_spandrel", side_x + sgn * (bow_out + 0.10), by_c, zf, 0.48, bay_d - 0.22, 1.02)
                    batch.add_box("hcmus_louver_grey", side_x + sgn * (bow_out + 0.42), by_c, zf + 2.45, 0.62, bay_d - 0.28, 0.14)
                    batch.add_box("hcmus_louver_grey", side_x + sgn * (bow_out + 0.38), by_c, zf + 2.95, 0.56, bay_d - 0.28, 0.14)
                    batch.add_box("hcmus_louver_grey", side_x + sgn * (bow_out + 0.34), by_c, zf + 3.35, 0.50, bay_d - 0.28, 0.12)
        for fl in range(9):
            zf = h_base + fl * 3.6
            batch.add_box("hcmus_tan_spandrel", cx, cy, zf, w + 0.28, d + 0.28, 0.34)
            for bx in (cx - w * 0.26, cx, cx + w * 0.26):
                batch.add_box("glass_dark", bx, y0 - 0.06, zf + 1.0, 4.4, 0.22, 1.85)
                batch.add_box("glass_dark", bx, y1 + 0.06, zf + 1.0, 4.4, 0.22, 1.85)

        # Stepped dark crown cap + twin rooftop telecom masts
        batch.add_box("hcmus_tower_white", cx, cy, h_tot, w + 0.45, d + 0.45, 0.95)
        batch.add_box("roof_dark", cx, cy, h_tot + 0.85, w * 0.74, mid_d * 0.92, 2.3)
        batch.add_box("roof_dark", cx, cy, h_tot + 3.0, w * 0.56, mid_d * 0.70, 1.2)
        for dy_m in (-5.5, 5.5):
            batch.add_cylinder("hcmus_louver_grey", cx, cy + dy_m, h_tot + 3.5, 0.12, 0.06, 5.2, segs=8)

    # 2. Classic Iconic Day A (way 1042586776 — 3F French-Colonial Butter-Yellow Heritage Wing!)
    if 1042586776 in ways:
        handled_ways.add(1042586776)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1042586776]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        h = 11.7
        batch.add_box("hcmus_butter_yellow", cx, cy, 0.0, w, d, h)
        for zf in (3.9, 7.8, 11.5):
            batch.add_box("trim_white", cx, cy, zf, w + 0.50, d + 0.50, 0.32)
        # Signature 1F red clay-tile pent-roof veranda on South courtyard side supported by classical white columns!
        batch.add_box("clay_tile_red", cx, y0 - 1.35, 3.45, w + 0.6, 2.8, 0.42)
        n_cols = 12
        for i in range(n_cols + 1):
            px = x0 + 1.0 + (w - 2.0) * (i / n_cols)
            batch.add_box("trim_white", px, y0 - 2.35, 0.0, 0.46, 0.46, 3.50)
            batch.add_box("trim_white", px, y0 - 2.35, 0.0, 0.60, 0.60, 0.35)
            batch.add_box("trim_white", px, y0 - 2.35, 3.25, 0.58, 0.58, 0.22)
        # 2F & 3F balustraded balconies + white vertical pilasters + dark-green wooden French shutters!
        for i in range(11):
            wx = x0 + 2.2 + (w - 4.4) * (i / 10.0)
            for fl in range(3):
                zf = fl * 3.9 + 0.95
                batch.add_box("lhp_shutter_green", wx, y0 - 0.10, zf, 1.75, 0.26, 2.25)
                batch.add_box("trim_white", wx, y0 - 0.12, zf + 2.28, 2.05, 0.32, 0.18)
                batch.add_box("lhp_shutter_green", wx, y1 + 0.10, zf, 1.75, 0.26, 2.25)
                if fl >= 1:
                    batch.add_box("trim_white", wx, y0 - 0.45, fl * 3.9 + 0.12, 3.2, 0.18, 0.88)
            batch.add_box("trim_white", wx - 1.85, y0 - 0.14, 3.9, 0.42, 0.32, 7.6)
        batch.add_box("wood_brown", cx, cy, h + 0.05, w + 1.4, d + 1.4, 0.24)
        batch.add_hipped_roof("clay_tile_red", cx, cy, h + 0.18, w, d, 3.4, overhang=0.85)
        # Festive potted plants along Day A ground veranda
        for px in (cx - 14.0, cx - 7.0, cx, cx + 7.0, cx + 14.0):
            batch.add_potted_bonsai(px, y0 - 3.2, 0.0, scale=0.95)

    # 3. Open-Corridor Wings (Blocks B, C, E, F, Lecture Hall 1, Canteen)
    def build_hcmus_corridor_wing(wid: int, floors: int, pitched_roof: bool = False) -> None:
        if wid not in ways or wid in handled_ways:
            return
        handled_ways.add(wid)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[wid]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        fh = 3.6
        h = floors * fh
        batch.add_prism_poly("hcmus_butter_yellow", pts, 0.0, fh)
        if floors > 1:
            batch.add_prism_poly("hcmus_wing_beige", pts, fh, h)
        for fl in range(1, floors + 1):
            zf = fl * fh
            batch.add_box("trim_white", cx, cy, zf - 0.22, w + 0.38, d + 0.38, 0.30)
            if fl < floors:
                if w >= d:
                    batch.add_box("glass_dark", cx, y0 - 0.06, zf + 1.05, w - 1.8, 0.24, 1.85)
                    batch.add_box("glass_dark", cx, y1 + 0.06, zf + 1.05, w - 1.8, 0.24, 1.85)
                    batch.add_box("trim_white", cx, y0 - 0.22, zf + 0.08, w - 1.2, 0.16, 0.96)
                    batch.add_box("trim_white", cx, y1 + 0.22, zf + 0.08, w - 1.2, 0.16, 0.96)
                    n_c = max(4, int(w / 5.0))
                    for k in range(n_c + 1):
                        px = x0 + 0.8 + (w - 1.6) * (k / n_c)
                        batch.add_box("hcmus_wing_beige", px, y0 - 0.18, zf, 0.46, 0.46, fh)
                        batch.add_box("hcmus_wing_beige", px, y1 + 0.18, zf, 0.46, 0.46, fh)
                else:
                    batch.add_box("glass_dark", x0 - 0.06, cy, zf + 1.05, 0.24, d - 1.8, 1.85)
                    batch.add_box("glass_dark", x1 + 0.06, cy, zf + 1.05, 0.24, d - 1.8, 1.85)
                    n_c = max(4, int(d / 5.5))
                    for k in range(n_c + 1):
                        py = y0 + 0.8 + (d - 1.6) * (k / n_c)
                        batch.add_box("hcmus_wing_beige", x1 + 0.18, py, zf, 0.46, 0.46, fh)
        if pitched_roof:
            batch.add_hipped_roof("clay_tile_red", cx, cy, h, w, d, 2.7, overhang=0.65)
        else:
            batch.add_prism_poly("roof_concrete", pts, h, h + 0.45)

    build_hcmus_corridor_wing(1193181472, 4, pitched_roof=False)  # Block B
    build_hcmus_corridor_wing(1085632345, 4, pitched_roof=False)  # Block C
    build_hcmus_corridor_wing(1193181471, 4, pitched_roof=False)  # Block E
    build_hcmus_corridor_wing(1042586777, 4, pitched_roof=False)  # Block F (111.6m spine!)
    build_hcmus_corridor_wing(1042586775, 2, pitched_roof=True)   # Lecture hall 1 (2F cream colonnade)
    build_hcmus_corridor_wing(1193181474, 2, pitched_roof=False)  # Canteen

    # Iconic HCMUS Courtyard Flagpole + Vietnamese Flag + Giant Ancient Courtyard Tree in Octagonal Planter!
    batch.add_flagpole(100.0, 190.5, 0.0, height=11.8, flag_dir_rad=-0.2)
    batch.add_cylinder("hcmus_terracotta", 112.0, 190.0, 0.0, 2.5, 2.6, 0.55, segs=8)
    batch.add_cylinder("grass_lawn", 112.0, 190.0, 0.52, 2.25, 2.25, 0.08, segs=8)
    batch.add_tree(112.0, 190.0, 0.50, scale=1.35, kind="shade_b")
    for tx, ty, sc, tk in [
        (88.0, 189.0, 1.15, "shade_a"), (131.0, 195.0, 1.10, "shade_c"),
        (169.5, 165.0, 1.05, "shade_a"), (169.5, 205.0, 1.10, "shade_b"),
        (96.0, 165.0, 1.05, "shade_c"), (106.0, 236.0, 1.20, "shade_a"),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, kind=tk)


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
    handled_ways.update({1184231452, 1184231453})

    # Sidewalk & Red-White Curb along West side of Nguyen Van Cu (Y = 254..406)
    batch.add_box("sidewalk_paver", 181.2, 330.0, -0.10, 5.2, 154.0, 0.16)
    y_c = 254.0
    ci = 0
    while y_c < 405.0:
        batch.add_box("curb_red" if ci % 2 == 0 else "trim_white", 183.7, y_c + 0.75, -0.04, 0.28, 1.46, 0.16)
        y_c += 1.5
        ci += 1

    cy_mid = 323.5

    # 1. Front 1-Story East Cross-Wing (facing Nguyen Van Cu) — 6 smooth semicircular arches each side!
    x_front = 160.5
    w_front = 11.8
    h_1f = 5.2
    batch.add_box("lhp_plinth_charcoal", x_front, cy_mid, 0.0, w_front + 0.35, 56.0, 0.85)
    batch.add_box("lhp_ivory", x_front - 0.8, cy_mid, 0.8, w_front - 1.4, 54.0, h_1f - 0.8)
    # Terracotta veranda floor strips visible inside the open colonnades
    batch.add_box("veranda_tile", x_front + w_front * 0.32, cy_mid, 0.82, 3.2, 54.0, 0.08)
    batch.add_arch_colonnade_row(
        "lhp_ivory", "trim_white", "lhp_shutter_green",
        x_front + w_front * 0.5, cy_mid + 6.5,
        x_front + w_front * 0.5, cy_mid + 27.5,
        0.0, h_1f, 6, depth=0.76, outward_sign=-1.0,
    )
    batch.add_arch_colonnade_row(
        "lhp_ivory", "trim_white", "lhp_shutter_green",
        x_front + w_front * 0.5, cy_mid - 27.5,
        x_front + w_front * 0.5, cy_mid - 6.5,
        0.0, h_1f, 6, depth=0.76, outward_sign=-1.0,
    )
    batch.add_arch_colonnade_row(
        "lhp_ivory", "trim_white", "lhp_shutter_green",
        x_front - w_front * 0.5, cy_mid - 26.5,
        x_front - w_front * 0.5, cy_mid + 26.5,
        0.0, h_1f, 12, depth=0.68, outward_sign=1.0,
    )
    batch.add_box("wood_brown", x_front, cy_mid, h_1f, w_front + 2.0, 58.0, 0.26)
    batch.add_hipped_roof("clay_tile_bright", x_front, cy_mid, h_1f + 0.18, w_front, 56.5, 4.0, overhang=1.25)

    # 2. Iconic Central Pavilion & 2-Tier Square Indochine Clock Tower (Ernest Hebrard 1928!)
    px_c = x_front + 2.2
    batch.add_box("lhp_plinth_charcoal", px_c, cy_mid, 0.0, 13.8, 13.8, 0.90)
    batch.add_box("lhp_ivory", px_c, cy_mid, 0.85, 13.2, 13.2, 6.55)
    batch.add_box("trim_white", px_c, cy_mid, 7.28, 14.0, 14.0, 0.44)
    # Paired fluted pilasters framing grand arched portal
    for sy in (-5.4, -4.0, 4.0, 5.4):
        batch.add_box("trim_white", px_c + 6.65, cy_mid + sy, 0.85, 0.60, 0.68, 6.45)
        batch.add_box("trim_white", px_c + 6.72, cy_mid + sy, 6.95, 0.72, 0.84, 0.30)
    batch.add_box("lhp_shutter_green", px_c + 5.9, cy_mid, 0.85, 1.2, 6.8, 4.95)
    batch.add_box("granite_steps", px_c + 7.4, cy_mid, 0.0, 2.2, 7.4, 0.85)
    batch.add_sign_panel("sign_lhp_gate", px_c + 6.92, cy_mid, 5.15, 6.6, 1.55, math.pi * 0.5, sign_col, "Sign_LHP_Portico")
    # 4 iconic recessed Art Deco vertical frieze vents above portico arch
    for vy in (-1.95, -0.65, 0.65, 1.95):
        batch.add_box("lhp_plinth_charcoal", px_c + 6.72, cy_mid + vy, 6.18, 0.28, 0.38, 0.88)
    # Lower flared terracotta Indochine roof skirt
    batch.add_pyramid("clay_tile_bright", px_c, cy_mid, 7.65, 15.2, 15.2, 2.3, top_scale=0.66)

    # 2nd-Tier Square Clock Tower + Round Antique Clock Dial + Asian-Lattice Medallions + 2-Tier Flared Roof!
    tw_lhp = 8.4
    z_clk = 9.75
    batch.add_box("lhp_ivory", px_c, cy_mid, z_clk, tw_lhp, tw_lhp, 6.8)
    for cx_s in (-3.95, 3.95):
        for cy_s in (-3.95, 3.95):
            batch.add_box("trim_white", px_c + cx_s, cy_mid + cy_s, z_clk, 0.98, 0.98, 6.8)
    batch.add_box("trim_white", px_c, cy_mid, z_clk + 6.65, tw_lhp + 0.85, tw_lhp + 0.85, 0.45)
    # Smooth 18-segment round white antique clock dials with clean thin dark bezel & delicate hands
    for fx_c, sgn_x in ((px_c + tw_lhp * 0.51, 1.0), (px_c - tw_lhp * 0.51, -1.0)):
        batch.add_cylinder("iron_dark", fx_c, cy_mid, z_clk + 1.85, 1.62, 1.62, 0.18, segs=20, rot_euler=(0.0, math.pi * 0.5, 0.0))
        batch.add_cylinder("trim_white", fx_c + sgn_x * 0.09, cy_mid, z_clk + 1.98, 1.44, 1.44, 0.18, segs=20, rot_euler=(0.0, math.pi * 0.5, 0.0))
        batch.add_box("iron_dark", fx_c + sgn_x * 0.20, cy_mid, z_clk + 3.40, 0.08, 0.11, 0.95)
        batch.add_box("iron_dark", fx_c + sgn_x * 0.20, cy_mid + 0.36, z_clk + 3.42, 0.08, 0.76, 0.11)
    # Circular Asian-lattice medallions on North/South faces
    for fy_c in (cy_mid - tw_lhp * 0.52, cy_mid + tw_lhp * 0.52):
        batch.add_cylinder("trim_white", px_c, fy_c, z_clk + 2.25, 1.32, 1.32, 0.24, segs=16, rot_euler=(math.pi * 0.5, 0.0, 0.0))
        batch.add_cylinder("lhp_shutter_green", px_c, fy_c, z_clk + 2.55, 1.02, 1.02, 0.28, segs=16, rot_euler=(math.pi * 0.5, 0.0, 0.0))
    # Carved dark wood eaves + 2-tier flared Indochine pyramidal red clay-tile roof + lotus finial!
    batch.add_box("wood_brown", px_c, cy_mid, z_clk + 7.05, tw_lhp + 2.6, tw_lhp + 2.6, 0.30)
    batch.add_pyramid("clay_tile_bright", px_c, cy_mid, z_clk + 7.25, tw_lhp + 3.4, tw_lhp + 3.4, 2.9, top_scale=0.56)
    batch.add_pyramid("clay_tile_bright", px_c, cy_mid, z_clk + 10.10, (tw_lhp + 3.4) * 0.58, (tw_lhp + 3.4) * 0.58, 3.8, top_scale=0.05)
    batch.add_cylinder("gold_accent", px_c, cy_mid, z_clk + 13.85, 0.18, 0.04, 2.0, segs=8)

    # 3. Two 2-Story Flanking End-Pavilions (NE & SE — matched to Vinh Pham Sep 2023 real photo!)
    h_2f = 9.5
    for y_pav in (356.5, 290.5):
        batch.add_box("lhp_plinth_charcoal", 162.5, y_pav, 0.0, 17.8, 17.8, 0.92)
        batch.add_box("lhp_ivory", 162.5, y_pav, 0.85, 17.2, 17.2, h_2f - 0.85)
        batch.add_box("trim_white", 162.5, y_pav, 4.75, 17.8, 17.8, 0.34)
        batch.add_box("trim_white", 162.5, y_pav, h_2f - 0.22, 18.2, 18.2, 0.40)
        # Ground-floor 3-arch colonnade porch projecting East facing Nguyen Van Cu
        batch.add_arch_colonnade_row(
            "lhp_ivory", "trim_white", "lhp_shutter_green",
            173.4, y_pav - 6.0, 173.4, y_pav + 6.0,
            0.0, 4.75, 3, depth=0.72, outward_sign=-1.0,
        )
        batch.add_box("lhp_ivory", 172.2, y_pav, 4.55, 2.8, 12.2, 0.32)
        batch.add_box("trim_white", 173.3, y_pav, 4.85, 0.35, 12.4, 0.98)  # Upper terrace balustrade
        # Paired pale-blue-grey French louvered shutters on 2F with projecting red-tile window hoods!
        for sy in (-4.2, 0.0, 4.2):
            batch.add_box("lhp_shutter_bluegrey", 171.25, y_pav + sy, 5.6, 0.28, 1.95, 2.85)
            batch.add_box("trim_white", 171.32, y_pav + sy, 8.48, 0.36, 2.25, 0.22)
            batch.add_box("clay_tile_bright", 171.65, y_pav + sy, 8.58, 0.85, 2.45, 0.22)
        # Potted bonsai flanking ground-floor arch steps
        batch.add_potted_bonsai(174.4, y_pav - 2.2, 0.0, scale=0.95)
        batch.add_potted_bonsai(174.4, y_pav + 2.2, 0.0, scale=0.95)
        # Multi-tiered stepped Indochine terracotta roof!
        batch.add_box("wood_brown", 162.5, y_pav, h_2f + 0.08, 19.6, 19.6, 0.28)
        batch.add_pyramid("clay_tile_bright", 162.5, y_pav, h_2f + 0.26, 20.0, 20.0, 2.5, top_scale=0.66)
        batch.add_hipped_roof("clay_tile_bright", 162.5, y_pav, h_2f + 2.68, 12.6, 12.6, 3.3, overhang=0.90)

    # 4. Rear 2-Story Inner Courtyard Wings + Central Arched Spine Dividing Double Courtyards (verified on satellite!)
    def build_lhp_rear_wing(x0: float, x1: float, y0: float, y1: float, arcade_side: str) -> None:
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_box("lhp_plinth_charcoal", cx, cy, 0.0, w + 0.25, d + 0.25, 0.85)
        batch.add_box("lhp_ivory", cx, cy, 0.8, w - 0.5, d - 0.5, h_2f - 0.8)
        batch.add_box("trim_white", cx, cy, 4.75, w + 0.38, d + 0.38, 0.34)
        batch.add_box("trim_white", cx, cy, h_2f - 0.22, w + 0.52, d + 0.52, 0.38)
        if arcade_side in ("south", "both_ns"):
            n_b = max(12, int(w / 5.2))
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y0, x1 - 1.0, y0, 0.0, 4.75, n_b, depth=0.65, outward_sign=-1.0)
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y0, x1 - 1.0, y0, 4.75, 4.75, n_b, depth=0.65, outward_sign=-1.0)
        if arcade_side in ("north", "both_ns"):
            n_b = max(12, int(w / 5.2))
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y1, x1 - 1.0, y1, 0.0, 4.75, n_b, depth=0.65, outward_sign=1.0)
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x0 + 1.0, y1, x1 - 1.0, y1, 4.75, 4.75, n_b, depth=0.65, outward_sign=1.0)
        if arcade_side == "east":
            n_b = max(8, int(d / 5.2))
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x1, y0 + 1.0, x1, y1 - 1.0, 0.0, 4.75, n_b, depth=0.65, outward_sign=-1.0)
            batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", x1, y0 + 1.0, x1, y1 - 1.0, 4.75, 4.75, n_b, depth=0.65, outward_sign=-1.0)
        batch.add_box("wood_brown", cx, cy, h_2f + 0.06, w + 1.6, d + 1.6, 0.26)
        batch.add_hipped_roof("clay_tile_bright", cx, cy, h_2f + 0.22, w, d, 4.3, overhang=1.10)

    build_lhp_rear_wing(57.5, 155.5, 349.0, 365.5, "south")    # North wing
    build_lhp_rear_wing(57.5, 155.5, 281.2, 301.5, "north")    # South wing
    build_lhp_rear_wing(57.0, 72.5, 298.5, 352.0, "east")      # West wing
    # Central East-West covered arched bridge corridor dividing the iconic North & South green courtyards!
    batch.add_box("lhp_ivory", 113.0, cy_mid, 0.0, 82.0, 6.2, 4.8)
    batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", 74.0, cy_mid - 3.1, 152.0, cy_mid - 3.1, 0.0, 4.8, 12, depth=0.58, outward_sign=-1.0)
    batch.add_arch_colonnade_row("lhp_ivory", "trim_white", "lhp_shutter_green", 74.0, cy_mid + 3.1, 152.0, cy_mid + 3.1, 0.0, 4.8, 12, depth=0.58, outward_sign=1.0)
    batch.add_hipped_roof("clay_tile_bright", 113.0, cy_mid, 4.8, 82.0, 6.4, 2.4, overhang=0.75)

    # 5. Art Deco Stepped Ochre-Yellow & White Main Gate on Nguyen Van Cu + Formal Forecourt
    gx_lhp = 179.0
    for y_a, y_b in [(252.0, cy_mid - 7.8), (cy_mid + 7.8, 405.0)]:
        seg_l = y_b - y_a
        batch.add_box("hcmus_terracotta", gx_lhp, (y_a + y_b) * 0.5, 0.0, 0.44, seg_l, 0.98)
        batch.add_box("iron_dark", gx_lhp, (y_a + y_b) * 0.5, 0.98, 0.12, seg_l, 1.48)
    # Stepped Art Deco ochre piers with recessed white fluted strips + white wrought-iron gate leaves!
    for sy in (-7.2, 7.2):
        batch.add_box("lhp_mustard", gx_lhp, cy_mid + sy, 0.0, 1.55, 1.85, 5.6)
        batch.add_box("trim_white", gx_lhp + 0.16, cy_mid + sy, 1.1, 1.45, 1.15, 3.4)
        batch.add_box("lhp_mustard", gx_lhp + 0.24, cy_mid + sy, 1.4, 1.38, 0.45, 2.8)
        batch.add_box("trim_white", gx_lhp, cy_mid + sy, 5.6, 1.85, 2.15, 0.34)
        batch.add_box("lhp_mustard", gx_lhp, cy_mid + sy, 5.94, 1.45, 1.75, 0.45)
    batch.add_box("lhp_mustard", gx_lhp, cy_mid, 4.55, 0.90, 16.4, 1.52)
    batch.add_sign_panel("sign_lhp_gate", gx_lhp + 0.54, cy_mid, 5.30, 14.8, 1.40, math.pi * 0.5, sign_col, "Sign_LHP_MainGate")
    # Ornamental white open wrought-iron gate leaves
    batch.add_box("trim_white", gx_lhp - 0.18, cy_mid - 4.8, 0.15, 0.14, 3.2, 2.65)
    batch.add_box("trim_white", gx_lhp - 0.18, cy_mid + 4.8, 0.15, 0.14, 3.2, 2.65)

    # Formal Forecourt: symmetrical boxwood lawns, red-clay borders, bust monument, stone benches, flagpole!
    for sy in (-14.5, 14.5):
        batch.add_box("veranda_tile", 172.5, cy_mid + sy, -0.01, 8.2, 13.0, 0.10)
        batch.add_box("grass_lawn", 172.5, cy_mid + sy, 0.08, 7.2, 12.0, 0.32)
        batch.add_box("trim_white", 168.0, cy_mid + sy, 0.0, 0.55, 2.2, 0.48)
    batch.add_cylinder("trim_white", 172.8, cy_mid + 14.5, 0.35, 1.85, 1.55, 0.65, segs=14)
    batch.add_cylinder("lhp_plinth_charcoal", 172.8, cy_mid + 14.5, 1.00, 0.58, 0.46, 1.85, segs=12)
    batch.add_cylinder("gold_accent", 172.8, cy_mid + 14.5, 2.85, 0.38, 0.28, 0.65, segs=12)
    batch.add_flagpole(172.8, cy_mid - 14.5, 0.35, height=11.0, flag_dir_rad=0.25)

    # 6. Supporting LHP Campus Buildings (Khu D 6F, Khu C 3F, Khu B 2F, Annexes)
    for wid, fls, wall_m, pitched in [
        (1184231454, 6, "lhp_mustard", False),  # Khu D (6F warm mustard-yellow)
        (1184231455, 3, "lhp_ivory", True),     # Khu C (3F heritage ivory + red roof)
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
                batch.add_box("trim_white", cx, cy, fl * 3.55 - 0.22, w + 0.38, d + 0.38, 0.28)
                if fl < fls:
                    batch.add_box("lhp_shutter_green", cx, y0 - 0.06, fl * 3.55 + 0.9, w - 2.4, 0.24, 1.85)
                    batch.add_box("lhp_shutter_green", cx, y1 + 0.06, fl * 3.55 + 0.9, w - 2.4, 0.24, 1.85)
            if pitched:
                batch.add_hipped_roof("clay_tile_bright", cx, cy, h, w, d, 2.9, overhang=0.75)
            else:
                batch.add_prism_poly("roof_concrete", pts, h, h + 0.45)

    # Twin lush green Inner Courtyards (North & South of central spine) + real CC0 trees!
    batch.add_box("grass_lawn", 113.0, 338.0, -0.01, 66.0, 15.0, 0.08)
    batch.add_box("grass_lawn", 113.0, 309.0, -0.01, 66.0, 15.0, 0.08)
    for tx, ty, sc, tk in [
        (88.0, 338.0, 1.30, "shade_a"), (114.0, 338.0, 1.25, "shade_b"), (138.0, 338.0, 1.20, "shade_c"),
        (88.0, 309.0, 1.25, "shade_b"), (114.0, 309.0, 1.30, "shade_a"), (138.0, 309.0, 1.20, "shade_c"),
        (171.5, 303.0, 1.15, "shade_a"), (171.5, 344.0, 1.15, "shade_b"),
        (36.0, 354.0, 1.30, "shade_c"), (120.0, 386.0, 1.25, "shade_a"),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, kind=tk)


# ---------------------------------------------------------------------------
# Secondary District 5 Landmarks, 4 Verified Detail Zones & NVC Overpass
# ---------------------------------------------------------------------------
def _add_facade_grid_wing(
    batch: CityBatcher,
    cx: float,
    cy: float,
    z0: float,
    w: float,
    d: float,
    n_floors: int,
    fl_h: float = 3.25,
    wall_mat: str = "urban_cream",
    spandrel_mat: str = "everrich_dark_spandrel",
    glass_mat: str = "glass_sky",
    top_glass_mat: str | None = None,
) -> None:
    """Build a crisp high-rise wing with horizontal spandrels, recessed glazing, white floor slabs & vertical pilasters on all 4 sides."""
    h_tot = n_floors * fl_h
    batch.add_box(wall_mat, cx, cy, z0, w, d, h_tot)
    for fi in range(n_floors):
        zf = z0 + fi * fl_h
        g_mat = top_glass_mat if (top_glass_mat and fi >= n_floors - 2) else glass_mat
        # Horizontal window ribbons + dark spandrel bands wrapping all 4 faces
        batch.add_box(spandrel_mat, cx, cy, zf + 0.12, w + 0.24, d + 0.24, 0.78)
        batch.add_box(g_mat, cx, cy, zf + 0.90, w + 0.18, d + 0.18, fl_h - 1.28)
        batch.add_box("trim_white", cx, cy, zf + fl_h - 0.34, w + 0.36, d + 0.36, 0.32)
    # Vertical cream pilasters along X & Y faces so corners/balconies read clearly!
    nx = max(2, int(w / 6.8))
    for i in range(nx + 1):
        px = (cx - w * 0.5) + w * (i / nx)
        batch.add_box(wall_mat, px, cy - d * 0.5 - 0.14, z0, 0.72, 0.42, h_tot)
        batch.add_box(wall_mat, px, cy + d * 0.5 + 0.14, z0, 0.72, 0.42, h_tot)
    ny = max(2, int(d / 6.8))
    for j in range(ny + 1):
        py = (cy - d * 0.5) + d * (j / ny)
        batch.add_box(wall_mat, cx - w * 0.5 - 0.14, py, z0, 0.42, 0.72, h_tot)
        batch.add_box(wall_mat, cx + w * 0.5 + 0.14, py, z0, 0.42, 0.72, h_tot)
    # Rooftop parapet rim
    batch.add_box("trim_white", cx, cy - d * 0.5 + 0.25, z0 + h_tot, w + 0.4, 0.50, 1.35)
    batch.add_box("trim_white", cx, cy + d * 0.5 - 0.25, z0 + h_tot, w + 0.4, 0.50, 1.35)
    batch.add_box("trim_white", cx - w * 0.5 + 0.25, cy, z0 + h_tot, 0.50, d + 0.4, 1.35)
    batch.add_box("trim_white", cx + w * 0.5 - 0.25, cy, z0 + h_tot, 0.50, d + 0.4, 1.35)
    batch.add_box("roof_dark", cx, cy, z0 + h_tot, w - 0.8, d - 0.8, 0.40)


def _add_mini_soccer_pitch(
    batch: CityBatcher,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float = 0.01,
) -> None:
    """Build an authentic striped artificial-turf soccer pitch with white touchlines, center circle, penalty boxes & white goalposts."""
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    pw, pd = x1 - x0, y1 - y0
    # Alternating mowed green turf stripes along Y
    n_stripes = 8
    sh = pd / n_stripes
    for k in range(n_stripes):
        ym = y0 + (k + 0.5) * sh
        batch.add_box("lamson_turf_dark" if k % 2 == 0 else "lamson_turf_light", cx, ym, z0, pw, sh, 0.05)
    zl = z0 + 0.052
    # Crisp white boundary lines + halfway line + penalty boxes + center square/circle
    batch.add_box("road_line_white", cx, y0 + 0.9, zl, pw - 1.6, 0.20, 0.02)
    batch.add_box("road_line_white", cx, y1 - 0.9, zl, pw - 1.6, 0.20, 0.02)
    batch.add_box("road_line_white", x0 + 0.9, cy, zl, 0.20, pd - 1.6, 0.02)
    batch.add_box("road_line_white", x1 - 0.9, cy, zl, 0.20, pd - 1.6, 0.02)
    batch.add_box("road_line_white", cx, cy, zl, pw - 1.6, 0.18, 0.02)
    # Center circle polygon (12 segments)
    cr = min(pw, pd) * 0.16
    for s in range(12):
        a0 = 2.0 * math.pi * s / 12.0
        a1 = 2.0 * math.pi * (s + 1) / 12.0
        ax0, ay0 = cx + cr * math.cos(a0), cy + cr * math.sin(a0)
        ax1, ay1 = cx + cr * math.cos(a1), cy + cr * math.sin(a1)
        seg_l = math.hypot(ax1 - ax0, ay1 - ay0) + 0.08
        yaw = math.atan2(ay1 - ay0, ax1 - ax0)
        batch.add_box("road_line_white", 0.5 * (ax0 + ax1), 0.5 * (ay0 + ay1), zl, seg_l, 0.16, 0.02, yaw_rad=yaw)
    # Penalty boxes & white goalposts at South & North ends
    pen_w, pen_d = pw * 0.52, pd * 0.14
    for gy, sgn in ((y0 + 0.9, 1.0), (y1 - 0.9, -1.0)):
        batch.add_box("road_line_white", cx, gy + sgn * pen_d, zl, pen_w, 0.16, 0.02)
        batch.add_box("road_line_white", cx - pen_w * 0.5, gy + sgn * pen_d * 0.5, zl, 0.16, pen_d, 0.02)
        batch.add_box("road_line_white", cx + pen_w * 0.5, gy + sgn * pen_d * 0.5, zl, 0.16, pen_d, 0.02)
        # Goalposts
        gw = 3.6
        batch.add_cylinder("trim_white", cx - gw * 0.5, gy, zl, 0.08, 0.08, 2.2, segs=6)
        batch.add_cylinder("trim_white", cx + gw * 0.5, gy, zl, 0.08, 0.08, 2.2, segs=6)
        batch.add_box("trim_white", cx, gy, zl + 2.15, gw + 0.16, 0.14, 0.14)
        batch.add_box("iron_dark", cx, gy - sgn * 0.45, zl + 0.05, gw, 0.90, 2.05)


def build_secondary_landmarks(
    batch: CityBatcher,
    ways: dict[int, dict[str, Any]],
    nodes: dict[int, tuple[float, float]],
    sign_col: bpy.types.Collection,
    handled_ways: set[int],
) -> None:
    # 0. Iconic Cau Vuot Bo Hanh Nguyen Van Cu (spanning true 3-carriageway boulevard X=180.2..212.2!)
    ov_y = 290.5
    ov_x0, ov_x1 = 180.2, 212.2
    ov_xc = (ov_x0 + ov_x1) * 0.5
    ov_span = ov_x1 - ov_x0
    batch.add_box("roof_concrete", ov_xc, ov_y, 5.4, ov_span, 3.6, 0.35)
    batch.add_box("skybridge_steel", ov_xc, ov_y - 1.75, 5.75, ov_span, 0.14, 1.35)
    batch.add_box("skybridge_steel", ov_xc, ov_y + 1.75, 5.75, ov_span, 0.14, 1.35)
    batch.add_box("glass_sky", ov_xc, ov_y - 1.72, 6.2, ov_span - 0.8, 0.06, 0.85)
    batch.add_box("glass_sky", ov_xc, ov_y + 1.72, 6.2, ov_span - 0.8, 0.06, 0.85)
    batch.add_box("roof_metal_blue", ov_xc, ov_y, 8.25, ov_span + 1.2, 4.4, 0.28)
    # Support columns on West sidewalk, West median (187.6), East median (204.4), East sidewalk
    for px in (ov_x0 + 0.6, 187.6, 204.4, ov_x1 - 0.6):
        for py in (ov_y - 1.6, ov_y + 1.6):
            batch.add_cylinder("roof_concrete", px, py, 0.0, 0.38, 0.34, 5.45, segs=10)
            batch.add_box("skybridge_steel", px, py, 5.45, 0.18, 0.18, 2.85)
    # Sidewalk stair access towers cleanly on outer West & East sidewalks
    for px in (ov_x0 + 0.6, ov_x1 - 0.6):
        batch.add_box("skybridge_steel", px, ov_y - 6.8, 0.0, 2.5, 9.6, 5.5)
        batch.add_box("roof_metal_blue", px, ov_y - 6.8, 6.2, 3.1, 10.2, 0.22)

    # -----------------------------------------------------------------------
    # ZONE 2: Ho Boi Lam Son + TT TDTT Quan 5 / San Bong Lam Son + THTH Sai Gon + PennSchool
    # -----------------------------------------------------------------------
    # 1A. Ho Boi Lam Son (242 Tran Binh Trong - 3 real pools: 50m Olympic + 25m Intermediate + Covered North Kids Pool!)
    if 140703177 in ways:
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[140703177]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        batch.add_flat_poly("sidewalk_paver", pts, -0.01)
        # Pool 1: 50m Olympic Competition Pool (East side, 8 lanes + starting blocks!)
        p50_cx, p50_cy, p50_w, p50_l = -25.8, 179.0, 20.5, 44.0
        batch.add_box("trim_white", p50_cx, p50_cy, 0.01, p50_w + 1.4, p50_l + 1.4, 0.10)
        batch.add_box("pool_water", p50_cx, p50_cy, 0.04, p50_w, p50_l, 0.11)
        for lane_i in range(-3, 4):
            batch.add_box("road_line_white", p50_cx + lane_i * 2.5, p50_cy, 0.155, 0.12, p50_l - 0.8, 0.04)
        for sb_i in range(-3, 5):
            sb_x = p50_cx + (sb_i - 0.5) * 2.5
            batch.add_box("trim_white", sb_x, p50_cy - p50_l * 0.5 - 0.35, 0.11, 0.52, 0.55, 0.52)
            batch.add_box("trim_white", sb_x, p50_cy + p50_l * 0.5 + 0.35, 0.11, 0.52, 0.55, 0.52)

        # Pool 2: 25m Intermediate Pool (West side, parallel!) + Yellow/Red Tiered Spectator Bleachers
        p25_cx, p25_cy, p25_w, p25_l = -48.5, 179.5, 13.5, 34.0
        batch.add_box("trim_white", p25_cx, p25_cy, 0.01, p25_w + 1.2, p25_l + 1.2, 0.10)
        batch.add_box("pool_water", p25_cx, p25_cy, 0.04, p25_w, p25_l, 0.11)
        for lane_i in (-1, 0, 1):
            batch.add_box("road_line_white", p25_cx + lane_i * 3.2, p25_cy, 0.155, 0.10, p25_l - 0.8, 0.04)
        # Yellow/Red Tiered Spectator Bleachers on deck between pools & west edge
        for tier in range(4):
            batch.add_box(
                "lamson_bleacher_yellow" if tier % 2 == 0 else "lamson_bleacher_red",
                -39.2 + tier * 0.45,
                179.0,
                0.10 + tier * 0.42,
                0.55,
                26.0,
                0.42,
            )

        # Pool 3: North Kids / Teaching Pool beneath large dark-blue steel-truss shade roof!
        batch.add_box("pool_water", -34.5, 206.5, 0.04, 34.0, 7.6, 0.10)
        batch.add_box("roof_metal_blue", -34.5, 206.5, 5.2, 40.0, 11.2, 0.32)
        for px in (-53.5, -41.0, -28.0, -15.5):
            for py in (201.5, 211.2):
                batch.add_cylinder("trim_white", px, py, 0.0, 0.18, 0.16, 5.2, segs=8)

        # Pool Clubhouse / Locker Wing along East edge + Iconic Concrete Mushroom Water Tower!
        batch.add_box("hcmus_tower_white", x1 - 3.6, 182.0, 0.0, 5.6, 36.0, 4.4)
        batch.add_box("glass_dark", x1 - 6.5, 182.0, 1.2, 0.20, 30.0, 2.2)
        batch.add_box("roof_metal_blue", x1 - 4.0, 182.0, 4.4, 7.4, 38.0, 0.45)
        batch.add_cylinder("roof_concrete", x1 - 3.5, y0 + 7.5, 0.0, 1.4, 1.1, 14.5, segs=12)
        batch.add_cylinder("roof_concrete", x1 - 3.5, y0 + 7.5, 14.5, 3.4, 3.8, 4.6, segs=14)
        batch.add_cylinder("roof_concrete", x1 - 3.5, y0 + 7.5, 19.1, 3.9, 1.2, 1.2, segs=14)

    # 1B. Lam Son Multi-Sport Complex (Soccer Pitches + Zone E Covered Pavilion + Volleyball + Barrel-Vault Sports Hall!)
    if 140703175 in ways:
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[140703175]["nodes"] if nid in nodes])
        batch.add_flat_poly("campus_yard", pts, -0.015)

        # 3 Adjacent Striped Artificial-Turf Mini-Soccer Pitches (exact OSM 1447254332, 1447254333 + west pitch!)
        for px0, px1, py0, py1 in [
            (-153.0, -130.5, 221.0, 265.5),
            (-127.7, -106.5, 221.4, 265.9),
            (-105.0, -86.2, 220.3, 265.5),
        ]:
            _add_mini_soccer_pitch(batch, px0, px1, py0, py1, z0=0.01)

        # Perimeter Black Mesh Fence Posts + 6 Tall Floodlight Poles around the Soccer Pitches!
        for fx in (-154.0, -129.0, -105.8, -85.5):
            for fy in (220.0, 243.0, 266.2):
                batch.add_cylinder("iron_dark", fx, fy, 0.0, 0.10, 0.08, 6.0, segs=6)
        for fl_x in (-154.2, -118.0, -85.2):
            for fl_y in (219.5, 267.0):
                batch.add_cylinder("iron_dark", fl_x, fl_y, 0.0, 0.18, 0.10, 15.8, segs=8)
                batch.add_box("trim_white", fl_x, fl_y, 15.6, 1.8, 0.45, 0.65)

        # Covered Multi-Sport Court Pavilion (Zone E, exact OSM 1447254335: X[-86.5,-50.5], Y[220.1,265.2])
        ze_x0, ze_x1, ze_y0, ze_y1 = -85.0, -51.5, 220.5, 265.0
        ze_cx, ze_cy, ze_w, ze_d = 0.5 * (ze_x0 + ze_x1), 0.5 * (ze_y0 + ze_y1), ze_x1 - ze_x0, ze_y1 - ze_y0
        # Painted red & blue outdoor courts underneath
        batch.add_box("lamson_court_blue", ze_cx, ze_cy, 0.01, ze_w - 2.0, ze_d - 2.0, 0.05)
        batch.add_box("lamson_court_red", ze_cx, ze_cy, 0.062, ze_w - 6.0, ze_d - 6.0, 0.03)
        batch.add_box("road_line_white", ze_cx, ze_cy, 0.094, ze_w - 6.0, 0.18, 0.02)
        # Tall Open-Sided Steel Truss Columns + Striped Terracotta-Tan & Beige Gable Roof!
        for px in (ze_x0 + 0.8, ze_x1 - 0.8):
            for py in (221.5, 232.5, 243.5, 254.5, 264.0):
                batch.add_box("iron_dark", px, py, 0.0, 0.36, 0.36, 9.2)
        # Pitched striped corrugated roof panels (terracotta-tan & cream alternating ribs)
        half_w = ze_w * 0.5 + 1.2
        slope_len = math.hypot(half_w, 3.4)
        slope_ang = math.atan2(3.4, half_w)
        n_strips = 7
        strip_d = (ze_d + 1.6) / n_strips
        for si in range(n_strips):
            sy = ze_y0 - 0.8 + (si + 0.5) * strip_d
            rmat = "lamson_tan_roof" if si % 2 == 0 else "hcmus_wing_beige"
            batch.add_box(rmat, ze_cx - half_w * 0.5, sy, 9.2 + 1.7, slope_len, strip_d - 0.06, 0.24, roll_rad=0.0, pitch_rad=-slope_ang)
            batch.add_box(rmat, ze_cx + half_w * 0.5, sy, 9.2 + 1.7, slope_len, strip_d - 0.06, 0.24, roll_rad=0.0, pitch_rad=slope_ang)

        # Outdoor Volleyball Court (exact OSM 1447254336: X[-51.4,-36.3], Y[225.1,260.3])
        batch.add_box("lamson_court_blue", -44.2, 242.5, 0.01, 12.0, 32.0, 0.05)
        batch.add_box("lamson_court_red", -44.2, 242.5, 0.062, 9.0, 18.0, 0.03)
        batch.add_box("road_line_white", -44.2, 242.5, 0.094, 9.2, 0.16, 0.02)

    # 1C. Nha thi dau Lam Son (exact OSM 1447254330 — Low-Arched Barrel-Vault Terracotta Roof + Maroon Fascia!)
    if 1447254330 in ways:
        handled_ways.add(1447254330)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1447254330]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        h_wall = 10.2
        batch.add_prism_poly("hcmus_tower_white", pts, 0.0, h_wall)
        # Clerestory dark window ribbon + maroon cornice fascia wrapping the hall
        batch.add_box("glass_dark", cx, cy, 6.8, w + 0.24, d * 0.86, 2.0)
        batch.add_box("lamson_maroon_trim", cx, cy, h_wall - 1.1, w + 0.55, d + 0.55, 1.15)
        # Multi-segment Curved Barrel-Vault Terracotta-Tan Roof!
        n_arc = 8
        rx = w * 0.54
        rz = 4.2
        for ai in range(n_arc):
            a0 = math.pi * (0.14 + 0.72 * (ai / n_arc))
            a1 = math.pi * (0.14 + 0.72 * ((ai + 1) / n_arc))
            am = 0.5 * (a0 + a1)
            px0, pz0 = -rx * math.cos(a0), rz * math.sin(a0)
            px1, pz1 = -rx * math.cos(a1), rz * math.sin(a1)
            seg_w = math.hypot(px1 - px0, pz1 - pz0) + 0.16
            ang = math.atan2(pz1 - pz0, px1 - px0)
            batch.add_box(
                "lamson_tan_roof",
                cx + 0.5 * (px0 + px1),
                cy,
                h_wall - 1.3 + 0.5 * (pz0 + pz1),
                seg_w,
                d + 1.4,
                0.28,
                pitch_rad=-ang,
            )

    # 1D. Truong Trung hoc Thuc hanh Sai Gon (220 Tran Binh Trong — way/140703185 + way/1293362922) + PennSchool!
    if 140703185 in ways:
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[140703185]["nodes"] if nid in nodes])
        batch.add_flat_poly("campus_yard", pts, -0.02)
        # South, West & East 3F Classroom/Admin Wings framing THTH Sai Gon's open central courtyard!
        for wx, wy, ww, wd, wh in [
            (-58.0, 91.5, 68.0, 14.0, 11.2),   # South wing along EverRich North wall
            (-100.0, 114.0, 16.0, 56.0, 11.2), # West wing along Tran Binh Trong
            (-24.0, 113.5, 13.0, 38.0, 11.2),  # East wing facing HCMUE West fence
        ]:
            batch.add_box("sgu_modern_cream", wx, wy, 0.0, ww, wd, wh)
            for fl in range(1, 4):
                batch.add_box("trim_white", wx, wy, fl * 3.55, ww + 0.3, wd + 0.3, 0.24)
                batch.add_box("glass_dark", wx, wy, fl * 3.55 - 2.3, ww * 0.88, wd + 0.18, 1.55)
                batch.add_box("glass_dark", wx, wy, fl * 3.55 - 2.3, ww + 0.18, wd * 0.88, 1.55)
            batch.add_hipped_roof("roof_concrete", wx, wy, wh, ww, wd, 2.2, overhang=0.5)
        batch.add_flagpole(-60.0, 116.0, 0.0, height=10.8, flag_dir_rad=0.1)

    if 1293362922 in ways:
        handled_ways.add(1293362922)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[1293362922]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_prism_poly("sgu_modern_cream", pts, 0.0, 14.2)
        for fl in range(1, 4):
            batch.add_box("trim_white", cx, cy, fl * 3.55, w + 0.35, d + 0.35, 0.26)
            batch.add_box("glass_dark", cx, y0 - 0.08, fl * 3.55 - 2.4, w - 2.2, 0.24, 1.65)
            batch.add_box("glass_dark", cx, y1 + 0.08, fl * 3.55 - 2.4, w - 2.2, 0.24, 1.65)
        batch.add_hipped_roof("clay_tile_red", cx, cy, 14.2, w, d, 2.9, overhang=0.7)

    # PennSchool / Cong ty In Sach Giao Khoa (SW corner of Zone 2: X[-152,-68], Y[156,198])
    for wx, wy, ww, wd, wh in [
        (-112.0, 186.0, 74.0, 18.0, 13.5),
        (-138.0, 166.0, 22.0, 24.0, 11.0),
        (-82.0, 166.0, 22.0, 22.0, 11.0),
    ]:
        batch.add_box("urban_cream", wx, wy, 0.0, ww, wd, wh)
        for fl in range(1, int(wh / 3.4)):
            batch.add_box("glass_dark", wx, wy, fl * 3.4 - 1.8, ww * 0.88, wd + 0.16, 1.45)
        batch.add_hipped_roof("roof_concrete", wx, wy, wh, ww, wd, 1.9, overhang=0.45)

    # Exact Real CC0 Tree Clusters across Zone 2 (Lam Son Pool/Stadium Borders + THTH Sai Gon Courtyard!)
    for tx, ty, sc, tk in [
        # Dividing row between Soccer Pitches / Zone E and PennSchool (Y=206..212)
        (-146.0, 209.0, 1.25, "shade_a"), (-126.0, 209.0, 1.20, "shade_b"),
        (-106.0, 209.0, 1.25, "shade_c"), (-86.0, 209.0, 1.15, "shade_a"),
        (-68.0, 208.0, 1.20, "shade_b"),
        # East fence tree line between Lam Son Complex & HCMUE Library G / San M (X=-7.2)
        (-6.8, 155.0, 1.15, "shade_a"), (-6.8, 172.0, 1.20, "shade_b"),
        (-6.8, 192.0, 1.15, "shade_c"), (-6.8, 214.0, 1.20, "shade_a"),
        (-6.8, 238.0, 1.25, "shade_b"), (-6.8, 260.0, 1.20, "shade_c"),
        # South border between Ho Boi Lam Son & THTH Sai Gon (Y=151..154)
        (-48.0, 152.5, 1.15, "shade_a"), (-28.0, 152.5, 1.20, "shade_c"),
        # THTH Sai Gon Courtyard Shade Trees
        (-74.0, 118.0, 1.20, "shade_b"), (-36.0, 118.0, 1.25, "shade_a"),
        (-66.0, 102.0, 1.10, "shade_c"), (-38.0, 102.0, 1.15, "shade_b"),
        # North perimeter of Lam Son Stadium (Y=274)
        (-144.0, 274.0, 1.25, "shade_a"), (-114.0, 274.0, 1.20, "shade_b"),
        (-80.0, 274.0, 1.25, "shade_c"), (-46.0, 274.0, 1.20, "shade_a"),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, kind=tk)

    # -----------------------------------------------------------------------
    # ZONE 1: The EverRich Infinity (290 An Duong Vuong — 25F U-Tower + 6F Podium + 7F Sky Pool!)
    # -----------------------------------------------------------------------
    if 585932577 in ways:
        handled_ways.add(585932577)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[585932577]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0

        # 6-Story Commercial & Office-Tel Podium (Z=0..18.0m) with glazed retail bays on ALL 4 sides!
        h_pod = 18.0
        batch.add_prism_poly("urban_cream", pts, 0.0, h_pod)
        # Double-height ground retail storefront (Shinhan Bank teal-blue curtain glass on East + dark retail bays West)
        batch.add_box("glass_dark", cx - w * 0.18, y0 - 0.14, 0.4, w * 0.52, 0.35, 5.4)
        batch.add_box("everrich_teal_glass", cx + w * 0.25, y0 - 0.18, 0.4, w * 0.34, 0.42, 7.2)
        batch.add_sign_panel("sign_everrich", cx - w * 0.12, y0 - 0.45, 6.4, 18.0, 2.2, math.pi, sign_col, "Sign_EverRich_290ADV")
        # Podium floors 2..6 horizontal glazing & spandrel ledges
        for p_fl in range(2, 6):
            zf = p_fl * 3.0
            batch.add_box("everrich_dark_spandrel", cx, cy, zf, w - 1.2, d + 0.22, 0.72)
            batch.add_box("glass_sky", cx, cy, zf + 0.72, w - 1.0, d + 0.18, 1.85)
            batch.add_box("trim_white", cx, cy, zf + 2.65, w + 0.35, d + 0.35, 0.30)
        # Lower 3F Terracotta-Roofed West Annex on podium flank
        batch.add_box("urban_cream", x0 - 4.0, y0 + 11.0, 0.0, 12.0, 22.0, 10.5)
        batch.add_hipped_roof("clay_tile_red", x0 - 4.0, y0 + 11.0, 10.5, 12.0, 22.0, 2.8, overhang=0.5)

        # 7th-Floor Sky Garden & Rectangular Blue-Mosaic Infinity Pool inside the U-Courtyard (Z=18.0m)!
        pool_cx, pool_cy = cx, y0 + 11.5
        batch.add_box("wood_brown", pool_cx, pool_cy + 1.0, h_pod, w * 0.46, 17.0, 0.20)
        batch.add_box("trim_white", pool_cx, pool_cy, h_pod + 0.18, 24.0, 9.2, 0.16)
        batch.add_box("pool_water", pool_cx, pool_cy, h_pod + 0.24, 22.5, 7.8, 0.14)
        batch.add_box("grass_lawn", pool_cx, pool_cy + 7.2, h_pod + 0.18, 26.0, 4.5, 0.22)
        for px_palm in (pool_cx - 13.5, pool_cx - 6.0, pool_cx + 6.0, pool_cx + 13.5):
            batch.add_tree(px_palm, pool_cy + 7.0, h_pod + 0.30, scale=0.68, kind="palm")

        # 19-Story U-Shaped Residential Tower (Z=18.0..80.0m) — Full Fenestration on ALL 3 WINGS!
        # North Spine + West Wing + East Wing (with signature teal-green penthouse glass band on top 2 floors!)
        _add_facade_grid_wing(
            batch, cx, cy + d * 0.22, h_pod, w * 0.90, d * 0.38,
            n_floors=19, fl_h=3.25, top_glass_mat="everrich_teal_glass",
        )
        _add_facade_grid_wing(
            batch, x0 + w * 0.16, cy - d * 0.16, h_pod, w * 0.26, d * 0.46,
            n_floors=18, fl_h=3.25, top_glass_mat="everrich_teal_glass",
        )
        _add_facade_grid_wing(
            batch, x1 - w * 0.16, cy - d * 0.16, h_pod, w * 0.26, d * 0.46,
            n_floors=18, fl_h=3.25, top_glass_mat="everrich_teal_glass",
        )
        # Central Raised Stepped Pediment Crown + Red/White Phat Dat Logo on North Spine!
        z_top = h_pod + 19 * 3.25
        batch.add_box("trim_white", cx, cy + d * 0.22, z_top + 0.4, 24.0, d * 0.34, 3.6)
        batch.add_box("urban_cream", cx, cy + d * 0.03, z_top + 0.4, 18.0, 1.4, 4.4)
        batch.add_cylinder("everrich_red_logo", cx, cy + d * 0.02 - 0.85, z_top + 2.8, 1.9, 1.9, 0.35, segs=18, rot_euler=(math.pi * 0.5, 0.0, 0.0))
        batch.add_cylinder("trim_white", cx, cy + d * 0.02 - 0.95, z_top + 2.8, 1.15, 1.15, 0.35, segs=14, rot_euler=(math.pi * 0.5, 0.0, 0.0))

        # Exact Real CC0 Trees surrounding EverRich Infinity (290 ADV Frontage + East Driveway to HCMUE!)
        for tx in (-136.0, -120.0, -104.0, -88.0, -72.0, -56.0, -40.0):
            batch.add_tree(tx, -3.5, 0.0, scale=1.18, variant=int(abs(tx)))
        for ty in (16.0, 32.0, 48.0, 64.0):
            batch.add_tree(-32.5, ty, 0.0, scale=1.10, variant=int(ty))

    # -----------------------------------------------------------------------
    # ZONE 3: East of SGU (Hem 271 ADV -> Rita Vo -> Golden Gallery -> Saigon Petro SW Corner -> Vien QHTL!)
    # -----------------------------------------------------------------------
    # Mark redundant small OSM boxes handled so our detailed real buildings sit cleanly!
    for w_z3 in (585932575, 1043358641, 1043358644):
        handled_ways.add(w_z3)
    # Paved ground apron across Zone 3 block (X=76..178, Y=-125..-28)
    batch.add_box("campus_yard", 127.0, -76.5, -0.05, 102.0, 97.0, 0.06)
    # Hem 271 An Duong Vuong N-S Alley (X=104.5)
    batch.add_box("asphalt_road", 104.5, -76.5, -0.02, 5.2, 108.0, 0.06)

    # BIDV Bank Tower (way/585932575: X[80.4,99.1], Y[-67.6,-40.8]) + ADV Shophouses West of Hem 271
    batch.add_box("hcmus_tower_white", 89.8, -54.2, 0.0, 18.6, 26.8, 20.5)
    for fl in range(1, 6):
        batch.add_box("glass_sky", 89.8, -54.2, fl * 3.4 - 1.6, 18.8, 25.0, 1.9)
    batch.add_box("sgu_royal_blue", 89.8, -40.7, 17.5, 18.8, 0.55, 2.8)
    batch.add_box("roof_concrete", 89.8, -54.2, 20.5, 18.4, 26.4, 0.55)
    # Commercial 3F Shophouses along 271 ADV (X=79..101, Y=-39..-29.5)
    for sx, sw, sh, wm, rm in [
        (84.0, 9.5, 11.5, "urban_cream", "roof_metal_blue"),
        (95.0, 11.0, 12.8, "urban_ochre", "roof_concrete"),
    ]:
        batch.add_box(wm, sx, -34.2, 0.0, sw, 9.4, sh)
        batch.add_box("glass_dark", sx, -29.4, 0.5, sw - 1.2, 0.25, 3.2)
        for fl in (1, 2):
            batch.add_box("glass_dark", sx, -29.4, fl * 3.5 + 1.0, sw - 1.8, 0.22, 1.7)
        batch.add_box(rm, sx, -34.2, sh, sw + 0.3, 9.6, 0.45)

    # 265-269 ADV: Chi nhanh Cong ty TNHH Rita Vo (3F dark louvered showroom, X=108..128, Y=-47..-29.5)
    batch.add_box("texas_charcoal", 118.0, -38.2, 0.0, 19.6, 17.2, 11.2)
    batch.add_box("glass_sky", 118.0, -29.5, 0.4, 17.6, 0.30, 3.8)
    for lx in range(109, 128, 2):
        batch.add_box("hcmus_louver_grey", float(lx), -29.45, 4.4, 0.35, 0.32, 6.4)
    batch.add_box("trim_white", 118.0, -29.4, 10.8, 19.8, 0.45, 0.55)
    batch.add_box("roof_concrete", 118.0, -38.2, 11.2, 19.4, 17.0, 0.40)

    # 261-263 ADV: Golden Gallery Weddings & Events / Mae's Sushi (4F sleek charcoal-olive louvered venue, X=129..152, Y=-52..-29.5)
    batch.add_box("texas_charcoal", 140.5, -40.8, 0.0, 22.4, 22.2, 15.2)
    batch.add_box("glass_sky", 140.5, -29.6, 0.4, 20.4, 0.30, 4.2)
    for fl in (1, 2, 3):
        zf = 4.6 + (fl - 1) * 3.4
        batch.add_box("glass_dark", 140.5, -29.6, zf, 20.6, 0.25, 2.1)
        batch.add_box("trim_white", 140.5, -29.5, zf + 2.3, 22.6, 0.42, 0.28)
        batch.add_box("shrub_green", 140.5, -29.3, zf + 2.58, 18.0, 0.55, 0.52)
    batch.add_box("roof_dark", 140.5, -40.8, 15.2, 22.0, 21.8, 0.45)

    # 249-245 ADV — SW Corner of ADV x NVC: SAIGON PETRO Gas Station + EV Chargers (X=154..177.5, Y=-49..-29.5)
    sp_cx, sp_cy = 167.5, -37.2
    batch.add_box("trim_white", sp_cx, sp_cy, 0.01, 22.0, 17.0, 0.08)
    # Green-and-yellow cantilevered canopy facing ADV x NVC corner!
    batch.add_box("saigon_petro_green", sp_cx, sp_cy, 5.1, 16.5, 11.2, 1.35)
    batch.add_box("saigon_petro_yellow", sp_cx, sp_cy, 6.45, 16.8, 11.5, 0.24)
    batch.add_box("saigon_petro_yellow", sp_cx, sp_cy, 4.92, 16.7, 11.4, 0.18)
    batch.add_sign_panel("sign_saigon_petro", sp_cx, sp_cy + 5.75, 5.78, 11.5, 1.25, math.pi, sign_col, "Sign_SaigonPetro_ADV")
    batch.add_sign_panel("sign_saigon_petro", sp_cx + 8.40, sp_cy, 5.78, 8.8, 1.25, math.pi * 0.5, sign_col, "Sign_SaigonPetro_NVC")
    for px in (sp_cx - 4.8, sp_cx + 4.8):
        for py in (sp_cy - 3.0, sp_cy + 3.0):
            batch.add_box("trim_white", px, py, 0.08, 0.58, 0.58, 5.05)
    # Fuel pump islands & EV charging bollards
    for ix in (sp_cx - 4.8, sp_cx, sp_cx + 4.8):
        batch.add_box("roof_concrete", ix, sp_cy, 0.08, 1.1, 5.8, 0.22)
        for py in (sp_cy - 1.5, sp_cy + 1.5):
            batch.add_box("saigon_petro_green", ix, py, 0.30, 0.62, 0.45, 1.55)
            batch.add_box("trim_white", ix, py, 1.25, 0.65, 0.48, 0.42)
    # Station office kiosk at rear-west corner
    batch.add_box("urban_cream", 156.5, -45.5, 0.08, 6.2, 8.0, 4.8)
    batch.add_box("saigon_petro_green", 156.5, -45.5, 4.8, 6.6, 8.4, 0.65)

    # Interior Block behind ADV: Vien Quy Hoach Thuy Loi Mien Nam (4F cream + terracotta hipped roof!)
    batch.add_box("sgu_modern_cream", 121.0, -71.5, 0.0, 24.0, 26.0, 14.5)
    for fl in range(1, 4):
        batch.add_box("trim_white", 121.0, -71.5, fl * 3.55, 24.4, 26.4, 0.24)
        batch.add_box("glass_dark", 121.0, -71.5, fl * 3.55 - 2.3, 22.0, 26.2, 1.55)
        batch.add_box("glass_dark", 121.0, -71.5, fl * 3.55 - 2.3, 24.2, 23.0, 1.55)
    batch.add_hipped_roof("clay_tile_red", 121.0, -71.5, 14.5, 24.0, 26.0, 3.2, overhang=0.65)

    # Nha Hang Bien Viet (Seafood Pavilion along NVC West frontage south of Saigon Petro, X=160..177, Y=-82..-54)
    batch.add_box("urban_ochre", 168.5, -68.0, 0.0, 16.5, 26.0, 6.2)
    batch.add_box("shop_awning_blue", 177.2, -68.0, 3.2, 2.2, 25.0, 0.16, pitch_rad=0.22)
    batch.add_hipped_roof("clay_tile_bright", 168.5, -68.0, 6.2, 16.8, 26.4, 2.4, overhang=0.5)

    # Zone 3 Exact Trees (ADV South Sidewalk, SW Corner Spreading Tree, Courtyard & NVC West Southbound)
    for tx, ty, sc, tk in [
        (175.8, -26.5, 1.25, "shade_a"),   # Spreading tree right at rounded SW corner beside Saigon Petro!
        (134.0, -68.0, 1.15, "shade_b"), (144.0, -83.5, 1.20, "shade_a"),
        (158.0, -83.5, 1.15, "shade_c"), (114.0, -96.0, 1.20, "shade_b"),
        (180.0, -40.0, 1.10, "shade_a"), (180.0, -60.0, 1.12, "shade_b"),
        (180.0, -80.0, 1.10, "shade_c"), (180.0, -104.0, 1.15, "shade_a"),
        (180.0, -124.0, 1.15, "shade_b"),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, kind=tk)

    # -----------------------------------------------------------------------
    # ZONE 4: East of HCMUE Block C + ADV x NVC NW Corner + HCMUE-HCMUS Wedge (Texas Chicken / TT Tin Hoc / Bonchon!)
    # -----------------------------------------------------------------------
    for w_z4 in (371827384, 1042586773):
        handled_ways.add(w_z4)
    # Continuous ground paving across Zone 4a + 4b wedge (X=142..178.5, Y=0..140)
    batch.add_box("sidewalk_paver", 161.0, 70.0, -0.04, 36.0, 140.0, 0.06)

    # 4a-1. ADV North Frontage East of HCMUE Block A (X=142..176, Y=0.5..13.5):
    # Chi nhanh 1 TT Ngoai ngu DHSP + Photocopy Strip (Quan 213, Xuan Thuy, Loc, Double A, Ngoc Yen)
    for sx, sw, sh, wm, awn_m in [
        (148.5, 12.6, 7.6, "hcmus_tower_white", "sgu_royal_blue"),       # Chi nhanh 1 TT Ngoai ngu DHSP
        (158.5, 6.8, 6.8, "urban_cream", "shop_awning_blue"),            # Quan 213 / Xuan Thuy In Mau
        (165.0, 5.8, 7.4, "urban_pale_blue", "shop_awning_yellow"),      # Photocopy Loc / Double A
        (171.8, 7.4, 8.2, "urban_ochre", "shop_awning_blue"),            # Photocopy Ngoc Yen (NW Corner!)
    ]:
        batch.add_box(wm, sx, 7.0, 0.0, sw, 12.4, sh)
        batch.add_box("glass_dark", sx, 0.72, 0.4, sw - 1.0, 0.24, 3.0)
        batch.add_box(awn_m, sx, 0.15, 3.45, sw + 0.1, 2.2, 0.16, roll_rad=0.22)
        batch.add_box("roof_metal_blue" if awn_m == "shop_awning_blue" else "roof_concrete", sx, 7.0, sh, sw + 0.2, 12.6, 0.40)

    # 4a-2. Prominent 2F Dark-Red Terracotta Hipped-Roof Building Behind NW Corner (exact OSM way/371827384!)
    batch.add_box("urban_cream", 155.5, 22.8, 0.0, 20.5, 16.5, 8.4)
    batch.add_box("glass_dark", 155.5, 14.5, 4.6, 17.0, 0.22, 1.9)
    batch.add_hipped_roof("clay_tile_red", 155.5, 22.8, 8.4, 20.8, 16.8, 3.4, overhang=0.6)

    # 4a-3. NVC West Frontage Shophouse Strip North from Corner past Block C (X=166.5..177.8, Y=14..68):
    # Photo Thanh Ngoc (blue sign) -> Demon Kitchen -> 213 Kebab -> A Kafe
    for sy, sd, sh, wm, rm, awn_m in [
        (21.0, 12.5, 10.2, "urban_cream", "roof_metal_blue", "sgu_royal_blue"),
        (33.5, 11.5, 11.6, "urban_rose", "roof_metal_red", "shop_awning_blue"),
        (45.5, 11.5, 9.8, "urban_ochre", "roof_concrete", "shop_awning_yellow"),
        (58.5, 13.5, 11.2, "urban_mint", "roof_metal_blue", "shop_awning_blue"),
    ]:
        batch.add_box(wm, 172.0, sy, 0.0, 11.2, sd, sh)
        batch.add_box("glass_dark", 177.7, sy, 0.5, 0.24, sd - 1.2, 3.0)
        for fl in (1, 2):
            if fl * 3.4 + 1.2 < sh:
                batch.add_box("glass_dark", 177.7, sy, fl * 3.4 + 0.8, 0.22, sd - 1.8, 1.65)
        batch.add_box(awn_m, 178.3, sy, 3.4, 2.0, sd - 0.4, 0.16, pitch_rad=0.22)
        batch.add_box(rm, 172.0, sy, sh, 11.4, sd + 0.2, 0.42)

    # 4b-1. 217 Nguyen Van Cu — TEXAS CHICKEN (2F iconic dark charcoal facade + warm orange trim, X=163..177.5, Y=69..85)
    batch.add_box("texas_charcoal", 170.2, 77.0, 0.0, 14.4, 15.6, 8.8)
    batch.add_box("glass_sky", 177.5, 77.0, 0.5, 0.28, 13.6, 3.2)
    batch.add_box("glass_sky", 177.5, 77.0, 4.8, 0.28, 13.6, 2.5)
    batch.add_box("nowzone_orange", 177.6, 77.0, 3.85, 0.42, 15.8, 0.68)
    batch.add_sign_panel("sign_texas", 177.88, 77.0, 4.2, 10.2, 1.55, math.pi * 0.5, sign_col, "Sign_TexasChicken_217NVC")
    batch.add_box("roof_dark", 170.2, 77.0, 8.8, 14.2, 15.4, 0.45)

    # 4b-2. Trung Tam Tin Hoc DH KHTN + Yellow Entrance Gate Archway (X=154..177.5, Y=86..103)
    batch.add_box("hcmus_tower_white", 163.5, 94.5, 0.0, 17.5, 16.0, 8.2)
    batch.add_box("lhp_shutter_green", 163.5, 94.5, 3.8, 17.8, 16.3, 0.35)
    batch.add_box("lhp_shutter_green", 163.5, 94.5, 7.8, 17.8, 16.3, 0.45)
    batch.add_box("glass_dark", 172.3, 94.5, 4.5, 0.24, 13.5, 2.2)
    batch.add_hipped_roof("roof_concrete", 163.5, 94.5, 8.2, 17.8, 16.2, 1.8, overhang=0.4)
    # Yellow Entrance Gate (Phong Ghi Danh) facing NVC
    for gy in (91.5, 97.5):
        batch.add_box("lhp_mustard", 177.2, gy, 0.0, 0.85, 0.85, 4.0)
    batch.add_box("lhp_mustard", 177.2, 94.5, 3.4, 0.90, 6.8, 1.05)

    # 4b-3. Bonchon + Long Light-Grey Pitched-Roof Hall / Covered Student Parking Shed filling wedge up to HCMUS (Y=105..139)!
    # Matches exact OSM way/1042586773 (X[125.6,157.5], Y[113.7,134.9]) + East Bonchon/Parking extension to X=177.5!
    batch.add_box("urban_grey", 143.0, 124.5, 0.0, 32.0, 20.5, 7.8)
    batch.add_hipped_roof("roof_concrete", 143.0, 124.5, 7.8, 32.4, 21.0, 2.6, overhang=0.6)
    batch.add_box("urban_cream", 168.5, 113.5, 0.0, 17.5, 14.0, 7.4)
    batch.add_box("glass_dark", 177.3, 113.5, 0.5, 0.24, 12.0, 3.2)
    batch.add_box("roof_concrete", 168.5, 113.5, 7.4, 17.8, 14.4, 0.45)
    # Covered motorbike shed along HCMUS South fence (Y=123..139, X=160..177)
    batch.add_box("roof_concrete", 168.5, 131.0, 3.6, 16.5, 15.0, 0.24)
    for px in (161.0, 168.5, 176.0):
        for py in (124.5, 131.0, 137.5):
            batch.add_cylinder("iron_dark", px, py, 0.0, 0.14, 0.14, 3.6, segs=6)

    # Zone 4 Exact Trees (Iconic Dense NW Corner Ficus Grove + Wedge Courtyard Trees!)
    for tx, ty, sc, tk in [
        (174.5, -2.5, 1.25, "shade_a"),   # Dense NW corner ficus cluster (verified on step_29.png!)
        (178.8, 3.2, 1.22, "shade_b"),
        (179.5, 11.2, 1.15, "shade_c"),
        (154.0, 37.5, 1.15, "shade_a"),   # Courtyard behind way/371827384 & south of Block C
        (163.0, 37.5, 1.10, "shade_b"),
        (160.5, 68.5, 1.12, "shade_c"),   # Between Block C East & Texas Chicken
        (155.5, 86.0, 1.15, "shade_a"),   # Inside HCMUE-HCMUS wedge
        (160.0, 105.0, 1.10, "shade_b"),
        # Continuous NVC West Sidewalk Shade Trees from NW corner north to HCMUS Gate 227 (X=179.8)
        (179.8, 28.0, 1.12, "shade_a"), (179.8, 46.0, 1.10, "shade_b"),
        (179.8, 64.0, 1.12, "shade_c"), (179.8, 84.0, 1.10, "shade_a"),
        (179.8, 104.0, 1.12, "shade_b"), (179.8, 124.0, 1.15, "shade_c"),
    ]:
        batch.add_tree(tx, ty, 0.0, scale=sc, kind=tk)

    # 3. Nowzone Fashion Mall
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

    # 4. Hotel Nikko Saigon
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

    # 5. Nha tho Cho Quan
    if 39619657 in ways:
        handled_ways.add(39619657)
        pts = ensure_ccw([latlon_to_xy(*nodes[nid]) for nid in ways[39619657]["nodes"] if nid in nodes])
        x0, x1, y0, y1 = poly_bbox(pts)
        cx, cy, w, d = (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0
        batch.add_box("lhp_ivory", cx, cy, 0.0, w * 0.85, d * 0.72, 13.5)
        batch.add_hipped_roof("clay_tile_red", cx, cy, 13.5, w * 0.85, d * 0.72, 6.2, overhang=0.6, gable=True)
        tx = x1 - 6.0
        batch.add_box("lhp_ivory", tx, cy, 0.0, 8.2, 8.2, 26.0)
        batch.add_box("trim_white", tx, cy, 14.0, 8.8, 8.8, 0.5)
        batch.add_box("trim_white", tx, cy, 25.8, 8.8, 8.8, 0.55)
        batch.add_pyramid("clay_tile_red", tx, cy, 26.3, 8.4, 8.4, 11.5, top_scale=0.04)
        batch.add_box("gold_accent", tx, cy, 37.8, 0.35, 0.35, 3.2)
        batch.add_box("gold_accent", tx, cy, 39.6, 0.35, 1.8, 0.35)


# ---------------------------------------------------------------------------
# 500m District 5 Roads, Avenue Markings & Saigon Urban Fabric
# ---------------------------------------------------------------------------
ROAD_WIDTHS = {
    "primary": 17.0,
    "primary_link": 11.0,
    "secondary": 14.0,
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
    R = CITY_RADIUS_M + 40.0
    hx0, hx1, hy0, hy1 = -28.0, 196.0, -24.0, 278.0
    apron_quads = [
        [(CAMPUS_CX - R, CAMPUS_CY - R), (CAMPUS_CX + R, CAMPUS_CY - R), (CAMPUS_CX + R, hy0), (CAMPUS_CX - R, hy0)],
        [(CAMPUS_CX - R, hy1), (CAMPUS_CX + R, hy1), (CAMPUS_CX + R, CAMPUS_CY + R), (CAMPUS_CX - R, CAMPUS_CY + R)],
        [(CAMPUS_CX - R, hy0), (hx0, hy0), (hx0, hy1), (CAMPUS_CX - R, hy1)],
        [(hx1, hy0), (CAMPUS_CX + R, hy0), (CAMPUS_CX + R, hy1), (hx1, hy1)],
    ]
    for q in apron_quads:
        batch.add_flat_poly("city_apron", q, -0.35)

    road_count = 0
    for w in ways.values():
        hw = w.get("tags", {}).get("highway")
        if hw not in ROAD_WIDTHS:
            continue
        pts = [latlon_to_xy(*nodes[nid]) for nid in w.get("nodes", []) if nid in nodes]
        if len(pts) < 2:
            continue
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

    # -----------------------------------------------------------------------
    # GRAND 3-CARRIAGEWAY DIVIDED NGUYEN VAN CU BOULEVARD (Y=-165..+410) + ADV x NVC INTERSECTION!
    # Cross-section (W -> E):
    #   West Sidewalk: X=178.0..181.6 | West Frontage: 181.6..186.4 | West Planted Median: 186.4..188.8
    #   Central 4-Lane Carriageway: 188.8..203.2 (center X=196.0)
    #   East Planted Median: 203.2..205.6 | East Frontage: 205.6..210.4 | East Sidewalk: 210.4..214.6
    # -----------------------------------------------------------------------
    z_nvc_top = 0.015
    # Continuous full-length NVC asphalt deck (eliminates the old blank grey gap south of Y=140!)
    batch.add_box("asphalt_road", 196.0, 122.5, z_nvc_top - 0.14, 29.0, 575.0, 0.14)
    # Complete An Duong Vuong South-half & East-of-NVC intersection asphalt cleanly (flush with HCMUE ADV!)
    batch.add_box("asphalt_road", 48.0, -21.2, -0.14, 446.0, 5.8, 0.14)
    batch.add_box("asphalt_road", 232.0, -14.1, z_nvc_top - 0.14, 88.0, 20.0, 0.14)

    # West & East Sidewalks + Saigon Red-White Curbs along Nguyen Van Cu (breaking cleanly at ADV intersection Y[-24..0])
    for sy0, sy1 in [(-165.0, -24.5), (0.0, 140.5), (254.0, 408.0)]:
        batch.add_box("sidewalk_paver", 179.8, 0.5 * (sy0 + sy1), -0.06, 3.6, sy1 - sy0, 0.15)
        yc = sy0
        ci = 0
        while yc < sy1 - 0.4:
            batch.add_box("curb_red" if ci % 2 == 0 else "trim_white", 181.6, yc + 0.75, 0.0, 0.28, 1.46, 0.15)
            yc += 1.5
            ci += 1
    for sy0, sy1 in [(-165.0, -24.5), (-3.5, 408.0)]:
        batch.add_box("sidewalk_paver", 212.5, 0.5 * (sy0 + sy1), -0.06, 4.2, sy1 - sy0, 0.15)
        yc = sy0
        ci = 0
        while yc < sy1 - 0.4:
            batch.add_box("curb_red" if ci % 2 == 0 else "trim_white", 210.4, yc + 0.75, 0.0, 0.28, 1.46, 0.15)
            yc += 1.5
            ci += 1

    # BOTH Raised Planted Medians (West X=187.6 & East X=204.4) with hedges, curbs, traffic gantries & real CC0 trees!
    median_segments = [
        (-160.0, -28.0),  # South of ADV
        (2.0, 175.0),     # ADV x NVC north past HCMUE Block C / Texas Chicken to HCMUS Gate 227
        (197.0, 313.0),   # HCMUS north past Cau Vuot Bo Hanh to Le Hong Phong Gate 235
        (334.0, 404.0),   # North of Le Hong Phong
    ]
    for my0, my1 in median_segments:
        mlen = my1 - my0
        mcy = 0.5 * (my0 + my1)
        for mx in (187.6, 204.4):
            batch.add_box("median_curb", mx, mcy, 0.01, 2.35, mlen, 0.22)
            batch.add_box("shrub_green", mx, mcy, 0.22, 1.65, max(1.0, mlen - 2.4), 0.36)
            # Red-white warning noses at median ends
            batch.add_box("curb_red", mx, my0 + 0.55, 0.02, 2.38, 1.1, 0.24)
            batch.add_box("curb_red", mx, my1 - 0.55, 0.02, 2.38, 1.1, 0.24)
            # Plant lush shade trees along BOTH medians every ~19m (skip right under Overpass deck Y=284..297)
            ty = my0 + 7.5
            while ty <= my1 - 6.5:
                if not (283.0 <= ty <= 298.0):
                    batch.add_tree(mx, ty, 0.22, scale=1.08, variant=int(abs(ty + mx)))
                ty += 19.0
            # Saigon double-arm boulevard streetlamps along median spine
            ly = my0 + 16.0
            while ly <= my1 - 10.0:
                if not (283.0 <= ly <= 298.0):
                    batch.add_streetlamp(mx, ly, 0.22, arm_yaw_rad=0.0 if mx < 196.0 else math.pi)
                ly += 34.0

    # Traffic signal gantry poles at the 4 corners of ADV x NVC intersection!
    for tx_sig, ty_sig, yaw_sig in [
        (187.6, -27.2, 0.0), (204.4, 2.8, math.pi),
        (180.5, -2.5, -math.pi * 0.5), (211.5, -25.2, math.pi * 0.5),
    ]:
        batch.add_cylinder("iron_dark", tx_sig, ty_sig, 0.0, 0.14, 0.11, 5.8, segs=8)
        batch.add_box("iron_dark", tx_sig + math.cos(yaw_sig) * 2.2, ty_sig + math.sin(yaw_sig) * 2.2, 5.5, 4.4, 0.18, 0.18, yaw_rad=yaw_sig)

    # Crisp Lane Markings along full Nguyen Van Cu Boulevard (Y=-162..+405) + 4-Way Crosswalks!
    z_line = z_nvc_top + 0.012
    for dy_dash in range(-158, 404, 8):
        in_xwalk = (-28 <= dy_dash <= 2) or (181 <= dy_dash <= 192) or (318 <= dy_dash <= 330)
        if not in_xwalk:
            batch.add_box("road_line_white", 192.4, float(dy_dash), z_line, 0.18, 3.6, 0.02)
            batch.add_box("road_line_white", 199.6, float(dy_dash), z_line, 0.18, 3.6, 0.02)
            batch.add_box("road_line_white", 184.0, float(dy_dash), z_line, 0.14, 2.8, 0.02)
            batch.add_box("road_line_white", 208.0, float(dy_dash), z_line, 0.14, 2.8, 0.02)
    # Double yellow centerline along central 4-lane carriageway (broken cleanly at intersections & gates)
    for y0_seg, y1_seg in [(-160.0, -28.0), (2.0, 180.0), (193.0, 317.0), (330.0, 404.0)]:
        cy_s, slen = 0.5 * (y0_seg + y1_seg), y1_seg - y0_seg
        batch.add_box("road_line_yellow", 195.8, cy_s, z_line, 0.14, slen, 0.02)
        batch.add_box("road_line_yellow", 196.2, cy_s, z_line, 0.14, slen, 0.02)
    # Zebra pedestrian crosswalks at ADV x NVC (all 4 legs!) + HCMUS Gate 227 + Le Hong Phong Gate 235!
    for y_cross in (-26.0, -1.5, 186.5, 323.5):
        for k in range(-9, 10):
            batch.add_box("road_line_white", 196.0 + k * 1.35, y_cross, z_line, 0.55, 4.4, 0.02)
    for x_cross in (179.5, 212.5):
        for k in range(-6, 7):
            batch.add_box("road_line_white", x_cross, -14.1 + k * 1.35, z_line, 4.2, 0.55, 0.02)

    bldg_count = 0
    for rel in relations:
        if rel["id"] in (16007681, 16007682):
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
        if pt_in_poly(cx, cy, hcmue_poly):
            continue
        if math.hypot(cx - CAMPUS_CX, cy - CAMPUS_CY) > CITY_RADIUS_M:
            continue

        x0, x1, y0, y1 = poly_bbox(pts)
        bw, bd = x1 - x0, y1 - y0
        area = abs(poly_area_signed(pts))
        if area < 8.0:
            continue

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
                h_val = 9.5 + r_h * 8.5

        wall_m = URBAN_WALL_PALETTE[int(det_hash(f"w_{wid}") * len(URBAN_WALL_PALETTE)) % len(URBAN_WALL_PALETTE)]
        roof_m = URBAN_ROOF_PALETTE[int(det_hash(f"r_{wid}") * len(URBAN_ROOF_PALETTE)) % len(URBAN_ROOF_PALETTE)]
        batch.add_prism_poly(wall_m, pts, 0.0, h_val)
        batch.add_prism_poly(roof_m, pts, h_val, h_val + 0.42)
        if math.hypot(cx - CAMPUS_CX, cy - CAMPUS_CY) < 280.0 and bw > 5.0 and bd > 5.0:
            n_fl = min(8, max(2, int(h_val / 3.6)))
            for fl in range(1, n_fl):
                zf = fl * 3.4
                batch.add_box("glass_dark", cx, cy, zf, bw * 0.84, bd + 0.16, 1.35)
                batch.add_box("glass_dark", cx, cy, zf, bw + 0.16, bd * 0.84, 1.35)
        bldg_count += 1

    fill_zones = [
        (220.0, 325.0, -90.0, 225.0, 18.0, 22.0),
        (220.0, 345.0, -250.0, -110.0, 20.0, 22.0),
        (-285.0, -172.0, -180.0, 185.0, 20.0, 22.0),
        (-130.0, 165.0, 422.0, 500.0, 20.0, 22.0),
    ]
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

    # Real CC0 Avenue Shade Trees & Saigon Streetlamps lining ADV (SGU side) & NVC (HCMUS/LHP + East Sidewalk!)
    # Keeping clean visual gaps right in front of SGU Gate (X=16..40), HCMUS Gate (Y=176..198), LHP Gate (Y=310..338)!
    for ax in range(-105, 170, 22):
        if 14 <= ax <= 42:
            continue
        batch.add_tree(float(ax), -26.2, 0.0, scale=1.05, variant=abs(ax))
        batch.add_streetlamp(float(ax) + 8.0, -25.2, 0.06, arm_yaw_rad=math.pi * 0.5)
    for ay in range(145, 405, 24):
        if (174 <= ay <= 200) or (308 <= ay <= 338) or (283 <= ay <= 298):
            continue
        batch.add_tree(179.8, float(ay), 0.0, scale=1.08, variant=abs(ay))
        batch.add_streetlamp(180.8, float(ay) + 10.0, 0.06, arm_yaw_rad=0.0)
    # East side of Nguyen Van Cu boulevard sidewalk trees (X=212.5, full length Y=-145..+405!)
    for ay in range(-145, 405, 26):
        if (-29 <= ay <= 2) or (283 <= ay <= 298):
            continue
        batch.add_tree(212.5, float(ay), 0.0, scale=1.08, variant=abs(ay) + 1)

    print(f"[City500m] Roads={road_count}, OSM buildings={bldg_count}, Synth Saigon fill={synth_count}, Real CC0 trees={batch.trees.count if batch.trees else 0}")
    return road_count, bldg_count + synth_count


# ---------------------------------------------------------------------------
# QA Render Cameras (EEVEE Next + AgX — 6-Panel Multi-Angle Neighbor Showcase!)
# ---------------------------------------------------------------------------
def setup_qa_scene_lighting() -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 12
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        pass
    scene.view_settings.exposure = -1.60

    world = bpy.data.worlds.new("City500m_Sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.28
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(44.0)
    sky.sun_rotation = math.radians(-35.0)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Sun_Saigon", type="SUN")
    sun_data.energy = 2.8
    sun_data.angle = math.radians(1.0)
    sun_obj = bpy.data.objects.new("Sun_Saigon", sun_data)
    sun_obj.rotation_euler = (math.radians(42.0), math.radians(14.0), math.radians(-38.0))
    scene.collection.objects.link(sun_obj)


def render_camera(name: str, loc: tuple[float, float, float], target: tuple[float, float, float], lens: float, out_path: Path, res: tuple[int, int] = (1280, 720)) -> None:
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = res
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = 2500.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_qa_previews(out_aerial: Path, out_grid: Path) -> None:
    """Renders 1) full 500m aerial aligned with HCMUE, and 2) 6-panel hero multi-angle
    showcase of SGU, HCMUS, and Le Hong Phong (Gate + Courtyard/Hero per school)!"""
    setup_qa_scene_lighting()

    campus_glb = MODELS_DIR / "hcmue_campus_3d.glb"
    if campus_glb.is_file():
        bpy.ops.import_scene.gltf(filepath=str(campus_glb))
        # Strip any imported lights/cameras from campus_glb so lighting stays clean
        for o in list(bpy.data.objects):
            if o.type in ("LIGHT", "CAMERA") and o.name != "Sun_Saigon":
                bpy.data.objects.remove(o, do_unlink=True)

    # 1. Full 500m Aerial Overview (SE looking NW over SGU -> HCMUE -> HCMUS -> Le Hong Phong!)
    render_camera(
        "Cam_Aerial500m",
        loc=(340.0, -255.0, 265.0),
        target=(65.0, 145.0, 8.0),
        lens=30.0,
        out_path=out_aerial,
        res=(1920, 1080),
    )

    # 2. 6-Panel Multi-Angle Neighbor Showcase (2 unobstructed curated views per school!)
    shots = [
        ("sgu_gate", (28.0, -14.5, 4.2), (28.0, -76.0, 10.5), 24.0, "1A. SGU — Cổng 273 An Dương Vương & Tòa D"),
        ("sgu_hero", (20.0, -50.0, 4.6), (24.5, -90.0, 10.5), 23.0, "1B. SGU — Sân Cổ Điển & Tháp Đồng Hồ Tòa C"),
        ("hcmus_gate", (196.0, 189.0, 5.2), (146.0, 170.0, 14.5), 22.0, "2A. HCMUS — Cổng 227 NVC & Tòa I 11 Tầng"),
        ("hcmus_yard", (98.0, 185.5, 3.4), (103.5, 202.0, 6.4), 20.0, "2B. HCMUS — Dãy A Cổ Điển & Cột Cờ Sân Trong"),
        ("lhp_gate", (200.5, 323.5, 5.8), (160.0, 323.5, 10.5), 22.0, "3A. LÊ HỒNG PHONG — Cổng 235 NVC & Tháp Đồng Hồ"),
        ("lhp_hero", (192.0, 288.0, 24.0), (135.0, 325.0, 8.5), 25.0, "3B. LÊ HỒNG PHONG — Khu A Indochine & Sân Đôi"),
    ]
    sheet = Image.new("RGB", (1920, 1180), (16, 20, 26))
    draw = ImageDraw.Draw(sheet)
    font_h = _pick_font(20)
    pw, ph = 936, 352
    for idx, (tag, loc, tgt, lens, title) in enumerate(shots):
        tmp_p = RENDERS_DIR / f"_tmp_{tag}.png"
        render_camera(f"Cam_{tag}", loc=loc, target=tgt, lens=lens, out_path=tmp_p, res=(960, 540))
        if tmp_p.is_file():
            col_i = idx % 2
            row_i = idx // 2
            x0 = 16 + col_i * (pw + 16)
            y0 = 42 + row_i * (ph + 40)
            im = Image.open(tmp_p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0))
            draw.text((x0 + 4, y0 - 28), title, font=font_h, fill=(255, 232, 145))
            tmp_p.unlink(missing_ok=True)
    sheet.save(out_grid, format="PNG", optimize=True)

    # 3. 4-Panel Close-Up QA Sheet of ALL 4 Upgraded Surrounding Zones (EverRich, Lam Son, Zone 3 ADV/SGU East, Zone 4 NVC/Corner)!
    z4_shots = [
        ("z1_everrich", (-25.0, -45.0, 48.0), (-84.0, 42.0, 32.0), 26.0, "ZONE 1: The EverRich Infinity (290 ADV — U-Tower 25T, Hồ Bơi Tầng 7 & Hàng Cây)"),
        ("z2_lamson", (-155.0, 115.0, 62.0), (-58.0, 210.0, 6.0), 24.0, "ZONE 2: Hồ Bơi Lam Sơn (3 Hồ), Sân Bóng, Nhà Thi Đấu Mái Vòm & TH Thực Hành SG"),
        ("z3_adv_sgu_east", (195.0, -10.0, 38.0), (132.0, -56.0, 6.0), 24.0, "ZONE 3: Đông SGU — Hẻm 271, Rita Võ, Golden Gallery, Saigon Petro & Viện QHTL"),
        ("z4_nvc_corner", (232.0, -48.0, 42.0), (176.0, 66.0, 8.0), 24.0, "ZONE 4: Ngã Tư ADV×NVC, Đại Lộ 3 Làn Cây Xanh, Góc Đông Nhà C & Texas Chicken"),
    ]
    z4_sheet = Image.new("RGB", (1920, 1120), (16, 20, 26))
    z4_draw = ImageDraw.Draw(z4_sheet)
    zw, zh = 936, 504
    for idx, (tag, loc, tgt, lens, title) in enumerate(z4_shots):
        tmp_p = RENDERS_DIR / f"_tmp_{tag}.png"
        render_camera(f"Cam_{tag}", loc=loc, target=tgt, lens=lens, out_path=tmp_p, res=(960, 540))
        if tmp_p.is_file():
            ci, ri = idx % 2, idx // 2
            x0, y0 = 16 + ci * (zw + 16), 44 + ri * (zh + 44)
            im = Image.open(tmp_p).convert("RGB").resize((zw, zh), Image.Resampling.LANCZOS)
            z4_sheet.paste(im, (x0, y0))
            z4_draw.text((x0 + 4, y0 - 28), title, font=font_h, fill=(255, 232, 145))
            tmp_p.unlink(missing_ok=True)
    z4_sheet.save(RENDERS_DIR / "13_4zones_detail_qa.png", format="PNG", optimize=True)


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
    trees = CityTreeLibrary(col_city)
    batch = CityBatcher(materials, trees=trees)
    handled_ways: set[int] = set(HCMUE_EXCLUDED_WAYS)

    # 1. Build 3 Ultra-Detailed Neighboring Hero Campuses
    build_sgu_campus(batch, ways, nodes, col_city, handled_ways)
    build_hcmus_campus(batch, ways, nodes, col_city, handled_ways)
    build_le_hong_phong_campus(batch, ways, nodes, col_city, handled_ways)

    # 2. Build Iconic Secondary District 5 Landmarks + Pedestrian Overpass
    build_secondary_landmarks(batch, ways, nodes, col_city, handled_ways)

    # 3. Build 500m Roads, Avenue Markings + Surrounding Saigon Urban Fabric
    build_district5_roads_and_buildings(batch, ways, relations, nodes, hcmue_poly, handled_ways)

    # 4. Finalize Merged Meshes (with 100% world-space UVs)
    objs = batch.finalize_into_collection(col_city)
    total_polys = sum(len(o.data.polygons) for o in objs)
    print(f"[City500m] Finalized {len(objs)} material meshes ({total_polys:,} polys) + {trees.count} real CC0 trees")

    # 5. Save clean .blend & Export Draco+WebP .glb (100% light-free & camera-free for Three.js!)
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
        export_lights=False,
        export_cameras=False,
        export_image_format="WEBP",
        export_image_quality=76,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
    )
    glb_mb = glb_out.stat().st_size / (1024 * 1024)
    print(f"[City500m] Saved {blend_out.name} & {glb_out.name} ({glb_mb:.2f} MB)")

    if VF_STAGES_DIR.is_dir():
        dst = VF_STAGES_DIR / "city_context_500m.glb"
        shutil.copy2(glb_out, dst)
        print(f"[City500m] Synced -> {dst} ({dst.stat().st_size / (1024*1024):.2f} MB)")

    # 6. Render QA Previews (500m Aerial + 6-Panel Neighbor Multi-Angle Showcase)
    render_qa_previews(
        RENDERS_DIR / "11_city_context_500m_aerial.png",
        RENDERS_DIR / "12_neighbors_sgu_hcmus_lhp.png",
    )
    print("[City500m] QA renders complete!")


if __name__ == "__main__":
    main()
