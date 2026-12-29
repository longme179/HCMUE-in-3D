#!/usr/bin/env python3
"""Zone 6: THTH French Colonial Red-Roof, Block J (5F), Block I (3F), NW Canteen, SW Alley, Flagpole."""

from __future__ import annotations

import math

import bmesh
import bpy

from lib_arch import (
    add_balustrade_strip,
    add_batched_boxes,
    add_box,
    add_classical_column,
    add_curved_prism,
    add_cylinder,
    add_extruded_polygon,
    add_pitched_roof_from_polygon,
    add_polyline_fence,
    add_stepped_stair_flight,
    add_uv_quad,
    add_window_facade_strip,
    link_mesh_obj,
)
from lib_assets import AssetLibrary


def _ensure_mint_balustrade_mat(mats):
    if "mat_balustrade_mint" in mats:
        return mats["mat_balustrade_mint"]
    mat = bpy.data.materials.get("mat_balustrade_mint") or bpy.data.materials.new("mat_balustrade_mint")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.58, 0.84, 0.80, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def _pick(mats, *names):
    for n in names:
        if n in mats:
            return mats[n]
    return next(iter(mats.values()))


class _Edge:
    def __init__(self, p0, p1):
        self.p0 = (float(p0[0]), float(p0[1]))
        self.p1 = (float(p1[0]), float(p1[1]))
        dx = self.p1[0] - self.p0[0]
        dy = self.p1[1] - self.p0[1]
        self.length = math.hypot(dx, dy)
        self.ux = dx / self.length
        self.uy = dy / self.length
        self.nx = self.uy
        self.ny = -self.ux
        self.yaw = math.degrees(math.atan2(dy, dx))
        self.nyaw = self.yaw - 90.0

    def pt(self, t, n=0.0):
        return (self.p0[0] + self.ux * t + self.nx * n, self.p0[1] + self.uy * t + self.ny * n)

    def sub(self, t0, t1):
        return _Edge(self.pt(t0), self.pt(t1))


class _Batch:
    def __init__(self):
        self.groups = {}

    def add(self, mat, box):
        self.groups.setdefault(mat.name, (mat, []))[1].append(box)

    def along(self, mat, e, t0, t1, n, z, sn, sz, rx=0.0):
        x, y = e.pt((t0 + t1) * 0.5, n)
        self.add(mat, ((x, y, z), (t1 - t0, sn, sz), (rx, 0.0, e.yaw)))

    def perp(self, mat, e, t, n, z, len_n, wid_t, sz, ry=0.0):
        x, y = e.pt(t, n)
        self.add(mat, ((x, y, z), (len_n, wid_t, sz), (0.0, ry, e.nyaw)))

    def post(self, mat, e, t, n, z0, z1, s):
        x, y = e.pt(t, n)
        self.add(mat, ((x, y, (z0 + z1) * 0.5), (s, s, z1 - z0), (0.0, 0.0, e.yaw)))

    def flush(self, name, col):
        for i, (mat, boxes) in enumerate(self.groups.values()):
            add_batched_boxes(f"{name}_{i}_{mat.name}", boxes, col, mat)
        self.groups = {}


def _parapet(name, poly, z, col, mat, h=0.90, th=0.24, cap_mat=None):
    pts = [list(p) for p in poly]
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    add_polyline_fence(f"{name}_Parapet", pts, h, th, col, mat, z_min=z)
    if cap_mat is not None:
        add_polyline_fence(f"{name}_ParapetCap", pts, 0.07, th + 0.08, col, cap_mat, z_min=z + h)


def _downspouts(name, e, ts, z0, z1, col, pipe_mat, clamp_mat, n_off=0.08):
    b = _Batch()
    for t in ts:
        if 0.1 < t < e.length - 0.1:
            b.post(pipe_mat, e, t, n_off, z0, z1, 0.10)
            cz = z0 + 1.4
            while cz < z1 - 0.6:
                b.along(clamp_mat, e, t - 0.08, t + 0.08, n_off - 0.02, cz, 0.12, 0.05)
                cz += 2.8
    b.flush(f"{name}_Downspouts", col)


def _window_mullions_sills(name, e, zs, win_h, win_w, spacing, sill_z, off, col, frame_mat, sill_mat, add_sill=True):
    count = max(1, int((e.length - 0.6) / spacing))
    start_t = (e.length - (count - 1) * spacing) * 0.5
    b = _Batch()
    for fz in zs:
        zc = fz + sill_z + win_h * 0.5
        for i in range(count):
            t = start_t + i * spacing
            if add_sill:
                b.along(sill_mat, e, t - win_w * 0.56, t + win_w * 0.56, off + 0.08, fz + sill_z - 0.04, 0.16, 0.08)
            b.along(frame_mat, e, t - 0.025, t + 0.025, off + 0.05, zc, 0.05, win_h - 0.06)
            b.along(frame_mat, e, t - win_w * 0.48, t + win_w * 0.48, off + 0.05, zc + win_h * 0.22, 0.05, 0.045)
    b.flush(f"{name}_MullionsSills", col)


def _vertical_arch(name, e, t, n, z_spring, r_out, r_in, thick, col, mat, segs=14):
    bm = bmesh.new()
    outer = []
    inner = []
    for i in range(segs + 1):
        a = math.pi * i / segs
        outer.append((math.cos(a) * r_out, math.sin(a) * r_out))
        inner.append((math.cos(a) * r_in, math.sin(a) * r_in))
    cx, cy = e.pt(t, n)
    nx, ny = e.nx, e.ny

    def v(u, w, s):
        return bm.verts.new((cx + e.ux * u + nx * s, cy + e.uy * u + ny * s, z_spring + w))

    for i in range(segs):
        quad_pts = [outer[i], outer[i + 1], inner[i + 1], inner[i]]
        front = [v(p[0], p[1], thick * 0.5) for p in quad_pts]
        back = [v(p[0], p[1], -thick * 0.5) for p in quad_pts]
        bm.faces.new(front)
        bm.faces.new(list(reversed(back)))
        bm.faces.new((front[0], back[0], back[1], front[1]))
        bm.faces.new((front[2], back[2], back[3], front[3]))
        bm.faces.new((front[1], back[1], back[2], front[2]))
        bm.faces.new((front[3], back[3], back[0], front[0]))
    link_mesh_obj(name, bm, col, [mat])


