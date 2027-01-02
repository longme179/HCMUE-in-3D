#!/usr/bin/env python3
"""Reusable 1:1 metric Z-up linked-data 3D asset library for HCMUE campus props."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Callable, Iterable, Sequence

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

TREES_REALISTIC_DIR = Path(__file__).resolve().parents[1] / "models" / "trees_realistic"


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
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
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

    def add_leaf_tuft(
        self,
        center: Sequence[float],
        rx: float,
        ry: float,
        rz: float,
        mat: bpy.types.Material,
        rot_deg: Sequence[float] = (0.0, 0.0, 0.0),
        seed: int = 0,
        sides: int = 7,
        smooth: bool = True,
    ) -> None:
        rng = random.Random(seed)
        c = Vector(center)
        rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()

        top_v = self.bm.verts.new(c + rot @ Vector((rng.uniform(-0.08, 0.08) * rx, rng.uniform(-0.08, 0.08) * ry, rz)))
        bot_v = self.bm.verts.new(c + rot @ Vector((0.0, 0.0, -rz * 0.38)))
        upper_ring: list[bmesh.types.BMVert] = []
        outer_ring: list[bmesh.types.BMVert] = []

        for i in range(sides):
            ang = (2.0 * math.pi * i) / sides + rng.uniform(-0.14, 0.14)
            ca, sa = math.cos(ang), math.sin(ang)
            serrate = 1.08 if i % 2 == 0 else 0.78
            r_out = serrate * rng.uniform(0.90, 1.12)
            r_up = 0.56 * rng.uniform(0.90, 1.10)
            z_up = rz * rng.uniform(0.52, 0.74)
            z_out = rz * rng.uniform(-0.14, 0.12)
            upper_ring.append(self.bm.verts.new(c + rot @ Vector((ca * rx * r_up, sa * ry * r_up, z_up))))
            outer_ring.append(self.bm.verts.new(c + rot @ Vector((ca * rx * r_out, sa * ry * r_out, z_out))))

        faces = []
        for i in range(sides):
            j = (i + 1) % sides
            for tri_or_quad in (
                (top_v, upper_ring[i], upper_ring[j]),
                (upper_ring[i], outer_ring[i], outer_ring[j], upper_ring[j]),
                (outer_ring[j], outer_ring[i], bot_v),
            ):
                try:
                    faces.append(self.bm.faces.new(tri_or_quad))
                except ValueError:
                    pass
        self._tag_faces(faces, mat, smooth)

    def add_organic_trunk(
        self,
        points: Sequence[Sequence[float]],
        radii: Sequence[float],
        mat: bpy.types.Material,
        segments: int = 12,
        flute_count: int = 5,
        flute_amp: float = 0.22,
        flute_decay_rings: int = 3,
        undulation: float = 0.04,
        seed: int = 1,
        cap: bool = True,
        smooth: bool = True,
    ) -> None:
        if len(points) < 2:
            return
        rng = random.Random(seed)
        pts = [Vector(p) for p in points]
        rings: list[list[bmesh.types.BMVert]] = []
        up_ref = Vector((0.0, 0.0, 1.0))
        phase = rng.uniform(0.0, math.pi * 2.0)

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
            r_base = max(0.004, radii[min(i, len(radii) - 1)])
            flute_weight = max(0.0, 1.0 - (i / max(1, flute_decay_rings))) ** 1.4

            ring = []
            for s in range(segments):
                ang = (2.0 * math.pi * s) / segments
                flute = 1.0 + flute_amp * flute_weight * math.cos(flute_count * ang + phase)
                bump = 1.0 + undulation * math.sin(3.0 * ang + i * 1.15 + phase) + rng.uniform(-undulation * 0.5, undulation * 0.5)
                r = max(0.004, r_base * flute * bump)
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

    def add_palm_frond(
        self,
        origin: Sequence[float],
        yaw_rad: float,
        length: float,
        arch_height: float,
        droop: float,
        leaflet_pairs: int,
        frond_mat: bpy.types.Material,
        rachis_mat: bpy.types.Material,
    ) -> None:
        orig = Vector(origin)
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
        fwd = Vector((ca, sa, 0.0))
        side_dir = Vector((-sa, ca, 0.0))

        steps = max(6, leaflet_pairs + 1)
        spine: list[Vector] = []
        rachis_r: list[float] = []
        for i in range(steps + 1):
            t = i / steps
            dist = t * length
            z = math.sin(t * math.pi * 0.70) * arch_height - (t ** 2.15) * droop
            spine.append(orig + fwd * dist + Vector((0.0, 0.0, z)))
            rachis_r.append(0.030 * (1.0 - 0.78 * t))
        self.add_ring_tube(spine, rachis_r, rachis_mat, segments=5, cap=True, smooth=True)

        blade_faces = []
        for idx in range(1, steps):
            t = idx / steps
            if t < 0.12:
                continue
            p_base = spine[idx]
            tang = (spine[min(steps, idx + 1)] - spine[max(0, idx - 1)]).normalized()
            span = (0.14 + 0.50 * math.sin(min(1.0, (t - 0.08) / 0.92) * math.pi)) * (length / 3.0)
            bw = 0.055 * (1.0 - 0.35 * t)
            for sgn in (-1.0, 1.0):
                leaf_dir = (side_dir * sgn * 0.84 + tang * 0.44 + Vector((0.0, 0.0, 0.22 - 0.32 * t))).normalized()
                p_mid = p_base + leaf_dir * (span * 0.54) + Vector((0.0, 0.0, 0.05 * span))
                p_tip = p_base + leaf_dir * span + Vector((0.0, 0.0, -0.26 * span))
                v0 = self.bm.verts.new(p_base - tang * bw)
                v1 = self.bm.verts.new(p_base + tang * bw)
                v2 = self.bm.verts.new(p_mid + tang * (bw * 0.72))
                v3 = self.bm.verts.new(p_mid - tang * (bw * 0.72))
                v4 = self.bm.verts.new(p_tip)
                try:
                    blade_faces.append(self.bm.faces.new((v0, v1, v2, v3)))
                except ValueError:
                    pass
                try:
                    blade_faces.append(self.bm.faces.new((v3, v2, v4)))
                except ValueError:
                    pass
        self._tag_faces(blade_faces, frond_mat, True)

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
        segments: int = 16,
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
            "sanh_b_column_lcd": self._build_sanh_b_column_lcd,
            "timix_wooden_table": self._build_timix_wooden_table,
            "canteen_table_set": self._build_canteen_table_set,
            "market_umbrella_red": lambda: self._build_market_umbrella("red"),
            "market_umbrella_blue": lambda: self._build_market_umbrella("blue"),
            "pepsi_vending_machine": self._build_pepsi_vending_machine,
            "pepsi_vending_green": self._build_pepsi_vending_green,
            "grab_kiosk_totem": self._build_grab_kiosk_totem,
            "blue_info_kiosk": self._build_blue_info_kiosk,
            "sanh_b_wall_tv": self._build_sanh_b_wall_tv,
            "sanh_b_column_fan": self._build_sanh_b_column_fan,
            "fire_extinguisher": self._build_fire_extinguisher,
            "green_school_bin": self._build_green_school_bin,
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
            "royal_palm_hq": lambda: self._load_realistic_tree_glb("royal_palm_hq", "hcmue_royal_palm_opt.glb", 1.08),
            "botanical_tree_a": lambda: self._load_realistic_tree_glb("botanical_tree_a", "ph_island_tree_01_opt.glb", 0.95),
            "botanical_tree_b": lambda: self._load_realistic_tree_glb("botanical_tree_b", "ph_jacaranda_tree_opt.glb", 0.98),
            "botanical_tree_c": lambda: self._load_realistic_tree_glb("botanical_tree_c", "ph_island_tree_02_opt.glb", 0.92),
            "baobab_hero_tree": lambda: self._load_realistic_tree_glb("baobab_hero_tree", "hcmue_hero_baobab_opt.glb", 0.95),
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

        mb.add_detailed_moto_wheel((0.0, y_front, r_wheel), r_wheel, w_front, tire_mat, rim_mat, dark_mat, spokes=spokes, disc_side=1.0, segments=16)
        mb.add_detailed_moto_wheel((0.0, y_rear, r_wheel), r_wheel, w_rear, tire_mat, rim_mat, dark_mat, spokes=spokes, disc_side=0.0, segments=16)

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
            apron_rings = [
                _d_ring(0.42, 0.50, 0.34, 0.095, 0.45),
                _d_ring(0.56, 0.56, 0.33, 0.138, 0.48),
                _d_ring(0.72, 0.58, 0.35, 0.158, 0.46),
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

            backbone = [
                _hull_ring(0.35, 0.09, 0.44, 0.57),
                _hull_ring(0.18, 0.085, 0.41, 0.53),
                _hull_ring(0.02, 0.105, 0.43, 0.59),
            ]
            mb.add_loft_profiles(backbone, body_mat, smooth=True)
            mb.add_box((0.0, 0.18, 0.53), (0.12, 0.32, 0.05), plastic_mat, rot_deg=(-8.0, 0.0, 0.0))

            mb.add_box((0.0, 0.08, 0.31), (0.20, 0.24, 0.16), dark_mat)
            mb.add_cylinder((-0.115, 0.06, 0.30), (0.115, 0.06, 0.30), 0.068, 0.068, rim_mat, segments=10)
            mb.add_cylinder((0.0, 0.18, 0.34), (0.0, 0.33, 0.38), 0.062, 0.056, dark_mat, segments=8)
            mb.add_cylinder((-0.24, 0.05, 0.25), (0.24, 0.05, 0.25), 0.014, 0.014, dark_mat, segments=6)
            for sgn in (-1.0, 1.0):
                mb.add_cylinder((sgn * 0.15, 0.05, 0.25), (sgn * 0.25, 0.05, 0.25), 0.021, 0.021, tire_mat, segments=6)

            rear_hull = [
                _hull_ring(-0.02, 0.140, 0.38, 0.65),
                _hull_ring(-0.22, 0.165, 0.44, 0.70),
                _hull_ring(-0.46, 0.160, 0.52, 0.73),
                _hull_ring(-0.68, 0.128, 0.59, 0.75),
                _hull_ring(-0.82, 0.088, 0.64, 0.74),
            ]
            mb.add_loft_profiles(rear_hull, body_mat, smooth=True)

            mb.add_box((-0.11, -0.32, 0.30), (0.055, 0.58, 0.11), rim_mat, rot_deg=(4.0, 0.0, 0.0))
            for sgn in (-1.0, 1.0):
                mb.add_cylinder((sgn * 0.112, y_rear + 0.02, r_wheel + 0.02), (sgn * 0.105, -0.45, 0.62), 0.020, 0.020, rim_mat, segments=8)
                mb.add_cylinder((sgn * 0.112, y_rear + 0.02, r_wheel + 0.02), (sgn * 0.109, -0.52, 0.45), 0.025, 0.025, dark_mat, segments=8)

            mb.add_ring_tube(
                [(0.02, 0.24, 0.28), (0.12, 0.14, 0.21), (0.155, -0.08, 0.22), (0.168, -0.28, 0.25)],
                [0.018, 0.019, 0.020, 0.024],
                rim_mat,
                segments=8,
            )
            mb.add_cylinder((0.168, -0.26, 0.25), (0.185, -0.74, 0.36), 0.040, 0.048, rim_mat, segments=10)
            mb.add_cylinder((0.185, -0.74, 0.36), (0.188, -0.77, 0.367), 0.044, 0.026, dark_mat, segments=10)
        else:
            apron_w = 0.215 if sport else 0.228
            apron_rings = [
                _d_ring(0.24, 0.49, 0.33, apron_w * 0.64, 0.40 if sport else 0.48),
                _d_ring(0.39, 0.58 if sport else 0.56, 0.31, apron_w * 0.90, 0.42 if sport else 0.50),
                _d_ring(0.57, 0.63 if sport else 0.60, 0.32, apron_w, 0.44 if sport else 0.52),
                _d_ring(0.74, 0.59 if sport else 0.57, 0.36, apron_w * 0.88, 0.42 if sport else 0.50),
                _d_ring(0.84, 0.51, 0.39, apron_w * 0.58, 0.44),
            ]
            mb.add_loft_profiles(apron_rings, body_mat, smooth=True)
            mb.add_tapered_box((0.0, 0.33, 0.56), (apron_w * 1.65, 0.07, 0.54), (apron_w * 1.38, 0.06, 0.50), plastic_mat, rot_deg=(-11.0, 0.0, 0.0))
            mb.add_tapered_box((0.0, 0.595 if sport else 0.585, 0.65), (0.07, 0.03, 0.22), (0.11, 0.025, 0.18), plastic_mat, rot_deg=(-16.0, 0.0, 0.0))
            if sport:
                for sgn in (-1.0, 1.0):
                    mb.add_box((sgn * 0.095, 0.615, 0.63), (0.11, 0.04, 0.08), head_mat, rot_deg=(-18.0, 0.0, sgn * 18.0))
                    mb.add_box((sgn * 0.145, 0.58, 0.71), (0.055, 0.03, 0.03), amber_mat, rot_deg=(-16.0, 0.0, sgn * 24.0))
            else:
                for sgn in (-1.0, 1.0):
                    mb.add_box((sgn * 0.125, 0.575, 0.67), (0.055, 0.03, 0.105), amber_mat, rot_deg=(-15.0, 0.0, sgn * 22.0))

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

            mb.add_cylinder((-0.115, -0.22, 0.26), (-0.110, y_rear, r_wheel), 0.062, 0.052, dark_mat, segments=10)
            mb.add_box((-0.125, -0.44, 0.37), (0.09, 0.28, 0.13), plastic_mat)
            shock_xs = (-0.108, 0.108) if sport else (-0.105,)
            for sx in shock_xs:
                mb.add_cylinder((sx, y_rear + 0.03, r_wheel + 0.03), (sx, -0.46, 0.57), 0.020, 0.020, rim_mat, segments=8)
                mb.add_cylinder((sx, y_rear + 0.03, r_wheel + 0.03), (sx, -0.52, 0.42), 0.026, 0.026, dark_mat, segments=8)

            mb.add_ring_tube(
                [(0.06, -0.08, 0.19), (0.16, -0.22, 0.21), (0.19, -0.34, 0.25)],
                [0.018, 0.020, 0.025],
                dark_mat,
                segments=7,
            )
            mb.add_cylinder((0.188, -0.32, 0.245), (0.212, -0.73, 0.355), 0.048, 0.055, dark_mat, segments=10)
            mb.add_cylinder((0.212, -0.73, 0.355), (0.218, -0.77, 0.366), 0.046, 0.028, rim_mat, segments=10)
            mb.add_box((0.256, -0.52, 0.305), (0.014, 0.30, 0.068), rim_mat, rot_deg=(15.0, 0.0, 3.0))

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

        mb.add_cylinder((0.0, y_front - 0.17, 0.74), (0.0, 0.44, 0.91), 0.030, 0.026, dark_mat, segments=8)
        cowl_rings = [
            _d_ring(0.845, 0.555, 0.365, 0.155, 0.55),
            _d_ring(0.920, 0.565, 0.355, 0.168, 0.56),
            _d_ring(0.990, 0.525, 0.380, 0.132, 0.52),
        ]
        mb.add_loft_profiles(cowl_rings, body_mat, smooth=True)
        mb.add_tapered_box((0.0, 0.39, 0.965), (0.20, 0.10, 0.055), (0.17, 0.08, 0.045), plastic_mat, rot_deg=(-22.0, 0.0, 0.0))
        if sport:
            mb.add_tapered_box((0.0, 0.50, 1.02), (0.20, 0.04, 0.12), (0.14, 0.025, 0.10), dark_mat, rot_deg=(-28.0, 0.0, 0.0))
        else:
            mb.add_box((0.0, 0.552, 0.922), (0.195, 0.032, 0.116), rim_mat, rot_deg=(-10.0, 0.0, 0.0))
            mb.add_box((0.0, 0.562, 0.922), (0.176, 0.028, 0.098), head_mat, rot_deg=(-10.0, 0.0, 0.0))

        for sgn in (-1.0, 1.0):
            mb.add_cylinder((sgn * 0.12, 0.435, 0.925), (sgn * 0.335, 0.375, 0.920), 0.014, 0.014, dark_mat, segments=8)
            mb.add_cylinder((sgn * 0.215, 0.408, 0.922), (sgn * 0.335, 0.375, 0.920), 0.021, 0.021, tire_mat, segments=8)
            mb.add_cylinder((sgn * 0.335, 0.375, 0.920), (sgn * 0.352, 0.370, 0.919), 0.017, 0.015, rim_mat, segments=6)
            mb.add_box((sgn * 0.195, 0.415, 0.925), (0.045, 0.052, 0.056), plastic_mat)
            mb.add_cylinder((sgn * 0.21, 0.445, 0.918), (sgn * 0.315, 0.430, 0.912), 0.006, 0.005, rim_mat, segments=5)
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

        mb.add_box((0.0, -0.835, 0.695), (0.145, 0.042, 0.072), tail_mat, rot_deg=(10.0, 0.0, 0.0))
        for sgn in (-1.0, 1.0):
            mb.add_box((sgn * 0.088, -0.818, 0.690), (0.038, 0.032, 0.052), amber_mat, rot_deg=(10.0, 0.0, -sgn * 18.0))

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
        rim_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.80, 0.82, 0.85, 1.0), roughness=0.24, metallic=0.88)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.12, 0.13, 0.16, 1.0), roughness=0.55, metallic=0.45)
        head_mat = self._pick("mat_headlight_glass", "mat_lamp_globe", fallback_rgba=(0.98, 0.96, 0.86, 1.0), roughness=0.12)
        tail_mat = self._pick("mat_taillight_red", "mat_sign_red_header", fallback_rgba=(0.82, 0.12, 0.10, 1.0), roughness=0.22)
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
        rim_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.78, 0.80, 0.82, 1.0), roughness=0.28, metallic=0.86)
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
        stone_mat = self._pick("mat_stone_bench", fallback_rgba=(0.64, 0.62, 0.58, 1.0), roughness=0.82)
        trim_mat = self._pick("mat_ground_sidewalk", fallback_rgba=(0.78, 0.76, 0.72, 1.0), roughness=0.72)
        accent_mat = self._pick("mat_wall_cool_concrete", fallback_rgba=(0.56, 0.58, 0.60, 1.0), roughness=0.78)

        for sx in (-0.64, 0.64):
            mb.add_box((sx, -0.02, 0.03), (0.16, 0.56, 0.06), accent_mat)
            mb.add_tapered_box((sx, -0.02, 0.23), (0.13, 0.50, 0.36), (0.11, 0.42, 0.36), stone_mat)
            mb.add_tapered_box((sx, 0.19, 0.59), (0.10, 0.09, 0.38), (0.085, 0.065, 0.38), stone_mat, rot_deg=(-12.0, 0.0, 0.0))
        mb.add_box((0.0, -0.02, 0.18), (1.18, 0.08, 0.08), accent_mat)
        mb.add_tapered_box((0.0, -0.03, 0.435), (1.64, 0.45, 0.055), (1.60, 0.42, 0.055), trim_mat)
        mb.add_box((0.0, -0.255, 0.435), (1.62, 0.03, 0.045), accent_mat)
        mb.add_tapered_box((0.0, 0.19, 0.67), (1.62, 0.065, 0.31), (1.58, 0.052, 0.31), trim_mat, rot_deg=(-12.0, 0.0, 0.0))
        mb.add_box((0.0, 0.22, 0.82), (1.60, 0.045, 0.028), accent_mat, rot_deg=(-12.0, 0.0, 0.0))
        return mb.finalize("vnpt_stone_bench")

    def _build_sanh_b_study_table(self) -> bpy.types.Mesh:
        """Authentic 1:1 HCMUE Sảnh B (Khu Tự Học) 2-bench rectangular study table (full realistic university scale):
        - Full realistic proportions: 2.40 x 1.00 x 0.76 m
        - 6 glossy deep-crimson painted wood slats set FLUSH inside a welded light-silver square-tube steel rim
        - ONLY 2 LONG detached 3-slat benches (Y = ±0.88 m, seat top 0.450 m, ZERO short end-stools!)
        """
        mb = _MeshBuilder()
        wood_mat = self._pick("mat_sanhb_table_maroon", "mat_table_maroon", fallback_rgba=(0.165, 0.015, 0.016, 1.0), roughness=0.22)
        frame_mat = self._pick("mat_sanhb_frame_silver", "mat_chrome_inox", fallback_rgba=(0.48, 0.51, 0.55, 1.0), roughness=0.30, metallic=0.58)

        # --- 1. FLUSH WELDED LIGHT-SILVER STEEL TABLE FRAME (2.40m x 1.00m, top Z = 0.760m) ---
        for sx in (-1.18, 1.18):
            for sy in (-0.48, 0.48):
                mb.add_box((sx, sy, 0.374), (0.044, 0.044, 0.748), frame_mat)
            mb.add_box((sx, 0.0, 0.736), (0.044, 1.000, 0.044), frame_mat)
            mb.add_box((sx, 0.0, 0.165), (0.034, 0.920, 0.034), frame_mat)
        for sy in (-0.480, 0.480):
            mb.add_box((0.0, sy, 0.736), (2.400, 0.044, 0.044), frame_mat)
        mb.add_box((0.0, 0.0, 0.165), (2.320, 0.034, 0.034), frame_mat)
        for ux in (-0.58, 0.0, 0.58):
            mb.add_box((ux, 0.0, 0.712), (0.034, 0.916, 0.028), frame_mat)

        # 6 glossy deep-crimson painted wood slats flush inside the silver rim (top Z = 0.760m)
        n_slats = 6
        y_start = -0.382
        y_pitch = 0.153
        for i in range(n_slats):
            sy = y_start + i * y_pitch
            mb.add_tapered_box((0.0, sy, 0.746), (2.310, 0.138, 0.028), (2.304, 0.132, 0.028), wood_mat)

        # --- 2. TWO LONG DETACHED 3-SLAT BENCHES ONLY (Y = ±0.88m, seat top Z = 0.450m, full university scale, ZERO end-stools!) ---
        for side in (-1.0, 1.0):
            by = side * 0.88
            for bx in (-0.98, 0.98):
                for dy in (-0.145, 0.145):
                    mb.add_box((bx, by + dy, 0.218), (0.036, 0.036, 0.436), frame_mat)
                mb.add_box((bx, by, 0.422), (0.036, 0.330, 0.032), frame_mat)
                mb.add_box((bx, by, 0.135), (0.030, 0.290, 0.030), frame_mat)
            mb.add_box((0.0, by, 0.135), (1.96, 0.030, 0.030), frame_mat)
            for dy in (-0.155, 0.155):
                mb.add_box((0.0, by + dy, 0.424), (2.24, 0.032, 0.032), frame_mat)
            for bi in (-0.104, 0.0, 0.104):
                mb.add_tapered_box((0.0, by + bi, 0.438), (2.18, 0.090, 0.024), (2.174, 0.086, 0.024), wood_mat)

        return mb.finalize("sanh_b_study_table")

    def _build_sanh_b_column_lcd(self) -> bpy.types.Mesh:
        """Flush portrait black-bezel LCD ad screen frame + small white Wi-Fi/switch box with tiny blue icon above (verified bictienn_03 & cacrew17!)."""
        mb = _MeshBuilder()
        bezel_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.06, 0.065, 0.075, 1.0), roughness=0.28, metallic=0.45)
        white_mat = self._pick("mat_sanhb_ceiling_white", "mat_wall_block_b_white", fallback_rgba=(0.92, 0.92, 0.90, 1.0), roughness=0.42)
        blue_mat = self._pick("mat_sanhb_wifi_blue", "mat_metal_shed_blue", fallback_rgba=(0.04, 0.28, 0.76, 1.0), roughness=0.34)
        # Flush portrait black bezel housing centered at Z=0 (front face at Y = -0.026, UV screen quad placed at Y = -0.030)
        mb.add_box((0.0, 0.0, 0.0), (0.56, 0.048, 0.96), bezel_mat)
        # Small white Wi-Fi/switch junction box cleanly above screen + tiny blue square sticker icon
        mb.add_box((0.0, -0.004, 0.64), (0.15, 0.056, 0.18), white_mat)
        mb.add_box((0.0, -0.035, 0.64), (0.048, 0.008, 0.048), blue_mat)
        return mb.finalize("sanh_b_column_lcd", ground_z=False)

    def _build_timix_wooden_table(self) -> bpy.types.Mesh:
        """Warm honey-oak dining table + 4 chairs for Khu phòng ăn giáo viên & indoor Nhà ăn 1 / Quán TIMIX (verified wqf_064_096 & wqf_096_130!)."""
        mb = _MeshBuilder()
        wood_mat = self._pick("mat_sanhb_wood_honey", "mat_wood_pergola_redbrown", fallback_rgba=(0.42, 0.23, 0.10, 1.0), roughness=0.44)
        steel_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.18, 1.0), roughness=0.42, metallic=0.68)

        # Table (1.30 x 0.74 x 0.74 m)
        mb.add_box((0.0, 0.0, 0.722), (1.30, 0.74, 0.036), wood_mat)
        for sx in (-0.58, 0.58):
            for sy in (-0.31, 0.31):
                mb.add_box((sx, sy, 0.352), (0.036, 0.036, 0.704), steel_mat)
            mb.add_box((sx, 0.0, 0.685), (0.032, 0.64, 0.032), steel_mat)
        mb.add_box((0.0, 0.0, 0.685), (1.16, 0.032, 0.032), steel_mat)

        # 4 separate wooden-seat chairs (2 North, 2 South)
        for side in (-1.0, 1.0):
            cy = side * 0.54
            for cx in (-0.34, 0.34):
                mb.add_box((cx, cy, 0.44), (0.40, 0.38, 0.028), wood_mat)
                for lx in (-0.17, 0.17):
                    for ly in (-0.16, 0.16):
                        mb.add_box((cx + lx, cy + ly, 0.215), (0.024, 0.024, 0.43), steel_mat)
                    mb.add_box((cx + lx, cy + side * 0.17, 0.64), (0.024, 0.024, 0.42), steel_mat)
                mb.add_box((cx, cy + side * 0.165, 0.75), (0.38, 0.024, 0.18), wood_mat)
        return mb.finalize("timix_wooden_table")

    def _build_canteen_table_set(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        wood_mat = self._pick("mat_wood_pergola_redbrown", "mat_table_maroon", fallback_rgba=(0.52, 0.25, 0.14, 1.0), roughness=0.48)
        steel_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.15, 0.16, 0.19, 1.0), roughness=0.40, metallic=0.76)

        for sx in (-0.50, 0.50):
            for sy in (-0.30, 0.30):
                mb.add_box((sx, sy, 0.35), (0.036, 0.036, 0.70), steel_mat)
                mb.add_box((sx, sy, 0.010), (0.052, 0.052, 0.020), steel_mat)
            mb.add_box((sx, 0.0, 0.685), (0.034, 0.64, 0.034), steel_mat)
            mb.add_box((sx, 0.0, 0.16), (0.034, 1.18, 0.034), steel_mat)
            for sy in (-0.56, 0.56):
                mb.add_box((sx, sy, 0.21), (0.032, 0.032, 0.42), steel_mat)
                mb.add_box((sx, sy, 0.010), (0.048, 0.048, 0.020), steel_mat)
                mb.add_box((sx, sy, 0.405), (0.032, 0.24, 0.032), steel_mat)

        mb.add_box((0.0, 0.0, 0.16), (1.00, 0.034, 0.034), steel_mat)
        for sy in (-0.28, 0.28):
            mb.add_box((0.0, sy, 0.685), (1.00, 0.032, 0.032), steel_mat)

        for i in range(4):
            sy = -0.27 + i * 0.18
            mb.add_tapered_box((0.0, sy, 0.722), (1.22, 0.162, 0.034), (1.20, 0.154, 0.034), wood_mat)

        for side in (-1.0, 1.0):
            mb.add_box((0.0, side * 0.56, 0.40), (1.00, 0.028, 0.028), steel_mat)
            for bi in (-0.058, 0.058):
                mb.add_tapered_box((0.0, side * 0.56 + bi, 0.435), (1.20, 0.106, 0.030), (1.18, 0.098, 0.030), wood_mat)
        return mb.finalize("canteen_table_set")

    def _build_market_umbrella(self, color: str) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        canopy_mat = (
            self._pick("mat_sign_red_header", fallback_rgba=(0.82, 0.14, 0.14, 1.0), roughness=0.66)
            if color == "red"
            else self._pick("mat_metal_shed_blue", fallback_rgba=(0.14, 0.42, 0.80, 1.0), roughness=0.66)
        )
        pole_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.20, 0.21, 0.24, 1.0), roughness=0.42, metallic=0.76)
        base_mat = self._pick("mat_stone_bench", fallback_rgba=(0.62, 0.61, 0.58, 1.0), roughness=0.84)
        trim_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.95, 0.94, 0.90, 1.0), roughness=0.68)

        mb.add_cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.11), 0.27, 0.25, base_mat, segments=12, smooth=False)
        mb.add_cylinder((0.0, 0.0, 0.11), (0.0, 0.0, 0.16), 0.23, 0.12, base_mat, segments=12, smooth=True)
        mb.add_cylinder((0.0, 0.0, 0.15), (0.0, 0.0, 0.34), 0.044, 0.042, pole_mat, segments=10)
        mb.add_cylinder((0.0, 0.0, 0.34), (0.0, 0.0, 2.52), 0.028, 0.025, pole_mat, segments=10)
        mb.add_cylinder((0.0, 0.0, 1.72), (0.0, 0.0, 1.84), 0.042, 0.042, pole_mat, segments=10)

        ribs = 8
        n_ring = ribs * 2
        rings_prof: list[list[tuple[float, float, float]]] = []
        ring_defs = [
            (0.24, 2.48, 1.00),
            (0.62, 2.34, 0.985),
            (1.00, 2.18, 0.975),
            (1.32, 2.02, 0.965),
        ]
        for r_nom, z_nom, sag in ring_defs:
            ring = []
            for k in range(n_ring):
                ang = (2.0 * math.pi * k) / n_ring
                is_mid = k % 2 == 1
                r = r_nom * (sag if is_mid else 1.0)
                z = z_nom - (0.022 if is_mid else 0.0)
                ring.append((r * math.cos(ang), r * math.sin(ang), z))
            rings_prof.append(ring)
        mb.add_loft_profiles(rings_prof, canopy_mat, cap_start=False, cap_end=False, smooth=True)

        val_top = rings_prof[-1]
        val_bot = []
        for k in range(n_ring):
            ang = (2.0 * math.pi * k) / n_ring
            is_mid = k % 2 == 1
            r = 1.32 * (0.965 if is_mid else 1.0)
            z = 1.86 if is_mid else 1.91
            val_bot.append((r * math.cos(ang), r * math.sin(ang), z))
        mb.add_loft_profiles([val_top, val_bot], canopy_mat, cap_start=False, cap_end=False, smooth=True)

        vent_rings = [
            [(0.34 * math.cos(2 * math.pi * k / ribs), 0.34 * math.sin(2 * math.pi * k / ribs), 2.49) for k in range(ribs)],
            [(0.16 * math.cos(2 * math.pi * k / ribs), 0.16 * math.sin(2 * math.pi * k / ribs), 2.58) for k in range(ribs)],
            [(0.03 * math.cos(2 * math.pi * k / ribs), 0.03 * math.sin(2 * math.pi * k / ribs), 2.62) for k in range(ribs)],
        ]
        mb.add_loft_profiles(vent_rings, canopy_mat, cap_start=False, cap_end=True, smooth=True)
        mb.add_cylinder((0.0, 0.0, 2.61), (0.0, 0.0, 2.68), 0.022, 0.008, trim_mat, segments=8)

        for s in range(ribs):
            ang = (2.0 * math.pi * s) / ribs
            ca, sa = math.cos(ang), math.sin(ang)
            mb.add_cylinder((0.0, 0.0, 2.50), (1.30 * ca, 1.30 * sa, 2.01), 0.009, 0.007, pole_mat, segments=5)
            mb.add_cylinder((0.0, 0.0, 1.78), (0.76 * ca, 0.76 * sa, 2.25), 0.008, 0.007, pole_mat, segments=5)
        return mb.finalize(f"market_umbrella_{color}")

    def _build_pepsi_vending_machine(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        body_mat = self._pick("mat_bleacher_blue", fallback_rgba=(0.08, 0.30, 0.72, 1.0), roughness=0.36, metallic=0.28)
        front_mat = self._pick("mat_pepsi_front", fallback_rgba=(0.76, 0.88, 0.98, 1.0), roughness=0.18)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.10, 0.11, 0.14, 1.0), roughness=0.45, metallic=0.62)
        red_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.82, 0.14, 0.16, 1.0), roughness=0.34)
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.82, 0.84, 0.87, 1.0), roughness=0.22, metallic=0.88)

        for sx in (-0.42, 0.42):
            for sy in (-0.34, 0.34):
                mb.add_cylinder((sx, sy, 0.0), (sx, sy, 0.04), 0.028, 0.028, dark_mat, segments=8)
        mb.add_box((0.0, 0.0, 0.07), (0.90, 0.74, 0.06), dark_mat)
        mb.add_box((0.0, 0.0, 0.96), (0.95, 0.78, 1.74), body_mat)
        mb.add_box((0.0, -0.392, 1.72), (0.86, 0.036, 0.18), red_mat)
        mb.add_box((-0.09, -0.392, 1.05), (0.64, 0.035, 1.08), front_mat)
        for sz in (0.68, 0.90, 1.12, 1.34):
            mb.add_box((-0.09, -0.412, sz), (0.62, 0.012, 0.018), dark_mat)
        mb.add_box((0.33, -0.398, 1.10), (0.14, 0.028, 0.46), dark_mat)
        mb.add_box((0.33, -0.415, 1.22), (0.09, 0.012, 0.11), inox_mat)
        mb.add_box((0.33, -0.415, 1.04), (0.08, 0.012, 0.06), red_mat)
        mb.add_box((-0.04, -0.388, 0.29), (0.72, 0.06, 0.28), dark_mat)
        mb.add_box((-0.04, -0.420, 0.31), (0.64, 0.014, 0.20), inox_mat, rot_deg=(12.0, 0.0, 0.0))
        return mb.finalize("pepsi_vending_machine")

    def _build_pepsi_vending_green(self) -> bpy.types.Mesh:
        """Iconic HCMUE Sảnh B emerald-green Pepsi beverage vending machine body (front UV graphic placed cleanly via add_uv_quad)."""
        mb = _MeshBuilder()
        body_mat = self._pick("mat_sanhb_pepsi_green", fallback_rgba=(0.025, 0.34, 0.12, 1.0), roughness=0.28, metallic=0.20)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.10, 0.11, 0.14, 1.0), roughness=0.45, metallic=0.62)
        inox_mat = self._pick("mat_chrome_inox", fallback_rgba=(0.82, 0.84, 0.87, 1.0), roughness=0.22, metallic=0.88)

        for sx in (-0.42, 0.42):
            for sy in (-0.34, 0.34):
                mb.add_cylinder((sx, sy, 0.0), (sx, sy, 0.04), 0.028, 0.028, dark_mat, segments=8)
        mb.add_box((0.0, 0.0, 0.07), (0.92, 0.76, 0.06), dark_mat)
        mb.add_box((0.0, 0.0, 0.98), (0.98, 0.80, 1.78), body_mat)
        mb.add_box((0.0, -0.398, 0.28), (0.74, 0.04, 0.26), dark_mat)
        mb.add_box((0.0, -0.418, 0.30), (0.64, 0.012, 0.18), inox_mat, rot_deg=(10.0, 0.0, 0.0))
        return mb.finalize("pepsi_vending_green")

    def _build_grab_kiosk_totem(self) -> bpy.types.Mesh:
        """Freestanding emerald-green & white Grab digital kiosk housing (clean flat front for unobstructed UV screen quad)."""
        mb = _MeshBuilder()
        green_mat = self._pick("mat_sanhb_pepsi_green", fallback_rgba=(0.025, 0.38, 0.14, 1.0), roughness=0.28)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.10, 0.11, 0.13, 1.0), roughness=0.38, metallic=0.65)
        white_mat = self._pick("mat_wall_block_b_white", fallback_rgba=(0.95, 0.96, 0.95, 1.0), roughness=0.36)
        mb.add_box((0.0, 0.0, 0.025), (0.78, 0.44, 0.05), dark_mat)
        mb.add_box((0.0, 0.0, 0.42), (0.68, 0.16, 0.74), green_mat)
        mb.add_box((0.0, 0.0, 1.32), (0.68, 0.16, 1.08), white_mat)
        return mb.finalize("grab_kiosk_totem")

    def _build_blue_info_kiosk(self) -> bpy.types.Mesh:
        """Freestanding cobalt-blue HCMUE vertical display kiosk housing (clean flat front for UV screen quad)."""
        mb = _MeshBuilder()
        blue_mat = self._pick("mat_metal_shed_blue", fallback_rgba=(0.10, 0.38, 0.78, 1.0), roughness=0.30, metallic=0.35)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.10, 0.11, 0.13, 1.0), roughness=0.40, metallic=0.65)
        mb.add_box((0.0, 0.0, 0.025), (0.72, 0.40, 0.05), dark_mat)
        mb.add_box((0.0, 0.0, 0.94), (0.64, 0.16, 1.78), blue_mat)
        return mb.finalize("blue_info_kiosk")

    def _build_sanh_b_wall_tv(self) -> bpy.types.Mesh:
        """55-inch black flatscreen TV on steel wall bracket (vertical plane for zero z-fighting with screen quad)."""
        mb = _MeshBuilder()
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.07, 0.08, 0.10, 1.0), roughness=0.28, metallic=0.55)
        mb.add_box((0.0, 0.04, 0.0), (0.46, 0.08, 0.28), dark_mat)
        mb.add_box((0.0, -0.025, 0.0), (1.28, 0.055, 0.76), dark_mat)
        return mb.finalize("sanh_b_wall_tv", ground_z=False)

    def _build_sanh_b_column_fan(self) -> bpy.types.Mesh:
        """Column-mounted oscillating industrial/school electric fan (flush mount plate + circular wire cage + hub + 4 blades)."""
        mb = _MeshBuilder()
        grey_mat = self._pick("mat_sanhb_frame_silver", fallback_rgba=(0.46, 0.49, 0.53, 1.0), roughness=0.36, metallic=0.55)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.12, 0.13, 0.15, 1.0), roughness=0.42, metallic=0.55)
        # Flush steel mount plate & arm
        mb.add_box((0.0, 0.015, 0.0), (0.14, 0.03, 0.24), dark_mat)
        mb.add_cylinder((0.0, 0.0, 0.0), (0.0, -0.18, -0.03), 0.018, 0.018, dark_mat, segments=8)
        # Motor housing + solid central hub
        mb.add_cylinder((0.0, -0.14, -0.03), (0.0, -0.28, -0.04), 0.070, 0.055, grey_mat, segments=12)
        mb.add_cylinder((0.0, -0.28, -0.04), (0.0, -0.33, -0.04), 0.058, 0.052, dark_mat, segments=12)
        # Concentric outer & inner circular guard rings + 4 radial struts (clean fan silhouette!)
        for ring_r, wire_r in ((0.24, 0.010), (0.14, 0.007)):
            n_seg = 16
            for i in range(n_seg):
                a0 = 2.0 * math.pi * i / n_seg
                a1 = 2.0 * math.pi * ((i + 1) % n_seg) / n_seg
                p0 = (ring_r * math.cos(a0), -0.31, -0.04 + ring_r * math.sin(a0))
                p1 = (ring_r * math.cos(a1), -0.31, -0.04 + ring_r * math.sin(a1))
                mb.add_cylinder(p0, p1, wire_r, wire_r, grey_mat, segments=5)
        for bi in range(4):
            rad = math.radians(bi * 90.0)
            ca, sa = math.cos(rad), math.sin(rad)
            mb.add_cylinder((0.0, -0.30, -0.04), (0.24 * ca, -0.31, -0.04 + 0.24 * sa), 0.006, 0.006, grey_mat, segments=5)
            # Rounded compact fan blades inside the cage
            ang_b = math.radians(bi * 90.0 + 45.0)
            mb.add_box((0.11 * math.cos(ang_b), -0.305, -0.04 + 0.11 * math.sin(ang_b)), (0.12, 0.012, 0.075), dark_mat, rot_deg=(0.0, -(bi * 90.0 + 45.0), 0.0))
        return mb.finalize("sanh_b_column_fan", ground_z=False)

    def _build_fire_extinguisher(self) -> bpy.types.Mesh:
        """Red steel floor fire extinguisher beside Sảnh B Pepsi machine & staircase."""
        mb = _MeshBuilder()
        red_mat = self._pick("mat_sanhb_fire_red", "mat_sign_red_header", fallback_rgba=(0.78, 0.08, 0.08, 1.0), roughness=0.26, metallic=0.35)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.10, 0.11, 0.12, 1.0), roughness=0.45, metallic=0.60)
        inox_mat = self._pick("mat_chrome_inox", fallback_rgba=(0.82, 0.84, 0.86, 1.0), roughness=0.22, metallic=0.88)
        mb.add_cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.44), 0.082, 0.082, red_mat, segments=14)
        mb.add_cylinder((0.0, 0.0, 0.44), (0.0, 0.0, 0.50), 0.082, 0.030, red_mat, segments=14)
        mb.add_cylinder((0.0, 0.0, 0.50), (0.0, 0.0, 0.56), 0.022, 0.022, inox_mat, segments=10)
        mb.add_box((0.035, 0.0, 0.565), (0.11, 0.022, 0.026), dark_mat, rot_deg=(0.0, -14.0, 0.0))
        mb.add_cylinder((-0.07, -0.02, 0.52), (-0.11, -0.04, 0.24), 0.012, 0.014, dark_mat, segments=6)
        mb.add_cylinder((-0.11, -0.04, 0.24), (-0.12, -0.06, 0.14), 0.016, 0.032, dark_mat, segments=8)
        return mb.finalize("fire_extinguisher")

    def _build_green_school_bin(self) -> bpy.types.Mesh:
        """Molded green plastic HCMUE campus trash bin with flip lid."""
        mb = _MeshBuilder()
        bin_mat = self._pick("mat_sanhb_bin_green", fallback_rgba=(0.11, 0.52, 0.23, 1.0), roughness=0.44)
        white_mat = self._pick("mat_wall_block_b_white", fallback_rgba=(0.94, 0.95, 0.94, 1.0), roughness=0.52)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.16, 1.0), roughness=0.60)
        mb.add_tapered_box((0.0, 0.0, 0.30), (0.40, 0.36, 0.60), (0.46, 0.42, 0.60), bin_mat)
        mb.add_box((0.0, 0.0, 0.625), (0.48, 0.44, 0.05), bin_mat)
        mb.add_tapered_box((0.0, 0.0, 0.72), (0.46, 0.42, 0.14), (0.38, 0.34, 0.14), bin_mat)
        mb.add_box((0.0, -0.195, 0.71), (0.28, 0.03, 0.10), dark_mat)
        mb.add_box((0.0, -0.206, 0.36), (0.26, 0.012, 0.22), white_mat)
        return mb.finalize("green_school_bin")

    def _build_water_dispenser(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.82, 0.84, 0.87, 1.0), roughness=0.22, metallic=0.88)
        bottle_mat = self._pick("mat_glass_block_c_blue", fallback_rgba=(0.24, 0.62, 0.90, 0.68), roughness=0.12)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.18, 1.0), roughness=0.52)
        red_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.82, 0.14, 0.14, 1.0), roughness=0.38)
        blue_mat = self._pick("mat_bleacher_blue", fallback_rgba=(0.14, 0.42, 0.82, 1.0), roughness=0.38)

        mb.add_box((0.0, 0.0, 0.025), (0.38, 0.38, 0.05), dark_mat)
        mb.add_box((0.0, 0.0, 0.46), (0.40, 0.40, 0.84), inox_mat)
        mb.add_box((0.0, -0.195, 0.72), (0.30, 0.04, 0.24), dark_mat)
        mb.add_box((0.0, -0.215, 0.61), (0.28, 0.075, 0.032), dark_mat)
        mb.add_box((0.0, -0.215, 0.628), (0.25, 0.06, 0.008), inox_mat)
        mb.add_cylinder((-0.07, -0.20, 0.79), (-0.07, -0.245, 0.79), 0.015, 0.012, red_mat, segments=8)
        mb.add_cylinder((0.07, -0.20, 0.79), (0.07, -0.245, 0.79), 0.015, 0.012, blue_mat, segments=8)
        mb.add_cylinder((0.0, 0.0, 0.875), (0.0, 0.0, 0.91), 0.155, 0.145, dark_mat, segments=14)

        jug_pts = [(0.0, 0.0, z) for z in (0.90, 0.96, 1.04, 1.08, 1.16, 1.24, 1.29, 1.34)]
        jug_r = [0.135, 0.142, 0.132, 0.142, 0.138, 0.118, 0.052, 0.042]
        mb.add_ring_tube(jug_pts, jug_r, bottle_mat, segments=14, cap=True, smooth=True)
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
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.80, 0.82, 0.85, 1.0), roughness=0.24, metallic=0.88)
        glass_mat = self._pick("mat_glass_canopy", fallback_rgba=(0.72, 0.86, 0.92, 0.48), roughness=0.10)
        red_mat = self._pick("mat_sign_red_header", fallback_rgba=(0.80, 0.16, 0.14, 1.0), roughness=0.58)
        cream_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.96, 0.93, 0.84, 1.0), roughness=0.62)
        meat_mat = self._pick("mat_wall_terracotta", fallback_rgba=(0.66, 0.34, 0.20, 1.0), roughness=0.78)
        tire_mat = self._pick("mat_rubber_tire", fallback_rgba=(0.10, 0.10, 0.11, 1.0), roughness=0.88)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.16, 0.17, 0.20, 1.0), roughness=0.48, metallic=0.68)

        for sx in (-0.64, 0.64):
            for sy in (-0.32, 0.32):
                mb.add_wheel((sx, sy, 0.10), 0.10, 0.05, tire_mat, inox_mat, segments=10, axis="y")
                mb.add_box((sx, sy, 0.16), (0.04, 0.07, 0.08), dark_mat)
        mb.add_box((0.0, 0.0, 0.54), (1.48, 0.72, 0.68), inox_mat)
        mb.add_box((0.0, 0.0, 0.895), (1.54, 0.78, 0.035), inox_mat)
        mb.add_cylinder((-0.80, -0.26, 0.86), (-0.80, 0.26, 0.86), 0.016, 0.016, inox_mat, segments=6)
        mb.add_box((-0.24, 0.0, 1.18), (0.84, 0.60, 0.54), glass_mat)
        for sx in (-0.66, 0.18):
            for sy in (-0.30, 0.30):
                mb.add_cylinder((sx, sy, 0.91), (sx, sy, 1.46), 0.012, 0.012, inox_mat, segments=6)
        mb.add_box((0.54, 0.0, 1.22), (0.08, 0.26, 0.58), dark_mat)
        mb.add_cylinder((0.40, 0.0, 0.94), (0.40, 0.0, 1.46), 0.095, 0.145, meat_mat, segments=12)
        mb.add_cylinder((0.40, 0.0, 0.90), (0.40, 0.0, 1.56), 0.015, 0.015, inox_mat, segments=6)
        for sx in (-0.70, 0.70):
            for sy in (-0.32, 0.32):
                mb.add_cylinder((sx, sy, 0.90), (sx, sy, 1.84), 0.018, 0.018, inox_mat, segments=6)
        for i in range(5):
            ax = -0.62 + i * 0.31
            amat = red_mat if i % 2 == 0 else cream_mat
            mb.add_tapered_box((ax, 0.0, 1.92), (0.31, 0.88, 0.16), (0.31, 0.42, 0.16), amat)
            mb.add_box((ax, -0.44, 1.80), (0.305, 0.018, 0.10), amat)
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
        frame_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.76, 0.78, 0.80, 1.0), roughness=0.28, metallic=0.84)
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
        frame_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.16, 0.18, 0.21, 1.0), roughness=0.42, metallic=0.75)
        green_mat = self._pick("mat_roof_steel_green", fallback_rgba=(0.12, 0.56, 0.28, 1.0), roughness=0.44)
        orange_mat = self._pick("mat_wall_orange_lattice", fallback_rgba=(0.90, 0.42, 0.12, 1.0), roughness=0.44)
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.82, 0.84, 0.86, 1.0), roughness=0.22, metallic=0.90)

        mb.add_box((0.0, 0.0, 0.04), (0.86, 0.44, 0.05), frame_mat)
        for sx in (-0.40, 0.40):
            mb.add_cylinder((sx, 0.0, 0.04), (sx, 0.0, 1.04), 0.022, 0.022, frame_mat, segments=8)
            mb.add_box((sx, 0.0, 0.54), (0.04, 0.04, 0.04), inox_mat)
        mb.add_tapered_box((0.0, 0.0, 1.08), (0.94, 0.52, 0.07), (0.84, 0.20, 0.07), frame_mat)

        for sx, bmat in ((-0.195, green_mat), (0.195, orange_mat)):
            mb.add_tapered_box((sx, 0.0, 0.41), (0.29, 0.32, 0.62), (0.34, 0.37, 0.62), bmat)
            mb.add_box((sx, 0.0, 0.72), (0.355, 0.385, 0.03), frame_mat)
            mb.add_tapered_box((sx, 0.0, 0.82), (0.34, 0.37, 0.16), (0.26, 0.26, 0.16), bmat)
            mb.add_box((sx, -0.175, 0.80), (0.22, 0.025, 0.10), frame_mat, rot_deg=(14.0, 0.0, 0.0))
        return mb.finalize("trash_bin_dual")

    def _build_saigon_street_lamp(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        pole_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.18, 0.20, 0.23, 1.0), roughness=0.40, metallic=0.80)
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.82, 0.84, 0.87, 1.0), roughness=0.22, metallic=0.90)
        lens_mat = self._pick("mat_lamp_globe", fallback_rgba=(0.99, 0.95, 0.80, 1.0), roughness=0.14)

        mb.add_box((0.0, 0.0, 0.025), (0.38, 0.38, 0.05), pole_mat)
        for sx in (-0.14, 0.14):
            for sy in (-0.14, 0.14):
                mb.add_cylinder((sx, sy, 0.045), (sx, sy, 0.085), 0.015, 0.015, inox_mat, segments=6, smooth=False)
        mb.add_cylinder((0.0, 0.0, 0.05), (0.0, 0.0, 0.42), 0.135, 0.108, pole_mat, segments=8, smooth=False)
        mb.add_cylinder((0.0, 0.0, 0.42), (0.0, 0.0, 6.20), 0.102, 0.050, pole_mat, segments=8, smooth=False)
        mb.add_box((0.0, -0.095, 1.15), (0.08, 0.02, 0.28), inox_mat)

        arm = [
            (0.0, 0.0, 6.12),
            (0.0, 0.14, 6.52),
            (0.0, 0.42, 6.86),
            (0.0, 0.82, 7.08),
            (0.0, 1.24, 7.18),
            (0.0, 1.56, 7.19),
        ]
        mb.add_ring_tube(arm, [0.046, 0.042, 0.038, 0.035, 0.032, 0.028], pole_mat, segments=10, smooth=True)
        mb.add_cylinder((0.0, 0.04, 5.72), (0.0, 0.56, 6.92), 0.016, 0.014, pole_mat, segments=6)

        mb.add_tapered_box((0.0, 1.72, 7.19), (0.28, 0.62, 0.075), (0.22, 0.48, 0.065), pole_mat)
        for fi in range(4):
            mb.add_box((0.0, 1.56 + fi * 0.09, 7.235), (0.18, 0.02, 0.02), pole_mat)
        mb.add_box((0.0, 1.74, 7.145), (0.22, 0.46, 0.024), lens_mat)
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
        box_mat = self._pick("mat_wall_cream_white", fallback_rgba=(0.92, 0.92, 0.90, 1.0), roughness=0.48)
        dark_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.14, 0.15, 0.17, 1.0), roughness=0.52, metallic=0.64)
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.78, 0.80, 0.84, 1.0), roughness=0.25, metallic=0.88)

        mb.add_box((0.0, 0.0, 0.31), (0.82, 0.31, 0.55), box_mat)
        mb.add_box((0.0, 0.0, 0.59), (0.84, 0.33, 0.025), box_mat)
        mb.add_box((0.26, -0.158, 0.31), (0.24, 0.012, 0.48), box_mat)

        mb.add_cylinder((-0.14, -0.148, 0.31), (-0.14, -0.174, 0.31), 0.215, 0.215, dark_mat, segments=16)
        mb.add_cylinder((-0.14, -0.168, 0.31), (-0.14, -0.180, 0.31), 0.228, 0.228, box_mat, segments=16, cap=False)
        mb.add_cylinder((-0.14, -0.152, 0.31), (-0.14, -0.170, 0.31), 0.055, 0.055, dark_mat, segments=10)
        for b in range(3):
            ang = math.radians(b * 120.0 + 18.0)
            mb.add_box(
                (-0.14 + 0.10 * math.cos(ang), -0.162, 0.31 + 0.10 * math.sin(ang)),
                (0.16, 0.014, 0.055),
                dark_mat,
                rot_deg=(0.0, math.degrees(ang), 18.0),
            )
        for iz in range(5):
            mb.add_box((-0.14, -0.182, 0.15 + iz * 0.08), (0.40, 0.010, 0.012), box_mat)
        for ix in (-0.24, -0.14, -0.04):
            mb.add_box((ix, -0.181, 0.31), (0.010, 0.010, 0.38), box_mat)

        for iz in range(6):
            mb.add_box((-0.415, 0.0, 0.14 + iz * 0.068), (0.012, 0.24, 0.018), dark_mat)

        for pipe_z in (0.14, 0.20):
            mb.add_cylinder((0.41, -0.02, pipe_z), (0.455, -0.02, pipe_z), 0.016, 0.016, inox_mat, segments=8)
            mb.add_ring_tube(
                [(0.45, -0.02, pipe_z), (0.49, 0.03, pipe_z - 0.01), (0.49, 0.15, pipe_z - 0.02)],
                [0.014, 0.014, 0.014],
                dark_mat,
                segments=6,
            )

        for sx in (-0.29, 0.29):
            mb.add_box((sx, 0.01, 0.022), (0.042, 0.35, 0.032), dark_mat)
            mb.add_box((sx, 0.165, 0.15), (0.042, 0.032, 0.28), dark_mat)
            mb.add_cylinder((sx, -0.08, 0.02), (sx, 0.16, 0.18), 0.012, 0.012, dark_mat, segments=6)
        return mb.finalize("ac_outdoor_unit")

    def _build_rooftop_water_tank(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.84, 0.86, 0.89, 1.0), roughness=0.20, metallic=0.92)
        frame_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.24, 0.26, 0.29, 1.0), roughness=0.44, metallic=0.76)

        tank_pts = [
            (0.0, -1.08, 1.18),
            (0.0, -1.00, 1.18),
            (0.0, -0.92, 1.18),
            (0.0, -0.45, 1.18),
            (0.0, 0.0, 1.18),
            (0.0, 0.45, 1.18),
            (0.0, 0.92, 1.18),
            (0.0, 1.00, 1.18),
            (0.0, 1.08, 1.18),
        ]
        tank_r = [0.34, 0.56, 0.62, 0.62, 0.62, 0.62, 0.62, 0.56, 0.34]
        mb.add_ring_tube(tank_pts, tank_r, inox_mat, segments=18, cap=True, smooth=True)
        for ry in (-0.64, -0.22, 0.22, 0.64):
            mb.add_cylinder((0.0, ry - 0.022, 1.18), (0.0, ry + 0.022, 1.18), 0.635, 0.635, inox_mat, segments=18, cap=False, smooth=True)

        mb.add_cylinder((0.0, 0.0, 1.75), (0.0, 0.0, 1.84), 0.21, 0.21, inox_mat, segments=12, smooth=True)
        mb.add_cylinder((0.0, 0.0, 1.84), (0.0, 0.0, 1.87), 0.23, 0.22, inox_mat, segments=12, smooth=True)
        mb.add_cylinder((0.0, 0.65, 1.76), (0.0, 0.65, 1.92), 0.024, 0.024, inox_mat, segments=8)
        mb.add_cylinder((0.0, -0.78, 0.60), (0.0, -0.78, 0.38), 0.026, 0.026, inox_mat, segments=8)

        for sy in (-0.64, 0.0, 0.64):
            mb.add_box((0.0, sy, 0.56), (1.16, 0.055, 0.055), frame_mat)
            for sgn in (-1.0, 1.0):
                mb.add_cylinder((sgn * 0.56, sy, 0.0), (sgn * 0.50, sy, 0.60), 0.030, 0.030, frame_mat, segments=6)
                mb.add_cylinder((sgn * 0.52, sy, 0.58), (sgn * 0.58, sy, 0.92), 0.024, 0.024, frame_mat, segments=6)
                mb.add_box((sgn * 0.56, sy, 0.014), (0.09, 0.09, 0.028), frame_mat)
        for sx in (-0.53, 0.53):
            mb.add_box((sx, 0.0, 0.26), (0.04, 1.32, 0.04), frame_mat)
            mb.add_box((sx * 0.96, 0.0, 0.56), (0.04, 1.32, 0.04), frame_mat)
        return mb.finalize("rooftop_water_tank")

    def _build_solar_water_heater(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        inox_mat = self._pick("mat_chrome_inox", "mat_chrome_metal", fallback_rgba=(0.84, 0.86, 0.89, 1.0), roughness=0.20, metallic=0.92)
        tube_mat = self._pick("mat_glass_dark_curtain", fallback_rgba=(0.08, 0.12, 0.20, 1.0), roughness=0.10, metallic=0.45)
        frame_mat = self._pick("mat_metal_iron_black", fallback_rgba=(0.24, 0.26, 0.29, 1.0), roughness=0.44, metallic=0.74)

        hdr_pts = [(-0.94, 0.52, 1.04), (-0.88, 0.52, 1.04), (0.88, 0.52, 1.04), (0.94, 0.52, 1.04)]
        mb.add_ring_tube(hdr_pts, [0.15, 0.235, 0.235, 0.15], inox_mat, segments=14, cap=True, smooth=True)
        mb.add_cylinder((0.76, 0.52, 1.24), (0.76, 0.52, 1.46), 0.018, 0.018, inox_mat, segments=6)

        for sx in (-0.74, 0.74):
            mb.add_cylinder((sx, 0.52, 0.0), (sx, 0.52, 0.98), 0.024, 0.024, frame_mat, segments=6)
            mb.add_cylinder((sx, -0.82, 0.0), (sx, -0.82, 0.24), 0.024, 0.024, frame_mat, segments=6)
            mb.add_cylinder((sx, -0.82, 0.24), (sx, 0.52, 0.98), 0.024, 0.024, frame_mat, segments=6)
            mb.add_cylinder((sx, -0.82, 0.02), (sx, 0.52, 0.02), 0.020, 0.020, frame_mat, segments=6)
            mb.add_box((sx, 0.52, 0.012), (0.08, 0.08, 0.024), frame_mat)
            mb.add_box((sx, -0.82, 0.012), (0.08, 0.08, 0.024), frame_mat)
        mb.add_cylinder((-0.74, 0.52, 0.18), (0.74, 0.52, 0.86), 0.016, 0.016, frame_mat, segments=6)
        mb.add_cylinder((0.74, 0.52, 0.18), (-0.74, 0.52, 0.86), 0.016, 0.016, frame_mat, segments=6)

        for i in range(14):
            tx = -0.78 + i * 0.12
            mb.add_cylinder((tx, -0.82, 0.25), (tx, 0.46, 0.96), 0.029, 0.029, tube_mat, segments=8, smooth=True)
            mb.add_cylinder((tx, 0.36, 0.905), (tx, 0.44, 0.95), 0.036, 0.036, frame_mat, segments=8)
        mb.add_box((0.0, -0.84, 0.23), (1.72, 0.11, 0.075), inox_mat)
        return mb.finalize("solar_water_heater")

    def _build_potted_bougainvillea(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        pot_mat = self._pick("mat_wall_terracotta", fallback_rgba=(0.74, 0.40, 0.28, 1.0), roughness=0.76)
        soil_mat = self._pick("mat_bark_trunk", fallback_rgba=(0.24, 0.18, 0.12, 1.0), roughness=0.94)
        leaf_mat = self._pick("mat_foliage_canopy", fallback_rgba=(0.18, 0.48, 0.20, 1.0), roughness=0.82)
        flower_mat = self._pick("mat_bougainvillea", "mat_bougainvillea_magenta", fallback_rgba=(0.86, 0.16, 0.48, 1.0), roughness=0.70)

        pot_pts = [(0.0, 0.0, z) for z in (0.0, 0.04, 0.22, 0.39, 0.41, 0.46, 0.465)]
        pot_r = [0.165, 0.18, 0.235, 0.275, 0.305, 0.305, 0.265]
        mb.add_ring_tube(pot_pts, pot_r, pot_mat, segments=14, cap=True, smooth=True)
        mb.add_cylinder((0.0, 0.0, 0.41), (0.0, 0.0, 0.445), 0.255, 0.245, soil_mat, segments=12, smooth=True)

        rng = random.Random(17)
        for i in range(4):
            ang = math.radians(i * 90.0 + rng.uniform(-18.0, 18.0))
            ca, sa = math.cos(ang), math.sin(ang)
            p0 = (0.03 * ca, 0.03 * sa, 0.43)
            p1 = (0.11 * ca, 0.11 * sa, 0.66)
            p2 = (0.20 * ca, 0.20 * sa, 0.88 + rng.uniform(-0.05, 0.08))
            mb.add_ring_tube([p0, p1, p2], [0.022, 0.016, 0.010], soil_mat, segments=6, smooth=True)
            for k in range(3):
                off_a = ang + rng.uniform(-0.55, 0.55)
                dist = rng.uniform(0.10, 0.26)
                cz = 0.72 + k * 0.12 + rng.uniform(-0.05, 0.06)
                mb.add_leaf_tuft(
                    (dist * math.cos(off_a), dist * math.sin(off_a), cz),
                    rng.uniform(0.14, 0.20),
                    rng.uniform(0.13, 0.19),
                    rng.uniform(0.08, 0.13),
                    leaf_mat,
                    rot_deg=(rng.uniform(-28, 28), rng.uniform(-28, 28), rng.uniform(0, 360)),
                    seed=100 + i * 10 + k,
                    sides=6,
                )

        for i in range(10):
            ang = (2.0 * math.pi * i) / 10.0 + rng.uniform(-0.22, 0.22)
            rad = rng.uniform(0.06, 0.28)
            cz = rng.uniform(0.76, 1.12)
            mb.add_leaf_tuft(
                (rad * math.cos(ang), rad * math.sin(ang), cz),
                rng.uniform(0.09, 0.14),
                rng.uniform(0.08, 0.13),
                rng.uniform(0.06, 0.10),
                flower_mat,
                rot_deg=(rng.uniform(-35, 35), rng.uniform(-35, 35), rng.uniform(0, 360)),
                seed=240 + i,
                sides=6,
            )
        return mb.finalize("potted_bougainvillea")

    def _load_realistic_tree_glb(self, asset_key: str, glb_filename: str, scale: float = 1.0) -> bpy.types.Mesh:
        glb_path = TREES_REALISTIC_DIR / glb_filename
        if not glb_path.is_file():
            raise FileNotFoundError(f"Missing CC0 realistic tree GLB: {glb_path}")

        before_objs = set(bpy.data.objects)
        before_imgs = set(bpy.data.images)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))

        new_objs = [o for o in bpy.data.objects if o not in before_objs]
        for img in bpy.data.images:
            if img not in before_imgs and img.packed_file is None:
                try:
                    img.pack()
                except Exception:
                    pass

        mesh_objs = [o for o in new_objs if o.type == "MESH" and o.data is not None]
        if not mesh_objs:
            raise RuntimeError(f"No mesh found inside tree GLB: {glb_path}")

        bpy.context.view_layer.update()
        target_obj = mesh_objs[0]
        if len(mesh_objs) > 1:
            bpy.ops.object.select_all(action="DESELECT")
            for mo in mesh_objs:
                mo.select_set(True)
            bpy.context.view_layer.objects.active = target_obj
            bpy.ops.object.join()

        mesh = target_obj.data.copy()
        mat_xform = Matrix.Diagonal((scale, scale, scale, 1.0)) @ target_obj.matrix_world
        mesh.transform(mat_xform)
        if mesh.vertices:
            min_z = min(v.co.z for v in mesh.vertices)
            if abs(min_z) > 0.01:
                mesh.transform(Matrix.Translation((0.0, 0.0, -min_z)))
        mesh.update()
        mesh.name = f"Asset_{asset_key}"

        for o in list(new_objs):
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        return mesh

    def _build_royal_palm_hq(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        trunk_mat = self._pick("mat_bark_trunk", "mat_palm_trunk", fallback_rgba=(0.64, 0.63, 0.59, 1.0), roughness=0.86)
        shaft_mat = self._pick("mat_foliage_canopy", "mat_palm_crownshaft", fallback_rgba=(0.24, 0.56, 0.24, 1.0), roughness=0.60)
        frond_mat = self._pick("mat_foliage_canopy", fallback_rgba=(0.18, 0.48, 0.20, 1.0), roughness=0.80)

        trunk_pts = [
            (0.0, 0.0, 0.0),
            (0.02, -0.01, 0.75),
            (0.03, -0.02, 1.70),
            (0.02, 0.0, 2.85),
            (0.0, 0.02, 4.00),
            (-0.02, 0.02, 5.15),
            (-0.01, 0.01, 6.30),
            (0.0, 0.0, 7.50),
            (0.0, 0.0, 8.75),
        ]
        trunk_r = [0.33, 0.27, 0.285, 0.295, 0.275, 0.245, 0.215, 0.190, 0.175]
        mb.add_organic_trunk(
            trunk_pts,
            trunk_r,
            trunk_mat,
            segments=12,
            flute_count=6,
            flute_amp=0.06,
            flute_decay_rings=2,
            undulation=0.018,
            seed=701,
        )

        shaft_pts = [(0.0, 0.0, 8.70), (0.0, 0.0, 9.20), (0.0, 0.0, 9.95), (0.0, 0.0, 10.58)]
        mb.add_ring_tube(shaft_pts, [0.195, 0.205, 0.185, 0.155], shaft_mat, segments=12, cap=True, smooth=True)
        mb.add_cylinder((0.0, 0.0, 10.50), (0.0, 0.0, 11.75), 0.045, 0.010, shaft_mat, segments=6)

        tiers = [
            (8, 10.32, 0.85, 1.75, 3.25, 12, 0.0),
            (6, 10.54, 1.45, 1.05, 2.75, 11, 0.39),
        ]
        for count, z_base, arch_h, droop, length, pairs, phase in tiers:
            for i in range(count):
                ang = (2.0 * math.pi * i) / count + phase
                mb.add_palm_frond(
                    (0.0, 0.0, z_base),
                    yaw_rad=ang,
                    length=length,
                    arch_height=arch_h,
                    droop=droop,
                    leaflet_pairs=pairs,
                    frond_mat=frond_mat,
                    rachis_mat=shaft_mat,
                )
        return mb.finalize("royal_palm_hq")

    def _build_botanical_tree(self, variant: str) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        bark_mat = self._pick("mat_bark_trunk", fallback_rgba=(0.38, 0.28, 0.20, 1.0), roughness=0.90)
        leaf_dark = self._pick("mat_foliage_dark", "mat_foliage_canopy", fallback_rgba=(0.14, 0.38, 0.16, 1.0), roughness=0.86)
        leaf_light = self._pick("mat_foliage_canopy", fallback_rgba=(0.24, 0.56, 0.22, 1.0), roughness=0.80)

        rng = random.Random({"a": 101, "b": 202, "c": 303}[variant])

        if variant == "a":
            trunk_pts = [
                (0.0, 0.0, 0.0),
                (0.04, -0.05, 0.95),
                (-0.06, 0.08, 2.15),
                (-0.04, 0.05, 3.20),
            ]
            mb.add_organic_trunk(trunk_pts, [0.46, 0.33, 0.28, 0.24], bark_mat, segments=10, flute_count=5, flute_amp=0.20, seed=101)
            fork_pt = Vector(trunk_pts[-1])
            for b in range(5):
                ang = (2.0 * math.pi * b) / 5.0 + rng.uniform(-0.20, 0.20)
                ca, sa = math.cos(ang), math.sin(ang)
                mid = fork_pt + Vector((ca * 1.45, sa * 1.45, rng.uniform(1.4, 2.0)))
                tip = fork_pt + Vector((ca * rng.uniform(2.7, 3.3), sa * rng.uniform(2.7, 3.3), rng.uniform(2.7, 3.4)))
                mb.add_ring_tube([fork_pt, mid, tip], [0.17, 0.12, 0.065], bark_mat, segments=7)
                for sgn in (-1.0, 1.0):
                    sub_a = ang + sgn * rng.uniform(0.38, 0.65)
                    sub_tip = mid + Vector((math.cos(sub_a) * rng.uniform(1.4, 2.1), math.sin(sub_a) * rng.uniform(1.4, 2.1), rng.uniform(1.2, 2.0)))
                    mb.add_ring_tube([mid, sub_tip], [0.095, 0.042], bark_mat, segments=6)
                    for k in range(3):
                        off = Vector((rng.uniform(-0.65, 0.65), rng.uniform(-0.65, 0.65), rng.uniform(0.05, 0.65)))
                        mb.add_leaf_tuft(
                            sub_tip + off,
                            rng.uniform(0.72, 1.05),
                            rng.uniform(0.68, 0.98),
                            rng.uniform(0.32, 0.48),
                            leaf_light if k > 0 else leaf_dark,
                            rot_deg=(rng.uniform(-16, 16), rng.uniform(-16, 16), rng.uniform(0, 360)),
                            seed=1100 + b * 20 + k + (0 if sgn < 0 else 7),
                            sides=7,
                        )
                mb.add_leaf_tuft(
                    tip + Vector((0.0, 0.0, 0.25)),
                    rng.uniform(0.85, 1.15),
                    rng.uniform(0.78, 1.05),
                    rng.uniform(0.34, 0.50),
                    leaf_light,
                    rot_deg=(rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 360)),
                    seed=1300 + b,
                    sides=7,
                )
            for c_i in range(6):
                ca_ang = (2.0 * math.pi * c_i) / 6.0
                r_c = rng.uniform(0.5, 1.6)
                mb.add_leaf_tuft(
                    (r_c * math.cos(ca_ang), r_c * math.sin(ca_ang), rng.uniform(7.5, 8.4)),
                    rng.uniform(0.90, 1.25),
                    rng.uniform(0.85, 1.15),
                    rng.uniform(0.36, 0.52),
                    leaf_light,
                    rot_deg=(rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(0, 360)),
                    seed=1400 + c_i,
                    sides=7,
                )

        elif variant == "b":
            trunk_pts = [
                (0.0, 0.0, 0.0),
                (-0.03, 0.04, 1.5),
                (0.04, -0.02, 3.6),
                (0.02, 0.03, 5.8),
                (0.0, 0.0, 7.9),
            ]
            mb.add_organic_trunk(trunk_pts, [0.48, 0.34, 0.28, 0.20, 0.11], bark_mat, segments=10, flute_count=5, flute_amp=0.18, seed=202)
            tier_specs = [
                (4.1, 5, 2.8, 0.45, 0.13),
                (6.0, 5, 2.3, 0.55, 0.10),
                (7.7, 4, 1.5, 0.70, 0.07),
            ]
            t_seed = 2100
            for tz, nb, reach, rise, br in tier_specs:
                origin = Vector((0.0, 0.0, tz))
                phase = rng.uniform(0.0, 1.2)
                for b in range(nb):
                    ang = (2.0 * math.pi * b) / nb + phase + rng.uniform(-0.18, 0.18)
                    ca, sa = math.cos(ang), math.sin(ang)
                    mid = origin + Vector((ca * reach * 0.55, sa * reach * 0.55, rise * 0.45))
                    tip = origin + Vector((ca * reach, sa * reach, rise))
                    mb.add_ring_tube([origin, mid, tip], [br, br * 0.65, br * 0.32], bark_mat, segments=6)
                    for k, pt in enumerate((mid, tip)):
                        for j in range(2):
                            t_seed += 1
                            off = Vector((rng.uniform(-0.55, 0.55), rng.uniform(-0.55, 0.55), rng.uniform(0.10, 0.45)))
                            mb.add_leaf_tuft(
                                pt + off,
                                rng.uniform(0.75, 1.10),
                                rng.uniform(0.70, 1.00),
                                rng.uniform(0.24, 0.38),
                                leaf_dark if (k == 0 and j == 0) else leaf_light,
                                rot_deg=(rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(0, 360)),
                                seed=t_seed,
                                sides=7,
                            )
            for k in range(4):
                mb.add_leaf_tuft(
                    (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(8.8, 9.6)),
                    rng.uniform(0.85, 1.15),
                    rng.uniform(0.80, 1.10),
                    rng.uniform(0.32, 0.48),
                    leaf_light,
                    rot_deg=(rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(0, 360)),
                    seed=2600 + k,
                    sides=7,
                )

        else:
            trunk_pts = [
                (0.0, 0.0, 0.0),
                (0.03, 0.03, 1.3),
                (-0.04, 0.05, 2.8),
                (-0.02, 0.02, 4.3),
            ]
            mb.add_organic_trunk(trunk_pts, [0.40, 0.28, 0.23, 0.19], bark_mat, segments=10, flute_count=4, flute_amp=0.16, seed=303)
            fork_pt = Vector(trunk_pts[-1])
            for b in range(5):
                ang = (2.0 * math.pi * b) / 5.0 + rng.uniform(-0.22, 0.22)
                ca, sa = math.cos(ang), math.sin(ang)
                mid = fork_pt + Vector((ca * 1.15, sa * 1.15, rng.uniform(1.4, 2.0)))
                tip = fork_pt + Vector((ca * rng.uniform(1.9, 2.4), sa * rng.uniform(1.9, 2.4), rng.uniform(2.5, 3.2)))
                mb.add_ring_tube([fork_pt, mid, tip], [0.14, 0.095, 0.05], bark_mat, segments=7)
                for sgn in (-1.0, 1.0):
                    sub_a = ang + sgn * rng.uniform(0.35, 0.60)
                    sub_tip = mid + Vector((math.cos(sub_a) * rng.uniform(1.0, 1.5), math.sin(sub_a) * rng.uniform(1.0, 1.5), rng.uniform(1.2, 1.9)))
                    mb.add_ring_tube([mid, sub_tip], [0.075, 0.038], bark_mat, segments=6)
                    for k in range(2):
                        off = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0.05, 0.55)))
                        mb.add_leaf_tuft(
                            sub_tip + off,
                            rng.uniform(0.68, 0.96),
                            rng.uniform(0.64, 0.92),
                            rng.uniform(0.38, 0.56),
                            leaf_dark if k == 0 else leaf_light,
                            rot_deg=(rng.uniform(-22, 22), rng.uniform(-22, 22), rng.uniform(0, 360)),
                            seed=3100 + b * 20 + k + (0 if sgn < 0 else 5),
                            sides=7,
                        )
                mb.add_leaf_tuft(
                    tip + Vector((0.0, 0.0, 0.3)),
                    rng.uniform(0.78, 1.02),
                    rng.uniform(0.72, 0.96),
                    rng.uniform(0.42, 0.60),
                    leaf_light,
                    rot_deg=(rng.uniform(-18, 18), rng.uniform(-18, 18), rng.uniform(0, 360)),
                    seed=3300 + b,
                    sides=7,
                )
            for k in range(5):
                ca_ang = (2.0 * math.pi * k) / 5.0
                mb.add_leaf_tuft(
                    (0.75 * math.cos(ca_ang), 0.75 * math.sin(ca_ang), rng.uniform(7.2, 8.0)),
                    rng.uniform(0.82, 1.08),
                    rng.uniform(0.78, 1.02),
                    rng.uniform(0.42, 0.58),
                    leaf_light,
                    rot_deg=(rng.uniform(-16, 16), rng.uniform(-16, 16), rng.uniform(0, 360)),
                    seed=3400 + k,
                    sides=7,
                )

        return mb.finalize(f"botanical_tree_{variant}")

    def _build_baobab_hero_tree(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        bark_mat = self._pick("mat_bark_trunk", "mat_baobab_bark", fallback_rgba=(0.54, 0.50, 0.46, 1.0), roughness=0.88)
        leaf_dark = self._pick("mat_foliage_dark", "mat_foliage_canopy", fallback_rgba=(0.16, 0.40, 0.16, 1.0), roughness=0.86)
        leaf_light = self._pick("mat_foliage_canopy", fallback_rgba=(0.24, 0.54, 0.22, 1.0), roughness=0.80)

        trunk_pts = [
            (0.0, 0.0, 0.0),
            (0.03, -0.02, 0.75),
            (0.05, -0.04, 1.65),
            (0.01, 0.02, 2.75),
            (-0.04, 0.05, 3.85),
            (-0.02, 0.02, 4.90),
            (0.0, 0.0, 5.75),
        ]
        trunk_r = [1.22, 1.02, 0.96, 1.06, 0.98, 0.80, 0.64]
        mb.add_organic_trunk(
            trunk_pts,
            trunk_r,
            bark_mat,
            segments=14,
            flute_count=6,
            flute_amp=0.22,
            flute_decay_rings=3,
            undulation=0.045,
            seed=1993,
        )

        rng = random.Random(1993)
        crown_origin = Vector((0.0, 0.0, 5.45))
        tuft_seed = 4000
        for i in range(7):
            ang = (2.0 * math.pi * i) / 7.0 + rng.uniform(-0.16, 0.16)
            ca, sa = math.cos(ang), math.sin(ang)
            p_start = crown_origin + Vector((ca * 0.28, sa * 0.28, rng.uniform(-0.20, 0.25)))
            p_mid = p_start + Vector((ca * rng.uniform(1.4, 1.9), sa * rng.uniform(1.4, 1.9), rng.uniform(1.2, 1.8)))
            p_tip = p_start + Vector((ca * rng.uniform(2.8, 3.6), sa * rng.uniform(2.8, 3.6), rng.uniform(2.3, 3.1)))
            mb.add_ring_tube([p_start, p_mid, p_tip], [0.36, 0.22, 0.11], bark_mat, segments=8)

            for sgn in (-1.0, 1.0):
                sub_a = ang + sgn * rng.uniform(0.32, 0.58)
                sub_mid = p_mid + Vector((math.cos(sub_a) * 0.95, math.sin(sub_a) * 0.95, rng.uniform(0.7, 1.2)))
                sub_tip = p_mid + Vector((math.cos(sub_a) * rng.uniform(1.7, 2.3), math.sin(sub_a) * rng.uniform(1.7, 2.3), rng.uniform(1.3, 2.2)))
                mb.add_ring_tube([p_mid, sub_mid, sub_tip], [0.15, 0.095, 0.048], bark_mat, segments=6)

                for k in range(3):
                    tuft_seed += 1
                    off = Vector((rng.uniform(-0.62, 0.62), rng.uniform(-0.62, 0.62), rng.uniform(-0.08, 0.52)))
                    mb.add_leaf_tuft(
                        sub_tip + off,
                        rng.uniform(0.55, 0.92),
                        rng.uniform(0.50, 0.86),
                        rng.uniform(0.26, 0.42),
                        leaf_dark if k == 0 else leaf_light,
                        rot_deg=(rng.uniform(-22, 22), rng.uniform(-22, 22), rng.uniform(0, 360)),
                        seed=tuft_seed,
                        sides=7,
                    )

            for k in range(2):
                tuft_seed += 1
                off = Vector((rng.uniform(-0.50, 0.50), rng.uniform(-0.50, 0.50), rng.uniform(0.0, 0.48)))
                mb.add_leaf_tuft(
                    p_tip + off,
                    rng.uniform(0.62, 0.95),
                    rng.uniform(0.58, 0.88),
                    rng.uniform(0.28, 0.44),
                    leaf_light,
                    rot_deg=(rng.uniform(-18, 18), rng.uniform(-18, 18), rng.uniform(0, 360)),
                    seed=tuft_seed,
                    sides=7,
                )

        for k in range(8):
            tuft_seed += 1
            ang = (2.0 * math.pi * k) / 8.0 + rng.uniform(-0.20, 0.20)
            r_top = rng.uniform(0.35, 1.85)
            cz = rng.uniform(8.8, 10.1)
            mb.add_leaf_tuft(
                (r_top * math.cos(ang), r_top * math.sin(ang), cz),
                rng.uniform(0.68, 1.02),
                rng.uniform(0.64, 0.96),
                rng.uniform(0.30, 0.46),
                leaf_light if k % 3 != 0 else leaf_dark,
                rot_deg=(rng.uniform(-16, 16), rng.uniform(-16, 16), rng.uniform(0, 360)),
                seed=tuft_seed,
                sides=7,
            )
        return mb.finalize("baobab_hero_tree")

    def _build_hedge_bush(self) -> bpy.types.Mesh:
        mb = _MeshBuilder()
        bark_mat = self._pick("mat_bark_trunk", fallback_rgba=(0.30, 0.22, 0.15, 1.0), roughness=0.92)
        leaf_dark = self._pick("mat_foliage_dark", "mat_foliage_canopy", fallback_rgba=(0.14, 0.40, 0.16, 1.0), roughness=0.88)
        leaf_light = self._pick("mat_foliage_canopy", fallback_rgba=(0.24, 0.56, 0.22, 1.0), roughness=0.82)

        for sx in (-0.22, 0.0, 0.22):
            mb.add_cylinder((sx, 0.0, 0.0), (sx * 1.15, 0.02, 0.34), 0.024, 0.014, bark_mat, segments=5)

        rng = random.Random(71)
        clusters = [
            (-0.32, 0.02, 0.28, 0.26, 0.28, 0.26, leaf_dark),
            (0.32, -0.02, 0.27, 0.26, 0.27, 0.25, leaf_dark),
            (0.0, 0.04, 0.30, 0.30, 0.28, 0.28, leaf_dark),
            (-0.24, -0.10, 0.46, 0.24, 0.24, 0.22, leaf_light),
            (0.24, 0.10, 0.45, 0.24, 0.23, 0.22, leaf_light),
            (0.0, -0.06, 0.54, 0.28, 0.25, 0.24, leaf_light),
            (-0.12, 0.12, 0.50, 0.22, 0.22, 0.20, leaf_light),
            (0.14, -0.12, 0.48, 0.22, 0.21, 0.20, leaf_light),
            (0.0, 0.0, 0.62, 0.25, 0.22, 0.18, leaf_light),
        ]
        for idx, (cx, cy, cz, rx, ry, rz, mat) in enumerate(clusters):
            mb.add_leaf_tuft(
                (cx, cy, cz),
                rx,
                ry,
                rz,
                mat,
                rot_deg=(rng.uniform(-16, 16), rng.uniform(-16, 16), rng.uniform(0, 360)),
                seed=700 + idx,
                sides=7,
            )
        return mb.finalize("hedge_bush")
