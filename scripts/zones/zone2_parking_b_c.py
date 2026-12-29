#!/usr/bin/env python3
"""Zone 2: Block B (7F open Sanh B pilotis), Block C (11F East rotunda + Canteen), skybridges, Card-Swipe Booth."""

from __future__ import annotations

import math
import random

from lib_arch import (
    add_balustrade_strip,
    add_batched_boxes,
    add_box,
    add_curved_prism,
    add_cylinder,
    add_extruded_polygon,
    add_pitched_roof_from_polygon,
    add_sloped_ramp,
    add_uv_quad,
    add_window_facade_strip,
    ensure_ccw_polygon_2d,
)
from lib_assets import AssetLibrary

COL = "02_Zone2_Parking_BlockB_BlockC"


class Palette:
    def __init__(self, mats):
        self._m = mats

    def __call__(self, key, fallback="mat_wall_cream_white"):
        m = self._m.get(key)
        if m is None:
            m = self._m.get(fallback)
        if m is None:
            m = next(iter(self._m.values()))
        return m


def point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-12) + x0):
            inside = not inside
    return inside


def inset_polygon(pts: list[tuple[float, float]], inset_m: float) -> list[list[float]]:
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    out = []
    for x, y in pts:
        vx, vy = x - cx, y - cy
        d = math.hypot(vx, vy) or 1.0
        scale = max(0.25, (d - inset_m) / d)
        out.append([cx + vx * scale, cy + vy * scale])
    return out


