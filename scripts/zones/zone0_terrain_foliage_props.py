#!/usr/bin/env python3
"""Zone 0: campus ground, streets, paved yards, green pockets, botanical trees, vehicles and street furniture."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy

from lib_arch import (
    add_batched_boxes,
    add_box,
    add_cylinder,
    add_extruded_polygon,
    add_uv_quad,
    link_mesh_obj,
)
from lib_assets import AssetLibrary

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
    for idx, (a, b) in enumerate(zip(poly[:-1], poly[1:])):
        bx = _seg_box(a, b, width, z0, h + idx * 0.0008, extend=width * 0.45)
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


def _arrow_boxes(cx: float, cy: float, direction: float, z0: float) -> list[Box]:
    """Build a crisp painted road directional arrow (direction: +1 for +X, -1 for -X)."""
    d = 1.0 if direction >= 0 else -1.0
    out: list[Box] = [
        _rect_box(cx - 1.35, cx + 1.35, cy - 0.11, cy + 0.11, z0, LINE_H),
    ]
    tip_x = cx + d * 1.45
    for sgn in (-1.0, 1.0):
        p0 = (tip_x, cy)
        p1 = (tip_x - d * 0.95, cy + sgn * 0.55)
        bx = _seg_box(p0, p1, 0.22, z0, LINE_H, extend=0.06)
        if bx:
            out.append(bx)
    return out


def _drain_grate_boxes(cx: float, cy: float, z0: float, yaw_deg: float = 0.0) -> tuple[list[Box], list[Box]]:
    """Return (frame_boxes, grate_slat_boxes) for a recessed cast-iron storm drain grate."""
    frames: list[Box] = [
        ((cx, cy, z0 + 0.006), (0.76, 0.46, 0.012), (0.0, 0.0, yaw_deg)),
    ]
    slats: list[Box] = []
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    for k in range(-3, 4):
        off = k * 0.095
        slats.append(((cx + ux * off, cy + uy * off, z0 + 0.014), (0.04, 0.36, 0.008), (0.0, 0.0, yaw_deg)))
    return frames, slats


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
    curb_h = ctx["saigonCurbHeightM"]
    red: list[Box] = []
    white: list[Box] = []
    x = sw["xMin"]
    i = 0
    while x < sw["xMax"] - 0.1:
        seg = ((x + 0.75, curb_y, curb_h * 0.5), (1.46, 0.30, curb_h), (0.0, 0.0, 0.0))
        (red if i % 2 == 0 else white).append(seg)
        x += 1.5
        i += 1
    add_batched_boxes("Saigon_Curb_Red", red, ter, mats["mat_ground_curb_redwhite"])
    add_batched_boxes("Saigon_Curb_White", white, ter, mats["mat_pillar_white"])

    # Recessed cast-iron storm drain grates along 280 ADV curb gutter every ~16 m
    drain_frames: list[Box] = []
    drain_slats: list[Box] = []
    xd = sw["xMin"] + 8.0
    while xd < sw["xMax"] - 6.0:
        if not (2.5 <= xd <= 18.0 or 70.0 <= xd <= 80.5):
            fr, sl = _drain_grate_boxes(xd, curb_y - 0.38, 0.002, 0.0)
            drain_frames.extend(fr)
            drain_slats.extend(sl)
        xd += 16.0

    # Yellow no-parking curb stripe along 280 ADV street gutter
    no_park: list[Box] = []
    for xa, xb in ((sw["xMin"], 2.2), (18.2, 69.8), (80.8, sw["xMax"])):
        if xb > xa + 1.0:
            no_park.append(_rect_box(xa, xb, curb_y - 0.28, curb_y - 0.14, 0.008, 0.010))
    add_batched_boxes("Road_NoParking_Yellow_280ADV", no_park, ter, mats["mat_line_yellow"])

    # Road lane dividers, double centerline, zebra crosswalks, stop bars, and directional arrows on 280 ADV
    z_mark = 0.008
    lines: list[Box] = []
    y_lane = [st["yMax"] - 3.575 * k for k in (1, 2, 3)]
    for k in (0, 2):
        for seg in _dashed((st["xMin"], y_lane[k]), (st["xMax"], y_lane[k]), 3.0, 4.0, 0.15, z_mark, skip_x=(3.0, 11.0)):
            mx = seg[0][0]
            if not (70.5 <= mx <= 79.0):
                lines.append(seg)
    for off in (-0.13, 0.13):
        for xa, xb in ((st["xMin"], 3.0), (11.0, 70.5), (79.0, st["xMax"])):
            lines.append(_rect_box(xa, xb, y_lane[1] + off - 0.05, y_lane[1] + off + 0.05, z_mark, LINE_H))

    # Stop bars before Gate 2 and Gate 1 crosswalks
    lines.append(_rect_box(1.8, 2.25, -14.2, y_lane[1] - 0.3, z_mark, LINE_H))
    lines.append(_rect_box(11.6, 12.05, y_lane[1] + 0.3, -4.8, z_mark, LINE_H))
    lines.append(_rect_box(69.4, 69.85, -14.2, y_lane[1] - 0.3, z_mark, LINE_H))
    lines.append(_rect_box(79.6, 80.05, y_lane[1] + 0.3, -4.8, z_mark, LINE_H))

    # Directional lane arrows along 280 ADV
    for ax in (-12.0, 28.0, 52.0, 96.0, 132.0, 162.0):
        lines.extend(_arrow_boxes(ax, y_lane[0] + 1.65, -1.0, z_mark))
        lines.extend(_arrow_boxes(ax, y_lane[2] - 1.65, 1.0, z_mark))

    zebra: list[Box] = []
    for x_start, x_end in ((3.7, 10.4), (71.3, 78.0)):
        xz = x_start
        while xz < x_end:
            zebra.append(_rect_box(xz - 0.25, xz + 0.25, -14.0, -5.0, z_mark, LINE_H))
            xz += 1.0
    add_batched_boxes("Road_Lane_Lines_280ADV", lines, ter, mats["mat_court_line_white"])
    add_batched_boxes("Zebra_Crosswalk_280ADV", zebra, ter, mats["mat_court_line_white"])

    # Tactile yellow warning strip along 280 ADV sidewalk (in 00_Terrain_Roads_Context)
    tactile: list[Box] = []
    for xa, xb in ((sw["xMin"] + 1.0, 2.0), (18.4, 69.6), (81.0, sw["xMax"] - 1.0)):
        if xb > xa + 1.0:
            tactile.append(_rect_box(xa, xb, -2.25, -1.95, SIDEWALK_TOP + 0.008, 0.008))
    add_batched_boxes("Sidewalk_280ADV_Tactile_Yellow", tactile, ter, mats["mat_line_yellow"])

    # Saigon sidewalk utility boxes, bollards, and bus-stop shelter (in 00_Terrain_Roads_Context)
    util_boxes: list[Box] = []
    for ux in (26.5, 63.5, 112.0, 154.0):
        util_boxes.append(((ux, -0.65, SIDEWALK_TOP + 0.10), (0.95, 0.55, 0.20), (0.0, 0.0, 0.0)))
        util_boxes.append(((ux, -0.65, SIDEWALK_TOP + 0.72), (0.82, 0.44, 1.05), (0.0, 0.0, 0.0)))
    add_batched_boxes("Sidewalk_280ADV_UtilityBoxes", util_boxes, ter, mats["mat_wall_cool_concrete"])

    bollards_blk: list[Box] = []
    bollards_yel: list[Box] = []
    for bx in (2.1, 18.1, 69.6, 80.8):
        for by in (-3.35, -2.35):
            bollards_blk.append(((bx, by, SIDEWALK_TOP + 0.36), (0.11, 0.11, 0.72), (0.0, 0.0, 0.0)))
            bollards_yel.append(((bx, by, SIDEWALK_TOP + 0.58), (0.125, 0.125, 0.14), (0.0, 0.0, 0.0)))
    add_batched_boxes("Sidewalk_280ADV_Bollards_Black", bollards_blk, ter, mats["mat_metal_iron_black"])
    add_batched_boxes("Sidewalk_280ADV_Bollards_Yellow", bollards_yel, ter, mats["mat_line_yellow"])

    # Sleek Saigon bus-stop shelter outside fence at X = 38.0..44.0, Y = -2.6..-1.1
    bs_x0, bs_x1 = 38.0, 44.0
    bs_xc = (bs_x0 + bs_x1) * 0.5
    bs_frame: list[Box] = [
        ((bs_x0 + 0.25, -1.25, SIDEWALK_TOP + 1.25), (0.09, 0.09, 2.50), (0.0, 0.0, 0.0)),
        ((bs_xc, -1.25, SIDEWALK_TOP + 1.25), (0.09, 0.09, 2.50), (0.0, 0.0, 0.0)),
        ((bs_x1 - 0.25, -1.25, SIDEWALK_TOP + 1.25), (0.09, 0.09, 2.50), (0.0, 0.0, 0.0)),
        ((bs_xc, -1.25, SIDEWALK_TOP + 2.48), (6.0, 0.10, 0.10), (0.0, 0.0, 0.0)),
        ((bs_x0 + 0.25, -1.95, SIDEWALK_TOP + 2.52), (0.08, 1.55, 0.08), (0.0, 0.0, 0.0)),
        ((bs_xc, -1.95, SIDEWALK_TOP + 2.52), (0.08, 1.55, 0.08), (0.0, 0.0, 0.0)),
        ((bs_x1 - 0.25, -1.95, SIDEWALK_TOP + 2.52), (0.08, 1.55, 0.08), (0.0, 0.0, 0.0)),
        ((bs_xc, -1.52, SIDEWALK_TOP + 0.44), (3.8, 0.42, 0.06), (0.0, 0.0, 0.0)),
        ((bs_xc - 1.5, -1.52, SIDEWALK_TOP + 0.22), (0.07, 0.36, 0.44), (0.0, 0.0, 0.0)),
        ((bs_xc + 1.5, -1.52, SIDEWALK_TOP + 0.22), (0.07, 0.36, 0.44), (0.0, 0.0, 0.0)),
    ]
    add_batched_boxes("BusStop_280ADV_Frame", bs_frame, ter, mats["mat_metal_iron_black"])
    add_box("BusStop_280ADV_Canopy", (bs_xc, -1.95), (6.2, 1.75, 0.06), SIDEWALK_TOP + 2.56, ter, mats["mat_canopy_poly_cyan"])
    add_box("BusStop_280ADV_BackPanel", (bs_xc, -1.18), (5.5, 0.05, 1.85), SIDEWALK_TOP + 0.40, ter, mats["mat_glass_canopy"])
    add_box("BusStop_280ADV_RouteBoard", (bs_x1 - 0.15, -1.90), (0.12, 1.10, 1.65), SIDEWALK_TOP + 0.45, ter, mats["mat_sign_red_header"])

    nv = ctx["nguyenVanCuStreet"]
    add_box("Street_221_NguyenVanCu_East", ((nv["xMin"] + nv["xMax"]) / 2, (nv["yMin"] + nv["yMax"]) / 2),
            (nv["xMax"] - nv["xMin"], nv["yMax"] - nv["yMin"], 0.1), -0.10, ter, mats["mat_ground_asphalt_street"])
    mid = (nv["xMin"] + nv["xMax"]) / 2
    add_batched_boxes("Road_Lane_Lines_221NVC", _dashed((mid, nv["yMin"]), (mid, nv["yMax"]), 3.0, 4.0, 0.15, z_mark),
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
    for r_idx, (nm, (pl, w)) in enumerate(roads.items()):
        add_batched_boxes(nm, _polyline_boxes(pl, w, 0.0, ROAD_TOP + r_idx * 0.004), ter, mats["mat_ground_asphalt_street"])
    centre: list[Box] = []
    for pl in (ew108, west_spine, north):
        for a, b in zip(pl[:-1], pl[1:]):
            if math.hypot(b[0] - a[0], b[1] - a[1]) > 6.0:
                centre += _dashed(a, b, 2.0, 3.0, 0.12, ROAD_TOP + 0.032)
    add_batched_boxes("Road_Centre_Dashes", centre, ter, mats["mat_court_line_white"])

    # Internal driveway concrete curbs & storm drain grates along Road_EastWest_Y108
    int_curbs: list[Box] = []
    for y_off in (-3.08, 3.08):
        int_curbs.append(_rect_box(8.0, 71.0, 108.4 + y_off - 0.08, 108.4 + y_off + 0.08, 0.0, 0.12))
        int_curbs.append(_rect_box(79.0, 173.0, 107.2 + y_off - 0.08, 107.2 + y_off + 0.08, 0.0, 0.12))
    add_batched_boxes("Internal_Driveway_Curbs", int_curbs, ter, mats["mat_wall_cool_concrete"])
    for xd in (18.0, 36.0, 54.0, 92.0, 112.0, 132.0, 152.0):
        y_g = 105.6 if xd < 75.0 else 104.5
        fr, sl = _drain_grate_boxes(xd, y_g, ROAD_TOP + 0.012, 0.0)
        drain_frames.extend(fr)
        drain_slats.extend(sl)

    zones = {z["id"]: z for z in spec["outdoorZones"]}

    def rect_of(zid: str) -> tuple[float, float, float, float]:
        z = zones[zid]
        return z["x"], z["x"] + z["w"], z["y"], z["y"] + z["h"]

    px0, px1, py0, py1 = rect_of("parking_central_west")
    add_box("Parking_Central_Lot", ((px0 + px1) / 2, (py0 + py1) / 2), (px1 - px0, py1 - py0, LOT_TOP + 0.02), -0.02, ter, mats["mat_ground_asphalt_street"])
    # Informal West-half motorbike bay guide lines only (X <= 54.5m); East half toward Block C stays a clean open paved plaza
    z_lot_mark = LOT_TOP + 0.008
    stalls: list[Box] = [
        _rect_box(23.5, 54.5, 43.95, 44.07, z_lot_mark, LINE_H),
        _rect_box(23.5, 54.5, 52.85, 52.97, z_lot_mark, LINE_H),
        _rect_box(23.5, 54.5, 65.75, 65.87, z_lot_mark, LINE_H),
        _rect_box(54.44, 54.56, 44.0, 65.8, z_lot_mark, LINE_H),
    ]
    for yr in (45.2, 59.5):
        xs = 25.0
        while xs <= 53.0:
            stalls.append(_rect_box(xs - 0.03, xs + 0.03, yr - 0.85, yr + 0.85, z_lot_mark, LINE_H))
            xs += 4.0
    add_batched_boxes("Parking_Central_Stall_Lines", stalls, ter, mats["mat_court_line_white"])
    for xd in (28.0, 42.0, 56.0):
        fr, sl = _drain_grate_boxes(xd, 43.55, LOT_TOP + 0.004, 0.0)
        drain_frames.extend(fr)
        drain_slats.extend(sl)

    add_box("Front_Yard_Parking_Apron", (113.0, 7.4), (56.0, 8.4, LOT_TOP + 0.02), -0.02, ter, mats["mat_ground_asphalt_street"])
    fstall: list[Box] = []
    wheel_stops: list[Box] = []
    xs = 86.7
    while xs <= 139.6:
        fstall.append(_rect_box(xs - 0.04, xs + 0.04, 4.8, 10.2, z_lot_mark, LINE_H))
        if xs + 2.6 <= 139.8:
            wheel_stops.append(((xs + 1.3, 9.75, LOT_TOP + 0.055), (1.65, 0.16, 0.11), (0.0, 0.0, 0.0)))
        xs += 2.6
    add_batched_boxes("Front_Yard_Stall_Lines", fstall, ter, mats["mat_line_yellow"])
    for xd in (94.0, 112.0, 130.0):
        fr, sl = _drain_grate_boxes(xd, 3.55, LOT_TOP + 0.004, 0.0)
        drain_frames.extend(fr)
        drain_slats.extend(sl)

    cx0, cx1, cy0, cy1 = rect_of("canteen_patio")
    add_box("Canteen_Patio_Tile", ((cx0 + cx1) / 2, (cy0 + cy1) / 2), (cx1 - cx0, cy1 - cy0, PLAZA_TOP + 0.1), -0.10, ter, mats["mat_ground_canteen_patio"])
    lx0, lx1, ly0, ly1 = rect_of("library_car_plaza")
    add_box("Library_Car_Plaza", ((lx0 + lx1) / 2, (ly0 + ly1) / 2), (lx1 - lx0, ly1 - ly0, PLAZA_TOP + 0.1), -0.10, ter, mats["mat_ground_sidewalk"])
    z_plaza_mark = PLAZA_TOP + 0.008
    plaza_lines: list[Box] = []
    xs = 42.0
    while xs <= 58.0:
        plaza_lines.append(_rect_box(xs - 0.04, xs + 0.04, 151.8, 157.0, z_plaza_mark, LINE_H))
        if xs + 2.6 <= 58.2:
            wheel_stops.append(((xs + 1.3, 156.6, PLAZA_TOP + 0.055), (1.65, 0.16, 0.11), (0.0, 0.0, 0.0)))
        xs += 2.6
    add_batched_boxes("Library_Plaza_Stall_Lines", plaza_lines, ter, mats["mat_court_line_white"])
    add_batched_boxes("Parking_Concrete_WheelStops", wheel_stops, ter, mats["mat_wall_cool_concrete"])
    add_batched_boxes("Storm_Drain_Frames", drain_frames, ter, mats["mat_wall_cool_concrete"])
    add_batched_boxes("Storm_Drain_CastIron_Grates", drain_slats, ter, mats["mat_metal_iron_black"])

    tx0, tx1, ty0, ty1 = rect_of("thth_flag_courtyard")
    add_box("THTH_Flag_Courtyard", ((tx0 + tx1) / 2, (ty0 + ty1) / 2), (tx1 - tx0, ty1 - ty0, PLAZA_TOP + 0.1), -0.10, ter, mats["mat_ground_sanh_b_marble"])

    mx0, mx1, my0, my1 = rect_of("san_m_blue_court")
    bx0, bx1, by0, by1 = mx0 + 1.5, mx1 - 1.5, my0 + 1.5, my1 - 1.5
    add_box("San_M_Blue_Court", ((bx0 + bx1) / 2, (by0 + by1) / 2), (bx1 - bx0, by1 - by0, LOT_TOP + 0.1), -0.10, ter, mats["mat_ground_court_blue"])
    ccx, ccy = (bx0 + bx1) / 2, (by0 + by1) / 2
    hw, hl = 7.5, 14.0
    cl: list[Box] = []
    cl += _rect_outline(ccx - hw, ccx + hw, ccy - hl, ccy + hl, 0.10, z_lot_mark)
    cl.append(_rect_box(ccx - hw, ccx + hw, ccy - 0.05, ccy + 0.05, z_lot_mark, LINE_H))
    cl += _arc_boxes(ccx, ccy, 1.8, 0, 360, 0.10, z_lot_mark, 32)
    for sgn in (-1, 1):
        by_line = ccy + sgn * hl
        key_far = by_line - sgn * 5.8
        cl += _rect_outline(ccx - 2.45, ccx + 2.45, min(by_line, key_far), max(by_line, key_far), 0.10, z_lot_mark)
        cl += _arc_boxes(ccx, key_far, 1.8, 0 if sgn < 0 else 180, 180 if sgn < 0 else 360, 0.10, z_lot_mark, 20)
        hoop_y = by_line - sgn * 1.575
        a_lim = math.degrees(math.acos(min(1.0, (hw - 0.9) / 6.75)))
        arc_start, arc_end = (a_lim, 180 - a_lim) if sgn < 0 else (180 + a_lim, 360 - a_lim)
        cl += _arc_boxes(ccx, hoop_y, 6.75, arc_start, arc_end, 0.10, z_lot_mark, 36)
        y_tip = hoop_y + 6.75 * math.sin(math.radians(a_lim)) * (1 if sgn < 0 else -1)
        for side in (-1, 1):
            x_line = ccx + side * (hw - 0.9)
            cl.append(_rect_box(x_line - 0.05, x_line + 0.05, min(by_line, y_tip), max(by_line, y_tip), z_lot_mark, LINE_H))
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
    x = -27.95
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


def _trees(spec: dict[str, Any], props: bpy.types.Collection, mats: dict[str, bpy.types.Material], assets: AssetLibrary) -> None:
    lm = spec["landmarksAndTrees"]
    tree_keys = ("botanical_tree_a", "botanical_tree_b", "botanical_tree_c")
    for i, tx in enumerate(lm["street_oil_trees_x"]):
        s = 1.05 + 0.08 * (i % 3)
        assets.place(tree_keys[i % 3], f"OilTree_280ADV_{i:02d}", (tx, lm["street_oil_trees_y"], SIDEWALK_TOP), (i * 53) % 360, props, (s, s, s))
    for i, xy in enumerate(lm["west_pocket_park_trees_xy"]):
        s = 0.90 + 0.10 * (i % 3)
        assets.place(tree_keys[(i + 1) % 3], f"ParkTree_West_{i:02d}", (xy[0], xy[1], 0.02), (i * 67) % 360, props, (s, s, s))
    for i, xy in enumerate(lm["central_parking_trees_xy"]):
        s = 0.95 + 0.09 * (i % 3)
        assets.place(tree_keys[(i + 2) % 3], f"ShadeTree_CentralParking_{i:02d}", (xy[0], xy[1], 0.02), (i * 41) % 360, props, (s, s, s))
    for i, xy in enumerate(lm["front_royal_palms_xy"]):
        s = 0.96 + 0.06 * (i % 3)
        assets.place("royal_palm_hq", f"RoyalPalm_Front_{i:02d}", (xy[0], xy[1], 0.02), (i * 37) % 360, props, (s, s, s))
    for i, xy in enumerate(lm["north_block_a_palms_xy"]):
        s = 0.92 + 0.08 * (i % 3)
        assets.place("royal_palm_hq", f"RoyalPalm_BlockA_North_{i:02d}", (xy[0], xy[1], 0.02), (i * 59) % 360, props, (s, s, s))

    bb = lm["baobab_tree"]
    bx, by = float(bb["center_xy"][0]), float(bb["center_xy"][1])
    pr = float(bb.get("planter_radius_m", 2.2))
    add_cylinder("HeroBaobab_PlanterCurb", (bx, by), pr, 0.0, 0.42, 24, props, mats["mat_wall_cool_concrete"])
    add_cylinder("HeroBaobab_PlanterSoil", (bx, by), pr - 0.16, 0.36, 0.44, 24, props, mats["mat_ground_grass"])
    assets.place("baobab_hero_tree", "HeroBaobab_1993_Tree", (bx, by, 0.38), 15.0, props, (1.05, 1.05, 1.05))
    pickets: list[Box] = []
    n_p = 28
    rf = pr + 0.10
    for k in range(n_p):
        a = 2.0 * math.pi * k / n_p
        px, py = bx + rf * math.cos(a), by + rf * math.sin(a)
        pickets.append(((px, py, 0.46), (0.04, 0.04, 0.92), (0.0, 0.0, math.degrees(a))))
        a_next = 2.0 * math.pi * (k + 1) / n_p
        nx, ny = bx + rf * math.cos(a_next), by + rf * math.sin(a_next)
        for zr in (0.28, 0.78):
            bx_seg = _seg_box((px, py), (nx, ny), 0.035, zr, 0.045, extend=0.02)
            if bx_seg:
                pickets.append(bx_seg)
    add_batched_boxes("HeroBaobab_WhitePicketFence", pickets, props, mats["mat_pillar_white"])
    add_box("HeroBaobab_PlaquePost", (bx, by + pr + 0.42), (0.08, 0.08, 1.15), 0.0, props, mats["mat_metal_iron_black"])
    if "mat_sign_baobab" in mats:
        add_uv_quad("HeroBaobab_PlaqueSign", (bx, by + pr + 0.48, 1.15), 1.45, 0.46, 180.0, props, mats["mat_sign_baobab"], double_sided=True)


def _vehicles(props: bpy.types.Collection, mats: dict[str, bpy.types.Material], assets: AssetLibrary) -> None:
    sedan_keys = ("sedan_white", "sedan_silver", "sedan_dark")
    front_slots = [88.0 + 2.6 * k for k in (0, 1, 4, 7, 11, 15)]
    for i, sx in enumerate(front_slots):
        assets.place(sedan_keys[i % 3], f"Sedan_FrontYard_{i:02d}", (sx + 1.3, 7.5, LOT_TOP), 90.0 if i % 2 == 0 else -90.0, props)
    for i, (x, y) in enumerate(((44.8, 154.4), (50.0, 154.4), (55.2, 154.4))):
        assets.place(sedan_keys[(i + 1) % 3], f"Sedan_LibraryPlaza_{i:02d}", (x, y, PLAZA_TOP), 0.0, props)

    moto_mix = [
        "motorbike_scooter_white",
        "motorbike_scooter_red",
        "motorbike_scooter_black",
        "motorbike_scooter_blue",
        "motorbike_scooter_cream",
        "motorbike_sport_grey",
        "motorbike_underbone_silver",
        "motorbike_underbone_silver",
    ]
    bike_mix = ["bicycle_blue", "bicycle_white"]

    # Organic, casual scattered motorbike clusters ONLY on the West half (X = 24.0..54.0m, Y = 44.5..65.0m).
    # No red steel barriers between rows, and East half (X >= 56.0m near Block C) stays 100% empty open plaza.
    rng = random.Random(2802026)
    obstacles_xy = [
        (20.5, 48.5, 2.8),  # West central shade tree S
        (20.5, 59.5, 2.8),  # West central shade tree N
        (26.5, 42.8, 1.8),  # South stone bench W
        (48.5, 42.8, 1.8),  # South stone bench C
        (36.0, 43.2, 1.8),  # South lamp
        (36.0, 67.2, 1.8),  # North lamp
    ]
    placed_motos: list[tuple[float, float, float]] = []

    def _moto_clear(cx: float, cy: float, yaw_deg: float) -> bool:
        if not (24.0 <= cx <= 54.0 and 44.5 <= cy <= 65.0):
            return False
        for ox, oy, rad in obstacles_xy:
            if math.hypot(cx - ox, cy - oy) < rad:
                return False
        yr = math.radians(yaw_deg)
        # Forward vector in local +Y rotated by yaw around +Z: (-sin(yaw), cos(yaw))
        fx, fy = -math.sin(yr) * 0.56, math.cos(yr) * 0.56
        pts_new = ((cx, cy), (cx + fx, cy + fy), (cx - fx, cy - fy))
        for px, py, pyaw in placed_motos:
            if math.hypot(cx - px, cy - py) < 1.25:
                return False
            pr = math.radians(pyaw)
            pfx, pfy = -math.sin(pr) * 0.56, math.cos(pr) * 0.56
            pts_old = ((px, py), (px + pfx, py + pfy), (px - pfx, py - pfy))
            for ax, ay in pts_new:
                for bx, by in pts_old:
                    if math.hypot(ax - bx, ay - by) < 0.92:
                        return False
        return True

    # Loose organic pockets leaving natural walkways & empty breathing patches between clusters
    west_clusters: list[tuple[tuple[float, float], tuple[float, float], int, tuple[float, ...], float]] = [
        # (x_range, y_range, target_count, base_yaws_deg, yaw_spread_deg)
        ((24.4, 35.2), (44.8, 50.6), 11, (0.0, 0.0, 180.0, 32.0, -28.0), 22.0),
        ((24.4, 34.8), (57.6, 64.6), 10, (180.0, 180.0, 0.0, -35.0, 28.0), 24.0),
        ((25.2, 33.4), (51.8, 56.2), 5, (28.0, -32.0, 165.0, 12.0), 20.0),
        ((39.4, 53.2), (44.8, 50.8), 10, (0.0, 180.0, 0.0, -34.0, 38.0), 24.0),
        ((38.4, 48.8), (58.0, 64.6), 8, (180.0, 0.0, 180.0, 90.0, -32.0), 22.0),
        ((43.2, 53.0), (52.6, 57.2), 4, (-38.0, 152.0, 24.0, -144.0), 18.0),
    ]
    moto_idx = 0
    for (xa, xb), (ya, yb), target_n, base_yaws, spread in west_clusters:
        placed_in_cluster = 0
        for _ in range(target_n * 45):
            if placed_in_cluster >= target_n:
                break
            cx = rng.uniform(xa, xb)
            cy = rng.uniform(ya, yb)
            yaw = base_yaws[rng.randrange(len(base_yaws))] + rng.uniform(-spread, spread)
            if _moto_clear(cx, cy, yaw):
                key = moto_mix[rng.randrange(len(moto_mix))]
                assets.place(key, f"Moto_Central_W_{moto_idx:02d}", (cx, cy, LOT_TOP), yaw, props)
                placed_motos.append((cx, cy, yaw))
                moto_idx += 1
                placed_in_cluster += 1

    assets.place_row(moto_mix, "Moto_Gate2Canopy_S", (2.6, 51.0), (2.6, 76.0), 16, ROAD_TOP, 90.0, props, yaw_jitter_deg=14.0, pos_jitter_m=0.14, seed=301)
    assets.place_row(bike_mix, "Bike_Gate2Canopy_N", (2.6, 80.0), (2.6, 98.0), 10, ROAD_TOP, 90.0, props, yaw_jitter_deg=15.0, pos_jitter_m=0.16, seed=302)

    assets.place_row(moto_mix, "Moto_WestLane", (15.2, 70.0), (15.2, 102.0), 20, ROAD_TOP, 90.0, props, yaw_jitter_deg=14.0, pos_jitter_m=0.14, seed=303)

    assets.place_row(moto_mix + bike_mix, "Moto_BlockH_South", (19.0, 146.5), (37.0, 146.5), 11, LOT_TOP, 0.0, props, yaw_jitter_deg=15.0, pos_jitter_m=0.15, seed=304)


def _furniture(spec: dict[str, Any], props: bpy.types.Collection, mats: dict[str, bpy.types.Material], assets: AssetLibrary) -> None:
    adv_lamps = [(x, -1.2, SIDEWALK_TOP, 180.0) for x in (22.0, 34.0, 46.0, 58.0, 68.0, 86.0, 100.0, 118.0, 134.0, 150.0, 166.0)]
    internal_lamps = [
        (92.0, 12.0, 0.02, 180.0),
        (110.0, 12.0, 0.02, 180.0),
        (128.0, 12.0, 0.02, 180.0),
        (12.8, 26.0, 0.02, -90.0),
        (12.8, 42.0, 0.02, -90.0),
        (5.6, 75.0, 0.02, 90.0),
        (5.6, 95.0, 0.02, 90.0),
        (36.0, 43.2, 0.02, 0.0),
        (60.0, 43.2, 0.02, 0.0),
        (84.0, 43.2, 0.02, 0.0),
        (36.0, 67.2, 0.02, 180.0),
        (60.0, 67.2, 0.02, 180.0),
        (84.0, 67.2, 0.02, 180.0),
    ]
    for i, (lx, ly, lz, yaw) in enumerate(adv_lamps + internal_lamps):
        assets.place("saigon_street_lamp", f"SaigonLamp_{i:02d}", (lx, ly, lz), yaw, props)

    bench_spots = [
        (4.9, 20.0, 0.02, 90.0),
        (4.9, 29.0, 0.02, 90.0),
        (4.9, 38.0, 0.02, 90.0),
        (26.5, 42.8, 0.02, 0.0),
        (48.5, 42.8, 0.02, 0.0),
        (72.0, 42.8, 0.02, 0.0),
        (16.4, 54.0, 0.02, 90.0),
        (16.4, 62.5, 0.02, 90.0),
        (46.2, 128.6, 0.02, 0.0),
        (54.8, 128.6, 0.02, 0.0),
    ]
    for i, (bx, by, bz, yaw) in enumerate(bench_spots):
        assets.place("vnpt_stone_bench", f"VNPT_StoneBench_{i:02d}", (bx, by, bz), yaw, props)

    bin_spots = [
        (5.4, 15.2, 0.02, 90.0),
        (5.4, 43.8, 0.02, 90.0),
        (18.2, 4.0, 0.02, 0.0),
        (69.2, 4.0, 0.02, 0.0),
        (44.2, 121.6, 0.02, 0.0),
        (56.8, 121.6, 0.02, 0.0),
    ]
    for i, (tx, ty, tz, yaw) in enumerate(bin_spots):
        assets.place("trash_bin_dual", f"TrashBinDual_{i:02d}", (tx, ty, tz), yaw, props)

    assets.place("street_snack_cart", "Sidewalk_SnackCart_Gate2", (8.2, -2.55, SIDEWALK_TOP), 0.0, props)
    assets.place("market_umbrella_red", "Sidewalk_Umbrella_Gate2", (5.8, -2.65, SIDEWALK_TOP), 18.0, props)

    hedge_rows = [
        ((24.0, 1.0), (54.0, 1.0), 14, 0.0),
        ((96.0, 1.0), (132.0, 1.0), 16, 0.0),
        ((4.4, 16.5), (4.4, 41.5), 11, 90.0),
    ]
    for idx, (s_xy, e_xy, cnt, yaw) in enumerate(hedge_rows):
        assets.place_row("hedge_bush", f"PerimeterHedge_{idx}", s_xy, e_xy, cnt, 0.02, yaw, props, yaw_jitter_deg=18.0, pos_jitter_m=0.08, scale_jitter=0.14, seed=400 + idx)

    pot_spots = [
        (10.0, 1.6, 0.02),
        (17.6, 1.6, 0.02),
        (69.8, 1.8, 0.02),
        (80.4, 1.8, 0.02),
        (17.2, 51.8, 0.02),
        (17.2, 66.2, 0.02),
        (4.8, 24.5, 0.02),
        (4.8, 33.5, 0.02),
    ]
    for i, (px, py, pz) in enumerate(pot_spots):
        assets.place("potted_bougainvillea", f"BougainvilleaPot_{i:02d}", (px, py, pz), (i * 47) % 360, props)


def _festive_flags(props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    wire_mat = mats["mat_metal_iron_black"]
    red_mat = mats["mat_sign_red_header"]
    yellow_mat = mats["mat_line_yellow"]
    blue_mat = mats["mat_metal_shed_blue"]
    wires: list[Box] = []
    red_f: list[Box] = []
    yel_f: list[Box] = []
    blu_f: list[Box] = []
    lines = [
        ((24.0, 42.5, 5.8), (24.0, 68.0, 5.8)),
        ((40.0, 42.5, 5.8), (40.0, 68.0, 5.8)),
        ((56.0, 42.5, 5.8), (56.0, 68.0, 5.8)),
        ((72.0, 42.5, 5.8), (72.0, 68.0, 5.8)),
        ((15.0, 51.5, 3.65), (18.0, 56.5, 3.65)),
        ((18.0, 56.5, 3.65), (15.0, 61.5, 3.65)),
        ((15.0, 61.5, 3.65), (18.0, 66.5, 3.65)),
    ]
    idx = 0
    for (x0, y0, z0), (x1, y1, z1) in lines:
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        wires.append((((x0 + x1) * 0.5, (y0 + y1) * 0.5, z0 - 0.18), (length, 0.03, 0.03), (0.0, 0.0, yaw)))
        n = max(4, int(length / 1.4))
        for k in range(1, n):
            t = k / n
            sag = 0.36 * 4.0 * t * (1.0 - t)
            fx, fy, fz = x0 + dx * t, y0 + dy * t, z0 - sag - 0.18
            item = ((fx, fy, fz), (0.34, 0.03, 0.44), (0.0, 0.0, yaw))
            bucket = (red_f, red_f, yel_f, blu_f)[idx % 4]
            bucket.append(item)
            idx += 1
    add_batched_boxes("Courtyard_FlagStrings_Wires", wires, props, wire_mat)
    add_batched_boxes("Courtyard_FlagStrings_Red", red_f, props, red_mat)
    add_batched_boxes("Courtyard_FlagStrings_Yellow", yel_f, props, yellow_mat)
    add_batched_boxes("Courtyard_FlagStrings_Blue", blu_f, props, blue_mat)


def _west_canopy_and_pergola(props: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    metal = mats["mat_metal_iron_black"]
    poly_cyan = mats["mat_canopy_poly_cyan"]
    wood = mats["mat_wood_pergola_redbrown"]
    vines = mats["mat_vine_foliage"]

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

    rng = random.Random(28099)
    bark = mats["mat_bark_trunk"]
    boug = mats.get("mat_bougainvillea", vines)

    # Organic layered vines over West bike-shelter polycarbonate arch
    canopy_stems: list[Box] = []
    canopy_leaves: list[Box] = []
    canopy_flowers: list[Box] = []
    yv = y0 + 0.9
    while yv < y1 - 0.8:
        # Crisscrossing slender branches hugging the east half of the arch
        for _ in range(2):
            by = yv + rng.uniform(-0.7, 0.7)
            for s in range(3):
                t0 = 0.42 + s * 0.19
                t1 = t0 + 0.20
                a0, a1 = math.pi * t0, math.pi * t1
                bx0, bz0 = xc - half_span * math.cos(a0), z_eave + arch_rise * math.sin(a0) + 0.05
                bx1, bz1 = xc - half_span * math.cos(a1), z_eave + arch_rise * math.sin(a1) + 0.05
                by0 = by + rng.uniform(-0.22, 0.22)
                by1 = by + rng.uniform(-0.22, 0.22)
                seg_l = math.hypot(bx1 - bx0, bz1 - bz0)
                tilt_y = -math.degrees(math.atan2(bz1 - bz0, bx1 - bx0))
                yaw_z = math.degrees(math.atan2(by1 - by0, max(0.05, bx1 - bx0))) * 0.35
                canopy_stems.append((((bx0 + bx1) * 0.5, (by0 + by1) * 0.5, (bz0 + bz1) * 0.5),
                                     (seg_l + 0.06, 0.035, 0.035), (0.0, tilt_y, yaw_z)))
                # Angled small leaf clusters along each branch segment
                for _ in range(3):
                    u = rng.uniform(0.1, 0.9)
                    lx = bx0 + (bx1 - bx0) * u + rng.uniform(-0.08, 0.08)
                    ly = by0 + (by1 - by0) * u + rng.uniform(-0.18, 0.18)
                    lz = bz0 + (bz1 - bz0) * u + rng.uniform(0.02, 0.09)
                    lw = rng.uniform(0.18, 0.32)
                    ld = rng.uniform(0.14, 0.26)
                    rot = (rng.uniform(-28.0, 28.0), tilt_y + rng.uniform(-18.0, 18.0), rng.uniform(0.0, 180.0))
                    canopy_leaves.append(((lx, ly, lz), (lw, ld, 0.035), rot))
                    if rng.random() < 0.14:
                        canopy_flowers.append(((lx + 0.04, ly, lz + 0.04), (0.14, 0.12, 0.04), rot))

        # Slender drooping vine tendrils hanging off the east eave
        for _ in range(4):
            ty = yv + rng.uniform(-0.95, 0.95)
            drop = rng.uniform(0.45, 1.35)
            tx = x_east + rng.uniform(0.03, 0.14)
            sway_x = rng.uniform(-8.0, 8.0)
            sway_y = rng.uniform(-7.0, 7.0)
            canopy_stems.append(((tx, ty, z_eave - drop * 0.48), (0.028, 0.028, drop), (sway_x, sway_y, 0.0)))
            n_leaf = max(3, int(drop / 0.22))
            for lk in range(n_leaf):
                frac = (lk + 0.5) / n_leaf
                lz = z_eave - drop * frac
                lx = tx + rng.uniform(-0.06, 0.09)
                ly = ty + rng.uniform(-0.10, 0.10)
                lw = rng.uniform(0.14, 0.24) * (1.15 - 0.45 * frac)
                rot = (rng.uniform(-35.0, 35.0), rng.uniform(-35.0, 35.0), rng.uniform(0.0, 180.0))
                canopy_leaves.append(((lx, ly, lz), (lw, lw * 0.85, 0.03), rot))
                if rng.random() < 0.12:
                    canopy_flowers.append(((lx + 0.03, ly, lz), (0.12, 0.11, 0.035), rot))
        yv += 2.2
    add_batched_boxes("West_BikeCanopy_Vine_Stems", canopy_stems, props, bark)
    add_batched_boxes("West_BikeCanopy_Vines", canopy_leaves, props, vines)
    if canopy_flowers:
        add_batched_boxes("West_BikeCanopy_Bougainvillea", canopy_flowers, props, boug)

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

    # Organic crisscrossing vine runners, leaf clusters, drooping tendrils & bougainvillea on Ngo Giao Thuong pergola
    p_stems: list[Box] = []
    p_leaves: list[Box] = []
    p_flowers: list[Box] = []
    yv = py0 + 0.4
    while yv < py1 - 0.3:
        # Crisscrossing slender branches across the wooden rafters
        for _ in range(3):
            y_a = yv + rng.uniform(-0.6, 0.6)
            y_b = y_a + rng.uniform(-0.8, 0.8)
            x_a = px0 - 0.15 + rng.uniform(0.0, 0.6)
            x_b = px1 + 0.15 - rng.uniform(0.0, 0.6)
            z_b = pz_top + 0.21 + rng.uniform(0.0, 0.06)
            bx = _seg_box((x_a, y_a), (x_b, y_b), 0.038, z_b - 0.019, 0.038, extend=0.05)
            if bx:
                p_stems.append(bx)
            for _ in range(5):
                u = rng.uniform(0.05, 0.95)
                lx = x_a + (x_b - x_a) * u + rng.uniform(-0.14, 0.14)
                ly = y_a + (y_b - y_a) * u + rng.uniform(-0.18, 0.18)
                lz = z_b + rng.uniform(0.01, 0.10)
                lw = rng.uniform(0.18, 0.34)
                ld = rng.uniform(0.15, 0.28)
                rot = (rng.uniform(-24.0, 24.0), rng.uniform(-24.0, 24.0), rng.uniform(0.0, 180.0))
                p_leaves.append(((lx, ly, lz), (lw, ld, 0.035), rot))
                if rng.random() < 0.18:
                    p_flowers.append(((lx, ly, lz + 0.04), (0.15, 0.13, 0.045), rot))

        # Slender drooping tendrils on both east and west pergola eaves
        for side_x in (px1 + 0.14, px0 - 0.14):
            n_t = 3 if side_x > pxc else 2
            for _ in range(n_t):
                ty = yv + rng.uniform(-0.65, 0.65)
                drop = rng.uniform(0.40, 1.15)
                tx = side_x + rng.uniform(-0.06, 0.06)
                p_stems.append(((tx, ty, pz_top - drop * 0.45), (0.026, 0.026, drop),
                                (rng.uniform(-7.0, 7.0), rng.uniform(-7.0, 7.0), 0.0)))
                n_leaf = max(3, int(drop / 0.20))
                for lk in range(n_leaf):
                    frac = (lk + 0.5) / n_leaf
                    lz = pz_top - drop * frac
                    lx = tx + rng.uniform(-0.07, 0.07)
                    ly = ty + rng.uniform(-0.09, 0.09)
                    lw = rng.uniform(0.14, 0.24) * (1.15 - 0.45 * frac)
                    rot = (rng.uniform(-35.0, 35.0), rng.uniform(-35.0, 35.0), rng.uniform(0.0, 180.0))
                    p_leaves.append(((lx, ly, lz), (lw, lw * 0.82, 0.03), rot))
                    if rng.random() < 0.15:
                        p_flowers.append(((lx + 0.02, ly, lz), (0.13, 0.11, 0.038), rot))
        yv += 1.45
    add_batched_boxes("NgoGiaoThuong_Pergola_Vine_Stems", p_stems, props, bark)
    add_batched_boxes("NgoGiaoThuong_Pergola_Vines", p_leaves, props, vines)
    if p_flowers:
        add_batched_boxes("NgoGiaoThuong_Pergola_Bougainvillea", p_flowers, props, boug)


def build(spec: dict[str, Any], buildings: Any, cols: dict[str, bpy.types.Collection], mats: dict[str, bpy.types.Material], assets: AssetLibrary | None = None) -> None:
    if assets is None:
        assets = AssetLibrary(mats)
    ter = cols["00_Terrain_Roads_Context"]
    props = cols["07_Trees_Props_Perimeter"]
    _terrain(spec, ter, mats)
    _street_rails_and_pits(spec, props, mats)
    _trees(spec, props, mats, assets)
    _vehicles(props, mats, assets)
    _furniture(spec, props, mats, assets)
    _west_canopy_and_pergola(props, mats)
    _festive_flags(props, mats)
