#!/usr/bin/env python3
"""Zone 4: Library Tower G, Baobab, Hall D, HCMUS enclave, separation fence, toxic plants."""

from __future__ import annotations

import math
from typing import Any

import bpy

from lib_arch import (
    add_baobab_tree,
    add_batched_boxes,
    add_box,
    add_cylinder,
    add_extruded_polygon,
    add_sloped_ramp,
    add_stepped_stair_flight,
    add_uv_quad,
    add_window_facade_strip,
    ensure_ccw_polygon_2d,
)
from lib_assets import AssetLibrary

COL = "04_Zone4_LibraryG_HallD"
Z_CAP = 40.2


def _mat(mats: dict[str, Any], key: str, rgba: tuple[float, float, float, float], rough: float = 0.7, metal: float = 0.0):
    if key in mats:
        return mats[key]
    m = bpy.data.materials.new(name=key)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    if m.node_tree:
        b = m.node_tree.nodes.get("Principled BSDF")
        if b:
            b.inputs["Base Color"].default_value = rgba
            b.inputs["Roughness"].default_value = rough
            b.inputs["Metallic"].default_value = metal
    mats[key] = m
    return m


class Frame:
    def __init__(self, p0, p1):
        self.o = p0
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        self.L = math.hypot(dx, dy)
        self.u = (dx / self.L, dy / self.L)
        self.n = (-self.u[1], self.u[0])
        self.out = (self.u[1], -self.u[0])
        self.yaw = math.degrees(math.atan2(dy, dx))

    def pt(self, along_m, outward_m=0.0):
        return (self.o[0] + self.u[0] * along_m + self.out[0] * outward_m, self.o[1] + self.u[1] * along_m + self.out[1] * outward_m)

    def box(self, along_m, outward_m, zc, sa, so, sz, rx=0.0, ry=0.0, dyaw=0.0):
        x, y = self.pt(along_m, outward_m)
        return ((x, y, zc), (sa, so, sz), (rx, ry, self.yaw + dyaw))


def _edges(poly):
    pts = ensure_ccw_polygon_2d(poly)
    return [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))], pts


def _offset_inward(pts, d):
    n = len(pts)
    lines = []
    for i in range(n):
        p0, p1 = pts[i], pts[(i + 1) % n]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        lines.append(((p0[0] + nx * d, p0[1] + ny * d), (ux, uy)))
    out = []
    for i in range(n):
        (a, ua), (b, ub) = lines[i - 1], lines[i]
        den = ua[0] * ub[1] - ua[1] * ub[0]
        if abs(den) < 1e-6:
            out.append(b)
            continue
        t = ((b[0] - a[0]) * ub[1] - (b[1] - a[1]) * ub[0]) / den
        out.append((a[0] + ua[0] * t, a[1] + ua[1] * t))
    return out


def _mullion_pts(p0, p1, spacing):
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    n = max(1, int(round(L / spacing)))
    return [(p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n) for i in range(n + 1)]


