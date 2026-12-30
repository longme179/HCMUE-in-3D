#!/usr/bin/env python3
"""Zone 5: Block H, North West Wing, Block K, Court M props, East blue equipment shed."""

from __future__ import annotations

import math

import bmesh

from lib_arch import (
    add_balustrade_strip,
    add_batched_boxes,
    add_box,
    add_cylinder,
    add_extruded_polygon,
    add_pitched_roof_from_polygon,
    add_polyline_fence,
    add_uv_quad,
    add_window_facade_strip,
    link_mesh_obj,
)
from lib_assets import AssetLibrary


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

    def off(self, n):
        return _Edge(self.pt(0.0, n), self.pt(self.length, n))


class _Batch:
    def __init__(self):
        self.groups = {}

    def add(self, mat, box):
        self.groups.setdefault(mat.name, (mat, []))[1].append(box)

    def along(self, mat, e, t0, t1, n, z, sn, sz):
        x, y = e.pt((t0 + t1) * 0.5, n)
        self.add(mat, ((x, y, z), (t1 - t0, sn, sz), (0.0, 0.0, e.yaw)))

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


def _corridor(name, e, zs, floor_h, depth, col, slab, rail, post_mat, post_sp=3.6, rail_h=1.05, x_braced=False, lamp_mat=None):
    b = _Batch()
    for z in zs:
        b.along(slab, e, 0.0, e.length, depth * 0.5, z - 0.13, depth, 0.26)
        b.along(slab, e, 0.0, e.length, depth, z + 0.05, 0.14, 0.12)
        n_posts = max(2, int(e.length / post_sp) + 1)
        for i in range(n_posts):
            t = e.length * i / (n_posts - 1)
            b.post(post_mat, e, t, depth - 0.12, z, z + floor_h - 0.26, 0.24)
        b.along(post_mat, e, 0.0, e.length, depth - 0.12, z + floor_h - 0.13, 0.30, 0.26)
        b.along(rail, e, 0.0, e.length, depth - 0.12, z + rail_h + 0.02, 0.07, 0.05)
        if lamp_mat is not None:
            n_lamps = max(2, int(e.length / 4.8))
            for i in range(n_lamps):
                lt = (i + 0.5) * e.length / n_lamps
                b.along(lamp_mat, e, lt - 0.55, lt + 0.55, depth * 0.48, z + floor_h - 0.29, 0.14, 0.05)
        add_balustrade_strip(
            f"{name}_Rail_{int(z * 10)}", e.pt(0.0, depth - 0.12), e.pt(e.length, depth - 0.12),
            z, rail_h, 1.2, col, rail, x_braced=x_braced,
        )
    b.flush(f"{name}_Corridor", col)


def _parapet(name, poly, z, col, mat, h=0.95, th=0.26, cap_mat=None):
    pts = [list(p) for p in poly]
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    add_polyline_fence(f"{name}_Parapet", pts, h, th, col, mat, z_min=z)
    if cap_mat is not None:
        add_polyline_fence(f"{name}_ParapetCap", pts, 0.07, th + 0.08, col, cap_mat, z_min=z + h)


def _downspouts(name, e, ts, z0, z1, col, pipe_mat, clamp_mat, n_off=0.09):
    b = _Batch()
    for t in ts:
        if 0.1 < t < e.length - 0.1:
            b.post(pipe_mat, e, t, n_off, z0, z1, 0.10)
            cz = z0 + 1.4
            while cz < z1 - 0.6:
                b.along(clamp_mat, e, t - 0.08, t + 0.08, n_off - 0.02, cz, 0.12, 0.05)
                cz += 2.8
    b.flush(f"{name}_Downspouts", col)


def _floor_bands(name, e, zs, col, mat, n=0.06):
    b = _Batch()
    for z in zs:
        b.along(mat, e, 0.0, e.length, n, max(0.09, z), 0.14, 0.18)
    b.flush(f"{name}_Bands", col)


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
        quad_pts = [(outer[i], 0), (outer[i + 1], 0), (inner[i + 1], 0), (inner[i], 0)]
        front = [v(p[0], p[1], thick * 0.5) for p, _ in quad_pts]
        back = [v(p[0], p[1], -thick * 0.5) for p, _ in quad_pts]
        bm.faces.new(front)
        bm.faces.new(list(reversed(back)))
        bm.faces.new((front[0], back[0], back[1], front[1]))
        bm.faces.new((front[2], back[2], back[3], front[3]))
        bm.faces.new((front[1], back[1], back[2], front[2]))
        bm.faces.new((front[3], back[3], back[0], front[0]))
    link_mesh_obj(name, bm, col, [mat])