def _colonial_facade_shutters(name, e, floor_zs, col, P, bay_spacing=3.4, win_w=1.25, win_h=1.75):
    add_window_facade_strip(
        f"{name}_Win", e.p0, e.p1, floor_zs, win_h, win_w, bay_spacing, 0.85, 0.05, col, P["white"], P["glass"]
    )
    count = max(1, int((e.length - 0.8) / bay_spacing))
    start_t = (e.length - (count - 1) * bay_spacing) * 0.5
    b = _Batch()
    for fz in floor_zs:
        zc = fz + 0.85 + win_h * 0.5
        for i in range(count):
            t = start_t + i * bay_spacing
            for side in (-1.0, 1.0):
                st = t + side * (win_w * 0.5 + 0.28)
                b.along(P["olive"], e, st - 0.24, st + 0.24, 0.11, zc, 0.07, win_h)
                for sl in range(5):
                    sz = zc - win_h * 0.36 + sl * (win_h * 0.18)
                    b.along(P["cream"], e, st - 0.20, st + 0.20, 0.15, sz, 0.03, 0.05)
            b.along(P["white"], e, t - 0.025, t + 0.025, 0.10, zc, 0.05, win_h - 0.06)
            b.along(P["white"], e, t - win_w * 0.68, t + win_w * 0.68, 0.14, zc + win_h * 0.5 + 0.12, 0.22, 0.14)
            b.along(P["white"], e, t - win_w * 0.64, t + win_w * 0.64, 0.15, zc - win_h * 0.5 - 0.08, 0.20, 0.10)
            for side in (-1.0, 1.0):
                jt = t + side * (win_w * 0.5 + 0.06)
                b.along(P["white"], e, jt - 0.05, jt + 0.05, 0.12, zc, 0.14, win_h + 0.18)
    b.flush(f"{name}_Shutters", col)


def _colonial_veranda_and_eaves(name, e, col, P, floor_h=3.26, veranda_d=1.65):
    b = _Batch()
    n_cols = max(4, int(e.length / 3.4) + 1)
    col_ts = [0.6 + (e.length - 1.2) * i / (n_cols - 1) for i in range(n_cols)]

    for lvl in (0, 1, 2):
        z0 = lvl * floor_h
        if lvl > 0:
            b.along(P["concrete"], e, 0.0, e.length, veranda_d * 0.5, z0 - 0.12, veranda_d, 0.24)
            add_balustrade_strip(
                f"{name}_Rail_L{lvl}",
                e.pt(0.2, veranda_d - 0.12),
                e.pt(e.length - 0.2, veranda_d - 0.12),
                z0,
                0.98,
                0.24,
                col,
                P["mint"],
                x_braced=False,
            )
            b.along(P["white"], e, 0.1, e.length - 0.1, veranda_d - 0.12, z0 + 0.99, 0.18, 0.09)
        else:
            b.along(P["concrete"], e, 0.0, e.length, veranda_d * 0.5, 0.12, veranda_d, 0.24)

        for ct in col_ts:
            b.post(P["ochre"], e, ct, veranda_d - 0.16, z0 + (0.24 if lvl == 0 else 0.0), z0 + floor_h - 0.18, 0.28)
            b.along(P["white"], e, ct - 0.20, ct + 0.20, veranda_d - 0.16, z0 + (0.30 if lvl == 0 else 0.06), 0.36, 0.12)
            b.along(P["white"], e, ct - 0.21, ct + 0.21, veranda_d - 0.16, z0 + floor_h - 0.22, 0.38, 0.13)
        b.along(P["ochre"], e, 0.0, e.length, veranda_d - 0.16, z0 + floor_h - 0.10, 0.30, 0.22)

        if lvl == 0:
            for ci in range(len(col_ts) - 1):
                mid_t = (col_ts[ci] + col_ts[ci + 1]) * 0.5
                span = col_ts[ci + 1] - col_ts[ci]
                r_in = max(0.65, span * 0.5 - 0.18)
                _vertical_arch(f"{name}_ArcadeArch_{ci:02d}", e, mid_t, veranda_d - 0.16, z0 + floor_h - 0.95, r_in + 0.18, r_in, 0.26, col, P["ochre"], segs=10)

        n_lamps = max(3, int(e.length / 5.5))
        for li in range(n_lamps):
            lt = (li + 0.5) * e.length / n_lamps
            b.along(P["lamp"], e, lt - 0.38, lt + 0.38, veranda_d * 0.48, z0 + floor_h - 0.26, 0.12, 0.05)

        eave_z = z0 + floor_h - 0.10
        eave_proj = 1.15
        b.along(P["red_tile"], e, -0.2, e.length + 0.2, veranda_d + eave_proj * 0.42, eave_z - 0.18, eave_proj, 0.12, rx=20.0)
        b.along(P["white"], e, -0.2, e.length + 0.2, veranda_d + eave_proj * 0.90, eave_z - 0.38, 0.08, 0.14)
        for ct in col_ts:
            b.perp(P["iron"], e, ct, veranda_d + eave_proj * 0.42, eave_z - 0.56, 1.05, 0.06, 0.06, ry=-38.0)

    vent_z = 3.0 * floor_h - 0.28
    for vt in (5.0, 12.0, 19.0, 26.0, 33.0, 40.0):
        if vt < e.length - 2.0:
            b.along(P["white"], e, vt - 0.95, vt + 0.95, 0.14, vent_z, 0.12, 0.42)
            for s_idx in (-1, 0, 1):
                b.along(P["iron"], e, vt - 0.80, vt + 0.80, 0.19, vent_z + s_idx * 0.11, 0.06, 0.06)

    b.flush(f"{name}_VerandaEaves", col)


