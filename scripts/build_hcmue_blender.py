#!/usr/bin/env python3
"""Modular Blender 5.2+ bpy orchestrator for the 1:1 HCMUE 3D Campus (3.06 ha).

Reads data/hcmue_campus_3d_spec.json, generates PBR textures and instanced 3D
assets, invokes the 7 zone builders in scripts/zones/, packs textures, saves
models/hcmue_campus_3d.blend, exports .glb/.fbx/.obj+.mtl, writes
data/scene_inventory.json, and renders 10 EEVEE inspection views plus 3 Cycles
hero views.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import bpy
from mathutils import Euler, Vector

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from lib_assets import AssetLibrary  # noqa: E402
from lib_materials import (  # noqa: E402
    build_pbr_materials,
    configure_cycles,
    configure_eevee,
    generate_all_textures,
    setup_saigon_lighting,
)
from zones import (  # noqa: E402
    zone0_terrain_foliage_props,
    zone1_gate_block_a,
    zone2_parking_b_c,
    zone3_gym_nvc,
    zone4_library_g_d,
    zone5_block_h_san_m,
    zone6_thth_ij,
)

REPO_ROOT = SCRIPTS_DIR.parent
DATA_DIR = REPO_ROOT / "data"
SPEC_PATH = DATA_DIR / "hcmue_campus_3d_spec.json"
MODELS_DIR = REPO_ROOT / "models"
RENDERS_DIR = REPO_ROOT / "renders"

EXTRA_INSPECTION_CAMERAS: list[dict[str, Any]] = [
    {
        "id": "Cam_07_BlockA_Portico_Close",
        "type": "PERSP",
        "location": [76.5, 1.5, 9.5],
        "target": [76.5, 22.0, 11.0],
        "lens_mm": 20.0,
        "resolution": [1600, 1000],
        "render_file": "07_block_a_portico_close.png",
    },
    {
        "id": "Cam_08_BlockC_Rotunda_Patio",
        "type": "PERSP",
        "location": [174.0, 12.0, 22.0],
        "target": [136.0, 52.0, 11.0],
        "lens_mm": 26.0,
        "resolution": [1600, 1000],
        "render_file": "08_block_c_rotunda_patio.png",
    },
    {
        "id": "Cam_09_LibraryG_Baobab_Gym",
        "type": "PERSP",
        "location": [26.0, 105.0, 21.0],
        "target": [66.0, 128.0, 12.0],
        "lens_mm": 24.0,
        "resolution": [1600, 1000],
        "render_file": "09_library_g_baobab_hall_d.png",
    },
    {
        "id": "Cam_10_SanM_THTH_Colonial_IJ",
        "type": "PERSP",
        "location": [12.0, 194.0, 42.0],
        "target": [34.0, 232.0, 8.0],
        "lens_mm": 25.0,
        "resolution": [1600, 1000],
        "render_file": "10_san_m_thth_colonial_ij.png",
    },
]

HERO_CYCLES_CAMERAS: list[dict[str, Any]] = [
    {
        "id": "Hero_01_BlockA_Portico_Cycles",
        "type": "PERSP",
        "location": [76.5, 1.8, 9.0],
        "target": [76.5, 22.0, 11.5],
        "lens_mm": 20.0,
        "resolution": [1280, 800],
        "render_file": "hero_01_block_a_cycles.png",
    },
    {
        "id": "Hero_02_Central_Plaza_Cycles",
        "type": "PERSP",
        "location": [18.0, 50.0, 15.0],
        "target": [98.0, 58.0, 12.0],
        "lens_mm": 24.0,
        "resolution": [1280, 800],
        "render_file": "hero_02_central_plaza_cycles.png",
    },
    {
        "id": "Hero_03_LibraryG_Baobab_Cycles",
        "type": "PERSP",
        "location": [24.0, 104.0, 12.5],
        "target": [62.0, 128.0, 14.0],
        "lens_mm": 24.0,
        "resolution": [1280, 800],
        "render_file": "hero_03_library_g_baobab_cycles.png",
    },
    {
        "id": "Interior_01_SanhA_Lobby_Cycles",
        "type": "PERSP",
        "location": [67.2, 25.5, 6.4],
        "target": [82.5, 35.8, 5.8],
        "lens_mm": 18.5,
        "resolution": [1280, 800],
        "render_file": "interior_01_sanh_a_lobby.png",
    },
    {
        "id": "Interior_02_SanhB_Pilotis_Cycles",
        "type": "PERSP",
        "location": [85.5, 73.0, 2.25],
        "target": [72.5, 83.0, 1.65],
        "lens_mm": 20.0,
        "resolution": [1280, 800],
        "render_file": "interior_02_sanh_b_pilotis.png",
    },
    {
        "id": "Interior_03_CanteenC_Hall_Cycles",
        "type": "PERSP",
        "location": [128.5, 34.5, 2.45],
        "target": [136.5, 52.0, 2.1],
        "lens_mm": 19.5,
        "resolution": [1280, 800],
        "render_file": "interior_03_canteen_c_hall.png",
    },
    {
        "id": "Interior_04_GymTDTT_Arena_Cycles",
        "type": "PERSP",
        "location": [130.5, 118.2, 2.8],
        "target": [146.5, 130.0, 3.0],
        "lens_mm": 21.0,
        "resolution": [1280, 800],
        "render_file": "interior_04_gym_tdtt_arena.png",
    },
]


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0


def get_or_create_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def _camera_rotation_towards(loc: Vector, target: Vector) -> Euler:
    direction = target - loc
    if abs(direction.x) < 1e-4 and abs(direction.y) < 1e-4:
        return Euler((0.0, 0.0, 0.0), "XYZ")
    return direction.to_track_quat("-Z", "Y").to_euler()


def _create_camera(c_spec: dict[str, Any], col: bpy.types.Collection) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new(c_spec["id"])
    cam_data.type = c_spec["type"]
    cam_data.clip_start = 0.5
    cam_data.clip_end = 1000.0
    if c_spec["type"] == "ORTHO":
        cam_data.ortho_scale = float(c_spec["ortho_scale"])
    else:
        cam_data.lens = float(c_spec.get("lens_mm", 35.0))

    cam_obj = bpy.data.objects.new(c_spec["id"], cam_data)
    loc = Vector(c_spec["location"])
    cam_obj.location = loc
    cam_obj.rotation_euler = _camera_rotation_towards(loc, Vector(c_spec["target"]))
    col.objects.link(cam_obj)
    return cam_obj


def setup_cameras_and_lighting(
    spec: dict[str, Any],
    cols: dict[str, bpy.types.Collection],
) -> tuple[list[tuple[bpy.types.Object, dict[str, Any]]], list[tuple[bpy.types.Object, dict[str, Any]]]]:
    col = cols["99_Cameras_Lighting"]
    setup_saigon_lighting(bpy.context.scene, col)

    all_cam_specs = list(spec.get("cameras", []))
    existing_ids = {c["id"] for c in all_cam_specs}
    for extra in EXTRA_INSPECTION_CAMERAS:
        if extra["id"] not in existing_ids:
            all_cam_specs.append(extra)

    inspection_cams = [(_create_camera(c_spec, col), c_spec) for c_spec in all_cam_specs]
    hero_cams = [(_create_camera(c_spec, col), c_spec) for c_spec in HERO_CYCLES_CAMERAS]
    bpy.context.scene.camera = inspection_cams[1][0]
    return inspection_cams, hero_cams


def _compact_obj_file(obj_path: Path) -> None:
    tmp_path = obj_path.with_suffix(".obj.tmp")

    def fmt(tok: str) -> str:
        v = round(float(tok), 3)
        if v == 0.0:
            return "0"
        s = f"{v:.3f}".rstrip("0").rstrip(".")
        return "0" if s == "-0" else s

    vt_map: dict[str, int] = {}
    vn_map: dict[str, int] = {}
    vt_remap: list[int] = [0]
    vn_remap: list[int] = [0]
    vt_lines: list[str] = []
    vn_lines: list[str] = []

    with obj_path.open("r", encoding="utf-8") as fin:
        for line in fin:
            if line.startswith("vt "):
                key = " ".join(fmt(p) for p in line.split()[1:])
                idx = vt_map.get(key)
                if idx is None:
                    idx = len(vt_lines) + 1
                    vt_map[key] = idx
                    vt_lines.append(f"vt {key}\n")
                vt_remap.append(idx)
            elif line.startswith("vn "):
                key = " ".join(fmt(p) for p in line.split()[1:])
                idx = vn_map.get(key)
                if idx is None:
                    idx = len(vn_lines) + 1
                    vn_map[key] = idx
                    vn_lines.append(f"vn {key}\n")
                vn_remap.append(idx)

    with obj_path.open("r", encoding="utf-8") as fin, tmp_path.open("w", encoding="utf-8") as fout:
        emitted = False
        for line in fin:
            if line.startswith(("vt ", "vn ")):
                continue
            if not emitted and line.startswith("o "):
                fout.writelines(vt_lines)
                fout.writelines(vn_lines)
                emitted = True
            if line.startswith("v "):
                fout.write("v " + " ".join(fmt(p) for p in line.split()[1:]) + "\n")
            elif line.startswith("f "):
                out_toks = ["f"]
                for tok in line.split()[1:]:
                    sp = tok.split("/")
                    vi = sp[0]
                    ti = str(vt_remap[int(sp[1])]) if len(sp) > 1 and sp[1] else ""
                    ni = str(vn_remap[int(sp[2])]) if len(sp) > 2 and sp[2] else ""
                    out_toks.append(f"{vi}/{ti}/{ni}" if ni else (f"{vi}/{ti}" if ti else vi))
                fout.write(" ".join(out_toks) + "\n")
            else:
                fout.write(line)
    tmp_path.replace(obj_path)


def export_models_and_inventory(
    cols: dict[str, bpy.types.Collection],
    assets: AssetLibrary,
) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    blend_path = MODELS_DIR / "hcmue_campus_3d.blend"
    glb_path = MODELS_DIR / "hcmue_campus_3d.glb"
    fbx_path = MODELS_DIR / "hcmue_campus_3d.fbx"
    obj_path = MODELS_DIR / "hcmue_campus_3d.obj"

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"SAVED_BLEND: {blend_path}")

    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        export_cameras=True,
        export_lights=True,
        export_materials="EXPORT",
        export_yup=True,
        export_image_format="AUTO",
    )
    print(f"EXPORTED_GLB: {glb_path}")

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=False,
        apply_unit_scale=True,
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
    )
    print(f"EXPORTED_FBX: {fbx_path}")

    bpy.ops.wm.obj_export(
        filepath=str(obj_path),
        export_materials=True,
        forward_axis="Y",
        up_axis="Z",
    )
    _compact_obj_file(obj_path)
    print(f"EXPORTED_OBJ: {obj_path}")

    inv: dict[str, Any] = {
        "collections": {},
        "total_mesh_objects": 0,
        "unique_mesh_datablocks": len(bpy.data.meshes),
        "uv_mesh_count": 0,
        "uv_coverage_pct": 0.0,
        "textured_material_count": 0,
        "packed_image_count": 0,
        "asset_library_stats": assets.stats(),
        "glb_size_mb": round(glb_path.stat().st_size / (1024 * 1024), 2),
        "render_engine_primary": "BLENDER_EEVEE",
        "hero_cycles_renders": [c["render_file"] for c in HERO_CYCLES_CAMERAS],
        "total_vertices": 0,
        "total_polygons": 0,
        "bounds_m": {},
    }

    for mat in bpy.data.materials:
        if mat.node_tree and any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes):
            inv["textured_material_count"] += 1
    inv["packed_image_count"] = sum(1 for img in bpy.data.images if img.packed_file is not None)

    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for cname, col in cols.items():
        c_objs = []
        for obj in col.objects:
            if obj.type != "MESH":
                continue
            inv["total_mesh_objects"] += 1
            if len(obj.data.uv_layers) > 0:
                inv["uv_mesh_count"] += 1
            inv["total_vertices"] += len(obj.data.vertices)
            inv["total_polygons"] += len(obj.data.polygons)
            corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            bx0 = min(c.x for c in corners)
            bx1 = max(c.x for c in corners)
            by0 = min(c.y for c in corners)
            by1 = max(c.y for c in corners)
            bz0 = min(c.z for c in corners)
            bz1 = max(c.z for c in corners)
            if cname != "00_Terrain_Roads_Context":
                min_v.x = min(min_v.x, bx0)
                min_v.y = min(min_v.y, by0)
                min_v.z = min(min_v.z, bz0)
                max_v.x = max(max_v.x, bx1)
                max_v.y = max(max_v.y, by1)
                max_v.z = max(max_v.z, bz1)
            c_objs.append({
                "name": obj.name,
                "verts": len(obj.data.vertices),
                "polys": len(obj.data.polygons),
                "bbox_m": [round(bx0, 2), round(by0, 2), round(bz0, 2), round(bx1, 2), round(by1, 2), round(bz1, 2)],
            })
        inv["collections"][cname] = {"mesh_count": len(c_objs), "objects": c_objs}

    if inv["total_mesh_objects"] > 0:
        inv["uv_coverage_pct"] = round(100.0 * inv["uv_mesh_count"] / inv["total_mesh_objects"], 2)

    inv["bounds_m"] = {
        "xMin": round(min_v.x, 2),
        "xMax": round(max_v.x, 2),
        "yMin": round(min_v.y, 2),
        "yMax": round(max_v.y, 2),
        "zMin": round(min_v.z, 2),
        "zMax": round(max_v.z, 2),
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    inv_path = DATA_DIR / "scene_inventory.json"
    inv_path.write_text(json.dumps(inv, indent=2) + "\n", encoding="utf-8")
    print(
        f"WROTE_INVENTORY: {inv_path} (meshes={inv['total_mesh_objects']}, "
        f"unique_meshes={inv['unique_mesh_datablocks']}, uv_pct={inv['uv_coverage_pct']}, "
        f"packed_imgs={inv['packed_image_count']}, glb_mb={inv['glb_size_mb']}, "
        f"verts={inv['total_vertices']}, polys={inv['total_polygons']})"
    )


def render_views(
    inspection_cams: list[tuple[bpy.types.Object, dict[str, Any]]],
    hero_cams: list[tuple[bpy.types.Object, dict[str, Any]]],
) -> None:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100

    configure_eevee(scene)
    for cam_obj, c_spec in inspection_cams:
        t0 = time.time()
        scene.camera = cam_obj
        scene.render.resolution_x = int(c_spec["resolution"][0])
        scene.render.resolution_y = int(c_spec["resolution"][1])
        out_file = RENDERS_DIR / c_spec["render_file"]
        scene.render.filepath = str(out_file)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_EEVEE: {out_file.name} ({time.time() - t0:.2f}s)")

    configure_cycles(scene, samples=32)
    for cam_obj, c_spec in hero_cams:
        t0 = time.time()
        scene.camera = cam_obj
        scene.render.resolution_x = int(c_spec["resolution"][0])
        scene.render.resolution_y = int(c_spec["resolution"][1])
        out_file = RENDERS_DIR / c_spec["render_file"]
        scene.render.filepath = str(out_file)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_CYCLES: {out_file.name} ({time.time() - t0:.2f}s)")

    configure_eevee(scene)


def main() -> None:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    clear_scene()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    collection_names = [
        "00_Terrain_Roads_Context",
        "01_Zone1_Gate_BlockA",
        "02_Zone2_Parking_BlockB_BlockC",
        "03_Zone3_Gym_Gate221",
        "04_Zone4_LibraryG_HallD",
        "05_Zone5_North_BlockH_CourtM",
        "06_Zone6_THTH_BlockI_J",
        "07_Trees_Props_Perimeter",
        "99_Cameras_Lighting",
    ]
    cols = {name: get_or_create_collection(name) for name in collection_names}
    tex_paths = generate_all_textures()
    mats = build_pbr_materials(spec["materials"], tex_paths=tex_paths)
    assets = AssetLibrary(mats)
    buildings = {b["id"]: b for b in spec["buildings"]}

    zone0_terrain_foliage_props.build(spec, buildings, cols, mats, assets=assets)
    zone1_gate_block_a.build(spec, buildings, cols, mats, assets=assets)
    zone2_parking_b_c.build(spec, buildings, cols, mats, assets=assets)
    zone3_gym_nvc.build(spec, buildings, cols, mats, assets=assets)
    zone4_library_g_d.build(spec, buildings, cols, mats, assets=assets)
    zone5_block_h_san_m.build(spec, buildings, cols, mats, assets=assets)
    zone6_thth_ij.build(spec, buildings, cols, mats, assets=assets)
    inspection_cams, hero_cams = setup_cameras_and_lighting(spec, cols)

    export_models_and_inventory(cols, assets)
    render_views(inspection_cams, hero_cams)
    print("BLENDER_BUILD_COMPLETE=OK")


if __name__ == "__main__":
    main()
