#!/usr/bin/env python3
"""Reusable 1:1 metric Z-up linked-data 3D asset library for HCMUE campus props."""

from __future__ import annotations

import math
import random
from typing import Callable, Iterable, Sequence

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def _ensure_fallback_material(
    cache: dict[tuple, bpy.types.Material],
    name_hint: str,
    rgba: tuple[float, float, float, float],
    roughness: float,
    metallic: float,
) -> bpy.types.Material:
    key = (
        round(rgba[0], 3),
        round(rgba[1], 3),
        round(rgba[2], 3),
        round(rgba[3], 3),
        round(roughness, 3),
        round(metallic, 3),
    )
    existing = cache.get(key)
    if existing is not None and existing.name in bpy.data.materials:
        return existing

    mat_name = f"asset_mat_{name_hint}"
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = rgba[3]
    cache[key] = mat
    return mat


def _apply_metric_box_uv(bm: bmesh.types.BMesh, scale: float = 1.0) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if az >= ax and az >= ay:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
        elif ax >= ay:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
        else:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * scale, co.z * scale)


class _MeshBuilder:
    def __init__(self) -> None:
        self.bm = bmesh.new()
        self.materials: list[bpy.types.Material] = []
        self._mat_index: dict[str, int] = {}

    def mat_idx(self, mat: bpy.types.Material) -> int:
        idx = self._mat_index.get(mat.name)
        if idx is None:
            idx = len(self.materials)
            self.materials.append(mat)
            self._mat_index[mat.name] = idx
        return idx

    def _tag_faces(self, faces: Iterable[bmesh.types.BMFace], mat: bpy.types.Material, smooth: bool) -> None:
        mi = self.mat_idx(mat)
        for f in faces:
            if f.is_valid:
                f.material_index = mi
                f.smooth = smooth

    def add_box(
        self,
        center: Sequence[float],
        size: Sequence[float],
        mat: bpy.types.Material,
        rot_deg: Sequence[float] = (0.0, 0.0, 0.0),
        smooth: bool = False,
    ) -> None:
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(self.bm, vec=tuple(size), verts=verts)
        if any(abs(a) > 1e-5 for a in rot_deg):
            rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
            bmesh.ops.transform(self.bm, matrix=rot, verts=verts)
        bmesh.ops.translate(self.bm, vec=tuple(center), verts=verts)
        faces = {f for v in verts for f in v.link_faces}
        self._tag_faces(faces, mat, smooth)

    def add_tapered_box(
        self,
        center: Sequence[float],
        size_bot: Sequence[float],
        size_top: Sequence[float],
        mat: bpy.types.Material,
        rot_deg: Sequence[float] = (0.0, 0.0, 0.0),
        shift_top: Sequence[float] = (0.0, 0.0),
        smooth: bool = False,
    ) -> None:
        hx0, hy0, hz = size_bot[0] * 0.5, size_bot[1] * 0.5, size_bot[2] * 0.5
        hx1, hy1 = size_top[0] * 0.5, size_top[1] * 0.5
        sx, sy = shift_top[0], shift_top[1]
        coords = [
            Vector((-hx0, -hy0, -hz)),
            Vector((hx0, -hy0, -hz)),
            Vector((hx0, hy0, -hz)),
            Vector((-hx0, hy0, -hz)),
            Vector((-hx1 + sx, -hy1 + sy, hz)),
            Vector((hx1 + sx, -hy1 + sy, hz)),
            Vector((hx1 + sx, hy1 + sy, hz)),
            Vector((-hx1 + sx, hy1 + sy, hz)),
        ]
        rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()
        c = Vector(center)
        verts = [self.bm.verts.new(c + rot @ p) for p in coords]
        quads = [
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]
        faces = []
        for q in quads:
            try:
                faces.append(self.bm.faces.new([verts[i] for i in q]))
            except ValueError:
                pass
        self._tag_faces(faces, mat, smooth)

    def add_cylinder(
        self,
        p0: Sequence[float],
        p1: Sequence[float],
        r0: float,
        r1: float | None,
        mat: bpy.types.Material,
        segments: int = 12,
        cap: bool = True,
        smooth: bool = True,
    ) -> None:
        v0 = Vector(p0)
        v1 = Vector(p1)
        vec = v1 - v0
        length = vec.length
        if length < 1e-5:
            return
        if r1 is None:
            r1 = r0
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=cap,
            cap_tris=False,
            segments=segments,
            radius1=max(0.002, r0),
            radius2=max(0.002, r1),
            depth=length,
        )
        verts = res["verts"]
        z_axis = Vector((0.0, 0.0, 1.0))
        quat = z_axis.rotation_difference(vec.normalized())
        mat_xform = Matrix.Translation((v0 + v1) * 0.5) @ quat.to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=mat_xform, verts=verts)
        faces = {f for v in verts for f in v.link_faces}
        self._tag_faces(faces, mat, smooth)

    def add_wheel(
        self,
        center: Sequence[float],
        radius: float,
        width: float,
        tire_mat: bpy.types.Material,
        rim_mat: bpy.types.Material,
        segments: int = 14,
        axis: str = "x",
    ) -> None:
        c = Vector(center)
        hw = width * 0.5
        if axis == "x":
            d = Vector((hw, 0.0, 0.0))
            d_rim = Vector((hw * 1.08, 0.0, 0.0))
        else:
            d = Vector((0.0, hw, 0.0))
            d_rim = Vector((0.0, hw * 1.08, 0.0))
        self.add_cylinder(c - d, c + d, radius, radius, tire_mat, segments=segments, cap=True, smooth=True)
        self.add_cylinder(
            c - d_rim,
            c + d_rim,
            radius * 0.58,
            radius * 0.58,
            rim_mat,
            segments=max(8, segments - 2),
            cap=True,
            smooth=True,
        )

    def add_lobe(
        self,
        center: Sequence[float],
        radii: Sequence[float],
        mat: bpy.types.Material,
        u_seg: int = 9,
        v_seg: int = 6,
        jitter: float = 0.0,
        seed: int = 0,
        smooth: bool = True,
    ) -> None:
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
        verts = res["verts"]
        rx, ry, rz = radii
        rng = random.Random(seed) if jitter > 0.0 else None
        c = Vector(center)
        for v in verts:
            j = 1.0 + rng.uniform(-jitter, jitter) if rng else 1.0
            v.co = Vector((v.co.x * rx * j + c.x, v.co.y * ry * j + c.y, v.co.z * rz * j + c.z))
        faces = {f for v in verts for f in v.link_faces}
        self._tag_faces(faces, mat, smooth)

    def add_ring_tube(
        self,
        points: Sequence[Sequence[float]],
        radii: Sequence[float],
        mat: bpy.types.Material,
        segments: int = 8,
        cap: bool = True,
        smooth: bool = True,
    ) -> None:
        if len(points) < 2:
            return
        pts = [Vector(p) for p in points]
        rings: list[list[bmesh.types.BMVert]] = []
        up_ref = Vector((0.0, 0.0, 1.0))
        for i, p in enumerate(pts):
            if i == 0:
                tangent = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                tangent = (pts[-1] - pts[-2]).normalized()
            else:
                tangent = (pts[i + 1] - pts[i - 1]).normalized()
            if tangent.length < 1e-6:
                tangent = up_ref
            ref = Vector((1.0, 0.0, 0.0)) if abs(tangent.dot(up_ref)) > 0.92 else up_ref
            binorm = tangent.cross(ref).normalized()
            norm = binorm.cross(tangent).normalized()
            r = max(0.002, radii[min(i, len(radii) - 1)])
            ring = []
            for s in range(segments):
                ang = (2.0 * math.pi * s) / segments
                offset = (norm * math.cos(ang) + binorm * math.sin(ang)) * r
                ring.append(self.bm.verts.new(p + offset))
            rings.append(ring)

        faces = []
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segments):
                sn = (s + 1) % segments
                try:
                    faces.append(self.bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
                except ValueError:
                    pass
        if cap:
            try:
                faces.append(self.bm.faces.new(list(reversed(rings[0]))))
            except ValueError:
                pass
            try:
                faces.append(self.bm.faces.new(rings[-1]))
            except ValueError:
                pass
        self._tag_faces(faces, mat, smooth)

    def add_ribbon(
        self,
        spine: Sequence[Sequence[float]],
        half_widths: Sequence[float],
        mat: bpy.types.Material,
        droop_z: float = 0.0,
        smooth: bool = True,
    ) -> None:
        if len(spine) < 2:
            return
        pts = [Vector(p) for p in spine]
        left_verts = []
        mid_verts = []
        right_verts = []
        for i, p in enumerate(pts):
            if i == 0:
                tangent = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                tangent = (pts[-1] - pts[-2]).normalized()
            else:
                tangent = (pts[i + 1] - pts[i - 1]).normalized()
            side = tangent.cross(Vector((0.0, 0.0, 1.0)))
            if side.length < 1e-5:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            hw = half_widths[min(i, len(half_widths) - 1)]
            dz = Vector((0.0, 0.0, -droop_z * hw))
            left_verts.append(self.bm.verts.new(p - side * hw + dz))
            mid_verts.append(self.bm.verts.new(p))
            right_verts.append(self.bm.verts.new(p + side * hw + dz))
        faces = []
        for i in range(len(pts) - 1):
            try:
                faces.append(self.bm.faces.new((left_verts[i], mid_verts[i], mid_verts[i + 1], left_verts[i + 1])))
            except ValueError:
                pass
            try:
                faces.append(self.bm.faces.new((mid_verts[i], right_verts[i], right_verts[i + 1], mid_verts[i + 1])))
            except ValueError:
                pass
        self._tag_faces(faces, mat, smooth)

    def add_polygon_prism(
        self,
        pts_xy: Sequence[Sequence[float]],
        z0: float,
        z1: float,
        mat: bpy.types.Material,
        smooth: bool = False,
    ) -> None:
        if len(pts_xy) < 3:
            return
        bot = [self.bm.verts.new((p[0], p[1], z0)) for p in pts_xy]
        top = [self.bm.verts.new((p[0], p[1], z1)) for p in pts_xy]
        n = len(pts_xy)
        faces = []
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(self.bm.faces.new((bot[i], bot[j], top[j], top[i])))
            except ValueError:
                pass
        try:
            faces.append(self.bm.faces.new(list(reversed(bot))))
        except ValueError:
            pass
        try:
            faces.append(self.bm.faces.new(top))
        except ValueError:
            pass
        self._tag_faces(faces, mat, smooth)

    def add_loft_profiles(
        self,
        profiles: Sequence[Sequence[Sequence[float]]],
        mat: bpy.types.Material,
        cap_start: bool = True,
        cap_end: bool = True,
        smooth: bool = True,
    ) -> None:
        if len(profiles) < 2:
            return
        n = len(profiles[0])
        if n < 3 or any(len(r) != n for r in profiles):
            return
        rings = [[self.bm.verts.new(tuple(p)) for p in ring] for ring in profiles]
        faces = []
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(n):
                jn = (j + 1) % n
                try:
                    faces.append(self.bm.faces.new((r0[j], r0[jn], r1[jn], r1[j])))
                except ValueError:
                    pass
        if cap_start:
            try:
                faces.append(self.bm.faces.new(list(reversed(rings[0]))))
            except ValueError:
                pass
        if cap_end:
            try:
                faces.append(self.bm.faces.new(rings[-1]))
            except ValueError:
                pass
        self._tag_faces(faces, mat, smooth)

    def add_curved_fender(
        self,
        center_yz: Sequence[float],
        radius: float,
        width: float,
        thickness: float,
        start_deg: float,
        end_deg: float,
        mat: bpy.types.Material,
        steps: int = 8,
        smooth: bool = True,
    ) -> None:
        cy, cz = float(center_yz[0]), float(center_yz[1])
        hw = width * 0.5
        profiles: list[list[tuple[float, float, float]]] = []
        for i in range(steps + 1):
            t = i / steps
            ang = math.radians(start_deg + (end_deg - start_deg) * t)
            ca, sa = math.cos(ang), math.sin(ang)
            taper = 0.78 + 0.22 * math.sin(t * math.pi)
            w_cur = hw * taper
            r_in = radius
            r_mid = radius + thickness * 0.55
            r_out = radius + thickness
            ring = [
                (-w_cur, cy + r_in * ca, cz + r_in * sa),
                (-w_cur * 0.65, cy + r_mid * ca, cz + r_mid * sa),
                (0.0, cy + r_out * ca, cz + r_out * sa),
                (w_cur * 0.65, cy + r_mid * ca, cz + r_mid * sa),
                (w_cur, cy + r_in * ca, cz + r_in * sa),
                (w_cur * 0.84, cy + (r_in - 0.008) * ca, cz + (r_in - 0.008) * sa),
                (0.0, cy + (r_in + thickness * 0.15) * ca, cz + (r_in + thickness * 0.15) * sa),
                (-w_cur * 0.84, cy + (r_in - 0.008) * ca, cz + (r_in - 0.008) * sa),
            ]
            profiles.append(ring)
        self.add_loft_profiles(profiles, mat, cap_start=True, cap_end=True, smooth=smooth)

    def add_detailed_moto_wheel(
        self,
        center: Sequence[float],
        radius: float,
        width: float,
        tire_mat: bpy.types.Material,
        rim_mat: bpy.types.Material,
        dark_mat: bpy.types.Material,
        spokes: int = 5,
        disc_side: float = 1.0,
        segments: int = 18,
    ) -> None:
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        hw = width * 0.5
        r_in = radius * 0.63
        r_mid = radius * 0.81
        r_sh = radius * 0.945
        r_out = radius

        tire_sec = [
            (-hw * 0.70, r_in),
            (-hw * 1.00, r_mid),
            (-hw * 0.84, r_sh),
            (-hw * 0.34, r_out),
            (hw * 0.34, r_out),
            (hw * 0.84, r_sh),
            (hw * 1.00, r_mid),
            (hw * 0.70, r_in),
        ]
        tire_rings: list[list[bmesh.types.BMVert]] = []
        for s in range(segments):
            ang = (2.0 * math.pi * s) / segments
            ca, sa = math.cos(ang), math.sin(ang)
            tire_rings.append([self.bm.verts.new((cx + dx, cy + r * ca, cz + r * sa)) for dx, r in tire_sec])
        tire_faces = []
        ns = len(tire_sec)
        for s in range(segments):
            r0, r1 = tire_rings[s], tire_rings[(s + 1) % segments]
            for j in range(ns):
                jn = (j + 1) % ns
                try:
                    tire_faces.append(self.bm.faces.new((r0[j], r0[jn], r1[jn], r1[j])))
                except ValueError:
                    pass
        self._tag_faces(tire_faces, tire_mat, True)

        r_rim_out = radius * 0.655
        r_rim_in = radius * 0.565
        rim_hw = hw * 0.72
        rim_sec = [
            (-rim_hw, r_rim_in),
            (-rim_hw, r_rim_out),
            (rim_hw, r_rim_out),
            (rim_hw, r_rim_in),
        ]
        rim_rings: list[list[bmesh.types.BMVert]] = []
        for s in range(segments):
            ang = (2.0 * math.pi * s) / segments
            ca, sa = math.cos(ang), math.sin(ang)
            rim_rings.append([self.bm.verts.new((cx + dx, cy + r * ca, cz + r * sa)) for dx, r in rim_sec])
        rim_faces = []
        for s in range(segments):
            r0, r1 = rim_rings[s], rim_rings[(s + 1) % segments]
            for j in range(4):
                jn = (j + 1) % 4
                try:
                    rim_faces.append(self.bm.faces.new((r0[j], r0[jn], r1[jn], r1[j])))
                except ValueError:
                    pass
        self._tag_faces(rim_faces, rim_mat, True)

        self.add_cylinder((cx - hw * 0.90, cy, cz), (cx + hw * 0.90, cy, cz), radius * 0.17, radius * 0.17, rim_mat, segments=10)
        self.add_cylinder((cx - hw * 1.05, cy, cz), (cx + hw * 1.05, cy, cz), 0.020, 0.020, dark_mat, segments=8)

        spoke_r = 0.013 if spokes <= 5 else 0.009
        for k in range(spokes):
            ang = (2.0 * math.pi * k) / spokes
            ca, sa = math.cos(ang), math.sin(ang)
            p0 = (cx, cy + radius * 0.14 * ca, cz + radius * 0.14 * sa)
            p1 = (cx, cy + radius * 0.58 * ca, cz + radius * 0.58 * sa)
            self.add_cylinder(p0, p1, spoke_r, spoke_r * 0.82, rim_mat, segments=5)

        if abs(disc_side) > 0.1:
            dx_disc = disc_side * (hw * 0.56)
            self.add_cylinder(
                (cx + dx_disc - 0.004, cy, cz),
                (cx + dx_disc + 0.004, cy, cz),
                radius * 0.44,
                radius * 0.44,
                rim_mat,
                segments=14,
            )
            self.add_box(
                (cx + dx_disc + disc_side * 0.012, cy - radius * 0.28, cz + radius * 0.26),
                (0.032, 0.068, 0.082),
                dark_mat,
                rot_deg=(-28.0, 0.0, 0.0),
            )

    def finalize(self, name: str, ground_z: bool = True, uv_scale: float = 1.0) -> bpy.types.Mesh:
        if ground_z and len(self.bm.verts) > 0:
            min_z = min(v.co.z for v in self.bm.verts)
            if abs(min_z) > 1e-5:
                bmesh.ops.translate(self.bm, vec=(0.0, 0.0, -min_z), verts=self.bm.verts)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        _apply_metric_box_uv(self.bm, scale=uv_scale)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.materials:
            mesh.materials.append(m)
        mesh.update()
        return mesh


class AssetLibrary:
    """Builds and caches reusable 1:1 metric Blender meshes for linked-data instancing."""

    def __init__(self, mats: dict[str, bpy.types.Material] | None = None) -> None:
        self.mats = mats if mats is not None else {}
        self._fallback_mats: dict[tuple, bpy.types.Material] = {}
        self._meshes: dict[str, bpy.types.Mesh] = {}
        self._placed_count = 0
        self._builders: dict[str, Callable[[], bpy.types.Mesh]] = {
            "motorbike_scooter_red": lambda: self._build_motorbike("red", underbone=False),
            "motorbike_scooter_white": lambda: self._build_motorbike("white", underbone=False),
            "motorbike_scooter_blue": lambda: self._build_motorbike("blue", underbone=False),
            "motorbike_scooter_black": lambda: self._build_motorbike("black", underbone=False),
            "motorbike_scooter_cream": lambda: self._build_motorbike("cream", underbone=False),
            "motorbike_sport_grey": lambda: self._build_motorbike("grey", underbone=False, sport=True),
            "motorbike_underbone_silver": lambda: self._build_motorbike("silver", underbone=True),
            "sedan_white": lambda: self._build_sedan("white"),
            "sedan_silver": lambda: self._build_sedan("silver"),
            "sedan_dark": lambda: self._build_sedan("dark"),
            "bicycle_blue": lambda: self._build_bicycle("blue"),
            "bicycle_white": lambda: self._build_bicycle("white"),
            "vnpt_stone_bench": self._build_vnpt_stone_bench,
            "sanh_b_study_table": self._build_sanh_b_study_table,
            "canteen_table_set": self._build_canteen_table_set,
            "market_umbrella_red": lambda: self._build_market_umbrella("red"),
            "market_umbrella_blue": lambda: self._build_market_umbrella("blue"),
            "pepsi_vending_machine": self._build_pepsi_vending_machine,
            "water_dispenser": self._build_water_dispenser,
            "aed_cabinet": self._build_aed_cabinet,
            "kebab_cart": self._build_kebab_cart,
            "locker_bank_12": self._build_locker_bank_12,
            "street_snack_cart": self._build_street_snack_cart,
            "trash_bin_dual": self._build_trash_bin_dual,
            "saigon_street_lamp": self._build_saigon_street_lamp,
            "campus_cat": self._build_campus_cat,
            "ac_outdoor_unit": self._build_ac_outdoor_unit,
            "rooftop_water_tank": self._build_rooftop_water_tank,
            "solar_water_heater": self._build_solar_water_heater,
            "potted_bougainvillea": self._build_potted_bougainvillea,
            "royal_palm_hq": self._build_royal_palm_hq,
            "botanical_tree_a": lambda: self._build_botanical_tree("a"),
            "botanical_tree_b": lambda: self._build_botanical_tree("b"),
            "botanical_tree_c": lambda: self._build_botanical_tree("c"),
            "baobab_hero_tree": self._build_baobab_hero_tree,
            "hedge_bush": self._build_hedge_bush,
        }

    def keys(self) -> list[str]:
        return list(self._builders.keys())

    def _pick(
        self,
        *names: str,
        fallback_rgba: tuple[float, float, float, float] = (0.6, 0.6, 0.6, 1.0),
        roughness: float = 0.7,
        metallic: float = 0.0,
    ) -> bpy.types.Material:
        for n in names:
            m = self.mats.get(n)
            if m is not None:
                return m
        hint = names[0] if names else "fallback"
        return _ensure_fallback_material(self._fallback_mats, hint, fallback_rgba, roughness, metallic)

    def get_mesh(self, asset_key: str) -> bpy.types.Mesh:
        mesh = self._meshes.get(asset_key)
        if mesh is not None and mesh.name in bpy.data.meshes:
            return mesh
        builder = self._builders.get(asset_key)
        if builder is None:
            raise KeyError(f"Unknown asset key: {asset_key}")
        mesh = builder()
        self._meshes[asset_key] = mesh
        return mesh

    def place(
        self,
        asset_key: str,
        name: str,
        loc_xyz: Sequence[float],
        yaw_deg: float,
        col: bpy.types.Collection,
        scale_xyz: Sequence[float] = (1.0, 1.0, 1.0),
    ) -> bpy.types.Object:
        mesh = self.get_mesh(asset_key)
        obj = bpy.data.objects.new(name, mesh)
        obj.location = (float(loc_xyz[0]), float(loc_xyz[1]), float(loc_xyz[2]))
        obj.rotation_euler = (0.0, 0.0, math.radians(float(yaw_deg)))
        obj.scale = (float(scale_xyz[0]), float(scale_xyz[1]), float(scale_xyz[2]))
        col.objects.link(obj)
        self._placed_count += 1
        return obj

    def place_row(
        self,
        asset_key: str | Sequence[str],
        prefix: str,
        start_xy: Sequence[float],
        end_xy: Sequence[float],
        count: int,
        z: float,
        yaw_deg: float,
        col: bpy.types.Collection,
        yaw_jitter_deg: float = 4.0,
        pos_jitter_m: float = 0.04,
        scale_jitter: float = 0.0,
        seed: int = 42,
    ) -> list[bpy.types.Object]:
        if count <= 0:
            return []
        rng = random.Random(seed)
        keys = [asset_key] if isinstance(asset_key, str) else list(asset_key)
        objs: list[bpy.types.Object] = []
        x0, y0 = float(start_xy[0]), float(start_xy[1])
        x1, y1 = float(end_xy[0]), float(end_xy[1])
        for i in range(count):
            t = 0.5 if count == 1 else i / (count - 1)
            jx = rng.uniform(-pos_jitter_m, pos_jitter_m)
            jy = rng.uniform(-pos_jitter_m, pos_jitter_m)
            x = x0 + (x1 - x0) * t + jx
            y = y0 + (y1 - y0) * t + jy
            yaw = yaw_deg + rng.uniform(-yaw_jitter_deg, yaw_jitter_deg)
            s = 1.0 + rng.uniform(-scale_jitter, scale_jitter) if scale_jitter > 0.0 else 1.0
            key = keys[rng.randrange(len(keys))]
            obj = self.place(key, f"{prefix}_{i:02d}", (x, y, z), yaw, col, (s, s, s))
            objs.append(obj)
        return objs

    def stats(self) -> dict[str, int]:
        return {
            "unique_templates": len(self._meshes),
            "placed_instances": self._placed_count,
        }


    def _build_motorbike(self, color: str, underbone: bool = False, sport: bool = False) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        body_map = {
            "red": (("mat_moto_red", "mat_motorbike_red"), (0.76, 0.12, 0.12, 1.0), 0.26, 0.22),
            "white": (("mat_moto_white", "mat_motorbike_white", "mat_wall_cream_white"), (0.94, 0.94, 0.95, 1.0), 0.24, 0.08),
            "blue": (("mat_moto_blue", "mat_motorbike_blue"), (0.10, 0.30, 0.74, 1.0), 0.26, 0.25),
            "black": (("mat_moto_black", "mat_motorbike_black", "mat_car_sedan_dark"), (0.10, 0.11, 0.13, 1.0), 0.30, 0.20),
            "cream": (("mat_moto_cream",), (0.91, 0.87, 0.76, 1.0), 0.26, 0.08),
            "grey": (("mat_moto_sport_grey",), (0.28, 0.31, 0.36, 1.0), 0.25, 0.45),
            "silver": (("mat_moto_silver", "mat_motorbike_silver", "mat_car_sedan_silver"), (0.74, 0.77, 0.80, 1.0), 0.24, 0.65),
        }
        names, rgba, rough, metal = body_map[color]
        body_mat = self._pick(*names, fallback_rgba=rgba, roughness=rough, metallic=metal)
        tire_mat = self._pick("mat_rubber_tire", fallback_rgba=(0.08, 0.08, 0.09, 1.0), roughness=0.88)
        rim_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.86, 0.88, 0.91, 1.0), roughness=0.16, metallic=0.95)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.12, 0.13, 0.16, 1.0), roughness=0.48, metallic=0.58)
        plastic_mat = self._pick("mat_moto_plastic_dark", fallback_rgba=(0.13, 0.14, 0.16, 1.0), roughness=0.68, metallic=0.05)
        seat_mat = self._pick("mat_leather_dark", fallback_rgba=(0.14, 0.13, 0.13, 1.0), roughness=0.72)
        head_mat = self._pick("mat_headlight_glass", "mat_lamp_globe", fallback_rgba=(0.96, 0.97, 0.90, 0.88), roughness=0.10)
        tail_mat = self._pick("mat_taillight_red", "mat_sign_red_header", fallback_rgba=(0.82, 0.08, 0.08, 0.92), roughness=0.14)
        amber_mat = self._pick("mat_moto_amber", fallback_rgba=(0.95, 0.58, 0.08, 0.92), roughness=0.16)
        plate_mat = self._pick("mat_court_line_white", fallback_rgba=(0.96, 0.96, 0.94, 1.0), roughness=0.45)

        def _d_ring(z: float, y_front_pt: float, y_back_pt: float, hw: float, nose_pinch: float = 0.45) -> list[tuple[float, float, float]]:
            y_mid = y_back_pt + (y_front_pt - y_back_pt) * 0.52
            return [
                (0.0, y_front_pt, z),
                (hw * nose_pinch, y_front_pt - (y_front_pt - y_mid) * 0.30, z),
                (hw, y_mid, z),
                (hw * 0.86, y_back_pt, z),
                (0.0, y_back_pt - 0.015, z),
                (-hw * 0.86, y_back_pt, z),
                (-hw, y_mid, z),
                (-hw * nose_pinch, y_front_pt - (y_front_pt - y_mid) * 0.30, z),
            ]

        def _hull_ring(y: float, hw: float, z_bot: float, z_top: float, crown_w: float = 0.72) -> list[tuple[float, float, float]]:
            zm = z_bot + (z_top - z_bot) * 0.56
            return [
                (0.0, y, z_top),
                (hw * crown_w, y, z_top - 0.025),
                (hw, y, zm),
                (hw * 0.72, y, z_bot + 0.03),
                (0.0, y, z_bot),
                (-hw * 0.72, y, z_bot + 0.03),
                (-hw, y, zm),
                (-hw * crown_w, y, z_top - 0.025),
            ]

        def _seat_ring(y: float, hw: float, z_bot: float, z_top: float) -> list[tuple[float, float, float]]:
            zm = (z_bot + z_top) * 0.52
            return [
                (0.0, y, z_top),
                (hw * 0.68, y, z_top - 0.012),
                (hw, y, zm),
                (hw * 0.84, y, z_bot),
                (0.0, y, z_bot - 0.008),
                (-hw * 0.84, y, z_bot),
                (-hw, y, zm),
                (-hw * 0.68, y, z_top - 0.012),
            ]

        if underbone:
            r_wheel = 0.285
            w_front, w_rear = 0.068, 0.078
            y_front, y_rear = 0.65, -0.61
            spokes = 6
        elif sport:
            r_wheel = 0.255
            w_front, w_rear = 0.092, 0.105
            y_front, y_rear = 0.66, -0.62
            spokes = 5
        else:
            r_wheel = 0.245
            w_front, w_rear = 0.088, 0.098
            y_front, y_rear = 0.64, -0.62
            spokes = 5

        # Multi-segment profiled wheels with alloy spokes, hubs & front disc brake
        mb.add_detailed_moto_wheel((0.0, y_front, r_wheel), r_wheel, w_front, tire_mat, rim_mat, dark_mat, spokes=spokes, disc_side=1.0, segments=18)
        mb.add_detailed_moto_wheel((0.0, y_rear, r_wheel), r_wheel, w_rear, tire_mat, rim_mat, dark_mat, spokes=spokes, disc_side=0.0, segments=18)

        # Front telescopic forks (dark lower sliders + chrome upper stanchions) & curved front fender
        fork_x = 0.074 if underbone else 0.084
        for sx in (-fork_x, fork_x):
            p_ax = (sx, y_front, r_wheel)
            p_mid = (sx, y_front - 0.09, r_wheel + 0.22)
            p_top = (sx * 0.90, y_front - 0.175, 0.74)
            mb.add_cylinder(p_ax, p_mid, 0.022, 0.021, dark_mat, segments=8)
            mb.add_cylinder(p_mid, p_top, 0.0155, 0.0155, rim_mat, segments=8)
        mb.add_box((0.0, y_front - 0.145, 0.66), (fork_x * 2.2, 0.06, 0.04), dark_mat, rot_deg=(-20.0, 0.0, 0.0))
        mb.add_curved_fender(
            (y_front, r_wheel),
            radius=r_wheel + 0.028,
            width=w_front + 0.044,
            thickness=0.026,
            start_deg=34.0,
            end_deg=146.0,
            mat=body_mat,
            steps=8,
        )

        # Rear dark hugger mudguard + license plate assembly
        mb.add_curved_fender(
            (y_rear, r_wheel),
            radius=r_wheel + 0.032,
            width=w_rear + 0.042,
            thickness=0.020,
            start_deg=118.0,
            end_deg=194.0,
            mat=plastic_mat,
            steps=7,
        )
        mb.add_box((0.0, y_rear - 0.21, 0.49), (0.14, 0.045, 0.24), plastic_mat, rot_deg=(20.0, 0.0, 0.0))
        mb.add_box((0.0, y_rear - 0.235, 0.45), (0.195, 0.012, 0.145), dark_mat, rot_deg=(20.0, 0.0, 0.0))
        mb.add_box((0.0, y_rear - 0.242, 0.45), (0.180, 0.010, 0.130), plate_mat, rot_deg=(20.0, 0.0, 0.0))
        mb.add_box((0.0, y_rear - 0.228, 0.56), (0.055, 0.014, 0.022), tail_mat, rot_deg=(20.0, 0.0, 0.0))

        if underbone:
            # Honda Wave / Future: slim central nose + flared winged leg-shields + arched step-through + exposed engine
            apron_rings = [
                _d_ring(0.42, 0.50, 0.34, 0.095, 0.45),
                _d_ring(0.56, 0.55, 0.33, 0.135, 0.48),
                _d_ring(0.72, 0.57, 0.35, 0.155, 0.46),
                _d_ring(0.84, 0.52, 0.37, 0.125, 0.44),
            ]
            mb.add_loft_profiles(apron_rings, body_mat, smooth=True)
            for sgn in (-1.0, 1.0):
                wing = [
                    [
                        (sgn * 0.08, 0.48, 0.36),
                        (sgn * 0.20, 0.40, 0.36),
                        (sgn * 0.21, 0.36, 0.36),
                        (sgn * 0.08, 0.42, 0.36),
                    ],
                    [
                        (sgn * 0.11, 0.53, 0.56),
                        (sgn * 0.24, 0.43, 0.56),
                        (sgn * 0.23, 0.38, 0.56),
                        (sgn * 0.10, 0.44, 0.56),
                    ],
                    [
                        (sgn * 0.12, 0.54, 0.74),
                        (sgn * 0.21, 0.45, 0.74),
                        (sgn * 0.19, 0.41, 0.74),
                        (sgn * 0.10, 0.45, 0.74),
                    ],
                ]
                mb.add_loft_profiles(wing, body_mat, smooth=True)

            # Arched step-through backbone
            backbone = [
                _hull_ring(0.35, 0.09, 0.44, 0.57),
                _hull_ring(0.18, 0.085, 0.41, 0.53),
                _hull_ring(0.02, 0.105, 0.43, 0.59),
            ]
            mb.add_loft_profiles(backbone, body_mat, smooth=True)
            mb.add_box((0.0, 0.18, 0.53), (0.12, 0.32, 0.05), plastic_mat, rot_deg=(-8.0, 0.0, 0.0))

            # Exposed engine crankcase, horizontal cylinder & rider footpegs
            mb.add_box((0.0, 0.08, 0.31), (0.20, 0.24, 0.16), dark_mat)
            mb.add_cylinder((-0.115, 0.06, 0.30), (0.115, 0.06, 0.30), 0.068, 0.068, rim_mat, segments=10)
            mb.add_cylinder((0.0, 0.18, 0.34), (0.0, 0.33, 0.38), 0.062, 0.056, dark_mat, segments=8)
            mb.add_cylinder((-0.24, 0.05, 0.25), (0.24, 0.05, 0.25), 0.014, 0.014, dark_mat, segments=6)
            for sgn in (-1.0, 1.0):
                mb.add_cylinder((sgn * 0.15, 0.05, 0.25), (sgn * 0.25, 0.05, 0.25), 0.021, 0.021, tire_mat, segments=6)

            # Slim sculpted rear side body fairings
            rear_hull = [
                _hull_ring(-0.02, 0.140, 0.38, 0.65),
                _hull_ring(-0.22, 0.165, 0.44, 0.70),
                _hull_ring(-0.46, 0.160, 0.52, 0.73),
                _hull_ring(-0.68, 0.128, 0.59, 0.75),
                _hull_ring(-0.82, 0.088, 0.64, 0.74),
            ]
            mb.add_loft_profiles(rear_hull, body_mat, smooth=True)

            # Enclosed chain guard (left) + twin chrome rear coil shocks
            mb.add_box((-0.11, -0.32, 0.30), (0.055, 0.58, 0.11), rim_mat, rot_deg=(4.0, 0.0, 0.0))
            for sgn in (-1.0, 1.0):
                mb.add_cylinder((sgn * 0.112, y_rear + 0.02, r_wheel + 0.02), (sgn * 0.105, -0.45, 0.62), 0.020, 0.020, rim_mat, segments=8)
                mb.add_cylinder((sgn * 0.112, y_rear + 0.02, r_wheel + 0.02), (sgn * 0.109, -0.52, 0.45), 0.025, 0.025, dark_mat, segments=8)

            # Full-length right-side chrome exhaust pipe & muffler
            mb.add_ring_tube(
                [(0.02, 0.24, 0.28), (0.12, 0.14, 0.21), (0.155, -0.08, 0.22), (0.168, -0.28, 0.25)],
                [0.018, 0.019, 0.020, 0.024],
                rim_mat,
                segments=8,
            )
            mb.add_cylinder((0.168, -0.26, 0.25), (0.185, -0.74, 0.36), 0.040, 0.048, rim_mat, segments=10)
            mb.add_cylinder((0.185, -0.74, 0.36), (0.188, -0.77, 0.367), 0.044, 0.026, dark_mat, segments=10)
        else:
            # Scooter (Vision/Lead/Grande) or Sport Scooter (Air Blade/Vario)
            apron_w = 0.215 if sport else 0.228
            apron_rings = [
                _d_ring(0.24, 0.49, 0.33, apron_w * 0.64, 0.40 if sport else 0.48),
                _d_ring(0.39, 0.58 if sport else 0.56, 0.31, apron_w * 0.90, 0.42 if sport else 0.50),
                _d_ring(0.57, 0.63 if sport else 0.60, 0.32, apron_w, 0.44 if sport else 0.52),
                _d_ring(0.74, 0.59 if sport else 0.57, 0.36, apron_w * 0.88, 0.42 if sport else 0.50),
                _d_ring(0.84, 0.51, 0.39, apron_w * 0.58, 0.44),
            ]
            mb.add_loft_profiles(apron_rings, body_mat, smooth=True)
            # Matte dark inner leg-shield panel & glove pocket
            mb.add_tapered_box((0.0, 0.33, 0.56), (apron_w * 1.65, 0.07, 0.54), (apron_w * 1.38, 0.06, 0.50), plastic_mat, rot_deg=(-11.0, 0.0, 0.0))
            # Front apron center V-garnish & DRL/turn-signal lenses
            mb.add_tapered_box((0.0, 0.595 if sport else 0.585, 0.65), (0.07, 0.03, 0.22), (0.11, 0.025, 0.18), plastic_mat, rot_deg=(-16.0, 0.0, 0.0))
            if sport:
                for sgn in (-1.0, 1.0):
                    mb.add_box((sgn * 0.095, 0.615, 0.63), (0.11, 0.04, 0.08), head_mat, rot_deg=(-18.0, 0.0, sgn * 18.0))
                    mb.add_box((sgn * 0.145, 0.58, 0.71), (0.055, 0.03, 0.03), amber_mat, rot_deg=(-16.0, 0.0, sgn * 24.0))
            else:
                for sgn in (-1.0, 1.0):
                    mb.add_box((sgn * 0.125, 0.575, 0.67), (0.055, 0.03, 0.105), amber_mat, rot_deg=(-15.0, 0.0, sgn * 22.0))

            # Step-through floorboard + painted lower side skirts (+ center tunnel on sport)
            mb.add_box((0.0, 0.12, 0.255), (0.37, 0.48, 0.055), plastic_mat)
            for sy in (0.02, 0.12, 0.22):
                mb.add_box((0.0, sy, 0.285), (0.32, 0.022, 0.008), dark_mat)
            for sgn in (-1.0, 1.0):
                mb.add_tapered_box((sgn * 0.175, 0.12, 0.215), (0.045, 0.54, 0.08), (0.035, 0.48, 0.07), body_mat)
            mb.add_box((0.0, 0.05, 0.185), (0.28, 0.56, 0.06), dark_mat)
            if sport:
                tunnel = [
                    _hull_ring(0.32, 0.085, 0.27, 0.44),
                    _hull_ring(0.14, 0.095, 0.27, 0.45),
                    _hull_ring(-0.04, 0.110, 0.28, 0.49),
                ]
                mb.add_loft_profiles(tunnel, body_mat, smooth=True)
                mb.add_box((0.0, 0.14, 0.44), (0.10, 0.34, 0.04), plastic_mat)

            # Sculpted side body panels tapering cleanly into rear tail
            rear_w = 0.205 if sport else 0.225
            rear_hull = [
                _hull_ring(-0.02, rear_w * 0.78, 0.28, 0.64),
                _hull_ring(-0.18, rear_w * 0.94, 0.34, 0.69),
                _hull_ring(-0.38, rear_w, 0.40, 0.72),
                _hull_ring(-0.58, rear_w * 0.86, 0.48, 0.74),
                _hull_ring(-0.74, rear_w * 0.64, 0.58, 0.75),
                _hull_ring(-0.84, rear_w * 0.42, 0.64, 0.74),
            ]
            mb.add_loft_profiles(rear_hull, body_mat, smooth=True)

            # CVT transmission cover & airbox (left) + rear suspension shock(s)
            mb.add_cylinder((-0.115, -0.22, 0.26), (-0.110, y_rear, r_wheel), 0.062, 0.052, dark_mat, segments=10)
            mb.add_box((-0.125, -0.44, 0.37), (0.09, 0.28, 0.13), plastic_mat)
            shock_xs = (-0.108, 0.108) if sport else (-0.105,)
            for sx in shock_xs:
                mb.add_cylinder((sx, y_rear + 0.03, r_wheel + 0.03), (sx, -0.46, 0.57), 0.020, 0.020, rim_mat, segments=8)
                mb.add_cylinder((sx, y_rear + 0.03, r_wheel + 0.03), (sx, -0.52, 0.42), 0.026, 0.026, dark_mat, segments=8)

            # Right-side exhaust header, matte muffler canister & chrome heat shield
            mb.add_ring_tube(
                [(0.06, -0.08, 0.19), (0.16, -0.22, 0.21), (0.19, -0.34, 0.25)],
                [0.018, 0.020, 0.025],
                dark_mat,
                segments=7,
            )
            mb.add_cylinder((0.188, -0.32, 0.245), (0.212, -0.73, 0.355), 0.048, 0.055, dark_mat, segments=10)
            mb.add_cylinder((0.212, -0.73, 0.355), (0.218, -0.77, 0.366), 0.046, 0.028, rim_mat, segments=10)
            mb.add_box((0.256, -0.52, 0.305), (0.014, 0.30, 0.068), rim_mat, rot_deg=(15.0, 0.0, 3.0))

        # Two-tier ergonomic padded black leather seat
        s_w = 0.145 if underbone else (0.162 if sport else 0.174)
        seat_rings = [
            _seat_ring(-0.02, s_w * 0.66, 0.65, 0.725),
            _seat_ring(-0.18, s_w * 0.90, 0.68, 0.750),
            _seat_ring(-0.34, s_w, 0.70, 0.768),
            _seat_ring(-0.46, s_w * 0.96, 0.72, 0.812),
            _seat_ring(-0.62, s_w * 0.86, 0.73, 0.818),
            _seat_ring(-0.74, s_w * 0.62, 0.73, 0.785),
        ]
        mb.add_loft_profiles(seat_rings, seat_mat, smooth=True)

        # Metallic chrome rear grab rail / rack
        gw = 0.135 if underbone else 0.155
        mb.add_ring_tube(
            [
                (-gw, -0.56, 0.755),
                (-gw, -0.76, 0.795),
                (-gw * 0.55, -0.835, 0.805),
                (0.0, -0.855, 0.808),
                (gw * 0.55, -0.835, 0.805),
                (gw, -0.76, 0.795),
                (gw, -0.56, 0.755),
            ],
            [0.0135] * 7,
            rim_mat,
            segments=8,
        )
        for sgn in (-1.0, 1.0):
            mb.add_cylinder((sgn * gw * 0.88, -0.68, 0.71), (sgn * gw, -0.70, 0.785), 0.011, 0.011, rim_mat, segments=6)

        # Angled steering column, handlebar cowl, speedometer & headlight bezel
        mb.add_cylinder((0.0, y_front - 0.17, 0.74), (0.0, 0.44, 0.91), 0.030, 0.026, dark_mat, segments=8)
        mb.add_tapered_box((0.0, 0.45, 0.92), (0.32, 0.21, 0.15), (0.26, 0.17, 0.13), body_mat, rot_deg=(-8.0, 0.0, 0.0))
        mb.add_tapered_box((0.0, 0.39, 0.965), (0.20, 0.10, 0.055), (0.17, 0.08, 0.045), plastic_mat, rot_deg=(-22.0, 0.0, 0.0))
        if sport:
            mb.add_tapered_box((0.0, 0.50, 1.01), (0.20, 0.04, 0.11), (0.14, 0.025, 0.10), dark_mat, rot_deg=(-28.0, 0.0, 0.0))
        else:
            mb.add_box((0.0, 0.545, 0.925), (0.195, 0.036, 0.118), rim_mat, rot_deg=(-10.0, 0.0, 0.0))
            mb.add_box((0.0, 0.556, 0.925), (0.176, 0.032, 0.100), head_mat, rot_deg=(-10.0, 0.0, 0.0))

        # Swept handlebars, rubber grips, chrome brake levers & dual chrome-stalk rear-view mirrors
        for sgn in (-1.0, 1.0):
            mb.add_cylinder((sgn * 0.12, 0.435, 0.925), (sgn * 0.335, 0.375, 0.920), 0.014, 0.014, dark_mat, segments=8)
            mb.add_cylinder((sgn * 0.215, 0.408, 0.922), (sgn * 0.335, 0.375, 0.920), 0.021, 0.021, tire_mat, segments=8)
            mb.add_cylinder((sgn * 0.335, 0.375, 0.920), (sgn * 0.352, 0.370, 0.919), 0.017, 0.015, rim_mat, segments=6)
            mb.add_box((sgn * 0.195, 0.415, 0.925), (0.045, 0.052, 0.056), plastic_mat)
            mb.add_cylinder((sgn * 0.21, 0.445, 0.918), (sgn * 0.315, 0.430, 0.912), 0.006, 0.005, rim_mat, segments=5)
            # Dual chrome mirror stalks + tapered housings with reflective mirror face
            mb.add_ring_tube(
                [
                    (sgn * 0.155, 0.435, 0.965),
                    (sgn * 0.205, 0.425, 1.055),
                    (sgn * 0.258, 0.412, 1.105),
                ],
                [0.0065, 0.0060, 0.0055],
                rim_mat,
                segments=6,
            )
            mb.add_tapered_box(
                (sgn * 0.295, 0.408, 1.115),
                (0.108, 0.028, 0.068),
                (0.094, 0.022, 0.060),
                plastic_mat,
                rot_deg=(0.0, 0.0, -sgn * 14.0),
            )
            mb.add_box(
                (sgn * 0.292, 0.394, 1.115),
                (0.092, 0.008, 0.054),
                rim_mat,
                rot_deg=(0.0, 0.0, -sgn * 14.0),
            )

        # Ruby rear taillight + amber rear turn indicators
        mb.add_box((0.0, -0.835, 0.695), (0.145, 0.042, 0.072), tail_mat, rot_deg=(10.0, 0.0, 0.0))
        for sgn in (-1.0, 1.0):
            mb.add_box((sgn * 0.088, -0.818, 0.690), (0.038, 0.032, 0.052), amber_mat, rot_deg=(10.0, 0.0, -sgn * 18.0))

        # Left-side kickstand deployed to ground + tucked center-stand pivot
        mb.add_cylinder((-0.11, -0.06, 0.22), (-0.255, -0.135, 0.012), 0.011, 0.009, dark_mat, segments=6)
        mb.add_box((-0.262, -0.140, 0.008), (0.048, 0.040, 0.014), dark_mat)
        mb.add_cylinder((-0.09, -0.18, 0.17), (0.09, -0.18, 0.17), 0.010, 0.010, dark_mat, segments=5)

        if underbone:
            key = f"motorbike_underbone_{color}"
        elif sport:
            key = f"motorbike_sport_{color}"
        else:
            key = f"motorbike_scooter_{color}"
        return mb.finalize(key)

    def _build_sedan(self, color: str) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        body_map = {
            "white": (("mat_car_sedan_white", "mat_wall_cream_white"), (0.94, 0.94, 0.92, 1.0)),
            "silver": (("mat_car_sedan_silver",), (0.74, 0.76, 0.79, 1.0)),
            "dark": (("mat_car_sedan_dark",), (0.11, 0.12, 0.15, 1.0)),
        }
        names, rgba = body_map[color]
        body_mat = self._pick(*names, fallback_rgba=rgba, roughness=0.30, metallic=0.58)
        glass_mat = self._pick("mat_glass_dark_curtain", fallback_rgba=(0.14, 0.20, 0.28, 0.85), roughness=0.10, metallic=0.25)
        tire_mat = self._pick("mat_rubber_tire", fallback_rgba=(0.08, 0.08, 0.09, 1.0), roughness=0.88)
        rim_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.80, 0.82, 0.85, 1.0), roughness=0.24, metallic=0.88)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.12, 0.13, 0.16, 1.0), roughness=0.55, metallic=0.45)
        head_mat = self._pick("mat_lamp_globe", fallback_rgba=(0.98, 0.96, 0.86, 1.0), roughness=0.12)
        tail_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.82, 0.12, 0.10, 1.0), roughness=0.22)
        plate_mat = self._pick("mat_court_line_white", fallback_rgba=(0.96, 0.96, 0.94, 1.0), roughness=0.45)

        r_wheel = 0.33
        for sx in (-0.80, 0.80):
            for sy in (1.35, -1.35):
                mb.add_wheel((sx, sy, r_wheel), r_wheel, 0.22, tire_mat, rim_mat, segments=14)

        mb.add_tapered_box((0.0, 0.0, 0.56), (1.76, 4.30, 0.52), (1.68, 4.18, 0.48), body_mat)
        mb.add_box((0.0, 2.14, 0.38), (1.70, 0.18, 0.24), dark_mat)
        mb.add_box((0.0, -2.14, 0.40), (1.70, 0.18, 0.26), dark_mat)
        mb.add_box((0.0, 2.18, 0.56), (0.94, 0.08, 0.22), dark_mat)

        mb.add_tapered_box((0.0, -0.18, 1.12), (1.56, 2.52, 0.54), (1.28, 1.56, 0.48), glass_mat, shift_top=(0.0, -0.06))
        mb.add_tapered_box((0.0, -0.24, 1.40), (1.32, 1.62, 0.09), (1.24, 1.50, 0.08), body_mat)
        for sx in (-1.0, 1.0):
            mb.add_cylinder((sx * 0.72, 0.92, 0.84), (sx * 0.62, 0.48, 1.38), 0.045, 0.038, body_mat, segments=5)
            mb.add_cylinder((sx * 0.72, -1.24, 0.84), (sx * 0.62, -0.96, 1.38), 0.052, 0.045, body_mat, segments=5)
            mb.add_box((sx * 0.88, 0.58, 0.92), (0.18, 0.11, 0.10), body_mat)

        for sx in (-0.62, 0.62):
            mb.add_box((sx, 2.13, 0.66), (0.34, 0.08, 0.14), head_mat)
            mb.add_box((sx, -2.13, 0.72), (0.38, 0.08, 0.15), tail_mat)
        mb.add_box((0.0, 2.23, 0.40), (0.42, 0.02, 0.12), plate_mat)
        mb.add_box((0.0, -2.23, 0.48), (0.42, 0.02, 0.12), plate_mat)
        return mb.finalize(f"sedan_{color}")

    def _build_bicycle(self, color: str) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        frame_rgba = (0.16, 0.42, 0.78, 1.0) if color == "blue" else (0.94, 0.94, 0.92, 1.0)
        frame_mat = self._pick(f"mat_bike_{color}", fallback_rgba=frame_rgba, roughness=0.35, metallic=0.55)
        tire_mat = self._pick("mat_rubber_tire", fallback_rgba=(0.09, 0.09, 0.10, 1.0), roughness=0.88)
        rim_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.78, 0.80, 0.82, 1.0), roughness=0.28, metallic=0.86)
        dark_mat = self._pick("mat_leather_dark", fallback_rgba=(0.15, 0.14, 0.14, 1.0), roughness=0.72)

        r = 0.34
        yf, yr = 0.52, -0.52
        for yy in (yf, yr):
            ring_pts = [(0.0, yy + r * math.cos(a), r + r * math.sin(a)) for a in [2 * math.pi * i / 12 for i in range(13)]]
            mb.add_ring_tube(ring_pts, [0.022] * 13, tire_mat, segments=6, cap=False)
            for s in range(6):
                ang = math.pi * s / 6
                mb.add_cylinder(
                    (0.0, yy - (r - 0.02) * math.cos(ang), r - (r - 0.02) * math.sin(ang)),
                    (0.0, yy + (r - 0.02) * math.cos(ang), r + (r - 0.02) * math.sin(ang)),
                    0.005,
                    0.005,
                    rim_mat,
                    segments=4,
                )

        bb = (0.0, -0.05, 0.30)
        seat_top = (0.0, -0.18, 0.72)
        head_top = (0.0, 0.34, 0.76)
        head_bot = (0.0, 0.38, 0.60)
        for a, b in [(bb, seat_top), (bb, head_bot), (seat_top, head_top), (head_bot, head_top), (bb, (0.0, yr, r)), (seat_top, (0.0, yr, r))]:
            mb.add_cylinder(a, b, 0.016, 0.016, frame_mat, segments=6)
        mb.add_cylinder(head_bot, (0.0, yf, r), 0.014, 0.012, frame_mat, segments=6)
        mb.add_cylinder(seat_top, (0.0, -0.21, 0.84), 0.012, 0.012, rim_mat, segments=6)
        mb.add_tapered_box((0.0, -0.20, 0.86), (0.14, 0.24, 0.05), (0.09, 0.22, 0.04), dark_mat)
        mb.add_cylinder(head_top, (0.0, 0.31, 0.96), 0.012, 0.012, rim_mat, segments=6)
        mb.add_ring_tube(
            [(-0.27, 0.22, 0.98), (-0.18, 0.30, 0.98), (0.0, 0.31, 0.96), (0.18, 0.30, 0.98), (0.27, 0.22, 0.98)],
            [0.012] * 5,
            rim_mat,
            segments=6,
        )
        mb.add_tapered_box((0.0, 0.48, 0.78), (0.24, 0.20, 0.22), (0.30, 0.25, 0.22), rim_mat)
        return mb.finalize(f"bicycle_{color}")


    def _build_vnpt_stone_bench(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        stone_mat = self._pick("mat_stone_bench", fallback_rgba=(0.64, 0.62, 0.58, 1.0), roughness=0.86)
        trim_mat = self._pick("mat_ground_sidewalk", fallback_rgba=(0.76, 0.74, 0.69, 1.0), roughness=0.80)
        for sx in (-0.64, 0.64):
            mb.add_tapered_box((sx, -0.02, 0.21), (0.13, 0.52, 0.42), (0.11, 0.44, 0.42), stone_mat)
            mb.add_box((sx, 0.19, 0.58), (0.10, 0.08, 0.40), stone_mat, rot_deg=(-12, 0, 0))
        mb.add_box((0.0, -0.03, 0.44), (1.64, 0.44, 0.075), trim_mat)
        mb.add_box((0.0, 0.19, 0.66), (1.62, 0.065, 0.32), trim_mat, rot_deg=(-12, 0, 0))
        return mb.finalize("vnpt_stone_bench")

    def _build_sanh_b_study_table(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        top_mat = self._pick("mat_table_maroon", fallback_rgba=(0.45, 0.10, 0.12, 1.0), roughness=0.58)
        steel_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.16, 0.17, 0.20, 1.0), roughness=0.42, metallic=0.72)
        seat_mat = self._pick("mat_ground_sanh_b_marble", fallback_rgba=(0.82, 0.80, 0.76, 1.0), roughness=0.55)
        mb.add_box((0.0, 0.0, 0.74), (1.80, 0.85, 0.04), top_mat)
        for sx in (-0.82, 0.82):
            for sy in (-0.36, 0.36):
                mb.add_box((sx, sy, 0.36), (0.045, 0.045, 0.72), steel_mat)
            mb.add_box((sx, 0.0, 0.22), (0.04, 0.72, 0.04), steel_mat)
        mb.add_box((0.0, 0.0, 0.22), (1.64, 0.04, 0.04), steel_mat)
        mb.add_box((0.0, 0.0, 0.85), (0.14, 0.09, 0.18), steel_mat)
        for sx in (-0.48, 0.48):
            for sy in (-0.62, 0.62):
                mb.add_cylinder((sx, sy, 0.44), (sx, sy, 0.47), 0.15, 0.15, seat_mat, segments=10)
                mb.add_cylinder((sx, sy, 0.0), (sx, sy, 0.44), 0.025, 0.025, steel_mat, segments=6)
        return mb.finalize("sanh_b_study_table")

    def _build_canteen_table_set(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.78, 0.80, 0.82, 1.0), roughness=0.28, metallic=0.86)
        stool_a = self._pick("mat_bleacher_blue", fallback_rgba=(0.14, 0.38, 0.78, 1.0), roughness=0.52)
        stool_b = self._pick("mat_bleacher_red", fallback_rgba=(0.78, 0.18, 0.16, 1.0), roughness=0.52)
        mb.add_box((0.0, 0.0, 0.72), (1.20, 0.75, 0.035), inox_mat)
        for sx in (-0.52, 0.52):
            for sy in (-0.30, 0.30):
                mb.add_cylinder((sx, sy, 0.0), (sx, sy, 0.705), 0.018, 0.018, inox_mat, segments=6)
        spots = [(-0.34, -0.56, stool_a), (0.34, -0.56, stool_b), (-0.34, 0.56, stool_b), (0.34, 0.56, stool_a)]
        for sx, sy, smat in spots:
            mb.add_tapered_box((sx, sy, 0.22), (0.30, 0.30, 0.44), (0.24, 0.24, 0.44), smat)
        return mb.finalize("canteen_table_set")

    def _build_market_umbrella(self, color: str) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        canopy_mat = (
            self._pick("mat_sign_red_header", fallback_rgba=(0.80, 0.15, 0.14, 1.0), roughness=0.68)
            if color == "red"
            else self._pick("mat_metal_shed_blue", fallback_rgba=(0.14, 0.42, 0.80, 1.0), roughness=0.68)
        )
        pole_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.20, 0.21, 0.24, 1.0), roughness=0.45, metallic=0.72)
        base_mat = self._pick("mat_stone_bench", fallback_rgba=(0.56, 0.55, 0.52, 1.0), roughness=0.88)
        mb.add_cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.14), 0.24, 0.22, base_mat, segments=8)
        mb.add_cylinder((0.0, 0.0, 0.14), (0.0, 0.0, 2.52), 0.032, 0.028, pole_mat, segments=8)
        mb.add_cylinder((0.0, 0.0, 2.02), (0.0, 0.0, 2.55), 1.30, 0.04, canopy_mat, segments=8, cap=True, smooth=False)
        mb.add_cylinder((0.0, 0.0, 1.90), (0.0, 0.0, 2.03), 1.30, 1.30, canopy_mat, segments=8, cap=False, smooth=False)
        for s in range(8):
            ang = (2.0 * math.pi * s) / 8.0
            mb.add_cylinder((0.0, 0.0, 1.72), (1.18 * math.cos(ang), 1.18 * math.sin(ang), 2.02), 0.012, 0.010, pole_mat, segments=5)
        return mb.finalize(f"market_umbrella_{color}")

    def _build_pepsi_vending_machine(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        body_mat = self._pick("mat_bleacher_blue", fallback_rgba=(0.08, 0.30, 0.72, 1.0), roughness=0.38, metallic=0.25)
        front_mat = self._pick("mat_pepsi_front", fallback_rgba=(0.76, 0.88, 0.98, 1.0), roughness=0.22)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.10, 0.11, 0.14, 1.0), roughness=0.45, metallic=0.6)
        red_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.82, 0.14, 0.16, 1.0), roughness=0.35)
        mb.add_box((0.0, 0.0, 0.925), (0.95, 0.78, 1.85), body_mat)
        mb.add_box((0.0, -0.39, 1.05), (0.80, 0.04, 1.12), front_mat)
        mb.add_box((0.0, -0.39, 1.71), (0.82, 0.04, 0.18), red_mat)
        mb.add_box((0.0, -0.38, 0.27), (0.72, 0.08, 0.28), dark_mat)
        return mb.finalize("pepsi_vending_machine")

    def _build_water_dispenser(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.80, 0.82, 0.85, 1.0), roughness=0.25, metallic=0.85)
        bottle_mat = self._pick("mat_glass_block_c_blue", fallback_rgba=(0.24, 0.62, 0.90, 0.68), roughness=0.14)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.18, 1.0), roughness=0.55)
        mb.add_box((0.0, 0.0, 0.44), (0.40, 0.40, 0.88), inox_mat)
        mb.add_box((0.0, -0.20, 0.68), (0.28, 0.06, 0.04), dark_mat)
        mb.add_box((-0.07, -0.20, 0.79), (0.04, 0.05, 0.05), dark_mat)
        mb.add_box((0.07, -0.20, 0.79), (0.04, 0.05, 0.05), dark_mat)
        mb.add_cylinder((0.0, 0.0, 0.88), (0.0, 0.0, 1.24), 0.14, 0.13, bottle_mat, segments=12)
        mb.add_cylinder((0.0, 0.0, 1.24), (0.0, 0.0, 1.32), 0.05, 0.04, bottle_mat, segments=10)
        return mb.finalize("water_dispenser")

    def _build_aed_cabinet(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        white_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.95, 0.95, 0.93, 1.0), roughness=0.40)
        red_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.82, 0.14, 0.14, 1.0), roughness=0.38)
        glass_mat = self._pick("mat_glass_canopy", fallback_rgba=(0.68, 0.86, 0.94, 0.55), roughness=0.12)
        mb.add_box((0.0, 0.0, 0.24), (0.42, 0.22, 0.48), white_mat)
        mb.add_box((0.0, -0.105, 0.42), (0.42, 0.025, 0.10), red_mat)
        mb.add_box((0.0, -0.108, 0.20), (0.28, 0.02, 0.28), glass_mat)
        mb.add_box((0.0, -0.112, 0.20), (0.14, 0.016, 0.045), red_mat)
        mb.add_box((0.0, -0.112, 0.20), (0.045, 0.016, 0.14), red_mat)
        return mb.finalize("aed_cabinet")

    def _build_kebab_cart(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.78, 0.80, 0.82, 1.0), roughness=0.26, metallic=0.86)
        glass_mat = self._pick("mat_glass_canopy", fallback_rgba=(0.72, 0.86, 0.92, 0.48), roughness=0.10)
        red_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.80, 0.16, 0.14, 1.0), roughness=0.58)
        cream_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.96, 0.93, 0.84, 1.0), roughness=0.62)
        meat_mat = self._pick("mat_wall_terracotta", fallback_rgba=(0.66, 0.34, 0.20, 1.0), roughness=0.78)
        tire_mat = self._pick("mat_rubber_tire", fallback_rgba=(0.10, 0.10, 0.11, 1.0), roughness=0.88)

        for sx in (-0.64, 0.64):
            for sy in (-0.32, 0.32):
                mb.add_wheel((sx, sy, 0.10), 0.10, 0.05, tire_mat, inox_mat, segments=10, axis="y")
        mb.add_box((0.0, 0.0, 0.54), (1.48, 0.72, 0.72), inox_mat)
        mb.add_box((-0.24, 0.0, 1.18), (0.86, 0.62, 0.56), glass_mat)
        mb.add_cylinder((0.40, 0.0, 0.92), (0.40, 0.0, 1.48), 0.11, 0.14, meat_mat, segments=10)
        mb.add_cylinder((0.40, 0.0, 0.90), (0.40, 0.0, 1.56), 0.015, 0.015, inox_mat, segments=6)
        for sx in (-0.70, 0.70):
            for sy in (-0.32, 0.32):
                mb.add_cylinder((sx, sy, 0.90), (sx, sy, 1.84), 0.018, 0.018, inox_mat, segments=6)
        for i in range(5):
            ax = -0.62 + i * 0.31
            mb.add_box((ax, 0.0, 1.90), (0.31, 0.80, 0.14), red_mat if i % 2 == 0 else cream_mat)
        return mb.finalize("kebab_cart")

    def _build_locker_bank_12(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        body_mat = self._pick("mat_wall_light_grey", fallback_rgba=(0.74, 0.78, 0.82, 1.0), roughness=0.45, metallic=0.35)
        door_mat = self._pick("mat_metal_shed_blue", fallback_rgba=(0.24, 0.46, 0.72, 1.0), roughness=0.42, metallic=0.30)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.18, 1.0), roughness=0.50, metallic=0.65)
        mb.add_box((0.0, 0.0, 0.925), (1.20, 0.45, 1.85), body_mat)
        for col_i in range(3):
            for row_i in range(4):
                cx = -0.38 + col_i * 0.38
                cz = 0.28 + row_i * 0.43
                mb.add_box((cx, -0.225, cz), (0.34, 0.025, 0.39), door_mat)
                mb.add_box((cx + 0.11, -0.242, cz), (0.03, 0.015, 0.07), dark_mat)
                mb.add_box((cx, -0.240, cz + 0.12), (0.14, 0.010, 0.04), dark_mat)
        return mb.finalize("locker_bank_12")

    def _build_street_snack_cart(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        frame_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.76, 0.78, 0.80, 1.0), roughness=0.30, metallic=0.80)
        body_mat = self._pick("mat_wall_warm_cream", fallback_rgba=(0.94, 0.86, 0.62, 1.0), roughness=0.58)
        glass_mat = self._pick("mat_glass_canopy", fallback_rgba=(0.76, 0.88, 0.92, 0.45), roughness=0.10)
        canopy_mat = self._pick("mat_bleacher_yellow", fallback_rgba=(0.94, 0.76, 0.16, 1.0), roughness=0.62)
        tire_mat = self._pick("mat_rubber_tire", fallback_rgba=(0.10, 0.10, 0.11, 1.0), roughness=0.88)
        for sx in (-0.56, 0.56):
            for sy in (-0.28, 0.28):
                mb.add_wheel((sx, sy, 0.12), 0.12, 0.05, tire_mat, frame_mat, segments=10, axis="y")
        mb.add_box((0.0, 0.0, 0.54), (1.32, 0.66, 0.68), body_mat)
        mb.add_box((0.0, 0.0, 1.12), (1.26, 0.58, 0.48), glass_mat)
        mb.add_cylinder((-0.68, -0.26, 0.92), (-0.68, 0.26, 0.92), 0.018, 0.018, frame_mat, segments=6)
        for sx in (-0.62, 0.62):
            for sy in (-0.30, 0.30):
                mb.add_cylinder((sx, sy, 0.88), (sx, sy, 1.78), 0.016, 0.016, frame_mat, segments=6)
        mb.add_tapered_box((0.0, 0.0, 1.82), (1.42, 0.78, 0.06), (1.34, 0.68, 0.10), canopy_mat)
        return mb.finalize("street_snack_cart")

    def _build_trash_bin_dual(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        frame_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.18, 0.19, 0.22, 1.0), roughness=0.45, metallic=0.72)
        green_mat = self._pick("mat_roof_steel_green", fallback_rgba=(0.12, 0.56, 0.28, 1.0), roughness=0.48)
        orange_mat = self._pick("mat_wall_orange_lattice", fallback_rgba=(0.90, 0.42, 0.12, 1.0), roughness=0.48)
        mb.add_box((0.0, 0.0, 0.08), (0.82, 0.42, 0.06), frame_mat)
        for sx in (-0.38, 0.38):
            mb.add_cylinder((sx, 0.0, 0.0), (sx, 0.0, 0.78), 0.022, 0.022, frame_mat, segments=6)
        for sx, bmat in ((-0.19, green_mat), (0.19, orange_mat)):
            mb.add_tapered_box((sx, 0.0, 0.42), (0.30, 0.34, 0.64), (0.34, 0.38, 0.64), bmat)
            mb.add_tapered_box((sx, 0.0, 0.82), (0.35, 0.39, 0.16), (0.28, 0.30, 0.16), bmat)
        return mb.finalize("trash_bin_dual")

    def _build_saigon_street_lamp(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        pole_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.16, 0.18, 0.21, 1.0), roughness=0.42, metallic=0.78)
        lens_mat = self._pick("mat_lamp_globe", fallback_rgba=(0.99, 0.95, 0.80, 1.0), roughness=0.18)
        mb.add_box((0.0, 0.0, 0.03), (0.35, 0.35, 0.06), pole_mat)
        mb.add_cylinder((0.0, 0.0, 0.06), (0.0, 0.0, 6.20), 0.095, 0.052, pole_mat, segments=10)
        arm = [
            (0.0, 0.0, 6.15),
            (0.0, 0.18, 6.65),
            (0.0, 0.58, 7.02),
            (0.0, 1.12, 7.16),
            (0.0, 1.50, 7.18),
        ]
        mb.add_ring_tube(arm, [0.048, 0.044, 0.040, 0.036, 0.032], pole_mat, segments=8)
        mb.add_tapered_box((0.0, 1.62, 7.15), (0.28, 0.58, 0.11), (0.20, 0.44, 0.09), pole_mat)
        mb.add_box((0.0, 1.62, 7.08), (0.22, 0.44, 0.04), lens_mat)
        return mb.finalize("saigon_street_lamp")

    def _build_campus_cat(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        fur_mat = self._pick("mat_cat_orange", fallback_rgba=(0.86, 0.50, 0.22, 1.0), roughness=0.88)
        belly_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.95, 0.91, 0.84, 1.0), roughness=0.88)
        mb.add_lobe((0.0, -0.02, 0.10), (0.09, 0.13, 0.095), fur_mat, u_seg=8, v_seg=6)
        mb.add_lobe((0.0, 0.05, 0.12), (0.06, 0.06, 0.065), belly_mat, u_seg=7, v_seg=5)
        mb.add_lobe((0.0, 0.10, 0.21), (0.065, 0.065, 0.062), fur_mat, u_seg=8, v_seg=6)
        for sx in (-0.042, 0.042):
            mb.add_cylinder((sx, 0.10, 0.25), (sx * 1.15, 0.11, 0.30), 0.024, 0.004, fur_mat, segments=4)
        mb.add_ring_tube(
            [(0.0, -0.14, 0.06), (0.07, -0.17, 0.05), (0.12, -0.11, 0.04), (0.11, -0.03, 0.04)],
            [0.022, 0.020, 0.018, 0.014],
            fur_mat,
            segments=6,
        )
        return mb.finalize("campus_cat")


    def _build_ac_outdoor_unit(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        box_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.92, 0.92, 0.90, 1.0), roughness=0.52)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.17, 1.0), roughness=0.55, metallic=0.60)
        mb.add_box((0.0, 0.0, 0.31), (0.82, 0.32, 0.56), box_mat)
        mb.add_cylinder((-0.14, -0.155, 0.32), (-0.14, -0.175, 0.32), 0.20, 0.20, dark_mat, segments=14)
        for iz in range(4):
            mb.add_box((-0.14, -0.178, 0.20 + iz * 0.08), (0.36, 0.012, 0.016), box_mat)
        for sx in (-0.29, 0.29):
            mb.add_box((sx, 0.01, 0.02), (0.04, 0.34, 0.03), dark_mat)
            mb.add_box((sx, 0.16, 0.14), (0.04, 0.03, 0.26), dark_mat)
        return mb.finalize("ac_outdoor_unit")

    def _build_rooftop_water_tank(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.82, 0.84, 0.87, 1.0), roughness=0.22, metallic=0.90)
        frame_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.24, 0.26, 0.29, 1.0), roughness=0.45, metallic=0.72)
        mb.add_cylinder((0.0, -0.96, 1.18), (0.0, 0.96, 1.18), 0.62, 0.62, inox_mat, segments=16)
        mb.add_cylinder((0.0, -0.96, 1.18), (0.0, -1.06, 1.18), 0.62, 0.42, inox_mat, segments=16)
        mb.add_cylinder((0.0, 0.96, 1.18), (0.0, 1.06, 1.18), 0.62, 0.42, inox_mat, segments=16)
        mb.add_cylinder((0.0, 0.0, 1.76), (0.0, 0.0, 1.85), 0.20, 0.20, inox_mat, segments=10)
        for sy in (-0.64, 0.64):
            mb.add_box((0.0, sy, 0.56), (1.18, 0.06, 0.06), frame_mat)
            for sx in (-0.54, 0.54):
                mb.add_cylinder((sx, sy, 0.0), (sx * 0.94, sy, 0.62), 0.032, 0.032, frame_mat, segments=6)
        return mb.finalize("rooftop_water_tank")

    def _build_solar_water_heater(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_metal", fallback_rgba=(0.82, 0.84, 0.87, 1.0), roughness=0.22, metallic=0.90)
        tube_mat = self._pick("mat_glass_dark_curtain", fallback_rgba=(0.10, 0.14, 0.22, 1.0), roughness=0.14, metallic=0.45)
        frame_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.24, 0.26, 0.29, 1.0), roughness=0.48, metallic=0.70)
        mb.add_cylinder((-0.88, 0.52, 1.02), (0.88, 0.52, 1.02), 0.23, 0.23, inox_mat, segments=12)
        for sx in (-0.72, 0.72):
            mb.add_cylinder((sx, 0.52, 0.0), (sx, 0.52, 0.96), 0.025, 0.025, frame_mat, segments=6)
            mb.add_cylinder((sx, -0.82, 0.0), (sx, -0.82, 0.22), 0.025, 0.025, frame_mat, segments=6)
            mb.add_cylinder((sx, -0.82, 0.22), (sx, 0.52, 0.96), 0.025, 0.025, frame_mat, segments=6)
        for i in range(10):
            tx = -0.76 + i * 0.17
            mb.add_cylinder((tx, -0.82, 0.24), (tx, 0.48, 0.96), 0.036, 0.036, tube_mat, segments=6)
        mb.add_box((0.0, -0.84, 0.23), (1.72, 0.12, 0.08), frame_mat)
        return mb.finalize("solar_water_heater")

    def _build_potted_bougainvillea(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        pot_mat = self._pick("mat_wall_terracotta", fallback_rgba=(0.74, 0.40, 0.28, 1.0), roughness=0.78)
        soil_mat = self._pick("mat_bark_trunk", fallback_rgba=(0.24, 0.18, 0.12, 1.0), roughness=0.95)
        leaf_mat = self._pick("mat_foliage_canopy", fallback_rgba=(0.18, 0.48, 0.20, 1.0), roughness=0.84)
        flower_mat = self._pick("mat_bougainvillea_magenta", fallback_rgba=(0.86, 0.16, 0.48, 1.0), roughness=0.72)
        mb.add_cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.42), 0.18, 0.28, pot_mat, segments=12)
        mb.add_cylinder((0.0, 0.0, 0.40), (0.0, 0.0, 0.46), 0.30, 0.30, pot_mat, segments=12)
        mb.add_cylinder((0.0, 0.0, 0.41), (0.0, 0.0, 0.43), 0.25, 0.25, soil_mat, segments=10)
        for ang_deg in (0, 120, 240):
            a = math.radians(ang_deg)
            mb.add_cylinder((0.0, 0.0, 0.42), (0.14 * math.cos(a), 0.14 * math.sin(a), 0.86), 0.024, 0.014, soil_mat, segments=5)
        rng = random.Random(17)
        for i in range(6):
            a = i * math.pi / 3.0
            cx, cy = 0.18 * math.cos(a), 0.18 * math.sin(a)
            cz = 0.84 + rng.uniform(-0.08, 0.14)
            mb.add_lobe((cx, cy, cz), (0.18, 0.16, 0.15), leaf_mat, u_seg=7, v_seg=5, jitter=0.14, seed=100 + i)
        for i in range(5):
            a = i * 2.0 * math.pi / 5.0 + 0.3
            cx, cy = 0.20 * math.cos(a), 0.20 * math.sin(a)
            cz = 0.96 + rng.uniform(-0.08, 0.10)
            mb.add_lobe((cx, cy, cz), (0.13, 0.12, 0.10), flower_mat, u_seg=7, v_seg=5, jitter=0.16, seed=200 + i)
        return mb.finalize("potted_bougainvillea")


    def _build_royal_palm_hq(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        trunk_mat = self._pick("mat_palm_trunk", "mat_stone_bench", fallback_rgba=(0.68, 0.67, 0.63, 1.0), roughness=0.86)
        shaft_mat = self._pick("mat_palm_crownshaft", "mat_foliage_canopy", fallback_rgba=(0.24, 0.56, 0.24, 1.0), roughness=0.62)
        frond_mat = self._pick("mat_foliage_canopy", fallback_rgba=(0.18, 0.48, 0.20, 1.0), roughness=0.82)

        trunk_pts = [(0.0, 0.0, i * 1.12) for i in range(9)]
        trunk_r = [0.30, 0.27, 0.28, 0.26, 0.24, 0.22, 0.20, 0.18, 0.17]
        mb.add_ring_tube(trunk_pts, trunk_r, trunk_mat, segments=10)
        mb.add_cylinder((0.0, 0.0, 8.9), (0.0, 0.0, 10.6), 0.19, 0.16, shaft_mat, segments=10)
        for tier, (count, z_base, pitch, length) in enumerate([(7, 10.35, 0.35, 3.2), (5, 10.55, 0.85, 2.7)]):
            for i in range(count):
                ang = (2.0 * math.pi * i) / count + tier * 0.45
                ca, sa = math.cos(ang), math.sin(ang)
                spine = []
                widths = []
                for s in range(6):
                    t = s / 5.0
                    dist = t * length
                    z = z_base + math.sin(t * math.pi * 0.72) * (0.9 + pitch) - (t ** 2) * (1.6 - pitch * 0.5)
                    spine.append((ca * dist, sa * dist, z))
                    widths.append(0.08 + math.sin(t * math.pi) * 0.42)
                mb.add_ribbon(spine, widths, frond_mat, droop_z=0.35)
        return mb.finalize("royal_palm_hq")

    def _build_botanical_tree(self, variant: str) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        bark_mat = self._pick("mat_bark_trunk", fallback_rgba=(0.38, 0.28, 0.20, 1.0), roughness=0.90)
        leaf_dark = self._pick("mat_foliage_dark", "mat_foliage_canopy", fallback_rgba=(0.14, 0.38, 0.16, 1.0), roughness=0.86)
        leaf_light = self._pick("mat_foliage_canopy", fallback_rgba=(0.24, 0.56, 0.22, 1.0), roughness=0.82)

        cfg = {
            "a": (9.2, 0.34, 4, 101),
            "b": (10.4, 0.38, 5, 202),
            "c": (8.5, 0.30, 4, 303),
        }[variant]
        height, r_base, n_branches, seed = cfg
        rng = random.Random(seed)

        split_z = height * 0.42
        trunk_pts = [
            (0.0, 0.0, 0.0),
            (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), split_z * 0.35),
            (rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), split_z * 0.72),
            (rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), split_z),
        ]
        mb.add_ring_tube(trunk_pts, [r_base * 1.35, r_base * 0.92, r_base * 0.76, r_base * 0.62], bark_mat, segments=9)

        top_base = Vector(trunk_pts[-1])
        for b in range(n_branches):
            ang = (2.0 * math.pi * b) / n_branches + rng.uniform(-0.25, 0.25)
            reach = rng.uniform(1.6, 2.5)
            b_end = top_base + Vector((math.cos(ang) * reach, math.sin(ang) * reach, rng.uniform(2.0, 3.1)))
            mb.add_cylinder(top_base, b_end, r_base * 0.40, r_base * 0.18, bark_mat, segments=7)
            mb.add_lobe(
                b_end + Vector((0.0, 0.0, 0.2)),
                (rng.uniform(1.5, 2.1), rng.uniform(1.4, 2.0), rng.uniform(1.1, 1.5)),
                leaf_dark,
                u_seg=8,
                v_seg=5,
                jitter=0.18,
                seed=seed + b * 11,
            )
            mb.add_lobe(
                b_end + Vector((math.cos(ang) * 0.45, math.sin(ang) * 0.45, 0.75)),
                (rng.uniform(1.2, 1.7), rng.uniform(1.2, 1.6), rng.uniform(0.9, 1.3)),
                leaf_light,
                u_seg=8,
                v_seg=5,
                jitter=0.20,
                seed=seed + b * 23,
            )

        mb.add_lobe(
            (0.0, 0.0, height - 1.5),
            (2.2, 2.1, 1.5),
            leaf_light,
            u_seg=9,
            v_seg=6,
            jitter=0.18,
            seed=seed + 99,
        )
        return mb.finalize(f"botanical_tree_{variant}")

    def _build_baobab_hero_tree(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        bark_mat = self._pick("mat_baobab_bark", "mat_bark_trunk", fallback_rgba=(0.54, 0.50, 0.46, 1.0), roughness=0.88)
        leaf_dark = self._pick("mat_foliage_dark", "mat_foliage_canopy", fallback_rgba=(0.16, 0.40, 0.16, 1.0), roughness=0.86)
        leaf_light = self._pick("mat_foliage_canopy", fallback_rgba=(0.24, 0.54, 0.22, 1.0), roughness=0.82)

        trunk_pts = [(0.0, 0.0, 0.0), (0.04, -0.04, 1.3), (-0.05, 0.06, 2.9), (0.0, 0.0, 4.6), (0.0, 0.0, 6.0)]
        trunk_r = [1.05, 0.92, 0.98, 0.82, 0.62]
        mb.add_ring_tube(trunk_pts, trunk_r, bark_mat, segments=12)

        rng = random.Random(1993)
        crown_origin = Vector((0.0, 0.0, 5.7))
        for i in range(6):
            ang = (2.0 * math.pi * i) / 6.0 + rng.uniform(-0.18, 0.18)
            mid = crown_origin + Vector((math.cos(ang) * 1.6, math.sin(ang) * 1.6, 1.6))
            tip = crown_origin + Vector((math.cos(ang) * 3.1, math.sin(ang) * 3.1, rng.uniform(2.6, 3.6)))
            mb.add_ring_tube([crown_origin, mid, tip], [0.44, 0.28, 0.16], bark_mat, segments=7)
            mb.add_lobe(tip, (1.9, 1.7, 1.15), leaf_dark, u_seg=8, v_seg=5, jitter=0.18, seed=400 + i)
            mb.add_lobe(tip + Vector((0.0, 0.0, 0.65)), (1.6, 1.5, 0.95), leaf_light, u_seg=8, v_seg=5, jitter=0.18, seed=500 + i)
        mb.add_lobe((0.0, 0.0, 9.7), (2.7, 2.5, 1.4), leaf_light, u_seg=9, v_seg=6, jitter=0.16, seed=600)
        return mb.finalize("baobab_hero_tree")

    def _build_hedge_bush(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        leaf_dark = self._pick("mat_foliage_dark", "mat_foliage_canopy", fallback_rgba=(0.14, 0.40, 0.16, 1.0), roughness=0.88)
        leaf_light = self._pick("mat_foliage_canopy", fallback_rgba=(0.24, 0.56, 0.22, 1.0), roughness=0.84)
        mb.add_lobe((-0.30, 0.0, 0.38), (0.36, 0.38, 0.38), leaf_dark, u_seg=7, v_seg=5, jitter=0.15, seed=71)
        mb.add_lobe((0.30, 0.04, 0.36), (0.35, 0.36, 0.36), leaf_dark, u_seg=7, v_seg=5, jitter=0.15, seed=72)
        mb.add_lobe((0.0, -0.05, 0.48), (0.42, 0.36, 0.36), leaf_light, u_seg=7, v_seg=5, jitter=0.15, seed=73)
        return mb.finalize("hedge_bush")