def _thth_colonial(spec_b, col, P, assets):
    poly = spec_b["polygonXY_m"]
    z_eave = 9.8
    z_ridge = 12.5
    fh = z_eave / 3.0

    add_extruded_polygon("THTH_Colonial_Mass", poly, 0.0, z_eave, col, P["ochre"], P["concrete"])
    add_pitched_roof_from_polygon(
        "THTH_Colonial_HipRoof", poly, z_eave, z_ridge, col, P["red_tile"], hip_inset_ratio=0.22, overhang_m=0.8
    )

    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
    w, d = max(xs) - min(xs), max(ys) - min(ys)
    ridge_len = max(1.0, (w + 1.6) - (d + 1.6) * 0.44)
    add_box("THTH_Colonial_RidgeCap", (cx, cy), (ridge_len + 0.4, 0.34, 0.26), z_ridge - 0.06, col, P["red_tile"], rot_xyz_deg=(0.0, 0.0, -1.45))

    south = _Edge((11.6, 236.72), (56.16, 235.6))
    north = _Edge((56.4, 247.08), (11.83, 248.21))
    west = _Edge((11.83, 248.21), (11.6, 236.72))
    east = _Edge((56.16, 235.6), (56.4, 247.08))

    b_eave = _Batch()
    for ee in (south, north, west, east):
        b_eave.along(P["white"], ee, -0.80, ee.length + 0.80, 0.78, z_eave - 0.10, 0.09, 0.20)
        n_raft = max(6, int(ee.length / 0.85))
        for ri in range(n_raft):
            rt = (ri + 0.5) * ee.length / n_raft
            b_eave.perp(P["bark"], ee, rt, 0.42, z_eave - 0.14, 0.86, 0.07, 0.10)
    b_eave.flush("THTH_Colonial_RoofEavesRafters", col)

    floor_zs = [0.24, fh, fh * 2.0]
    _colonial_veranda_and_eaves("THTH_Colonial_S", south, col, P, fh)
    _colonial_veranda_and_eaves("THTH_Colonial_N", north, col, P, fh)
    _colonial_facade_shutters("THTH_Colonial_S", south, floor_zs, col, P)
    _colonial_facade_shutters("THTH_Colonial_N", north, floor_zs, col, P)
    _colonial_facade_shutters("THTH_Colonial_W", west, floor_zs, col, P, bay_spacing=3.5, win_w=1.15, win_h=1.65)
    _colonial_facade_shutters("THTH_Colonial_E", east, floor_zs, col, P, bay_spacing=3.5, win_w=1.15, win_h=1.65)

    pt_t = south.length * 0.5
    px, py = south.pt(pt_t, 2.35)
    add_curved_prism("THTH_SouthPorch_Base", (px, py), 3.2, 2.1, 0.0, 0.32, 180.0, 360.0, 16, col, P["concrete"])
    add_curved_prism("THTH_SouthPorch_Canopy", (px, py), 3.4, 2.25, 3.25, 3.55, 180.0, 360.0, 16, col, P["ochre"], P["red_tile"])
    add_curved_prism("THTH_SouthPorch_TileCap", (px, py), 3.55, 2.35, 3.55, 4.15, 180.0, 360.0, 16, col, P["red_tile"])
    for side in (-2.4, -1.1, 1.1, 2.4):
        cx_p, cy_p = south.pt(pt_t + side, 3.55 if abs(side) < 1.5 else 2.85)
        add_classical_column(f"THTH_SouthPorch_Col_{int(side * 10)}", (cx_p, cy_p), 0.16, 0.32, 3.25, col, P["white"], P["ochre"])
    _vertical_arch("THTH_SouthPorch_Arch", south, pt_t, 3.45, 2.15, 1.35, 1.05, 0.34, col, P["ochre"])
    add_stepped_stair_flight("THTH_SouthPorch_Steps", px, 3.0, py - 2.1, py - 3.1, 0.32, 0.0, 3, col, P["concrete"])

    for idx, off_t in enumerate((-2.3, -1.1, 1.1, 2.3)):
        bx, by = south.pt(pt_t + off_t, 4.85)
        assets.place("potted_bougainvillea", f"THTH_SouthPorch_Pot_{idx:02d}", (bx, by, 0.0), idx * 40.0, col)
    for idx, nt in enumerate((4.0, 15.0, 29.0, 40.5)):
        bx, by = north.pt(nt, 2.15)
        assets.place("potted_bougainvillea", f"THTH_NorthEdge_Pot_{idx:02d}", (bx, by, 0.0), idx * 55.0, col)

    b_bench = _Batch()
    for t in (5.0, 11.5, 18.0, 26.5, 33.0, 39.5):
        b_bench.along(P["stone_bench"], north, t - 0.85, t + 0.85, 0.95, 0.52, 0.48, 0.08)
        for leg in (-0.65, 0.65):
            b_bench.along(P["stone_bench"], north, t + leg - 0.08, t + leg + 0.08, 0.95, 0.24, 0.42, 0.48)
    b_bench.flush("THTH_NorthVeranda_StoneBenches", col)

    tree_spec = spec_b.get("heritage_tree") or {}
    tx, ty = tree_spec.get("center_xy", [34.0, 231.0])
    add_cylinder("THTH_HeritageTree_Curb", (tx, ty), 1.85, 0.0, 0.42, 20, col, P["stone_bench"])
    assets.place("botanical_tree_b", "THTH_HeritageTree", (tx, ty, 0.0), 28.0, col, scale_xyz=(1.25, 1.25, 1.25))