def _fire_escape(col, iron, grate, cx=44.6, cy=186.2, top=18.6, floors=5):
    w = 2.0
    ymin, ymax = cy - 2.6, cy + 2.6
    storey, land = top / floors, 1.2
    steps = 18
    b = _Batch()
    for lvl in range(0, floors + 1):
        z = lvl * storey
        for ya, yb in ((ymin, ymin + land), (ymax - land, ymax)):
            b.add(grate, ((cx, (ya + yb) * 0.5, z + (0.04 if lvl == 0 else -0.04)), (w, yb - ya, 0.08), (0.0, 0.0, 0.0)))
            if lvl > 0:
                b.add(iron, ((cx, (ya + yb) * 0.5, z - 0.16), (0.12, yb - ya, 0.16), (0.0, 0.0, 0.0)))
                b.add(iron, ((cx - w * 0.45, (ya + yb) * 0.5, z - 0.16), (0.12, yb - ya, 0.16), (0.0, 0.0, 0.0)))
                b.add(iron, ((cx + w * 0.45, (ya + yb) * 0.5, z - 0.16), (0.12, yb - ya, 0.16), (0.0, 0.0, 0.0)))
        if lvl == 0:
            continue
        rail_z = z + 0.95
        for ya, yb in ((ymin, ymin + land), (ymax - land, ymax)):
            ym = (ya + yb) * 0.5
            b.add(iron, ((cx - w * 0.5, ym, rail_z), (0.06, yb - ya, 0.06), (0.0, 0.0, 0.0)))
            b.add(iron, ((cx - w * 0.5, ym, z + 0.5), (0.04, yb - ya, 0.04), (0.0, 0.0, 0.0)))
        for ye in (ymin, ymax):
            b.add(iron, ((cx, ye, rail_z), (w, 0.06, 0.06), (0.0, 0.0, 0.0)))
            b.add(iron, ((cx, ye, z + 0.5), (w, 0.04, 0.04), (0.0, 0.0, 0.0)))
        for yy in (ymin + 0.05, ymin + land, ymax - land, ymax - 0.05):
            b.add(iron, ((cx - w * 0.5, yy, z + 0.5), (0.06, 0.06, 1.0), (0.0, 0.0, 0.0)))
    for k in range(floors):
        z0 = k * storey
        up_north = k % 2 == 0
        ya = ymin + land if up_north else ymax - land
        yb = ymax - land if up_north else ymin + land
        run = abs(yb - ya)
        rise = storey / steps
        for i in range(steps):
            y = ya + (yb - ya) * (i + 0.5) / steps
            b.add(grate, ((cx, y, z0 + rise * (i + 1) - 0.03), (w - 0.16, run / steps + 0.02, 0.05), (0.0, 0.0, 0.0)))
        ang = math.degrees(math.atan2(storey, run))
        sign = 1.0 if up_north else -1.0
        slen = math.hypot(run, storey)
        ymid = (ya + yb) * 0.5
        for sx in (-1.0, 1.0):
            str_z = z0 + storey * 0.5 + (0.04 if k == 0 else -0.10)
            b.add(iron, ((cx + sx * (w * 0.5 - 0.04), ymid, str_z), (0.07, slen - 0.12, 0.18), (sign * ang, 0.0, 0.0)))
            b.add(iron, ((cx + sx * (w * 0.5 - 0.02), ymid, z0 + storey * 0.5 + 0.92), (0.05, slen, 0.05), (sign * ang, 0.0, 0.0)))
            b.add(iron, ((cx + sx * (w * 0.5 - 0.02), ymid, z0 + storey * 0.5 + 0.45), (0.035, slen, 0.035), (sign * ang, 0.0, 0.0)))
            for i in range(0, steps + 1, 4):
                y = ya + (yb - ya) * i / steps
                zt = z0 + rise * i
                b.add(iron, ((cx + sx * (w * 0.5 - 0.02), y, zt + 0.5), (0.05, 0.05, 0.95), (0.0, 0.0, 0.0)))
    for sx in (-1.0, 1.0):
        for ye in (ymin + 0.1, ymax - 0.1):
            b.add(iron, ((cx + sx * (w * 0.5 - 0.06), ye, (top + 1.0) * 0.5), (0.14, 0.14, top + 1.0), (0.0, 0.0, 0.0)))
    for k in range(floors):
        z0 = k * storey
        z_bot = 0.12 if k == 0 else z0
        dz = (z0 + storey) - z_bot
        ang = math.degrees(math.atan2(dz, ymax - ymin - 0.2))
        dlen = math.hypot(ymax - ymin - 0.2, dz)
        b.add(iron, ((cx - w * 0.5 + 0.06, cy, z_bot + dz * 0.5), (0.06, dlen - 0.08, 0.06), (ang, 0.0, 0.0)))
        b.add(iron, ((cx - w * 0.5 + 0.06, cy, z_bot + dz * 0.5), (0.06, dlen - 0.08, 0.06), (-ang, 0.0, 0.0)))
        for sx in (-1.0, 1.0):
            b.add(iron, ((cx + sx * (w * 0.5 - 0.06), cy, z0 + 0.1), (0.1, ymax - ymin, 0.1), (0.0, 0.0, 0.0)))
    b.add(iron, ((cx, cy, top + 0.05), (w + 0.1, ymax - ymin, 0.10), (0.0, 0.0, 0.0)))
    b.flush("BlockK_FireEscape", col)


