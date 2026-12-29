#!/usr/bin/env python3
"""Zone 1: 280 An Duong Vuong frontage, Gate 1 / Gate 2, Block A, front yard, FLC Branch 1."""

from __future__ import annotations

import math
import random

import bmesh
import bpy

from lib_arch import (
    add_3d_text_mesh,
    add_arched_glass_portal,
    add_balustrade_strip,
    add_batched_boxes,
    add_box,
    add_curved_prism,
    add_cylinder,
    add_extruded_polygon,
    add_semicircular_arch_band,
    add_semicircular_disc_y,
    add_sloped_ramp,
    add_stepped_stair_flight,
    add_uv_quad,
    link_mesh_obj,
)
from lib_assets import AssetLibrary
from lib_materials import FONT_SANS_CANDIDATES, _pick_font_path

COL = "01_Zone1_Gate_BlockA"
Z_L1 = 4.15
FLOORS = [4.15, 8.3, 12.45, 16.6]
Z_EAVE = 20.75
Z_WING = 25.9
Z_DOME = 27.2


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


def arc_pts(cx, cy, rx, ry, a0, a1, n):
    return [
        (cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
        for i in range(n + 1)
    ]


def loft(name, bot, top, z0, z1, col, mat, cap_mat=None):
    bm = bmesh.new()
    bv = [bm.verts.new((x, y, z0)) for x, y in bot]
    tv = [bm.verts.new((x, y, z1)) for x, y in top]
    n = len(bot)
    mats = [mat] + ([cap_mat] if cap_mat is not None else [])
    for i in range(n):
        j = (i + 1) % n
        try:
            bm.faces.new((bv[i], bv[j], tv[j], tv[i]))
        except ValueError:
            pass
    for ring, idx in ((list(reversed(bv)), 0), (tv, 1 if cap_mat is not None else 0)):
        try:
            f = bm.faces.new(ring)
            f.material_index = idx
        except ValueError:
            pass
    return link_mesh_obj(name, bm, col, mats)


def inset_rect(x0, y0, x1, y1, i):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(x0 + i, y0 + i), (x1 - i, y0 + i), (x1 - i, y1 - i), (x0 + i, y1 - i)]


def scale_top(pts, inset, keep_x=None):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
    sx = max(0.2, (max(xs) - min(xs) - 2 * inset) / (max(xs) - min(xs)))
    sy = max(0.2, (max(ys) - min(ys) - 2 * inset) / (max(ys) - min(ys)))
    out = []
    for x, y in pts:
        nx = cx + (x - cx) * sx
        ny = cy + (y - cy) * sy
        if keep_x is not None and abs(x - keep_x) < 1e-6:
            nx = x
        out.append((nx, ny))
    return out


def arc_boxes(cx, cy, rx, ry, a0, a1, n, zc, h, thick, out):
    for i in range(n):
        t0 = math.radians(a0 + (a1 - a0) * i / n)
        t1 = math.radians(a0 + (a1 - a0) * (i + 1) / n)
        x0, y0 = cx + rx * math.cos(t0), cy + ry * math.sin(t0)
        x1, y1 = cx + rx * math.cos(t1), cy + ry * math.sin(t1)
        ln = math.hypot(x1 - x0, y1 - y0)
        out.append((((x0 + x1) / 2, (y0 + y1) / 2, zc), (ln + 0.02, thick, h), (0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0)))))


def arc_posts(cx, cy, rx, ry, a0, a1, n, z0, z1, size, out):
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        x, y = cx + rx * math.cos(t), cy + ry * math.sin(t)
        yaw = math.degrees(math.atan2(ry * math.cos(t), -rx * math.sin(t)))
        out.append(((x, y, (z0 + z1) / 2), (size, size, z1 - z0), (0, 0, yaw)))


def arched_boxes(cx, y, w, z0, z1, depth, out):
    c = w * 0.34
    out.append(((cx, y, (z0 + z1 - c) / 2), (w, depth, z1 - c - z0), (0, 0, 0)))
    for k, (fw, dz0) in enumerate(((0.86, 0.0), (0.64, c * 0.36), (0.36, c * 0.7))):
        out.append(((cx, y, z1 - c + dz0 + c * 0.18), (w * fw, depth, c * 0.36 + 0.02), (0, 0, 0)))


def glyph_boxes(ch, x, z, w, h, t, y, out):
    def b(cx, cz, sx, sz, rot=0.0):
        out.append(((x + cx, y, z + cz), (sx, 0.12, sz), (0, rot, 0)))

    if ch == "H":
        b(t / 2, h / 2, t, h); b(w - t / 2, h / 2, t, h); b(w / 2, h / 2, w, t)
    elif ch == "C":
        b(t / 2, h / 2, t, h); b(w / 2, t / 2, w, t); b(w / 2, h - t / 2, w, t)
    elif ch == "M":
        b(t / 2, h / 2, t, h); b(w - t / 2, h / 2, t, h)
        b(w * 0.3, h * 0.65, t, h * 0.7, -28); b(w * 0.7, h * 0.65, t, h * 0.7, 28)
    elif ch == "U":
        b(t / 2, h / 2, t, h); b(w - t / 2, h / 2, t, h); b(w / 2, t / 2, w, t)
    elif ch == "E":
        b(t / 2, h / 2, t, h)
        for zz in (t / 2, h / 2, h - t / 2):
            b(w / 2, zz, w, t)
    elif ch == "I":
        b(t / 2, h / 2, t, h)


def add_smooth_arch_spandrel(
    name: str,
    x0: float,
    x1: float,
    y_front: float,
    depth_y: float,
    z_spring: float,
    z_top: float,
    arch_cx: float,
    arch_r: float,
    col,
    mat,
    segments: int = 20,
):
    bm = bmesh.new()
    y0, y1 = y_front, y_front + depth_y
    arc = [
        (arch_cx + math.cos(math.pi * i / segments) * arch_r, z_spring + math.sin(math.pi * i / segments) * arch_r)
        for i in range(segments + 1)
    ]

    def add_quad_prism(p_bl, p_br, p_tr, p_tl):
        f0 = bm.verts.new((p_bl[0], y0, p_bl[1]))
        f1 = bm.verts.new((p_br[0], y0, p_br[1]))
        f2 = bm.verts.new((p_tr[0], y0, p_tr[1]))
        f3 = bm.verts.new((p_tl[0], y0, p_tl[1]))
        b0 = bm.verts.new((p_bl[0], y1, p_bl[1]))
        b1 = bm.verts.new((p_br[0], y1, p_br[1]))
        b2 = bm.verts.new((p_tr[0], y1, p_tr[1]))
        b3 = bm.verts.new((p_tl[0], y1, p_tl[1]))
        for fv in (
            (f0, f1, f2, f3),
            (b3, b2, b1, b0),
            (f0, b0, b1, f1),
            (f1, b1, b2, f2),
            (f2, b2, b3, f3),
            (f3, b3, b0, f0),
        ):
            try:
                bm.faces.new(fv)
            except ValueError:
                pass

    for i in range(segments):
        p_r, p_l = arc[i], arc[i + 1]
        add_quad_prism(p_l, p_r, (p_r[0], z_top), (p_l[0], z_top))
    if x0 < arch_cx - arch_r - 1e-4:
        add_quad_prism((x0, z_spring), (arch_cx - arch_r, z_spring), (arch_cx - arch_r, z_top), (x0, z_top))
    if x1 > arch_cx + arch_r + 1e-4:
        add_quad_prism((arch_cx + arch_r, z_spring), (x1, z_spring), (x1, z_top), (arch_cx + arch_r, z_top))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return link_mesh_obj(name, bm, col, [mat])


def add_detailed_portico_column(
    name: str,
    center_xy: tuple[float, float],
    radius: float,
    z_min: float,
    z_max: float,
    col,
    shaft_mat,
    trim_mat,
):
    cx, cy = center_xy
    h = z_max - z_min
    plinth_h = min(0.74, h * 0.055)
    base_ring_h = min(0.44, h * 0.032)
    base_h = plinth_h + base_ring_h
    cap_h = min(0.86, h * 0.065)

    plinth_boxes = [
        ((cx, cy, z_min + plinth_h * 0.28), (radius * 3.05, radius * 3.05, plinth_h * 0.56), (0, 0, 0)),
        ((cx, cy, z_min + plinth_h * 0.68), (radius * 2.78, radius * 2.78, plinth_h * 0.24), (0, 0, 0)),
        ((cx, cy, z_min + plinth_h * 0.90), (radius * 2.54, radius * 2.54, plinth_h * 0.20), (0, 0, 0)),
    ]
    add_batched_boxes(f"{name}_Plinth", plinth_boxes, col, trim_mat)

    z0 = z_min + plinth_h
    add_cylinder(f"{name}_TorusLo", center_xy, radius * 1.30, z0, z0 + base_ring_h * 0.34, 24, col, shaft_mat, radius * 1.22)
    add_cylinder(f"{name}_Scotia", center_xy, radius * 1.12, z0 + base_ring_h * 0.34, z0 + base_ring_h * 0.64, 24, col, shaft_mat, radius * 1.10)
    add_cylinder(f"{name}_TorusHi", center_xy, radius * 1.20, z0 + base_ring_h * 0.64, z0 + base_ring_h * 0.88, 24, col, shaft_mat, radius * 1.08)
    add_cylinder(f"{name}_BaseAstragal", center_xy, radius * 1.07, z0 + base_ring_h * 0.88, z_min + base_h, 24, col, shaft_mat, radius * 1.00)

    z_mid = z_min + base_h + (z_max - cap_h - (z_min + base_h)) * 0.38
    add_cylinder(f"{name}_ShaftLo", center_xy, radius, z_min + base_h, z_mid, 28, col, shaft_mat, radius * 0.97)
    add_cylinder(f"{name}_ShaftHi", center_xy, radius * 0.97, z_mid, z_max - cap_h, 28, col, shaft_mat, radius * 0.90)

    zc0 = z_max - cap_h
    add_cylinder(f"{name}_NeckingLo", center_xy, radius * 0.91, zc0, zc0 + cap_h * 0.14, 24, col, shaft_mat, radius * 1.02)
    add_cylinder(f"{name}_NeckingHi", center_xy, radius * 0.96, zc0 + cap_h * 0.14, zc0 + cap_h * 0.24, 24, col, shaft_mat, radius * 0.98)
    add_cylinder(f"{name}_Echinus", center_xy, radius * 0.98, zc0 + cap_h * 0.24, zc0 + cap_h * 0.68, 24, col, shaft_mat, radius * 1.36)

    cap_boxes = [
        ((cx, cy, zc0 + cap_h * 0.77), (radius * 2.72, radius * 2.72, cap_h * 0.18), (0, 0, 0)),
        ((cx, cy, zc0 + cap_h * 0.93), (radius * 3.04, radius * 3.04, cap_h * 0.14), (0, 0, 0)),
    ]
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        rad = math.radians(ang_deg)
        vx = cx + math.cos(rad) * radius * 1.24
        vy = cy + math.sin(rad) * radius * 1.24
        cap_boxes.append(((vx, vy, zc0 + cap_h * 0.64), (radius * 0.42, radius * 0.42, cap_h * 0.24), (0, 0, ang_deg)))
    add_batched_boxes(f"{name}_AbacusVolutes", cap_boxes, col, trim_mat)


def add_detailed_window_facade_strip(
    name: str,
    p0_xy: tuple[float, float],
    p1_xy: tuple[float, float],
    floor_zs: list[float],
    win_h: float,
    win_w: float,
    bay_spacing: float,
    sill_offset: float,
    col,
    trim_mat,
    frame_mat,
    glass_mat,
    blind_mat,
):
    dx = p1_xy[0] - p0_xy[0]
    dy = p1_xy[1] - p0_xy[1]
    length = math.hypot(dx, dy)
    if length < win_w + 0.4 or not floor_zs:
        return
    ux, uy = dx / length, dy / length
    nx, ny = uy, -ux
    yaw_deg = math.degrees(math.atan2(dy, dx))
    count = max(1, int((length - 0.8) / bay_spacing))
    start_t = (length - (count - 1) * bay_spacing) * 0.5

    glass_b, alu_b, trim_b, blind_b = [], [], [], []
    for fz in floor_zs:
        zc = fz + sill_offset + win_h * 0.5
        for i in range(count):
            t = start_t + i * bay_spacing
            bx = p0_xy[0] + ux * t
            by = p0_xy[1] + uy * t

            gx, gy = bx + nx * 0.055, by + ny * 0.055
            glass_b.append(((gx, gy, zc), (win_w, 0.04, win_h), (0, 0, yaw_deg)))

            blx, bly = bx + nx * 0.025, by + ny * 0.025
            blind_b.append(((blx, bly, zc + win_h * 0.36), (win_w - 0.08, 0.028, 0.14), (0, 0, yaw_deg)))
            for s_idx in range(3):
                sz = zc + win_h * 0.24 - s_idx * 0.13
                blind_b.append(((blx, bly, sz), (win_w - 0.10, 0.022, 0.045), (0, 0, yaw_deg)))

            ax, ay = bx + nx * 0.085, by + ny * 0.085
            alu_b.append(((ax, ay, zc + win_h * 0.5 - 0.03), (win_w, 0.055, 0.06), (0, 0, yaw_deg)))
            alu_b.append(((ax, ay, zc - win_h * 0.5 + 0.03), (win_w, 0.055, 0.06), (0, 0, yaw_deg)))
            alu_b.append(((ax, ay, zc + win_h * 0.18), (win_w - 0.04, 0.05, 0.045), (0, 0, yaw_deg)))
            for side in (-0.5, 0.0, 0.5):
                mx = ax + ux * (side * (win_w - 0.04))
                my = ay + uy * (side * (win_w - 0.04))
                alu_b.append(((mx, my, zc), (0.055 if side != 0.0 else 0.045, 0.055, win_h), (0, 0, yaw_deg)))

            tx, ty = bx + nx * 0.10, by + ny * 0.10
            for side in (-0.5, 0.5):
                jx = tx + ux * (side * (win_w + 0.14))
                jy = ty + uy * (side * (win_w + 0.14))
                trim_b.append(((jx, jy, zc), (0.14, 0.16, win_h + 0.12), (0, 0, yaw_deg)))

            sx, sy = bx + nx * 0.14, by + ny * 0.14
            trim_b.append(((sx, sy, zc - win_h * 0.5 - 0.07), (win_w + 0.34, 0.26, 0.12), (0, 0, yaw_deg)))
            trim_b.append(((bx + nx * 0.16, by + ny * 0.16, zc + win_h * 0.5 + 0.11), (win_w + 0.38, 0.30, 0.14), (0, 0, yaw_deg)))
            for side in (-0.42, 0.42):
                cx_ = bx + ux * (side * win_w) + nx * 0.13
                cy_ = by + uy * (side * win_w) + ny * 0.13
                trim_b.append(((cx_, cy_, zc - win_h * 0.5 - 0.18), (0.12, 0.18, 0.14), (0, 0, yaw_deg)))
                trim_b.append(((cx_, cy_, zc + win_h * 0.5 - 0.01), (0.12, 0.20, 0.16), (0, 0, yaw_deg)))

    add_batched_boxes(f"{name}_Blinds", blind_b, col, blind_mat)
    add_batched_boxes(f"{name}_Glass", glass_b, col, glass_mat)
    add_batched_boxes(f"{name}_AluFrames", alu_b, col, frame_mat)
    add_batched_boxes(f"{name}_SillsHoods", trim_b, col, trim_mat)


