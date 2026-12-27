#!/usr/bin/env python3
"""Zone 0: campus ground, streets, paved yards, green pockets, botanical trees, vehicles and street furniture."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from lib_arch import (
    add_batched_boxes,
    add_botanical_tree,
    add_box,
    add_cylinder,
    add_extruded_polygon,
    add_motorbike,
    add_royal_palm,
    add_sedan_car,
    link_mesh_obj,
)

Box = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]

ROAD_TOP = 0.03
LOT_TOP = 0.025
PLAZA_TOP = 0.02
LINE_H = 0.012
SIDEWALK_TOP = 0.10


def _seg_box(p0: tuple[float, float], p1: tuple[float, float], width: float, z0: float, h: float, extend: float = 0.0) -> Box | None:
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 0.02:
        return None
    return (
        ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, z0 + h * 0.5),
        (length + extend, width, h),
        (0.0, 0.0, math.degrees(math.atan2(dy, dx))),
    )


def _polyline_boxes(poly: list[tuple[float, float]], width: float, z0: float, h: float) -> list[Box]:
    out: list[Box] = []
    for a, b in zip(poly[:-1], poly[1:]):
        bx = _seg_box(a, b, width, z0, h, extend=width * 0.45)
        if bx:
            out.append(bx)
    return out


def _rect_box(x0: float, x1: float, y0: float, y1: float, z0: float, h: float) -> Box:
    return (((x0 + x1) * 0.5, (y0 + y1) * 0.5, z0 + h * 0.5), (x1 - x0, y1 - y0, h), (0.0, 0.0, 0.0))


def _dashed(p0: tuple[float, float], p1: tuple[float, float], dash: float, gap: float, width: float, z0: float, skip_x: tuple[float, float] | None = None) -> list[Box]:
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    ux, uy = (p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length
    out: list[Box] = []
    t = 0.0
    while t + dash <= length:
        a = (p0[0] + ux * t, p0[1] + uy * t)
        b = (p0[0] + ux * (t + dash), p0[1] + uy * (t + dash))
        mx = (a[0] + b[0]) * 0.5
        if not (skip_x and skip_x[0] <= mx <= skip_x[1]):
            bx = _seg_box(a, b, width, z0, LINE_H)
            if bx:
                out.append(bx)
        t += dash + gap
    return out


def _arc_boxes(cx: float, cy: float, r: float, a0: float, a1: float, width: float, z0: float, steps: int = 28) -> list[Box]:
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]
    out: list[Box] = []
    for p, q in zip(pts[:-1], pts[1:]):
        bx = _seg_box(p, q, width, z0, LINE_H, extend=width * 0.6)
        if bx:
            out.append(bx)
    return out


def _rect_outline(x0: float, x1: float, y0: float, y1: float, width: float, z0: float) -> list[Box]:
    out: list[Box] = []
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        bx = _seg_box(a, b, width, z0, LINE_H, extend=width)
        if bx:
            out.append(bx)
    return out


def _spheres(name: str, pts: list[tuple[float, float, float]], radius: float, col: bpy.types.Collection, mat: bpy.types.Material) -> None:
    if not pts:
        return
    bm = bmesh.new()
    for x, y, z in pts:
        v = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)["verts"]
        bmesh.ops.translate(bm, vec=(x, y, z), verts=v)
    link_mesh_obj(name, bm, col, [mat])


def _terrain(spec: dict[str, Any], ter: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    ctx = spec["streetContext"]
    poly = spec["campusGeometry"]["boundaryPolygonM"]

    add_box("Context_Apron", (101.0, 125.0), (330.0, 420.0, 0.5), -0.56, ter, mats["mat_ground_campus_drive"])
    add_extruded_polygon("Campus_Ground_Slab_3p06ha", poly, -0.10, 0.0, ter, mats["mat_ground_campus_drive"])

    st, sw = ctx["anDuongVuongStreet"], ctx["anDuongVuongSidewalk"]
    add_box("Street_280_AnDuongVuong_Asphalt", ((st["xMin"] + st["xMax"]) / 2, (st["yMin"] + st["yMax"]) / 2),
            (st["xMax"] - st["xMin"], st["yMax"] - st["yMin"], 0.1), -0.10, ter, mats["mat_ground_asphalt_street"])
    add_box("Sidewalk_280_ADV_Terrazzo", ((sw["xMin"] + sw["xMax"]) / 2, (sw["yMin"] + sw["yMax"]) / 2),
            (sw["xMax"] - sw["xMin"], sw["yMax"] - sw["yMin"], 0.2), -0.10, ter, mats["mat_ground_sidewalk"])

    curb_y = ctx["saigonCurbY"]
    red: list[Box] = []
    white: list[Box] = []
    x = sw["xMin"]
    i = 0
    while x < sw["xMax"] - 0.1:
        seg = ((x + 0.75, curb_y, 0.08), (1.5, 0.30, ctx["saigonCurbHeightM"]), (0.0, 0.0, 0.0))
        (red if i % 2 == 0 else white).append(seg)
        x += 1.5
        i += 1
    add_batched_boxes("Saigon_Curb_Red", red, ter, mats["mat_ground_curb_redwhite"])
    add_batched_boxes("Saigon_Curb_White", white, ter, mats["mat_pillar_white"])

    lines: list[Box] = []
    y_lane = [st["yMax"] - 3.575 * k for k in (1, 2, 3)]
    for k in (0, 2):
        lines += _dashed((st["xMin"], y_lane[k]), (st["xMax"], y_lane[k]), 3.0, 4.0, 0.15, 0.0, skip_x=(3.0, 11.0))
    for off in (-0.13, 0.13):
        lines.append(_rect_box(st["xMin"], 3.0, y_lane[1] + off - 0.05, y_lane[1] + off + 0.05, 0.0, LINE_H))
        lines.append(_rect_box(11.0, st["xMax"], y_lane[1] + off - 0.05, y_lane[1] + off + 0.05, 0.0, LINE_H))
    zebra: list[Box] = []
    xz = 3.7
    while xz < 10.4:
        zebra.append(_rect_box(xz - 0.25, xz + 0.25, -14.0, -5.0, 0.0, LINE_H))
        xz += 1.0
    add_batched_boxes("Road_Lane_Lines_280ADV", lines, ter, mats["mat_court_line_white"])
    add_batched_boxes("Zebra_Crosswalk_Gate2", zebra, ter, mats["mat_court_line_white"])

    nv = ctx["nguyenVanCuStreet"]
    add_box("Street_221_NguyenVanCu_East", ((nv["xMin"] + nv["xMax"]) / 2, (nv["yMin"] + nv["yMax"]) / 2),
            (nv["xMax"] - nv["xMin"], nv["yMax"] - nv["yMin"], 0.1), -0.10, ter, mats["mat_ground_asphalt_street"])
    mid = (nv["xMin"] + nv["xMax"]) / 2
    add_batched_boxes("Road_Lane_Lines_221NVC", _dashed((mid, nv["yMin"]), (mid, nv["yMax"]), 3.0, 4.0, 0.15, 0.0),
                      ter, mats["mat_court_line_white"])

    west_spine = [(13.71, -16.24), (13.81, 0.0), (13.83, 12.45), (10.0, 19.0), (10.0, 46.0), (3.0, 58.0), (2.68, 109.1)]
    drive = [(13.83, 12.45), (75.32, 4.27), (75.12, 0.0), (74.34, -16.46)]
    ew108 = [(181.88, 106.46), (174.96, 106.58), (75.18, 107.82), (2.68, 109.1)]
    n_branch = [(75.26, 147.17), (75.31, 127.85), (75.18, 107.82)]
    north = [(2.68, 109.1), (5.08, 179.92), (8.52, 180.09), (8.96, 232.98), (9.1, 248.82), (9.21, 272.57)]
    loop = [(8.96, 232.98), (43.15, 232.67), (42.33, 179.07), (8.52, 180.09)]
    roads = {
        "Road_West_Spine": (west_spine, 4.6),
        "Road_Front_Drive_BlockA": (drive, 5.2),
        "Road_EastWest_Y108": (ew108, 6.0),
        "Road_Connector_B_to_G": (n_branch, 4.4),
        "Road_North_Spine": (north, 4.0),
        "Road_CourtM_Loop": (loop, 3.2),
    }
    for nm, (pl, w) in roads.items():
        add_batched_boxes(nm, _polyline_boxes(pl, w, 0.0, ROAD_TOP), ter, mats["mat_ground_asphalt_street"])
    centre: list[Box] = []
    for pl in (ew108, west_spine, north):
        for a, b in zip(pl[:-1], pl[1:]):
            if math.hypot(b[0] - a[0], b[1] - a[1]) > 6.0:
                centre += _dashed(a, b, 2.0, 3.0, 0.12, ROAD_TOP)
    add_batched_boxes("Road_Centre_Dashes", centre, ter, mats["mat_court_line_white"])

    zones = {z["id"]: z for z in spec["outdoorZones"]}

    def rect_of(zid: str) -> tuple[float, float, float, float]:
        z = zones[zid]
        return z["x"], z["x"] + z["w"], z["y"], z["y"] + z["h"]

    px0, px1, py0, py1 = rect_of("parking_central_west")
    add_box("Parking_Central_Lot", ((px0 + px1) / 2, (py0 + py1) / 2), (px1 - px0, py1 - py0, LOT_TOP + 0.02), -0.02, ter, mats["mat_ground_asphalt_street"])
    stalls: list[Box] = []
    for yr in (45.0, 49.0, 55.0, 59.0, 65.0):
        xs = 24.0
        while xs <= 96.0:
            stalls.append(_rect_box(xs - 0.03, xs + 0.03, yr - 1.1, yr + 1.1, LOT_TOP, LINE_H))
            xs += 1.2
    add_batched_boxes("Parking_Central_Stall_Lines", stalls, ter, mats["mat_court_line_white"])

    add_box("Front_Yard_Parking_Apron", (113.0, 7.4), (56.0, 8.4, LOT_TOP + 0.02), -0.02, ter, mats["mat_ground_asphalt_street"])
    fstall: list[Box] = []
    xs = 86.7
    while xs <= 139.6:
        fstall.append(_rect_box(xs - 0.04, xs + 0.04, 4.8, 10.2, LOT_TOP, LINE_H))
        xs += 2.6
    add_batched_boxes("Front_Yard_Stall_Lines", fstall, ter, mats["mat_line_yellow"])

    cx0, cx1, cy0, cy1 = rect_of("canteen_patio")
    add_box("Canteen_Patio_Tile", ((cx0 + cx1) / 2, (cy0 + cy1) / 2), (cx1 - cx0, cy1 - cy0, PLAZA_TOP + 0.1), -0.10, ter, mats["mat_ground_canteen_patio"])
    lx0, lx1, ly0, ly1 = rect_of("library_car_plaza")
    add_box("Library_Car_Plaza", ((lx0 + lx1) / 2, (ly0 + ly1) / 2), (lx1 - lx0, ly1 - ly0, PLAZA_TOP + 0.1), -0.10, ter, mats["mat_ground_sidewalk"])
    plaza_lines: list[Box] = []
    xs = 42.0
    while xs <= 58.0:
        plaza_lines.append(_rect_box(xs - 0.04, xs + 0.04, 151.8, 157.0, PLAZA_TOP, LINE_H))
        xs += 2.6
    add_batched_boxes("Library_Plaza_Stall_Lines", plaza_lines, ter, mats["mat_court_line_white"])
    tx0, tx1, ty0, ty1 = rect_of("thth_flag_courtyard")
    add_box("THTH_Flag_Courtyard", ((tx0 + tx1) / 2, (ty0 + ty1) / 2), (tx1 - tx0, ty1 - ty0, PLAZA_TOP + 0.1), -0.10, ter, mats["mat_ground_sanh_b_marble"])

    mx0, mx1, my0, my1 = rect_of("san_m_blue_court")
    bx0, bx1, by0, by1 = mx0 + 1.5, mx1 - 1.5, my0 + 1.5, my1 - 1.5
    add_box("San_M_Blue_Court", ((bx0 + bx1) / 2, (by0 + by1) / 2), (bx1 - bx0, by1 - by0, LOT_TOP + 0.1), -0.10, ter, mats["mat_ground_court_blue"])
    ccx, ccy = (bx0 + bx1) / 2, (by0 + by1) / 2
    hw, hl = 7.5, 14.0
    cl: list[Box] = []
    cl += _rect_outline(ccx - hw, ccx + hw, ccy - hl, ccy + hl, 0.10, LOT_TOP)
    cl.append(_rect_box(ccx - hw, ccx + hw, ccy - 0.05, ccy + 0.05, LOT_TOP, LINE_H))
    cl += _arc_boxes(ccx, ccy, 1.8, 0, 360, 0.10, LOT_TOP, 32)
    for sgn in (-1, 1):
        by_line = ccy + sgn * hl
        key_far = by_line - sgn * 5.8
        cl += _rect_outline(ccx - 2.45, ccx + 2.45, min(by_line, key_far), max(by_line, key_far), 0.10, LOT_TOP)
        cl += _arc_boxes(ccx, key_far, 1.8, 0 if sgn < 0 else 180, 180 if sgn < 0 else 360, 0.10, LOT_TOP, 20)
        hoop_y = by_line - sgn * 1.575
        a_lim = math.degrees(math.acos(min(1.0, (hw - 0.9) / 6.75)))
        arc_start, arc_end = (a_lim, 180 - a_lim) if sgn < 0 else (180 + a_lim, 360 - a_lim)
        cl += _arc_boxes(ccx, hoop_y, 6.75, arc_start, arc_end, 0.10, LOT_TOP, 36)
        y_tip = hoop_y + 6.75 * math.sin(math.radians(a_lim)) * (1 if sgn < 0 else -1)
        for side in (-1, 1):
            x_line = ccx + side * (hw - 0.9)
            cl.append(_rect_box(x_line - 0.05, x_line + 0.05, min(by_line, y_tip), max(by_line, y_tip), LOT_TOP, LINE_H))
    add_batched_boxes("San_M_Court_White_Lines", cl, ter, mats["mat_court_line_white"])

    gs = ctx["blockHNorthGrassStrip"]
    add_box("BlockH_North_Grass_Strip", ((gs["xMin"] + gs["xMax"]) / 2, (gs["yMin"] + gs["yMax"]) / 2),
            (gs["xMax"] - gs["xMin"], gs["yMax"] - gs["yMin"], 0.08), -0.03, ter, mats["mat_ground_grass"])
    steps = [((gs["xMin"] + 2.0 + 2.2 * k, 179.3 + 0.35 * math.sin(k * 0.9), 0.065), (0.9, 0.55, 0.03), (0.0, 0.0, 6.0 * k)) for k in range(19)]
    add_batched_boxes("BlockH_Stepping_Stones", steps, ter, mats["mat_stone_bench"])

    pk = ctx["westPocketPark"]
    pcx, pcy = (pk["xMin"] + pk["xMax"]) / 2, (pk["yMin"] + pk["yMax"]) / 2
    add_box("West_Pocket_Park_Grass", (pcx, pcy), (pk["xMax"] - pk["xMin"], pk["yMax"] - pk["yMin"], 0.10), -0.04, ter, mats["mat_ground_grass"])
    curb = [
        _rect_box(pk["xMin"] - 0.15, pk["xMax"] + 0.15, pk["yMin"] - 0.15, pk["yMin"], 0.0, 0.22),
        _rect_box(pk["xMin"] - 0.15, pk["xMax"] + 0.15, pk["yMax"], pk["yMax"] + 0.15, 0.0, 0.22),
        _rect_box(pk["xMin"] - 0.15, pk["xMin"], pk["yMin"], pk["yMax"], 0.0, 0.22),
        _rect_box(pk["xMax"], pk["xMax"] + 0.15, pk["yMin"], pk["yMax"], 0.0, 0.22),
    ]
    add_batched_boxes("West_Pocket_Park_Concrete_Curb", curb, ter, mats["mat_wall_cool_concrete"])


def _street_rails_and_pits(spec: dict[str, Any], props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    lm = spec["landmarksAndTrees"]
    tree_xs = lm["street_oil_trees_x"]
    rail_y = -3.9
    gaps = [(2.5, 17.8), (71.0, 79.5)] + [(tx - 0.8, tx + 0.8) for tx in tree_xs]
    posts: list[Box] = []
    bars: list[Box] = []
    x = -28.0
    step = 2.4
    while x < 176.0 - step:
        x1 = x + step
        if not any(g0 < x1 and x < g1 for g0, g1 in gaps):
            posts.append(((x, rail_y, SIDEWALK_TOP + 0.5), (0.07, 0.07, 1.0), (0.0, 0.0, 0.0)))
            posts.append(((x1, rail_y, SIDEWALK_TOP + 0.5), (0.07, 0.07, 1.0), (0.0, 0.0, 0.0)))
            for zr in (0.95, 0.55):
                bars.append((((x + x1) / 2, rail_y, SIDEWALK_TOP + zr), (step, 0.05, 0.05), (0.0, 0.0, 0.0)))
        x = x1
    add_batched_boxes("Street_Safety_Rail_Posts", posts, props, mats["mat_metal_iron_black"])
    add_batched_boxes("Street_Safety_Rail_Bars", bars, props, mats["mat_metal_iron_black"])
    pit_boxes: list[Box] = []
    for tx in tree_xs:
        ty = -3.75
        for dx, dy, sx, sy in ((0, 0.65, 1.4, 0.12), (0, -0.65, 1.4, 0.12), (0.65, 0, 0.12, 1.4), (-0.65, 0, 0.12, 1.4)):
            pit_boxes.append(((tx + dx, ty + dy, SIDEWALK_TOP + 0.05), (sx, sy, 0.10), (0.0, 0.0, 0.0)))
    add_batched_boxes("Street_Tree_Pit_Concrete_Frames", pit_boxes, props, mats["mat_wall_cool_concrete"])
    dirt = [((tx, -3.75, SIDEWALK_TOP + 0.01), (1.2, 1.2, 0.02), (0.0, 0.0, 0.0)) for tx in tree_xs]
    add_batched_boxes("Street_Tree_Pit_Soil", dirt, props, mats["mat_bark_trunk"])


def _trees(spec: dict[str, Any], props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    lm = spec["landmarksAndTrees"]
    bark, fol = mats["mat_bark_trunk"], mats["mat_foliage_canopy"]
    for i, tx in enumerate(lm["street_oil_trees_x"]):
        add_botanical_tree(f"OilTree_280ADV_{i:02d}", (tx, lm["street_oil_trees_y"]), 0.30, 3.6 + 0.25 * (i % 3), 12.0 + 0.6 * (i % 4), props, bark, fol, seed=i)
    for i, xy in enumerate(lm["west_pocket_park_trees_xy"]):
        add_botanical_tree(f"ParkTree_West_{i:02d}", tuple(xy), 0.22, 2.7, 8.5 + 0.5 * (i % 2), props, bark, fol, seed=10 + i)
    for i, xy in enumerate(lm["central_parking_trees_xy"]):
        add_botanical_tree(f"ShadeTree_CentralParking_{i:02d}", tuple(xy), 0.26, 3.4, 9.5, props, bark, fol, seed=20 + i)
    for i, xy in enumerate(lm["front_royal_palms_xy"]):
        add_royal_palm(f"RoyalPalm_Front_{i:02d}", tuple(xy), 13.0 + 0.4 * (i % 2), props, bark, fol)
    for i, xy in enumerate(lm["north_block_a_palms_xy"]):
        add_royal_palm(f"RoyalPalm_BlockA_North_{i:02d}", tuple(xy), 12.0 + 0.5 * (i % 3), props, bark, fol)


def _vehicles(props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    bodies = [mats["mat_car_sedan_silver"], mats["mat_car_sedan_dark"], mats["mat_car_sedan_silver"], mats["mat_motorbike_blue"]]
    glass, black = mats["mat_glass_dark_curtain"], mats["mat_metal_iron_black"]
    front_slots = [(88.0 + 2.6 * k) for k in (0, 1, 4, 7, 11, 15)]
    for i, sx in enumerate(front_slots):
        add_sedan_car(f"Sedan_FrontYard_{i:02d}", (sx + 1.3, 7.5), 90.0, props, bodies[i % 4], glass, black)
    for i, (x, y) in enumerate(((46.0, 154.4), (51.2, 154.4))):
        add_sedan_car(f"Sedan_LibraryPlaza_{i:02d}", (x, y), 90.0, props, bodies[(i + 1) % 4], glass, black)

    bike_bodies = [mats["mat_motorbike_blue"], mats["mat_motorbike_red"], mats["mat_car_sedan_dark"], mats["mat_car_sedan_silver"]]
    n = 0
    for yr in (45.0, 49.0, 55.0, 59.0, 65.0):
        xs = 24.6
        k = 0
        while xs <= 95.0:
            if abs(xs - 20.5) > 3.0 and abs(xs - 98.5) > 3.0 and (k % 7 != 3):
                add_motorbike(f"Moto_Central_{n:03d}", (xs, yr), 90.0, props, bike_bodies[(n + k) % 4], black)
                n += 1
            xs += 1.2
            k += 1
    y = 69.0
    while y < 105.0:
        if int(y) % 5 != 0:
            add_motorbike(f"Moto_WestLane_{n:03d}", (15.2, y), 90.0, props, bike_bodies[n % 4], black)
            n += 1
        y += 1.1


def _furniture(spec: dict[str, Any], props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    black = mats["mat_metal_iron_black"]
    poles: list[Box] = []
    arms: list[Box] = []
    globes: list[tuple[float, float, float]] = []
    lamp_pts: list[tuple[float, float, float]] = []
    lamp_pts += [(x, -1.2, 0.0) for x in (22.0, 32.0, 45.0, 56.0, 66.0, 86.0, 98.0, 118.0, 134.0, 150.0, 166.0)]
    lamp_pts += [(x, 12.0, 0.0) for x in (92.0, 108.0, 124.0, 138.0)]
    lamp_pts += [(12.8, 25.0, 0.0), (12.8, 40.0, 0.0), (5.5, 75.0, 0.0), (5.5, 95.0, 0.0)]
    lamp_pts += [(x, 43.8, 0.0) for x in (36.0, 60.0, 84.0)] + [(x, 66.4, 0.0) for x in (36.0, 60.0, 84.0)]
    for x, y, _ in lamp_pts:
        poles.append(((x, y, SIDEWALK_TOP + 2.6), (0.16, 0.16, 5.2), (0.0, 0.0, 0.0)))
        poles.append(((x, y, 0.35), (0.34, 0.34, 0.5), (0.0, 0.0, 0.0)))
        arms.append(((x, y, SIDEWALK_TOP + 5.15), (1.5, 0.08, 0.08), (0.0, 0.0, 0.0)))
        for s in (-0.7, 0.7):
            globes.append((x + s, y, SIDEWALK_TOP + 5.4))
    add_batched_boxes("Street_Lamp_Poles", poles, props, black)
    add_batched_boxes("Street_Lamp_Arms", arms, props, black)
    _spheres("Street_Lamp_Globes", globes, 0.26, props, mats["mat_lamp_globe"])

    benches: list[Box] = []
    for y in (20.0, 29.0, 38.0):
        benches.append(((4.9, y, 0.25), (0.5, 1.7, 0.1), (0.0, 0.0, 0.0)))
        benches.append(((4.9, y - 0.65, 0.12), (0.5, 0.15, 0.24), (0.0, 0.0, 0.0)))
        benches.append(((4.9, y + 0.65, 0.12), (0.5, 0.15, 0.24), (0.0, 0.0, 0.0)))
        benches.append(((5.18, y, 0.5), (0.1, 1.7, 0.4), (0.0, 0.0, 0.0)))
    add_batched_boxes("West_Pocket_Park_VNPT_Stone_Benches", benches, props, mats["mat_stone_bench"])
    for i, (x, y) in enumerate(((5.4, 15.2), (5.4, 43.8), (4.9, 33.5))):
        add_cylinder(f"Pocket_Park_TrashBin_{i}", (x, y), 0.26, 0.0, 0.85, 12, props, mats["mat_roof_steel_green"])


def _west_canopy_and_pergola(props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    metal = mats["mat_metal_iron_black"]
    poly_cyan = mats["mat_canopy_poly_cyan"]
    wood = mats["mat_wood_pergola_redbrown"]
    vines = mats["mat_vine_foliage"]

    # 1. Continuous curved cyan/teal polycarbonate arched bike-parking canopy along West boundary wall (Y=48..104)
    y0, y1 = 48.0, 104.0
    x_west, x_east = 0.55, 4.55
    xc = (x_west + x_east) * 0.5
    half_span = (x_east - x_west) * 0.5
    z_eave = 2.85
    arch_rise = 0.72
    posts: list[Box] = []
    beams: list[Box] = []
    y = y0
    while y <= y1 + 0.05:
        for xp in (x_west, x_east):
            posts.append(((xp, y, z_eave * 0.5), (0.10, 0.10, z_eave), (0.0, 0.0, 0.0)))
        beams.append(((xc, y, z_eave), (x_east - x_west, 0.07, 0.07), (0.0, 0.0, 0.0)))
        y += 4.0
    for xp in (x_west, x_east):
        beams.append(((xp, (y0 + y1) * 0.5, z_eave), (0.08, y1 - y0, 0.09), (0.0, 0.0, 0.0)))
    add_batched_boxes("West_BikeCanopy_Steel_Posts", posts, props, metal)
    add_batched_boxes("West_BikeCanopy_Steel_Frame", beams, props, metal)

    # Arched polycarbonate shell (6 chord panels across the vault)
    arch_panels: list[Box] = []
    n_seg = 6
    for i in range(n_seg):
        a0 = math.pi * i / n_seg
        a1 = math.pi * (i + 1) / n_seg
        px0, pz0 = xc - half_span * math.cos(a0), z_eave + arch_rise * math.sin(a0)
        px1, pz1 = xc - half_span * math.cos(a1), z_eave + arch_rise * math.sin(a1)
        seg_w = math.hypot(px1 - px0, pz1 - pz0) + 0.03
        tilt_y = -math.degrees(math.atan2(pz1 - pz0, px1 - px0))
        arch_panels.append((((px0 + px1) * 0.5, (y0 + y1) * 0.5, (pz0 + pz1) * 0.5), (seg_w, y1 - y0, 0.05), (0.0, tilt_y, 0.0)))
    add_batched_boxes("West_BikeCanopy_Polycarbonate_Arch", arch_panels, props, poly_cyan)

    # Draped green climbing vines along West canopy eave
    vine_curtains: list[Box] = []
    yv = y0 + 1.5
    k = 0
    while yv < y1 - 1.0:
        drop = 0.75 + 0.35 * (k % 3)
        vine_curtains.append(((x_east + 0.08, yv, z_eave - drop * 0.45), (0.14, 1.35, drop), (0.0, 0.0, 0.0)))
        vine_curtains.append(((xc + 0.4, yv, z_eave + arch_rise + 0.06), (1.6, 1.5, 0.16), (0.0, 0.0, 0.0)))
        yv += 2.6
        k += 1
    add_batched_boxes("West_BikeCanopy_Vines", vine_curtains, props, vines)

    # 2. Reddish-brown wooden vine-draped pergola ("Ngo Giao Thuong") along West edge of A-B parking yard (Y=51.5..66.5)
    py0, py1 = 51.5, 66.5
    px0, px1 = 14.5, 18.3
    pxc = (px0 + px1) * 0.5
    pz_top = 3.05
    p_posts: list[Box] = []
    p_rafters: list[Box] = []
    y = py0
    while y <= py1 + 0.05:
        for xp in (px0, px1):
            p_posts.append(((xp, y, pz_top * 0.5), (0.16, 0.16, pz_top), (0.0, 0.0, 0.0)))
        y += 3.0
    for xp in (px0, px1):
        p_rafters.append(((xp, (py0 + py1) * 0.5, pz_top), (0.14, py1 - py0 + 0.6, 0.18), (0.0, 0.0, 0.0)))
    yr = py0 - 0.2
    while yr <= py1 + 0.25:
        p_rafters.append(((pxc, yr, pz_top + 0.12), (px1 - px0 + 0.7, 0.09, 0.14), (0.0, 0.0, 0.0)))
        yr += 0.85
    add_batched_boxes("NgoGiaoThuong_Pergola_Posts", p_posts, props, wood)
    add_batched_boxes("NgoGiaoThuong_Pergola_Rafters", p_rafters, props, wood)

    p_vines: list[Box] = []
    yv = py0 + 0.8
    k = 0
    while yv < py1 - 0.5:
        p_vines.append(((pxc, yv, pz_top + 0.26), (px1 - px0 + 0.4, 1.3, 0.24), (0.0, 0.0, 0.0)))
        drop = 0.65 + 0.30 * (k % 3)
        p_vines.append(((px1 + 0.10, yv, pz_top - drop * 0.5), (0.14, 0.9, drop), (0.0, 0.0, 0.0)))
        yv += 1.65
        k += 1
    add_batched_boxes("NgoGiaoThuong_Pergola_Vines", p_vines, props, vines)


def build(spec: dict[str, Any], buildings: Any, cols: dict[str, bpy.types.Collection], mats: dict[str, bpy.types.Material]) -> None:
    ter = cols["00_Terrain_Roads_Context"]
    props = cols["07_Trees_Props_Perimeter"]
    _terrain(spec, ter, mats)
    _street_rails_and_pits(spec, props, mats)
    _trees(spec, props, mats)
    _vehicles(props, mats)
    _furniture(spec, props, mats)
    _west_canopy_and_pergola(props, mats)