def _hoop(name, x, y_pole, direction, col, pole_mat, board_mat, rim_mat, net_mat, glass_mat=None, pad_mat=None):
    add_box(f"{name}_Base", (x, y_pole), (0.95, 0.95, 0.35), 0.0, col, pole_mat)
    add_cylinder(f"{name}_Pole", (x, y_pole), 0.11, 0.35, 3.55, 12, col, pole_mat)
    if pad_mat is not None:
        add_box(f"{name}_PolePad", (x, y_pole + direction * 0.02), (0.30, 0.32, 1.85), 0.35, col, pad_mat)
    arm_len = 1.5
    ya = y_pole + direction * arm_len
    rim_y = ya + direction * 0.45
    b = _Batch()
    b.add(pole_mat, ((x, y_pole + direction * arm_len * 0.5, 3.5), (0.09, arm_len, 0.09), (0.0, 0.0, 0.0)))
    b.add(pole_mat, ((x, y_pole + direction * arm_len * 0.5, 3.0), (0.06, arm_len * 0.8, 0.06), (0.0, 0.0, 0.0)))
    pane_mat = glass_mat if glass_mat is not None else board_mat
    b.add(pane_mat, ((x, ya + direction * 0.03, 3.45), (1.76, 0.04, 1.01), (0.0, 0.0, 0.0)))
    b.add(board_mat, ((x, ya + direction * 0.03, 3.96), (1.82, 0.06, 0.05), (0.0, 0.0, 0.0)))
    b.add(board_mat, ((x, ya + direction * 0.03, 2.94), (1.82, 0.06, 0.05), (0.0, 0.0, 0.0)))
    for sx in (-0.89, 0.89):
        b.add(board_mat, ((x + sx, ya + direction * 0.03, 3.45), (0.05, 0.06, 1.05), (0.0, 0.0, 0.0)))
    b.add(rim_mat, ((x, ya + direction * 0.06, 3.57), (0.59, 0.03, 0.04), (0.0, 0.0, 0.0)))
    b.add(rim_mat, ((x, ya + direction * 0.06, 3.13), (0.59, 0.03, 0.04), (0.0, 0.0, 0.0)))
    for sx in (-0.28, 0.28):
        b.add(rim_mat, ((x + sx, ya + direction * 0.06, 3.35), (0.04, 0.03, 0.45), (0.0, 0.0, 0.0)))
    b.add(rim_mat, ((x, ya + direction * 0.14, 3.05), (0.16, 0.22, 0.08), (0.0, 0.0, 0.0)))
    for i in range(16):
        a = math.radians(i * 22.5)
        b.add(rim_mat, ((x + math.cos(a) * 0.23, rim_y + math.sin(a) * 0.23, 3.05), (0.12, 0.05, 0.05), (0.0, 0.0, math.degrees(a) + 90.0)))
    b.flush(f"{name}_Head", col)
    add_cylinder(f"{name}_Net", (x, rim_y), 0.22, 2.6, 3.04, 12, col, net_mat, top_radius=0.11)


def _wing_facade(name, e, zs, floor_h, col, frame, glass, spacing=3.0, win_w=1.6, win_h=1.5, off=0.04, sill_mat=None):
    add_window_facade_strip(name, e.p0, e.p1, zs, win_h, win_w, spacing, 0.95, off, col, frame, glass)
    count = max(1, int((e.length - 0.6) / spacing))
    start_t = (e.length - (count - 1) * spacing) * 0.5
    b = _Batch()
    sill_m = sill_mat if sill_mat is not None else frame
    for fz in zs:
        zc = fz + 0.95 + win_h * 0.5
        for i in range(count):
            t = start_t + i * spacing
            b.along(sill_m, e, t - win_w * 0.56, t + win_w * 0.56, off + 0.09, fz + 0.91, 0.18, 0.08)
            b.along(frame, e, t - 0.025, t + 0.025, off + 0.06, zc, 0.05, win_h - 0.06)
            b.along(frame, e, t - win_w * 0.48, t + win_w * 0.48, off + 0.06, zc + win_h * 0.22, 0.05, 0.045)
    b.flush(f"{name}_MullionsSills", col)