def _build_library(spec, buildings, cols, mats, assets: AssetLibrary):
    col = cols[COL]
    b = buildings["bldg_library_g"]
    white = mats["mat_wall_library_g_white"]
    roof_m = mats["mat_roof_white_slab"]
    charcoal = mats["mat_wall_louver_charcoal"]
    orange = mats.get("mat_wall_orange_lattice") or mats.get("mat_breeze_block") or mats["mat_wall_terracotta"]
    glass = mats["mat_glass_dark_curtain"]
    pillar_w = mats["mat_pillar_white"]
    alum = _mat(mats, "mat_metal_aluminum", (0.78, 0.8, 0.82, 1.0), 0.35, 0.8)
    silver = _mat(mats, "mat_metal_silver_rail", (0.82, 0.83, 0.85, 1.0), 0.3, 0.9)
    clear = _mat(mats, "mat_glass_clear_door", (0.55, 0.72, 0.82, 0.6), 0.1)
    tile = mats["mat_ground_sidewalk"]
    ink = mats["mat_metal_iron_black"]
    kiosk = _mat(mats, "mat_kiosk_orange", (0.93, 0.45, 0.12, 1.0), 0.5)
    sign_lib = mats.get("mat_sign_library") or mats["mat_metal_shed_blue"]

    edges, pts = _edges(b["polygonXY_m"][:-1])
    FLOOR0, FH = 4.2, 3.6
    BODY_TOP, ROOF_TOP = 39.2, 40.2
    floor_bases = [FLOOR0 + FH * k for k in range(10)]

    add_extruded_polygon("LibraryG_Upper_L1toL10", pts, FLOOR0, BODY_TOP, col, white, roof_m)

    lobby_pts = _offset_inward(pts, 2.0)
    panes, mull, doors_f, doors_g = [], [], [], []
    for i in range(len(lobby_pts)):
        p0, p1 = lobby_pts[i], lobby_pts[(i + 1) % len(lobby_pts)]
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.5:
            continue
        f = Frame(p0, p1)
        mid_o = 0.0
        panes.append(f.box(f.L / 2, mid_o, 2.05, f.L, 0.08, 4.0))
        for k, mp in enumerate(_mullion_pts(p0, p1, 1.6)):
            mull.append(((mp[0], mp[1], 2.05), (0.1, 0.1, 4.1), (0, 0, f.yaw)))
        mull.append(f.box(f.L / 2, mid_o, 0.1, f.L, 0.14, 0.2))
        mull.append(f.box(f.L / 2, mid_o, 4.05, f.L, 0.14, 0.2))
        mull.append(f.box(f.L / 2, mid_o, 3.1, f.L, 0.1, 0.07))
    add_batched_boxes("LibraryG_GF_GlassLobby", panes, col, glass)
    add_batched_boxes("LibraryG_GF_AluminumMullions", mull, col, alum)

    south = max((e for e in edges if Frame(*e).out[1] < -0.8), key=lambda e: Frame(*e).L)
    west = min((e for e in edges if Frame(*e).out[0] < -0.8), key=lambda e: abs((e[0][1] + e[1][1]) / 2 - 117.0))

    def lobby_edge_for(edge):
        mx, my = (edge[0][0] + edge[1][0]) / 2, (edge[0][1] + edge[1][1]) / 2
        best = None
        for i in range(len(lobby_pts)):
            p0, p1 = lobby_pts[i], lobby_pts[(i + 1) % len(lobby_pts)]
            fr = Frame(p0, p1) if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 0.5 else None
            if fr is None:
                continue
            dx, dy = fr.u
            ex, ey = Frame(*edge).u
            if abs(dx * ex + dy * ey) < 0.95:
                continue
            dist = abs((mx - p0[0]) * fr.n[0] + (my - p0[1]) * fr.n[1])
            if best is None or dist < best[0]:
                best = (dist, fr)
        return best[1]

    for tag, edge, a_pref in (("South", south, None), ("West", west, None)):
        fr = lobby_edge_for(edge)
        a = fr.L / 2
        dw, dh = 3.4, 2.7
        doors_g.append(fr.box(a, 0.0, dh / 2, dw, 0.06, dh))
        for s in (-dw / 2, -dw / 4 * 0, dw / 2):
            doors_f.append(fr.box(a + s, 0.12, dh / 2, 0.12, 0.16, dh))
        doors_f.append(fr.box(a, 0.12, dh, dw + 0.2, 0.16, 0.12))
        doors_f.append(fr.box(a, 0.12, 0.05, dw + 0.2, 0.16, 0.1))
        for s in (-0.12, 0.12):
            doors_f.append(fr.box(a + s, 0.2, 1.0, 0.04, 0.05, 1.3))
    add_batched_boxes("LibraryG_GF_DoubleGlassDoors", doors_g, col, clear)
    add_batched_boxes("LibraryG_GF_DoorFrames", doors_f, col, alum)

    COLUMN_INBOARD_M = 0.65
    COLUMN_END_MARGIN_M = 0.55
    shifted = []
    for e in edges:
        f = Frame(*e)
        if f.L < 3.0:
            continue
        n = max(1, int(round(f.L / 5.5)))
        for i in range(n + 1):
            a = min(max(f.L * i / n, COLUMN_END_MARGIN_M), f.L - COLUMN_END_MARGIN_M)
            shifted.append(f.box(a, -COLUMN_INBOARD_M, 2.1, 0.72, 0.72, 4.2))
    add_batched_boxes("LibraryG_GF_CharcoalColonnade", shifted, col, charcoal)
    add_extruded_polygon("LibraryG_GF_ColonnadePlatform", pts, 0.0, 0.12, col, tile)

    core_edge = max((e for e in edges if Frame(*e).out[0] > 0.8), key=lambda e: Frame(*e).L)
    fc = Frame(*core_edge)
    a_c = fc.L * 0.5
    core_gap0, core_gap1 = a_c - 1.9, a_c + 1.9

    ledges, louver = [], []
    for e in edges:
        f = Frame(*e)
        if f.L < 2.5:
            continue
        for zb in floor_bases:
            ledges.append(f.box(f.L / 2, 0.17, zb - 0.1, f.L + 0.34, 0.36, 0.28))
        ledges.append(f.box(f.L / 2, 0.17, FLOOR0 - 0.07, f.L + 0.34, 0.36, 0.14))
        facing = f.out
        if f.L < 6.0:
            continue
        if facing[1] < -0.7 or abs(facing[0]) > 0.7:
            segs = [(0.25, core_gap0), (core_gap1, f.L - 0.25)] if e == core_edge else [(0.25, f.L - 0.25)]
            for s0, s1 in segs:
                if s1 - s0 < 0.8:
                    continue
                for zb in floor_bases:
                    for dz in (0.55, 1.35, 2.15):
                        louver.append(f.box((s0 + s1) / 2, 0.46, zb + dz + 0.2, s1 - s0, 0.55, 0.06))
                        if zb + dz + 0.2 + 0.03 > 40.0:
                            raise ValueError("louver above 40.0")
            for a in _mullion_pts((0, 0), (f.L, 0), 3.0):
                if e == core_edge and core_gap0 - 0.15 < a[0] < core_gap1 + 0.15:
                    continue
                louver.append(f.box(a[0], 0.3, (FLOOR0 + 39.0) / 2, 0.08, 0.36, 39.0 - FLOOR0 - 0.2))
    add_batched_boxes("LibraryG_FloorSlabLedges", ledges, col, white)
    add_batched_boxes("LibraryG_CharcoalSunBreakerLouvers", louver, col, charcoal)

    for idx, e in enumerate(edges):
        f = Frame(*e)
        if f.L < 4.0:
            continue
        if e == core_edge:
            add_window_facade_strip(
                f"LibraryG_Windows_{idx}a", e[0], f.pt(core_gap0, 0.0), floor_bases, 1.6, 2.2, 3.0, 0.8, 0.04, col, charcoal, glass
            )
            add_window_facade_strip(
                f"LibraryG_Windows_{idx}b", f.pt(core_gap1, 0.0), e[1], floor_bases, 1.6, 2.2, 3.0, 0.8, 0.04, col, charcoal, glass
            )
        else:
            add_window_facade_strip(
                f"LibraryG_Windows_{idx}", e[0], e[1], floor_bases, 1.6, 2.3, 3.0, 0.8, 0.04, col, charcoal, glass
            )

    lat = []
    zt = 39.0
    z = FLOOR0 + 0.3
    while z < zt:
        lat.append(fc.box(a_c, 0.12, z, 3.4, 0.2, 0.09))
        z += 0.45
    for i in range(9):
        lat.append(fc.box(a_c - 1.6 + i * 0.4, 0.12, (FLOOR0 + 0.3 + zt) / 2, 0.09, 0.2, zt - FLOOR0 - 0.3))
    for i in range(8):
        for j in range(int((zt - FLOOR0) / 1.8)):
            lat.append(fc.box(a_c - 1.4 + i * 0.4, 0.14, FLOOR0 + 0.9 + j * 1.8, 0.22, 0.14, 0.22, ry=0.0, dyaw=0.0))
    add_batched_boxes("LibraryG_TerracottaLatticeStairCore", lat, col, orange)
    add_batched_boxes("LibraryG_StairCoreBackpanel", [fc.box(a_c, 0.02, (FLOOR0 + zt) / 2, 3.6, 0.1, zt - FLOOR0)], col, mats["mat_wall_terracotta"])

    nw_edge = max((e for e in edges if Frame(*e).out[1] > 0.8), key=lambda e: Frame(*e).L)
    fn = Frame(*nw_edge)
    scr = []
    for j in range(15):
        zc = 20.4 + j * 1.2
        for i in range(5):
            a = 1.2 + i * 1.2
            for (da, dz, sa, sz) in ((-0.5, 0, 0.1, 1.1), (0.5, 0, 0.1, 1.1), (0, 0.5, 1.1, 0.1), (0, -0.5, 1.1, 0.1)):
                scr.append(fn.box(a + da, 0.28, zc + dz, sa, 0.16, sz))
            scr.append(fn.box(a, 0.28, zc, 0.62, 0.14, 0.62, ry=0.0, dyaw=0.0))
            scr.append(fn.box(a, 0.28, zc, 0.62, 0.14, 0.62, rx=45.0))
    add_batched_boxes("LibraryG_WhiteBreezeBlockScreen_NW", scr, col, pillar_w)

    parapet, coping = [], []
    for e in edges:
        f = Frame(*e)
        if f.L < 0.5:
            continue
        parapet.append(f.box(f.L / 2, -0.15, (BODY_TOP + ROOF_TOP) / 2, f.L + 0.3, 0.3, ROOF_TOP - BODY_TOP))
        coping.append(f.box(f.L / 2, -0.15, ROOF_TOP + 0.04, f.L + 0.38, 0.38, 0.08))
    add_batched_boxes("LibraryG_RoofParapet", parapet, col, white)
    add_batched_boxes("LibraryG_RoofParapetCoping", coping, col, alum)

    crown = [
        ((64.2, 118.5, 39.75), (8.6, 0.45, 0.9), (0, 0, 0)),
        ((64.2, 114.2, 40.05), (9.2, 0.35, 0.28), (0, 0, 0)),
    ]
    for px in (-4.1, -1.4, 1.4, 4.1):
        crown.append(((64.2 + px, 116.3, 40.02), (0.28, 4.6, 0.22), (0, 0, 0)))
    add_batched_boxes("LibraryG_RooftopCrownPergola", crown, col, white)

    mr = [((64.6, 128.0, (BODY_TOP + ROOF_TOP) / 2), (4.6, 5.8, ROOF_TOP - BODY_TOP), (0, 0, 0))]
    mr.append(((64.6, 128.0, ROOF_TOP - 0.08), (5.0, 6.2, 0.16), (0, 0, 0)))
    add_batched_boxes("LibraryG_ElevatorMachineRoom", mr, col, charcoal)

    chillers, chiller_fans = [], []
    for cx, cy in ((59.5, 126.5), (59.5, 129.5), (69.5, 126.5)):
        chillers.append(((cx, cy, BODY_TOP + 0.45), (2.2, 1.4, 0.90), (0, 0, 0)))
        chiller_fans.append(((cx - 0.5, cy, BODY_TOP + 0.92), (0.75, 0.75, 0.04), (0, 0, 0)))
        chiller_fans.append(((cx + 0.5, cy, BODY_TOP + 0.92), (0.75, 0.75, 0.04), (0, 0, 0)))
    add_batched_boxes("LibraryG_RooftopHVACChillers", chillers, col, mats["mat_wall_light_grey"])
    add_batched_boxes("LibraryG_RooftopHVACFans", chiller_fans, col, ink)

    fs = Frame(*south)
    s_lat = []
    sa_c = fs.L * 0.5
    s_z0, s_z1 = FLOOR0 + FH * 2.0, FLOOR0 + FH * 5.0
    s_lat.append(fs.box(sa_c, 0.54, s_z0, 4.7, 0.30, 0.24))
    s_lat.append(fs.box(sa_c, 0.54, s_z1, 4.7, 0.30, 0.24))
    s_lat.append(fs.box(sa_c - 2.28, 0.54, (s_z0 + s_z1) * 0.5, 0.26, 0.30, s_z1 - s_z0))
    s_lat.append(fs.box(sa_c + 2.28, 0.54, (s_z0 + s_z1) * 0.5, 0.26, 0.30, s_z1 - s_z0))
    add_batched_boxes("LibraryG_SouthCenterBreezeFrame", s_lat, col, white)
    add_batched_boxes("LibraryG_SouthCenterBreezeShadowBack", [fs.box(sa_c, 0.34, (s_z0 + s_z1) * 0.5, 4.35, 0.08, s_z1 - s_z0 - 0.16)], col, charcoal)
    s_cells = []
    for rz in range(int((s_z1 - s_z0 - 0.4) / 0.55)):
        zc = s_z0 + 0.35 + rz * 0.55
        s_cells.append(fs.box(sa_c, 0.50, zc, 4.2, 0.18, 0.09))
    for ci in range(9):
        s_cells.append(fs.box(sa_c - 2.0 + ci * 0.5, 0.50, (s_z0 + s_z1) * 0.5, 0.09, 0.18, s_z1 - s_z0 - 0.2))
    add_batched_boxes("LibraryG_SouthCenterTerracottaPanel_L3toL5", s_cells, col, orange)
    bx_s, by_s = fs.pt(sa_c, 0.41)
    add_uv_quad("LibraryG_SouthBreezeTexPanel_L3toL5", (bx_s, by_s, (s_z0 + s_z1) * 0.5), 4.2, s_z1 - s_z0 - 0.24, fs.yaw, col, orange)

    piers = [
        fs.box(1.1, 0.34, (FLOOR0 + BODY_TOP) * 0.5, 1.5, 0.42, BODY_TOP - FLOOR0),
        fs.box(fs.L - 1.1, 0.34, (FLOOR0 + BODY_TOP) * 0.5, 1.5, 0.42, BODY_TOP - FLOOR0),
    ]
    add_batched_boxes("LibraryG_SouthSymmetricWhitePiers", piers, col, white)

    pier_win_g, pier_win_f = [], []
    for pa in (1.1, fs.L - 1.1):
        for zb in floor_bases:
            pier_win_g.append(fs.box(pa, 0.56, zb + 1.85, 0.62, 0.05, 1.95))
            pier_win_f.append(fs.box(pa, 0.58, zb + 0.86, 0.72, 0.10, 0.07))
            pier_win_f.append(fs.box(pa, 0.58, zb + 2.84, 0.72, 0.10, 0.07))
            pier_win_f.append(fs.box(pa - 0.33, 0.58, zb + 1.85, 0.06, 0.10, 2.02))
            pier_win_f.append(fs.box(pa + 0.33, 0.58, zb + 1.85, 0.06, 0.10, 2.02))
    add_batched_boxes("LibraryG_SouthPierWindows", pier_win_g, col, glass)
    add_batched_boxes("LibraryG_SouthPierWindowFrames", pier_win_f, col, alum)

    cw_mull, cw_fins = [], []
    cw_w = fs.L - 4.0
    if cw_w > 2.0:
        for k in range(int(cw_w / 1.5) + 1):
            ma = 2.0 + min(k * 1.5, cw_w)
            cw_mull.append(fs.box(ma, 0.24, (FLOOR0 + BODY_TOP) * 0.5, 0.06, 0.10, BODY_TOP - FLOOR0 - 0.2))
        for zb in floor_bases:
            cw_fins.append(fs.box(fs.L * 0.5, 0.28, zb + 0.12, cw_w, 0.24, 0.10))
    add_batched_boxes("LibraryG_SouthCurtainWallMullions", cw_mull, col, alum)
    add_batched_boxes("LibraryG_SouthSpandrelFins", cw_fins, col, white)

    terrace_box = [fs.box(fs.L * 0.5, 0.42, FLOOR0 + 0.32, fs.L - 1.2, 0.58, 0.55)]
    add_batched_boxes("LibraryG_L2PlantedTerraceCurb", terrace_box, col, white)
    terrace_fol = [fs.box(1.2 + i * 1.4, 0.42, FLOOR0 + 0.78, 0.95, 0.48, 0.48) for i in range(int((fs.L - 2.4) / 1.4) + 1)]
    add_batched_boxes("LibraryG_L2PlantedTerraceShrubs", terrace_fol, col, mats["mat_foliage_canopy"])

    fw = Frame(*west)
    ramp_x = 54.2
    add_sloped_ramp("LibraryG_WestWheelchairRamp", ramp_x, 1.8, 111.0, 118.0, 0.0, 0.45, 0.2, col, tile)
    add_box("LibraryG_WestRampLanding", (ramp_x + 0.3, 119.2), (2.4, 2.4, 0.45), 0.0, col, tile)
    rails = []
    ang = math.degrees(math.atan2(0.45, 7.0))
    ymid = 114.5
    for sx in (-0.95, 0.95):
        rails.append(((ramp_x + sx, ymid, 1.05 + 0.225), (0.05, 7.05, 0.05), (ang, 0, 0)))
        rails.append(((ramp_x + sx, ymid, 0.65 + 0.225), (0.04, 7.05, 0.04), (ang, 0, 0)))
        for k in range(8):
            yy = 111.0 + k * 1.0
            zz = 0.45 * (yy - 111.0) / 7.0
            rails.append(((ramp_x + sx, yy, zz + 0.52), (0.05, 0.05, 1.04), (0, 0, 0)))
    for sx in (-0.95, 0.95):
        rails.append(((ramp_x + sx, 119.2, 0.45 + 1.02), (0.05, 2.4, 0.05), (0, 0, 0)))
        rails.append(((ramp_x + sx, 119.2, 0.45 + 0.62), (0.04, 2.4, 0.04), (0, 0, 0)))
        rails.append(((ramp_x + sx, 120.35, 0.45 + 0.52), (0.05, 0.05, 1.04), (0, 0, 0)))
    add_batched_boxes("LibraryG_RampSilverTubularHandrail", rails, col, silver)

    sx0 = fs.pt(fs.L / 2, 0.0)[0]
    sy_stair = fs.pt(fs.L / 2, 0.0)[1]
    add_stepped_stair_flight("LibraryG_SouthEntranceSteps4", sx0, 6.4, sy_stair - 3.2, sy_stair - 0.1, 0.0, 0.6, 4, col, tile)
    add_box("LibraryG_SouthEntranceLanding", (sx0, sy_stair + 1.1), (6.4, 2.4, 0.6), 0.0, col, tile)
    hr = []
    stair_ang = math.degrees(math.atan2(0.6, 3.1))
    for s in (-3.1, 3.1):
        hr.append(((sx0 + s, sy_stair - 1.65, 1.25), (0.05, 3.2, 0.05), (stair_ang, 0, 0)))
        hr.append(((sx0 + s, sy_stair - 1.65, 0.92), (0.04, 3.2, 0.04), (stair_ang, 0, 0)))
        for k in range(4):
            yy = sy_stair - 3.15 + k * 1.0
            zz = 0.6 * k / 3.0
            hr.append(((sx0 + s, yy, zz + 0.48), (0.05, 0.05, 0.96), (0, 0, 0)))
    add_batched_boxes("LibraryG_SouthStepsHandrail", hr, col, silver)

    canopy_frame = [
        ((sx0, sy_stair - 1.35, 3.85), (6.8, 2.6, 0.10), (0, 0, 0)),
        ((sx0 - 3.2, sy_stair - 1.35, 4.18), (0.06, 2.75, 0.06), (18.0, 0, 0)),
        ((sx0 + 3.2, sy_stair - 1.35, 4.18), (0.06, 2.75, 0.06), (18.0, 0, 0)),
    ]
    add_batched_boxes("LibraryG_SouthEntranceCanopyFrame", canopy_frame, col, ink)
    add_box("LibraryG_SouthEntranceCanopyGlass", (sx0, sy_stair - 1.35), (6.5, 2.35, 0.04), 3.88, col, mats.get("mat_glass_canopy") or clear)

    lamp_mat = _mat(mats, "mat_lamp_globe", (0.98, 0.98, 0.94, 1.0), 0.2)
    lobby_lights = []
    for lx in (sx0 - 3.6, sx0 - 1.2, sx0 + 1.2, sx0 + 3.6):
        for ly in (sy_stair + 2.8, sy_stair + 5.2):
            lobby_lights.append(((lx, ly, 3.92), (1.4, 0.22, 0.06), (0, 0, 0)))
    add_batched_boxes("LibraryG_LobbyCeilingLights", lobby_lights, col, lamp_mat)

    inner = []
    ty = sy_stair + 3.4
    for i in range(4):
        x = sx0 - 2.4 + i * 1.6
        inner.append(((x, ty, 0.55), (0.12, 1.1, 1.1), (0, 0, 0)))
        inner.append(((x + 0.7, ty, 0.55), (0.12, 1.1, 1.1), (0, 0, 0)))
    add_batched_boxes("LibraryG_Turnstiles", inner, col, ink)
    flaps = [((sx0 - 2.4 + i * 1.6 + 0.35, ty, 0.95), (0.6, 0.04, 0.05), (0, 0, 0)) for i in range(4)]
    add_batched_boxes("LibraryG_TurnstileFlaps", flaps, col, alum)
    add_batched_boxes("LibraryG_BookReturnKiosk_24_7", [((sx0 + 3.4, ty + 1.6, 0.95), (1.3, 0.9, 1.9), (0, 0, 0)), ((sx0 + 3.4, ty + 1.12, 1.4), (0.6, 0.05, 0.1), (0, 0, 0))], col, kiosk)
    add_batched_boxes(
        "LibraryG_LobbyCoreAndDesk",
        [((64.5, 131.0, 2.1), (8.0, 2.2, 4.0), (0, 0, 0)), ((sx0 - 2.0, ty + 3.5, 0.5), (4.5, 0.9, 1.0), (0, 0, 0))],
        col,
        mats["mat_wall_light_grey"],
    )

    add_box("LibraryG_SouthEntranceFascia", (sx0, sy_stair + 0.08), (5.2, 0.24, 0.92), 3.05, col, mats["mat_metal_shed_blue"])
    add_uv_quad("LibraryG_Sign_THUVIEN", (sx0, sy_stair - 0.07, 3.51), 4.4, 0.84, fs.yaw, col, sign_lib)

    assets.place("vnpt_stone_bench", "LibraryG_Bench_01", (sx0 - 4.8, sy_stair - 2.2, 0.0), 0.0, col)
    assets.place("vnpt_stone_bench", "LibraryG_Bench_02", (sx0 + 4.8, sy_stair - 2.2, 0.0), 0.0, col)
    for pi, (px, py) in enumerate(((sx0 - 3.6, sy_stair - 3.4), (sx0 + 3.6, sy_stair - 3.4), (54.2, 110.2), (56.2, 110.2))):
        assets.place("potted_bougainvillea", f"LibraryG_Bougainvillea_{pi:02d}", (px, py, 0.0), pi * 45.0, col)
    assets.place("trash_bin_dual", "LibraryG_TrashBin_South", (sx0 + 3.8, sy_stair - 1.2, 0.0), 0.0, col)
    assets.place("trash_bin_dual", "LibraryG_TrashBin_West", (52.6, 116.5, 0.0), 90.0, col)
    assets.place("water_dispenser", "LibraryG_WaterDispenser_Lobby", (sx0 - 3.2, ty + 2.8, 0.12), 0.0, col)
    for bi, by_off in enumerate((122.2, 123.1, 124.0, 124.9)):
        assets.place("bicycle_blue" if bi % 2 == 0 else "bicycle_white", f"LibraryG_Bicycle_{bi:02d}", (53.4, by_off, 0.0), 90.0, col)
    for mi, (mx, my, mkey) in enumerate(((53.3, 127.0, "motorbike_scooter_red"), (53.3, 128.4, "motorbike_scooter_white"), (53.3, 129.8, "motorbike_scooter_black"))):
        assets.place(mkey, f"LibraryG_Motorbike_{mi:02d}", (mx, my, 0.0), 90.0, col)

    pf_x, pf_y = 75.2, 137.4
    add_box("LibraryG_CobaltPrefab_Body", (pf_x, pf_y), (4.0, 5.8, 2.8), 0.0, col, mats["mat_metal_shed_blue"], mats["mat_roof_white_slab"])
    add_box("LibraryG_CobaltPrefab_RoofOverhang", (pf_x, pf_y), (4.5, 6.3, 0.10), 2.80, col, mats["mat_roof_white_slab"])
    pf_ribs = [((pf_x - 2.0 + i * 0.5, pf_y, 2.91), (0.06, 6.25, 0.04), (0, 0, 0)) for i in range(9)]
    add_batched_boxes("LibraryG_CobaltPrefab_RoofTrim", pf_ribs, col, alum)
    assets.place("ac_outdoor_unit", "LibraryG_CobaltPrefab_AC", (pf_x + 2.22, pf_y + 1.0, 1.8), 90.0, col)
    add_box("LibraryG_CobaltPrefab_Door", (pf_x, pf_y - 2.92), (1.05, 0.06, 2.15), 0.0, col, glass)
    add_batched_boxes(
        "LibraryG_CobaltPrefab_WhiteTrim",
        [
            ((pf_x, pf_y - 2.94, 2.19), (1.22, 0.10, 0.10), (0, 0, 0)),
            ((pf_x - 0.56, pf_y - 2.94, 1.11), (0.10, 0.10, 2.22), (0, 0, 0)),
            ((pf_x + 0.56, pf_y - 2.94, 1.11), (0.10, 0.10, 2.22), (0, 0, 0)),
            ((pf_x - 1.25, pf_y - 2.94, 1.55), (0.96, 0.10, 0.88), (0, 0, 0)),
            ((pf_x + 1.25, pf_y - 2.94, 1.55), (0.96, 0.10, 0.88), (0, 0, 0)),
        ],
        col,
        pillar_w,
    )
    add_batched_boxes(
        "LibraryG_CobaltPrefab_WinGlass",
        [
            ((pf_x - 1.25, pf_y - 2.98, 1.55), (0.80, 0.04, 0.72), (0, 0, 0)),
            ((pf_x + 1.25, pf_y - 2.98, 1.55), (0.80, 0.04, 0.72), (0, 0, 0)),
        ],
        col,
        glass,
    )

    sp = spec["landmarksAndTrees"]["baobab_tree"]
    bx, by = sp["center_xy"]
    add_baobab_tree(
        "CayBaoBap_Angola1993",
        (bx, by),
        sp["planter_radius_m"],
        sp["trunk_radius_m"],
        sp["canopy_radius_m"],
        sp["height_m"],
        col,
        mats["mat_wall_terracotta"],
        mats["mat_bark_trunk"],
        mats["mat_foliage_canopy"],
    )
    add_cylinder("CayBaoBap_StoneTreeCurb", (bx, by), sp["planter_radius_m"] + 0.14, 0.0, 0.34, 28, col, mats["mat_wall_cool_concrete"])
    picket_r = sp["planter_radius_m"] + 0.28
    pickets = []
    n_p = 32
    for i in range(n_p):
        a0 = 2.0 * math.pi * i / n_p
        a1 = 2.0 * math.pi * (i + 1) / n_p
        px0, py0 = bx + math.cos(a0) * picket_r, by + math.sin(a0) * picket_r
        px1, py1 = bx + math.cos(a1) * picket_r, by + math.sin(a1) * picket_r
        is_post = (i % 8 == 0)
        pw = 0.09 if is_post else 0.05
        ph = 1.14 if is_post else 1.04
        pickets.append(((px0, py0, ph * 0.5), (pw, pw, ph), (0, 0, 0)))
        seg_l = math.hypot(px1 - px0, py1 - py0)
        seg_yaw = math.degrees(math.atan2(py1 - py0, px1 - px0))
        pickets.append((((px0 + px1) * 0.5, (py0 + py1) * 0.5, 0.92), (seg_l, 0.04, 0.05), (0, 0, seg_yaw)))
        pickets.append((((px0 + px1) * 0.5, (py0 + py1) * 0.5, 0.28), (seg_l, 0.04, 0.05), (0, 0, seg_yaw)))
    add_batched_boxes("CayBaoBap_WhiteMetalPicketFence", pickets, col, pillar_w)
    plaque_m = _mat(mats, "mat_sign_baobab_purple", (0.38, 0.18, 0.58, 1.0), 0.5)
    sign_baobab = mats.get("mat_sign_baobab") or plaque_m
    add_batched_boxes("CayBaoBap_PlaquePost", [((bx, by - picket_r - 0.16, 0.45), (0.06, 0.06, 0.9), (0, 0, 0))], col, pillar_w)
    add_batched_boxes("CayBaoBap_Plaque_BAO_BAP", [((bx, by - picket_r - 0.19, 0.92), (0.72, 0.05, 0.38), (0, 0, 0))], col, plaque_m)
    add_uv_quad("CayBaoBap_PlaqueGraphic", (bx, by - picket_r - 0.23, 0.92), 0.68, 0.34, 0.0, col, sign_baobab)

    plaza_seams = []
    for k in range(-3, 4):
        plaza_seams.append(((bx + k * 2.2, by, 0.008), (0.03, 13.0, 0.004), (0, 0, 0)))
        plaza_seams.append(((bx, by + k * 2.2, 0.008), (13.0, 0.03, 0.004), (0, 0, 0)))
    add_batched_boxes("BaobabPlaza_TileSeams", plaza_seams, col, mats["mat_wall_cool_concrete"])
    assets.place("vnpt_stone_bench", "BaobabPlaza_Bench_W", (bx - picket_r - 2.1, by - 0.5, 0.0), 90.0, col)
    assets.place("vnpt_stone_bench", "BaobabPlaza_Bench_E", (bx + picket_r + 2.1, by - 0.5, 0.0), -90.0, col)
    assets.place("potted_bougainvillea", "BaobabPlaza_Planter_SW", (bx - picket_r - 1.6, by - picket_r - 1.2, 0.0), 15.0, col)
    assets.place("potted_bougainvillea", "BaobabPlaza_Planter_SE", (bx + picket_r + 1.6, by - picket_r - 1.2, 0.0), 75.0, col)
    for bi, bx_off in enumerate((-1.4, -0.5, 0.4, 1.3)):
        assets.place("bicycle_blue" if bi % 2 == 0 else "bicycle_white", f"BaobabPlaza_Bicycle_{bi:02d}", (bx + bx_off, by + picket_r + 1.8, 0.0), 0.0, col)


