#!/usr/bin/env python3
"""Zone 2: Block B (7F open Sanh B pilotis), Block C (11F East rotunda + Canteen), skybridges, Card-Swipe Booth."""

from __future__ import annotations

import math
import random

import bmesh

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
    link_mesh_obj,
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


def _add_west_semicircular_arch_opening(
    name: str,
    x_wall: float,
    cy: float,
    width: float,
    z_bot: float,
    z_spring: float,
    col,
    dark_mat,
    trim_mat,
    segments: int = 20,
) -> None:
    """Smooth semicircular arched dark opening & cream arch molding in YZ plane facing -X."""
    r = width * 0.5
    x_front = x_wall - 0.08
    x_back = x_wall + 0.02

    bm = bmesh.new()
    profile_yz = [(cy - r, z_bot), (cy + r, z_bot)]
    for i in range(segments + 1):
        ang = math.pi * i / segments
        profile_yz.append((cy + math.cos(ang) * r, z_spring + math.sin(ang) * r))
    f_verts = [bm.verts.new((x_front, y, z)) for y, z in profile_yz]
    b_verts = [bm.verts.new((x_back, y, z)) for y, z in profile_yz]
    bm.faces.new(f_verts)
    bm.faces.new(list(reversed(b_verts)))
    n = len(f_verts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f_verts[i], f_verts[j], b_verts[j], b_verts[i]))
    link_mesh_obj(f"{name}_Dark", bm, col, [dark_mat])

    r_in = r - 0.02
    r_out = r + 0.11
    tx0 = x_wall - 0.12
    tx1 = x_wall + 0.02
    bm_t = bmesh.new()
    in_f, in_b, out_f, out_b = [], [], [], []
    for i in range(segments + 1):
        ang = math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        in_f.append(bm_t.verts.new((tx0, cy + ca * r_in, z_spring + sa * r_in)))
        in_b.append(bm_t.verts.new((tx1, cy + ca * r_in, z_spring + sa * r_in)))
        out_f.append(bm_t.verts.new((tx0, cy + ca * r_out, z_spring + sa * r_out)))
        out_b.append(bm_t.verts.new((tx1, cy + ca * r_out, z_spring + sa * r_out)))
    for i in range(segments):
        bm_t.faces.new((out_f[i], out_f[i + 1], in_f[i + 1], in_f[i]))
        bm_t.faces.new((in_b[i], in_b[i + 1], out_b[i + 1], out_b[i]))
        bm_t.faces.new((out_f[i], out_b[i], out_b[i + 1], out_f[i + 1]))
        bm_t.faces.new((in_f[i + 1], in_b[i + 1], in_b[i], in_f[i]))
    bm_t.faces.new((in_f[0], in_b[0], out_b[0], out_f[0]))
    bm_t.faces.new((out_f[-1], out_b[-1], in_b[-1], in_f[-1]))
    link_mesh_obj(f"{name}_ArchTrim", bm_t, col, [trim_mat])

    jamb_h = max(0.08, z_spring - z_bot)
    jamb_zc = z_bot + jamb_h * 0.5
    jamb_x = (tx0 + tx1) * 0.5
    jamb_d = tx1 - tx0
    add_batched_boxes(
        f"{name}_Jambs",
        [
            ((jamb_x, cy - r - 0.045, jamb_zc), (jamb_d, 0.13, jamb_h), (0, 0, 0)),
            ((jamb_x, cy + r + 0.045, jamb_zc), (jamb_d, 0.13, jamb_h), (0, 0, 0)),
        ],
        col,
        trim_mat,
    )