def _block_h(spec_b, col, P, assets):
    poly = spec_b["polygonXY_m"]
    h = float(spec_b["height_m"])
    fh = h / 4.0
    zs_up = [fh, fh * 2, fh * 3]
    zs_all = [0.0, fh, fh * 2, fh * 3]
    add_extruded_polygon("BlockH_Mass", poly, 0.0, h, col, P["white"], P["roof"])
    south = _Edge((12.08, 162.68), (54.21, 161.38))
    north = _Edge((54.61, 176.83), (12.49, 178.13))
    west = _Edge((12.49, 178.13), (12.08, 162.68))
    east = _Edge((54.21, 161.38), (54.61, 176.83))
    for tag, e in (("S", south), ("N", north)):
        _corridor(f"BlockH_{tag}", e, zs_up, fh, 1.8, col, P["concrete"], P["iron"], P["white"], lamp_mat=P["lamp"])
        _wing_facade(f"BlockH_{tag}_Win", e, zs_all, fh, col, P["frame"], P["glass"], 3.0, 1.7, 1.5, sill_mat=P["concrete"])
        _floor_bands(f"BlockH_{tag}", e, [0.0], col, P["concrete"])
    _wing_facade("BlockH_W_Win", west.sub(2.0, west.length - 6.0), [fh, fh * 2, fh * 3], fh, col, P["frame"], P["glass"], 3.2, 1.6, 1.4, sill_mat=P["concrete"])
    _wing_facade("BlockH_E_Win", east.sub(1.5, east.length - 1.5), [fh, fh * 2, fh * 3], fh, col, P["frame"], P["glass"], 3.4, 1.4, 1.4, sill_mat=P["concrete"])
    _downspouts("BlockH_S", south, (0.6, 14.5, 28.5, south.length - 0.6), 0.0, h, col, P["pipe"], P["iron"])
    _downspouts("BlockH_N", north, (0.6, 14.5, 28.5, north.length - 0.6), 0.0, h, col, P["pipe"], P["iron"])
    _parapet("BlockH", poly, h, col, P["white"], cap_mat=P["concrete"])
    add_box("BlockH_RoofSlab", (33.3, 169.8), (41.0, 15.2, 0.12), h, col, P["roof"], rot_xyz_deg=(0.0, 0.0, -1.76))
    add_box("BlockH_RoofStairHead", (52.0, 169.6), (3.2, 4.2, 2.6), h, col, P["white"], P["roof"])

    b = _Batch()
    for t in (1.0, 27.0, 40.0):
        b.along(P["yellow"], south, t, t + 2.2, 0.08, 1.2, 0.12, 2.1)
    for tt in (10.0, 18.0, 34.0):
        b.along(P["frame"], south, tt - 1.0, tt + 1.0, 0.07, 1.1, 0.10, 2.2)
        b.along(P["glass"], south, tt - 0.85, tt + 0.85, 0.12, 1.1, 0.04, 2.0)
    b.flush("BlockH_S_Doors", col)
    gate_t = 24.0
    for s in (-1.0, 1.0):
        px, py = south.pt(gate_t + s * 1.55, 0.45)
        add_box(f"BlockH_YellowArch_Pier_{int(s)}", (px, py), (0.4, 0.5, 2.2), 0.0, col, P["yellow"], rot_xyz_deg=(0.0, 0.0, south.yaw))
    _vertical_arch("BlockH_YellowArch_Ring", south, gate_t, 0.45, 2.2, 1.75, 1.35, 0.5, col, P["yellow"])
    bx, by = south.pt(8.0, 3.4)
    add_box("BlockH_SecurityBooth_Body", (bx, by), (2.4, 2.2, 2.4), 0.0, col, P["blue"], P["blue"], rot_xyz_deg=(0.0, 0.0, south.yaw))
    add_box("BlockH_SecurityBooth_Roof", (bx, by), (3.0, 2.8, 0.15), 2.4, col, P["roof"], rot_xyz_deg=(0.0, 0.0, south.yaw))
    bs = _Batch()
    be = _Edge(south.pt(6.8, 2.3), south.pt(9.2, 2.3))
    bs.along(P["glass"], be, 0.15, 2.25, 0.02, 1.4, 0.05, 1.0)
    bs.along(P["frame"], be, 0.1, 2.3, 0.0, 1.95, 0.12, 0.10)
    bs.flush("BlockH_SecurityBooth_Win", col)

    bw = _Batch()
    bw.perp(P["blue"], west, 7.7, 1.1, 3.35, 2.2, 10.0, 0.14, ry=-12.0)
    for tt in (2.7, 12.7):
        bw.post(P["iron"], west, tt, 2.1, 0.0, 3.1, 0.12)
    bw.along(P["blue"], west, 2.7, 12.7, 2.15, 2.95, 0.12, 0.2)
    for tt in (4.2, 8.0, 11.0):
        bw.along(P["yellow"], west, tt, tt + 0.55, 0.12, 8.5, 0.16, 3.2)
    bw.along(P["yellow"], west, 4.2, 11.55, 0.12, 8.5, 0.16, 0.55)
    bw.flush("BlockH_West_Awning_H", col)
    bw2 = _Batch()
    for t0, t1 in ((5.4, 6.0), (8.4, 9.0)):
        bw2.along(P["yellow"], west, t0, t1, 0.14, 7.0, 0.16, 3.4)
    bw2.along(P["yellow"], west, 5.4, 9.0, 0.14, 7.0, 0.16, 0.6)
    bw2.along(P["blue"], west, 3.0, 12.0, 0.13, 3.9, 0.10, 0.8)
    bw2.flush("BlockH_West_HSign", col)

    hw_x, hw_y = west.pt(7.7, 0.28)
    add_uv_quad("BlockH_West_SignH_UV", (hw_x, hw_y, 8.6), 2.8, 2.8, west.yaw, col, P["sign_h"])
    hs_x, hs_y = south.pt(24.0, 0.72)
    add_uv_quad("BlockH_South_SignH_UV", (hs_x, hs_y, 4.9), 1.45, 1.45, south.yaw, col, P["sign_h"])

    _fire_escape(col, P["iron"], P["grate"])

    bp = _Batch()
    p_t0, p_t1, p_n0, p_n1 = 29.0, 41.2, 2.0, 4.8
    for pt_t in (29.2, 33.2, 37.2, 41.0):
        for pt_n in (p_n0, p_n1):
            bp.post(P["iron"], south, pt_t, pt_n, 0.0, 2.55, 0.10)
        bp.perp(P["iron"], south, pt_t, (p_n0 + p_n1) * 0.5, 2.58, p_n1 - p_n0 + 0.3, 0.09, 0.09)
    for i in range(9):
        rn = p_n0 + (p_n1 - p_n0) * i / 8.0
        bp.along(P["wood"], south, p_t0 - 0.1, p_t1 + 0.1, rn, 2.66, 0.08, 0.08)
    for i in range(7):
        ct = p_t0 + 0.8 + i * 1.75
        bp.along(P["foliage"], south, ct - 0.85, ct + 0.85, p_n1 - 0.25, 2.78, 0.95, 0.34)
        if i % 2 == 0:
            bp.along(P["bougainvillea"], south, ct - 0.55, ct + 0.55, p_n1 + 0.12, 2.66, 0.72, 0.36)
        else:
            bp.along(P["bougainvillea"], south, ct - 0.45, ct + 0.45, p_n0 + 0.35, 2.86, 0.65, 0.28)
    bp.flush("BlockH_South_BougainvilleaPergola", col)

    moto_keys = [
        "motorbike_scooter_red",
        "motorbike_scooter_white",
        "motorbike_scooter_blue",
        "motorbike_scooter_black",
        "motorbike_underbone_silver",
    ]
    assets.place_row(
        moto_keys, "BlockH_Pergola_Moto",
        south.pt(29.8, 3.35), south.pt(40.4, 3.35), 9,
        0.0, south.yaw, col, yaw_jitter_deg=6.0, pos_jitter_m=0.05, seed=501,
    )
    for idx, pt_t in enumerate((28.4, 34.8, 41.8, 45.6)):
        px, py = south.pt(pt_t, 5.05)
        assets.place("potted_bougainvillea", f"BlockH_Pergola_Pot_{idx:02d}", (px, py, 0.0), idx * 45.0, col)
    assets.place("potted_bougainvillea", "BlockH_East_Pot_00", east.pt(3.0, 1.35) + (0.0,), 30.0, col)
    assets.place("potted_bougainvillea", "BlockH_East_Pot_01", east.pt(12.2, 1.35) + (0.0,), 120.0, col)

    for lvl in (1, 2, 3):
        zc = lvl * fh + 2.35
        for ti, tt in enumerate((8.0, 16.0, 26.0, 36.0)):
            ax, ay = north.pt(tt, 0.20)
            assets.place("ac_outdoor_unit", f"BlockH_N_AC_L{lvl}_{ti:02d}", (ax, ay, zc), north.yaw, col)
    for ti, tt in enumerate((4.5, 10.5)):
        ax, ay = east.pt(tt, 0.20)
        assets.place("ac_outdoor_unit", f"BlockH_E_AC_{ti:02d}", (ax, ay, fh * 2 + 2.3), east.yaw, col)

    roof_z = h + 0.12
    assets.place("rooftop_water_tank", "BlockH_RoofTank_01", (21.5, 170.2, roof_z), -1.76, col)
    assets.place("rooftop_water_tank", "BlockH_RoofTank_02", (24.5, 170.1, roof_z), -1.76, col)
    assets.place("solar_water_heater", "BlockH_SolarHeater_01", (30.5, 169.9, roof_z), -1.76, col)
    assets.place("solar_water_heater", "BlockH_SolarHeater_02", (33.5, 169.8, roof_z), -1.76, col)

    b = _Batch()
    for i in range(18):
        t = 14.0 + i * 2.35
        sx = t + (0.28 if i % 2 else -0.22)
        sy = 179.3 + (0.25 if i % 3 == 0 else (-0.18 if i % 3 == 1 else 0.0))
        b.add(P["concrete"], ((sx, sy, 0.05), (1.0, 0.62, 0.10), (0.0, 0.0, (i * 13) % 11 - 5.0)))
    b.flush("BlockH_NorthStrip_SteppingStones", col)