def build_block_b(buildings, P, col, assets: AssetLibrary) -> None:
    bb = buildings["bldg_block_b"]
    poly = bb["polygonXY_m"]
    ccw = ensure_ccw_polygon_2d(poly)
    white = P("mat_wall_block_b_white")
    pil = P("mat_pillar_white")
    roof_w = P("mat_roof_white_slab")
    slate_floor = P("mat_stone_plinth", "mat_wall_louver_charcoal")
    if "mat_granite_dark" in P._m and "mat_stone_plinth" not in P._m:
        slate_floor = P._m["mat_granite_dark"]
    base_dark = P("mat_bark_trunk", "mat_wall_louver_charcoal")
    louver = P("mat_wall_louver_charcoal")
    grey = P("mat_wall_light_grey")
    glass = P("mat_glass_dark_curtain")
    iron = P("mat_metal_iron_black")
    inox = P("mat_chrome_inox", "mat_pillar_white")
    maroon = P("mat_table_maroon", "mat_stairs_red_runner")
    sign_b = P("mat_sign_letter_b", "mat_metal_shed_blue")
    wood_louver = P("mat_wood_pergola_redbrown", "mat_bark_trunk")
    canopy_leaf = P("mat_foliage_canopy")
    vine_leaf = P("mat_vine_foliage", "mat_foliage_canopy")

    z_plinth = 0.45
    z_l1 = 4.20
    z_roof = 26.00
    z_top = 26.80
    floor_h = (z_roof - z_l1) / 6.0
    upper_zs = [z_l1 + i * floor_h for i in range(6)]

    add_extruded_polygon("BlockB_SanhB_MarbleFloor", poly, 0.0, z_plinth, col, grey, slate_floor)
    add_box("BlockB_South_MarblePlinth", (63.0, 68.8), (58.0, 2.8, z_plinth), 0.0, col, grey, slate_floor)
    add_box("BlockB_South_PlinthEdgeTrim", (63.0, 67.42), (58.0, 0.14, 0.12), z_plinth - 0.12, col, base_dark)

    for tag, rx in (("W", 58.0), ("E", 81.6)):
        add_sloped_ramp(f"BlockB_SouthRamp_{tag}", rx, 3.2, 65.0, 67.42, 0.0, z_plinth, 0.45, col, slate_floor)
        for side in (-1.55, 1.55):
            add_sloped_ramp(f"BlockB_RampRail_{tag}_{side:+.1f}", rx + side, 0.06, 65.1, 67.4, 0.90, z_plinth + 0.90, 0.06, col, inox)
            add_sloped_ramp(f"BlockB_RampMidRail_{tag}_{side:+.1f}", rx + side, 0.045, 65.1, 67.4, 0.56, z_plinth + 0.56, 0.045, col, inox)
            add_box(f"BlockB_RampPostBot_{tag}_{side:+.1f}", (rx + side, 65.15), (0.06, 0.06, 0.92), 0.0, col, inox)
            add_box(f"BlockB_RampPostTop_{tag}_{side:+.1f}", (rx + side, 67.38), (0.06, 0.06, 0.92), z_plinth, col, inox)

    perg_bases, perg_timber, perg_vines_top, perg_vines_drape = [], [], [], []
    perg_rng = random.Random(2026)
    y_front, y_back = 65.30, 67.24
    y_mid = (y_front + y_back) * 0.5
    for x0, x1 in ((36.0, 55.5), (61.0, 78.5)):
        span = x1 - x0
        cx_p = (x0 + x1) * 0.5
        n_posts = max(4, int(round(span / 3.25)) + 1)
        for i in range(n_posts):
            px = x0 + span * (i / (n_posts - 1))
            for py in (y_front, y_back):
                perg_bases.append(((px, py, 0.09), (0.22, 0.22, 0.18), (0, 0, 0)))
                perg_timber.append(((px, py, 1.72), (0.16, 0.16, 3.08), (0, 0, 0)))
                for k in range(3):
                    vz = 0.70 + k * 0.85 + perg_rng.uniform(-0.14, 0.14)
                    ang = perg_rng.uniform(0.0, 6.28)
                    sz = perg_rng.uniform(0.24, 0.38)
                    perg_vines_drape.append(
                        ((px + math.cos(ang) * 0.11, py + math.sin(ang) * 0.11, vz), (sz, sz, sz * 1.15), (0, 0, perg_rng.uniform(0, 90)))
                    )
            perg_timber.append(((px, y_mid, 3.20), (0.12, y_back - y_front + 0.16, 0.12), (0, 0, 0)))
            perg_timber.append(((px, y_front + 0.24, 2.98), (0.10, 0.56, 0.10), (45.0, 0.0, 0.0)))
            perg_timber.append(((px, y_back - 0.24, 2.98), (0.10, 0.56, 0.10), (-45.0, 0.0, 0.0)))
        for py in (y_front, y_back):
            perg_timber.append(((cx_p, py, 3.30), (span + 0.36, 0.14, 0.16), (0, 0, 0)))
        n_rafters = max(6, int(round(span / 0.65)) + 1)
        for r in range(n_rafters):
            rx_p = x0 + span * (r / (n_rafters - 1))
            perg_timber.append(((rx_p, y_mid, 3.40), (0.08, 2.30, 0.10), (0, 0, 0)))
        for py_b in (65.48, 66.02, 66.56, 67.10):
            perg_timber.append(((cx_p, py_b, 3.45), (span + 0.24, 0.05, 0.05), (0, 0, 0)))
        n_canopy = int(span * 2.4)
        for _ in range(n_canopy):
            vx = perg_rng.uniform(x0 - 0.15, x1 + 0.15)
            vy = perg_rng.uniform(65.12, 67.48)
            sx_v = perg_rng.uniform(0.42, 0.92)
            sy_v = perg_rng.uniform(0.38, 0.82)
            sz_v = perg_rng.uniform(0.22, 0.44)
            target = perg_vines_top if perg_rng.random() < 0.55 else perg_vines_drape
            target.append(((vx, vy, 3.55 + perg_rng.uniform(-0.08, 0.18)), (sx_v, sy_v, sz_v), (0, 0, perg_rng.uniform(0, 90))))
        for _ in range(int(span * 1.1)):
            vx = perg_rng.uniform(x0, x1)
            vy = perg_rng.uniform(65.10, 65.36)
            drop_h = perg_rng.uniform(0.45, 0.95)
            perg_vines_drape.append(((vx, vy, 3.42 - drop_h * 0.5), (0.26, 0.22, drop_h), (0, 0, perg_rng.uniform(0, 90))))
    add_batched_boxes("BlockB_SanhB_PergolaBases", perg_bases, col, base_dark)
    add_batched_boxes("BlockB_SanhB_PergolaTimber", perg_timber, col, wood_louver)
    add_batched_boxes("BlockB_SanhB_PergolaVines_Canopy", perg_vines_top, col, canopy_leaf)
    add_batched_boxes("BlockB_SanhB_PergolaVines_Drape", perg_vines_drape, col, vine_leaf)

    guard_rails = []
    for x0, x1 in ((35.5, 55.8), (60.2, 79.4), (83.8, 92.2)):
        mid_x = (x0 + x1) * 0.5
        span = x1 - x0
        guard_rails.append(((mid_x, 71.2, z_plinth + 0.94), (span, 0.055, 0.055), (0, 0, 0)))
        guard_rails.append(((mid_x, 71.2, z_plinth + 0.52), (span, 0.045, 0.045), (0, 0, 0)))
    for y0, y1 in ((71.5, 77.3), (77.9, 84.1), (84.7, 90.9)):
        mid_y = (y0 + y1) * 0.5
        span = y1 - y0
        guard_rails.append(((35.2, mid_y, z_plinth + 0.94), (0.055, span, 0.055), (0, 0, 0)))
        guard_rails.append(((35.2, mid_y, z_plinth + 0.52), (0.045, span, 0.045), (0, 0, 0)))
    add_batched_boxes("BlockB_Pilotis_InoxGuardRails", guard_rails, col, inox)

    col_shafts, col_bases, col_caps = [], [], []
    col_xs = [35.2 + i * 7.25 for i in range(13)] + [128.4]
    col_ys = [71.2, 77.6, 84.4, 91.2, 97.8]
    for cx in col_xs:
        for cy in col_ys:
            if not point_in_poly(cx, cy, ccw):
                continue
            if 65.5 <= cx <= 76.5 and 81.5 <= cy <= 90.0:
                continue
            col_bases.append(((cx, cy, z_plinth + 0.225), (0.72, 0.72, 0.45), (0, 0, 0)))
            col_shafts.append(((cx, cy, (z_plinth + 0.45 + z_l1) * 0.5), (0.64, 0.64, z_l1 - z_plinth - 0.45), (0, 0, 0)))
            col_caps.append(((cx, cy, z_l1 - 0.14), (0.82, 0.82, 0.28), (0, 0, 0)))
    for cx in (109.6, 113.7, 117.8):
        for cy in (68.3, 72.5):
            col_bases.append(((cx, cy, z_plinth + 0.225), (0.72, 0.72, 0.45), (0, 0, 0)))
            col_shafts.append(((cx, cy, (z_plinth + 0.45 + z_l1) * 0.5), (0.64, 0.64, z_l1 - z_plinth - 0.45), (0, 0, 0)))
    add_batched_boxes("BlockB_Pilotis_DarkBaseboards", col_bases, col, base_dark)
    add_batched_boxes("BlockB_Pilotis_WhiteColumns", col_shafts, col, pil)
    add_batched_boxes("BlockB_Pilotis_ColumnCaps", col_caps, col, pil)

    add_box("BlockB_Ground_WestStairCore", (36.2, 94.5), (4.6, 7.6, z_l1 - z_plinth), z_plinth, col, white)
    add_box("BlockB_Ground_EastStairCore", (125.6, 94.5), (6.6, 7.6, z_l1 - z_plinth), z_plinth, col, white)

    add_box("BlockB_SanhB_ElevatorCore", (71.0, 85.8), (10.4, 7.2, z_l1 - z_plinth), z_plinth, col, white)
    add_box("BlockB_SanhB_CoreBaseboard", (71.0, 85.8), (10.52, 7.32, 0.45), z_plinth, col, base_dark)
    elev_stripes, elev_doors, elev_frames = [], [], []
    for ex in (67.8, 71.0, 74.2):
        elev_doors.append(((ex, 82.16, z_plinth + 1.15), (1.36, 0.08, 2.30), (0, 0, 0)))
        elev_frames.append(((ex, 82.14, z_plinth + 1.15), (0.04, 0.10, 2.30), (0, 0, 0)))
        elev_stripes.append(((ex - 0.92, 82.14, z_plinth + 1.85), (0.36, 0.10, 3.65), (0, 0, 0)))
        elev_stripes.append(((ex + 0.92, 82.14, z_plinth + 1.85), (0.36, 0.10, 3.65), (0, 0, 0)))
        elev_stripes.append(((ex, 82.14, z_plinth + 2.55), (2.20, 0.10, 0.48), (0, 0, 0)))
    add_batched_boxes("BlockB_Elevators_Doors", elev_doors, col, grey)
    add_batched_boxes("BlockB_Elevators_DoorSeams", elev_frames, col, iron)
    add_batched_boxes("BlockB_Elevators_BurgundyStripes", elev_stripes, col, maroon)

    assets.place("pepsi_vending_machine", "BlockB_PepsiVending_01", (76.75, 83.2, z_plinth), 0.0, col)
    assets.place("water_dispenser", "BlockB_WaterDispenser_Core", (65.2, 83.2, z_plinth), 0.0, col)
    assets.place("water_dispenser", "BlockB_WaterDispenser_East", (121.8, 86.2, z_plinth), -90.0, col)
    assets.place("aed_cabinet", "BlockB_AED_CorePillar", (75.55, 82.02, z_plinth + 1.28), 0.0, col)
    assets.place("trash_bin_dual", "BlockB_TrashBin_Core", (79.2, 83.6, z_plinth), 0.0, col)
    assets.place("trash_bin_dual", "BlockB_TrashBin_West", (38.8, 70.6, z_plinth), 0.0, col)
    assets.place("trash_bin_dual", "BlockB_TrashBin_East", (91.2, 70.6, z_plinth), 0.0, col)

    table_coords = []
    for col_x in (41.0, 48.5, 56.0, 62.5, 82.5, 89.5):
        for row_y in (74.2, 80.8, 87.6):
            table_coords.append((col_x, row_y))
    for idx, (tx, ty) in enumerate(table_coords[:18]):
        assets.place("sanh_b_study_table", f"BlockB_StudyTable_{idx:02d}", (tx, ty, z_plinth), 0.0, col)

    add_extruded_polygon("BlockB_Upper6F_Body", poly, z_l1, z_roof, col, white, roof_w)

    balc_slabs, louver_strips, vert_brown_louvers = [], [], []
    sw_louver_bays = [(34.8, 43.45), (44.55, 57.45), (58.55, 71.45), (72.55, 85.45), (86.55, 91.4)]
    slat_pitch = 0.42
    for idx, fz in enumerate(upper_zs):
        rail_spacing = 0.42 if idx < 2 else 1.2
        balc_slabs.append(((63.0, 69.65, fz + 0.10), (58.0, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SW_F{idx+2}", (34.2, 69.18), (91.8, 69.18), fz + 0.21, 1.02, rail_spacing, col, pil)
        balc_slabs.append(((100.2, 75.40, fz + 0.10), (16.0, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SE1_F{idx+2}", (92.4, 74.92), (108.0, 74.92), fz + 0.21, 1.02, rail_spacing, col, pil)
        balc_slabs.append(((124.2, 75.90, fz + 0.10), (10.4, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SE2_F{idx+2}", (119.1, 75.42), (129.3, 75.42), fz + 0.21, 1.02, 1.2, col, pil)
        balc_slabs.append(((81.55, 99.45, fz + 0.10), (95.4, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_N_F{idx+2}", (34.0, 99.92), (129.1, 99.92), fz + 0.21, 1.02, 1.4, col, pil)
        louver_strips.append(((63.0, 69.14, fz + 0.02), (58.0, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((81.55, 99.96, fz + 0.02), (95.4, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((100.2, 74.88, fz + 0.02), (16.0, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((124.2, 75.38, fz + 0.02), (10.4, 0.10, 0.26), (0, 0, 0)))
        if idx >= 2:
            z_bot = fz + 0.22
            z_top_l = fz + floor_h - 0.02
            slat_h = z_top_l - z_bot - 0.12
            z_mid_l = (z_bot + z_top_l) * 0.5
            for bx0, bx1 in sw_louver_bays:
                bspan = bx1 - bx0
                bmid = (bx0 + bx1) * 0.5
                vert_brown_louvers.append(((bmid, 69.55, z_bot + 0.03), (bspan, 0.18, 0.06), (0, 0, 0)))
                vert_brown_louvers.append(((bmid, 69.55, z_top_l - 0.03), (bspan, 0.18, 0.06), (0, 0, 0)))
                n_slats = max(3, int(round(bspan / slat_pitch)))
                for s in range(n_slats):
                    sx = bx0 + bspan * ((s + 0.5) / n_slats)
                    vert_brown_louvers.append(((sx, 69.55, z_mid_l), (0.075, 0.24, slat_h), (0, 0, 0)))
            se_x0, se_x1 = 92.8, 107.8
            se_span = se_x1 - se_x0
            se_mid = (se_x0 + se_x1) * 0.5
            vert_brown_louvers.append(((se_mid, 75.35, z_bot + 0.03), (se_span, 0.18, 0.06), (0, 0, 0)))
            vert_brown_louvers.append(((se_mid, 75.35, z_top_l - 0.03), (se_span, 0.18, 0.06), (0, 0, 0)))
            n_se = max(6, int(round(se_span / slat_pitch)))
            for s in range(n_se):
                sx = se_x0 + se_span * ((s + 0.5) / n_se)
                vert_brown_louvers.append(((sx, 75.35, z_mid_l), (0.075, 0.24, slat_h), (0, 0, 0)))
    for lx in (33.55, 129.65):
        for k in range(18):
            louver_strips.append(((lx, 84.5, z_l1 + 0.6 + k * 1.18), (0.28, 5.2, 0.14), (0, 0, 0)))
    pilasters = []
    for px in (44.0, 58.0, 72.0, 86.0):
        pilasters.append(((px, 69.55, (z_l1 + z_roof) * 0.5), (0.95, 1.25, z_roof - z_l1 + 0.6), (0, 0, 0)))
    add_batched_boxes("BlockB_South4WhitePilasters", pilasters, col, pil)
    add_batched_boxes("BlockB_BalconySlabs", balc_slabs, col, white)
    add_batched_boxes("BlockB_HorizGreyLouvers", louver_strips, col, louver)
    add_batched_boxes("BlockB_UpperVertBrownLouvers", vert_brown_louvers, col, wood_louver)

    add_window_facade_strip("BlockB_Win_SouthW", (34.8, 70.18), (91.4, 70.32), upper_zs, 1.75, 1.9, 3.6, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_SouthE1", (92.8, 75.90), (107.8, 75.94), upper_zs, 1.75, 1.8, 3.5, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_SouthE2", (119.4, 76.40), (128.8, 76.43), upper_zs, 1.75, 1.8, 3.2, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_North", (128.8, 99.02), (34.4, 98.76), upper_zs, 1.75, 1.9, 3.8, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_West", (33.68, 98.0), (33.86, 71.0), upper_zs, 1.65, 1.6, 4.2, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_East", (129.52, 77.0), (129.38, 98.2), upper_zs, 1.65, 1.6, 4.2, 0.95, 0.08, col, grey, glass)

    parapet_boxes = []
    n_p = len(ccw)
    for i in range(n_p):
        x0, y0 = ccw[i]
        x1, y1 = ccw[(i + 1) % n_p]
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 0.2:
            continue
        yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
        parapet_boxes.append((((x0 + x1) * 0.5, (y0 + y1) * 0.5, z_roof + 0.40), (ln, 0.32, 0.80), (0, 0, yaw)))
    add_batched_boxes("BlockB_RoofParapet", parapet_boxes, col, white)
    add_box("BlockB_RoofPenthouse", (71.0, 85.8), (11.5, 8.2, z_top - z_roof), z_roof, col, white, roof_w)
    shed_poly = [[60.0, 77.5], [126.0, 77.5], [126.0, 96.5], [60.0, 96.5]]
    add_pitched_roof_from_polygon("BlockB_RoofPitchedMetalShed", shed_poly, z_roof + 0.15, z_top, col, P("mat_canopy_ribbed_white", "mat_roof_white_slab"), hip_inset_ratio=0.05)

    add_uv_quad("BlockB_Sign_LetterB_South", (58.0, 68.86, 22.8), 1.65, 1.65, 0.0, col, sign_b)
    add_uv_quad("BlockB_Sign_LetterB_West", (33.48, 84.5, 22.8), 1.65, 1.65, -90.0, col, sign_b)

    assets.place("rooftop_water_tank", "BlockB_RoofWaterTank_01", (43.0, 86.0, z_roof), 0.0, col)
    assets.place("rooftop_water_tank", "BlockB_RoofWaterTank_02", (46.8, 86.0, z_roof), 0.0, col)
    for fi, fz in enumerate(upper_zs[:5]):
        for ai, ax in enumerate((46.0, 62.0, 78.0, 94.0, 110.0)):
            assets.place("ac_outdoor_unit", f"BlockB_AC_N_F{fi+2}_{ai}", (ax, 99.18, fz + 2.35), 180.0, col)


def build_block_c(buildings, P, col, assets: AssetLibrary) -> None:
    bc = buildings["bldg_block_c"]
    poly = bc["polygonXY_m"]
    ccw = ensure_ccw_polygon_2d(poly)
    terra_c = P("mat_wall_terracotta_canteen", "mat_wall_terracotta")
    terra_roof = P("mat_roof_terracotta_tile")
    cream = P("mat_wall_cream_white")
    cream_warm = P("mat_wall_block_a_cream", "mat_wall_cream_white")
    ochre_col = P("mat_wall_colonial_ochre", "mat_wall_terracotta_canteen")
    roof_w = P("mat_roof_white_slab", "mat_roof_concrete_grey")
    pil = P("mat_pillar_white")
    glass_c = P("mat_glass_block_c_blue")
    glass_dark = P("mat_glass_dark_curtain")
    iron = P("mat_metal_iron_black")
    blue = P("mat_metal_shed_blue")
    patio = P("mat_ground_canteen_patio")
    grey = P("mat_wall_light_grey")
    sign_canteen = P("mat_sign_canteen", "mat_wall_colonial_ochre")
    sign_c = P("mat_sign_letter_c", "mat_metal_shed_blue")

    z_l1 = 4.20
    z_tower_top = 37.20
    z_crown_mid = 38.40
    z_crown_top = 39.50
    n_upper = 10
    fh = (z_tower_top - z_l1) / n_upper

    add_extruded_polygon("BlockC_Canteen_Floor", poly, 0.0, 0.16, col, patio)
    add_extruded_polygon("BlockC_L1_TransferSlab", poly, z_l1 - 0.35, z_l1, col, cream_warm)

    for idx, (vx, vy) in enumerate(ccw):
        add_cylinder(f"BlockC_ColonnadePillar_{idx}", (vx, vy), 0.36, 0.16, z_l1 - 0.35, 12, col, terra_c)
        add_cylinder(f"BlockC_ColonnadeBase_{idx}", (vx, vy), 0.44, 0.16, 0.56, 12, col, cream)
    for px in (117.0, 129.0, 136.0, 143.0, 149.5):
        add_cylinder(f"BlockC_SouthColonnade_{px:.0f}", (px, 44.35), 0.36, 0.16, z_l1 - 0.35, 12, col, terra_c)

    for k, (ix, iy) in enumerate(((124.0, 52.0), (135.0, 52.0), (146.0, 52.0), (146.0, 60.0))):
        add_cylinder(f"BlockC_CanteenInnerCol_{k}", (ix, iy), 0.38, 0.16, z_l1 - 0.35, 14, col, cream)
        add_cylinder(f"BlockC_CanteenInnerBase_{k}", (ix, iy), 0.46, 0.16, 0.52, 14, col, terra_c)

    arch_wall = []
    for k in range(6):
        ax = 120.5 + k * 5.0
        arch_wall.append(((ax - 2.1, 66.3, 2.0), (0.85, 0.45, 3.7), (0, 0, 0)))
        arch_wall.append(((ax + 2.1, 66.3, 2.0), (0.85, 0.45, 3.7), (0, 0, 0)))
        arch_wall.append(((ax, 66.3, 3.55), (4.2, 0.45, 0.65), (0, 0, 0)))
        arch_wall.append(((ax - 1.35, 66.3, 3.05), (0.8, 0.45, 0.55), (0, 0, 0)))
        arch_wall.append(((ax + 1.35, 66.3, 3.05), (0.8, 0.45, 0.55), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_RearCreamArches", arch_wall, col, cream)

    add_box("BlockC_Canteen_FoodCounter", (131.0, 61.5), (17.0, 1.4, 1.05), 0.16, col, terra_c, cream)
    add_box("BlockC_Canteen_CounterBack", (131.0, 64.2), (17.5, 0.4, 3.65), 0.16, col, cream)
    add_box("BlockC_Canteen_SneezeGuard", (131.0, 60.9), (16.5, 0.06, 0.65), 1.21, col, P("mat_glass_canopy", "mat_glass_block_c_blue"))
    add_box("BlockC_Canteen_MenuBoard", (131.0, 63.95), (14.0, 0.12, 0.75), 2.75, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_box("BlockC_Canteen_HeaderSign", (136.0, 43.90), (9.5, 0.16, 0.78), 3.35, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_uv_quad("BlockC_Sign_Canteen_South", (136.0, 43.78, 3.74), 6.2, 0.96, 0.0, col, sign_canteen)
    add_box("BlockC_Canteen_EastBacking", (159.72, 53.5), (0.14, 5.1, 0.92), 3.28, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_uv_quad("BlockC_Sign_Canteen_East", (159.85, 53.5, 3.74), 4.8, 0.88, 90.0, col, sign_canteen)

    add_curved_prism("BlockC_Lobby_CurvedCanopy", (105.0, 45.0), 6.2, 4.2, 3.65, 3.95, 180, 290, 14, col, pil, roof_w)
    for k, (cx_, cy_) in enumerate(((100.8, 43.2), (103.5, 41.4), (107.2, 41.5))):
        add_cylinder(f"BlockC_Lobby_OchreColBase_{k}", (cx_, cy_), 0.58, 0.0, 0.44, 18, col, cream_warm)
        add_cylinder(f"BlockC_Lobby_OchreColRingBot_{k}", (cx_, cy_), 0.53, 0.44, 0.54, 18, col, cream_warm, 0.49)
        add_cylinder(f"BlockC_Lobby_OchreCol_{k}", (cx_, cy_), 0.48, 0.54, 3.30, 18, col, ochre_col)
        add_cylinder(f"BlockC_Lobby_OchreColRingTop_{k}", (cx_, cy_), 0.49, 3.30, 3.42, 18, col, cream_warm, 0.54)
        add_cylinder(f"BlockC_Lobby_OchreColCap_{k}", (cx_, cy_), 0.56, 3.42, 3.65, 18, col, cream_warm, 0.62)
    for st in range(5):
        add_curved_prism(f"BlockC_Lobby_GraniteStep_{st}", (105.0, 45.0), 5.6 - st * 0.38, 3.8 - st * 0.28, st * 0.14, (st + 1) * 0.14, 180, 290, 14, col, grey)
    add_uv_quad("BlockC_Sign_LetterC_SW", (102.7, 44.36, 5.4), 1.6, 1.6, 0.0, col, sign_c)
    for side in (-1, 1):
        ax = 102.7 + side * 2.15
        add_box(f"BlockC_Lobby_ArchWinGlass_{side:+d}", (ax, 44.42), (0.95, 0.08, 0.72), 4.95, col, glass_dark)
        add_cylinder(f"BlockC_Lobby_ArchWinTop_{side:+d}", (ax, 44.42), 0.475, 5.31, 5.35, 12, col, glass_dark)
        add_box(f"BlockC_Lobby_ArchWinTrim_{side:+d}", (ax, 44.38), (1.08, 0.10, 0.09), 4.92, col, iron)

    add_box("BlockC_Minimart_Core", (111.5, 50.5), (12.0, 9.0, 3.65), 0.16, col, cream)
    mg, mf = [], []
    for k in range(4):
        mx = 107.0 + k * 2.9
        mg.append(((mx, 45.92, 1.65), (2.5, 0.06, 2.5), (0, 0, 0)))
        mf.append(((mx, 45.88, 2.95), (2.7, 0.10, 0.10), (0, 0, 0)))
        mf.append(((mx - 1.3, 45.88, 1.65), (0.08, 0.10, 2.65), (0, 0, 0)))
    add_batched_boxes("BlockC_Minimart_GlassStorefront", mg, col, glass_dark)
    add_batched_boxes("BlockC_Minimart_Frames", mf, col, iron)
    add_box("BlockC_Minimart_Sign", (111.5, 45.82), (10.5, 0.14, 0.65), 3.10, col, blue)

    assets.place("locker_bank_12", "BlockC_LockerBank_01", (105.4, 57.2, 0.16), 90.0, col)
    assets.place("locker_bank_12", "BlockC_LockerBank_02", (105.4, 58.6, 0.16), 90.0, col)
    assets.place("water_dispenser", "BlockC_Canteen_WaterDispenser", (121.8, 62.6, 0.16), 0.0, col)
    assets.place("trash_bin_dual", "BlockC_Canteen_TrashIn", (118.2, 46.2, 0.16), 0.0, col)
    assets.place("trash_bin_dual", "BlockC_Canteen_TrashPatio", (134.2, 41.2, 0.0), 0.0, col)
    assets.place("campus_cat", "BlockC_Canteen_CampusCat", (127.8, 43.2, 0.16), -25.0, col)
    for pi, (px, py) in enumerate(((100.2, 42.4), (108.4, 41.2), (123.5, 43.1), (149.8, 43.1))):
        assets.place("potted_bougainvillea", f"BlockC_Bougainvillea_{pi:02d}", (px, py, 0.0), pi * 37.0, col)

    for ix in range(4):
        for iy in range(2):
            tx = 122.0 + ix * 6.8
            ty = 48.5 + iy * 6.4
            assets.place("canteen_table_set", f"BlockC_InteriorTable_{ix}_{iy}", (tx, ty, 0.16), 0.0, col)

    add_extruded_polygon("BlockC_Upper10F_GlassTower", poly, z_l1, z_tower_top, col, glass_c, terra_roof)

    v_mulls, h_spandrels_cream, h_spandrels_terra, h_mulls, tower_pilasters = [], [], [], [], []
    crown_terra_trim = []
    n_p = len(ccw)
    z_tower_mid = (z_l1 + z_tower_top) * 0.5
    tower_h = z_tower_top - z_l1
    for i in range(n_p):
        x_prev, y_prev = ccw[(i - 1) % n_p]
        x0, y0 = ccw[i]
        x1, y1 = ccw[(i + 1) % n_p]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 0.2:
            continue
        yaw = math.degrees(math.atan2(dy, dx))
        outward_nx, outward_ny = dy / ln, -dx / ln

        pdx, pdy = x0 - x_prev, y0 - y_prev
        pln = math.hypot(pdx, pdy) or 1.0
        cos_turn = (pdx * dx + pdy * dy) / (pln * ln)
        is_major_corner = (cos_turn < 0.88) or (ln >= 6.0 and pln >= 6.0)
        if is_major_corner or (i % 2 == 0):
            pnx, pny = pdy / pln, -pdx / pln
            avg_nx = outward_nx + pnx
            avg_ny = outward_ny + pny
            an_len = math.hypot(avg_nx, avg_ny) or 1.0
            avg_nx, avg_ny = avg_nx / an_len, avg_ny / an_len
            pil_yaw = math.degrees(math.atan2(-avg_nx, avg_ny))
            pw = 0.58 if is_major_corner else 0.30
            pd = 0.28 if is_major_corner else 0.26
            tower_pilasters.append(((x0 + avg_nx * 0.10, y0 + avg_ny * 0.10, z_tower_mid), (pw, pd, tower_h), (0, 0, pil_yaw)))

        if ln >= 8.0:
            n_bays = max(2, int(round(ln / 7.5)))
            for b in range(1, n_bays):
                tb = b / n_bays
                bx = x0 + dx * tb + outward_nx * 0.10
                by = y0 + dy * tb + outward_ny * 0.10
                tower_pilasters.append(((bx, by, z_tower_mid), (0.50, 0.28, tower_h), (0, 0, yaw)))

        n_seg = max(1, int(round(ln / 2.2)))
        for s in range(n_seg):
            t = s / n_seg
            mx = x0 + dx * t + outward_nx * 0.07
            my = y0 + dy * t + outward_ny * 0.07
            v_mulls.append(((mx, my, z_tower_mid), (0.14, 0.16, tower_h), (0, 0, yaw)))

        cx_e = (x0 + x1) * 0.5 + outward_nx * 0.09
        cy_e = (y0 + y1) * 0.5 + outward_ny * 0.09
        tx_e = (x0 + x1) * 0.5 + outward_nx * 0.10
        ty_e = (y0 + y1) * 0.5 + outward_ny * 0.10
        for fl in range(n_upper + 1):
            fz = z_l1 + fl * fh
            if fl < n_upper:
                h_spandrels_cream.append(((cx_e, cy_e, fz + 0.08), (ln + 0.14, 0.26, 0.54), (0, 0, yaw)))
                h_spandrels_terra.append(((tx_e, ty_e, fz - 0.235), (ln + 0.16, 0.28, 0.09), (0, 0, yaw)))
                h_mulls.append(((cx_e, cy_e, fz + fh * 0.5), (ln + 0.06, 0.12, 0.09), (0, 0, yaw)))
            else:
                h_spandrels_cream.append(((cx_e, cy_e, fz - 0.08), (ln + 0.16, 0.30, 0.48), (0, 0, yaw)))
                h_spandrels_terra.append(((tx_e, ty_e, fz - 0.365), (ln + 0.18, 0.30, 0.09), (0, 0, yaw)))
        crown_terra_trim.append(((tx_e, ty_e, z_crown_mid - 0.16), (ln + 0.18, 0.26, 0.32), (0, 0, yaw)))
    add_batched_boxes("BlockC_Rotunda_VerticalMullions", v_mulls, col, iron)
    add_batched_boxes("BlockC_Rotunda_HorizTransoms", h_mulls, col, iron)
    add_batched_boxes("BlockC_Tower_CreamSpandrels", h_spandrels_cream, col, cream_warm)
    add_batched_boxes("BlockC_Tower_TerracottaSpandrelTrim", h_spandrels_terra, col, terra_c)
    add_batched_boxes("BlockC_Tower_CreamPilasters", tower_pilasters, col, cream_warm)

    c_louvers = []
    for fl in range(n_upper):
        fz = z_l1 + fl * fh
        add_balustrade_strip(f"BlockC_SouthBalc_F{fl+2}", (124.0, 43.95), (151.0, 43.45), fz + 0.18, 1.02, 0.55, col, pil)
        c_louvers.append(((137.5, 43.65, fz + fh - 0.45), (26.5, 0.28, 0.16), (0, 0, 0)))
        c_louvers.append(((137.5, 43.65, fz + fh - 0.72), (26.5, 0.28, 0.14), (0, 0, 0)))
    add_batched_boxes("BlockC_UpperBronzeSunLouvers", c_louvers, col, P("mat_bark_trunk", "mat_wall_louver_charcoal"))

    add_extruded_polygon("BlockC_RoofCrown_Lower", poly, z_tower_top, z_crown_mid, col, cream_warm, roof_w)
    add_batched_boxes("BlockC_RoofCrown_TerraTrim", crown_terra_trim, col, terra_c)
    crown_top_poly = inset_polygon(ccw, 2.2)
    add_extruded_polygon("BlockC_RoofCrown_Upper", crown_top_poly, z_crown_mid, z_crown_top, col, cream_warm, terra_roof)
    upper_crown_band = []
    n_ct = len(crown_top_poly)
    for i in range(n_ct):
        x0, y0 = crown_top_poly[i]
        x1, y1 = crown_top_poly[(i + 1) % n_ct]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 0.2:
            continue
        yaw = math.degrees(math.atan2(dy, dx))
        onx, ony = dy / ln, -dx / ln
        upper_crown_band.append((((x0 + x1) * 0.5 + onx * 0.08, (y0 + y1) * 0.5 + ony * 0.08, z_crown_top - 0.18), (ln + 0.14, 0.22, 0.36), (0, 0, yaw)))
    add_batched_boxes("BlockC_RoofCrown_UpperTerraBand", upper_crown_band, col, terra_c)

    assets.place("rooftop_water_tank", "BlockC_RoofWaterTank_01", (118.0, 56.0, z_tower_top), 0.0, col, (0.72, 0.72, 0.68))
    assets.place("rooftop_water_tank", "BlockC_RoofWaterTank_02", (121.0, 56.0, z_tower_top), 0.0, col, (0.72, 0.72, 0.68))
    for fl in (1, 3, 5):
        fz = z_l1 + fl * fh
        for ai, ax in enumerate((114.0, 126.0, 138.0)):
            assets.place("ac_outdoor_unit", f"BlockC_AC_N_F{fl+2}_{ai}", (ax, 67.48, fz + 1.8), 180.0, col)

    assets.place("kebab_cart", "CanteenPatio_KebabCart_01", (131.5, 40.5, 0.0), 0.0, col)

    umbrella_spots = [
        (137.0, 38.5),
        (142.0, 38.5),
        (147.0, 38.5),
        (152.0, 38.5),
        (138.5, 33.0),
        (144.0, 33.0),
        (149.5, 33.0),
    ]
    for idx, (ux, uy) in enumerate(umbrella_spots):
        assets.place("market_umbrella_red", f"CanteenPatio_RedUmbrella_{idx:02d}", (ux, uy, 0.0), idx * 17.0, col)
        assets.place("canteen_table_set", f"CanteenPatio_TableSet_{idx:02d}", (ux, uy, 0.0), 0.0, col)


def build_links_and_card_booth(spec, buildings, P, col) -> None:
    grey = P("mat_wall_light_grey")
    white = P("mat_wall_block_b_white")
    pil = P("mat_pillar_white")
    roof_g = P("mat_roof_concrete_grey")
    roof_w = P("mat_roof_white_slab")
    canopy_w = P("mat_canopy_ribbed_white")
    glass_c = P("mat_glass_block_c_blue")
    glass_d = P("mat_glass_dark_curtain")
    iron = P("mat_metal_iron_black")
    blue = P("mat_metal_shed_blue")
    yellow = P("mat_line_yellow", "mat_wall_colonial_ochre")
    leaf = P("mat_foliage_canopy")

    ac = buildings["bldg_link_a_c"]["bboxBlenderM"]
    x0, x1 = ac["xMin"], ac["xMax"]
    y0, y1 = ac["yMin"], ac["yMax"]
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    w, d = x1 - x0, y1 - y0
    for ix, px in enumerate((x0 + 1.1, cx, x1 - 1.1)):
        for iy, py in enumerate((y0 + 2.2, y1 - 2.2)):
            add_cylinder(f"LinkAC_SupportCol_{ix}_{iy}", (px, py), 0.32, 0.0, 4.0, 12, col, pil)
    add_box("LinkAC_DeckSlab", (cx, cy), (w, d, 0.35), 4.0, col, grey)
    add_box("LinkAC_RoofSlab", (cx, cy), (w + 0.4, d, 0.35), 7.45, col, grey, roof_g)
    for tag, sx in (("W", x0 + 0.14), ("E", x1 - 0.14)):
        add_box(f"LinkAC_LowWall_{tag}", (sx, cy), (0.24, d, 0.85), 4.35, col, grey)
        add_box(f"LinkAC_GlassBand_{tag}", (sx, cy), (0.08, d - 0.8, 1.95), 5.20, col, glass_c)
        add_box(f"LinkAC_TopBeam_{tag}", (sx, cy), (0.24, d, 0.30), 7.15, col, grey)
        add_balustrade_strip(f"LinkAC_Guardrail_{tag}", (sx + (-0.18 if tag == "W" else 0.18), y0 + 0.4), (sx + (-0.18 if tag == "W" else 0.18), y1 - 0.4), 4.35, 1.05, 1.4, col, iron)
        mulls = []
        for k in range(6):
            my = y0 + 0.6 + k * (d - 1.2) / 5.0
            mulls.append(((sx, my, 6.18), (0.14, 0.09, 1.98), (0, 0, 0)))
        add_batched_boxes(f"LinkAC_Mullions_{tag}", mulls, col, iron)

    sb_cx, sb_cy = 119.0, 71.7
    sb_w, sb_d = 10.4, 9.5
    add_box("SkybridgeBC_FloorL3", (sb_cx, sb_cy), (sb_w, sb_d, 0.38), 11.6, col, white)
    add_box("SkybridgeBC_FloorL4", (sb_cx, sb_cy), (sb_w, sb_d, 0.34), 15.0, col, white)
    add_box("SkybridgeBC_RoofSlab", (sb_cx, sb_cy), (sb_w + 0.3, sb_d, 0.40), 18.2, col, white, roof_w)
    for tag, sx in (("W", sb_cx - sb_w * 0.5 + 0.14), ("E", sb_cx + sb_w * 0.5 - 0.14)):
        add_box(f"SkybridgeBC_SpandrelL3_{tag}", (sx, sb_cy), (0.26, sb_d, 0.90), 11.98, col, white)
        add_box(f"SkybridgeBC_GlassL3_{tag}", (sx, sb_cy), (0.08, sb_d - 0.6, 2.12), 12.88, col, glass_c)
        add_box(f"SkybridgeBC_SpandrelL4_{tag}", (sx, sb_cy), (0.26, sb_d, 0.90), 15.34, col, white)
        add_box(f"SkybridgeBC_GlassL4_{tag}", (sx, sb_cy), (0.08, sb_d - 0.6, 1.96), 16.24, col, glass_c)
        mulls = []
        for k in range(5):
            my = sb_cy - sb_d * 0.44 + k * (sb_d * 0.88) / 4.0
            mulls.append(((sx, my, 15.1), (0.14, 0.10, 6.4), (0, 0, 0)))
        add_batched_boxes(f"SkybridgeBC_Mullions_{tag}", mulls, col, iron)

    can_cols = [[131.0, 68.8], [136.5, 68.8], [142.0, 68.8], [131.0, 74.2], [136.5, 74.2], [142.0, 74.2]]
    for idx, (px, py) in enumerate(can_cols):
        add_cylinder(f"CanopyBC_Col_{idx}", (px, py), 0.14, 0.0, 3.55, 10, col, pil)
    beams = [
        ((136.5, 68.8, 3.50), (11.6, 0.14, 0.18), (0, 0, 0)),
        ((136.5, 74.2, 3.50), (11.6, 0.14, 0.18), (0, 0, 0)),
    ]
    for px in (131.0, 136.5, 142.0):
        beams.append(((px, 71.5, 3.52), (0.14, 5.8, 0.18), (0, 0, 0)))
    add_batched_boxes("CanopyBC_SteelFrame", beams, col, pil)
    ribs = []
    for k in range(24):
        rx = 130.75 + k * 0.50
        ribs.append(((rx, 71.5, 3.68), (0.36, 6.2, 0.14), (0, 0, 0)))
    add_batched_boxes("CanopyBC_RibbedRoof", ribs, col, canopy_w)

    bx, by = 13.0, 48.0
    add_box("CardBooth_Body", (bx, by), (5.5, 3.6, 3.2), 0.0, col, blue)
    add_box("CardBooth_TrimBase", (bx, by), (5.6, 3.7, 0.35), 0.0, col, iron)
    add_box("CardBooth_WindowW", (bx - 2.76, by), (0.08, 2.2, 1.35), 1.15, col, glass_d)
    add_box("CardBooth_WindowS", (bx, by - 1.82), (3.4, 0.08, 1.35), 1.15, col, glass_d)
    add_box("CardBooth_RoofSlab", (bx, by), (6.0, 4.1, 0.16), 3.2, col, grey)
    pergola_posts = [(6.5, 46.0), (6.5, 50.0), (10.0, 46.0), (10.0, 50.0), (16.0, 46.0), (16.0, 50.0)]
    p_beams = []
    for px, py in pergola_posts:
        p_beams.append(((px, py, 1.75), (0.12, 0.12, 3.50), (0, 0, 0)))
    for py in (46.0, 50.0):
        p_beams.append(((11.25, py, 3.55), (10.2, 0.12, 0.14), (0, 0, 0)))
    for k in range(11):
        p_beams.append(((6.4 + k * 0.96, 48.0, 3.62), (0.08, 4.4, 0.10), (0, 0, 0)))
    add_batched_boxes("CardBooth_VinePergolaFrame", p_beams, col, iron)

    rng = random.Random(42)
    vines = []
    for _ in range(55):
        vx = rng.uniform(6.4, 16.0)
        vy = rng.uniform(45.8, 50.2)
        sz = rng.uniform(0.35, 0.85)
        vines.append(((vx, vy, 3.75 + rng.uniform(-0.1, 0.25)), (sz, sz, sz * 0.55), (0, 0, rng.uniform(0, 90))))
    add_batched_boxes("CardBooth_VineCanopy", vines, col, leaf)

    bar_y, bar_k = [], []
    for lane_x in (7.8, 9.6):
        add_box(f"CardBooth_ReaderKiosk_{lane_x:.1f}", (lane_x, by - 0.5), (0.36, 0.36, 1.25), 0.0, col, blue)
        for s in range(6):
            target = bar_y if s % 2 == 0 else bar_k
            target.append(((lane_x - 0.15 - s * 0.28, by, 1.02), (0.28, 0.07, 0.09), (0, 0, 0)))
    for lx in (6.6, 8.7, 10.2):
        for s in range(8):
            target = bar_y if s % 2 == 0 else bar_k
            target.append(((lx, 45.6 + s * 0.65, 0.10), (0.16, 0.64, 0.20), (0, 0, 0)))
    add_batched_boxes("CardBooth_BarrierYellow", bar_y, col, yellow)
    add_batched_boxes("CardBooth_BarrierBlack", bar_k, col, iron)


def build(spec, buildings, cols, mats, assets=None) -> None:
    if assets is None:
        assets = AssetLibrary(mats)
    col = cols[COL]
    P = Palette(mats)
    build_block_b(buildings, P, col, assets)
    build_block_c(buildings, P, col, assets)
    build_links_and_card_booth(spec, buildings, P, col)