def _add_block_b_multipane_windows(
    name: str,
    x_fn,
    col_ys: list[float],
    floor_zs: list[float],
    out_sign_x: float,
    col,
    frame_mat,
    glass_mat,
    louver_mat,
    win_w: float = 1.95,
    win_h: float = 1.65,
    sill_offset: float = 0.98,
) -> None:
    """Detailed multi-pane white-framed sliding windows with transom and louver flanks along an X-facing wall."""
    glass_boxes, frame_boxes, flank_slats = [], [], []
    hw = win_w * 0.5
    hh = win_h * 0.5
    for fz in floor_zs:
        zc = fz + sill_offset + hh
        for wy in col_ys:
            xw = x_fn(wy)
            xg = xw + out_sign_x * 0.05
            xf = xw + out_sign_x * 0.09
            glass_boxes.append(((xg, wy, zc), (0.06, win_w - 0.08, win_h - 0.08), (0, 0, 0)))
            frame_boxes.append(((xf, wy, zc + hh + 0.045), (0.14, win_w + 0.14, 0.10), (0, 0, 0)))
            frame_boxes.append(((xf + out_sign_x * 0.02, wy, zc - hh - 0.045), (0.18, win_w + 0.18, 0.11), (0, 0, 0)))
            frame_boxes.append(((xf, wy - hw - 0.03, zc), (0.13, 0.09, win_h + 0.04), (0, 0, 0)))
            frame_boxes.append(((xf, wy + hw + 0.03, zc), (0.13, 0.09, win_h + 0.04), (0, 0, 0)))
            frame_boxes.append(((xf, wy, zc + hh * 0.42), (0.11, win_w - 0.02, 0.065), (0, 0, 0)))
            for dy in (-0.54, 0.0, 0.54):
                frame_boxes.append(((xf, wy + dy, zc), (0.11, 0.065, win_h - 0.02), (0, 0, 0)))
            for flank_sgn in (-1.0, 1.0):
                fy = wy + flank_sgn * 0.76
                for k in range(7):
                    sz = zc - hh + 0.18 + k * ((win_h - 0.36) / 6.0)
                    flank_slats.append(((xf + out_sign_x * 0.01, fy, sz), (0.10, 0.32, 0.032), (0, 0, 0)))
    add_batched_boxes(f"{name}_Glass", glass_boxes, col, glass_mat)
    add_batched_boxes(f"{name}_Frames", frame_boxes, col, frame_mat)
    add_batched_boxes(f"{name}_FlankLouvers", flank_slats, col, louver_mat)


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

    _add_block_b_multipane_windows(
        "BlockB_EastWing_WestWall_Windows",
        lambda wy: 108.41 + (108.34 - 108.41) * ((wy - 67.21) / (75.94 - 67.21)),
        [69.85, 73.55],
        upper_zs[:5],
        -1.0,
        col,
        pil,
        glass,
        grey,
    )
    awning_slats = []
    awning_frame = [
        ((108.28, 71.575, 3.665), (0.12, 8.65, 1.03), (0, 0, 0)),
        ((108.16, 71.575, 4.14), (0.28, 8.68, 0.08), (0, 0, 0)),
        ((108.16, 71.575, 3.19), (0.28, 8.68, 0.08), (0, 0, 0)),
        ((108.16, 67.26, 3.665), (0.28, 0.09, 1.03), (0, 0, 0)),
        ((108.16, 75.89, 3.665), (0.28, 0.09, 1.03), (0, 0, 0)),
    ]
    for s in range(8):
        sz = 3.27 + s * (0.80 / 7.0)
        awning_slats.append(((108.15, 71.575, sz), (0.24, 8.60, 0.055), (0.0, -18.0, 0.0)))
    add_batched_boxes("BlockB_EastWing_WestWall_GroundAwningFrame", awning_frame, col, iron)
    add_batched_boxes("BlockB_EastWing_WestWall_GroundAwningSlats", awning_slats, col, louver)

    _add_block_b_multipane_windows(
        "BlockB_StepWall_EastFace_Windows",
        lambda wy: 92.20 + (92.15 - 92.20) * ((wy - 70.34) / (75.89 - 70.34)),
        [73.10],
        upper_zs[:5],
        1.0,
        col,
        pil,
        glass,
        grey,
    )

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
    shed_mat = P("mat_canopy_ribbed_white", "mat_roof_white_slab")
    shed_poly = [[60.0, 77.5], [126.0, 77.5], [126.0, 96.5], [60.0, 96.5]]
    add_pitched_roof_from_polygon("BlockB_RoofPitchedMetalShed", shed_poly, z_roof + 0.15, z_top, col, shed_mat, hip_inset_ratio=0.05)
    shed_poly_se = [[108.5, 67.5], [118.8, 67.5], [118.8, 77.6], [108.5, 77.6]]
    add_pitched_roof_from_polygon("BlockB_RoofPitchedMetalShed_SE", shed_poly_se, z_roof + 0.15, z_top, col, shed_mat, hip_inset_ratio=0.05)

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
    glass_canopy = P("mat_glass_canopy", "mat_glass_block_c_blue")
    iron = P("mat_metal_iron_black")
    inox = P("mat_chrome_inox", "mat_wall_light_grey")
    blue = P("mat_metal_shed_blue")
    patio = P("mat_ground_canteen_patio")
    grey = P("mat_wall_light_grey")
    sign_canteen = P("mat_sign_canteen", "mat_wall_colonial_ochre")
    sign_c = P("mat_sign_letter_c", "mat_metal_shed_blue")

    z_l1 = 4.20
    z_podium_top = 7.50
    z_tower_top = 37.20
    z_crown_mid = 38.40
    z_crown_top = 39.50
    n_upper = 10
    fh = (z_tower_top - z_l1) / n_upper

    x_recess = 106.2
    poly_l2_recessed: list[list[float]] = []
    for vx, vy in ccw:
        if vx < x_recess:
            continue
        poly_l2_recessed.append([vx, vy])
    poly_l2_recessed.insert(0, [x_recess, 44.70])
    poly_l2_recessed.append([x_recess, 67.24])

    add_extruded_polygon("BlockC_Canteen_Floor", poly, 0.0, 0.16, col, patio)
    add_extruded_polygon("BlockC_L1_TransferSlab", poly_l2_recessed, z_l1 - 0.35, z_l1, col, cream_warm)

    for idx, (vx, vy) in enumerate(ccw):
        if vx < 105.0:
            continue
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
    add_box("BlockC_Canteen_SneezeGuard", (131.0, 60.9), (16.5, 0.06, 0.65), 1.21, col, glass_canopy)
    add_box("BlockC_Canteen_MenuBoard", (131.0, 63.95), (14.0, 0.12, 0.75), 2.75, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_box("BlockC_Canteen_HeaderSign", (136.0, 43.90), (9.5, 0.16, 0.78), 3.35, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_uv_quad("BlockC_Sign_Canteen_South", (136.0, 43.78, 3.74), 6.2, 0.96, 0.0, col, sign_canteen)
    add_box("BlockC_Canteen_EastBacking", (159.72, 53.5), (0.14, 5.1, 0.92), 3.28, col, P("mat_wall_colonial_ochre", "mat_sign_red_header"))
    add_uv_quad("BlockC_Sign_Canteen_East", (159.85, 53.5, 3.74), 4.8, 0.88, 90.0, col, sign_canteen)

    # --- Block C 2-Story Open Recessed West Grand Entrance Podium (Z=0.0..7.50, Y=44.75..67.26) ---
    add_box("BlockC_WestPodium_BackWall", (106.15, 56.0), (0.30, 22.50, 7.34), 0.16, col, cream_warm)
    add_box("BlockC_WestPodium_MidSlab", (105.0, 56.0), (2.80, 22.00, 0.55), 3.55, col, cream_warm)
    add_box("BlockC_WestPodium_TopTransferBeam", (103.5, 56.0), (1.20, 22.40, 0.60), 6.95, col, cream_warm)
    west_edge_pts = sorted(((vx, vy) for vx, vy in ccw if vx < x_recess), key=lambda p: -p[1])
    west_soffit_poly = [[vx, vy] for vx, vy in west_edge_pts] + [[x_recess, 44.75], [x_recess, 67.25]]
    add_extruded_polygon("BlockC_WestPodium_TopSoffit", west_soffit_poly, 7.22, 7.50, col, cream_warm)

    for tag, py in (("South", 45.4), ("North", 66.5)):
        add_box(f"BlockC_WestPodium_OuterPier_{tag}", (103.5, py), (1.15, 1.15, 7.50), 0.0, col, cream_warm)

    for k, (cx_, cy_) in enumerate(((103.3, 53.2), (103.3, 57.8))):
        add_box(f"BlockC_WestPodium_OchreColPlinth_{k}", (cx_, cy_), (1.44, 1.44, 0.28), 0.16, col, cream_warm)
        add_cylinder(f"BlockC_WestPodium_OchreColBaseRing_{k}", (cx_, cy_), 0.68, 0.44, 0.56, 20, col, cream_warm, 0.63)
        add_cylinder(f"BlockC_WestPodium_OchreCol_{k}", (cx_, cy_), 0.62, 0.56, 6.86, 20, col, ochre_col)
        add_cylinder(f"BlockC_WestPodium_OchreColCap_{k}", (cx_, cy_), 0.63, 6.86, 7.05, 20, col, cream_warm, 0.70)

    add_box("BlockC_WestPodium_GlassCanopy", (102.1, 56.0), (2.60, 20.00, 0.06), 7.42, col, glass_canopy)
    canopy_steel = [
        ((100.82, 56.0, 7.42), (0.09, 20.08, 0.10), (0, 0, 0)),
        ((103.35, 56.0, 7.42), (0.10, 20.08, 0.12), (0, 0, 0)),
    ]
    for k in range(11):
        ry = 46.0 + k * 2.0
        canopy_steel.append(((102.10, ry, 7.36), (2.62, 0.07, 0.09), (0, 0, 0)))
        if ry <= 49.0 or ry >= 62.0:
            canopy_steel.append(((102.30, ry, 7.98), (2.30, 0.04, 0.04), (0.0, -25.0, 0.0)))
        else:
            canopy_steel.append(((102.75, ry, 7.18), (1.35, 0.055, 0.055), (0.0, 16.0, 0.0)))
    add_batched_boxes("BlockC_WestPodium_CanopySteel", canopy_steel, col, iron)

    # Center Entrance (Y = 53.8 .. 57.2) + Letter C on mid-level cream beam
    add_box("BlockC_WestPodium_CenterGroundLobby", (105.94, 55.5), (0.12, 3.40, 3.39), 0.16, col, glass_dark)
    add_batched_boxes(
        "BlockC_WestPodium_CenterGroundFrame",
        [
            ((105.90, 53.80, 1.855), (0.14, 0.10, 3.39), (0, 0, 0)),
            ((105.90, 57.20, 1.855), (0.14, 0.10, 3.39), (0, 0, 0)),
            ((105.90, 55.50, 1.855), (0.12, 0.07, 3.39), (0, 0, 0)),
            ((105.90, 55.50, 3.48), (0.14, 3.50, 0.12), (0, 0, 0)),
        ],
        col,
        iron,
    )
    add_box("BlockC_WestPodium_SignCBacking", (103.54, 55.5), (0.12, 0.84, 0.84), 3.40, col, cream_warm)
    add_uv_quad("BlockC_Sign_LetterC_West", (103.47, 55.5, 3.82), 0.78, 0.78, -90.0, col, sign_c)
    add_box("BlockC_WestPodium_CenterL1Opening", (105.94, 55.5), (0.12, 3.20, 2.48), 4.12, col, glass_dark)
    add_batched_boxes(
        "BlockC_WestPodium_CenterL1Frame",
        [
            ((105.90, 53.90, 5.36), (0.14, 0.09, 2.48), (0, 0, 0)),
            ((105.90, 57.10, 5.36), (0.14, 0.09, 2.48), (0, 0, 0)),
            ((105.90, 55.50, 6.56), (0.14, 3.30, 0.10), (0, 0, 0)),
        ],
        col,
        iron,
    )

    # Right Side (Y = 46.2 .. 52.6): 2 ground arches + 2 L1 arches + 2 blue notice boards + 3 potted bougainvillea
    for ai, ay in enumerate((48.2, 50.6)):
        _add_west_semicircular_arch_opening(
            f"BlockC_WestPodium_RightGroundArch_{ai}",
            106.00,
            ay,
            1.55,
            0.16,
            1.95,
            col,
            glass_dark,
            cream_warm,
        )
        _add_west_semicircular_arch_opening(
            f"BlockC_WestPodium_RightL1Arch_{ai}",
            106.00,
            ay,
            1.55,
            4.12,
            5.45,
            col,
            glass_dark,
            cream_warm,
        )

    blue_boards, blue_frames = [], []
    for by_b, bw_b in ((49.40, 0.68), (52.00, 0.86)):
        blue_boards.append(((105.94, by_b, 1.80), (0.06, bw_b, 1.10), (0, 0, 0)))
        blue_frames.append(((105.93, by_b, 2.36), (0.09, bw_b + 0.08, 0.05), (0, 0, 0)))
        blue_frames.append(((105.93, by_b, 1.24), (0.09, bw_b + 0.08, 0.05), (0, 0, 0)))
        blue_frames.append(((105.93, by_b - bw_b * 0.5 - 0.02, 1.80), (0.09, 0.05, 1.16), (0, 0, 0)))
        blue_frames.append(((105.93, by_b + bw_b * 0.5 + 0.02, 1.80), (0.09, 0.05, 1.16), (0, 0, 0)))
    add_batched_boxes("BlockC_WestPodium_BlueNoticeBoards", blue_boards, col, blue)
    add_batched_boxes("BlockC_WestPodium_BlueNoticeFrames", blue_frames, col, inox)

    # Left Side (Y = 58.4 .. 65.6): large grey/silver notice/timetable board + L1 warm-gold relief emblem
    add_box("BlockC_WestPodium_LeftTimetableBoard", (105.94, 61.8), (0.07, 2.90, 1.45), 1.05, col, grey)
    tt_frames = [
        ((105.92, 61.8, 2.51), (0.11, 2.98, 0.06), (0, 0, 0)),
        ((105.92, 61.8, 1.04), (0.11, 2.98, 0.06), (0, 0, 0)),
        ((105.92, 60.34, 1.775), (0.11, 0.06, 1.50), (0, 0, 0)),
        ((105.92, 63.26, 1.775), (0.11, 0.06, 1.50), (0, 0, 0)),
        ((105.91, 61.30, 1.775), (0.05, 0.03, 1.42), (0, 0, 0)),
        ((105.91, 62.30, 1.775), (0.05, 0.03, 1.42), (0, 0, 0)),
        ((105.91, 61.80, 1.775), (0.05, 2.86, 0.03), (0, 0, 0)),
    ]
    add_batched_boxes("BlockC_WestPodium_LeftTimetableFrame", tt_frames, col, inox)
    add_box("BlockC_WestPodium_LeftGoldEmblemBase", (105.95, 59.6), (0.08, 0.86, 0.86), 4.77, col, ochre_col, rot_xyz_deg=(45.0, 0.0, 0.0))
    add_box("BlockC_WestPodium_LeftGoldEmblemCore", (105.92, 59.6), (0.08, 0.56, 0.56), 4.92, col, cream_warm)
    add_box("BlockC_WestPodium_LeftGoldEmblemSeal", (105.89, 59.6), (0.07, 0.34, 0.34), 5.03, col, ochre_col, rot_xyz_deg=(45.0, 0.0, 0.0))

    # L1 Gallery Railings (Right, Center, Left spans at X = 103.8, Z = 4.10 .. 5.10)
    rail_bars, rail_posts = [], []
    for y0_r, y1_r in ((46.02, 52.52), (53.88, 57.12), (58.48, 65.88)):
        span_r = y1_r - y0_r
        ym_r = (y0_r + y1_r) * 0.5
        for rz in (5.07, 4.78, 4.48, 4.20):
            rail_bars.append(((103.80, ym_r, rz), (0.055, span_r, 0.045), (0, 0, 0)))
        n_rp = max(2, int(round(span_r / 1.45)) + 1)
        for p in range(n_rp):
            py_r = y0_r + span_r * (p / (n_rp - 1))
            rail_posts.append(((103.80, py_r, 4.60), (0.06, 0.06, 1.00), (0, 0, 0)))
    add_batched_boxes("BlockC_WestPodium_GalleryRailBars", rail_bars, col, inox)
    add_batched_boxes("BlockC_WestPodium_GalleryRailPosts", rail_posts, col, iron)

    add_box("BlockC_Minimart_Core", (113.0, 50.5), (10.5, 9.0, 3.65), 0.16, col, cream)
    mg, mf = [], []
    for k in range(4):
        mx = 109.15 + k * 2.55
        mg.append(((mx, 45.92, 1.65), (2.25, 0.06, 2.5), (0, 0, 0)))
        mf.append(((mx, 45.88, 2.95), (2.42, 0.10, 0.10), (0, 0, 0)))
        mf.append(((mx - 1.15, 45.88, 1.65), (0.08, 0.10, 2.65), (0, 0, 0)))
    add_batched_boxes("BlockC_Minimart_GlassStorefront", mg, col, glass_dark)
    add_batched_boxes("BlockC_Minimart_Frames", mf, col, iron)
    add_box("BlockC_Minimart_Sign", (113.0, 45.82), (9.6, 0.14, 0.65), 3.10, col, blue)

    assets.place("locker_bank_12", "BlockC_LockerBank_01", (118.8, 48.0, 0.16), 90.0, col)
    assets.place("locker_bank_12", "BlockC_LockerBank_02", (118.8, 49.4, 0.16), 90.0, col)
    assets.place("water_dispenser", "BlockC_Canteen_WaterDispenser", (121.8, 62.6, 0.16), 0.0, col)
    assets.place("trash_bin_dual", "BlockC_Canteen_TrashIn", (118.2, 46.2, 0.16), 0.0, col)
    assets.place("trash_bin_dual", "BlockC_Canteen_TrashPatio", (134.2, 41.2, 0.0), 0.0, col)
    assets.place("campus_cat", "BlockC_Canteen_CampusCat", (127.8, 43.2, 0.16), -25.0, col)
    for pi, (px, py, pz) in enumerate(
        ((103.9, 47.4, 0.16), (103.9, 49.4, 0.16), (103.9, 51.4, 0.16), (123.5, 43.1, 0.0), (149.8, 43.1, 0.0))
    ):
        assets.place("potted_bougainvillea", f"BlockC_Bougainvillea_{pi:02d}", (px, py, pz), pi * 37.0, col)

    for ix in range(4):
        for iy in range(2):
            tx = 122.0 + ix * 6.8
            ty = 48.5 + iy * 6.4
            assets.place("canteen_table_set", f"BlockC_InteriorTable_{ix}_{iy}", (tx, ty, 0.16), 0.0, col)

    # Split lower recessed L2 slice (Z=4.20..7.52) and full upper 9F tower (Z=7.52..37.20)
    add_extruded_polygon("BlockC_L2_Body", poly_l2_recessed, z_l1, z_podium_top + 0.02, col, glass_c, cream_warm)
    add_extruded_polygon("BlockC_Upper9F_GlassTower", poly, z_podium_top + 0.02, z_tower_top, col, glass_c, terra_roof)

    # Solid warm-cream Left & Right West side piers (Floors 3-11, Z=7.50..37.20)
    pier_h = z_tower_top - z_podium_top
    add_box("BlockC_WestPier_LeftCream", (103.825, 64.375), (0.85, 5.85, pier_h), z_podium_top, col, cream_warm)
    add_box("BlockC_WestPier_RightCream", (103.825, 47.08), (0.85, 4.80, pier_h), z_podium_top, col, cream_warm)
    pier_bands = []
    for fl in range(10):
        fz = z_podium_top + fl * fh
        pier_bands.append(((103.37, 64.375, fz), (0.10, 5.88, 0.18), (0, 0, 0)))
        pier_bands.append(((103.37, 47.08, fz), (0.10, 4.83, 0.18), (0, 0, 0)))
    add_batched_boxes("BlockC_WestPiers_FloorBandGrooves", pier_bands, col, cream_warm)

    # West pier small recessed square green-teal windows (9 on Left Pier Y=65.75; 1 lower on Right Pier Y=46.20)
    pier_win_glass, pier_win_frames, pier_win_reveals = [], [], []
    pier_win_specs = [(65.75, z_podium_top + fl * fh + 1.65) for fl in range(9)] + [(46.20, 8.675)]
    for wy_p, wz_p in pier_win_specs:
        w_y, h_z = 1.25, 1.35
        pier_win_glass.append(((103.36, wy_p, wz_p), (0.06, w_y - 0.12, h_z - 0.12), (0, 0, 0)))
        pier_win_reveals.append(((103.34, wy_p, wz_p), (0.05, 0.05, h_z - 0.12), (0, 0, 0)))
        pier_win_frames.append(((103.32, wy_p, wz_p + h_z * 0.5 + 0.045), (0.16, w_y + 0.16, 0.10), (0, 0, 0)))
        pier_win_frames.append(((103.30, wy_p, wz_p - h_z * 0.5 - 0.05), (0.20, w_y + 0.22, 0.12), (0, 0, 0)))
        pier_win_frames.append(((103.33, wy_p - w_y * 0.5 - 0.04, wz_p), (0.14, 0.10, h_z + 0.04), (0, 0, 0)))
        pier_win_frames.append(((103.33, wy_p + w_y * 0.5 + 0.04, wz_p), (0.14, 0.10, h_z + 0.04), (0, 0, 0)))
    add_batched_boxes("BlockC_WestPiers_Windows_Glass", pier_win_glass, col, glass_dark)
    add_batched_boxes("BlockC_WestPiers_Windows_Mullions", pier_win_reveals, col, iron)
    add_batched_boxes("BlockC_WestPiers_Windows_Frames", pier_win_frames, col, cream_warm)

    # 7-bay silver/light-grey vertical mullions along the curved West glass bow (Z=7.50..37.20)
    west_bow_pts = sorted(((vx, vy) for vx, vy in ccw if vx < 105.0 and 49.0 <= vy <= 62.0), key=lambda p: -p[1])
    west_bow_mulls = []
    if len(west_bow_pts) >= 2:
        seg_lens = [
            math.hypot(west_bow_pts[k + 1][0] - west_bow_pts[k][0], west_bow_pts[k + 1][1] - west_bow_pts[k][1])
            for k in range(len(west_bow_pts) - 1)
        ]
        total_bow = sum(seg_lens) or 1.0
        z_bow_mid = (z_podium_top + z_tower_top) * 0.5
        for b in range(8):
            target_s = total_bow * (b / 7.0)
            acc = 0.0
            for k, sl in enumerate(seg_lens):
                if acc + sl >= target_s - 1e-6 or k == len(seg_lens) - 1:
                    local_t = min(1.0, max(0.0, (target_s - acc) / max(sl, 1e-6)))
                    ax0, ay0 = west_bow_pts[k]
                    ax1, ay1 = west_bow_pts[k + 1]
                    adx, ady = ax1 - ax0, ay1 - ay0
                    aln = math.hypot(adx, ady) or 1.0
                    onx, ony = ady / aln, -adx / aln
                    yaw_b = math.degrees(math.atan2(ady, adx))
                    mx = ax0 + adx * local_t + onx * 0.07
                    my = ay0 + ady * local_t + ony * 0.07
                    west_bow_mulls.append(((mx, my, z_bow_mid), (0.11, 0.16, pier_h), (0, 0, yaw_b)))
                    break
                acc += sl

    v_mulls, h_spandrels_cream, h_spandrels_terra, h_mulls, tower_pilasters = [], [], [], [], []
    crown_terra_trim = []
    n_p = len(ccw)
    z_tower_mid = (z_l1 + z_tower_top) * 0.5
    tower_h = z_tower_top - z_l1
    z_upper_mid = (z_podium_top + z_tower_top) * 0.5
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
        mid_y = (y0 + y1) * 0.5
        is_west_edge = outward_nx < -0.5
        is_west_pier = is_west_edge and (mid_y > 61.45 or mid_y < 49.45)
        is_west_bow = is_west_edge and not is_west_pier
        touches_recess = (not is_west_edge) and (min(x0, x1) < x_recess)

        if not is_west_edge:
            crown_terra_trim.append(
                (((x0 + x1) * 0.5 + outward_nx * 0.10, (y0 + y1) * 0.5 + outward_ny * 0.10, z_crown_mid - 0.16), (ln + 0.18, 0.26, 0.32), (0, 0, yaw))
            )

        if is_west_pier:
            continue

        if is_west_bow:
            cx_e = (x0 + x1) * 0.5 + outward_nx * 0.09
            cy_e = (y0 + y1) * 0.5 + outward_ny * 0.09
            for fl in range(1, n_upper + 1):
                fz = z_l1 + fl * fh
                if fl < n_upper:
                    h_spandrels_cream.append(((cx_e, cy_e, fz + 0.08), (ln + 0.14, 0.26, 0.54), (0, 0, yaw)))
                    west_bow_mulls.append(((cx_e, cy_e, fz + fh * 0.5), (ln + 0.06, 0.11, 0.08), (0, 0, yaw)))
                else:
                    h_spandrels_cream.append(((cx_e, cy_e, fz - 0.08), (ln + 0.16, 0.30, 0.48), (0, 0, yaw)))
            continue

        # Non-West edges: full 10F where X >= x_recess, or start at z_podium_top where overhanging the West podium
        edge_z_mid = z_upper_mid if touches_recess else z_tower_mid
        edge_h = pier_h if touches_recess else tower_h
        pdx, pdy = x0 - x_prev, y0 - y_prev
        pln = math.hypot(pdx, pdy) or 1.0
        cos_turn = (pdx * dx + pdy * dy) / (pln * ln)
        is_major_corner = (cos_turn < 0.88) or (ln >= 6.0 and pln >= 6.0)
        if (is_major_corner or (i % 2 == 0)) and x0 >= 104.5:
            pnx, pny = pdy / pln, -pdx / pln
            avg_nx = outward_nx + pnx
            avg_ny = outward_ny + pny
            an_len = math.hypot(avg_nx, avg_ny) or 1.0
            avg_nx, avg_ny = avg_nx / an_len, avg_ny / an_len
            pil_yaw = math.degrees(math.atan2(-avg_nx, avg_ny))
            pw = 0.58 if is_major_corner else 0.30
            pd = 0.28 if is_major_corner else 0.26
            p_z_mid = z_upper_mid if x0 < x_recess else z_tower_mid
            p_h = pier_h if x0 < x_recess else tower_h
            tower_pilasters.append(((x0 + avg_nx * 0.10, y0 + avg_ny * 0.10, p_z_mid), (pw, pd, p_h), (0, 0, pil_yaw)))

        if ln >= 8.0:
            n_bays = max(2, int(round(ln / 7.5)))
            for b in range(1, n_bays):
                tb = b / n_bays
                bx = x0 + dx * tb + outward_nx * 0.10
                by = y0 + dy * tb + outward_ny * 0.10
                b_zm = z_upper_mid if bx < x_recess else z_tower_mid
                b_h = pier_h if bx < x_recess else tower_h
                tower_pilasters.append(((bx, by, b_zm), (0.50, 0.28, b_h), (0, 0, yaw)))

        n_seg = max(1, int(round(ln / 2.2)))
        for s in range(n_seg):
            t = s / n_seg
            mx = x0 + dx * t + outward_nx * 0.07
            my = y0 + dy * t + outward_ny * 0.07
            m_zm = z_upper_mid if mx < x_recess else z_tower_mid
            m_h = pier_h if mx < x_recess else tower_h
            v_mulls.append(((mx, my, m_zm), (0.14, 0.16, m_h), (0, 0, yaw)))

        cx_e = (x0 + x1) * 0.5 + outward_nx * 0.09
        cy_e = (y0 + y1) * 0.5 + outward_ny * 0.09
        tx_e = (x0 + x1) * 0.5 + outward_nx * 0.10
        ty_e = (y0 + y1) * 0.5 + outward_ny * 0.10
        start_fl = 1 if touches_recess else 0
        for fl in range(start_fl, n_upper + 1):
            fz = z_l1 + fl * fh
            if fl < n_upper:
                h_spandrels_cream.append(((cx_e, cy_e, fz + 0.08), (ln + 0.14, 0.26, 0.54), (0, 0, yaw)))
                h_spandrels_terra.append(((tx_e, ty_e, fz - 0.235), (ln + 0.16, 0.28, 0.09), (0, 0, yaw)))
                h_mulls.append(((cx_e, cy_e, fz + fh * 0.5), (ln + 0.06, 0.12, 0.09), (0, 0, yaw)))
            else:
                h_spandrels_cream.append(((cx_e, cy_e, fz - 0.08), (ln + 0.16, 0.30, 0.48), (0, 0, yaw)))
                h_spandrels_terra.append(((tx_e, ty_e, fz - 0.365), (ln + 0.18, 0.30, 0.09), (0, 0, yaw)))
        if touches_recess and max(x0, x1) > x_recess + 0.3:
            if x1 > x0:
                t_cut = (x_recess - x0) / (x1 - x0)
                sx0, sy0, sx1, sy1 = x0 + dx * t_cut, y0 + dy * t_cut, x1, y1
            else:
                t_cut = (x_recess - x0) / (x1 - x0)
                sx0, sy0, sx1, sy1 = x0, y0, x0 + dx * t_cut, y0 + dy * t_cut
            sln = math.hypot(sx1 - sx0, sy1 - sy0)
            if sln > 0.4:
                scx = (sx0 + sx1) * 0.5 + outward_nx * 0.09
                scy = (sy0 + sy1) * 0.5 + outward_ny * 0.09
                h_spandrels_cream.append(((scx, scy, z_l1 + 0.08), (sln + 0.10, 0.26, 0.54), (0, 0, yaw)))
                h_spandrels_terra.append(((scx + outward_nx * 0.01, scy + outward_ny * 0.01, z_l1 - 0.235), (sln + 0.12, 0.28, 0.09), (0, 0, yaw)))
                h_mulls.append(((scx, scy, z_l1 + fh * 0.5), (sln + 0.04, 0.12, 0.09), (0, 0, yaw)))

    add_batched_boxes("BlockC_Rotunda_VerticalMullions", v_mulls, col, iron)
    add_batched_boxes("BlockC_Rotunda_HorizTransoms", h_mulls, col, iron)
    add_batched_boxes("BlockC_WestBow_SilverMullions", west_bow_mulls, col, inox)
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
        if onx < -0.5:
            continue
        upper_crown_band.append((((x0 + x1) * 0.5 + onx * 0.08, (y0 + y1) * 0.5 + ony * 0.08, z_crown_top - 0.18), (ln + 0.14, 0.22, 0.36), (0, 0, yaw)))
    add_batched_boxes("BlockC_RoofCrown_UpperTerraBand", upper_crown_band, col, terra_c)

    # 2 small white/grey rooftop telecom antenna masts (strictly <= 40.2 m)
    mast_panels = []
    for mi, (mx_a, my_a) in enumerate(((104.1, 61.6), (104.1, 49.2))):
        add_cylinder(f"BlockC_WestRoof_TelecomMast_{mi}", (mx_a, my_a), 0.055, z_crown_mid, 40.08, 10, col, grey)
        add_box(f"BlockC_WestRoof_TelecomBase_{mi}", (mx_a, my_a), (0.36, 0.36, 0.14), z_crown_mid, col, grey)
        mast_panels.append(((mx_a - 0.11, my_a, 39.68), (0.10, 0.18, 0.62), (0, 0, 0)))
        mast_panels.append(((mx_a + 0.06, my_a + 0.10, 39.62), (0.14, 0.10, 0.56), (0, 0, 0)))
    add_batched_boxes("BlockC_WestRoof_TelecomPanels", mast_panels, col, pil)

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