def add_mansard_standing_seams(
    name: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    inset: float,
    z0: float,
    z1: float,
    spacing: float,
    col,
    mat,
    skip_east: bool = False,
    skip_west: bool = False,
):
    ribs = []
    dz = z1 - z0
    tilt_deg = math.degrees(math.atan2(inset, dz))

    def add_edge_ribs(p0_bot, p1_bot, p0_top, p1_top, rot_builder):
        ln = math.hypot(p1_bot[0] - p0_bot[0], p1_bot[1] - p0_bot[1])
        n = max(2, int(ln / spacing))
        for i in range(1, n):
            f = i / n
            xb = p0_bot[0] + (p1_bot[0] - p0_bot[0]) * f
            yb = p0_bot[1] + (p1_bot[1] - p0_bot[1]) * f
            xt = p0_top[0] + (p1_top[0] - p0_top[0]) * f
            yt = p0_top[1] + (p1_top[1] - p0_top[1]) * f
            len_r = math.hypot(math.hypot(xt - xb, yt - yb), dz)
            ribs.append((
                ((xb + xt) * 0.5 + rot_builder[0], (yb + yt) * 0.5 + rot_builder[1], (z0 + z1) * 0.5),
                (0.055, 0.065, len_r + 0.04),
                rot_builder[2],
            ))

    add_edge_ribs((x0, y0), (x1, y0), (x0 + (0.0 if skip_west else inset), y0 + inset), (x1 - (0.0 if skip_east else inset), y0 + inset), (0.0, -0.04, (-tilt_deg, 0.0, 0.0)))
    add_edge_ribs((x0, y1), (x1, y1), (x0 + (0.0 if skip_west else inset), y1 - inset), (x1 - (0.0 if skip_east else inset), y1 - inset), (0.0, 0.04, (tilt_deg, 0.0, 0.0)))
    if not skip_west:
        add_edge_ribs((x0, y0), (x0, y1), (x0 + inset, y0 + inset), (x0 + inset, y1 - inset), (-0.04, 0.0, (0.0, tilt_deg, 0.0)))
    if not skip_east:
        add_edge_ribs((x1, y0), (x1, y1), (x1 - inset, y0 + inset), (x1 - inset, y1 - inset), (0.04, 0.0, (0.0, -tilt_deg, 0.0)))

    corners = [
        ((x0, y0), (x0 + (0.0 if skip_west else inset), y0 + inset)),
        ((x1, y0), (x1 - (0.0 if skip_east else inset), y0 + inset)),
        ((x1, y1), (x1 - (0.0 if skip_east else inset), y1 - inset)),
        ((x0, y1), (x0 + (0.0 if skip_west else inset), y1 - inset)),
    ]
    for (xb, yb), (xt, yt) in corners:
        dx_c, dy_c = xt - xb, yt - yb
        horiz = math.hypot(dx_c, dy_c)
        if horiz < 0.05:
            continue
        hip_len = math.hypot(horiz, dz)
        pitch = math.degrees(math.atan2(horiz, dz))
        yaw = math.degrees(math.atan2(dy_c, dx_c))
        ribs.append((((xb + xt) * 0.5, (yb + yt) * 0.5, (z0 + z1) * 0.5 + 0.02), (0.09, 0.09, hip_len + 0.06), (0.0, pitch, yaw)))
    add_batched_boxes(name, ribs, col, mat)


def add_rainwater_downspouts(name: str, points_xy: list[tuple[float, float, float]], z_bot: float, z_top: float, col, pipe_mat, bracket_mat):
    pipes, brackets = [], []
    h = z_top - z_bot
    zc = (z_bot + z_top) * 0.5
    for x, y, ny in points_xy:
        pipes.append(((x, y, zc), (0.11, 0.11, h), (0, 0, 0)))
        pipes.append(((x, y + ny * 0.07, z_bot + 0.14), (0.12, 0.22, 0.12), (25.0 * ny, 0, 0)))
        pipes.append(((x, y - ny * 0.04, z_top - 0.14), (0.20, 0.20, 0.24), (0, 0, 0)))
        z_str = z_bot + 1.2
        while z_str < z_top - 0.5:
            brackets.append(((x, y - ny * 0.04, z_str), (0.17, 0.16, 0.06), (0, 0, 0)))
            z_str += 2.6
    add_batched_boxes(f"{name}_Pipes", pipes, col, pipe_mat)
    add_batched_boxes(f"{name}_Brackets", brackets, col, bracket_mat)


def add_iron_lattice_gate_pillar(name: str, cx: float, cy: float, width: float, height: float, col, iron_mat, lamp_mat):
    hw = width * 0.5
    boxes = []
    boxes.append(((cx, cy, 0.22), (width + 0.14, width + 0.14, 0.44), (0, 0, 0)))
    boxes.append(((cx, cy, 0.48), (width + 0.06, width + 0.06, 0.10), (0, 0, 0)))
    for sx in (-hw + 0.05, hw - 0.05):
        for sy in (-hw + 0.05, hw - 0.05):
            boxes.append(((cx + sx, cy + sy, height * 0.5), (0.09, 0.09, height), (0, 0, 0)))
    for z in (0.54, 1.35, 2.25, 3.15, height - 0.06):
        boxes.append(((cx, cy - hw + 0.04, z), (width, 0.06, 0.08), (0, 0, 0)))
        boxes.append(((cx, cy + hw - 0.04, z), (width, 0.06, 0.08), (0, 0, 0)))
        boxes.append(((cx - hw + 0.04, cy, z), (0.06, width, 0.08), (0, 0, 0)))
        boxes.append(((cx + hw - 0.04, cy, z), (0.06, width, 0.08), (0, 0, 0)))
    for sgn in (-1, 1):
        for off in (-0.12, 0.0, 0.12):
            boxes.append(((cx + off, cy + sgn * (hw - 0.04), height * 0.5), (0.03, 0.03, height - 0.55), (0, 0, 0)))
            boxes.append(((cx + sgn * (hw - 0.04), cy + off, height * 0.5), (0.03, 0.03, height - 0.55), (0, 0, 0)))
    boxes.append(((cx, cy, height + 0.08), (width + 0.16, width + 0.16, 0.14), (0, 0, 0)))
    boxes.append(((cx, cy, height + 0.24), (width * 0.72, width * 0.72, 0.18), (0, 0, 0)))
    boxes.append(((cx, cy, height + 0.44), (width * 0.36, width * 0.36, 0.24), (0, 0, 0)))
    add_batched_boxes(name, boxes, col, iron_mat)
    add_cylinder(f"{name}_Finial", (cx, cy), 0.06, height + 0.54, height + 0.80, 8, col, iron_mat, 0.015)
    add_cylinder(f"{name}_Lantern", (cx, cy), 0.14, height + 0.18, height + 0.42, 10, col, lamp_mat, 0.10)


def build_fence_and_gates(spec, P, col, assets: AssetLibrary):
    iron, terra, pil = P("mat_metal_iron_black"), P("mat_wall_terracotta"), P("mat_pillar_white")
    cream = P("mat_wall_cream_white")
    lamp_mat = P("mat_lamp_globe", "mat_pillar_white")
    gold_mat = P("mat_gold_frieze", "mat_wall_colonial_ochre")
    leaf = P("mat_foliage_canopy")
    gaps = [(10.81, 16.81), (68.5, 81.7)]
    ys = 0.15
    xs = [7.5 * k for k in range(0, 19)]
    xs = [x for x in xs if not any(a - 0.4 < x < b + 0.4 for a, b in gaps)]
    xs += [10.81, 16.81, 68.5, 81.7, 141.2]
    xs = sorted(set(xs))
    base, cap_b, rails, pickets, tips, rings, hedges = [], [], [], [], [], [], []
    for a, b in zip(xs[:-1], xs[1:]):
        mid = (a + b) / 2
        if any(g0 <= mid <= g1 for g0, g1 in gaps):
            continue
        a0, b0 = a + 0.26, b - 0.26
        ln = b0 - a0
        if ln < 0.4:
            continue
        base.append((((a0 + b0) / 2, ys, 0.34), (ln, 0.34, 0.68), (0, 0, 0)))
        cap_b.append((((a0 + b0) / 2, ys, 0.70), (ln, 0.44, 0.08), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 0.84), (ln, 0.055, 0.06), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 1.06), (ln, 0.045, 0.045), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 1.72), (ln, 0.05, 0.05), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 1.98), (ln, 0.055, 0.07), (0, 0, 0)))
        hedges.append((((a0 + b0) / 2, ys + 0.48, 0.56), (ln - 0.1, 0.46, 0.92), (0, 0, 0)))
        n = max(2, int(ln / 0.14))
        for i in range(n + 1):
            px = a0 + ln * i / n
            pickets.append(((px, ys, 1.40), (0.028, 0.028, 1.26), (0, 0, 0)))
            tips.append(((px, ys, 2.04), (0.048, 0.048, 0.04), (0, 0, 0)))
            tips.append(((px, ys, 2.12), (0.058, 0.058, 0.12), (0, 0, 45)))
            if i < n and i % 2 == 0:
                rings.append(((px + ln / (2 * n), ys, 1.85), (0.12, 0.035, 0.12), (0, 45, 0)))
                rings.append(((px + ln / (2 * n), ys, 0.95), (0.11, 0.035, 0.11), (0, 45, 0)))
    add_batched_boxes("Fence280_MasonryBase", base, col, cream)
    add_batched_boxes("Fence280_MasonryCap", cap_b, col, pil)
    add_batched_boxes("Fence280_Rails", rails, col, iron)
    add_batched_boxes("Fence280_Pickets", pickets, col, iron)
    add_batched_boxes("Fence280_Tips", tips, col, iron)
    add_batched_boxes("Fence280_ScrollRings", rings, col, iron)
    add_batched_boxes("Fence280_InnerHedgeStrip", hedges, col, leaf)

    gate1_lattice_xs = (68.5, 71.12, 79.12, 81.7)
    for idx, gx in enumerate(gate1_lattice_xs):
        is_inner = gx in (71.12, 79.12)
        add_iron_lattice_gate_pillar(
            f"Gate1_LatticePillar_{idx}",
            gx,
            ys,
            0.66 if is_inner else 0.54,
            3.95 if is_inner else 3.45,
            col,
            iron,
            lamp_mat,
        )

    gate2_pillars = {10.81: 3.68, 16.81: 3.68}
    lantern_cages = []
    for x in xs:
        if any(abs(x - gx) < 0.25 for gx in gate1_lattice_xs):
            continue
        h = gate2_pillars.get(x, 2.35)
        w = 0.85 if x in gate2_pillars else 0.46
        pmat = terra if x in gate2_pillars else cream
        add_box(f"FencePillar_{x:.1f}", (x, ys), (w, w, h), 0.0, col, pmat)
        add_box(f"FencePillarPlinth_{x:.1f}", (x, ys), (w + 0.14, w + 0.14, 0.35), 0.0, col, pmat)
        add_box(f"FencePillarNeck_{x:.1f}", (x, ys), (w + 0.08, w + 0.08, 0.07), h - 0.07, col, pil)
        add_box(f"FencePillarCap_{x:.1f}", (x, ys), (w + 0.18, w + 0.18, 0.10), h, col, pil)
        add_box(f"FencePillarCapTop_{x:.1f}", (x, ys), (w + 0.06, w + 0.06, 0.07), h + 0.10, col, pil)
        stem = 0.35 if x in gate2_pillars else 0.22
        add_cylinder(f"LampStem_{x:.1f}", (x, ys), 0.035, h + 0.17, h + 0.17 + stem, 8, col, iron)
        z = h + 0.17 + stem
        add_cylinder(f"LampGlobeLo_{x:.1f}", (x, ys), 0.06, z, z + 0.14, 12, col, lamp_mat, 0.24)
        add_cylinder(f"LampGlobeHi_{x:.1f}", (x, ys), 0.24, z + 0.14, z + 0.30, 12, col, lamp_mat, 0.07)
        add_cylinder(f"LampFinial_{x:.1f}", (x, ys), 0.03, z + 0.30, z + 0.42, 6, col, iron)
        for ang_d in (0.0, 90.0):
            lantern_cages.append(((x, ys, z + 0.15), (0.50, 0.02, 0.025), (0, 0, ang_d)))
    add_batched_boxes("FencePillar_LanternBands", lantern_cages, col, iron)

    rng = random.Random(7)
    beams, vines = [], []
    for yy in (-0.35, 0.65):
        beams.append(((13.81, yy, 3.8), (7.2, 0.14, 0.2), (0, 0, 0)))
    for k in range(9):
        beams.append(((10.4 + k * 0.8, 0.15, 3.82), (0.1, 1.2, 0.16), (0, 0, 0)))
    for k in range(70):
        vx = rng.uniform(10.3, 17.3)
        vy = rng.uniform(-0.4, 0.7)
        s = rng.uniform(0.3, 0.8)
        vines.append(((vx, vy, 3.9 + rng.uniform(-0.1, 0.35)), (s, s, s * 0.7), (0, 0, rng.uniform(0, 90))))
        if rng.random() < 0.35:
            vines.append(((vx, vy, 3.4 - rng.uniform(0, 0.4)), (0.12, 0.12, rng.uniform(0.5, 0.9)), (0, 0, 0)))
    add_batched_boxes("Gate2_VinePergolaBeams", beams, col, iron)
    add_batched_boxes("Gate2_VineCanopy", vines, col, leaf)
    sl = []
    for yy in (0.52, 0.72):
        sl.append(((20.0, yy, 0.15), (6.0, 0.05, 0.05), (0, 0, 0)))
        sl.append(((20.0, yy, 0.95), (6.0, 0.05, 0.06), (0, 0, 0)))
        sl.append(((20.0, yy, 2.4), (6.0, 0.05, 0.08), (0, 0, 0)))
    for i in range(41):
        sl.append(((17.1 + i * 0.145, 0.62, 1.3), (0.03, 0.03, 2.2), (0, 0, 0)))
    sl.append(((17.1, 0.62, 1.3), (0.08, 0.2, 2.4), (0, 0, 0)))
    sl.append(((22.9, 0.62, 1.3), (0.08, 0.2, 2.4), (0, 0, 0)))
    add_batched_boxes("Gate2_OpenSlidingLeaf", sl, col, iron)
    add_box("Gate2_SlidingTrack", (20.0, 0.62), (7.0, 0.1, 0.05), 0.0, col, iron)

    g1 = []
    for x0, x1, gh in ((68.82, 70.78, 2.45), (71.48, 75.04, 2.85), (75.20, 78.76, 2.85), (79.46, 81.42, 2.45)):
        w = x1 - x0
        cx = 0.5 * (x0 + x1)
        is_center = w > 3.0
        g1.append(((cx, 0.24, 0.30), (w, 0.06, 0.08), (0, 0, 0)))
        g1.append(((cx, 0.24, 0.54), (w, 0.05, 0.05), (0, 0, 0)))
        g1.append(((cx, 0.24, gh * 0.52), (w, 0.06, 0.09), (0, 0, 0)))
        g1.append(((cx, 0.24, gh - 0.30), (w, 0.06, 0.07), (0, 0, 0)))
        g1.append(((cx, 0.24, gh), (w, 0.06, 0.09), (0, 0, 0)))
        g1.append(((x0 + 0.04, 0.24, gh * 0.5), (0.09, 0.09, gh), (0, 0, 0)))
        g1.append(((x1 - 0.04, 0.24, gh * 0.5), (0.09, 0.09, gh), (0, 0, 0)))
        n_bars = max(4, int(w / 0.14))
        for i in range(1, n_bars):
            px = x0 + w * i / n_bars
            arch_lift = 0.0
            if is_center:
                u = (px - 75.12) / 3.64
                arch_lift = max(0.0, 0.42 * (1.0 - u * u))
            bar_top = gh + arch_lift
            g1.append(((px, 0.24, bar_top * 0.5 + 0.05), (0.03, 0.03, bar_top - 0.10), (0, 0, 0)))
            g1.append(((px, 0.24, bar_top + 0.05), (0.05, 0.05, 0.04), (0, 0, 0)))
            g1.append(((px, 0.24, bar_top + 0.14), (0.06, 0.06, 0.13), (0, 0, 45)))
            if i % 2 == 1:
                g1.append(((px, 0.24, gh - 0.15), (0.12, 0.04, 0.12), (0, 45, 0)))
                g1.append(((px, 0.24, 0.42), (0.11, 0.04, 0.11), (0, 45, 0)))
    add_batched_boxes("Gate1_ClosedDoubleGates", g1, col, iron)
    add_box("Gate1_CenterLockBar", (75.12, 0.24), (0.12, 0.12, 3.35), 0.0, col, iron)
    add_box("Gate1_CenterCrestMedallion", (75.12, 0.22), (0.48, 0.08, 0.48), 1.68, col, gold_mat, rot_xyz_deg=(0, 45, 0))

    if "mat_sign_gate1_title" in P._m:
        add_box("Gate1_TitlePlaqueFrame", (65.4, -0.02), (3.45, 0.18, 1.12), 0.95, col, terra)
        add_box("Gate1_TitlePlaqueTrim", (65.4, -0.08), (3.55, 0.08, 0.08), 2.04, col, pil)
        add_box("Gate1_TitlePlaqueBase", (65.4, -0.08), (3.55, 0.08, 0.08), 0.91, col, pil)
        add_uv_quad("Gate1_TitlePlaqueUV", (65.4, -0.13, 1.51), 3.25, 0.94, 0.0, col, P("mat_sign_gate1_title"))
    assets.place("market_umbrella_red", "Gate1_GuardUmbrellaStall", (72.6, 2.4, 0.0), 15.0, col)


