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
    add_window_facade_strip,
    ensure_ccw_polygon_2d,
)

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


def build_block_b(buildings, P, col) -> None:
    bb = buildings["bldg_block_b"]
    poly = bb["polygonXY_m"]
    ccw = ensure_ccw_polygon_2d(poly)
    white = P("mat_wall_block_b_white")
    pil = P("mat_pillar_white")
    roof_w = P("mat_roof_white_slab")
    marble = P("mat_ground_sanh_b_marble")
    base_dark = P("mat_bark_trunk", "mat_wall_louver_charcoal")
    louver = P("mat_wall_louver_charcoal")
    grey = P("mat_wall_light_grey")
    glass = P("mat_glass_dark_curtain")
    iron = P("mat_metal_iron_black")
    maroon = P("mat_table_maroon", "mat_stairs_red_runner")
    red = P("mat_sign_red_header")
    blue = P("mat_metal_shed_blue")

    z_plinth = 0.45
    z_l1 = 4.20
    z_roof = 26.00
    z_top = 26.80
    floor_h = (z_roof - z_l1) / 6.0
    upper_zs = [z_l1 + i * floor_h for i in range(6)]

    # Ground plinth under Block B + raised +0.45m South marble apron (58m x 2.8m)
    add_extruded_polygon("BlockB_SanhB_MarbleFloor", poly, 0.0, z_plinth, col, grey, marble)
    add_box("BlockB_South_MarblePlinth", (63.0, 68.8), (58.0, 2.8, z_plinth), 0.0, col, grey, marble)
    add_box("BlockB_South_PlinthEdgeTrim", (63.0, 67.42), (58.0, 0.14, 0.12), z_plinth - 0.12, col, base_dark)

    # Two walkable sloped ramps at X=58.0 and X=81.6
    for tag, rx in (("W", 58.0), ("E", 81.6)):
        add_sloped_ramp(f"BlockB_SouthRamp_{tag}", rx, 3.2, 65.0, 67.42, 0.0, z_plinth, 0.45, col, marble)
        for side in (-1.55, 1.55):
            add_sloped_ramp(f"BlockB_RampRail_{tag}_{side:+.1f}", rx + side, 0.06, 65.1, 67.4, 0.90, z_plinth + 0.90, 0.06, col, iron)
            add_box(f"BlockB_RampPostBot_{tag}_{side:+.1f}", (rx + side, 65.15), (0.06, 0.06, 0.92), 0.0, col, iron)
            add_box(f"BlockB_RampPostTop_{tag}_{side:+.1f}", (rx + side, 67.38), (0.06, 0.06, 0.92), z_plinth, col, iron)

    # Open Sanh B pilotis: white square concrete columns with 0.45m dark brown baseboards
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
    # Extra columns inside the B-C South connector spur (X=108.4..118.9, Y=67.1..76.0)
    for cx in (109.6, 113.7, 117.8):
        for cy in (68.3, 72.5):
            col_bases.append(((cx, cy, z_plinth + 0.225), (0.72, 0.72, 0.45), (0, 0, 0)))
            col_shafts.append(((cx, cy, (z_plinth + 0.45 + z_l1) * 0.5), (0.64, 0.64, z_l1 - z_plinth - 0.45), (0, 0, 0)))
    add_batched_boxes("BlockB_Pilotis_DarkBaseboards", col_bases, col, base_dark)
    add_batched_boxes("BlockB_Pilotis_WhiteColumns", col_shafts, col, pil)
    add_batched_boxes("BlockB_Pilotis_ColumnCaps", col_caps, col, pil)

    # End service cores (West & East stair/utility enclosures)
    add_box("BlockB_Ground_WestStairCore", (36.2, 94.5), (4.6, 7.6, z_l1 - z_plinth), z_plinth, col, white)
    add_box("BlockB_Ground_EastStairCore", (125.6, 94.5), (6.6, 7.6, z_l1 - z_plinth), z_plinth, col, white)

    # Central Elevator Core with 3 burgundy-striped elevators + glowing Pepsi vending machine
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

    # Glowing Pepsi vending machine beside elevator core
    vx, vy = 76.75, 83.2
    add_box("BlockB_PepsiVending_Cabinet", (vx, vy), (1.05, 0.85, 1.95), z_plinth, col, blue)
    add_box("BlockB_PepsiVending_GlowPanel", (vx, vy - 0.44), (0.86, 0.06, 1.35), z_plinth + 0.48, col, P("mat_lamp_globe", "mat_pillar_white"))
    add_box("BlockB_PepsiVending_RedLogo", (vx, vy - 0.47), (0.52, 0.04, 0.24), z_plinth + 1.55, col, red)
    add_box("BlockB_PepsiVending_PickupSlot", (vx, vy - 0.45), (0.72, 0.06, 0.28), z_plinth + 0.12, col, iron)

    # 18 student self-study tables with maroon bench tops in open Sanh B
    t_tops, t_legs = [], []
    table_coords = []
    for col_x in (41.0, 48.5, 56.0, 62.5, 82.5, 89.5):
        for row_y in (74.2, 80.8, 87.6):
            table_coords.append((col_x, row_y))
    for tx, ty in table_coords[:18]:
        t_tops.append(((tx, ty, z_plinth + 0.74), (2.20, 0.85, 0.06), (0, 0, 0)))
        t_tops.append(((tx, ty - 0.72, z_plinth + 0.44), (2.10, 0.36, 0.05), (0, 0, 0)))
        t_tops.append(((tx, ty + 0.72, z_plinth + 0.44), (2.10, 0.36, 0.05), (0, 0, 0)))
        for lx in (-0.95, 0.95):
            t_legs.append(((tx + lx, ty, z_plinth + 0.36), (0.06, 0.76, 0.72), (0, 0, 0)))
            t_legs.append(((tx + lx, ty - 0.72, z_plinth + 0.22), (0.06, 0.32, 0.44), (0, 0, 0)))
            t_legs.append(((tx + lx, ty + 0.72, z_plinth + 0.22), (0.06, 0.32, 0.44), (0, 0, 0)))
    add_batched_boxes("BlockB_StudyTables18_MaroonTops", t_tops, col, maroon)
    add_batched_boxes("BlockB_StudyTables18_SteelFrames", t_legs, col, iron)

    # Upper 6 floors: true OSM stepped polygon massing
    add_extruded_polygon("BlockB_Upper6F_Body", poly, z_l1, z_roof, col, white, roof_w)

    # Projecting balcony slabs + balustrades + horizontal grey louver strips on all 6 upper floors
    balc_slabs, louver_strips = [], []
    for idx, fz in enumerate(upper_zs):
        # South West wing balcony (X=34.0..92.0, Y=70.15)
        balc_slabs.append(((63.0, 69.65, fz + 0.10), (58.0, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SW_F{idx+2}", (34.2, 69.18), (91.8, 69.18), fz + 0.21, 1.02, 1.2, col, pil)
        # South East recessed bays
        balc_slabs.append(((100.2, 75.40, fz + 0.10), (16.0, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SE1_F{idx+2}", (92.4, 74.92), (108.0, 74.92), fz + 0.21, 1.02, 1.2, col, pil)
        balc_slabs.append(((124.2, 75.90, fz + 0.10), (10.4, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SE2_F{idx+2}", (119.1, 75.42), (129.3, 75.42), fz + 0.21, 1.02, 1.2, col, pil)
        # North continuous corridor balcony (X=33.8..129.3, Y=99.0)
        balc_slabs.append(((81.55, 99.45, fz + 0.10), (95.4, 1.05, 0.22), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_N_F{idx+2}", (34.0, 99.92), (129.1, 99.92), fz + 0.21, 1.02, 1.4, col, pil)
        # Horizontal grey louver strips along South & North spandrels
        louver_strips.append(((63.0, 69.14, fz + 0.02), (58.0, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((81.55, 99.96, fz + 0.02), (95.4, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((100.2, 74.88, fz + 0.02), (16.0, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((124.2, 75.38, fz + 0.02), (10.4, 0.10, 0.26), (0, 0, 0)))
    # Vertical louver screen fins on West/East stair bays + 4 tall white structural pilasters on South facade
    for lx in (33.55, 129.65):
        for k in range(18):
            louver_strips.append(((lx, 84.5, z_l1 + 0.6 + k * 1.18), (0.28, 5.2, 0.14), (0, 0, 0)))
    pilasters = []
    for px in (44.0, 58.0, 72.0, 86.0):
        pilasters.append(((px, 69.55, (z_l1 + z_roof) * 0.5), (0.95, 1.25, z_roof - z_l1 + 0.6), (0, 0, 0)))
    add_batched_boxes("BlockB_South4WhitePilasters", pilasters, col, pil)
    add_batched_boxes("BlockB_BalconySlabs", balc_slabs, col, white)
    add_batched_boxes("BlockB_HorizGreyLouvers", louver_strips, col, louver)

    # Recessed windows on South, North, West, East facades across all 6 upper floors
    add_window_facade_strip("BlockB_Win_SouthW", (34.8, 70.18), (91.4, 70.32), upper_zs, 1.75, 1.9, 3.6, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_SouthE1", (92.8, 75.90), (107.8, 75.94), upper_zs, 1.75, 1.8, 3.5, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_SouthE2", (119.4, 76.40), (128.8, 76.43), upper_zs, 1.75, 1.8, 3.2, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_North", (128.8, 99.02), (34.4, 98.76), upper_zs, 1.75, 1.9, 3.8, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_West", (33.68, 98.0), (33.86, 71.0), upper_zs, 1.65, 1.6, 4.2, 0.95, 0.08, col, grey, glass)
    add_window_facade_strip("BlockB_Win_East", (129.52, 77.0), (129.38, 98.2), upper_zs, 1.65, 1.6, 4.2, 0.95, 0.08, col, grey, glass)

    # Rooftop parapet & penthouse (capped strictly at 26.8m)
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
    # Large pitched light-grey/white corrugated metal roof shed covering central/east rooftop (verified by drone)
    shed_poly = [[60.0, 77.5], [126.0, 77.5], [126.0, 96.5], [60.0, 96.5]]
    add_pitched_roof_from_polygon("BlockB_RoofPitchedMetalShed", shed_poly, z_roof + 0.15, z_top, col, P("mat_canopy_ribbed_white", "mat_roof_white_slab"), hip_inset_ratio=0.05)


def build_block_c(buildings, P, col) -> None:
    bc = buildings["bldg_block_c"]
    poly = bc["polygonXY_m"]
    ccw = ensure_ccw_polygon_2d(poly)
    terra_c = P("mat_wall_terracotta_canteen", "mat_wall_terracotta")
    terra_roof = P("mat_roof_terracotta_tile")
    cream = P("mat_wall_cream_white")
    pil = P("mat_pillar_white")
    glass_c = P("mat_glass_block_c_blue")
    glass_dark = P("mat_glass_dark_curtain")
    iron = P("mat_metal_iron_black")
    blue = P("mat_metal_shed_blue")
    red = P("mat_sign_red_header")
    green = P("mat_foliage_canopy")
    patio = P("mat_ground_canteen_patio")
    grey = P("mat_wall_light_grey")
    maroon = P("mat_table_maroon", "mat_stairs_red_runner")

    z_l1 = 4.20
    z_tower_top = 37.20
    z_crown_mid = 38.40
    z_crown_top = 39.50
    n_upper = 10
    fh = (z_tower_top - z_l1) / n_upper

    # Ground floor floor slab & ceiling soffit
    add_extruded_polygon("BlockC_Canteen_Floor", poly, 0.0, 0.16, col, patio)
    add_extruded_polygon("BlockC_L1_TransferSlab", poly, z_l1 - 0.35, z_l1, col, terra_c)

    # Open terracotta colonnade perimeter along OSM vertices (especially East rotunda & South patio)
    for idx, (vx, vy) in enumerate(ccw):
        # Skip interior North-West connection zone if too dense, place round/square colonnade pillars
        add_cylinder(f"BlockC_ColonnadePillar_{idx}", (vx, vy), 0.36, 0.16, z_l1 - 0.35, 12, col, terra_c)
        add_cylinder(f"BlockC_ColonnadeBase_{idx}", (vx, vy), 0.44, 0.16, 0.56, 12, col, cream)
    # Intermediate South colonnade pillars along Y~44.4
    for px in (117.0, 129.0, 136.0, 143.0, 149.5):
        add_cylinder(f"BlockC_SouthColonnade_{px:.0f}", (px, 44.35), 0.36, 0.16, z_l1 - 0.35, 12, col, terra_c)

    # 4 round inner columns inside open Can tin Su pham hall
    for k, (ix, iy) in enumerate(((124.0, 52.0), (135.0, 52.0), (146.0, 52.0), (146.0, 60.0))):
        add_cylinder(f"BlockC_CanteenInnerCol_{k}", (ix, iy), 0.38, 0.16, z_l1 - 0.35, 14, col, cream)
        add_cylinder(f"BlockC_CanteenInnerBase_{k}", (ix, iy), 0.46, 0.16, 0.52, 14, col, terra_c)

    # Rear cream semicircular arch openings along North canteen wall (Y=66.4)
    arch_wall = []
    for k in range(6):
        ax = 120.5 + k * 5.0
        arch_wall.append(((ax - 2.1, 66.3, 2.0), (0.85, 0.45, 3.7), (0, 0, 0)))
        arch_wall.append(((ax + 2.1, 66.3, 2.0), (0.85, 0.45, 3.7), (0, 0, 0)))
        # Stepped semicircular arch spandrel over opening
        arch_wall.append(((ax, 66.3, 3.55), (4.2, 0.45, 0.65), (0, 0, 0)))
        arch_wall.append(((ax - 1.35, 66.3, 3.05), (0.8, 0.45, 0.55), (0, 0, 0)))
        arch_wall.append(((ax + 1.35, 66.3, 3.05), (0.8, 0.45, 0.55), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_RearCreamArches", arch_wall, col, cream)

    # Food counter + glass sneeze guard + menu header
    add_box("BlockC_Canteen_FoodCounter", (131.0, 61.5), (17.0, 1.4, 1.05), 0.16, col, terra_c, cream)
    add_box("BlockC_Canteen_CounterBack", (131.0, 64.2), (17.5, 0.4, 3.65), 0.16, col, cream)
    add_box("BlockC_Canteen_SneezeGuard", (131.0, 60.9), (16.5, 0.06, 0.65), 1.21, col, P("mat_glass_canopy", "mat_glass_block_c_blue"))
    add_box("BlockC_Canteen_MenuBoard", (131.0, 63.95), (14.0, 0.12, 0.75), 2.75, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_box("BlockC_Canteen_HeaderSign", (136.0, 44.15), (9.5, 0.16, 0.78), 3.35, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))

    # SW Lobby Entry: curved white ground canopy on 3 warm-tan columns + curved granite steps + black 'C' sign
    add_curved_prism("BlockC_Lobby_CurvedCanopy", (105.0, 45.0), 6.2, 4.2, 3.65, 3.95, 180, 290, 14, col, pil, roof_w := P("mat_roof_white_slab"))
    for k, (cx_, cy_) in enumerate(((100.8, 43.2), (103.5, 41.4), (107.2, 41.5))):
        add_box(f"BlockC_Lobby_TanCol_{k}", (cx_, cy_), (0.55, 0.55, 3.65), 0.0, col, terra_c)
    for st in range(5):
        add_curved_prism(f"BlockC_Lobby_GraniteStep_{st}", (105.0, 45.0), 5.6 - st * 0.38, 3.8 - st * 0.28, st * 0.14, (st + 1) * 0.14, 180, 290, 14, col, grey)
    sign_c = [
        ((102.0, 44.5, 5.4), (0.18, 0.14, 1.8), (0, 0, 0)),
        ((102.7, 44.5, 6.22), (1.4, 0.14, 0.22), (0, 0, 0)),
        ((102.7, 44.5, 4.58), (1.4, 0.14, 0.22), (0, 0, 0)),
    ]
    add_batched_boxes("BlockC_Lobby_BlackSignC", sign_c, col, iron)

    # Glass minimart storefront (West-South ground floor)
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

    # 12-door lockers along West interior wall (2 rows x 6 columns)
    lock_body, lock_doors = [], []
    lock_body.append(((105.0, 58.5, 1.16), (0.65, 4.6, 2.0), (0, 0, 0)))
    for col_i in range(6):
        for row_i in range(2):
            ly = 56.55 + col_i * 0.74
            lz = 0.66 + row_i * 0.96
            lock_doors.append(((105.35, ly, lz), (0.06, 0.66, 0.88), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_LockerCabinet", lock_body, col, grey)
    add_batched_boxes("BlockC_Canteen_12LockerDoors", lock_doors, col, blue)

    # Interior canteen dining tables (10 sets)
    ct_tops, ct_legs = [], []
    for ix in range(5):
        for iy in range(2):
            tx = 120.5 + ix * 6.2
            ty = 48.5 + iy * 6.8
            ct_tops.append(((tx, ty, 0.90), (2.0, 0.90, 0.06), (0, 0, 0)))
            ct_tops.append(((tx, ty - 0.72, 0.58), (1.9, 0.35, 0.05), (0, 0, 0)))
            ct_tops.append(((tx, ty + 0.72, 0.58), (1.9, 0.35, 0.05), (0, 0, 0)))
            for lx in (-0.85, 0.85):
                ct_legs.append(((tx + lx, ty, 0.53), (0.06, 0.8, 0.72), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_InteriorTables", ct_tops, col, cream)
    add_batched_boxes("BlockC_Canteen_InteriorTableLegs", ct_legs, col, iron)

    # Upper 10 stories: true OSM polygon preserving East semicircular blue-glass rotunda + curved SW glass bay
    add_extruded_polygon("BlockC_Upper10F_GlassTower", poly, z_l1, z_tower_top, col, glass_c, terra_roof)

    # Perimeter vertical mullions + horizontal spandrel bands across ALL 10 stories (exact polygon wrap!)
    v_mulls, h_spandrels, h_mulls = [], [], []
    n_p = len(ccw)
    for i in range(n_p):
        x0, y0 = ccw[i]
        x1, y1 = ccw[(i + 1) % n_p]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 0.2:
            continue
        yaw = math.degrees(math.atan2(dy, dx))
        nx, ny = dy / ln, -dx / ln  # outward normal for CCW polygon
        # Vertical mullions spaced ~2.2m along straight edges and at every vertex on curves
        n_seg = max(1, int(round(ln / 2.2)))
        for s in range(n_seg):
            t = s / n_seg
            mx = x0 + dx * t + nx * 0.07
            my = y0 + dy * t + ny * 0.07
            v_mulls.append(((mx, my, (z_l1 + z_tower_top) * 0.5), (0.14, 0.16, z_tower_top - z_l1), (0, 0, yaw)))
        # Horizontal floor spandrel bands (terracotta) + mid-floor dark transom mullions
        cx_e = (x0 + x1) * 0.5 + nx * 0.08
        cy_e = (y0 + y1) * 0.5 + ny * 0.08
        for fl in range(n_upper + 1):
            fz = z_l1 + fl * fh
            h_spandrels.append(((cx_e, cy_e, fz), (ln + 0.12, 0.24, 0.52), (0, 0, yaw)))
            if fl < n_upper:
                h_mulls.append(((cx_e, cy_e, fz + fh * 0.5), (ln + 0.06, 0.12, 0.09), (0, 0, yaw)))
    add_batched_boxes("BlockC_Rotunda_VerticalMullions", v_mulls, col, iron)
    add_batched_boxes("BlockC_Rotunda_HorizTransoms", h_mulls, col, iron)
    add_batched_boxes("BlockC_Rotunda_TerracottaSpandrels", h_spandrels, col, terra_c)

    # Upper balcony vertical white concrete balustrade slats + horizontal dark-brown/bronze sun-louvers on South wing
    c_louvers = []
    for fl in range(n_upper):
        fz = z_l1 + fl * fh
        add_balustrade_strip(f"BlockC_SouthBalc_F{fl+2}", (124.0, 43.95), (151.0, 43.45), fz + 0.18, 1.02, 0.55, col, pil)
        c_louvers.append(((137.5, 43.65, fz + fh - 0.45), (26.5, 0.28, 0.16), (0, 0, 0)))
        c_louvers.append(((137.5, 43.65, fz + fh - 0.72), (26.5, 0.28, 0.14), (0, 0, 0)))
    add_batched_boxes("BlockC_UpperBronzeSunLouvers", c_louvers, col, P("mat_bark_trunk", "mat_wall_louver_charcoal"))

    # Stepped terracotta roof crown (Z=37.2..39.5m)
    add_extruded_polygon("BlockC_RoofCrown_Lower", poly, z_tower_top, z_crown_mid, col, terra_c, terra_roof)
    crown_top_poly = inset_polygon(ccw, 2.2)
    add_extruded_polygon("BlockC_RoofCrown_Upper", crown_top_poly, z_crown_mid, z_crown_top, col, terra_c, terra_roof)

    # South Canteen Patio: Kebab cart with striped awning + 5 red market umbrellas + green dining tables
    kx, ky = 131.5, 40.5
    add_box("CanteenPatio_KebabCart_Base", (kx, ky), (2.2, 1.0, 1.05), 0.18, col, grey)
    add_box("CanteenPatio_KebabCart_GlassCase", (kx, ky - 0.1), (1.9, 0.72, 0.72), 1.23, col, P("mat_glass_canopy", "mat_glass_block_c_blue"))
    for wx in (-0.85, 0.85):
        for wy in (-0.42, 0.42):
            add_cylinder(f"CanteenPatio_KebabWheel_{wx:+.1f}_{wy:+.1f}", (kx + wx, ky + wy), 0.16, 0.0, 0.22, 10, col, iron)
            add_box(f"CanteenPatio_KebabPost_{wx:+.1f}_{wy:+.1f}", (kx + wx, ky + wy), (0.06, 0.06, 1.2), 1.23, col, iron)
    # Red-and-white striped awning over Kebab cart
    stripes_r, stripes_w = [], []
    for i in range(7):
        sx = kx - 1.05 + i * 0.35
        target = stripes_r if i % 2 == 0 else stripes_w
        target.append(((sx, ky - 0.15, 2.48), (0.35, 1.55, 0.08), (-12, 0, 0)))
    add_batched_boxes("CanteenPatio_KebabAwning_Red", stripes_r, col, red)
    add_batched_boxes("CanteenPatio_KebabAwning_White", stripes_w, col, pil)

    # 5 red market umbrellas + green dining tables + stools
    umbrella_spots = [(137.0, 38.5), (143.0, 38.5), (149.0, 38.5), (140.0, 32.5), (147.0, 32.5)]
    tbl_tops, tbl_legs = [], []
    for idx, (ux, uy) in enumerate(umbrella_spots):
        add_cylinder(f"CanteenPatio_UmbrellaPole_{idx}", (ux, uy), 0.045, 0.0, 2.55, 8, col, iron)
        add_cylinder(f"CanteenPatio_RedUmbrella_{idx}", (ux, uy), 1.65, 2.20, 2.72, 8, col, red, 0.08)
        tbl_tops.append(((ux, uy, 0.74), (1.35, 1.35, 0.06), (0, 0, 0)))
        tbl_legs.append(((ux, uy, 0.36), (0.12, 0.12, 0.72), (0, 0, 0)))
        for sx, sy in ((-0.95, 0.0), (0.95, 0.0), (0.0, -0.95), (0.0, 0.95)):
            tbl_tops.append(((ux + sx, uy + sy, 0.45), (0.38, 0.38, 0.05), (0, 0, 0)))
            tbl_legs.append(((ux + sx, uy + sy, 0.22), (0.08, 0.08, 0.44), (0, 0, 0)))
    add_batched_boxes("CanteenPatio_GreenTables_Stools", tbl_tops, col, green)
    add_batched_boxes("CanteenPatio_TableLegs", tbl_legs, col, iron)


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

    # 1. Link A-C elevated skybridge (Z=4.0..7.8m) on open columns with tubular guardrail & window band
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
    # Side walls (lower sill + glazed window band + upper fascia) & tubular guardrails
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

    # 2. Block B <-> C Upper Skybridge (Z=11.6..18.6m, L3-L4) with glazed sides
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

    # 3. Block B <-> C Ribbed Canopy Walkway on 6 white columns
    can_cols = [[131.0, 68.8], [136.5, 68.8], [142.0, 68.8], [131.0, 74.2], [136.5, 74.2], [142.0, 74.2]]
    for idx, (px, py) in enumerate(can_cols):
        add_cylinder(f"CanopyBC_Col_{idx}", (px, py), 0.14, 0.0, 3.55, 10, col, pil)
    # Cross beams + longitudinal purlins + ribbed canopy panels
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

    # 4. Card-Swipe Booth (X=13.0, Y=48.0) with yellow-black barrier lanes & vine-covered canopy
    bx, by = 13.0, 48.0
    add_box("CardBooth_Body", (bx, by), (5.5, 3.6, 3.2), 0.0, col, blue)
    add_box("CardBooth_TrimBase", (bx, by), (5.6, 3.7, 0.35), 0.0, col, iron)
    add_box("CardBooth_WindowW", (bx - 2.76, by), (0.08, 2.2, 1.35), 1.15, col, glass_d)
    add_box("CardBooth_WindowS", (bx, by - 1.82), (3.4, 0.08, 1.35), 1.15, col, glass_d)
    add_box("CardBooth_RoofSlab", (bx, by), (6.0, 4.1, 0.16), 3.2, col, grey)
    # Vine-covered pergola canopy over booth & swipe lanes (X=6.2..16.2, Y=45.6..50.4)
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

    # Yellow-black striped barrier lanes + card-reader bollards
    bar_y, bar_k = [], []
    for lane_x in (7.8, 9.6):
        # Bollard & card reader kiosk
        add_box(f"CardBooth_ReaderKiosk_{lane_x:.1f}", (lane_x, by - 0.5), (0.36, 0.36, 1.25), 0.0, col, blue)
        # Yellow-black striped barrier arm extending across lane
        for s in range(6):
            target = bar_y if s % 2 == 0 else bar_k
            target.append(((lane_x - 0.15 - s * 0.28, by, 1.02), (0.28, 0.07, 0.09), (0, 0, 0)))
    # Lane curb dividers (yellow-black segments)
    for lx in (6.6, 8.7, 10.2):
        for s in range(8):
            target = bar_y if s % 2 == 0 else bar_k
            target.append(((lx, 45.6 + s * 0.65, 0.10), (0.16, 0.64, 0.20), (0, 0, 0)))
    add_batched_boxes("CardBooth_BarrierYellow", bar_y, col, yellow)
    add_batched_boxes("CardBooth_BarrierBlack", bar_k, col, iron)


def build(spec, buildings, cols, mats) -> None:
    col = cols[COL]
    P = Palette(mats)
    build_block_b(buildings, P, col)
    build_block_c(buildings, P, col)
    build_links_and_card_booth(spec, buildings, P, col)