def _mobile_hoop(name, x, y_base, direction, col, P):
    add_box(f"{name}_Base", (x, y_base), (1.1, 1.5, 0.45), 0.0, col, P["blue"], P["iron"])
    add_cylinder(f"{name}_Pole", (x, y_base - direction * 0.2), 0.08, 0.45, 3.45, 10, col, P["iron"])
    yb = y_base + direction * 1.05
    yr = yb + direction * 0.40
    b = _Batch()
    b.add(P["iron"], ((x, y_base + direction * 0.42, 3.35), (0.08, 1.30, 0.08), (0.0, 0.0, 0.0)))
    b.add(P["board_white"], ((x, yb, 3.40), (1.80, 0.06, 1.05), (0.0, 0.0, 0.0)))
    b.add(P["red"], ((x, yb + direction * 0.035, 3.32), (0.58, 0.04, 0.44), (0.0, 0.0, 0.0)))
    for i in range(14):
        a = math.radians(i * (360.0 / 14.0))
        b.add(P["red"], ((x + math.cos(a) * 0.22, yr + math.sin(a) * 0.22, 3.05), (0.11, 0.04, 0.04), (0.0, 0.0, math.degrees(a) + 90.0)))
    b.flush(f"{name}_Head", col)
    add_cylinder(f"{name}_Net", (x, yr), 0.21, 2.62, 3.04, 12, col, P["net"], top_radius=0.11)


def _wall_hoop(name, x, y_wall, direction, col, P):
    yb = y_wall + direction * 0.95
    yr = yb + direction * 0.40
    b = _Batch()
    for sx in (-0.55, 0.55):
        b.add(P["iron"], ((x + sx, y_wall + direction * 0.48, 3.55), (0.07, 0.96, 0.07), (0.0, 0.0, 0.0)))
        b.add(P["iron"], ((x + sx, y_wall + direction * 0.48, 3.15), (0.06, 1.02, 0.06), (direction * 22.0, 0.0, 0.0)))
    b.add(P["board_white"], ((x, yb, 3.45), (1.80, 0.07, 1.05), (0.0, 0.0, 0.0)))
    b.add(P["red"], ((x, yb + direction * 0.04, 3.36), (0.58, 0.04, 0.44), (0.0, 0.0, 0.0)))
    for i in range(14):
        a = math.radians(i * (360.0 / 14.0))
        b.add(P["red"], ((x + math.cos(a) * 0.22, yr + math.sin(a) * 0.22, 3.05), (0.11, 0.04, 0.04), (0.0, 0.0, math.degrees(a) + 90.0)))
    b.flush(f"{name}_Assembly", col)
    add_cylinder(f"{name}_Net", (x, yr), 0.21, 2.62, 3.04, 12, col, P["net"], top_radius=0.11)