def build_gate2_buildings(spec, P, col, assets: AssetLibrary):
    cream, mint, terra = P("mat_wall_cream_white"), P("mat_wall_mint_plaster"), P("mat_wall_terracotta")
    grey, blue, iron = P("mat_roof_concrete_grey"), P("mat_metal_shed_blue"), P("mat_metal_iron_black")
    glass, red = P("mat_glass_stair_blue"), P("mat_sign_red_header")
    pil = P("mat_pillar_white")
    wood = P("mat_wood_pergola_redbrown", "mat_wall_terracotta")
    lamp_mat = P("mat_lamp_globe", "mat_pillar_white")
    add_box("Gate2_Bookshop_Main", (3.4, 6.25), (6.0, 12.3, 4.12), 0.0, col, cream, grey)
    add_box("Gate2_Bookshop_RoofSlab", (3.4, 6.25), (6.4, 12.7, 0.18), 4.12, col, grey)
    add_box("Gate2_Bookshop_MintBase", (3.4, 6.25), (6.1, 12.4, 0.9), 0.0, col, mint)
    glass_b, frames, chairs = [], [], []
    for k in range(4):
        yy = 4.4 + k * 2.1
        glass_b.append(((6.42, yy, 1.7), (0.06, 1.7, 2.1), (0, 0, 0)))
        frames.append(((6.46, yy, 2.78), (0.1, 1.84, 0.08), (0, 0, 0)))
        frames.append(((6.46, yy, 0.62), (0.1, 1.84, 0.08), (0, 0, 0)))
        frames.append(((6.46, yy - 0.86, 1.7), (0.1, 0.07, 2.2), (0, 0, 0)))
    for i in range(3):
        chairs.append(((7.1, 10.0 + i * 0.7, 0.45), (0.45, 0.45, 0.06), (0, 0, 0)))
        chairs.append(((7.1, 10.0 + i * 0.7, 0.22), (0.4, 0.05, 0.4), (0, 0, 0)))
    add_batched_boxes("Gate2_Bookshop_Storefront", glass_b, col, glass)
    add_batched_boxes("Gate2_Bookshop_StoreFrames", frames, col, iron)
    add_batched_boxes("Gate2_Bookshop_RedChairs", chairs, col, red)
    add_box("Gate2_Bookshop_DeepBlueAwning", (7.15, 7.0), (1.5, 8.8, 0.08), 2.95, col, blue, rot_xyz_deg=(0, 14, 0))
    add_box("Gate2_Bookshop_AwningValance", (7.82, 7.0), (0.06, 8.8, 0.35), 2.45, col, blue)
    add_box("Gate2_Bookshop_Sign_NXB", (6.5, 7.0), (0.12, 7.2, 0.7), 3.15, col, blue)
    if "mat_sign_bookshop" in P._m:
        add_uv_quad("Gate2_Bookshop_SignUV", (6.60, 7.0, 3.50), 7.0, 0.96, 90.0, col, P("mat_sign_bookshop"))
    add_box("Gate2_Bookshop_RedSign_GioiThieuSP", (0.34, 6.25), (0.12, 5.5, 0.6), 3.2, col, red)
    if "mat_sign_gate2_thth" in P._m:
        add_box("Gate2_Header_TrussBack", (13.81, -0.36), (6.65, 0.10, 1.24), 3.68, col, iron)
        add_uv_quad("Gate2_Header_THTH_SignUV", (13.81, -0.44, 4.30), 6.5, 1.15, 0.0, col, P("mat_sign_gate2_thth"), double_sided=True)
    add_box("Gate2_GuardBooth_TerracottaBase", (8.5, 1.7), (4.2, 3.2, 1.0), 0.0, col, terra)
    assets.place("vnpt_stone_bench", "Gate2_GuardBench", (10.1, 4.2, 0.0), 180.0, col)
    assets.place("trash_bin_dual", "Gate2_GuardTrashBin", (10.9, 1.2, 0.0), 90.0, col)
    add_box("Gate2_GuardBooth_Body", (8.5, 1.7), (4.17, 3.2, 3.27), 1.0, col, cream)
    add_box("Gate2_GuardBooth_Roof", (8.5, 1.7), (4.85, 3.85, 0.18), 4.27, col, grey)
    add_box("Gate2_GuardBooth_RoofEaveFascia", (8.5, 1.7), (4.92, 3.92, 0.09), 4.40, col, iron)
    add_box("Gate2_GuardBooth_SoffitLight", (10.75, 2.2), (0.22, 0.22, 0.04), 4.23, col, lamp_mat)
    add_box("Gate2_GuardBooth_RedWhiteHeaderRed", (8.5, 0.25), (3.9, 0.14, 0.55), 4.45, col, red)
    add_box("Gate2_GuardBooth_RedWhiteHeaderWhite", (8.5, 0.22), (3.9, 0.12, 0.28), 5.0, col, pil)
    add_box("Gate2_GuardBooth_BlueNoticeBoard", (10.62, 1.15), (0.10, 1.35, 1.10), 1.45, col, blue)
    add_box("Gate2_GuardBooth_NoticeFrame", (10.66, 1.15), (0.05, 1.48, 1.24), 1.38, col, pil)
    gb_glass = [
        ((8.5, 0.07, 2.45), (3.20, 0.05, 1.32), (0, 0, 0)),
        ((10.61, 2.45, 2.45), (0.05, 1.20, 1.32), (0, 0, 0)),
        ((10.61, 2.55, 1.12), (0.05, 0.92, 2.15), (0, 0, 0)),
    ]
    gb_frames = [
        ((8.5, 0.03, 3.13), (3.34, 0.12, 0.08), (0, 0, 0)),
        ((8.5, 0.03, 1.77), (3.34, 0.12, 0.08), (0, 0, 0)),
        ((8.5, 0.04, 2.45), (0.06, 0.08, 1.32), (0, 0, 0)),
        ((7.45, 0.04, 2.45), (0.05, 0.08, 1.32), (0, 0, 0)),
        ((9.55, 0.04, 2.45), (0.05, 0.08, 1.32), (0, 0, 0)),
        ((6.88, 0.03, 2.45), (0.08, 0.12, 1.40), (0, 0, 0)),
        ((10.12, 0.03, 2.45), (0.08, 0.12, 1.40), (0, 0, 0)),
        ((10.64, 2.45, 3.13), (0.10, 1.30, 0.08), (0, 0, 0)),
        ((10.64, 2.45, 1.77), (0.10, 1.30, 0.08), (0, 0, 0)),
        ((10.64, 2.55, 2.22), (0.10, 1.06, 0.08), (0, 0, 0)),
        ((10.64, 2.08, 1.12), (0.10, 0.07, 2.20), (0, 0, 0)),
        ((10.64, 3.02, 1.12), (0.10, 0.07, 2.20), (0, 0, 0)),
        ((10.66, 2.22, 1.05), (0.04, 0.05, 0.36), (0, 0, 0)),
    ]
    gb_sills = [
        ((8.5, -0.04, 1.70), (3.44, 0.24, 0.08), (0, 0, 0)),
        ((10.70, 2.45, 1.70), (0.22, 1.36, 0.08), (0, 0, 0)),
    ]
    gb_desk = [
        ((8.5, 0.42, 1.65), (2.80, 0.56, 0.06), (0, 0, 0)),
        ((8.5, 0.48, 1.92), (0.48, 0.06, 0.32), (0, 0, 0)),
    ]
    add_batched_boxes("Gate2_GuardBooth_Windows", gb_glass, col, glass)
    add_batched_boxes("Gate2_GuardBooth_Frames", gb_frames, col, iron)
    add_batched_boxes("Gate2_GuardBooth_Sills", gb_sills, col, pil)
    add_batched_boxes("Gate2_GuardBooth_Desk", gb_desk, col, wood)
    assets.place("ac_outdoor_unit", "Gate2_GuardBooth_AC", (6.26, 2.25, 2.65), -90.0, col)
    add_rainwater_downspouts("Gate2_GuardBooth_Downspout", [(6.34, 3.36, 1.0)], 0.05, 4.28, col, pil, iron)
    nb = P("mat_wall_light_grey")
    add_box("WestNeighbor_Massing", (-8.2, 7.5), (15.6, 14.5, 8.2), 0.0, col, nb, grey)
    wb, wf = [], []
    for fz in (1.0, 4.4):
        for k in range(5):
            wx = -14.4 + k * 3.2
            wb.append(((wx, 0.2, fz + 1.0), (2.0, 0.06, 1.9), (0, 0, 0)))
            wf.append(((wx, 0.18, fz + 2.0), (2.2, 0.1, 0.1), (0, 0, 0)))
    add_batched_boxes("WestNeighbor_Windows", wb, col, glass)
    add_batched_boxes("WestNeighbor_WindowFrames", wf, col, iron)
    add_box("WestNeighbor_ShopSign", (-8.2, 0.12), (8.0, 0.1, 0.8), 3.4, col, blue)
    add_box("WestNeighbor_Parapet", (-8.2, 7.5), (15.8, 14.7, 0.4), 8.2, col, nb)
    bx, by = 64.2, -3.15
    for sx in (-1.6, 1.6):
        for sy in (-0.65, 0.65):
            add_box(f"BusStop_Post_{sx}_{sy}", (bx + sx, by + sy), (0.08, 0.08, 2.6), 0.0, col, iron)
    add_box("BusStop_Roof", (bx, by), (3.6, 1.7, 0.1), 2.6, col, blue)
    add_box("BusStop_BackGlass", (bx, by + 0.65), (3.1, 0.05, 1.7), 0.7, col, glass)
    add_box("BusStop_Bench", (bx, by + 0.4), (2.4, 0.4, 0.07), 0.45, col, iron)
    add_box("BusStop_Sign", (bx + 2.2, by), (0.1, 0.5, 0.7), 2.4, col, red)
    add_cylinder("BusStop_SignPole", (bx + 2.2, by), 0.04, 0.0, 2.4, 8, col, iron)

    add_box("FLC1_Body", (144.0, 7.2), (14.0, 13.6, 4.2), 0.0, col, cream, grey)
    add_box("FLC1_RoofSlab", (144.0, 7.2), (14.4, 14.0, 0.16), 4.2, col, grey)
    fg, ff = [], []
    for k in range(5):
        fx = 138.6 + k * 2.7
        fg.append(((fx, 0.38, 1.6), (2.4, 0.06, 2.3), (0, 0, 0)))
        ff.append(((fx, 0.34, 2.8), (2.55, 0.1, 0.1), (0, 0, 0)))
        ff.append(((fx, 0.34, 0.42), (2.55, 0.1, 0.1), (0, 0, 0)))
        ff.append(((fx - 1.25, 0.34, 1.6), (0.07, 0.1, 2.4), (0, 0, 0)))
    ff.append(((151.0 - 1.25, 0.34, 1.6), (0.07, 0.1, 2.4), (0, 0, 0)))
    add_batched_boxes("FLC1_StorefrontGlass", fg, col, glass)
    add_batched_boxes("FLC1_StorefrontFrames", ff, col, iron)
    add_box("FLC1_BlueSignage", (144.0, 0.3), (12.0, 0.18, 0.9), 3.1, col, blue)
    add_box("FLC1_SignAccent", (144.0, 0.2), (12.0, 0.1, 0.12), 3.0, col, pil)
    add_box("FLC1_BlueEntryAwning", (144.0, -0.15), (5.0, 1.0, 0.07), 2.9, col, blue, rot_xyz_deg=(-10, 0, 0))


def _get_sanh_a_glow_mat() -> bpy.types.Material:
    name = "mat_sanh_a_warm_glow"
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        warm = (1.0, 0.90, 0.72, 1.0)
        bsdf.inputs["Base Color"].default_value = warm
        bsdf.inputs["Roughness"].default_value = 0.20
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = warm
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 14.0
    return mat


