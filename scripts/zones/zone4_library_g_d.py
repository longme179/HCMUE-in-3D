#!/usr/bin/env python3
"""Zone 4: True-Site Library Tower G (11F, Nagecco 618m2), 3F Annex (way#1085632347),
Hall D (terracotta pitched roof), Baobab Plaza props, HCMUS enclave, separation fence, toxic plants."""

from __future__ import annotations

import math
from typing import Any

import bpy

from lib_arch import (
    add_batched_boxes,
    add_box,
    add_cylinder,
    add_extruded_polygon,
    add_pitched_roof_from_polygon,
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
        return (
            self.o[0] + self.u[0] * along_m + self.out[0] * outward_m,
            self.o[1] + self.u[1] * along_m + self.out[1] * outward_m,
        )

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


def _build_tripartite_main_facade(
    tag: str,
    f: Frame,
    floor0: float,
    fh: float,
    body_top: float,
    floor_bases: list[float],
    col,
    mats,
    white,
    charcoal,
    orange,
    glass,
    alum,
    foliage,
):
    """Builds the iconic Nagecco 31m tripartite facade (used on BOTH South & North elevations):
    - Crisp matte-white flanking piers (5.6m each) with 2 staggered narrow vertical slot-window tracks
    - Recessed dark-teal/charcoal curtain glass core (19.8m) with dense horizontal charcoal louvers
    - Centered L3-L5 thick white-framed square cutout (7.6m x 7.6m): upper 70% terracotta-orange
      perforated breeze-block lattice + lower 30% recessed glazed/planted loggia slot
    - Centered L8-L9 wide horizontal white-framed recessed loggia (9.6m x 2.7m)
    - L2 white concrete planted terrace planter curb with lush shrubs
    """
    pier_w = 5.6
    core_a0, core_a1 = pier_w, f.L - pier_w
    core_w = core_a1 - core_a0
    ac = f.L * 0.5
    h_upper = body_top - floor0
    z_mid_upper = (floor0 + body_top) * 0.5

    # 1. Flanking white structural side piers proud of the dark curtain glass core
    piers = [
        f.box(pier_w * 0.5, 0.28, z_mid_upper, pier_w, 0.56, h_upper),
        f.box(f.L - pier_w * 0.5, 0.28, z_mid_upper, pier_w, 0.56, h_upper),
    ]
    add_batched_boxes(f"LibraryG_{tag}_WhiteSidePiers", piers, col, white)

    # Staggered vertical narrow slot windows on left & right white piers (matches Nagecco & real photo!)
    pier_win_g, pier_win_f = [], []
    pier_tracks = [
        (1.45, 0), (4.05, 1),
        (f.L - 4.05, 1), (f.L - 1.45, 0),
    ]
    for track_a, parity in pier_tracks:
        for idx_fl, zb in enumerate(floor_bases):
            if (idx_fl + parity) % 2 == 0 or idx_fl in (2, 5, 8):
                pier_win_g.append(f.box(track_a, 0.57, zb + 1.80, 0.68, 0.06, 2.35))
                pier_win_f.append(f.box(track_a, 0.59, zb + 0.60, 0.78, 0.09, 0.07))
                pier_win_f.append(f.box(track_a, 0.59, zb + 3.00, 0.78, 0.09, 0.07))
                pier_win_f.append(f.box(track_a - 0.36, 0.59, zb + 1.80, 0.06, 0.09, 2.44))
                pier_win_f.append(f.box(track_a + 0.36, 0.59, zb + 1.80, 0.06, 0.09, 2.44))
    add_batched_boxes(f"LibraryG_{tag}_PierSlotGlass", pier_win_g, col, glass)
    add_batched_boxes(f"LibraryG_{tag}_PierSlotFrames", pier_win_f, col, charcoal)

    # 2. Recessed dark glass curtain wall & vertical aluminum mullions + floor spandrels across center core
    cw_glass = [f.box(ac, 0.08, z_mid_upper, core_w, 0.08, h_upper - 0.15)]
    cw_mull = []
    n_mull = max(6, int(round(core_w / 1.55)))
    for i in range(n_mull + 1):
        ma = core_a0 + core_w * i / n_mull
        cw_mull.append(f.box(ma, 0.16, z_mid_upper, 0.08, 0.14, h_upper - 0.1))
    cw_spandrel = [f.box(ac, 0.18, zb + 0.08, core_w, 0.24, 0.28) for zb in floor_bases]
    add_batched_boxes(f"LibraryG_{tag}_CoreGlassWall", cw_glass, col, glass)
    add_batched_boxes(f"LibraryG_{tag}_CoreMullions", cw_mull, col, charcoal)
    add_batched_boxes(f"LibraryG_{tag}_CoreSpandrels", cw_spandrel, col, charcoal)

    # 3. Centered L3-L5 Iconic Square White Frame + Terracotta-Orange Breeze-Block Screen + Open Balcony Slot
    sq_w = 7.8
    sq_a0, sq_a1 = ac - sq_w * 0.5, ac + sq_w * 0.5
    sq_z0 = floor0 + fh * 2.15  # ~11.9m
    sq_z1 = floor0 + fh * 4.55  # ~20.6m (~8.7m tall square)
    sq_zm = (sq_z0 + sq_z1) * 0.5
    sq_h = sq_z1 - sq_z0
    # Lower 28% is open recessed balcony window; upper 72% is terracotta-orange breeze-block screen!
    breeze_z0 = sq_z0 + sq_h * 0.28
    breeze_z1 = sq_z1 - 0.36

    sq_frame = [
        f.box(ac, 0.54, sq_z0 + 0.18, sq_w + 0.5, 0.62, 0.38),
        f.box(ac, 0.54, sq_z1 - 0.18, sq_w + 0.5, 0.62, 0.38),
        f.box(sq_a0, 0.54, sq_zm, 0.42, 0.62, sq_h),
        f.box(sq_a1, 0.54, sq_zm, 0.42, 0.62, sq_h),
        # Subtle balcony railing in lower opening
        f.box(ac, 0.58, sq_z0 + 1.15, sq_w - 0.4, 0.08, 0.08),
    ]
    add_batched_boxes(f"LibraryG_{tag}_CenterOrangeFrame", sq_frame, col, white)

    # Terracotta-orange breeze-block grid + UV textured screen panel
    cells = []
    rz_step = 0.55
    zc = breeze_z0 + 0.22
    while zc < breeze_z1 - 0.15:
        cells.append(f.box(ac, 0.50, zc, sq_w - 0.45, 0.18, 0.09))
        zc += rz_step
    for ci in range(13):
        ca = (sq_a0 + 0.45) + (sq_w - 0.90) * ci / 12.0
        cells.append(f.box(ca, 0.50, (breeze_z0 + breeze_z1) * 0.5, 0.09, 0.18, breeze_z1 - breeze_z0))
    add_batched_boxes(f"LibraryG_{tag}_CenterBreezeGrid", cells, col, orange)
    add_batched_boxes(
        f"LibraryG_{tag}_CenterBreezeShadow",
        [f.box(ac, 0.34, (breeze_z0 + breeze_z1) * 0.5, sq_w - 0.5, 0.08, breeze_z1 - breeze_z0)],
        col,
        charcoal,
    )
    bx_s, by_s = f.pt(ac, 0.42)
    add_uv_quad(
        f"LibraryG_{tag}_CenterBreezeTex",
        (bx_s, by_s, (breeze_z0 + breeze_z1) * 0.5),
        sq_w - 0.55,
        breeze_z1 - breeze_z0 - 0.1,
        f.yaw,
        col,
        orange,
    )
    # Planted green shrubs on the lower balcony ledge of the orange square frame
    sq_shrubs = [f.box(sq_a0 + 0.9 + k * 1.15, 0.46, sq_z0 + 0.62, 0.82, 0.42, 0.46) for k in range(6)]
    add_batched_boxes(f"LibraryG_{tag}_CenterFrameShrubs", sq_shrubs, col, foliage)

    # 4. Centered L8-L9 Wide Horizontal White-Framed Recessed Loggia (matches step_51 & Nagecco!)
    log_w = 9.4
    log_a0, log_a1 = ac - log_w * 0.5, ac + log_w * 0.5
    log_z0 = floor0 + fh * 7.25  # ~30.3m
    log_z1 = floor0 + fh * 8.15  # ~33.5m
    log_zm = (log_z0 + log_z1) * 0.5
    log_frame = [
        f.box(ac, 0.52, log_z0 + 0.16, log_w + 0.4, 0.58, 0.34),
        f.box(ac, 0.52, log_z1 - 0.16, log_w + 0.4, 0.58, 0.34),
        f.box(log_a0, 0.52, log_zm, 0.38, 0.58, log_z1 - log_z0),
        f.box(log_a1, 0.52, log_zm, 0.38, 0.58, log_z1 - log_z0),
        f.box(ac, 0.58, log_z0 + 1.05, log_w - 0.4, 0.06, 0.06),
    ]
    add_batched_boxes(f"LibraryG_{tag}_UpperLoggiaFrame", log_frame, col, white)

    # 5. Dense Horizontal Charcoal Sun-Breaker Louvers across center core (clipped around orange square & loggia!)
    louvers = []
    for zb in floor_bases:
        for dz in (0.55, 1.15, 1.75, 2.35, 2.95):
            zl = zb + dz
            if zl >= body_top - 0.25:
                continue
            # Check horizontal cutout intersections
            if sq_z0 - 0.15 <= zl <= sq_z1 + 0.15:
                segs = [(core_a0 + 0.15, sq_a0 - 0.22), (sq_a1 + 0.22, core_a1 - 0.15)]
            elif log_z0 - 0.15 <= zl <= log_z1 + 0.15:
                segs = [(core_a0 + 0.15, log_a0 - 0.20), (log_a1 + 0.20, core_a1 - 0.15)]
            else:
                segs = [(core_a0 + 0.15, core_a1 - 0.15)]
            for s0, s1 in segs:
                if s1 - s0 > 0.5:
                    louvers.append(f.box((s0 + s1) * 0.5, 0.38, zl, s1 - s0, 0.32, 0.06))
    add_batched_boxes(f"LibraryG_{tag}_CharcoalLouvers", louvers, col, charcoal)

    # 6. L2 Planted White Terrace Ledge along bottom of center core
    add_batched_boxes(
        f"LibraryG_{tag}_L2TerraceCurb",
        [f.box(ac, 0.52, floor0 + 0.32, core_w + 0.6, 0.62, 0.58)],
        col,
        white,
    )
    shrubs = [
        f.box(core_a0 + 0.8 + k * 1.45, 0.52, floor0 + 0.78, 0.96, 0.46, 0.48)
        for k in range(int((core_w - 1.2) / 1.45) + 1)
    ]
    add_batched_boxes(f"LibraryG_{tag}_L2TerraceShrubs", shrubs, col, foliage)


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
    clear = mats.get("mat_glass_canopy") or _mat(mats, "mat_glass_clear_door", (0.55, 0.72, 0.82, 0.55), 0.1)
    tile = mats["mat_ground_sidewalk"]
    ink = mats["mat_metal_iron_black"]
    kiosk = _mat(mats, "mat_kiosk_orange", (0.93, 0.45, 0.12, 1.0), 0.5)
    sign_lib = mats.get("mat_sign_library") or mats["mat_metal_shed_blue"]
    foliage = mats["mat_foliage_canopy"]

    edges, pts = _edges(b["polygonXY_m"][:-1])
    FLOOR0, FH = 4.2, 3.35
    BODY_TOP, ROOF_TOP = 37.7, 40.2
    floor_bases = [FLOOR0 + FH * k for k in range(10)]
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)

    # Upper 10-story structural core (L1-L10)
    add_extruded_polygon("LibraryG_Upper_L1toL10", pts, FLOOR0, BODY_TOP, col, white, roof_m)

    # Ground-floor recessed glass lobby (2.0m inset under colonnade overhang)
    lobby_pts = _offset_inward(pts, 1.8)
    panes, mull = [], []
    for i in range(len(lobby_pts)):
        p0, p1 = lobby_pts[i], lobby_pts[(i + 1) % len(lobby_pts)]
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.5:
            continue
        f = Frame(p0, p1)
        panes.append(f.box(f.L / 2, 0.0, 2.08, f.L, 0.08, 4.05))
        for mp in _mullion_pts(p0, p1, 1.8):
            mull.append(((mp[0], mp[1], 2.08), (0.10, 0.10, 4.15), (0, 0, f.yaw)))
        mull.append(f.box(f.L / 2, 0.0, 0.10, f.L, 0.14, 0.20))
        mull.append(f.box(f.L / 2, 0.0, 4.08, f.L, 0.14, 0.20))
        mull.append(f.box(f.L / 2, 0.0, 3.05, f.L, 0.10, 0.07))
    add_batched_boxes("LibraryG_GF_GlassLobby", panes, col, clear)
    add_batched_boxes("LibraryG_GF_AluminumMullions", mull, col, charcoal)

    # Ground floor dark structural colonnade pillars + stepped platform
    cols_gf = []
    for e in edges:
        f = Frame(*e)
        if f.L < 3.0:
            continue
        n = max(2, int(round(f.L / 5.2)))
        for i in range(n + 1):
            a = min(max(f.L * i / n, 0.6), f.L - 0.6)
            cols_gf.append(f.box(a, -0.58, 2.10, 0.72, 0.72, 4.20))
    add_batched_boxes("LibraryG_GF_CharcoalColonnade", cols_gf, col, charcoal)
    add_extruded_polygon("LibraryG_GF_ColonnadePlatform", pts, 0.0, 0.18, col, tile)

    # Identify the 4 cardinal edges of the 31m x 19m tower
    south = max((e for e in edges if Frame(*e).out[1] < -0.7), key=lambda e: Frame(*e).L)
    north = max((e for e in edges if Frame(*e).out[1] > 0.7), key=lambda e: Frame(*e).L)
    west = max((e for e in edges if Frame(*e).out[0] < -0.7), key=lambda e: Frame(*e).L)
    east = max((e for e in edges if Frame(*e).out[0] > 0.7), key=lambda e: Frame(*e).L)

    fs, fn, fw, fe = Frame(*south), Frame(*north), Frame(*west), Frame(*east)

    # Build authentic Nagecco tripartite main facades on BOTH South (toward Block B) & North (toward San M)!
    for tag, fr in (("South", fs), ("North", fn)):
        _build_tripartite_main_facade(
            tag, fr, FLOOR0, FH, BODY_TOP, floor_bases,
            col, mats, white, charcoal, orange, glass, alum, foliage,
        )

    # West & East solid white narrow end walls with 2 neat vertical window columns (matches 7MIoOTSc2co!)
    end_win_g, end_win_f, end_ledges = [], [], []
    for tag, fr in (("West", fw), ("East", fe)):
        for zb in floor_bases:
            end_ledges.append(fr.box(fr.L * 0.5, 0.08, zb, fr.L + 0.12, 0.18, 0.18))
            for frac in (0.30, 0.68):
                wa = fr.L * frac
                end_win_g.append(fr.box(wa, 0.05, zb + 1.65, 2.1, 0.06, 1.55))
                end_win_f.append(fr.box(wa, 0.09, zb + 0.86, 2.24, 0.12, 0.08))
                end_win_f.append(fr.box(wa, 0.09, zb + 2.44, 2.24, 0.12, 0.08))
                end_win_f.append(fr.box(wa - 1.08, 0.09, zb + 1.65, 0.08, 0.12, 1.64))
                end_win_f.append(fr.box(wa + 1.08, 0.09, zb + 1.65, 0.08, 0.12, 1.64))
        # Ground-floor dark exit door on West end wall (seen behind parked cars in 7MIoOTSc2co Frame 8-9!)
        if tag == "West":
            end_win_g.append(fr.box(fr.L * 0.52, 0.06, 1.35, 2.4, 0.08, 2.5))
            end_win_f.append(fr.box(fr.L * 0.52, 0.10, 2.62, 2.6, 0.14, 0.14))
    add_batched_boxes("LibraryG_EndWalls_Windows", end_win_g, col, glass)
    add_batched_boxes("LibraryG_EndWalls_Frames", end_win_f, col, charcoal)
    add_batched_boxes("LibraryG_EndWalls_FloorBands", end_ledges, col, white)

    # Rooftop parapet + floating white crown pergola canopy (Z = 37.7..40.2m — matches step_51!)
    parapet, coping = [], []
    for e in edges:
        f = Frame(*e)
        if f.L < 0.5:
            continue
        parapet.append(f.box(f.L / 2, -0.15, BODY_TOP + 0.55, f.L + 0.3, 0.32, 1.10))
        coping.append(f.box(f.L / 2, -0.15, BODY_TOP + 1.14, f.L + 0.38, 0.40, 0.09))
    add_batched_boxes("LibraryG_RoofParapet", parapet, col, white)
    add_batched_boxes("LibraryG_RoofParapetCoping", coping, col, alum)

    # Recessed upper penthouse + floating crisp-white rooftop pergola canopy beam at Z=40.0m
    add_box("LibraryG_RoofPenthouse", (cx, cy), (17.5, 11.2, 2.1), BODY_TOP, col, white, roof_m)
    crown = [
        ((cx, cy - 6.8, 40.02), (18.8, 1.6, 0.32), (0, 0, fs.yaw)),
        ((cx, cy + 6.8, 40.02), (18.8, 1.6, 0.32), (0, 0, fs.yaw)),
    ]
    for dx_p in (-8.6, -4.3, 0.0, 4.3, 8.6):
        for dy_p in (-6.8, 6.8):
            crown.append(((cx + dx_p, cy + dy_p, 38.85), (0.34, 0.34, 2.15), (0, 0, fs.yaw)))
    add_batched_boxes("LibraryG_RooftopCrownPergola", crown, col, white)

    chillers, chiller_fans = [], []
    for dx_c in (-11.2, 11.2):
        for dy_c in (-3.2, 3.2):
            chillers.append(((cx + dx_c, cy + dy_c, BODY_TOP + 0.45), (2.2, 1.4, 0.90), (0, 0, 0)))
            chiller_fans.append(((cx + dx_c, cy + dy_c, BODY_TOP + 0.92), (0.75, 0.75, 0.04), (0, 0, 0)))
    add_batched_boxes("LibraryG_RooftopHVACChillers", chillers, col, mats["mat_wall_light_grey"])
    add_batched_boxes("LibraryG_RooftopHVACFans", chiller_fans, col, ink)

    # North Main Entrance (facing San M & Baobab Plaza!): stainless-steel wheelchair ramp,
    # double glass entrance doors, cantilevered rain canopy, blue THƯ VIỆN fascia, turnstiles & 24/7 Return Station!
    nx0, ny0 = fn.pt(fn.L * 0.5, 0.0)
    # Ramp runs along the North facade from West (near Baobab!) up to the center doors (matches 7MIoOTSc2co Frame 14-16!)
    ramp_x0 = nx0 - 9.2
    ramp_x1 = nx0 - 2.2
    ramp_y = ny0 + 1.15
    # Build clean wedge-stepped ramp strictly above Z >= 0.0 (never dips below ground datum!)
    ramp_len = ramp_x1 - ramp_x0
    ramp_ang = -math.degrees(math.atan2(0.50, ramp_len))
    ramp_boxes = []
    n_ramp = 10
    seg_w = ramp_len / n_ramp
    for rk in range(n_ramp):
        h_k = 0.05 + 0.50 * (rk + 0.5) / n_ramp
        x_k = ramp_x0 + seg_w * (rk + 0.5)
        ramp_boxes.append(((x_k, ramp_y, h_k * 0.5), (seg_w + 0.02, 1.75, h_k), (0.0, 0.0, 0.0)))
    ramp_boxes.append(((nx0, ny0 + 1.15, 0.28), (5.8, 2.2, 0.56), (0.0, 0.0, fn.yaw)))
    add_batched_boxes("LibraryG_NorthWheelchairRamp", ramp_boxes, col, tile)

    # Brushed stainless-steel double-bar handrails along the North wheelchair ramp
    rails = []
    for sy_r in (-0.82, 0.82):
        rails.append((((ramp_x0 + ramp_x1) * 0.5, ramp_y + sy_r, 1.05), (ramp_len, 0.05, 0.05), (0.0, ramp_ang, 0.0)))
        rails.append((((ramp_x0 + ramp_x1) * 0.5, ramp_y + sy_r, 0.65), (ramp_len, 0.04, 0.04), (0.0, ramp_ang, 0.0)))
        for k in range(7):
            rx_k = ramp_x0 + ramp_len * k / 6.0
            rz_k = 0.50 * k / 6.0
            rails.append(((rx_k, ramp_y + sy_r, rz_k + 0.52), (0.05, 0.05, 1.02), (0.0, 0.0, 0.0)))
    add_batched_boxes("LibraryG_RampSilverHandrail", rails, col, silver)

    # North entrance glass canopy & blue THƯ VIỆN sign fascia
    canopy_frame = [
        ((nx0, ny0 + 1.45, 3.85), (7.6, 2.8, 0.10), (0, 0, fn.yaw)),
        ((nx0 - 3.6, ny0 + 1.45, 4.18), (0.06, 2.85, 0.06), (-16.0, 0, fn.yaw)),
        ((nx0 + 3.6, ny0 + 1.45, 4.18), (0.06, 2.85, 0.06), (-16.0, 0, fn.yaw)),
    ]
    add_batched_boxes("LibraryG_NorthEntranceCanopyFrame", canopy_frame, col, ink)
    add_box("LibraryG_NorthEntranceCanopyGlass", (nx0, ny0 + 1.45), (7.3, 2.55, 0.04), 3.88, col, clear)
    add_box("LibraryG_NorthEntranceFascia", (nx0, ny0 - 0.12), (5.6, 0.24, 0.92), 3.05, col, mats["mat_metal_shed_blue"])
    add_uv_quad("LibraryG_Sign_THUVIEN", (nx0, ny0 + 0.04, 3.51), 4.6, 0.84, fn.yaw, col, sign_lib)

    # White line-art book decal trim strips on ground-floor North glass wall (iconic visual signature!)
    decal_bars = []
    for k in range(10):
        da = 6.2 + k * 1.9
        decal_bars.append(fn.box(da, -1.72, 1.15, 0.55, 0.04, 0.72))
        decal_bars.append(fn.box(da + 0.68, -1.72, 1.42, 0.42, 0.04, 0.56))
    add_batched_boxes("LibraryG_GF_BookDecalGraphics", decal_bars, col, pillar_w)

    # Interior Ground Lobby: ceiling LED strips, turnstiles, security desk, 24/7 Return Station
    lamp_mat = _mat(mats, "mat_lamp_globe", (0.98, 0.98, 0.94, 1.0), 0.2)
    lobby_lights = []
    for lx in (nx0 - 5.0, nx0 - 1.6, nx0 + 1.6, nx0 + 5.0):
        for ly in (ny0 - 3.6, ny0 - 6.8):
            lobby_lights.append(((lx, ly, 3.92), (1.5, 0.22, 0.06), (0, 0, 0)))
    add_batched_boxes("LibraryG_LobbyCeilingLights", lobby_lights, col, lamp_mat)

    inner = []
    ty = ny0 - 4.4
    for i in range(4):
        x = nx0 - 2.4 + i * 1.6
        inner.append(((x, ty, 0.55), (0.12, 1.1, 1.1), (0, 0, 0)))
        inner.append(((x + 0.7, ty, 0.55), (0.12, 1.1, 1.1), (0, 0, 0)))
    add_batched_boxes("LibraryG_Turnstiles", inner, col, ink)
    flaps = [((nx0 - 2.4 + i * 1.6 + 0.35, ty, 0.95), (0.6, 0.04, 0.05), (0, 0, 0)) for i in range(4)]
    add_batched_boxes("LibraryG_TurnstileFlaps", flaps, col, alum)
    add_batched_boxes(
        "LibraryG_BookReturnKiosk_24_7",
        [
            ((nx0 - 4.8, ny0 - 2.6, 1.15), (1.6, 0.9, 2.3), (0, 0, 0)),
            ((nx0 - 4.8, ny0 - 2.12, 1.35), (0.6, 0.05, 0.45), (0, 0, 0)),
        ],
        col,
        mats["mat_metal_shed_blue"],
    )
    add_batched_boxes(
        "LibraryG_LobbyCoreAndDesk",
        [
            ((cx, cy - 3.2, 2.1), (8.6, 2.4, 4.0), (0, 0, 0)),
            ((nx0, ty - 2.2, 0.52), (5.0, 1.0, 1.04), (0, 0, 0)),
        ],
        col,
        mats["mat_wall_light_grey"],
    )

    # Plaza Furniture & Props around Library G North Entrance & Baobab Tree (11.6, 179.4)
    # Note: Hero Baobab tree + planter + white picket fence + BAO BÁP plaque are placed cleanly by zone0
    assets.place("vnpt_stone_bench", "LibraryG_Bench_N01", (nx0 + 6.2, ny0 + 2.4, 0.02), 180.0, col)
    assets.place("vnpt_stone_bench", "LibraryG_Bench_N02", (nx0 + 10.6, ny0 + 2.4, 0.02), 180.0, col)
    for pi, (px, py) in enumerate(((nx0 - 3.8, ny0 + 2.6), (nx0 + 3.8, ny0 + 2.6), (16.0, 175.0), (16.0, 162.0))):
        assets.place("potted_bougainvillea", f"LibraryG_Bougainvillea_{pi:02d}", (px, py, 0.02), pi * 45.0, col)
    assets.place("trash_bin_dual", "LibraryG_TrashBin_North", (nx0 + 4.8, ny0 + 1.8, 0.02), 180.0, col)
    assets.place("water_dispenser", "LibraryG_WaterDispenser_Lobby", (nx0 + 3.8, ty - 1.8, 0.18), 0.0, col)
    for bi, bx_off in enumerate((42.5, 43.4, 44.3, 45.2)):
        assets.place("bicycle_blue" if bi % 2 == 0 else "bicycle_white", f"LibraryG_Bicycle_{bi:02d}", (bx_off, ny0 + 1.8, 0.02), 0.0, col)

    # Baobab Plaza subtle paving seams around true Baobab position (11.6, 179.4)
    sp = spec["landmarksAndTrees"]["baobab_tree"]
    bx, by = sp["center_xy"]
    plaza_seams = []
    for k in range(-2, 3):
        plaza_seams.append(((bx + k * 2.2, by, 0.028), (0.03, 9.0, 0.004), (0, 0, 0)))
        plaza_seams.append(((bx, by + k * 2.2, 0.028), (9.0, 0.03, 0.004), (0, 0, 0)))
    add_batched_boxes("BaobabPlaza_TileSeams", plaza_seams, col, mats["mat_wall_cool_concrete"])
    assets.place("potted_bougainvillea", "BaobabPlaza_Planter_S", (bx - 2.4, by - 2.6, 0.02), 15.0, col)
    assets.place("potted_bougainvillea", "BaobabPlaza_Planter_E", (bx + 2.8, by - 1.8, 0.02), 75.0, col)