def _west_wing(spec_b, col, P, assets=None):
    """True Block H / IT Center (4F, H=14.8m) on West edge of San M, facing down the West Road
    with yellow 'H' sign + blue 'TRUNG TÂM TIN HỌC / PHÒNG MÁY TÍNH' entrance awning at Y=184.7."""
    poly = spec_b["polygonXY_m"]
    h = float(spec_b["height_m"])
    fh = h / 4.0
    zs_up = [fh, fh * 2, fh * 3]
    zs_all = [0.0, fh, fh * 2, fh * 3]
    add_extruded_polygon("BlockH_WestWing_Mass", poly, 0.0, h, col, P["white"], P["roof"])
    east = _Edge((5.37, 184.72), (5.97, 233.75))
    west = _Edge((-3.17, 233.9), (-3.78, 184.87))
    south = _Edge((-3.78, 184.87), (5.37, 184.72))
    _corridor("BlockH_WestWing_E", east.sub(1.0, east.length - 1.0), zs_up, fh, 1.7, col, P["concrete"], P["iron"], P["white"], 3.4, lamp_mat=P["lamp"])
    _wing_facade("BlockH_WestWing_E_Win", east, zs_all, fh, col, P["frame"], P["glass"], 3.2, 1.7, 1.5, sill_mat=P["concrete"])
    _wing_facade("BlockH_WestWing_W_Win", west, zs_all, fh, col, P["frame"], P["glass"], 3.6, 1.5, 1.3, sill_mat=P["concrete"])
    _wing_facade("BlockH_WestWing_S_Win", south.sub(1.0, south.length - 1.0), zs_up, fh, col, P["frame"], P["glass"], 3.0, 1.5, 1.4, sill_mat=P["concrete"])
    _floor_bands("BlockH_WestWing_E", east, [0.0], col, P["concrete"])
    _downspouts("BlockH_WestWing_E", east, (1.2, 16.5, 32.5, east.length - 1.2), 0.0, h, col, P["pipe"], P["iron"])
    _parapet("BlockH_WestWing", poly, h, col, P["white"], cap_mat=P["concrete"])
    add_box("BlockH_WestWing_Roof", (1.3, 209.3), (8.2, 47.0, 0.14), h, col, P["roof"], rot_xyz_deg=(0.0, 0.0, -1.2))
    for yy in (186.2, 232.2):
        add_box(f"BlockH_WestWing_Stairwell_{int(yy)}", (6.8, yy), (1.6, 3.0, h + 1.0), 0.0, col, P["white"], P["roof"])

    # Signature South end entrance facing straight down West Road: blue IT Center awning + yellow 'H' sign!
    bs = _Batch()
    bs.perp(P["blue"], south, south.length * 0.5, 1.15, 3.35, 2.2, south.length - 0.8, 0.14, ry=-10.0)
    for tt in (0.8, south.length - 0.8):
        bs.post(P["iron"], south, tt, 2.15, 0.0, 3.1, 0.12)
    bs.along(P["blue"], south, 0.8, south.length - 0.8, 2.18, 2.98, 0.14, 0.34)
    bs.flush("BlockH_South_ITAwnings", col)
    hs_x, hs_y = south.pt(south.length * 0.5, 0.28)
    add_uv_quad("BlockH_South_SignH_UV", (hs_x, hs_y, 6.2), 2.4, 2.4, south.yaw, col, P["sign_h"])

    if assets is not None:
        assets.place("rooftop_water_tank", "BlockH_RoofTank_01", (1.2, 204.0, h + 0.14), -1.2, col)
        assets.place("rooftop_water_tank", "BlockH_RoofTank_02", (1.2, 208.0, h + 0.14), -1.2, col)
        assets.place("solar_water_heater", "BlockH_SolarHeater_01", (1.2, 214.0, h + 0.14), -1.2, col)
        for ti, tt in enumerate((8.0, 18.0, 30.0, 40.0)):
            ax, ay = east.pt(tt, 0.20)
            assets.place("ac_outdoor_unit", f"BlockH_E_AC_{ti:02d}", (ax, ay, fh * 2 + 2.2), east.yaw, col)