def _add_sanh_a_area_light(
    name: str,
    loc_xyz: tuple[float, float, float],
    size_xy: tuple[float, float],
    energy: float,
    col,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = size_xy[0]
    ldata.size_y = size_xy[1]
    ldata.energy = energy
    ldata.color = (1.0, 0.89, 0.72)
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = loc_xyz
    lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    col.objects.link(lobj)
    return lobj


def add_sanh_a_interior(P, col, assets: AssetLibrary):
    cream = P("mat_wall_block_a_cream")
    pcream = P("mat_pillar_white")
    terra = P("mat_wall_terracotta")
    red_run = P("mat_stairs_red_runner")
    iron = P("mat_metal_iron_black")
    charcoal = P("mat_wall_louver_charcoal", "mat_metal_iron_black")
    gold_mat = P("mat_gold_frieze", "mat_wall_colonial_ochre")
    marble = P("mat_ground_sanh_b_marble")
    glow_mat = _get_sanh_a_glow_mat()
    blue = P("mat_metal_shed_blue")
    sign_red = P("mat_sign_red_header")

    cx0, cx1, cy0, cy1 = 59.52, 94.78, 24.62, 39.98
    z_fl = Z_L1 + 0.025
    add_box("SanhA_MarbleFloor", (0.5 * (cx0 + cx1), 0.5 * (cy0 + cy1)), (cx1 - cx0, cy1 - cy0, 0.026), Z_L1, col, marble)

    for k, (cx_, cy_) in enumerate(((68.0, 30.0), (85.0, 30.0), (68.0, 36.0), (85.0, 36.0))):
        add_detailed_portico_column(f"SanhA_InnerColumn{k}", (cx_, cy_), 0.50, z_fl, 16.95, col, pcream, pcream)

    mx, my = 76.5, 31.5
    if "mat_sanh_a_compass" in P._m:
        add_uv_quad("SanhA_CompassMedallionUV", (mx, my, Z_L1 + 0.056), 6.6, 6.6, 0.0, col, P("mat_sanh_a_compass"), pitch_deg=-90.0)
    else:
        add_cylinder("SanhA_CompassMedallion", (mx, my), 3.3, z_fl, z_fl + 0.03, 32, col, red_run)
        add_cylinder("SanhA_CompassMedallionInner", (mx, my), 2.6, z_fl + 0.03, z_fl + 0.05, 32, col, gold_mat)
        pts = [((mx, my, z_fl + 0.06), (6.8, 0.18 if k % 2 == 0 else 0.1, 0.02), (0, 0, k * 45)) for k in range(4)]
        add_batched_boxes("SanhA_CompassPointers", pts, col, pcream)

    granite_border, brass_border = [], []
    half_g = 3.68
    for sgn in (-1.0, 1.0):
        granite_border.append(((mx, my + sgn * half_g, z_fl + 0.012), (half_g * 2.0 + 0.42, 0.42, 0.020), (0, 0, 0)))
        granite_border.append(((mx + sgn * half_g, my, z_fl + 0.012), (0.42, half_g * 2.0 - 0.42, 0.020), (0, 0, 0)))
        brass_border.append(((mx, my + sgn * 3.40, z_fl + 0.017), (6.92, 0.10, 0.018), (0, 0, 0)))
        brass_border.append(((mx + sgn * 3.40, my, z_fl + 0.017), (0.10, 6.72, 0.018), (0, 0, 0)))
        brass_border.append(((mx, my + sgn * 3.94, z_fl + 0.017), (8.00, 0.08, 0.018), (0, 0, 0)))
        brass_border.append(((mx + sgn * 3.94, my, z_fl + 0.017), (0.08, 7.84, 0.018), (0, 0, 0)))
    for sx in (-3.68, 3.68):
        for sy in (-3.68, 3.68):
            brass_border.append(((mx + sx, my + sy, z_fl + 0.019), (0.28, 0.28, 0.018), (0, 0, 45)))
    for col_x in (68.0, 85.0):
        granite_border.append(((col_x, 33.0, z_fl + 0.010), (0.24, 13.8, 0.016), (0, 0, 0)))
    add_batched_boxes("SanhA_CompassGraniteFrame", granite_border, col, charcoal)
    add_batched_boxes("SanhA_CompassBrassInlay", brass_border, col, gold_mat)

    wainscot_base, wainscot_panels, wall_pilasters, cornice_trim, sconce_metal, sconce_glow = [], [], [], [], [], []
    north_xs = (61.5, 68.0, 72.4, 80.6, 85.0, 93.2)
    wainscot_base.append(((0.5 * (cx0 + cx1), cy1 - 0.06, z_fl + 0.13), (cx1 - cx0 - 0.2, 0.12, 0.26), (0, 0, 0)))
    wainscot_panels.append(((0.5 * (cx0 + cx1), cy1 - 0.05, z_fl + 1.48), (cx1 - cx0 - 0.2, 0.14, 0.12), (0, 0, 0)))
    wainscot_panels.append(((0.5 * (cx0 + cx1), cy1 - 0.03, z_fl + 0.85), (cx1 - cx0 - 0.2, 0.07, 1.16), (0, 0, 0)))
    for a, b in zip(north_xs[:-1], north_xs[1:]):
        pw = b - a - 0.95
        if pw > 0.6:
            wainscot_panels.append(((0.5 * (a + b), cy1 - 0.075, z_fl + 0.85), (pw, 0.04, 0.82), (0, 0, 0)))
    for px in north_xs:
        wall_pilasters.append(((px, cy1 - 0.12, z_fl + 0.34), (0.78, 0.28, 0.68), (0, 0, 0)))
        wall_pilasters.append(((px, cy1 - 0.09, 10.55), (0.62, 0.20, 12.15), (0, 0, 0)))
        wall_pilasters.append(((px, cy1 - 0.13, 16.58), (0.84, 0.30, 0.44), (0, 0, 0)))
        sconce_metal.append(((px, cy1 - 0.22, 6.85), (0.14, 0.14, 0.34), (0, 0, 0)))
        sconce_glow.append(((px, cy1 - 0.24, 7.12), (0.18, 0.16, 0.24), (0, 0, 0)))

    for wx, sgn in ((cx0 + 0.06, 1.0), (cx1 - 0.06, -1.0)):
        wainscot_base.append(((wx, 0.5 * (cy0 + cy1), z_fl + 0.13), (0.12, cy1 - cy0 - 0.2, 0.26), (0, 0, 0)))
        wainscot_panels.append(((wx, 0.5 * (cy0 + cy1), z_fl + 1.48), (0.14, cy1 - cy0 - 0.2, 0.12), (0, 0, 0)))
        for py in (27.2, 31.5, 35.8, 39.2):
            wall_pilasters.append(((wx + sgn * 0.08, py, z_fl + 0.34), (0.28, 0.76, 0.68), (0, 0, 0)))
            wall_pilasters.append(((wx + sgn * 0.06, py, 10.55), (0.20, 0.60, 12.15), (0, 0, 0)))
            wall_pilasters.append(((wx + sgn * 0.09, py, 16.58), (0.30, 0.82, 0.44), (0, 0, 0)))

    cornice_trim.append(((0.5 * (cx0 + cx1), cy1 - 0.18, 16.78), (cx1 - cx0, 0.42, 0.38), (0, 0, 0)))
    cornice_trim.append(((0.5 * (cx0 + cx1), cy0 + 0.18, 16.78), (cx1 - cx0, 0.42, 0.38), (0, 0, 0)))
    cornice_trim.append(((cx0 + 0.18, 0.5 * (cy0 + cy1), 16.78), (0.42, cy1 - cy0, 0.38), (0, 0, 0)))
    cornice_trim.append(((cx1 - 0.18, 0.5 * (cy0 + cy1), 16.78), (0.42, cy1 - cy0, 0.38), (0, 0, 0)))
    add_batched_boxes("SanhA_WainscotPlinth", wainscot_base, col, terra)
    add_batched_boxes("SanhA_WainscotMoldings", wainscot_panels, col, pcream)
    add_batched_boxes("SanhA_WallPilasters", wall_pilasters, col, pcream)
    add_batched_boxes("SanhA_PerimeterCornice", cornice_trim, col, pcream)
    add_batched_boxes("SanhA_WallSconceMounts", sconce_metal, col, gold_mat)
    add_batched_boxes("SanhA_WallSconceGlobes", sconce_glow, col, glow_mat)

    add_box("SanhA_CofferedCeilingDeck", (0.5 * (cx0 + cx1), 0.5 * (cy0 + cy1)), (cx1 - cx0 - 0.1, cy1 - cy0 - 0.1, 0.24), 17.16, col, cream)
    c_beams, c_lights, c_bezels = [], [], []
    beam_xs = (63.75, 68.0, 72.25, 76.5, 80.75, 85.0, 89.8)
    beam_ys = (27.3, 30.0, 33.0, 36.0, 38.0)
    for bx in beam_xs:
        bw = 0.62 if bx in (68.0, 85.0) else 0.36
        bh = 0.56 if bx in (68.0, 85.0) else 0.34
        c_beams.append(((bx, 0.5 * (cy0 + cy1), 17.16 - bh * 0.5), (bw, cy1 - cy0 - 0.15, bh), (0, 0, 0)))
    for by in beam_ys:
        bw = 0.62 if by in (30.0, 36.0) else 0.36
        bh = 0.56 if by in (30.0, 36.0) else 0.34
        c_beams.append(((0.5 * (cx0 + cx1), by, 17.16 - bh * 0.5), (cx1 - cx0 - 0.15, bw, bh), (0, 0, 0)))
    for x_a, x_b in zip(beam_xs[:-1], beam_xs[1:]):
        for y_a, y_b in zip(beam_ys[:-1], beam_ys[1:]):
            lx, ly = 0.5 * (x_a + x_b), 0.5 * (y_a + y_b)
            c_bezels.append(((lx, ly, 17.13), (0.62, 0.62, 0.06), (0, 0, 0)))
            c_lights.append(((lx, ly, 17.11), (0.48, 0.48, 0.05), (0, 0, 0)))
    add_batched_boxes("SanhA_CeilingCofferBeams", c_beams, col, pcream)
    add_batched_boxes("SanhA_CeilingLightBezels", c_bezels, col, gold_mat)
    add_batched_boxes("SanhA_CeilingFlushLights", c_lights, col, glow_mat)

    chand_metal, chand_globes = [], []
    for ch_x, ch_y, drop_z in ((76.5, 33.0, 12.2), (72.25, 33.0, 13.0), (80.75, 33.0, 13.0)):
        rod_h = 17.16 - drop_z
        chand_metal.append(((ch_x, ch_y, drop_z + rod_h * 0.5), (0.06, 0.06, rod_h), (0, 0, 0)))
        chand_metal.append(((ch_x, ch_y, drop_z + 0.35), (1.35, 1.35, 0.08), (0, 0, 45)))
        chand_metal.append(((ch_x, ch_y, drop_z), (0.85, 0.85, 0.08), (0, 0, 0)))
        chand_globes.append(((ch_x, ch_y, drop_z - 0.16), (0.34, 0.34, 0.30), (0, 0, 0)))
        for a_idx in range(6):
            ang = math.radians(a_idx * 60.0)
            gx = ch_x + math.cos(ang) * 0.62
            gy = ch_y + math.sin(ang) * 0.62
            chand_metal.append(((gx, gy, drop_z + 0.25), (0.04, 0.04, 0.24), (0, 0, 0)))
            chand_globes.append(((gx, gy, drop_z + 0.10), (0.20, 0.20, 0.22), (0, 0, 0)))
    add_batched_boxes("SanhA_PendantChandeliers_Brass", chand_metal, col, gold_mat)
    add_batched_boxes("SanhA_PendantChandeliers_Globes", chand_globes, col, glow_mat)

    _add_sanh_a_area_light("SanhA_AreaLight_Center", (76.5, 31.8, 13.5), (7.5, 5.0), 2600.0, col)
    _add_sanh_a_area_light("SanhA_AreaLight_StairHonor", (82.5, 34.8, 12.8), (6.5, 4.2), 2500.0, col, (24.0, -14.0, 0.0))

    crest_x, crest_y = 76.5, cy1 - 0.08
    add_box("SanhA_HonorWall_Backing", (crest_x, crest_y - 0.04), (7.10, 0.10, 4.10), 5.85, col, red_run)
    crest_trim = [
        ((crest_x, crest_y - 0.11, 9.98), (7.38, 0.14, 0.16), (0, 0, 0)),
        ((crest_x, crest_y - 0.11, 5.80), (7.38, 0.14, 0.16), (0, 0, 0)),
        ((crest_x - 3.62, crest_y - 0.11, 7.90), (0.16, 0.14, 4.24), (0, 0, 0)),
        ((crest_x + 3.62, crest_y - 0.11, 7.90), (0.16, 0.14, 4.24), (0, 0, 0)),
        ((crest_x, crest_y - 0.12, 10.22), (4.20, 0.16, 0.32), (0, 0, 0)),
    ]
    add_batched_boxes("SanhA_HonorWall_GoldFrame", crest_trim, col, gold_mat)
    add_cylinder("SanhA_Crest_GoldRing", (crest_x, crest_y - 0.12), 0.72, 8.20, 8.32, 24, col, gold_mat)
    add_box("SanhA_Crest_Shield", (crest_x, crest_y - 0.13), (1.05, 0.08, 1.05), 7.80, col, blue, rot_xyz_deg=(0, 45, 0))
    add_box("SanhA_Crest_GoldStar", (crest_x, crest_y - 0.18), (0.48, 0.06, 0.48), 8.08, col, gold_mat, rot_xyz_deg=(0, 45, 0))
    if "mat_sign_gate1_title" in P._m:
        add_uv_quad("SanhA_HonorWall_TitleUV", (crest_x, crest_y - 0.13, 6.72), 6.20, 1.15, 0.0, col, P("mat_sign_gate1_title"))
    for sgn, btag in ((-1.0, "W"), (1.0, "E")):
        bx_b = crest_x + sgn * 4.55
        add_box(f"SanhA_CeremonialBanner_{btag}", (bx_b, crest_y - 0.08), (1.05, 0.06, 3.60), 6.05, col, sign_red)
        add_box(f"SanhA_BannerRod_{btag}", (bx_b, crest_y - 0.10), (1.28, 0.08, 0.08), 9.65, col, gold_mat)
        add_box(f"SanhA_BannerTrim_{btag}", (bx_b, crest_y - 0.10), (1.05, 0.07, 0.12), 6.05, col, gold_mat)

    add_box("SanhA_ElevatorShaft", (64.5, 37.2), (3.6, 3.6, 12.8), z_fl, col, red_run)
    add_box("SanhA_ElevatorFrame", (64.5, 35.34), (3.15, 0.14, 2.68), z_fl, col, gold_mat)
    add_box("SanhA_ElevatorDoors", (64.5, 35.36), (2.92, 0.10, 2.50), z_fl, col, iron)
    for k, ex in enumerate((63.72, 65.28)):
        add_box(f"SanhA_ElevatorDoor{k}", (ex, 35.30), (1.20, 0.08, 2.40), z_fl, col, P("mat_wall_light_grey"))

    st_x, st_w = 90.0, 5.0
    st_y0, st_y1 = 39.6, 33.6
    st_z0, st_z1 = Z_L1, 8.30
    n_st = 20
    add_stepped_stair_flight("SanhA_GraniteStair", st_x, st_w, st_y0, st_y1, st_z0, st_z1, n_st, col, terra)
    nosings = []
    dy_s = (st_y1 - st_y0) / n_st
    dz_s = (st_z1 - st_z0) / n_st
    for i in range(n_st):
        yn = st_y0 + i * dy_s
        zn = st_z0 + (i + 1) * dz_s
        nosings.append(((st_x, yn, zn - 0.01), (st_w + 0.02, 0.055, 0.036), (0, 0, 0)))
    add_batched_boxes("SanhA_GraniteStair_Nosings", nosings, col, marble)

    balusters_in, rails_in, newels_in = [], [], []
    for sgn, stag in ((-1.0, "W"), (1.0, "E")):
        rx = st_x + sgn * (st_w * 0.5 + 0.08)
        add_sloped_ramp(f"SanhA_StairStringer{stag}", rx, 0.22, st_y0, st_y1, st_z0 + 0.15, st_z1 + 0.15, 0.45, col, pcream)
        add_sloped_ramp(f"SanhA_StairHandrail{stag}", rx, 0.09, st_y0, st_y1, st_z0 + 1.12, st_z1 + 1.12, 0.07, col, gold_mat)
        add_sloped_ramp(f"SanhA_StairShoeRail{stag}", rx, 0.07, st_y0, st_y1, st_z0 + 0.24, st_z1 + 0.24, 0.05, col, iron)
        n_bal = 30
        for b_i in range(1, n_bal):
            frac = b_i / n_bal
            by = st_y0 + (st_y1 - st_y0) * frac
            bz_lo = st_z0 + (st_z1 - st_z0) * frac + 0.20
            balusters_in.append(((rx, by, bz_lo + 0.45), (0.035, 0.035, 0.90), (0, 0, 0)))
            if b_i % 3 == 0:
                rails_in.append(((rx, by, bz_lo + 0.45), (0.07, 0.07, 0.07), (0, 0, 45)))
        for ny_p, nz_p in ((st_y0, st_z0), (st_y1, st_z1)):
            newels_in.append(((rx, ny_p, nz_p + 0.62), (0.18, 0.18, 1.24), (0, 0, 0)))
            rails_in.append(((rx, ny_p, nz_p + 1.30), (0.20, 0.20, 0.16), (0, 0, 45)))
    add_batched_boxes("SanhA_StairBalusters", balusters_in, col, iron)
    add_batched_boxes("SanhA_StairNewelPosts", newels_in, col, pcream)
    add_batched_boxes("SanhA_StairBrassAccents", rails_in, col, gold_mat)

    add_box("SanhA_MezzanineLanding", (91.0, 31.6), (7.4, 4.0, 0.28), 8.02, col, cream)
    add_balustrade_strip("SanhA_MezzanineRailW", (87.35, 33.6), (87.35, 29.65), 8.30, 1.02, 0.55, col, pcream)
    add_balustrade_strip("SanhA_MezzanineRailS", (87.35, 29.65), (94.65, 29.65), 8.30, 1.02, 0.55, col, pcream)

    for idx_p, (px_, py_) in enumerate((
        (73.1, 25.45),
        (79.9, 25.45),
        (66.4, 25.45),
        (86.6, 25.45),
        (71.4, 38.85),
        (81.6, 38.85),
        (86.5, 38.85),
    )):
        assets.place("potted_bougainvillea", f"SanhA_LobbyPlant_{idx_p:02d}", (px_, py_, z_fl + 0.01), idx_p * 52.0, col, (0.95, 0.95, 1.05))


def build_block_a(spec, buildings, P, col, assets: AssetLibrary):
    ba = buildings["bldg_block_a"]
    terra, cream, pcream = P("mat_wall_terracotta"), P("mat_wall_block_a_cream"), P("mat_pillar_white")
    mint, slate, iron = P("mat_wall_mint_plaster"), P("mat_roof_mansard_slate"), P("mat_metal_iron_black")
    charcoal = P("mat_wall_louver_charcoal", "mat_metal_iron_black")
    gl_dark, gl_blue, gl_can = P("mat_glass_dark_curtain"), P("mat_glass_stair_blue"), P("mat_glass_canopy")
    poly_can = P("mat_canopy_poly_cyan", "mat_glass_canopy")
    red_run, grass, sign_red = P("mat_stairs_red_runner"), P("mat_ground_grass"), P("mat_sign_red_header")
    blue = P("mat_metal_shed_blue")
    lamp_mat = P("mat_lamp_globe", "mat_pillar_white")
    gold_mat = P("mat_gold_frieze", "mat_wall_colonial_ochre")

    poly = ba["polygonXY_m"]
    add_extruded_polygon("BlockA_GroundApron", poly, 0.0, 0.12, col, P("mat_ground_sidewalk"))
    W0, W1 = 24.5, 58.9
    E0, E1 = 95.4, 128.6
    WY0, WY1 = 19.4, 33.2
    EY0, EY1 = 18.9, 33.1
    wcy, wry = (WY0 + WY1) / 2, (WY1 - WY0) / 2
    ecy, ery = (EY0 + EY1) / 2, (EY1 - EY0) / 2

    def wing_poly(x_near, x_far, y0, y1, apse_cx, apse_rx, west):
        apse = arc_pts(apse_cx, (y0 + y1) / 2, apse_rx, (y1 - y0) / 2, 90, 270, 20) if west else arc_pts(apse_cx, (y0 + y1) / 2, apse_rx, (y1 - y0) / 2, -90, 90, 20)
        if west:
            return [(x_far, y1)] + apse + [(x_far, y0)]
        return [(x_near, y0)] + apse + [(x_near, y1)]

    wp = wing_poly(W0, W1, WY0, WY1, W0, W0 - 17.4, True)
    ep = wing_poly(E0, E1, EY0, EY1, E1, 135.6 - E1, False)
    add_extruded_polygon("BlockA_L1_SlabW", wp, 3.75, Z_L1, col, cream)
    add_extruded_polygon("BlockA_L1_SlabE", ep, 3.75, Z_L1, col, cream)
    add_box("BlockA_L1_SlabC", (76.5, 32.3), (36.5, 16.6, 0.4), 3.75, col, cream)
    add_box("BlockA_WestWing_Body", ((W0 + 0.06 + W1 - 0.06) / 2, (WY0 + WY1) / 2), (W1 - W0 - 0.12, WY1 - WY0, Z_EAVE - Z_L1 - 0.04), Z_L1, col, cream)
    add_box("BlockA_EastWing_Body", ((E0 + 0.06 + E1 - 0.06) / 2, (EY0 + EY1) / 2), (E1 - E0 - 0.12, EY1 - EY0, Z_EAVE - Z_L1 - 0.04), Z_L1, col, cream)
    add_curved_prism("BlockA_WestApse", (W0, wcy), W0 - 17.4, wry, Z_L1, Z_EAVE - 0.04, 90, 270, 20, col, cream)
    add_curved_prism("BlockA_EastApse", (E1, ecy), 135.6 - E1, ery, Z_L1, Z_EAVE - 0.04, -90, 90, 20, col, cream)
    add_curved_prism("BlockA_WestApse_Ground", (W0, wcy), W0 - 17.4, wry, 0.0, 3.75, 90, 270, 20, col, terra)
    add_curved_prism("BlockA_EastApse_Ground", (E1, ecy), 135.6 - E1, ery, 0.0, 3.75, -90, 90, 20, col, terra)

    glass_arc, mull_arc, band_arc = [], [], []
    for name, cx, cy, rx, ry, a0, a1 in (
        ("W", W0, wcy, W0 - 17.4 + 0.06, wry + 0.06, 95, 265),
        ("E", E1, ecy, 135.6 - E1 + 0.06, ery + 0.06, -85, 85),
    ):
        for fz in FLOORS:
            arc_boxes(cx, cy, rx, ry, a0, a1, 17, fz + 0.9 + 1.0, 2.0, 0.08, glass_arc)
            arc_boxes(cx, cy, rx + 0.05, ry + 0.05, a0, a1, 17, fz + 0.9 - 0.07, 0.14, 0.24, band_arc)
            arc_boxes(cx, cy, rx + 0.06, ry + 0.06, a0, a1, 17, fz + 2.98, 0.14, 0.26, band_arc)
        arc_boxes(cx, cy, rx + 0.12, ry + 0.12, a0, a1, 20, Z_EAVE - 0.04, 0.22, 0.30, band_arc)
        arc_posts(cx, cy, rx + 0.03, ry + 0.03, a0, a1, 17, FLOORS[0] + 0.9, FLOORS[-1] + 2.96, 0.1, mull_arc)
    add_batched_boxes("BlockA_Apse_CurvedWindowBands", glass_arc, col, gl_dark)
    add_batched_boxes("BlockA_Apse_CurvedSillLintels", band_arc, col, pcream)
    add_batched_boxes("BlockA_Apse_CurvedMullions", mull_arc, col, iron)

    for tag, bx_, by_, rx, ry in (("W", 37.4, 19.45, 4.2, 2.2), ("E", 113.5, 18.95, 4.7, 2.7)):
        add_curved_prism(f"BlockA_StairBay{tag}_GroundBase", (bx_, by_), rx, ry, 0.0, 0.95, 180, 360, 22, col, terra)
        add_curved_prism(f"BlockA_StairBay{tag}_GroundCream", (bx_, by_), rx, ry, 0.95, Z_L1, 180, 360, 22, col, cream)
        add_curved_prism(f"BlockA_StairBay{tag}_UpperCreamDrum", (bx_, by_), rx, ry, Z_L1, FLOORS[3], 180, 360, 22, col, cream)
        add_curved_prism(f"BlockA_StairBay{tag}_L5LoggiaInner", (bx_, by_), rx - 1.05, ry - 0.85, FLOORS[3], Z_EAVE, 180, 360, 18, col, gl_dark)
        add_curved_prism(f"BlockA_StairBay{tag}_L5FloorSlab", (bx_, by_), rx + 0.06, ry + 0.06, FLOORS[3] - 0.16, FLOORS[3] + 0.04, 180, 360, 22, col, cream)
        add_curved_prism(f"BlockA_StairBay{tag}_RoofSlab", (bx_, by_), rx + 0.14, ry + 0.14, Z_EAVE - 0.34, Z_EAVE + 0.02, 180, 360, 22, col, pcream)

        bands, loggia_rail, cornice_b = [], [], []
        for fz in (Z_L1, 8.3, 12.45, FLOORS[3]):
            arc_boxes(bx_, by_, rx + 0.06, ry + 0.06, 180, 360, 22, fz, 0.16, 0.18, bands)
        arc_boxes(bx_, by_, rx + 0.20, ry + 0.20, 180, 360, 22, Z_EAVE - 0.02, 0.28, 0.34, cornice_b)
        arc_boxes(bx_, by_, rx + 0.04, ry + 0.04, 180, 360, 22, FLOORS[3] + 0.52, 0.96, 0.16, loggia_rail)
        arc_boxes(bx_, by_, rx + 0.10, ry + 0.10, 180, 360, 22, FLOORS[3] + 1.04, 0.12, 0.24, cornice_b)
        arc_posts(bx_, by_, rx - 0.06, ry - 0.06, 195, 345, 5, FLOORS[3], Z_EAVE - 0.30, 0.28, cornice_b)
        add_batched_boxes(f"BlockA_StairBay{tag}_HorizMoldings", bands, col, pcream)
        add_batched_boxes(f"BlockA_StairBay{tag}_L5Parapet", loggia_rail, col, cream)
        add_batched_boxes(f"BlockA_StairBay{tag}_WhiteCornices", cornice_b, col, pcream)

        ay = by_ - ry - 0.04
        gw = 2.05
        gz0, gz1 = Z_L1 + 0.28, FLOORS[3] - 0.18
        gh = gz1 - gz0
        gzc = 0.5 * (gz0 + gz1)
        g_panes, g_frames, g_alu, g_awnings = [], [], [], []
        g_panes.append(((bx_, ay + 0.02, gzc), (gw, 0.08, gh), (0, 0, 0)))
        g_frames.append(((bx_, ay - 0.05, gz1 + 0.09), (gw + 0.34, 0.24, 0.18), (0, 0, 0)))
        g_frames.append(((bx_, ay - 0.05, gz0 - 0.09), (gw + 0.34, 0.24, 0.18), (0, 0, 0)))
        for sx in (-gw * 0.5 - 0.07, gw * 0.5 + 0.07):
            g_frames.append(((bx_ + sx, ay - 0.03, gzc), (0.12, 0.18, gh + 0.16), (0, 0, 0)))
        for sx in (-gw * 0.5 + 0.02, 0.0, gw * 0.5 - 0.02):
            g_alu.append(((bx_ + sx, ay - 0.05, gzc), (0.05, 0.07, gh), (0, 0, 0)))
        for fz in (Z_L1 + 0.28, 8.3, 12.45):
            for dz in (1.25, 2.55, 3.85):
                tz = fz + dz
                if tz < gz1 - 0.15:
                    g_alu.append(((bx_, ay - 0.05, tz), (gw + 0.02, 0.08, 0.06), (0, 0, 0)))
            aw_z = fz + 2.15
            if aw_z < gz1 - 0.5:
                g_awnings.append(((bx_, ay - 0.22, aw_z), (gw - 0.14, 0.05, 0.92), (-24.0, 0.0, 0.0)))
                g_alu.append(((bx_, ay - 0.23, aw_z - 0.42), (gw - 0.10, 0.08, 0.06), (-24.0, 0.0, 0.0)))
                g_frames.append(((bx_, ay - 0.08, aw_z + 0.52), (gw + 0.14, 0.20, 0.08), (0, 0, 0)))
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterGlassStrip", g_panes, col, gl_blue)
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterAwningVents", g_awnings, col, gl_blue)
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterGlassFrame", g_frames, col, pcream)
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterAluMullions", g_alu, col, iron)

    loft("BlockA_WestWing_Mansard", wp, scale_top(wp, 2.5, keep_x=W1), Z_EAVE, Z_WING, col, slate)
    loft("BlockA_EastWing_Mansard", ep, scale_top(ep, 2.5, keep_x=E0), Z_EAVE, Z_WING, col, slate)
    add_mansard_standing_seams("BlockA_WestWing_MansardSeams", W0, WY0, W1, WY1, 2.5, Z_EAVE, Z_WING, 1.55, col, charcoal, skip_east=True, skip_west=True)
    add_mansard_standing_seams("BlockA_EastWing_MansardSeams", E0, EY0, E1, EY1, 2.5, Z_EAVE, Z_WING, 1.55, col, charcoal, skip_east=True, skip_west=True)

    dm_boxes, dm_glass_boxes, dm_mulls = [], [], []
    inset = 2.5
    dormer_xs_w = [26.8, 30.8, 44.2, 48.2, 52.2, 56.2]
    dormer_xs_e = [97.4, 101.4, 105.4, 120.2, 124.2, 127.6]
    d_idx = 0
    for d_list, y0, y1 in ((dormer_xs_w, WY0, WY1), (dormer_xs_e, EY0, EY1)):
        for x in d_list:
            for ysl, sgn in ((y0 + inset * 0.36, -1), (y1 - inset * 0.36, 1)):
                zb = Z_EAVE + 1.15
                z_sp = zb + 1.15
                dm_boxes.append(((x, ysl, zb + 0.57), (1.56, 1.05, 1.15), (0, 0, 0)))
                dm_boxes.append(((x, ysl + sgn * 0.24, zb - 0.08), (1.88, 0.90, 0.18), (0, 0, 0)))
                dm_boxes.append(((x, ysl + sgn * 0.58, z_sp + 0.80), (0.24, 0.26, 0.32), (0, 0, 0)))
                dm_glass_boxes.append(((x, ysl + sgn * 0.54, zb + 0.58), (0.98, 0.06, 1.12), (0, 0, 0)))
                dm_mulls.append(((x, ysl + sgn * 0.57, zb + 0.58), (0.07, 0.08, 1.12), (0, 0, 0)))
                dm_mulls.append(((x, ysl + sgn * 0.57, z_sp), (1.02, 0.08, 0.07), (0, 0, 0)))
                add_semicircular_disc_y(f"BlockA_DormerTop_{d_idx}", x, ysl, z_sp, 0.78, 1.05, col, pcream, segments=12)
                add_semicircular_arch_band(f"BlockA_DormerArch_{d_idx}", x, ysl + sgn * 0.52, z_sp, 0.50, 0.86, 0.22, col, pcream, segments=12)
                add_semicircular_disc_y(f"BlockA_DormerGlassTop_{d_idx}", x, ysl + sgn * 0.54, z_sp, 0.49, 0.06, col, gl_dark, segments=12)
                d_idx += 1
    add_batched_boxes("BlockA_Mansard_WhiteArchedDormers", dm_boxes, col, pcream)
    add_batched_boxes("BlockA_Mansard_DormerGlass", dm_glass_boxes, col, gl_dark)
    add_batched_boxes("BlockA_Mansard_DormerMullions", dm_mulls, col, pcream)

    cx0, cx1, cy0, cy1 = 58.9, 95.4, 24.0, 40.6
    sh = 0.6
    add_box("BlockA_Center_WestWall", (cx0 + sh / 2, (cy0 + cy1) / 2), (sh, cy1 - cy0, Z_EAVE - Z_L1), Z_L1, col, cream)
    add_box("BlockA_Center_EastWall", (cx1 - sh / 2, (cy0 + cy1) / 2), (sh, cy1 - cy0, Z_EAVE - Z_L1), Z_L1, col, cream)
    add_box("BlockA_Center_NorthWall", ((cx0 + cx1) / 2, cy1 - sh / 2), (cx1 - cx0 - 2.0 * sh, sh, Z_EAVE - Z_L1), Z_L1, col, cream)
    add_box("BlockA_Center_Ceiling", ((cx0 + cx1) / 2, (cy0 + cy1) / 2), (cx1 - cx0 - 0.12, cy1 - cy0 - 0.12, 0.5), Z_EAVE - 0.56, col, cream)

    pier_spans = [
        (cx0, 62.05),
        (64.35, 68.00),
        (71.20, 73.70),
        (79.30, 81.80),
        (85.00, 88.65),
        (90.95, cx1),
    ]
    for idx_p, (px0, px1) in enumerate(pier_spans):
        add_box(f"BlockA_FrontPier_{idx_p}", (0.5 * (px0 + px1), cy0 + 0.30), (px1 - px0, 0.60, Z_EAVE - Z_L1), Z_L1, col, cream)
    add_box("BlockA_FrontSpandrel_OuterL", (63.20, cy0 + 0.30), (2.30, 0.60, Z_EAVE - 16.50), 16.50, col, cream)
    add_box("BlockA_FrontSpandrel_OuterR", (89.80, cy0 + 0.30), (2.30, 0.60, Z_EAVE - 16.50), 16.50, col, cream)
    add_smooth_arch_spandrel("BlockA_FrontSpandrel_ArchL", 68.00, 71.20, cy0, 0.60, 11.40, Z_EAVE, 69.60, 1.60, col, cream, segments=18)
    add_smooth_arch_spandrel("BlockA_FrontSpandrel_ArchC", 73.70, 79.30, cy0, 0.60, 11.40, Z_EAVE, 76.50, 2.80, col, cream, segments=22)
    add_smooth_arch_spandrel("BlockA_FrontSpandrel_ArchR", 81.80, 85.00, cy0, 0.60, 11.40, Z_EAVE, 83.40, 1.60, col, cream, segments=18)

    rust = []
    for px0, px1 in pier_spans:
        pw = px1 - px0
        pm = 0.5 * (px0 + px1)
        z_r = Z_L1 + 0.32
        while z_r < 17.8:
            rust.append(((pm, cy0 - 0.025, z_r), (pw - 0.08, 0.05, 0.44), (0, 0, 0)))
            z_r += 0.54
    add_batched_boxes("BlockA_Portico_RusticationCourses", rust, col, cream)

    add_arched_glass_portal(
        "BlockA_Portico_ArchCenter",
        76.50,
        cy0 + 0.30,
        5.60,
        Z_L1 + 0.04,
        11.40,
        col,
        gl_blue,
        pcream,
        pcream,
        segments=24,
        radial_spokes=7,
        transom_zs=[6.85, 9.15],
        has_double_door=True,
    )
    for tag_a, ax_ in (("Left", 69.60), ("Right", 83.40)):
        add_arched_glass_portal(
            f"BlockA_Portico_Arch{tag_a}",
            ax_,
            cy0 + 0.30,
            3.20,
            Z_L1 + 0.04,
            11.40,
            col,
            gl_blue,
            pcream,
            pcream,
            segments=18,
            radial_spokes=5,
            transom_zs=[6.85, 9.15],
            has_double_door=False,
        )

    strip_g, strip_f = [], []
    for ox_ in (63.20, 89.80):
        sh_h = 16.50 - (Z_L1 + 0.20)
        sz_c = Z_L1 + 0.20 + sh_h * 0.5
        strip_g.append(((ox_, cy0 + 0.32, sz_c), (2.26, 0.08, sh_h), (0, 0, 0)))
        strip_f.append(((ox_, cy0 + 0.22, 16.58), (2.60, 0.24, 0.20), (0, 0, 0)))
        strip_f.append(((ox_, cy0 + 0.22, Z_L1 + 0.14), (2.60, 0.24, 0.18), (0, 0, 0)))
        strip_f.append(((ox_ - 1.22, cy0 + 0.22, sz_c), (0.20, 0.22, sh_h + 0.20), (0, 0, 0)))
        strip_f.append(((ox_ + 1.22, cy0 + 0.22, sz_c), (0.20, 0.22, sh_h + 0.20), (0, 0, 0)))
        strip_f.append(((ox_, cy0 + 0.26, sz_c), (0.08, 0.12, sh_h), (0, 0, 0)))
        for tz in (6.85, 9.15, 11.45, 13.85):
            strip_f.append(((ox_, cy0 + 0.26, tz), (2.30, 0.12, 0.10), (0, 0, 0)))
    add_batched_boxes("BlockA_Portico_OuterGlassStrips", strip_g, col, gl_blue)
    add_batched_boxes("BlockA_Portico_OuterStripFrames", strip_f, col, pcream)

    add_box("BlockA_Portico_NoticeBoardW", (59.62, 21.8), (0.10, 2.6, 1.65), Z_L1 + 1.15, col, blue)
    add_box("BlockA_Portico_NoticeFrameW", (59.60, 21.8), (0.14, 2.78, 1.82), Z_L1 + 1.07, col, pcream)
    add_box("BlockA_Portico_NoticeBoardE", (94.68, 21.8), (0.10, 2.6, 1.65), Z_L1 + 1.15, col, blue)
    add_box("BlockA_Portico_NoticeFrameE", (94.70, 21.8), (0.14, 2.78, 1.82), Z_L1 + 1.07, col, pcream)

    top_b, top_t = inset_rect(cx0 - 0.55, 19.0, cx1 + 0.55, cy1, 2.1)
    loft("BlockA_CentralPavilion_MansardLower", top_b, top_t, Z_EAVE + 0.10, Z_WING, col, slate)
    ub, ut = inset_rect(cx0 + 1.55, 21.1, cx1 - 1.55, cy1 - 2.1, 3.2)
    loft("BlockA_CentralPavilion_MansardCap", ub, ut, Z_WING, Z_DOME, col, slate)
    add_mansard_standing_seams("BlockA_CentralPavilion_LowerSeams", cx0 - 0.55, 19.0, cx1 + 0.55, cy1, 2.1, Z_EAVE + 0.10, Z_WING, 1.35, col, charcoal)
    add_mansard_standing_seams("BlockA_CentralPavilion_CapSeams", cx0 + 1.55, 21.1, cx1 - 1.55, cy1 - 2.1, 3.2, Z_WING, Z_DOME, 1.25, col, charcoal)
    add_box("BlockA_CentralPavilion_StepCornice", (77.15, 29.8), (cx1 - cx0 - 2.8, cy1 - 20.9, 0.24), Z_WING - 0.12, col, pcream)
    add_box("BlockA_CentralPavilion_RidgeTrim", (77.15, 29.8), (cx1 - cx0 - 9.4, cy1 - 27.2, 0.16), Z_DOME - 0.04, col, pcream)

    ped_cx, ped_z = 76.50, 20.92
    ped_r_in = 4.15
    add_semicircular_disc_y("BlockA_CentralPediment_Tympanum", ped_cx, 19.65, ped_z, ped_r_in + 0.10, 2.10, col, cream, segments=28)
    add_semicircular_arch_band("BlockA_CentralPediment_InnerMold", ped_cx, 18.60, ped_z, ped_r_in, ped_r_in + 0.36, 0.48, col, pcream, segments=28)
    add_semicircular_arch_band("BlockA_CentralPediment_OuterCornice", ped_cx, 18.42, ped_z, ped_r_in + 0.32, ped_r_in + 0.88, 0.72, col, pcream, segments=28)
    add_semicircular_arch_band("BlockA_CentralPediment_BackCap", ped_cx, 19.75, ped_z, ped_r_in + 0.10, ped_r_in + 0.82, 2.00, col, pcream, segments=28)
    ped_shoulders = [
        ((ped_cx - ped_r_in - 0.95, 18.70, ped_z + 0.16), (1.90, 1.35, 0.36), (0, 0, 0)),
        ((ped_cx + ped_r_in + 0.95, 18.70, ped_z + 0.16), (1.90, 1.35, 0.36), (0, 0, 0)),
        ((ped_cx, 18.85, ped_z - 0.02), (ped_r_in * 2.0 + 2.2, 1.10, 0.24), (0, 0, 0)),
    ]
    add_batched_boxes("BlockA_CentralPediment_Shoulders", ped_shoulders, col, pcream)

    for tag, px in (("W", 63.6), ("E", 89.4)):
        add_box(f"BlockA_RoofPenthouse_{tag}_Body", (px, 37.8), (4.8, 3.8, 2.35), Z_EAVE, col, pcream, P("mat_roof_concrete_grey"))
        add_box(f"BlockA_RoofPenthouse_{tag}_Parapet", (px, 37.8), (5.05, 4.05, 0.22), Z_EAVE + 2.35, col, pcream)
        add_box(f"BlockA_RoofPenthouse_{tag}_Coping", (px, 37.8), (5.20, 4.20, 0.08), Z_EAVE + 2.57, col, iron)
        add_box(f"BlockA_RoofPenthouse_{tag}_Louver", (px, 35.86), (1.8, 0.08, 1.2), Z_EAVE + 0.55, col, iron)

    plinth_y0, plinth_y1 = 17.6, 24.0
    add_box("BlockA_Portico_TerracottaPlinth", (76.5, (plinth_y0 + plinth_y1) / 2), (36.0, plinth_y1 - plinth_y0, Z_L1 - 0.12), 0.0, col, terra)
    add_box("BlockA_Portico_PlinthCornice", (76.5, (plinth_y0 + plinth_y1) / 2 - 0.1), (36.6, plinth_y1 - plinth_y0 + 0.2, 0.12), Z_L1 - 0.12, col, pcream)
    add_box("BlockA_Portico_Floor", (76.5, (plinth_y0 + plinth_y1) / 2), (36.0, plinth_y1 - plinth_y0, 0.04), Z_L1, col, P("mat_ground_sanh_b_marble"))
    add_box("BlockA_Portico_SideReturnW", (59.2, 21.7), (0.65, 4.9, Z_EAVE - Z_L1), Z_L1, col, cream)
    add_box("BlockA_Portico_SideReturnE", (95.1, 21.7), (0.65, 4.9, Z_EAVE - Z_L1), Z_L1, col, cream)

    col_dxs = (-14.6, -9.0, -3.4, 3.4, 9.0, 14.6)
    for k, dx in enumerate(col_dxs):
        add_detailed_portico_column(f"BlockA_PorticoColumn{k}", (76.5 + dx, 19.2), 0.68, Z_L1, 18.35, col, pcream, pcream)

    add_box("BlockA_Portico_ArchitraveLo", (77.15, 19.2), (36.5, 1.65, 0.30), 18.35, col, pcream)
    add_box("BlockA_Portico_ArchitraveReveal", (77.15, 19.16), (36.6, 1.72, 0.06), 18.65, col, charcoal)
    add_box("BlockA_Portico_ArchitraveHi", (77.15, 19.10), (36.95, 1.94, 0.24), 18.71, col, pcream)
    add_box("BlockA_Portico_Frieze", (77.15, 19.28), (36.6, 1.32, 1.30), 18.95, col, cream)
    frieze_frame = [
        ((77.15, 18.54, 18.99), (36.8, 0.22, 0.09), (0, 0, 0)),
        ((77.15, 18.54, 20.20), (36.8, 0.22, 0.09), (0, 0, 0)),
        ((59.35, 18.54, 19.60), (0.42, 0.22, 1.24), (0, 0, 0)),
        ((94.95, 18.54, 19.60), (0.42, 0.22, 1.24), (0, 0, 0)),
    ]
    add_batched_boxes("BlockA_Portico_FriezeFrame", frieze_frame, col, pcream)
    add_box("BlockA_Portico_TitleRecessBacking", (76.50, 18.58), (31.6, 0.06, 1.06), 19.06, col, pcream)
    title_font = _pick_font_path(FONT_SANS_CANDIDATES)
    add_3d_text_mesh(
        "BlockA_Portico_3DGoldTitle",
        "TRƯỜNG ĐẠI HỌC SƯ PHẠM THÀNH PHỐ HỒ CHÍ MINH",
        (76.50, 18.46, 19.58),
        30.0,
        0.16,
        0.014,
        title_font,
        col,
        gold_mat,
    )
    if "mat_sign_letter_a" in P._m:
        add_uv_quad("BlockA_WestWall_SignA_UV", (17.24, wcy, 13.8), 2.8, 2.8, -90.0, col, P("mat_sign_letter_a"))
    else:
        sign_a = [
            ((17.32, wcy - 0.55, 13.8), (0.12, 0.24, 2.5), (16, 0, 0)),
            ((17.32, wcy + 0.55, 13.8), (0.12, 0.24, 2.5), (-16, 0, 0)),
            ((17.32, wcy, 13.45), (0.12, 1.15, 0.24), (0, 0, 0)),
        ]
        add_batched_boxes("BlockA_WestWall_BlackSignA", sign_a, col, iron)

    add_box("BlockA_Portico_CorniceBed", (77.15, 19.05), (37.2, 2.25, 0.26), 20.25, col, pcream)
    add_box("BlockA_Portico_DentilShadowReveal", (77.15, 18.14), (36.8, 0.16, 0.24), 20.26, col, charcoal)
    dentils = []
    dx_cur = 58.95
    while dx_cur <= 95.35:
        dentils.append(((dx_cur, 17.95, 20.38), (0.19, 0.24, 0.22), (0, 0, 0)))
        dx_cur += 0.40
    for m_x in range(60, 95, 2):
        dentils.append(((float(m_x), 17.82, 20.47), (0.28, 0.42, 0.12), (0, 0, 0)))
    add_batched_boxes("BlockA_Portico_Dentils", dentils, col, pcream)
    add_box("BlockA_Portico_CorniceCap", (77.15, 18.92), (37.8, 2.68, 0.42), 20.51, col, pcream)

    add_box("BlockA_PorticoCeiling", (77.15, 21.4), (36.5, 5.4, 0.26), 18.54, col, cream)
    coffers = [
        ((77.15, 19.35, 18.38), (36.2, 0.48, 0.36), (0, 0, 0)),
        ((77.15, 21.55, 18.38), (36.2, 0.38, 0.30), (0, 0, 0)),
        ((77.15, 23.75, 18.38), (36.2, 0.48, 0.36), (0, 0, 0)),
    ]
    for dx in col_dxs:
        coffers.append(((76.5 + dx, 21.55, 18.36), (0.60, 4.78, 0.38), (0, 0, 0)))
    downlights, light_bezels = [], []
    for a, b in zip(col_dxs[:-1], col_dxs[1:]):
        mx = 76.5 + 0.5 * (a + b)
        bay_w = (b - a) - 0.72
        for ly in (20.45, 22.65):
            coffers.append(((mx, ly - 0.80, 18.48), (bay_w, 0.14, 0.14), (0, 0, 0)))
            coffers.append(((mx, ly + 0.80, 18.48), (bay_w, 0.14, 0.14), (0, 0, 0)))
            coffers.append(((mx - bay_w * 0.5 + 0.07, ly, 18.48), (0.14, 1.46, 0.14), (0, 0, 0)))
            coffers.append(((mx + bay_w * 0.5 - 0.07, ly, 18.48), (0.14, 1.46, 0.14), (0, 0, 0)))
            light_bezels.append(((mx, ly, 18.51), (0.56, 0.56, 0.06), (0, 0, 0)))
            downlights.append(((mx, ly, 18.48), (0.42, 0.42, 0.07), (0, 0, 0)))
    add_batched_boxes("BlockA_Portico_CofferedBeams", coffers, col, pcream)
    add_batched_boxes("BlockA_Portico_DownlightBezels", light_bezels, col, iron)
    add_batched_boxes("BlockA_Portico_Downlights", downlights, col, lamp_mat)

    add_balustrade_strip("BlockA_Portico_BalustradeW", (59.0, 17.8), (69.4, 17.8), Z_L1, 1.0, 0.7, col, pcream)
    add_balustrade_strip("BlockA_Portico_BalustradeE", (83.6, 17.8), (94.0, 17.8), Z_L1, 1.0, 0.7, col, pcream)
    add_balustrade_strip("BlockA_Portico_BalustradeSideW", (59.0, 17.8), (59.0, 23.6), Z_L1, 1.0, 0.7, col, pcream)
    add_balustrade_strip("BlockA_Portico_BalustradeSideE", (94.0, 17.8), (94.0, 23.6), Z_L1, 1.0, 0.7, col, pcream)

    sx0, sx1 = 69.5, 83.5
    wst = sx1 - sx0
    add_stepped_stair_flight("BlockA_GrandStairs_Lower", 76.5, wst, 9.6, 13.2, 0.0, 2.07, 12, col, pcream)
    add_box("BlockA_GrandStairs_MidLanding", (76.5, 14.1), (wst, 1.8, 2.07), 0.0, col, pcream)
    add_stepped_stair_flight("BlockA_GrandStairs_Upper", 76.5, wst, 15.0, 17.6, 2.07, Z_L1, 13, col, pcream)
    add_box("BlockA_GrandStairs_MidLandingTop", (76.5, 14.1), (wst, 1.8, 0.03), 2.072, col, P("mat_ground_sanh_b_marble"))
    add_box("BlockA_GrandStairs_MasonryPlinth", (76.5, 12.0), (wst + 1.6, 6.0, 0.35), 0.0, col, terra)

    stair_nosings = []
    for y_s0, y_s1, z_s0, z_s1, n_s in ((9.6, 13.2, 0.0, 2.07, 12), (15.0, 17.6, 2.07, Z_L1, 13)):
        dy_st = (y_s1 - y_s0) / n_s
        dz_st = (z_s1 - z_s0) / n_s
        for i_s in range(n_s):
            ys_e = y_s0 + i_s * dy_st - 0.035
            zs_e = z_s0 + (i_s + 1) * dz_st + 0.012
            stair_nosings.append(((76.5, ys_e, zs_e), (wst + 0.02, 0.06, 0.042), (0, 0, 0)))
    add_batched_boxes("BlockA_GrandStairs_StepNosings", stair_nosings, col, pcream)

    four_lanes = ((71.325, 2.35), (74.775, 2.35), (78.225, 2.35), (81.675, 2.35))
    for k, (rx_, rw_) in enumerate(four_lanes):
        add_stepped_stair_flight(f"BlockA_Stairs_RunnerLo{k}", rx_, rw_, 9.565, 13.165, 0.028, 2.098, 12, col, red_run, solid_base=False)
        add_stepped_stair_flight(f"BlockA_Stairs_RunnerUp{k}", rx_, rw_, 14.965, 17.565, 2.098, Z_L1 + 0.028, 13, col, red_run, solid_base=False)
        add_box(f"BlockA_Stairs_RunnerLand{k}", (rx_, 14.1), (rw_, 1.82, 0.03), 2.104, col, red_run)

    stair_balusters, stair_collars = [], []
    for sgn, name in ((-1, "W"), (1, "E")):
        cxw = 76.5 + sgn * (wst / 2 + 0.28)
        add_sloped_ramp(f"BlockA_StairCheek{name}_Lo", cxw, 0.54, 9.6, 13.2, 0.96, 2.86, 2.95, col, pcream)
        add_sloped_ramp(f"BlockA_StairCheek{name}_Up", cxw, 0.54, 15.0, 17.6, 3.06, 4.96, 3.05, col, pcream)
        add_box(f"BlockA_StairCheek{name}_Mid", (cxw, 14.1), (0.54, 1.8, 2.86), 0.0, col, pcream)
        add_sloped_ramp(f"BlockA_StairCoping{name}_Lo", cxw, 0.64, 9.58, 13.22, 1.07, 2.97, 0.09, col, red_run)
        add_sloped_ramp(f"BlockA_StairCoping{name}_Up", cxw, 0.64, 14.98, 17.62, 3.17, 5.07, 0.09, col, red_run)
        add_box(f"BlockA_StairCopingMid{name}", (cxw, 14.1), (0.64, 1.82, 0.10), 2.88, col, red_run)
        add_sloped_ramp(f"BlockA_Handrail{name}_Lo", cxw, 0.08, 9.6, 13.2, 2.04, 3.94, 0.06, col, iron)
        add_sloped_ramp(f"BlockA_Handrail{name}_LoShoe", cxw, 0.06, 9.6, 13.2, 1.18, 3.08, 0.04, col, iron)
        add_sloped_ramp(f"BlockA_Handrail{name}_Up", cxw, 0.08, 15.0, 17.6, 4.14, 6.04, 0.06, col, iron)
        add_sloped_ramp(f"BlockA_Handrail{name}_UpShoe", cxw, 0.06, 15.0, 17.6, 3.28, 5.18, 0.04, col, iron)
        add_box(f"BlockA_HandrailMid{name}", (cxw, 14.1), (0.08, 1.8, 0.06), 3.98, col, iron)
        add_box(f"BlockA_HandrailMidShoe{name}", (cxw, 14.1), (0.06, 1.8, 0.04), 3.08, col, iron)
        for seg_y0, seg_y1, seg_z0, seg_z1, nb in ((9.65, 13.15, 1.16, 3.04, 18), (13.30, 14.90, 3.06, 3.06, 8), (15.05, 17.55, 3.26, 5.12, 13)):
            for ib in range(nb + 1):
                fr = ib / nb
                yy = seg_y0 + (seg_y1 - seg_y0) * fr
                zb = seg_z0 + (seg_z1 - seg_z0) * fr
                is_newel = ib in (0, nb)
                sz_xy = 0.08 if is_newel else 0.032
                bh = 0.96 if is_newel else 0.88
                stair_balusters.append(((cxw, yy, zb + bh * 0.5), (sz_xy, sz_xy, bh), (0, 0, 0)))
                if is_newel:
                    stair_collars.append(((cxw, yy, zb + bh + 0.06), (0.11, 0.11, 0.11), (0, 0, 45)))
                elif ib % 2 == 0:
                    stair_collars.append(((cxw, yy, zb + bh * 0.5), (0.06, 0.06, 0.06), (0, 45, 0)))
    add_batched_boxes("BlockA_GrandStairs_TurnedBalusters", stair_balusters, col, iron)
    add_batched_boxes("BlockA_GrandStairs_BalusterFinials", stair_collars, col, iron)

    for sgn, name in ((-1, "W"), (1, "E")):
        pcx = 76.5 + sgn * (wst / 2 + 0.55)
        a0, a1 = (180, 270) if sgn < 0 else (270, 360)
        add_curved_prism(f"BlockA_Planter{name}_Plinth", (pcx, 17.4), 7.22, 7.22, 0.0, 0.16, a0, a1, 20, col, pcream)
        add_curved_prism(f"BlockA_Planter{name}_Bed", (pcx, 17.4), 7.0, 7.0, 0.16, 0.56, a0, a1, 20, col, terra, grass)
        add_curved_prism(f"BlockA_Planter{name}_Soil", (pcx, 17.4), 6.68, 6.68, 0.52, 0.62, a0, a1, 20, col, grass)
        arc_b = []
        arc_boxes(pcx, 17.4, 7.06, 7.06, a0, a1, 20, 0.58, 0.10, 0.34, arc_b)
        arc_boxes(pcx, 17.4, 7.02, 7.02, a0, a1, 20, 0.66, 0.07, 0.24, arc_b)
        add_batched_boxes(f"BlockA_Planter{name}_Coping", arc_b, col, pcream)
        for k in range(5):
            ang = math.radians(a0 + 10 + k * (a1 - a0 - 20) / 4)
            rr = 3.0 + (k % 2) * 1.8
            assets.place("hedge_bush", f"BlockA_Planter{name}_Shrub{k}", (pcx + rr * math.cos(ang), 17.4 + rr * math.sin(ang), 0.56), k * 65.0, col, (0.78, 0.78, 0.88))

    for idx, (ux, uy, uz) in enumerate([
        (69.22, 9.25, 0.0),
        (83.78, 9.25, 0.0),
        (69.22, 14.1, 3.0),
        (83.78, 14.1, 3.0),
        (69.22, 17.55, Z_L1 + 0.04),
        (83.78, 17.55, Z_L1 + 0.04),
        (62.5, 18.2, Z_L1 + 0.04),
        (68.1, 18.2, Z_L1 + 0.04),
        (84.9, 18.2, Z_L1 + 0.04),
        (90.5, 18.2, Z_L1 + 0.04),
    ]):
        assets.place("potted_bougainvillea", f"BlockA_BougainvilleaUrn_{idx:02d}", (ux, uy, uz), idx * 45.0, col)

    add_sanh_a_interior(P, col, assets)

    sk, cor = [], []
    for fz in FLOORS:
        for nm, x0, x1, y in (("W", 25.0, 58.5, WY1), ("E", 96.0, 128.0, EY1)):
            cor.append((((x0 + x1) / 2, y + 0.9, fz - 0.14), (x1 - x0, 1.8, 0.28), (0, 0, 0)))
    add_batched_boxes("BlockA_North_BalconySlabs", cor, col, cream)
    for fz in FLOORS:
        add_balustrade_strip(f"BlockA_North_BalcRailW_{fz}", (25.0, WY1 + 1.75), (58.5, WY1 + 1.75), fz, 1.05, 0.9, col, pcream)
        add_balustrade_strip(f"BlockA_North_BalcRailE_{fz}", (96.0, EY1 + 1.75), (128.0, EY1 + 1.75), fz, 1.05, 0.9, col, pcream)

    for nm, (p0, p1) in {
        "SouthW1": ((26.0, WY0), (33.0, WY0)),
        "SouthW2": ((42.0, WY0), (58.5, WY0)),
        "SouthE1": ((96.0, EY0), (108.2, EY0)),
        "SouthE2": ((118.8, EY0), (128.0, EY0)),
    }.items():
        add_detailed_window_facade_strip(f"BlockA_Win_{nm}", p0, p1, FLOORS, 2.0, 1.3, 3.1, 0.9, col, pcream, iron, gl_dark, cream)
    for nm, (p0, p1) in {"NorthW": ((58.5, WY1), (25.0, WY1)), "NorthE": ((128.0, EY1), (96.0, EY1)), "NorthC": ((95.0, cy1), (60.0, cy1))}.items():
        add_detailed_window_facade_strip(f"BlockA_Win_{nm}", p0, p1, FLOORS, 2.0, 1.3, 3.1, 0.9, col, pcream, iron, gl_dark, cream)
    add_balustrade_strip("BlockA_L4_LoggiaW1", (25.5, WY0 - 0.5), (33.0, WY0 - 0.5), FLOORS[3], 1.05, 0.65, col, pcream)
    add_balustrade_strip("BlockA_L4_LoggiaW2", (42.0, WY0 - 0.5), (58.5, WY0 - 0.5), FLOORS[3], 1.05, 0.65, col, pcream)
    add_balustrade_strip("BlockA_L4_LoggiaE1", (96.0, EY0 - 0.5), (108.2, EY0 - 0.5), FLOORS[3], 1.05, 0.65, col, pcream)
    add_balustrade_strip("BlockA_L4_LoggiaE2", (118.8, EY0 - 0.5), (128.2, EY0 - 0.5), FLOORS[3], 1.05, 0.65, col, pcream)
    add_batched_boxes(
        "BlockA_L4_LoggiaSlab",
        [
            ((29.25, WY0 - 0.25, FLOORS[3] - 0.14), (7.6, 0.65, 0.28), (0, 0, 0)),
            ((50.25, WY0 - 0.25, FLOORS[3] - 0.14), (16.5, 0.65, 0.28), (0, 0, 0)),
            ((102.1, EY0 - 0.25, FLOORS[3] - 0.14), (12.2, 0.65, 0.28), (0, 0, 0)),
            ((123.5, EY0 - 0.25, FLOORS[3] - 0.14), (9.4, 0.65, 0.28), (0, 0, 0)),
        ],
        col,
        cream,
    )
    wing_pilasters = []
    for px in (25.8, 29.4, 33.0, 42.2, 46.2, 50.2, 54.2, 58.2):
        wing_pilasters.append(((px, WY0 - 0.14, (Z_L1 + Z_EAVE) * 0.5), (0.48, 0.28, Z_EAVE - Z_L1), (0, 0, 0)))
    for px in (96.2, 100.2, 104.2, 108.2, 118.8, 123.4, 128.0):
        wing_pilasters.append(((px, EY0 - 0.14, (Z_L1 + Z_EAVE) * 0.5), (0.48, 0.28, Z_EAVE - Z_L1), (0, 0, 0)))
    add_batched_boxes("BlockA_Wing_WhitePilasters", wing_pilasters, col, pcream)

    str_boxes, coping_boxes = [], []
    for fz in (8.3, 12.45, 16.6):
        for x0, x1, y in ((26.0, 58.9, WY0), (95.4, 128.0, EY0)):
            str_boxes.append((((x0 + x1) / 2, y - 0.06, fz - 0.55), (x1 - x0, 0.2, 0.22), (0, 0, 0)))
        for x0, x1, y in ((25.0, 58.9, WY1), (95.4, 128.0, EY1)):
            str_boxes.append((((x0 + x1) / 2, y + 0.06, fz - 0.55), (x1 - x0, 0.2, 0.22), (0, 0, 0)))
    for x0, x1, y in ((24.5, 58.9, WY0), (95.4, 128.6, EY0)):
        str_boxes.append((((x0 + x1) / 2, y - 0.2, Z_EAVE - 0.2), (x1 - x0, 0.6, 0.4), (0, 0, 0)))
        coping_boxes.append((((x0 + x1) / 2, y - 0.36, Z_EAVE + 0.04), (x1 - x0 + 0.2, 0.34, 0.12), (0, 0, 0)))
    for x0, x1, y in ((24.5, 58.9, WY1), (95.4, 128.6, EY1), (cx0, cx1, cy1)):
        str_boxes.append((((x0 + x1) / 2, y + 0.16, Z_EAVE - 0.18), (x1 - x0, 0.46, 0.34), (0, 0, 0)))
        coping_boxes.append((((x0 + x1) / 2, y + 0.28, Z_EAVE + 0.04), (x1 - x0 + 0.2, 0.28, 0.12), (0, 0, 0)))
    add_batched_boxes("BlockA_Stringcourses_Cornices", str_boxes, col, pcream)
    add_batched_boxes("BlockA_ParapetCopingTrim", coping_boxes, col, charcoal)

    add_rainwater_downspouts(
        "BlockA_Downspouts",
        [
            (25.0, WY0 - 0.14, -1.0),
            (33.4, WY0 - 0.14, -1.0),
            (41.6, WY0 - 0.14, -1.0),
            (58.5, WY0 - 0.14, -1.0),
            (95.8, EY0 - 0.14, -1.0),
            (108.6, EY0 - 0.14, -1.0),
            (118.4, EY0 - 0.14, -1.0),
            (128.3, EY0 - 0.14, -1.0),
            (25.2, WY1 + 0.14, 1.0),
            (58.5, WY1 + 0.14, 1.0),
            (95.8, EY1 + 0.14, 1.0),
            (128.1, EY1 + 0.14, 1.0),
        ],
        0.14,
        Z_EAVE - 0.06,
        col,
        pcream,
        iron,
    )

    pil_boxes_n, pil_boxes_s, caps = [], [], []
    uplight_mounts, uplight_globes = [], []
    xs_n = [27.0 + i * (57.5 - 27.0) / 7 for i in range(8)] + [96.5 + i * (127.0 - 96.5) / 7 for i in range(8)]
    xs_s = [26.5, 30.5, 44.5, 48.5, 52.5, 56.5, 97.0, 101.0, 105.0, 122.0, 126.0, 128.0]
    for x in xs_n:
        pil_boxes_n.append(((x, 32.7, 1.9), (0.7, 0.7, 3.8), (0, 0, 0)))
        caps.append(((x, 32.7, 3.9), (0.9, 0.9, 0.2), (0, 0, 0)))
    for x in xs_s:
        y = 19.9 if x < 60 else 19.5
        pil_boxes_s.append(((x, y, 1.9), (0.7, 0.7, 3.8), (0, 0, 0)))
        caps.append(((x, y, 3.9), (0.9, 0.9, 0.2), (0, 0, 0)))
        uplight_mounts.append(((x, y - 0.39, 2.55), (0.14, 0.12, 0.32), (0, 0, 0)))
        uplight_globes.append(((x, y - 0.41, 2.74), (0.12, 0.10, 0.10), (0, 0, 0)))
        uplight_globes.append(((x, y - 0.41, 2.36), (0.12, 0.10, 0.10), (0, 0, 0)))
    add_batched_boxes("BlockA_ColonnadeNorthPillars16", pil_boxes_n, col, terra)
    add_batched_boxes("BlockA_ColonnadeSouthPillars12", pil_boxes_s, col, terra)
    add_batched_boxes("BlockA_ColonnadePillarCaps", caps, col, pcream)
    for x in (59.5, 93.8):
        add_box(f"BlockA_PorticoGroundPillar{x}", (x, 18.4), (1.0, 1.0, Z_L1 - 0.12), 0.0, col, terra)
        uplight_mounts.append(((x, 17.86, 2.65), (0.18, 0.14, 0.38), (0, 0, 0)))
        uplight_globes.append(((x, 17.84, 2.88), (0.16, 0.12, 0.12), (0, 0, 0)))
    add_batched_boxes("BlockA_Colonnade_UplightMounts", uplight_mounts, col, iron)
    add_batched_boxes("BlockA_Colonnade_UplightGlobes", uplight_globes, col, lamp_mat)

    for nm, x0, x1 in (("West", 28.0, 54.0), ("East", 98.0, 124.0)):
        add_box(f"BlockA_{nm}ClassroomCore", ((x0 + x1) / 2, 26.8), (x1 - x0, 8.2, 3.75), 0.0, col, terra)
        for i in range(7):
            add_cylinder(f"BlockA_{nm}CreamInnerColumn{i}", (x0 + 1.5 + i * (x1 - x0 - 3.0) / 6, 21.6), 0.26, 0.0, 3.75, 10, col, P("mat_wall_cream_white"))

    for f_idx, fz in enumerate(FLOORS):
        ac_z = fz + 0.85
        for x_ac in (28.5, 34.5, 46.5, 52.5):
            assets.place("ac_outdoor_unit", f"BlockA_AC_NW_{f_idx}_{x_ac:.0f}", (x_ac, WY1 + 0.24, ac_z), 180.0, col)
        for x_ac in (100.5, 106.5, 118.5, 124.5):
            assets.place("ac_outdoor_unit", f"BlockA_AC_NE_{f_idx}_{x_ac:.0f}", (x_ac, EY1 + 0.24, ac_z), 180.0, col)
    bays_w = [(32.0, "ĐOÀN-HỘI", blue), (41.0, "IT CENTER", blue), (50.0, "TT NGOẠI NGỮ", blue)]
    bays_e = [(104.0, "AGRIBANK", sign_red), (112.0, "ATM", sign_red), (120.0, "PHÒNG KHOA", blue)]
    bay_glass, bay_frame, bay_signs_b, bay_signs_r = [], [], [], []
    for lst in (bays_w, bays_e):
        for x, label, smat in lst:
            bay_glass.append(((x, 22.62, 1.5), (2.2, 0.08, 2.1), (0, 0, 0)))
            bay_frame.append(((x, 22.56, 2.64), (2.5, 0.2, 0.14), (0, 0, 0)))
            bay_frame.append(((x - 1.2, 22.56, 1.5), (0.1, 0.2, 2.3), (0, 0, 0)))
            bay_frame.append(((x + 1.2, 22.56, 1.5), (0.1, 0.2, 2.3), (0, 0, 0)))
            bay_frame.append(((x, 22.56, 1.5), (0.06, 0.2, 2.2), (0, 0, 0)))
            (bay_signs_r if smat is sign_red else bay_signs_b).append(((x, 22.5, 3.1), (2.4, 0.1, 0.5), (0, 0, 0)))
    add_batched_boxes("BlockA_Core_RecessedGlassBays", bay_glass, col, gl_dark)
    add_batched_boxes("BlockA_Core_BayFrames", bay_frame, col, iron)
    add_batched_boxes("BlockA_Core_BlueSigns", bay_signs_b, col, blue)
    add_batched_boxes("BlockA_Core_RedSigns", bay_signs_r, col, sign_red)

    bull_frames, bull_backs, bull_glass = [], [], []
    for bx_n in (36.5, 45.5, 108.0, 116.0):
        bull_frames.append(((bx_n, 22.62, 1.80), (2.15, 0.14, 1.38), (0, 0, 0)))
        bull_frames.append(((bx_n, 22.52, 2.52), (2.28, 0.26, 0.08), (0, 0, 0)))
        bull_backs.append(((bx_n, 22.57, 1.80), (1.96, 0.05, 1.18), (0, 0, 0)))
        bull_glass.append(((bx_n, 22.53, 1.80), (1.98, 0.03, 1.20), (0, 0, 0)))
    add_batched_boxes("BlockA_Colonnade_BulletinFrames", bull_frames, col, iron)
    add_batched_boxes("BlockA_Colonnade_BulletinBacks", bull_backs, col, pcream)
    add_batched_boxes("BlockA_Colonnade_BulletinGlass", bull_glass, col, gl_can)

    for k, (cx_, yy) in enumerate(((46.0, 21.8), (34.0, 21.8), (106.0, 21.4), (118.0, 21.4))):
        gl, rib = [], []
        w = 5.4
        segs = ((28, 0.0, 3.64), (20, 0.62, 3.40), (12, 1.24, 3.22), (6, 1.86, 3.10), (2, 2.48, 3.04))
        for p, yo, z in segs:
            ys_c = yy - 2.90 + yo
            gl.append(((cx_, ys_c, z), (w, 0.68, 0.055), (-p, 0, 0)))
            for dx in (-w / 2, -w / 4, 0.0, w / 4, w / 2):
                rib.append(((cx_ + dx, ys_c, z - 0.03), (0.055, 0.72, 0.09), (-p, 0, 0)))
        rib.append(((cx_, yy - 3.24, 3.74), (w + 0.08, 0.09, 0.11), (0, 0, 0)))
        rib.append(((cx_, yy - 0.14, 3.02), (w + 0.08, 0.10, 0.12), (0, 0, 0)))
        for dx in (-w / 2 + 0.25, 0.0, w / 2 - 0.25):
            rib.append(((cx_ + dx, yy - 1.15, 2.86), (0.075, 2.15, 0.075), (24, 0, 0)))
            rib.append(((cx_ + dx, yy - 0.25, 2.40), (0.10, 0.14, 0.85), (0, 0, 0)))
        add_batched_boxes(f"BlockA_CurvedPolyCanopy{k}", gl, col, poly_can)
        add_batched_boxes(f"BlockA_CurvedCanopyBrackets{k}", rib, col, iron)

    add_box("FrontYard_IHeartHCMUE_Plinth", (100.0, 9.0), (7.4, 1.0, 0.7), 0.0, col, terra)
    add_box("FrontYard_IHeartHCMUE_Backplate", (100.0, 9.3), (7.0, 0.3, 2.0), 0.7, col, pcream)
    gb = []
    x = 96.9
    glyph_boxes("I", x, 1.0, 0.45, 1.2, 0.2, 9.1, gb)
    heart = [((x + 1.15, 9.1, 1.85), (0.3, 0.12, 0.3), (0, 45, 0)), ((x + 1.4, 9.1, 1.85), (0.3, 0.12, 0.3), (0, 45, 0)),
             ((x + 1.27, 9.1, 1.55), (0.38, 0.12, 0.38), (0, 45, 0))]
    x += 1.8
    for ch in "HCMUE":
        glyph_boxes(ch, x, 1.0, 0.8, 1.2, 0.18, 9.1, gb)
        x += 1.0
    add_batched_boxes("FrontYard_IHeartHCMUE_Letters", gb, col, red_run)
    add_batched_boxes("FrontYard_IHeartHCMUE_Heart", [((97.9, 9.1, 1.6), (0.3, 0.12, 0.3), (0, 45, 0)), ((98.3, 9.1, 1.6), (0.3, 0.12, 0.3), (0, 45, 0)), ((98.1, 9.1, 1.35), (0.42, 0.12, 0.42), (0, 45, 0))], col, sign_red)

    add_cylinder("FrontYard_Flagpole_Base", (60.0, 11.0), 0.5, 0.0, 0.5, 12, col, terra)
    add_cylinder("FrontYard_Flagpole", (60.0, 11.0), 0.12, 0.5, 11.5, 12, col, pcream, 0.06)
    add_cylinder("FrontYard_FlagpoleBall", (60.0, 11.0), 0.15, 11.5, 11.75, 10, col, P("mat_wall_colonial_ochre"))
    if "mat_sign_vietnam_flag" in P._m:
        add_uv_quad("FrontYard_Flag", (61.3, 11.0, 10.5), 2.6, 1.6, 0.0, col, P("mat_sign_vietnam_flag"), double_sided=True)
    else:
        add_box("FrontYard_Flag", (61.4, 11.0), (2.6, 0.04, 1.6), 9.7, col, sign_red)
    add_box("FrontYard_DirectoryBoard", (46.0, 11.0), (4.4, 0.16, 2.2), 1.1, col, blue)
    if "mat_sign_majors_36" in P._m:
        add_uv_quad("FrontYard_DirectoryMajorsUV", (46.0, 10.88, 2.20), 4.1, 1.95, 0.0, col, P("mat_sign_majors_36"), double_sided=True)
    else:
        add_box("FrontYard_DirectoryTitle", (46.0, 10.9), (4.0, 0.1, 0.5), 2.7, col, sign_red)
        tx = []
        for i in range(7):
            lw = 3.2 - (i % 2) * 0.7
            tx.append(((44.2 + lw * 0.5, 10.9, 1.35 + i * 0.19), (lw, 0.06, 0.05), (0, 0, 0)))
        add_batched_boxes("FrontYard_DirectoryTextLines_CacNganhDaoTao", tx, col, pcream)
    for px in (44.0, 48.0):
        add_box(f"FrontYard_DirectoryPost{px}", (px, 11.0), (0.14, 0.14, 1.2), 0.0, col, iron)


def build(spec, buildings, cols, mats, assets: AssetLibrary | None = None) -> None:
    if assets is None:
        assets = AssetLibrary(mats)
    col = cols[COL]
    P = Palette(mats)
    build_fence_and_gates(spec, P, col, assets)
    build_gate2_buildings(spec, P, col, assets)
    build_block_a(spec, buildings, P, col, assets)