def _build_hall_d(buildings, cols, mats, assets: AssetLibrary):
    col = cols[COL]
    b = buildings["bldg_hall_d"]
    conc = mats["mat_wall_cool_concrete"]
    roof = mats["mat_roof_concrete_grey"]
    dark = mats["mat_glass_dark_curtain"]
    frame = mats["mat_wall_louver_charcoal"]
    white = mats["mat_pillar_white"]
    iron = mats["mat_metal_iron_black"]
    H = b["height_m"]
    edges, pts = _edges(b["polygonXY_m"][:-1])
    add_extruded_polygon("HallD_Body", pts, 0.0, H - 0.7, col, conc, roof)
    floors = [0.0, 3.9, 7.7]
    for idx, e in enumerate(edges):
        f = Frame(*e)
        if f.L > 20 and abs(f.out[1]) > 0.7:
            add_window_facade_strip(f"HallD_Windows_{'S' if f.out[1] < 0 else 'N'}", e[0], e[1], floors, 1.5, 1.8, 3.6, 0.95, 0.04, col, frame, dark)

    slabs, lou, rail_parts, drip_hoods, fluor_lights, downspouts = [], [], [], [], [], []
    south = max((e for e in edges if Frame(*e).out[1] < -0.7), key=lambda e: Frame(*e).L)
    north = max((e for e in edges if Frame(*e).out[1] > 0.7), key=lambda e: Frame(*e).L)
    fs, fn = Frame(*south), Frame(*north)
    for zb in (3.9, 7.7):
        slabs.append(fs.box(fs.L / 2, 0.9, zb - 0.1, fs.L, 1.8, 0.2))
        for k in range(int(fs.L / 3.0) + 1):
            rail_parts.append(fs.box(min(k * 3.0, fs.L - 0.05), 1.7, zb + 0.55, 0.12, 0.12, 1.1))
        rail_parts.append(fs.box(fs.L / 2, 1.7, zb + 1.08, fs.L, 0.1, 0.07))
        rail_parts.append(fs.box(fs.L / 2, 1.7, zb + 0.58, fs.L, 0.06, 0.05))
        for k in range(int(fs.L / 4.5)):
            fluor_lights.append(fs.box(2.2 + k * 4.5, 0.95, zb - 0.23, 1.25, 0.14, 0.05))
        for dz in (1.7, 2.1, 2.5, 2.9, 3.3):
            if zb + dz < H - 0.3:
                lou.append(fs.box(fs.L / 2, 1.9, zb + dz, fs.L - 0.2, 0.5, 0.05))
        slabs.append(fn.box(fn.L / 2, 0.45, zb - 0.1, fn.L, 0.9, 0.2))
    for zb in floors:
        drip_hoods.append(fn.box(fn.L / 2, 0.22, zb + 2.82, fn.L - 0.6, 0.38, 0.08))
    for frac in (0.04, 0.50, 0.96):
        downspouts.append(fs.box(fs.L * frac, 0.14, (H - 0.4) * 0.5, 0.10, 0.10, H - 0.4))
        downspouts.append(fn.box(fn.L * frac, 0.14, (H - 0.4) * 0.5, 0.10, 0.10, H - 0.4))
    slabs.append(fs.box(fs.L / 2, 0.3, H - 0.1, fs.L + 0.6, 0.8, 0.3))
    slabs.append(fn.box(fn.L / 2, 0.3, H - 0.1, fn.L + 0.6, 0.8, 0.3))
    add_batched_boxes("HallD_BalconyCorridorSlabs", slabs, col, conc)
    add_batched_boxes("HallD_BalconyRailPosts", rail_parts, col, iron)
    add_batched_boxes("HallD_HorizontalConcreteSunLouvers", lou, col, white)
    add_batched_boxes("HallD_WindowDripHoods", drip_hoods, col, conc)
    add_batched_boxes("HallD_CorridorFluorescentLights", fluor_lights, col, _mat(mats, "mat_lamp_globe", (0.98, 0.98, 0.94, 1.0), 0.2))
    add_batched_boxes("HallD_RainDownspouts", downspouts, col, mats.get("mat_chrome_inox") or conc)
    mid = [fs.box(k * 7.2, 1.9, (3.9 + 11.2) / 2, 0.14, 0.5, 7.4) for k in range(1, int(fs.L / 7.2) + 1) if k * 7.2 < fs.L - 1]
    add_batched_boxes("HallD_LouverMullions", mid, col, conc)

    parapet = []
    for e in edges:
        f = Frame(*e)
        parapet.append(f.box(f.L / 2, -0.15, H - 0.35, f.L + 0.3, 0.3, 0.7))
    add_batched_boxes("HallD_RoofParapet", parapet, col, conc)

    xmin = min(p[0] for p in pts)
    xmax = max(p[0] for p in pts)
    ycen = sum(p[1] for p in pts) / len(pts)
    for tag, x0, sgn in (("West", xmin, -1), ("East", xmax, 1)):
        sx = x0 + sgn * 1.9
        post, sl = [], []
        for dx in (-1.7, 1.7):
            for dy in (-2.4, 2.4):
                post.append(((sx + dx * 1.0, ycen + dy, H / 2), (0.3, 0.3, H), (0, 0, 0)))
        for zb in (3.9, 7.7, H - 0.15):
            sl.append(((sx, ycen, zb - 0.08), (3.9, 5.4, 0.16), (0, 0, 0)))
        add_batched_boxes(f"HallD_StairBay_{tag}_Frame", post + sl, col, conc)
        for fl, (z0, z1) in enumerate(((0.0, 3.9), (3.9, 7.7), (7.7, 11.3))):
            add_stepped_stair_flight(f"HallD_StairBay_{tag}_Flight{fl + 1}", sx + (0.9 if fl % 2 else -0.9), 1.4, ycen - 2.2, ycen + 2.2, z0, z1 - 0.1, 12, col, conc, solid_base=False)
        add_batched_boxes(f"HallD_StairBay_{tag}_Rails", [((sx + dx, ycen, z + 0.5), (0.05, 5.2, 0.05), (0, 0, 0)) for dx in (-1.7, 1.7) for z in (4.4, 8.2)], col, iron)

    assets.place("rooftop_water_tank", "HallD_RoofWaterTank_01", (92.0, ycen, H), 0.0, col)
    assets.place("rooftop_water_tank", "HallD_RoofWaterTank_02", (95.8, ycen, H), 0.0, col)
    for ai, frac in enumerate((0.20, 0.45, 0.72)):
        ax_s, ay_s = fs.pt(fs.L * frac, 0.25)
        assets.place("ac_outdoor_unit", f"HallD_AC_S_{ai:02d}", (ax_s, ay_s, 6.2), fs.yaw, col)
        ax_n, ay_n = fn.pt(fn.L * frac, 0.25)
        assets.place("ac_outdoor_unit", f"HallD_AC_N_{ai:02d}", (ax_n, ay_n, 6.2), fn.yaw, col)