def _block_j(spec_b, col, P, assets):
    poly = spec_b["polygonXY_m"]
    h = float(spec_b["height_m"])
    g_h = float(spec_b.get("ground_floor_h_m", 3.8))
    ufh = (h - g_h) / 4.0
    zs_up = [g_h + i * ufh for i in range(4)]
    zs_all = [0.0] + zs_up

    add_extruded_polygon("BlockJ_Mass", poly, 0.0, h, col, P["offwhite"], P["roof"])
    _parapet("BlockJ", poly, h, col, P["offwhite"], h=0.95, th=0.26, cap_mat=P["concrete"])

    east = _Edge((7.9, 234.77), (8.29, 272.9))
    west = _Edge((-2.75, 273.07), (-3.16, 234.94))

    add_window_facade_strip("BlockJ_W_Win", west.p0, west.p1, zs_all, 1.45, 1.75, 3.2, 0.95, 0.05, col, P["white"], P["glass"])
    _window_mullions_sills("BlockJ_W_Win", west, zs_all, 1.45, 1.75, 3.2, 0.95, 0.05, col, P["white"], P["concrete"])
    _downspouts("BlockJ_W", west, (1.2, 18.5, west.length - 1.2), 0.0, h, col, P["pipe"], P["iron"])

    south_wing = east.sub(0.5, 15.6)
    north_wing = east.sub(22.6, east.length - 0.5)
    b = _Batch()
    for tag, wing in (("S", south_wing), ("N", north_wing)):
        add_window_facade_strip(f"BlockJ_E_{tag}_Win", wing.p0, wing.p1, zs_all, 1.50, 1.70, 3.1, 0.95, 0.05, col, P["white"], P["glass"])
        _window_mullions_sills(f"BlockJ_E_{tag}_Win", wing, zs_all, 1.50, 1.70, 3.1, 0.95, 0.05, col, P["white"], P["concrete"])
        for z in zs_up:
            b.along(P["concrete"], wing, 0.0, wing.length, 0.85, z - 0.12, 1.70, 0.24)
            b.along(P["offwhite"], wing, 0.0, wing.length, 1.62, z + 0.38, 0.18, 0.76)
            b.along(P["white"], wing, 0.0, wing.length, 1.62, z + 0.78, 0.24, 0.06)
            for rz in (z + 0.90, z + 1.04, z + 1.18):
                b.along(P["iron"], wing, 0.08, wing.length - 0.08, 1.62, rz, 0.05, 0.04)
            n_cols = max(3, int(wing.length / 3.8) + 1)
            for i in range(n_cols):
                t = wing.length * i / (n_cols - 1)
                b.post(P["offwhite"], wing, t, 1.60, z, z + ufh - 0.18, 0.24)
            for blade in range(6):
                bz = z + ufh * 0.50 + blade * 0.27
                b.along(P["louver"], wing, 0.12, wing.length - 0.12, 1.66, bz, 0.22, 0.06, rx=22.0)
            n_lamps = max(2, int(wing.length / 4.5))
            for li in range(n_lamps):
                lt = (li + 0.5) * wing.length / n_lamps
                b.along(P["lamp"], wing, lt - 0.45, lt + 0.45, 0.85, z + ufh - 0.26, 0.14, 0.05)
    b.flush("BlockJ_EastCorridors_Louvers", col)
    _downspouts("BlockJ_ES", south_wing, (0.4, south_wing.length - 0.4), 0.0, h, col, P["pipe"], P["iron"])
    _downspouts("BlockJ_EN", north_wing, (0.4, north_wing.length - 0.4), 0.0, h, col, P["pipe"], P["iron"])

    core = spec_b.get("east_stair_core", {"center_xy": [9.0, 253.9], "size_xyz": [2.6, 6.4, 18.8]})
    cx, cy = core["center_xy"]
    cw, cd, ch = core["size_xyz"]
    add_box("BlockJ_StairCore_Main", (cx, cy), (cw, cd, ch + 1.6), 0.0, col, P["offwhite"], P["roof"])

    for idx, z_bal in enumerate((zs_up[1], zs_up[2]), start=2):
        add_curved_prism(f"BlockJ_StairCore_CurvedBal_L{idx}", (cx + cw * 0.45, cy), 1.45, 2.6, z_bal - 0.14, z_bal + 0.06, -90.0, 90.0, 14, col, P["white"])
        add_curved_prism(f"BlockJ_StairCore_CurvedRail_L{idx}", (cx + cw * 0.45, cy), 1.42, 2.55, z_bal + 0.06, z_bal + 1.05, -88.0, 88.0, 14, col, P["offwhite"])

    z_l4 = zs_up[3]
    add_box("BlockJ_StairCore_L4_GlassBlock", (cx + cw * 0.5 + 0.04, cy), (0.14, 4.2, 2.2), z_l4 + 0.8, col, P["glass_blue"])
    add_box("BlockJ_StairCore_VertGlassStrip", (cx + cw * 0.5 + 0.03, cy - 2.35), (0.10, 1.05, ch - 4.8), 4.2, col, P["glass_blue"])
    add_box("BlockJ_StairCore_VertGlassStripN", (cx + cw * 0.5 + 0.03, cy + 2.35), (0.10, 1.05, ch - 4.8), 4.2, col, P["glass_blue"])
    bg = _Batch()
    for iy in range(-3, 4):
        bg.add(P["white"], ((cx + cw * 0.5 + 0.11, cy + iy * 0.6, z_l4 + 1.9), (0.06, 0.06, 2.25), (0.0, 0.0, 0.0)))
    for iz in range(5):
        bg.add(P["white"], ((cx + cw * 0.5 + 0.11, cy, z_l4 + 0.8 + iz * 0.55), (0.06, 4.25, 0.06), (0.0, 0.0, 0.0)))
    jx = cx + cw * 0.5 + 0.14
    jz = ch + 0.65
    bg.add(P["red"], ((jx, cy + 0.25, jz + 0.10), (0.12, 0.22, 1.15), (0.0, 0.0, 0.0)))
    bg.add(P["red"], ((jx, cy + 0.05, jz + 0.62), (0.12, 0.72, 0.20), (0.0, 0.0, 0.0)))
    bg.add(P["red"], ((jx, cy - 0.05, jz - 0.42), (0.12, 0.65, 0.20), (0.0, 0.0, 0.0)))
    bg.add(P["red"], ((jx, cy - 0.30, jz - 0.24), (0.12, 0.20, 0.38), (0.0, 0.0, 0.0)))
    for ig in range(11):
        gy = cy - 1.55 + ig * 0.31
        bg.add(P["iron"], ((cx + cw * 0.5 + 0.06, gy, 0.75 + 1.25), (0.07, 0.06, 2.50), (0.0, 0.0, 0.0)))
    bg.add(P["iron"], ((cx + cw * 0.5 + 0.06, cy, 0.75 + 2.48), (0.09, 3.25, 0.08), (0.0, 0.0, 0.0)))
    bg.flush("BlockJ_StairCore_L4_Mullions_Sign_Gate", col)

    add_uv_quad("BlockJ_Sign_LetterJ_UV", (cx + cw * 0.5 + 0.06, cy, zs_up[0] + 1.75), 1.35, 1.35, 90.0, col, P["sign_j"])

    add_box("BlockJ_LobbyPorch_Slab", (cx + cw * 0.5 + 0.9, cy), (1.8, 6.2, 0.75), 0.0, col, P["white"])
    add_box("BlockJ_LobbyPorch_Canopy", (cx + cw * 0.5 + 1.1, cy), (2.2, 6.6, 0.24), 3.45, col, P["offwhite"], P["roof"])
    add_box("BlockJ_RedLED_MarqueeHousing", (cx + cw * 0.5 + 2.20, cy), (0.14, 5.0, 0.46), 3.34, col, P["iron"])
    add_uv_quad("BlockJ_RedLED_Marquee_UV", (cx + cw * 0.5 + 2.33, cy, 3.57), 4.8, 0.38, 90.0, col, P["led_j"])

    step_x0 = cx + cw * 0.5 + 1.8
    step_x1 = step_x0 + 1.5
    b_steps = _Batch()
    for i in range(5):
        frac = (i + 1) / 5.0
        sx = step_x0 + (step_x1 - step_x0) * (1.0 - frac + 0.1)
        sh = 0.75 * frac
        b_steps.add(P["white"], ((sx, cy, sh * 0.5), ((step_x1 - step_x0) / 5.0 + 0.04, 3.8, sh), (0.0, 0.0, 0.0)))
    b_steps.flush("BlockJ_Entry_5Steps", col)

    for sy in (cy - 2.95, cy + 2.95):
        add_balustrade_strip(
            f"BlockJ_PorchRail_{'S' if sy < cy else 'N'}",
            (cx + cw * 0.5 + 0.05, sy),
            (cx + cw * 0.5 + 1.75, sy),
            0.75,
            0.95,
            0.45,
            col,
            P["white"],
        )

    dx, dy, dz = cx + cw * 0.5 + 1.05, cy + 2.25, 0.75
    b_drum = _Batch()
    for s in (-1.0, 1.0):
        b_drum.add(P["bark"], ((dx, dy + s * 0.32, dz + 0.42), (0.08, 0.08, 0.92), (0.0, 26.0, 0.0)))
        b_drum.add(P["bark"], ((dx, dy + s * 0.32, dz + 0.42), (0.08, 0.08, 0.92), (0.0, -26.0, 0.0)))
    b_drum.add(P["bark"], ((dx, dy, dz + 0.28), (0.48, 0.68, 0.07), (0.0, 0.0, 0.0)))
    b_drum.flush("BlockJ_SchoolDrum_Stand", col)

    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18, radius1=0.36, radius2=0.36, depth=0.78)
    from mathutils import Euler
    bmesh.ops.transform(bm, matrix=Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(dx, dy, dz + 0.95), verts=bm.verts)
    for f in bm.faces:
        if abs(f.normal.y) > 0.75:
            f.material_index = 1
    link_mesh_obj("BlockJ_RedSchoolDrum", bm, col, [P["red"], P["cream"]])

    for lvl in (1, 2, 3):
        zc = zs_up[lvl - 1] + 2.2
        for ti, tt in enumerate((6.0, 16.0, 28.0)):
            ax, ay = west.pt(tt, 0.20)
            assets.place("ac_outdoor_unit", f"BlockJ_W_AC_L{lvl}_{ti:02d}", (ax, ay, zc), west.yaw, col)
    assets.place("rooftop_water_tank", "BlockJ_RoofTank_01", (2.6, 251.5, h), 0.0, col)
    assets.place("rooftop_water_tank", "BlockJ_RoofTank_02", (2.6, 255.8, h), 0.0, col)
    assets.place("solar_water_heater", "BlockJ_SolarHeater_01", (2.6, 261.2, h), 0.0, col)
    for idx, yy in enumerate((248.0, 258.5, 263.5)):
        assets.place("vnpt_stone_bench", f"BlockJ_GroundBench_{idx:02d}", (10.5, yy, 0.0), 90.0, col)
    assets.place("trash_bin_dual", "BlockJ_Trash_S", (9.8, 249.6, 0.0), 90.0, col)
    assets.place("trash_bin_dual", "BlockJ_Trash_N", (9.8, 257.4, 0.0), 90.0, col)
    assets.place("water_dispenser", "BlockJ_WaterDispenser_01", (9.0, 246.2, 0.0), 90.0, col)