def _build_west_annex_3f(buildings, cols, mats, assets: AssetLibrary):
    """True low-rise 3-story white/grey building on way#1085632347 (X=55.1..72.4, Y=111.6..141.1, H=11.4m),
    immediately West of Hall D along Y=108m (previously mislabeled as 11F Library G!)."""
    col = cols[COL]
    b = buildings["bldg_block_h_south"]
    wall = mats["mat_wall_light_grey"]
    white = mats["mat_wall_block_b_white"]
    roof = mats["mat_roof_concrete_grey"]
    dark = mats["mat_glass_dark_curtain"]
    frame = mats["mat_wall_louver_charcoal"]
    H = float(b["height_m"])
    edges, pts = _edges(b["polygonXY_m"][:-1])
    floors = [0.0, 3.8, 7.6]

    add_extruded_polygon("AnnexWestD_Body", pts, 0.0, H - 0.55, col, wall, roof)
    parapet, ledges = [], []
    for idx, e in enumerate(edges):
        f = Frame(*e)
        parapet.append(f.box(f.L * 0.5, -0.14, H - 0.25, f.L + 0.28, 0.28, 0.55))
        if f.L < 5.0:
            continue
        add_window_facade_strip(
            f"AnnexWestD_Win_{idx}", e[0], e[1], floors, 1.5, 1.7, 3.2, 0.95, 0.04, col, frame, dark
        )
        for zb in floors[1:]:
            ledges.append(f.box(f.L * 0.5, 0.22, zb - 0.08, f.L + 0.2, 0.42, 0.18))
    add_batched_boxes("AnnexWestD_Parapet", parapet, col, white)
    add_batched_boxes("AnnexWestD_FloorLedges", ledges, col, white)

    # Rooftop water tanks & AC units + small cobalt-blue prefab office right beside its NE yard
    assets.place("rooftop_water_tank", "AnnexWestD_RoofTank_01", (64.2, 130.0, H - 0.52), 0.0, col)
    assets.place("rooftop_water_tank", "AnnexWestD_RoofTank_02", (64.2, 133.5, H - 0.52), 0.0, col)
    for ai, ay in enumerate((115.0, 124.0, 134.0)):
        assets.place("ac_outdoor_unit", f"AnnexWestD_AC_{ai:02d}", (70.0, ay, 5.8), 90.0, col)

    pf_x, pf_y = 74.6, 136.8
    add_box("AnnexWestD_CobaltPrefab_Body", (pf_x, pf_y), (3.8, 5.4, 2.8), 0.0, col, mats["mat_metal_shed_blue"], mats["mat_roof_white_slab"])
    add_box("AnnexWestD_CobaltPrefab_Roof", (pf_x, pf_y), (4.3, 5.9, 0.10), 2.80, col, mats["mat_roof_white_slab"])