def _block_k(spec_b, col, P, assets):
    poly = spec_b["polygonXY_m"]
    h = float(spec_b["height_m"])
    fh = h / 5.0
    zs_up = [fh * i for i in range(1, 5)]
    zs_all = [fh * i for i in range(0, 5)]
    add_extruded_polygon("BlockK_Mass", poly, 0.0, h, col, P["white"], P["roof"])
    west_a = _Edge((47.04, 205.21), (46.35, 182.75))
    west_b = _Edge((48.05, 232.71), (47.29, 208.17))
    for tag, e, t0, t1 in (("A", west_a, 3.2, west_a.length - 0.4), ("B", west_b, 0.6, west_b.length - 3.4)):
        _corridor(f"BlockK_W{tag}", e.sub(t0, t1), zs_up, fh, 1.5, col, P["concrete"], P["iron"], P["white"], 3.0, 1.1, lamp_mat=P["lamp"])
        _wing_facade(f"BlockK_W{tag}_Win", e, zs_all, fh, col, P["frame"], P["glass"], 3.0, 1.5, 1.5, sill_mat=P["concrete"])
    east = _Edge((57.91, 182.34), (59.45, 232.31))
    _wing_facade("BlockK_E_Win", east, zs_all, fh, col, P["frame"], P["glass"], 3.4, 1.4, 1.4, 0.04, sill_mat=P["concrete"])
    south = _Edge((46.35, 182.75), (57.91, 182.34))
    _wing_facade("BlockK_S_Win", south, zs_all, fh, col, P["frame"], P["glass"], 3.2, 1.4, 1.4, sill_mat=P["concrete"])
    _downspouts("BlockK_E", east, (1.2, 16.5, 33.0, east.length - 1.2), 0.0, h, col, P["pipe"], P["iron"])
    _downspouts("BlockK_WA", west_a, (3.4, west_a.length - 0.8), 0.0, h, col, P["pipe"], P["iron"])
    _downspouts("BlockK_WB", west_b, (0.8, west_b.length - 3.6), 0.0, h, col, P["pipe"], P["iron"])
    _parapet("BlockK", poly, h, col, P["white"], cap_mat=P["concrete"])
    add_box("BlockK_Roof", (53.0, 207.5), (11.0, 49.5, 0.14), h, col, P["roof"], rot_xyz_deg=(0.0, 0.0, -1.9))
    for tag, (sx, sy) in (("S", (44.9, 184.4)), ("N", (46.2, 230.4))):
        add_box(f"BlockK_CornerStair_{tag}", (sx, sy), (2.8, 3.4, h + 0.9), 0.0, col, P["white"], P["roof"])
        b = _Batch()
        for i in range(5):
            z = fh * i + 1.9
            b.add(P["glass"], ((sx - 1.42, sy, z), (0.06, 1.8, 1.1), (0.0, 0.0, 0.0)))
        b.flush(f"BlockK_CornerStair_{tag}_Slits", col)

    roof_z = h + 0.14
    assets.place("rooftop_water_tank", "BlockK_RoofTank_01", (52.4, 214.0, roof_z), -1.9, col)
    assets.place("rooftop_water_tank", "BlockK_RoofTank_02", (52.6, 218.2, roof_z), -1.9, col)
    assets.place("solar_water_heater", "BlockK_SolarHeater_01", (52.8, 224.0, roof_z), -1.9, col)
    for lvl in (1, 2, 3):
        zc = lvl * fh + 2.25
        for ti, tt in enumerate((8.0, 20.0, 32.0, 42.0)):
            ax, ay = east.pt(tt, 0.20)
            assets.place("ac_outdoor_unit", f"BlockK_E_AC_L{lvl}_{ti:02d}", (ax, ay, zc), east.yaw, col)
    assets.place("water_dispenser", "BlockK_WaterDispenser_01", west_a.pt(12.0, 0.85) + (0.0,), west_a.yaw, col)
    assets.place("water_dispenser", "BlockK_WaterDispenser_02", west_b.pt(10.0, 0.85) + (0.0,), west_b.yaw, col)