def _block_i(spec_b, col, P, assets):
    poly = spec_b["polygonXY_m"]
    h = float(spec_b["height_m"])
    g_h = float(spec_b.get("ground_floor_h_m", 3.8))
    ufh = (h - g_h) / 2.0
    zs_up = [g_h, g_h + ufh]
    zs_all = [0.0] + zs_up

    add_extruded_polygon("BlockI_Mass", poly, 0.0, h, col, P["block_i"], P["roof"])
    _parapet("BlockI", poly, h, col, P["block_i"], h=0.85, th=0.24, cap_mat=P["concrete"])

    south = _Edge((10.37, 263.42), (61.32, 262.81))
    north = _Edge((61.4, 273.82), (14.96, 274.37))

    add_window_facade_strip("BlockI_S_Win", south.p0, south.p1, zs_all, 1.50, 1.75, 3.2, 0.95, 0.05, col, P["white"], P["glass"])
    _window_mullions_sills("BlockI_S_Win", south, zs_all, 1.50, 1.75, 3.2, 0.95, 0.05, col, P["white"], P["concrete"])
    add_window_facade_strip("BlockI_N_Win", north.p0, north.p1, zs_all, 1.35, 1.60, 3.5, 1.00, 0.05, col, P["white"], P["glass"])
    _window_mullions_sills("BlockI_N_Win", north, zs_all, 1.35, 1.60, 3.5, 1.00, 0.05, col, P["white"], P["concrete"], add_sill=False)

    cor_d = 1.75
    b = _Batch()
    for lvl, z in enumerate(zs_up, start=1):
        b.along(P["concrete"], south, 0.0, south.length, cor_d * 0.5, z - 0.12, cor_d, 0.24)
        n_cols = max(6, int(south.length / 4.2) + 1)
        for i in range(n_cols):
            t = south.length * i / (n_cols - 1)
            b.post(P["block_i"], south, t, cor_d - 0.14, z, z + ufh - 0.18, 0.24)
        b.along(P["block_i"], south, 0.0, south.length, cor_d - 0.14, z + ufh - 0.12, 0.26, 0.22)
        b.along(P["iron"], south, 0.2, south.length - 0.2, cor_d - 0.12, z + 1.07, 0.07, 0.05)
        n_lamps = max(4, int(south.length / 5.2))
        for li in range(n_lamps):
            lt = (li + 0.5) * south.length / n_lamps
            b.along(P["lamp"], south, lt - 0.45, lt + 0.45, cor_d * 0.48, z + ufh - 0.26, 0.14, 0.05)
        add_balustrade_strip(
            f"BlockI_S_XRail_L{lvl}",
            south.pt(0.2, cor_d - 0.12),
            south.pt(south.length - 0.2, cor_d - 0.12),
            z,
            1.05,
            1.45,
            col,
            P["iron"],
            x_braced=True,
        )
    b.along(P["blue"], south, 5.5, 6.7, 0.10, g_h + 2.35, 0.06, 0.36)
    b.flush("BlockI_SouthCorridors", col)
    _downspouts("BlockI_S", south, (0.8, 17.5, 34.0, south.length - 0.8), 0.0, h, col, P["pipe"], P["iron"])

    bp = _Batch()
    for t in (8.0, 15.0, 22.0, 31.0, 39.0, 46.0):
        bp.along(P["brick"], south, t - 1.3, t + 1.3, 0.65, 0.30, 0.80, 0.60)
        bp.along(P["foliage"], south, t - 1.1, t + 1.1, 0.65, 0.72, 0.62, 0.42)
    for t in (11.5, 18.5, 26.5, 35.0, 42.5):
        bp.along(P["bark"], south, t - 0.85, t + 0.85, 1.55, 0.46, 0.44, 0.07)
        bp.along(P["bark"], south, t - 0.85, t + 0.85, 1.32, 0.76, 0.07, 0.36)
        for leg in (-0.70, 0.70):
            bp.along(P["iron"], south, t + leg - 0.04, t + leg + 0.04, 1.55, 0.23, 0.42, 0.46)
    bp.flush("BlockI_Ground_Planters_Benches", col)

    wx, wy = south.pt(23.6, cor_d)
    _wall_hoop("BlockI_WallMountedHoop", wx, wy, -1.0, col, P)

    assets.place("rooftop_water_tank", "BlockI_RoofTank_01", (28.0, 268.2, h), 0.0, col)
    assets.place("rooftop_water_tank", "BlockI_RoofTank_02", (32.0, 268.2, h), 0.0, col)
    for lvl in (1, 2):
        zc = zs_up[lvl - 1] + 2.15
        for ti, tt in enumerate((10.0, 24.0, 38.0)):
            ax, ay = north.pt(tt, 0.14)
            assets.place("ac_outdoor_unit", f"BlockI_N_AC_L{lvl}_{ti:02d}", (ax, min(ay, 274.28), zc), north.yaw, col)