def _build_hall_d(buildings, cols, mats, assets: AssetLibrary):
    col = cols[COL]
    b = buildings["bldg_hall_d"]
    conc = mats["mat_wall_cool_concrete"]
    roof = mats["mat_roof_concrete_grey"]
    terra_roof = mats.get("mat_roof_terracotta_tile") or mats["mat_roof_colonial_red_tile"]
    dark = mats["mat_glass_dark_curtain"]
    frame = mats["mat_wall_louver_charcoal"]
    white = mats["mat_pillar_white"]
    iron = mats["mat_metal_iron_black"]
    H = b["height_m"]
    edges, pts = _edges(b["polygonXY_m"][:-1])
    add_extruded_polygon("HallD_Body", pts, 0.0, H - 0.7, col, conc, roof)
    # Real 2026 satellite confirms Giảng đường D carries a warm terracotta-red pitched hipped roof!
    add_pitched_roof_from_polygon("HallD_TerracottaHippedRoof", pts, H - 0.65, H + 2.35, col, terra_roof, hip_inset_ratio=0.14, overhang_m=0.45)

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
            if zb + dz < H - 0.7:
                lou.append(fs.box(fs.L / 2, 1.9, zb + dz, fs.L - 0.2, 0.5, 0.05))
        slabs.append(fn.box(fn.L / 2, 0.45, zb - 0.1, fn.L, 0.9, 0.2))
    for zb in floors:
        drip_hoods.append(fn.box(fn.L / 2, 0.22, zb + 2.82, fn.L - 0.6, 0.38, 0.08))
    for frac in (0.04, 0.50, 0.96):
        downspouts.append(fs.box(fs.L * frac, 0.14, (H - 0.7) * 0.5, 0.10, 0.10, H - 0.7))
        downspouts.append(fn.box(fn.L * frac, 0.14, (H - 0.7) * 0.5, 0.10, 0.10, H - 0.7))
    add_batched_boxes("HallD_BalconyCorridorSlabs", slabs, col, conc)
    add_batched_boxes("HallD_BalconyRailPosts", rail_parts, col, iron)
    add_batched_boxes("HallD_HorizontalConcreteSunLouvers", lou, col, white)
    add_batched_boxes("HallD_WindowDripHoods", drip_hoods, col, conc)
    add_batched_boxes("HallD_CorridorFluorescentLights", fluor_lights, col, _mat(mats, "mat_lamp_globe", (0.98, 0.98, 0.94, 1.0), 0.2))
    add_batched_boxes("HallD_RainDownspouts", downspouts, col, mats.get("mat_chrome_inox") or conc)
    mid = [fs.box(k * 7.2, 1.9, (3.9 + 10.6) / 2, 0.14, 0.5, 6.8) for k in range(1, int(fs.L / 7.2) + 1) if k * 7.2 < fs.L - 1]
    add_batched_boxes("HallD_LouverMullions", mid, col, conc)

    xmin = min(p[0] for p in pts)
    xmax = max(p[0] for p in pts)
    ycen = sum(p[1] for p in pts) / len(pts)
    for tag, x0, sgn in (("West", xmin, -1), ("East", xmax, 1)):
        sx = x0 + sgn * 1.9
        post, sl = [], []
        for dx in (-1.7, 1.7):
            for dy in (-2.4, 2.4):
                post.append(((sx + dx * 1.0, ycen + dy, (H - 0.7) / 2), (0.3, 0.3, H - 0.7), (0, 0, 0)))
        for zb in (3.9, 7.7, H - 0.75):
            sl.append(((sx, ycen, zb - 0.08), (3.9, 5.4, 0.16), (0, 0, 0)))
        add_batched_boxes(f"HallD_StairBay_{tag}_Frame", post + sl, col, conc)
        for fl, (z0, z1) in enumerate(((0.0, 3.9), (3.9, 7.7), (7.7, H - 0.8))):
            add_stepped_stair_flight(f"HallD_StairBay_{tag}_Flight{fl + 1}", sx + (0.9 if fl % 2 else -0.9), 1.4, ycen - 2.2, ycen + 2.2, z0, z1 - 0.1, 12, col, conc, solid_base=False)
        add_batched_boxes(f"HallD_StairBay_{tag}_Rails", [((sx + dx, ycen, z + 0.5), (0.05, 5.2, 0.05), (0, 0, 0)) for dx in (-1.7, 1.7) for z in (4.4, 8.2)], col, iron)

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
    _build_west_annex_3f(buildings, cols, mats, assets)
    _build_hall_d(buildings, cols, mats, assets)
    _build_enclave(spec, buildings, cols, mats, assets)