def _blue_shed(col, P, assets):
    xc, y0, y1, w = 43.2, 190.0, 220.0, 2.8
    x0, x1 = xc - w * 0.5, xc + w * 0.5
    poly = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    add_extruded_polygon("BlueShed_Body", poly, 0.0, 2.9, col, P["blue"], P["blue"])
    add_pitched_roof_from_polygon("BlueShed_Roof", poly, 2.9, 3.6, col, P["blue"], hip_inset_ratio=0.0, overhang_m=0.14)
    b = _Batch()
    ang = math.degrees(math.atan2(0.7, w * 0.5))
    y = y0 + 0.2
    while y < y1:
        b.add(P["iron"], ((xc - 0.7, y, 3.3), (1.55, 0.04, 0.05), (0.0, -ang, 0.0)))
        b.add(P["iron"], ((xc + 0.7, y, 3.3), (1.55, 0.04, 0.05), (0.0, ang, 0.0)))
        y += 0.42
    b.add(P["iron"], ((xc, (y0 + y1) * 0.5, 3.63), (0.16, y1 - y0 + 0.28, 0.10), (0.0, 0.0, 0.0)))
    for ex in (x0 - 0.14, x1 + 0.14):
        b.add(P["frame"], ((ex, (y0 + y1) * 0.5, 2.87), (0.09, y1 - y0 + 0.28, 0.10), (0.0, 0.0, 0.0)))
        for gy in (y0 + 0.15, y1 - 0.15):
            b.add(P["pipe"], ((ex, gy, 1.42), (0.07, 0.07, 2.84), (0.0, 0.0, 0.0)))
    bays = 6
    bay_len = (y1 - y0) / bays
    for i in range(bays):
        yc = y0 + bay_len * (i + 0.5)
        b.add(P["frame"], ((x0 - 0.05, yc, 2.45), (0.10, bay_len - 0.24, 0.10), (0.0, 0.0, 0.0)))
        b.add(P["frame"], ((x0 - 0.05, yc, 0.08), (0.10, bay_len - 0.24, 0.10), (0.0, 0.0, 0.0)))
        if i == 0:
            b.add(P["frame"], ((x0 - 0.06, yc, 1.15), (0.08, 1.12, 2.22), (0.0, 0.0, 0.0)))
            b.add(P["glass"], ((x0 - 0.09, yc, 1.48), (0.04, 0.92, 1.05), (0.0, 0.0, 0.0)))
            b.add(P["panel"], ((x0 - 0.09, yc, 0.50), (0.04, 0.96, 0.85), (0.0, 0.0, 0.0)))
        else:
            b.add(P["frame"], ((x0 - 0.07, yc, 1.55), (0.08, 2.15, 1.18), (0.0, 0.0, 0.0)))
            b.add(P["glass"], ((x0 - 0.10, yc, 1.55), (0.04, 1.98, 1.02), (0.0, 0.0, 0.0)))
            b.add(P["frame"], ((x0 - 0.11, yc, 1.55), (0.04, 0.05, 1.04), (0.0, 0.0, 0.0)))
            b.add(P["frame"], ((x0 - 0.10, yc, 0.94), (0.14, 2.24, 0.06), (0.0, 0.0, 0.0)))
        b.add(P["frame"], ((x0 - 0.02, yc - bay_len * 0.5 + 0.1, 1.45), (0.12, 0.12, 2.9), (0.0, 0.0, 0.0)))
    b.add(P["frame"], ((x0 - 0.02, y1 - 0.1, 1.45), (0.12, 0.12, 2.9), (0.0, 0.0, 0.0)))
    b.flush("BlueShed_Detail", col)
    assets.place("ac_outdoor_unit", "BlueShed_AC_South", (xc, y0 - 0.20, 2.15), 0.0, col)
    assets.place("ac_outdoor_unit", "BlueShed_AC_North", (xc, y1 + 0.20, 2.15), 180.0, col)