def _nw_canteen(col, P, assets):
    cx, cy = 12.0, 260.4
    w, d, h_wall = 5.4, 4.2, 3.0
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5
    poly = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    add_extruded_polygon("THTH_NWCanteen_Body", poly, 0.0, h_wall, col, P["ochre"], P["concrete"])
    add_pitched_roof_from_polygon("THTH_NWCanteen_RedRoof", poly, h_wall, 4.15, col, P["red_tile"], hip_inset_ratio=0.18, overhang_m=0.45)

    b = _Batch()
    b.add(P["red"], ((cx, y0 - 0.08, h_wall - 0.28), (3.6, 0.08, 0.46), (0.0, 0.0, 0.0)))
    b.add(P["white"], ((cx, y0 - 0.15, 0.95), (3.4, 0.55, 0.95), (0.0, 0.0, 0.0)))
    b.add(P["glass"], ((cx, y0 - 0.04, 1.85), (3.2, 0.06, 1.05), (0.0, 0.0, 0.0)))
    b.flush("THTH_NWCanteen_Counter_Sign", col)

    add_uv_quad("THTH_NWCanteen_Sign_UV", (cx, y0 - 0.14, h_wall - 0.28), 3.4, 0.48, 0.0, col, P["sign_canteen"])

    for idx, (ux, uy, umb_key) in enumerate((
        (16.2, 260.4, "market_umbrella_red"),
        (16.2, 257.4, "market_umbrella_blue"),
        (12.8, 256.8, "market_umbrella_red"),
        (19.0, 259.0, None),
    ), start=1):
        assets.place("canteen_table_set", f"THTH_Canteen_TableSet_{idx:02d}", (ux, uy, 0.0), 0.0, col)
        if umb_key is not None:
            assets.place(umb_key, f"THTH_Canteen_Umbrella_{idx:02d}", (ux + 0.0, uy + 0.0, 0.0), idx * 25.0, col)
    assets.place("trash_bin_dual", "THTH_Canteen_Trash", (15.1, 255.8, 0.0), 0.0, col)


def _sw_covered_alley(col, P, assets):
    cx, cy = 9.95, 241.8
    w, length, h = 2.4, 13.0, 3.2
    add_box("THTH_SWAlley_Canopy", (cx, cy), (w, length, 0.14), h, col, P["canopy"], rot_xyz_deg=(0.0, 4.0, 0.0))
    b = _Batch()
    for i in range(6):
        y = cy - length * 0.5 + 0.4 + (length - 0.8) * i / 5.0
        b.add(P["iron"], ((cx - w * 0.44, y, h * 0.5), (0.09, 0.09, h), (0.0, 0.0, 0.0)))
        b.add(P["iron"], ((cx + w * 0.44, y, h * 0.5), (0.09, 0.09, h), (0.0, 0.0, 0.0)))
        b.add(P["iron"], ((cx, y, h - 0.08), (w - 0.1, 0.08, 0.08), (0.0, 0.0, 0.0)))
    b.add(P["iron"], ((cx - w * 0.44, cy, h - 0.08), (0.08, length, 0.08), (0.0, 0.0, 0.0)))
    b.add(P["iron"], ((cx + w * 0.44, cy, h - 0.08), (0.08, length, 0.08), (0.0, 0.0, 0.0)))
    b.flush("THTH_SWAlley_SteelFrame", col)

    assets.place_row(
        ["bicycle_blue", "bicycle_white"], "THTH_SWAlley_Bike",
        (9.75, 236.2), (9.75, 241.2), 5,
        0.0, 90.0, col, yaw_jitter_deg=5.0, pos_jitter_m=0.04, seed=601,
    )
    assets.place_row(
        ["motorbike_scooter_red", "motorbike_scooter_white", "motorbike_scooter_blue", "motorbike_scooter_black"],
        "THTH_SWAlley_Moto",
        (9.95, 242.8), (9.95, 247.0), 4,
        0.0, 90.0, col, yaw_jitter_deg=5.0, pos_jitter_m=0.04, seed=602,
    )


