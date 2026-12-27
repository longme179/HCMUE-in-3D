#!/usr/bin/env python3
"""Automated verification suite for the HCMUE 1:1 3D campus map and CAD blueprints."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
MODELS_DIR = REPO_ROOT / "models"
BLUEPRINTS_DIR = REPO_ROOT / "blueprints"
RENDERS_DIR = REPO_ROOT / "renders"

EXTRA_EXPECTED_RENDERS: list[tuple[str, list[int]]] = [
    ("07_block_a_portico_close.png", [1600, 1000]),
    ("08_block_c_rotunda_patio.png", [1600, 1000]),
    ("09_library_g_baobab_hall_d.png", [1600, 1000]),
    ("10_san_m_thth_colonial_ij.png", [1600, 1000]),
]

HERO_CYCLES_RENDERS: list[tuple[str, list[int]]] = [
    ("hero_01_block_a_cycles.png", [1280, 800]),
    ("hero_02_central_plaza_cycles.png", [1280, 800]),
    ("hero_03_library_g_baobab_cycles.png", [1280, 800]),
    ("interior_01_sanh_a_lobby.png", [1280, 800]),
    ("interior_02_sanh_b_pilotis.png", [1280, 800]),
    ("interior_03_canteen_c_hall.png", [1280, 800]),
    ("interior_04_gym_tdtt_arena.png", [1280, 800]),
]


def main() -> int:
    errors: list[str] = []
    checks_passed = 0

    spec_path = DATA_DIR / "hcmue_campus_3d_spec.json"
    inv_path = DATA_DIR / "scene_inventory.json"
    readme_path = REPO_ROOT / "README.md"
    glb_path = MODELS_DIR / "hcmue_campus_3d.glb"

    for req in (
        spec_path,
        inv_path,
        readme_path,
        MODELS_DIR / "hcmue_campus_3d.blend",
        glb_path,
        MODELS_DIR / "hcmue_campus_3d.fbx",
        MODELS_DIR / "hcmue_campus_3d.obj",
        MODELS_DIR / "hcmue_campus_3d.mtl",
    ):
        if not req.is_file() or req.stat().st_size < 100:
            errors.append(f"Missing or empty artifact: {req}")
        else:
            checks_passed += 1

    if (MODELS_DIR / "hcmue_campus_3d.blend1").exists():
        errors.append("Stale Blender backup file hcmue_campus_3d.blend1 exists")
    else:
        checks_passed += 1

    glb_mb = glb_path.stat().st_size / (1024 * 1024) if glb_path.is_file() else 999.0
    if glb_mb > 45.0:
        errors.append(f"GLB exceeds 45 MB repository budget ({glb_mb:.2f} MB)")
    else:
        checks_passed += 1

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    inv = json.loads(inv_path.read_text(encoding="utf-8"))

    if len(spec["buildings"]) != 16:
        errors.append(f"Expected 16 primary buildings, found {len(spec['buildings'])}")
    else:
        checks_passed += 1

    ba = next(b for b in spec["buildings"] if b["id"] == "bldg_block_a")
    if len(ba.get("curved_volumes", [])) != 4 or len(ba.get("curved_front_planters", [])) != 2:
        errors.append("Block A missing 4 curved volumes or 2 curved front planters")
    else:
        checks_passed += 1

    b = inv["bounds_m"]
    if not (0.0 <= b["zMin"] <= 0.1 and 39.5 <= b["zMax"] <= 40.5 and 272.0 <= b["yMax"] <= 277.0 and 174.5 <= b["xMax"] <= 180.5):
        errors.append(f"Unexpected 3D scene bounds (expected zMin>=0, zMax<=40.5, yMax~274.5, xMax~175.5): {b}")
    else:
        checks_passed += 1

    uv_pct = float(inv.get("uv_coverage_pct", 0.0))
    if uv_pct < 99.0:
        errors.append(f"UV coverage below 99% ({uv_pct}%)")
    else:
        checks_passed += 1

    packed_imgs = int(inv.get("packed_image_count", 0))
    tex_mats = int(inv.get("textured_material_count", 0))
    if packed_imgs < 30 or tex_mats < 50:
        errors.append(f"Insufficient PBR textures packed (images={packed_imgs}, textured_mats={tex_mats})")
    else:
        checks_passed += 1

    asset_stats = inv.get("asset_library_stats", {})
    placed_assets = int(asset_stats.get("placed_instances", 0))
    unique_meshes = int(inv.get("unique_mesh_datablocks", 0))
    total_meshes = int(inv.get("total_mesh_objects", 0))
    if placed_assets < 500 or not (0 < unique_meshes < total_meshes):
        errors.append(
            f"Instanced asset density or sharing check failed "
            f"(placed={placed_assets}, unique_meshes={unique_meshes}, total_meshes={total_meshes})"
        )
    else:
        checks_passed += 1

    min_meshes_by_col = {
        "00_Terrain_Roads_Context": 10,
        "01_Zone1_Gate_BlockA": 20,
        "02_Zone2_Parking_BlockB_BlockC": 15,
        "03_Zone3_Gym_Gate221": 10,
        "04_Zone4_LibraryG_HallD": 15,
        "05_Zone5_North_BlockH_CourtM": 15,
        "06_Zone6_THTH_BlockI_J": 15,
        "07_Trees_Props_Perimeter": 20,
    }
    for col_name, min_cnt in min_meshes_by_col.items():
        col_data = inv["collections"].get(col_name, {})
        cnt = col_data.get("mesh_count", 0)
        col_polys = sum(o.get("polys", 0) for o in col_data.get("objects", []))
        if cnt < min_cnt:
            errors.append(f"Collection {col_name} has too few meshes ({cnt} < {min_cnt})")
        elif col_polys < min_cnt * 12:
            errors.append(f"Collection {col_name} has low polygon richness ({col_polys} polys across {cnt} meshes)")
        else:
            checks_passed += 1

    total_polys = inv.get("total_polygons", 0)
    if total_meshes < 150 or total_polys < 15000:
        errors.append(f"Scene mesh/polygon richness too low for detailed architecture (meshes={total_meshes}, polys={total_polys})")
    else:
        checks_passed += 1

    expected_svgs = [
        "01_master_site_plan_1to1.svg",
        "02_zone1_zone2_architectural_plan.svg",
        "03_elevations_and_sections.svg",
        "04_zone3_to_zone6_north_plan.svg",
    ]
    for sname in expected_svgs:
        sp = BLUEPRINTS_DIR / sname
        if not sp.is_file():
            errors.append(f"Missing SVG blueprint: {sp}")
            continue
        try:
            ET.parse(sp)
            checks_passed += 1
        except ET.ParseError as exc:
            errors.append(f"Invalid XML in {sname}: {exc}")

    expected_renders: list[tuple[str, list[int]]] = [
        (cam["render_file"], list(cam["resolution"])) for cam in spec["cameras"]
    ]
    seen_files = {fname for fname, _ in expected_renders}
    for fname, res in EXTRA_EXPECTED_RENDERS + HERO_CYCLES_RENDERS:
        if fname not in seen_files:
            expected_renders.append((fname, res))
            seen_files.add(fname)

    if len(expected_renders) < 17:
        errors.append(f"Expected at least 17 rendered views (10 EEVEE + 7 Cycles hero/interior), configured {len(expected_renders)}")
    else:
        checks_passed += 1

    for fname, expected_res in expected_renders:
        rp = RENDERS_DIR / fname
        if not rp.is_file():
            errors.append(f"Missing render: {rp}")
            continue
        with Image.open(rp) as im:
            w, h = im.size
            if [w, h] != expected_res:
                errors.append(f"Render {rp.name} size {w}x{h} != expected {expected_res}")
                continue
            arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
            mean_l = float(np.mean(luma))
            std_l = float(np.std(luma))
            if not (45.0 <= mean_l <= 225.0) or std_l < 16.0:
                errors.append(f"Render {rp.name} exposure/contrast out of bounds (mean={mean_l:.1f}, std={std_l:.1f})")
            else:
                checks_passed += 1

    print(
        f"CAMPUS_3D_AUDIT: passed={checks_passed} errors={len(errors)} "
        f"meshes={total_meshes} unique_meshes={unique_meshes} polys={total_polys} "
        f"uv_pct={uv_pct} packed_imgs={packed_imgs} glb_mb={glb_mb:.2f} bounds={b}"
    )
    for err in errors:
        print(f"  ERROR: {err}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
