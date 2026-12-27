#!/usr/bin/env python3
"""Modular Blender 5.2+ bpy orchestrator for the 1:1 HCMUE 3D Campus (3.06 ha).

Reads data/hcmue_campus_3d_spec.json, invokes the 7 zone builders in
scripts/zones/, saves models/hcmue_campus_3d.blend, exports .glb/.fbx/.obj+.mtl,
writes data/scene_inventory.json, and renders 10 architectural inspection views.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import bpy
from mathutils import Euler, Vector

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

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
        "location": [76.5, -18.0, 14.0],
        "target": [76.5, 22.0, 10.0],
        "lens_mm": 28.0,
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
        "location": [112.0, 88.0, 32.0],
        "target": [68.0, 128.0, 14.0],
        "lens_mm": 26.0,
        "resolution": [1600, 1000],
        "render_file": "09_library_g_baobab_hall_d.png",
    },
    {
        "id": "Cam_10_SanM_THTH_Colonial_IJ",
        "type": "PERSP",
        "location": [68.0, 188.0, 34.0],
        "target": [26.0, 240.0, 8.0],
        "lens_mm": 26.0,
        "resolution": [1600, 1000],
        "render_file": "10_san_m_thth_colonial_ij.png",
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


def build_materials(mat_specs: dict[str, dict[str, Any]]) -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}
    for name, cfg in mat_specs.items():
        mat = bpy.data.materials.new(name=name)
        rgba = cfg["rgba"]
        mat.diffuse_color = (rgba[0], rgba[1], rgba[2], rgba[3])
        mat.roughness = float(cfg.get("roughness", 0.75))
        mat.metallic = float(cfg.get("metallic", 0.0))
        if mat.node_tree:
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
                bsdf.inputs["Roughness"].default_value = float(cfg.get("roughness", 0.75))
                bsdf.inputs["Metallic"].default_value = float(cfg.get("metallic", 0.0))
                bsdf.inputs["Alpha"].default_value = float(rgba[3])
        mats[name] = mat
    return mats


def _camera_rotation_towards(loc: Vector, target: Vector) -> Euler:
    direction = target - loc
    if abs(direction.x) < 1e-4 and abs(direction.y) < 1e-4:
        return Euler((0.0, 0.0, 0.0), "XYZ")
    return direction.to_track_quat("-Z", "Y").to_euler()


def setup_cameras_and_lighting(spec: dict[str, Any], cols: dict[str, bpy.types.Collection]) -> list[tuple[bpy.types.Object, dict[str, Any]]]:
    col = cols["99_Cameras_Lighting"]

    sun_data = bpy.data.lights.new(name="Sun_Saigon_Morning", type="SUN")
    sun_data.energy = 3.4
    sun_data.angle = math.radians(1.5)
    sun_obj = bpy.data.objects.new("Sun_Saigon_Morning", sun_data)
    sun_obj.location = (180.0, -60.0, 140.0)
    sun_obj.rotation_euler = Euler((math.radians(48.0), math.radians(18.0), math.radians(-32.0)), "XYZ")
    col.objects.link(sun_obj)

    world = bpy.data.worlds.new("HCMUE_Sky")
    world.color = (0.86, 0.91, 0.96)
    bpy.context.scene.world = world
    if world.node_tree:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.86, 0.91, 0.96, 1.0)
            bg.inputs["Strength"].default_value = 0.95

    all_cam_specs = list(spec.get("cameras", []))
    existing_ids = {c["id"] for c in all_cam_specs}
    for extra in EXTRA_INSPECTION_CAMERAS:
        if extra["id"] not in existing_ids:
            all_cam_specs.append(extra)

    created_cams: list[tuple[bpy.types.Object, dict[str, Any]]] = []
    for c_spec in all_cam_specs:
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
        created_cams.append((cam_obj, c_spec))

    bpy.context.scene.camera = created_cams[1][0]
    return created_cams


def export_models_and_inventory(cols: dict[str, bpy.types.Collection]) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    blend_path = MODELS_DIR / "hcmue_campus_3d.blend"
    glb_path = MODELS_DIR / "hcmue_campus_3d.glb"
    fbx_path = MODELS_DIR / "hcmue_campus_3d.fbx"
    obj_path = MODELS_DIR / "hcmue_campus_3d.obj"

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"SAVED_BLEND: {blend_path}")

    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        export_cameras=True,
        export_lights=True,
        export_materials="EXPORT",
        export_yup=True,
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
    print(f"EXPORTED_OBJ: {obj_path}")

    inv: dict[str, Any] = {"collections": {}, "total_mesh_objects": 0, "total_vertices": 0, "total_polygons": 0, "bounds_m": {}}
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for cname, col in cols.items():
        c_objs = []
        for obj in col.objects:
            if obj.type != "MESH":
                continue
            inv["total_mesh_objects"] += 1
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
    print(f"WROTE_INVENTORY: {inv_path} (meshes={inv['total_mesh_objects']}, verts={inv['total_vertices']}, polys={inv['total_polygons']})")


def render_inspection_views(cameras: list[tuple[bpy.types.Object, dict[str, Any]]]) -> None:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "outdoor.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.36
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.show_object_outline = True
    scene.display.shading.object_outline_color = (0.10, 0.12, 0.16)
    scene.display.light_direction = Vector((0.55, -0.45, 0.70)).normalized()
    scene.view_settings.exposure = 0.72
    scene.view_settings.gamma = 1.05
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100

    for cam_obj, c_spec in cameras:
        scene.camera = cam_obj
        scene.render.resolution_x = int(c_spec["resolution"][0])
        scene.render.resolution_y = int(c_spec["resolution"][1])
        out_file = RENDERS_DIR / c_spec["render_file"]
        scene.render.filepath = str(out_file)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED: {out_file}")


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
    mats = build_materials(spec["materials"])
    buildings = {b["id"]: b for b in spec["buildings"]}

    zone0_terrain_foliage_props.build(spec, buildings, cols, mats)
    zone1_gate_block_a.build(spec, buildings, cols, mats)
    zone2_parking_b_c.build(spec, buildings, cols, mats)
    zone3_gym_nvc.build(spec, buildings, cols, mats)
    zone4_library_g_d.build(spec, buildings, cols, mats)
    zone5_block_h_san_m.build(spec, buildings, cols, mats)
    zone6_thth_ij.build(spec, buildings, cols, mats)
    cameras = setup_cameras_and_lighting(spec, cols)

    export_models_and_inventory(cols)
    render_inspection_views(cameras)
    print("BLENDER_BUILD_COMPLETE=OK")


if __name__ == "__main__":
    main()