def _build_enclave(spec, buildings, cols, mats, assets: AssetLibrary):
    col = cols[COL]
    yellow = mats["mat_wall_hcmus_yellow"]
    roof = mats["mat_roof_concrete_grey"]
    dark = mats["mat_glass_dark_curtain"]
    frame = mats["mat_pillar_white"]
    fence_m = mats["mat_fence_hcmus"]
    iron = mats["mat_metal_iron_black"]
    block = mats["mat_wall_orange_lattice"]
    for bid, tag, floors in (
        ("bldg_hcmus_enclave_west", "HCMUS_Enclave", [0.0, 3.8, 7.6]),
        ("bldg_hcmus_nuclear_lab", "HCMUS_NuclearLab", [0.0, 3.9]),
    ):
        b = buildings[bid]
        H = b["height_m"]
        edges, pts = _edges(b["polygonXY_m"][:-1])
        add_extruded_polygon(f"{tag}_Body", pts, 0.0, H - 0.5, col, yellow, roof)
        slabs, blocks, par = [], [], []
        for i, e in enumerate(edges):
            f = Frame(*e)
            if f.L < 5:
                continue
            add_window_facade_strip(f"{tag}_Win_{i}", e[0], e[1], floors, 1.5, 1.5, 3.0, 1.0, 0.04, col, frame, dark)
            if f.L > 14.0:
                for zb in floors[1:]:
                    slabs.append(f.box(f.L / 2, 0.42, zb - 0.1, f.L, 0.84, 0.2))
                    for k in range(int(f.L / 0.6)):
                        blocks.append(f.box(0.3 + k * 0.6, 0.76, zb + 0.48, 0.42, 0.14, 0.56))
            par.append(f.box(f.L / 2, -0.12, H - 0.25, f.L + 0.24, 0.24, 0.5))
        add_batched_boxes(f"{tag}_CorridorSlabs", slabs, col, yellow)
        add_batched_boxes(f"{tag}_BreezeBlockCorridors", blocks, col, block)
        add_batched_boxes(f"{tag}_Parapet", par, col, yellow)

    poly = spec["landmarksAndTrees"]["hcmus_separation_fence_polyline_xy"]
    posts, rails, mesh, diag = [], [], [], []
    FH = 2.4
    for i in range(len(poly) - 1):
        p0, p1 = poly[i], poly[i + 1]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        if L < 0.2:
            continue
        yaw = math.degrees(math.atan2(dy, dx))
        ux, uy = dx / L, dy / L
        n = max(1, int(round(L / 3.0)))
        for k in range(n + 1):
            t = L * k / n
            posts.append(((p0[0] + ux * t, p0[1] + uy * t, FH / 2), (0.1, 0.1, FH), (0, 0, yaw)))
        for z in (0.08, FH - 0.04):
            rails.append((((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, z), (L, 0.06, 0.07), (0, 0, yaw)))
        mesh.append((((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, FH / 2), (L, 0.015, FH - 0.2), (0, 0, yaw)))
        bay = L / n
        ang = math.degrees(math.atan2(FH - 0.2, bay))
        dl = math.hypot(bay, FH - 0.2)
        for k in range(n):
            t = L * (k + 0.5) / n
            for s in (-1, 1):
                diag.append(((p0[0] + ux * t, p0[1] + uy * t, FH / 2), (dl, 0.02, 0.025), (0, s * ang, yaw)))
    add_batched_boxes("HCMUS_Fence_Posts", posts, col, iron)
    add_batched_boxes("HCMUS_Fence_TopBottomRails", rails, col, iron)
    add_batched_boxes("HCMUS_Fence_ChainLinkMeshPanels", mesh, col, fence_m)
    add_batched_boxes("HCMUS_Fence_ChainLinkDiagonals", diag, col, iron)

    tx, ty = 42.0, 144.0
    wood = _mat(mats, "mat_wood_olive_shutter", (0.42, 0.45, 0.28, 1.0), 0.8)
    pot = _mat(mats, "mat_pot_terracotta", (0.7, 0.35, 0.22, 1.0), 0.8)
    warn_y = _mat(mats, "mat_sign_warning_yellow", (0.98, 0.84, 0.1, 1.0), 0.5)
    sign_toxic = mats.get("mat_sign_toxic_plant") or warn_y
    rack = []
    for z in (0.3, 0.95, 1.6):
        rack.append(((tx, ty, z), (3.2, 0.7, 0.06), (0, 0, 0)))
    for sx in (-1.55, 1.55):
        for sy in (-0.32, 0.32):
            rack.append(((tx + sx, ty + sy, 0.9), (0.06, 0.06, 1.8), (0, 0, 0)))
    add_batched_boxes("ToxicPlants_NurseryRack", rack, col, wood)
    pots, leaves = [], []
    for z in (0.33, 0.98, 1.63):
        for i in range(8):
            px = tx - 1.4 + i * 0.4
            pots.append(((px, ty, z + 0.12), (0.22, 0.22, 0.24), (0, 0, 0)))
            leaves.append(((px, ty, z + 0.38), (0.36, 0.36, 0.3), (0, 0, 20 * i)))
            leaves.append(((px, ty, z + 0.45), (0.2, 0.5, 0.2), (0, 0, 20 * i + 50)))
    add_batched_boxes("ToxicPlants_Pots", pots, col, pot)
    add_batched_boxes("ToxicPlants_Foliage", leaves, col, mats["mat_foliage_canopy"])
    add_batched_boxes("ToxicPlants_WarningSign_CayThiNghiemCoDoc", [((tx, ty - 0.45, 2.15), (1.7, 0.05, 0.6), (0, 0, 0))], col, warn_y)
    add_uv_quad("ToxicPlants_Sign_CayCoDoc", (tx, ty - 0.50, 2.15), 1.64, 0.56, 0.0, col, sign_toxic, double_sided=True)
    add_uv_quad("HCMUS_Fence_Sign_CayCoDoc", (39.2, 138.0, 1.65), 1.48, 0.52, -90.0, col, sign_toxic, double_sided=True)
    for hi, hy in enumerate((136.0, 138.5, 141.0, 143.5, 146.0, 148.5)):
        assets.place("hedge_bush", f"ToxicAlley_HedgeBush_{hi:02d}", (40.2, hy, 0.0), hi * 23.0, col)


def build(spec, buildings, cols, mats, assets=None) -> None:
    if assets is None:
        assets = AssetLibrary(mats)
    _build_library(spec, buildings, cols, mats, assets)
    _build_hall_d(buildings, cols, mats, assets)
    _build_enclave(spec, buildings, cols, mats, assets)
