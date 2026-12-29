#!/usr/bin/env python3
"""Shared Blender 5.2+ architectural geometry primitives for HCMUE 1:1 3D zone builders."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy
from mathutils import Euler, Vector


def apply_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 1.0) -> None:
    scale = max(1e-4, float(uv_scale))
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= 0.7:
                loop[uv_layer].uv = (co.x / scale, co.y / scale)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y / scale, co.z / scale)
            else:
                loop[uv_layer].uv = (co.x / scale, co.z / scale)


def link_mesh_obj(
    name: str,
    bm: bmesh.types.BMesh,
    collection: bpy.types.Collection,
    materials: list[bpy.types.Material],
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.loops.layers.uv.active is None:
        apply_box_uv(bm, uv_scale=1.0)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in materials:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def add_uv_quad(
    name: str,
    center_xyz: tuple[float, float, float],
    width: float,
    height: float,
    yaw_deg: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    pitch_deg: float = 0.0,
    double_sided: bool = False,
) -> bpy.types.Object:
    hw = width * 0.5
    hh = height * 0.5
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    front_coords = [(-hw, 0.0, -hh), (hw, 0.0, -hh), (hw, 0.0, hh), (-hw, 0.0, hh)]
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    f_verts = [bm.verts.new(c) for c in front_coords]
    f_face = bm.faces.new(f_verts)
    for loop, uv in zip(f_face.loops, uvs):
        loop[uv_layer].uv = uv

    if double_sided:
        back_coords = [(hw, 0.012, -hh), (-hw, 0.012, -hh), (-hw, 0.012, hh), (hw, 0.012, hh)]
        b_verts = [bm.verts.new(c) for c in back_coords]
        b_face = bm.faces.new(b_verts)
        for loop, uv in zip(b_face.loops, uvs):
            loop[uv_layer].uv = uv

    rot_m = Euler((math.radians(pitch_deg), 0.0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center_xyz, verts=bm.verts)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def ensure_ccw_polygon_2d(pts: list[list[float]]) -> list[tuple[float, float]]:
    cleaned: list[tuple[float, float]] = []
    for p in pts:
        pt = (float(p[0]), float(p[1]))
        if not cleaned or (abs(pt[0] - cleaned[-1][0]) > 1e-4 or abs(pt[1] - cleaned[-1][1]) > 1e-4):
            cleaned.append(pt)
    if len(cleaned) > 2 and abs(cleaned[0][0] - cleaned[-1][0]) < 1e-4 and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-4:
        cleaned.pop()
    area2 = 0.0
    n = len(cleaned)
    for i in range(n):
        x0, y0 = cleaned[i]
        x1, y1 = cleaned[(i + 1) % n]
        area2 += x0 * y1 - x1 * y0
    if area2 < 0.0:
        cleaned.reverse()
    return cleaned


def add_extruded_polygon(
    name: str,
    polygon_xy: list[list[float]],
    z_min: float,
    z_max: float,
    collection: bpy.types.Collection,
    wall_mat: bpy.types.Material,
    roof_mat: bpy.types.Material | None = None,
) -> bpy.types.Object:
    pts = ensure_ccw_polygon_2d(polygon_xy)
    bm = bmesh.new()
    bot_verts = [bm.verts.new((x, y, z_min)) for x, y in pts]
    top_verts = [bm.verts.new((x, y, z_max)) for x, y in pts]
    n = len(pts)

    mats = [wall_mat]
    roof_idx = 0
    if roof_mat is not None and roof_mat != wall_mat:
        mats.append(roof_mat)
        roof_idx = 1

    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]))
        f.material_index = 0
    try:
        f_bot = bm.faces.new(list(reversed(bot_verts)))
        f_bot.material_index = 0
    except ValueError:
        pass
    try:
        f_top = bm.faces.new(top_verts)
        f_top.material_index = roof_idx
    except ValueError:
        pass
    return link_mesh_obj(name, bm, collection, mats)


def add_box(
    name: str,
    center_xy: tuple[float, float],
    size_xyz: tuple[float, float, float],
    z_min: float,
    collection: bpy.types.Collection,
    wall_mat: bpy.types.Material,
    roof_mat: bpy.types.Material | None = None,
    rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    sx, sy, sz = size_xyz
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if any(abs(a) > 1e-5 for a in rot_xyz_deg):
        rot_m = Euler([math.radians(a) for a in rot_xyz_deg], "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)
    bmesh.ops.translate(bm, vec=(center_xy[0], center_xy[1], z_min + sz * 0.5), verts=bm.verts)

    mats = [wall_mat]
    if roof_mat is not None and roof_mat != wall_mat:
        mats.append(roof_mat)
        for f in bm.faces:
            if f.normal.z > 0.7:
                f.material_index = 1
    return link_mesh_obj(name, bm, collection, mats)


def add_bounds_box(
    name: str,
    bounds: dict[str, float],
    height_z: float,
    z_min: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    return add_box(
        name,
        ((bounds["xMin"] + bounds["xMax"]) * 0.5, (bounds["yMin"] + bounds["yMax"]) * 0.5),
        (bounds["xMax"] - bounds["xMin"], bounds["yMax"] - bounds["yMin"], height_z),
        z_min,
        collection,
        mat,
    )


def add_curved_prism(
    name: str,
    center_xy: tuple[float, float],
    rx: float,
    ry: float,
    z_min: float,
    z_max: float,
    angle_start_deg: float,
    angle_end_deg: float,
    segments: int,
    collection: bpy.types.Collection,
    wall_mat: bpy.types.Material,
    roof_mat: bpy.types.Material | None = None,
    include_center: bool = True,
) -> bpy.types.Object:
    cx, cy = center_xy
    pts: list[list[float]] = []
    if include_center and abs(angle_end_deg - angle_start_deg) < 359.0:
        pts.append([cx, cy])
    for i in range(segments + 1):
        ang = math.radians(angle_start_deg + (angle_end_deg - angle_start_deg) * (i / segments))
        pts.append([cx + rx * math.cos(ang), cy + ry * math.sin(ang)])
    return add_extruded_polygon(name, pts, z_min, z_max, collection, wall_mat, roof_mat)


def add_cylinder(
    name: str,
    center_xy: tuple[float, float],
    radius: float,
    z_min: float,
    z_max: float,
    segments: int,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    top_radius: float | None = None,
) -> bpy.types.Object:
    bm = bmesh.new()
    h = z_max - z_min
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius if top_radius is None else top_radius,
        depth=h,
    )
    bmesh.ops.translate(bm, vec=(center_xy[0], center_xy[1], z_min + h * 0.5), verts=bm.verts)
    return link_mesh_obj(name, bm, collection, [mat])


def add_classical_column(
    name: str,
    center_xy: tuple[float, float],
    radius: float,
    z_min: float,
    z_max: float,
    collection: bpy.types.Collection,
    shaft_mat: bpy.types.Material,
    base_mat: bpy.types.Material | None = None,
) -> None:
    bm_mat = base_mat or shaft_mat
    h = z_max - z_min
    plinth_h = min(0.68, h * 0.055)
    torus_h = min(0.38, h * 0.032)
    base_h = plinth_h + torus_h
    cap_h = min(0.72, h * 0.06)
    add_box(f"{name}_plinth", center_xy, (radius * 2.75, radius * 2.75, plinth_h * 0.72), z_min, collection, bm_mat)
    add_box(f"{name}_plinth_step", center_xy, (radius * 2.45, radius * 2.45, plinth_h * 0.28), z_min + plinth_h * 0.72, collection, bm_mat)
    add_cylinder(f"{name}_torus_lo", center_xy, radius * 1.24, z_min + plinth_h, z_min + plinth_h + torus_h * 0.55, 20, collection, shaft_mat, radius * 1.12)
    add_cylinder(f"{name}_torus_hi", center_xy, radius * 1.12, z_min + plinth_h + torus_h * 0.55, z_min + base_h, 20, collection, shaft_mat, radius * 1.02)
    add_cylinder(f"{name}_shaft", center_xy, radius, z_min + base_h, z_max - cap_h, 24, collection, shaft_mat, radius * 0.93)
    add_cylinder(f"{name}_necking", center_xy, radius * 0.95, z_max - cap_h, z_max - cap_h * 0.80, 20, collection, shaft_mat, radius * 1.05)
    add_cylinder(f"{name}_echinus", center_xy, radius * 0.98, z_max - cap_h * 0.80, z_max - cap_h * 0.32, 20, collection, shaft_mat, radius * 1.32)
    add_box(f"{name}_abacus", center_xy, (radius * 2.8, radius * 2.8, cap_h * 0.32), z_max - cap_h * 0.32, collection, shaft_mat)


def add_semicircular_arch_band(
    name: str,
    cx: float,
    cy: float,
    z_spring: float,
    r_in: float,
    r_out: float,
    depth_y: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    segments: int = 24,
) -> bpy.types.Object:
    bm = bmesh.new()
    y0, y1 = cy - depth_y * 0.5, cy + depth_y * 0.5
    inner_f, inner_b, outer_f, outer_b = [], [], [], []
    for i in range(segments + 1):
        a = math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        inner_f.append(bm.verts.new((cx + ca * r_in, y0, z_spring + sa * r_in)))
        inner_b.append(bm.verts.new((cx + ca * r_in, y1, z_spring + sa * r_in)))
        outer_f.append(bm.verts.new((cx + ca * r_out, y0, z_spring + sa * r_out)))
        outer_b.append(bm.verts.new((cx + ca * r_out, y1, z_spring + sa * r_out)))
    for i in range(segments):
        bm.faces.new((outer_f[i], outer_f[i + 1], inner_f[i + 1], inner_f[i]))
        bm.faces.new((inner_b[i], inner_b[i + 1], outer_b[i + 1], outer_b[i]))
        bm.faces.new((outer_f[i], outer_b[i], outer_b[i + 1], outer_f[i + 1]))
        bm.faces.new((inner_f[i + 1], inner_b[i + 1], inner_b[i], inner_f[i]))
    bm.faces.new((inner_f[0], inner_b[0], outer_b[0], outer_f[0]))
    bm.faces.new((outer_f[-1], outer_b[-1], inner_b[-1], inner_f[-1]))
    return link_mesh_obj(name, bm, collection, [mat])


def add_semicircular_disc_y(
    name: str,
    cx: float,
    cy: float,
    z_spring: float,
    radius: float,
    depth_y: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    segments: int = 24,
) -> bpy.types.Object:
    bm = bmesh.new()
    y0, y1 = cy - depth_y * 0.5, cy + depth_y * 0.5
    front = [bm.verts.new((cx + math.cos(math.pi * i / segments) * radius, y0, z_spring + math.sin(math.pi * i / segments) * radius)) for i in range(segments + 1)]
    back = [bm.verts.new((cx + math.cos(math.pi * i / segments) * radius, y1, z_spring + math.sin(math.pi * i / segments) * radius)) for i in range(segments + 1)]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(front)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], back[i], back[j], front[j]))
    return link_mesh_obj(name, bm, collection, [mat])


def add_arched_glass_portal(
    name: str,
    cx: float,
    cy: float,
    width: float,
    z_bot: float,
    z_spring: float,
    collection: bpy.types.Collection,
    glass_mat: bpy.types.Material,
    mull_mat: bpy.types.Material,
    trim_mat: bpy.types.Material,
    segments: int = 20,
    radial_spokes: int = 5,
    transom_zs: list[float] | None = None,
    has_double_door: bool = False,
    y_wall_front: float | None = None,
) -> None:
    r = width * 0.5
    rect_h = z_spring - z_bot
    wf = (cy - 0.30) if y_wall_front is None else y_wall_front
    add_box(f"{name}_GlassRect", (cx, cy + 0.04), (width, 0.08, rect_h), z_bot, collection, glass_mat)
    add_semicircular_disc_y(f"{name}_GlassArch", cx, cy + 0.04, z_spring, r, 0.08, collection, glass_mat, segments=segments)
    add_semicircular_arch_band(f"{name}_ArchTrim", cx, wf - 0.02, z_spring, r - 0.04, r + 0.30, 0.36, collection, trim_mat, segments=segments)
    add_semicircular_arch_band(f"{name}_ArchTrimOuter", cx, wf - 0.14, z_spring, r + 0.24, r + 0.44, 0.22, collection, trim_mat, segments=segments)
    add_semicircular_arch_band(f"{name}_FanRing", cx, cy - 0.02, z_spring, r * 0.46, r * 0.53, 0.12, collection, mull_mat, segments=segments)

    trim_boxes = [
        ((cx - r - 0.14, wf - 0.02, z_bot + rect_h * 0.5), (0.32, 0.36, rect_h), (0, 0, 0)),
        ((cx + r + 0.14, wf - 0.02, z_bot + rect_h * 0.5), (0.32, 0.36, rect_h), (0, 0, 0)),
        ((cx - r - 0.24, wf - 0.10, z_spring), (0.54, 0.34, 0.22), (0, 0, 0)),
        ((cx + r + 0.24, wf - 0.10, z_spring), (0.54, 0.34, 0.22), (0, 0, 0)),
    ]
    add_batched_boxes(f"{name}_Jambs", trim_boxes, collection, trim_mat)

    mulls = [
        ((cx, cy - 0.02, z_spring), (width + 0.08, 0.14, 0.12), (0, 0, 0)),
        ((cx - r + 0.04, cy - 0.02, z_bot + rect_h * 0.5), (0.10, 0.12, rect_h), (0, 0, 0)),
        ((cx + r - 0.04, cy - 0.02, z_bot + rect_h * 0.5), (0.10, 0.12, rect_h), (0, 0, 0)),
    ]
    n_cols = 3 if width >= 5.0 else 2
    for i in range(1, n_cols):
        mx = cx - r + width * i / n_cols
        mulls.append(((mx, cy - 0.02, z_bot + rect_h * 0.5), (0.09, 0.12, rect_h), (0, 0, 0)))
    for tz in (transom_zs or []):
        if z_bot + 0.3 < tz < z_spring - 0.2:
            mulls.append(((cx, cy - 0.02, tz), (width, 0.12, 0.10), (0, 0, 0)))
    for k in range(1, radial_spokes + 1):
        ang = math.pi * k / (radial_spokes + 1)
        lx = cx + math.cos(ang) * (r * 0.5)
        lz = z_spring + math.sin(ang) * (r * 0.5)
        mulls.append(((lx, cy - 0.02, lz), (r, 0.10, 0.08), (0.0, -math.degrees(ang), 0.0)))
    if has_double_door:
        door_h = 2.65
        mulls.append(((cx, cy - 0.05, z_bot + door_h), (width * 0.52, 0.16, 0.12), (0, 0, 0)))
        mulls.append(((cx, cy - 0.05, z_bot + door_h * 0.5), (0.08, 0.14, door_h), (0, 0, 0)))
        for sgn in (-1.0, 1.0):
            mulls.append(((cx + sgn * 0.16, cy - 0.11, z_bot + 1.15), (0.04, 0.08, 0.65), (0, 0, 0)))
    add_batched_boxes(f"{name}_Mullions", mulls, collection, mull_mat)


def add_3d_text_mesh(
    name: str,
    text: str,
    center_xyz: tuple[float, float, float],
    target_width: float,
    extrude_depth: float,
    bevel_depth: float,
    font_path: str,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name=f"{name}_curve", type="FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = 1.0
    curve.space_character = 1.04
    curve.extrude = extrude_depth * 0.5
    curve.bevel_depth = bevel_depth
    curve.bevel_resolution = 1
    curve.resolution_u = 3
    try:
        curve.font = bpy.data.fonts.load(font_path, check_existing=True)
    except RuntimeError:
        pass

    tmp_obj = bpy.data.objects.new(f"{name}_tmp", curve)
    collection.objects.link(tmp_obj)
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = tmp_obj.evaluated_get(deps)
    tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)

    bm = bmesh.new()
    bm.from_mesh(tmp_mesh)
    bpy.data.meshes.remove(tmp_mesh)
    bpy.data.objects.remove(tmp_obj, do_unlink=True)
    bpy.data.curves.remove(curve, do_unlink=True)

    if len(bm.verts) > 0:
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        raw_w = max(1e-3, max(xs) - min(xs))
        cx0 = 0.5 * (min(xs) + max(xs))
        cy0 = 0.5 * (min(ys) + max(ys))
        cz0 = 0.5 * (min(zs) + max(zs))
        scale = target_width / raw_w
        bmesh.ops.translate(bm, vec=(-cx0, -cy0, -cz0), verts=bm.verts)
        bmesh.ops.scale(bm, vec=(scale, scale, 1.0), verts=bm.verts)
        rot_m = Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)
        bmesh.ops.translate(bm, vec=center_xyz, verts=bm.verts)
    return link_mesh_obj(name, bm, collection, [mat])


def add_sloped_ramp(
    name: str,
    x_center: float,
    width_x: float,
    y_start: float,
    y_end: float,
    z_start: float,
    z_end: float,
    thickness: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    x0 = x_center - width_x * 0.5
    x1 = x_center + width_x * 0.5
    bm = bmesh.new()
    v0 = bm.verts.new((x0, y_start, max(0.0, z_start - thickness)))
    v1 = bm.verts.new((x1, y_start, max(0.0, z_start - thickness)))
    v2 = bm.verts.new((x1, y_end, max(0.0, z_end - thickness)))
    v3 = bm.verts.new((x0, y_end, max(0.0, z_end - thickness)))
    v4 = bm.verts.new((x0, y_start, z_start))
    v5 = bm.verts.new((x1, y_start, z_start))
    v6 = bm.verts.new((x1, y_end, z_end))
    v7 = bm.verts.new((x0, y_end, z_end))
    for fv in ((v4, v5, v6, v7), (v3, v2, v1, v0), (v0, v1, v5, v4), (v1, v2, v6, v5), (v2, v3, v7, v6), (v3, v0, v4, v7)):
        try:
            bm.faces.new(fv)
        except ValueError:
            pass
    return link_mesh_obj(name, bm, collection, [mat])


def add_stepped_stair_flight(
    name: str,
    x_center: float,
    width_x: float,
    y_start: float,
    y_end: float,
    z_start: float,
    z_end: float,
    num_steps: int,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    solid_base: bool = True,
) -> bpy.types.Object:
    bm = bmesh.new()
    x0 = x_center - width_x * 0.5
    x1 = x_center + width_x * 0.5
    dy = (y_end - y_start) / num_steps
    dz = (z_end - z_start) / num_steps
    for i in range(num_steps):
        ys = y_start + i * dy
        ye = y_start + (i + 1) * dy
        zt = z_start + (i + 1) * dz
        zb = z_start if solid_base else max(z_start, zt - abs(dz) * 1.4 - 0.12)
        if ye < ys:
            ys, ye = ye, ys
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        bmesh.ops.scale(bm, vec=(x1 - x0, ye - ys + 0.01, max(0.05, zt - zb)), verts=verts)
        bmesh.ops.translate(bm, vec=(x_center, (ys + ye) * 0.5, (zb + zt) * 0.5), verts=verts)
    return link_mesh_obj(name, bm, collection, [mat])


def add_pitched_roof_from_polygon(
    name: str,
    polygon_xy: list[list[float]],
    z_eave: float,
    z_ridge: float,
    collection: bpy.types.Collection,
    roof_mat: bpy.types.Material,
    hip_inset_ratio: float = 0.22,
    overhang_m: float = 0.0,
) -> bpy.types.Object:
    pts = ensure_ccw_polygon_2d(polygon_xy)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    if overhang_m > 1e-4:
        expanded = []
        for x, y in pts:
            vx, vy = x - cx, y - cy
            d_len = math.hypot(vx, vy) or 1.0
            expanded.append((x + vx / d_len * overhang_m, y + vy / d_len * overhang_m))
        pts = expanded
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
    w = max(xs) - min(xs)
    d = max(ys) - min(ys)

    bm = bmesh.new()
    eave_verts = [bm.verts.new((x, y, z_eave)) for x, y in pts]
    if w >= d:
        half_len = max(0.5, (w - d * hip_inset_ratio * 2.0) * 0.5)
        ridge_pts = [bm.verts.new((cx - half_len, cy, z_ridge)), bm.verts.new((cx + half_len, cy, z_ridge))]
    else:
        half_len = max(0.5, (d - w * hip_inset_ratio * 2.0) * 0.5)
        ridge_pts = [bm.verts.new((cx, cy - half_len, z_ridge)), bm.verts.new((cx, cy + half_len, z_ridge))]

    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        mx = (pts[i][0] + pts[j][0]) * 0.5
        my = (pts[i][1] + pts[j][1]) * 0.5
        d0 = (mx - ridge_pts[0].co.x) ** 2 + (my - ridge_pts[0].co.y) ** 2
        d1 = (mx - ridge_pts[1].co.x) ** 2 + (my - ridge_pts[1].co.y) ** 2
        p_i_0 = ((pts[i][0] - ridge_pts[0].co.x) ** 2 + (pts[i][1] - ridge_pts[0].co.y) ** 2) <= (
            (pts[i][0] - ridge_pts[1].co.x) ** 2 + (pts[i][1] - ridge_pts[1].co.y) ** 2
        )
        p_j_0 = ((pts[j][0] - ridge_pts[0].co.x) ** 2 + (pts[j][1] - ridge_pts[0].co.y) ** 2) <= (
            (pts[j][0] - ridge_pts[1].co.x) ** 2 + (pts[j][1] - ridge_pts[1].co.y) ** 2
        )
        if p_i_0 != p_j_0:
            ri = ridge_pts[0] if p_i_0 else ridge_pts[1]
            rj = ridge_pts[0] if p_j_0 else ridge_pts[1]
            bm.faces.new((eave_verts[i], eave_verts[j], rj, ri))
        else:
            bm.faces.new((eave_verts[i], eave_verts[j], ridge_pts[0] if d0 <= d1 else ridge_pts[1]))
    try:
        bm.faces.new(list(reversed(eave_verts)))
    except ValueError:
        pass
    return link_mesh_obj(name, bm, collection, [roof_mat])


def add_batched_boxes(
    name: str,
    boxes: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]],
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object | None:
    """Create many boxes in a single mesh object: each item is (center_xyz, size_xyz, rot_deg_xyz)."""
    if not boxes:
        return None
    bm = bmesh.new()
    for (cx, cy, cz), (sx, sy, sz), rot_deg in boxes:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
        if any(abs(a) > 1e-4 for a in rot_deg):
            rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
            bmesh.ops.transform(bm, matrix=rot_m, verts=verts)
        bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    return link_mesh_obj(name, bm, collection, [mat])


def add_window_facade_strip(
    name: str,
    p0_xy: tuple[float, float],
    p1_xy: tuple[float, float],
    floor_zs: list[float],
    win_h: float,
    win_w: float,
    bay_spacing: float,
    sill_offset: float,
    normal_out_offset: float,
    collection: bpy.types.Collection,
    frame_mat: bpy.types.Material,
    glass_mat: bpy.types.Material,
) -> None:
    """Populate recessed architectural windows (frames + glass panes) along a facade line."""
    dx = p1_xy[0] - p0_xy[0]
    dy = p1_xy[1] - p0_xy[1]
    length = math.hypot(dx, dy)
    if length < win_w + 0.4 or not floor_zs:
        return
    ux, uy = dx / length, dy / length
    nx, ny = uy, -ux
    yaw_deg = math.degrees(math.atan2(dy, dx))
    count = max(1, int((length - 0.8) / bay_spacing))
    start_t = (length - (count - 1) * bay_spacing) * 0.5

    glass_boxes = []
    frame_boxes = []
    for fz in floor_zs:
        zc = fz + sill_offset + win_h * 0.5
        for i in range(count):
            t = start_t + i * bay_spacing
            wx = p0_xy[0] + ux * t + nx * normal_out_offset
            wy = p0_xy[1] + uy * t + ny * normal_out_offset
            glass_boxes.append(((wx, wy, zc), (win_w, 0.08, win_h), (0.0, 0.0, yaw_deg)))
            fx = wx + nx * 0.05
            fy = wy + ny * 0.05
            frame_boxes.append(((fx, fy, zc + win_h * 0.5 + 0.07), (win_w + 0.20, 0.16, 0.14), (0.0, 0.0, yaw_deg)))
            frame_boxes.append(((fx, fy, zc - win_h * 0.5 - 0.06), (win_w + 0.24, 0.20, 0.12), (0.0, 0.0, yaw_deg)))
            for side in (-0.5, 0.0, 0.5):
                mx = fx + ux * (side * win_w)
                my = fy + uy * (side * win_w)
                frame_boxes.append(((mx, my, zc), (0.10, 0.14, win_h), (0.0, 0.0, yaw_deg)))
    add_batched_boxes(f"{name}_Glass", glass_boxes, collection, glass_mat)
    add_batched_boxes(f"{name}_Frames", frame_boxes, collection, frame_mat)


def add_balustrade_strip(
    name: str,
    p0_xy: tuple[float, float],
    p1_xy: tuple[float, float],
    z_base: float,
    height_m: float,
    post_spacing: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    x_braced: bool = False,
) -> None:
    dx = p1_xy[0] - p0_xy[0]
    dy = p1_xy[1] - p0_xy[1]
    length = math.hypot(dx, dy)
    if length < 0.3:
        return
    ux, uy = dx / length, dy / length
    yaw = math.degrees(math.atan2(dy, dx))
    mx = (p0_xy[0] + p1_xy[0]) * 0.5
    my = (p0_xy[1] + p1_xy[1]) * 0.5
    boxes = [
        ((mx, my, z_base + height_m - 0.05), (length, 0.14, 0.10), (0.0, 0.0, yaw)),
        ((mx, my, z_base + 0.06), (length, 0.14, 0.12), (0.0, 0.0, yaw)),
    ]
    n_posts = max(2, int(length / post_spacing) + 1)
    for i in range(n_posts):
        t = length * (i / (n_posts - 1))
        px = p0_xy[0] + ux * t
        py = p0_xy[1] + uy * t
        boxes.append(((px, py, z_base + height_m * 0.5), (0.08, 0.10, height_m), (0.0, 0.0, yaw)))
        if x_braced and i < n_posts - 1:
            t_mid = length * ((i + 0.5) / (n_posts - 1))
            bx = p0_xy[0] + ux * t_mid
            by = p0_xy[1] + uy * t_mid
            bay_len = length / (n_posts - 1)
            diag_len = math.hypot(bay_len, height_m - 0.15)
            ang = math.degrees(math.atan2(height_m - 0.15, bay_len))
            boxes.append(((bx, by, z_base + height_m * 0.5), (diag_len, 0.05, 0.05), (0.0, ang, yaw)))
            boxes.append(((bx, by, z_base + height_m * 0.5), (diag_len, 0.05, 0.05), (0.0, -ang, yaw)))
    add_batched_boxes(name, boxes, collection, mat)


def add_polyline_fence(
    name: str,
    polyline_xy: list[list[float]],
    height_m: float,
    thickness_m: float,
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
    z_min: float = 0.0,
) -> None:
    boxes = []
    for idx in range(len(polyline_xy) - 1):
        x0, y0 = polyline_xy[idx]
        x1, y1 = polyline_xy[idx + 1]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.05:
            continue
        ang_deg = math.degrees(math.atan2(dy, dx))
        boxes.append((((x0 + x1) * 0.5, (y0 + y1) * 0.5, z_min + height_m * 0.5), (length, thickness_m, height_m), (0.0, 0.0, ang_deg)))
    add_batched_boxes(name, boxes, collection, mat)


def add_botanical_tree(
    name: str,
    xy: tuple[float, float],
    trunk_r: float,
    canopy_r: float,
    total_h: float,
    collection: bpy.types.Collection,
    bark_mat: bpy.types.Material,
    foliage_mat: bpy.types.Material,
    seed: int = 0,
) -> None:
    trunk_h = total_h * 0.44
    add_cylinder(f"{name}_trunk", xy, trunk_r, 0.0, trunk_h, 10, collection, bark_mat, top_radius=trunk_r * 0.62)
    bm = bmesh.new()
    lobes = [(0.0, 0.0, trunk_h + canopy_r * 0.55, 0.85, 0.62)]
    for i in range(5):
        a = math.radians(i * 72.0 + (seed * 37) % 72)
        dist = canopy_r * 0.48
        dz = canopy_r * (0.25 + 0.14 * ((i + seed) % 2))
        lobes.append((math.cos(a) * dist, math.sin(a) * dist, trunk_h + dz, 0.62, 0.50))
    for lx, ly, lz, r_fac, z_fac in lobes:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        v = ret["verts"]
        bmesh.ops.scale(bm, vec=(canopy_r * r_fac, canopy_r * r_fac, canopy_r * z_fac), verts=v)
        bmesh.ops.translate(bm, vec=(xy[0] + lx, xy[1] + ly, lz), verts=v)
    link_mesh_obj(f"{name}_canopy", bm, collection, [foliage_mat])


def add_royal_palm(
    name: str,
    xy: tuple[float, float],
    total_h: float,
    collection: bpy.types.Collection,
    bark_mat: bpy.types.Material,
    foliage_mat: bpy.types.Material,
) -> None:
    trunk_h = total_h * 0.78
    add_cylinder(f"{name}_trunk", xy, 0.24, 0.0, trunk_h * 0.85, 10, collection, bark_mat, top_radius=0.17)
    add_cylinder(f"{name}_crownshaft", xy, 0.19, trunk_h * 0.85, trunk_h, 10, collection, foliage_mat, top_radius=0.17)
    fronds = []
    for i in range(8):
        a = math.radians(i * 45.0)
        fx = xy[0] + math.cos(a) * 1.15
        fy = xy[1] + math.sin(a) * 1.15
        fronds.append(((fx, fy, trunk_h + 0.35), (2.4, 0.42, 0.10), (0.0, 20.0, math.degrees(a))))
    add_batched_boxes(f"{name}_fronds", fronds, collection, foliage_mat)


def add_baobab_tree(
    name: str,
    xy: tuple[float, float],
    planter_r: float,
    trunk_r: float,
    canopy_r: float,
    total_h: float,
    collection: bpy.types.Collection,
    curb_mat: bpy.types.Material,
    bark_mat: bpy.types.Material,
    foliage_mat: bpy.types.Material,
) -> None:
    add_cylinder(f"{name}_PlanterCurb", xy, planter_r, 0.0, 0.48, 22, collection, curb_mat)
    add_cylinder(f"{name}_TrunkLower", xy, trunk_r * 1.15, 0.45, 2.8, 14, collection, bark_mat, top_radius=trunk_r * 1.32)
    add_cylinder(f"{name}_TrunkUpper", xy, trunk_r * 1.32, 2.8, 5.4, 14, collection, bark_mat, top_radius=trunk_r * 0.78)
    branches = []
    for i in range(5):
        a = math.radians(i * 72.0 + 18.0)
        bx = xy[0] + math.cos(a) * 1.25
        by = xy[1] + math.sin(a) * 1.25
        branches.append(((bx, by, 6.2), (2.6, 0.38, 0.38), (0.0, -34.0, math.degrees(a))))
    add_batched_boxes(f"{name}_Branches", branches, collection, bark_mat)
    add_botanical_tree(f"{name}_Crown", xy, 0.10, canopy_r, total_h, collection, bark_mat, foliage_mat, seed=1993)


def add_motorbike(
    name: str,
    xy: tuple[float, float],
    yaw_deg: float,
    collection: bpy.types.Collection,
    body_mat: bpy.types.Material,
    metal_mat: bpy.types.Material,
) -> None:
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    boxes = [
        ((xy[0], xy[1], 0.58), (1.75, 0.52, 0.42), (0.0, 0.0, yaw_deg)),
        ((xy[0] + ux * 0.55, xy[1] + uy * 0.55, 0.96), (0.30, 0.62, 0.38), (0.0, 0.0, yaw_deg)),
    ]
    wheels = [
        ((xy[0] - ux * 0.62, xy[1] - uy * 0.62, 0.28), (0.52, 0.16, 0.52), (0.0, 0.0, yaw_deg)),
        ((xy[0] + ux * 0.62, xy[1] + uy * 0.62, 0.28), (0.52, 0.16, 0.52), (0.0, 0.0, yaw_deg)),
    ]
    add_batched_boxes(f"{name}_Body", boxes, collection, body_mat)
    add_batched_boxes(f"{name}_Wheels", wheels, collection, metal_mat)


def add_sedan_car(
    name: str,
    xy: tuple[float, float],
    yaw_deg: float,
    collection: bpy.types.Collection,
    body_mat: bpy.types.Material,
    glass_mat: bpy.types.Material,
    metal_mat: bpy.types.Material,
) -> None:
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    nx, ny = -uy, ux
    add_box(f"{name}_Chassis", xy, (4.3, 1.75, 0.72), 0.28, collection, body_mat, rot_xyz_deg=(0.0, 0.0, yaw_deg))
    add_box(f"{name}_Cabin", (xy[0] - ux * 0.2, xy[1] - uy * 0.2), (2.25, 1.52, 0.56), 0.98, collection, glass_mat, body_mat, rot_xyz_deg=(0.0, 0.0, yaw_deg))
    wheels = []
    for sx in (-1.35, 1.35):
        for sy in (-0.82, 0.82):
            wheels.append(((xy[0] + ux * sx + nx * sy, xy[1] + uy * sx + ny * sy, 0.30), (0.60, 0.22, 0.60), (0.0, 0.0, yaw_deg)))
    add_batched_boxes(f"{name}_Wheels", wheels, collection, metal_mat)