def _court_m_detail(col, P):
    curb_pts = [[10.8, 181.8], [39.9, 181.8], [39.9, 232.2], [10.8, 232.2], [10.8, 181.8]]
    add_polyline_fence("CourtM_DrainageCurb", curb_pts, 0.08, 0.18, col, P["concrete"], z_min=0.0)
    b = _Batch()
    for tag, fx, fy, aim_x, aim_y in (
        ("SW", 10.4, 183.6, 25.5, 207.0),
        ("NW", 10.4, 230.4, 25.5, 207.0),
        ("SE", 40.3, 183.6, 25.5, 207.0),
        ("NE", 40.3, 230.4, 25.5, 207.0),
    ):
        add_box(f"CourtM_FloodPole_Base_{tag}", (fx, fy), (0.55, 0.55, 0.45), 0.0, col, P["concrete"])
        add_cylinder(f"CourtM_FloodPole_Mast_{tag}", (fx, fy), 0.09, 0.45, 8.6, 10, col, P["iron"], top_radius=0.05)
        yaw = math.degrees(math.atan2(aim_y - fy, aim_x - fx))
        ux, uy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        tx, ty = -uy, ux
        b.add(P["iron"], ((fx, fy, 8.62), (0.10, 1.30, 0.10), (0.0, 0.0, yaw)))
        for s in (-0.42, 0.42):
            hx = fx + tx * s + ux * 0.14
            hy = fy + ty * s + uy * 0.14
            b.add(P["iron"], ((hx, hy, 8.56), (0.28, 0.42, 0.24), (0.0, 26.0, yaw)))
            b.add(P["lamp"], ((hx + ux * 0.12, hy + uy * 0.12, 8.50), (0.05, 0.36, 0.18), (0.0, 26.0, yaw)))
    b.flush("CourtM_FloodlightHeads", col)


def _san_m_props(col, assets):
    for i, yy in enumerate((192.0, 207.0, 222.0)):
        assets.place("vnpt_stone_bench", f"CourtM_Bench_W_{i:02d}", (9.2, yy, 0.0), -90.0, col)
        assets.place("vnpt_stone_bench", f"CourtM_Bench_E_{i:02d}", (40.3, yy, 0.0), 90.0, col)
    assets.place("trash_bin_dual", "CourtM_Trash_S", (13.8, 182.2, 0.0), 0.0, col)
    assets.place("trash_bin_dual", "CourtM_Trash_N", (37.2, 231.2, 0.0), 180.0, col)
    for tag, lx, ly, yaw in (
        ("SW", 11.4, 185.0, -90.0),
        ("NW", 11.4, 229.0, -90.0),
        ("SE", 39.2, 185.0, 90.0),
        ("NE", 39.2, 229.0, 90.0),
    ):
        assets.place("saigon_street_lamp", f"CourtM_Lamp_{tag}", (lx, ly, 0.0), yaw, col)


def build(spec, buildings, cols, mats, assets=None):
    if assets is None:
        assets = AssetLibrary(mats)
    col = cols["05_Zone5_North_BlockH_CourtM"]
    P = {
        "white": _pick(mats, "mat_wall_block_b_white", "mat_wall_cream_white"),
        "grey": _pick(mats, "mat_wall_light_grey"),
        "roof": _pick(mats, "mat_roof_concrete_grey"),
        "concrete": _pick(mats, "mat_wall_cool_concrete", "mat_roof_concrete_grey"),
        "iron": _pick(mats, "mat_metal_iron_black"),
        "grate": _pick(mats, "mat_metal_iron_black"),
        "frame": _pick(mats, "mat_pillar_white", "mat_wall_cream_white"),
        "glass": _pick(mats, "mat_glass_dark_curtain", "mat_glass_block_c_blue"),
        "glass_clear": _pick(mats, "mat_glass_canopy", "mat_glass_stair_blue", "mat_court_line_white"),
        "yellow": _pick(mats, "mat_wall_hcmus_yellow"),
        "blue": _pick(mats, "mat_metal_shed_blue"),
        "panel": _pick(mats, "mat_glass_stair_blue", "mat_metal_shed_blue"),
        "red": _pick(mats, "mat_sign_red_header"),
        "boardwhite": _pick(mats, "mat_court_line_white", "mat_pillar_white"),
        "net": _pick(mats, "mat_canopy_ribbed_white", "mat_pillar_white"),
        "sign_h": _pick(mats, "mat_sign_letter_h", "mat_wall_hcmus_yellow"),
        "bougainvillea": _pick(mats, "mat_bougainvillea", "mat_sign_red_header"),
        "foliage": _pick(mats, "mat_foliage_canopy", "mat_roof_steel_green"),
        "wood": _pick(mats, "mat_wood_olive_shutter", "mat_bark_trunk"),
        "lamp": _pick(mats, "mat_lamp_globe", "mat_pillar_white"),
        "pipe": _pick(mats, "mat_wall_light_grey", "mat_wall_cool_concrete"),
    }
    # Note: way#1085632339 is now built as true 11F Library G in zone4, and way#1085632347 as 3F Annex in zone4.
    # Zone 5 builds true Block H (West Wing, 4F), Block K (East Wing, 5F + black exterior fire escape), Blue Shed & Court M!
    _west_wing(buildings["bldg_north_westwing"], col, P, assets)
    _block_k(buildings["bldg_north_eastwing_k"], col, P, assets)
    _fire_escape(col, P["iron"], P["grate"], cx=44.6, cy=186.2, top=18.6, floors=5)
    _blue_shed(col, P, assets)
    _hoop("CourtM_Hoop_South", 25.5, 183.3, 1.0, col, P["iron"], P["boardwhite"], P["red"], P["net"], P["glass_clear"], P["blue"])
    _hoop("CourtM_Hoop_North", 25.5, 230.7, -1.0, col, P["iron"], P["boardwhite"], P["red"], P["net"], P["glass_clear"], P["blue"])
    _court_m_detail(col, P)
    _san_m_props(col, assets)