def _flagpole(col, P):
    fx, fy = 34.0, 255.5
    add_box("THTH_Flagpole_PedestalBase", (fx, fy), (1.55, 1.55, 0.42), 0.0, col, P["stone_bench"])
    add_box("THTH_Flagpole_PedestalUpper", (fx, fy), (0.98, 0.98, 0.38), 0.42, col, P["white"])
    add_cylinder("THTH_Flagpole_Mast", (fx, fy), 0.075, 0.80, 10.0, 12, col, P["white"], top_radius=0.04)
    add_cylinder("THTH_Flagpole_Finial", (fx, fy), 0.09, 10.0, 10.20, 10, col, P["gold"], top_radius=0.02)
    add_cylinder("THTH_Flagpole_Halyard", (fx + 0.09, fy), 0.012, 1.25, 9.85, 6, col, P["iron"])
    add_uv_quad("THTH_Flagpole_VietnamFlag_S", (fx + 0.98, fy - 0.015, 9.24), 1.86, 1.24, 0.0, col, P["vietnam_flag"])
    add_uv_quad("THTH_Flagpole_VietnamFlag_N", (fx + 0.98, fy + 0.015, 9.24), 1.86, 1.24, 180.0, col, P["vietnam_flag"])


def _courtyard_props(col, assets):
    for i, (bx, by, yaw) in enumerate((
        (24.0, 253.5, 0.0),
        (44.0, 253.5, 0.0),
        (34.0, 258.4, 180.0),
    )):
        assets.place("vnpt_stone_bench", f"THTH_Courtyard_Bench_{i:02d}", (bx, by, 0.0), yaw, col)
    for i, (px, py) in enumerate((
        (32.2, 255.5),
        (35.8, 255.5),
        (22.2, 259.6),
        (46.0, 259.6),
    )):
        assets.place("potted_bougainvillea", f"THTH_Courtyard_Pot_{i:02d}", (px, py, 0.0), i * 35.0, col)
    assets.place("saigon_street_lamp", "THTH_Courtyard_Lamp_W", (19.0, 251.5, 0.0), 0.0, col)
    assets.place("saigon_street_lamp", "THTH_Courtyard_Lamp_E", (49.0, 251.5, 0.0), 0.0, col)


def build(spec, buildings, cols, mats, assets=None):
    if assets is None:
        assets = AssetLibrary(mats)
    col = cols["06_Zone6_THTH_BlockI_J"]
    P = {
        "ochre": _pick(mats, "mat_wall_colonial_ochre", "mat_wall_hcmus_yellow"),
        "red_tile": _pick(mats, "mat_roof_colonial_red_tile", "mat_roof_terracotta_tile"),
        "olive": _pick(mats, "mat_wood_olive_shutter", "mat_roof_steel_green"),
        "mint": _ensure_mint_balustrade_mat(mats),
        "offwhite": _pick(mats, "mat_wall_warm_cream", "mat_wall_block_i_cream", "mat_wall_light_grey"),
        "white": _pick(mats, "mat_pillar_white", "mat_wall_cream_white"),
        "cream": _pick(mats, "mat_wall_cream_white", "mat_wall_block_i_cream"),
        "block_i": _pick(mats, "mat_wall_block_i_cream", "mat_wall_warm_cream"),
        "roof": _pick(mats, "mat_roof_concrete_grey"),
        "concrete": _pick(mats, "mat_wall_cool_concrete", "mat_roof_concrete_grey"),
        "louver": _pick(mats, "mat_wall_louver_charcoal", "mat_roof_concrete_grey"),
        "iron": _pick(mats, "mat_metal_iron_black"),
        "glass": _pick(mats, "mat_glass_dark_curtain", "mat_glass_block_c_blue"),
        "glass_blue": _pick(mats, "mat_glass_stair_blue", "mat_glass_block_c_blue"),
        "red": _pick(mats, "mat_sign_red_header", "mat_stairs_red_runner"),
        "blue": _pick(mats, "mat_bleacher_blue", "mat_metal_shed_blue"),
        "brick": _pick(mats, "mat_wall_terracotta_canteen", "mat_wall_terracotta"),
        "bark": _pick(mats, "mat_bark_trunk"),
        "foliage": _pick(mats, "mat_foliage_canopy"),
        "stone_bench": _pick(mats, "mat_stone_bench", "mat_pillar_white"),
        "gold": _pick(mats, "mat_gold_frieze", "mat_wall_hcmus_yellow"),
        "canopy": _pick(mats, "mat_canopy_ribbed_white", "mat_pillar_white"),
        "board_white": _pick(mats, "mat_court_line_white", "mat_pillar_white"),
        "net": _pick(mats, "mat_canopy_ribbed_white", "mat_pillar_white"),
        "led_j": _pick(mats, "mat_led_thth_j", "mat_sign_red_header"),
        "sign_j": _pick(mats, "mat_sign_letter_j", "mat_sign_red_header"),
        "sign_canteen": _pick(mats, "mat_sign_canteen", "mat_sign_red_header"),
        "vietnam_flag": _pick(mats, "mat_sign_vietnam_flag", "mat_sign_red_header"),
        "lamp": _pick(mats, "mat_lamp_globe", "mat_pillar_white"),
        "pipe": _pick(mats, "mat_wall_light_grey", "mat_wall_cool_concrete"),
    }

    _thth_colonial(buildings["bldg_thth_colonial_mid"], col, P, assets)
    _block_j(buildings["bldg_block_j_thth"], col, P, assets)
    _block_i(buildings["bldg_block_i"], col, P, assets)
    _mobile_hoop("THTH_Colonial_MobileHoop", 34.0, 250.2, 1.0, col, P)
    _nw_canteen(col, P, assets)
    _sw_covered_alley(col, P, assets)
    _flagpole(col, P)
    _courtyard_props(col, assets)
