#!/usr/bin/env python3
"""Zone 1: 280 An Duong Vuong frontage, Gate 1 / Gate 2, Block A, front yard, FLC Branch 1."""

from __future__ import annotations

import math
import random

import bmesh

from lib_arch import (
    add_3d_text_mesh,
    add_arched_glass_portal,
    add_balustrade_strip,
    add_batched_boxes,
    add_box,
    add_classical_column,
    add_curved_prism,
    add_cylinder,
    add_extruded_polygon,
    add_semicircular_arch_band,
    add_semicircular_disc_y,
    add_sloped_ramp,
    add_stepped_stair_flight,
    add_uv_quad,
    add_window_facade_strip,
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


def add_iron_lattice_gate_pillar(name: str, cx: float, cy: float, width: float, height: float, col, iron_mat, lamp_mat):
    hw = width * 0.5
    boxes = []
    boxes.append(((cx, cy, 0.22), (width + 0.14, width + 0.14, 0.44), (0, 0, 0)))
    for sx in (-hw + 0.05, hw - 0.05):
        for sy in (-hw + 0.05, hw - 0.05):
            boxes.append(((cx + sx, cy + sy, height * 0.5), (0.09, 0.09, height), (0, 0, 0)))
    for z in (0.48, 1.35, 2.25, 3.15, height - 0.06):
        boxes.append(((cx, cy - hw + 0.04, z), (width, 0.06, 0.08), (0, 0, 0)))
        boxes.append(((cx, cy + hw - 0.04, z), (width, 0.06, 0.08), (0, 0, 0)))
        boxes.append(((cx - hw + 0.04, cy, z), (0.06, width, 0.08), (0, 0, 0)))
        boxes.append(((cx + hw - 0.04, cy, z), (0.06, width, 0.08), (0, 0, 0)))
    for sgn in (-1, 1):
        for off in (-0.12, 0.0, 0.12):
            boxes.append(((cx + off, cy + sgn * (hw - 0.04), height * 0.5), (0.03, 0.03, height - 0.55), (0, 0, 0)))
            boxes.append(((cx + sgn * (hw - 0.04), cy + off, height * 0.5), (0.03, 0.03, height - 0.55), (0, 0, 0)))
    boxes.append(((cx, cy, height + 0.08), (width + 0.14, width + 0.14, 0.14), (0, 0, 0)))
    boxes.append(((cx, cy, height + 0.24), (width * 0.72, width * 0.72, 0.18), (0, 0, 0)))
    boxes.append(((cx, cy, height + 0.44), (width * 0.36, width * 0.36, 0.24), (0, 0, 0)))
    add_batched_boxes(name, boxes, col, iron_mat)
    add_cylinder(f"{name}_Finial", (cx, cy), 0.06, height + 0.54, height + 0.80, 8, col, iron_mat, 0.015)
    add_cylinder(f"{name}_Lantern", (cx, cy), 0.14, height + 0.18, height + 0.42, 10, col, lamp_mat, 0.10)


def build_fence_and_gates(spec, P, col, assets: AssetLibrary):
    iron, terra, pil = P("mat_metal_iron_black"), P("mat_wall_terracotta"), P("mat_pillar_white")
    cream = P("mat_wall_cream_white")
    lamp_mat = P("mat_lamp_globe", "mat_pillar_white")
    gaps = [(10.81, 16.81), (68.5, 81.7)]
    ys = 0.15
    xs = [7.5 * k for k in range(0, 19)]
    xs = [x for x in xs if not any(a - 0.4 < x < b + 0.4 for a, b in gaps)]
    xs += [10.81, 16.81, 68.5, 81.7, 141.2]
    xs = sorted(set(xs))
    base, cap_b, rails, pickets, tips, rings = [], [], [], [], [], []
    for a, b in zip(xs[:-1], xs[1:]):
        mid = (a + b) / 2
        if any(g0 <= mid <= g1 for g0, g1 in gaps):
            continue
        a0, b0 = a + 0.26, b - 0.26
        ln = b0 - a0
        if ln < 0.4:
            continue
        base.append((((a0 + b0) / 2, ys, 0.34), (ln, 0.34, 0.68), (0, 0, 0)))
        cap_b.append((((a0 + b0) / 2, ys, 0.70), (ln, 0.42, 0.08), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 0.84), (ln, 0.05, 0.06), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 1.72), (ln, 0.05, 0.05), (0, 0, 0)))
        rails.append((((a0 + b0) / 2, ys, 1.98), (ln, 0.05, 0.07), (0, 0, 0)))
        n = max(2, int(ln / 0.14))
        for i in range(n + 1):
            px = a0 + ln * i / n
            pickets.append(((px, ys, 1.38), (0.03, 0.03, 1.24), (0, 0, 0)))
            tips.append(((px, ys, 2.08), (0.055, 0.055, 0.11), (0, 0, 45)))
            if i < n and i % 2 == 0:
                rings.append(((px + ln / (2 * n), ys, 1.85), (0.12, 0.035, 0.12), (0, 45, 0)))
    add_batched_boxes("Fence280_MasonryBase", base, col, cream)
    add_batched_boxes("Fence280_MasonryCap", cap_b, col, pil)
    add_batched_boxes("Fence280_Rails", rails, col, iron)
    add_batched_boxes("Fence280_Pickets", pickets, col, iron)
    add_batched_boxes("Fence280_Tips", tips, col, iron)
    add_batched_boxes("Fence280_ScrollRings", rings, col, iron)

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
    for x in xs:
        if any(abs(x - gx) < 0.25 for gx in gate1_lattice_xs):
            continue
        h = gate2_pillars.get(x, 2.35)
        w = 0.85 if x in gate2_pillars else 0.46
        pmat = terra if x in gate2_pillars else cream
        add_box(f"FencePillar_{x:.1f}", (x, ys), (w, w, h), 0.0, col, pmat)
        add_box(f"FencePillarPlinth_{x:.1f}", (x, ys), (w + 0.14, w + 0.14, 0.35), 0.0, col, pmat)
        add_box(f"FencePillarCap_{x:.1f}", (x, ys), (w + 0.16, w + 0.16, 0.12), h, col, pil)
        stem = 0.35 if x in gate2_pillars else 0.22
        add_cylinder(f"LampStem_{x:.1f}", (x, ys), 0.035, h + 0.12, h + 0.12 + stem, 8, col, iron)
        z = h + 0.12 + stem
        add_cylinder(f"LampGlobeLo_{x:.1f}", (x, ys), 0.06, z, z + 0.14, 12, col, lamp_mat, 0.24)
        add_cylinder(f"LampGlobeHi_{x:.1f}", (x, ys), 0.24, z + 0.14, z + 0.3, 12, col, lamp_mat, 0.07)
        add_cylinder(f"LampFinial_{x:.1f}", (x, ys), 0.03, z + 0.3, z + 0.42, 6, col, iron)

    rng = random.Random(7)
    leaf = P("mat_foliage_canopy")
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
        g1.append(((cx, 0.24, 0.30), (w, 0.06, 0.08), (0, 0, 0)))
        g1.append(((cx, 0.24, gh * 0.52), (w, 0.06, 0.09), (0, 0, 0)))
        g1.append(((cx, 0.24, gh - 0.30), (w, 0.06, 0.07), (0, 0, 0)))
        g1.append(((cx, 0.24, gh), (w, 0.06, 0.09), (0, 0, 0)))
        g1.append(((x0 + 0.04, 0.24, gh * 0.5), (0.09, 0.09, gh), (0, 0, 0)))
        g1.append(((x1 - 0.04, 0.24, gh * 0.5), (0.09, 0.09, gh), (0, 0, 0)))
        n_bars = max(4, int(w / 0.15))
        for i in range(1, n_bars):
            px = x0 + w * i / n_bars
            g1.append(((px, 0.24, gh * 0.5 + 0.05), (0.03, 0.03, gh - 0.1), (0, 0, 0)))
            g1.append(((px, 0.24, gh + 0.12), (0.055, 0.055, 0.11), (0, 0, 45)))
            if i % 2 == 1:
                g1.append(((px, 0.24, gh - 0.15), (0.12, 0.04, 0.12), (0, 45, 0)))
    add_batched_boxes("Gate1_ClosedDoubleGates", g1, col, iron)
    add_box("Gate1_CenterLockBar", (75.12, 0.24), (0.12, 0.12, 2.95), 0.0, col, iron)
    assets.place("market_umbrella_red", "Gate1_GuardUmbrellaStall", (72.6, 2.4, 0.0), 15.0, col)


def build_gate2_buildings(spec, P, col, assets: AssetLibrary):
    cream, mint, terra = P("mat_wall_cream_white"), P("mat_wall_mint_plaster"), P("mat_wall_terracotta")
    grey, blue, iron = P("mat_roof_concrete_grey"), P("mat_metal_shed_blue"), P("mat_metal_iron_black")
    glass, red = P("mat_glass_stair_blue"), P("mat_sign_red_header")
    pil = P("mat_pillar_white")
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
        add_uv_quad("Gate2_Header_THTH_SignUV", (13.81, -0.44, 4.30), 6.5, 1.15, 0.0, col, P("mat_sign_gate2_thth"), double_sided=True)
    add_box("Gate2_GuardBooth_TerracottaBase", (8.5, 1.7), (4.2, 3.2, 1.0), 0.0, col, terra)
    assets.place("vnpt_stone_bench", "Gate2_GuardBench", (10.1, 4.2, 0.0), 180.0, col)
    assets.place("trash_bin_dual", "Gate2_GuardTrashBin", (10.9, 1.2, 0.0), 90.0, col)
    add_box("Gate2_GuardBooth_Body", (8.5, 1.7), (4.17, 3.2, 3.27), 1.0, col, cream)
    add_box("Gate2_GuardBooth_Roof", (8.5, 1.7), (4.6, 3.6, 0.18), 4.27, col, grey)
    add_box("Gate2_GuardBooth_RedWhiteHeaderRed", (8.5, 0.25), (3.9, 0.14, 0.55), 4.45, col, red)
    add_box("Gate2_GuardBooth_RedWhiteHeaderWhite", (8.5, 0.22), (3.9, 0.12, 0.28), 5.0, col, pil)
    add_box("Gate2_GuardBooth_BlueNoticeBoard", (10.62, 1.9), (0.12, 1.7, 1.2), 1.4, col, blue)
    add_box("Gate2_GuardBooth_NoticeFrame", (10.68, 1.9), (0.05, 1.86, 1.36), 1.32, col, pil)
    gb = [((8.5, 0.08, 2.5), (3.2, 0.06, 1.3), (0, 0, 0)), ((10.55, 2.6, 2.5), (0.06, 1.3, 1.3), (0, 0, 0))]
    add_batched_boxes("Gate2_GuardBooth_Windows", gb, col, glass)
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


def build_block_a(spec, buildings, P, col, assets: AssetLibrary):
    ba = buildings["bldg_block_a"]
    terra, cream, pcream = P("mat_wall_terracotta"), P("mat_wall_block_a_cream"), P("mat_pillar_white")
    mint, slate, iron = P("mat_wall_mint_plaster"), P("mat_roof_mansard_slate"), P("mat_metal_iron_black")
    gl_dark, gl_blue, gl_can = P("mat_glass_dark_curtain"), P("mat_glass_stair_blue"), P("mat_glass_canopy")
    red_run, grass, sign_red = P("mat_stairs_red_runner"), P("mat_ground_grass"), P("mat_sign_red_header")
    blue = P("mat_metal_shed_blue")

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
            arc_boxes(cx, cy, rx + 0.03, ry + 0.03, a0, a1, 17, fz + 0.9 - 0.06, 0.12, 0.2, band_arc)
            arc_boxes(cx, cy, rx + 0.03, ry + 0.03, a0, a1, 17, fz + 2.96, 0.12, 0.2, band_arc)
        arc_posts(cx, cy, rx + 0.03, ry + 0.03, a0, a1, 17, FLOORS[0] + 0.9, FLOORS[-1] + 2.96, 0.1, mull_arc)
    add_batched_boxes("BlockA_Apse_CurvedWindowBands", glass_arc, col, gl_dark)
    add_batched_boxes("BlockA_Apse_CurvedSillLintels", band_arc, col, pcream)
    add_batched_boxes("BlockA_Apse_CurvedMullions", mull_arc, col, iron)

    # Block A South curved stair bays: solid warm-cream curved stucco drum + narrow central vertical green-glass strip
    # with tilted awning vents + 5th-floor recessed curved loggia tucking flush under the continuous wing Mansard roof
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

        # Narrow central vertical green-teal glass stairwell strip with tilted open hopper/awning vents
        ay = by_ - ry - 0.04
        gw = 2.05
        gz0, gz1 = Z_L1 + 0.28, FLOORS[3] - 0.18
        gh = gz1 - gz0
        gzc = 0.5 * (gz0 + gz1)
        g_panes, g_frames, g_awnings = [], [], []
        g_panes.append(((bx_, ay + 0.02, gzc), (gw, 0.08, gh), (0, 0, 0)))
        g_frames.append(((bx_, ay - 0.04, gz1 + 0.08), (gw + 0.26, 0.20, 0.16), (0, 0, 0)))
        g_frames.append(((bx_, ay - 0.04, gz0 - 0.08), (gw + 0.26, 0.20, 0.16), (0, 0, 0)))
        for sx in (-gw * 0.5 - 0.07, 0.0, gw * 0.5 + 0.07):
            g_frames.append(((bx_ + sx, ay - 0.03, gzc), (0.12 if sx != 0.0 else 0.07, 0.18, gh + 0.16), (0, 0, 0)))
        for fz in (Z_L1 + 0.28, 8.3, 12.45):
            for dz in (1.25, 2.55, 3.85):
                tz = fz + dz
                if tz < gz1 - 0.15:
                    g_frames.append(((bx_, ay - 0.03, tz), (gw + 0.06, 0.16, 0.09), (0, 0, 0)))
            aw_z = fz + 2.15
            if aw_z < gz1 - 0.5:
                g_awnings.append(((bx_, ay - 0.22, aw_z), (gw - 0.14, 0.05, 0.92), (-24.0, 0.0, 0.0)))
                g_frames.append(((bx_, ay - 0.23, aw_z - 0.42), (gw - 0.10, 0.08, 0.06), (-24.0, 0.0, 0.0)))
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterGlassStrip", g_panes, col, gl_blue)
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterAwningVents", g_awnings, col, gl_blue)
        add_batched_boxes(f"BlockA_StairBay{tag}_CenterGlassFrame", g_frames, col, pcream)

    loft("BlockA_WestWing_Mansard", wp, scale_top(wp, 2.5, keep_x=W1), Z_EAVE, Z_WING, col, slate)
    loft("BlockA_EastWing_Mansard", ep, scale_top(ep, 2.5, keep_x=E0), Z_EAVE, Z_WING, col, slate)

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
                dm_boxes.append(((x, ysl + sgn * 0.24, zb - 0.08), (1.82, 0.85, 0.18), (0, 0, 0)))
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

    # Portico back wall with authentic 5 openings: outer 4-story glass strips + 2 flanking arches + grand central arch
    # Openings X spans around center X=76.5:
    #   Outer L: [62.05, 64.35] (w=2.3, Z=4.35..16.5)
    #   Inner L: [68.00, 71.20] (w=3.2, Z_bot=4.20, Z_spring=11.40, crown=13.00)
    #   Center:  [73.70, 79.30] (w=5.6, Z_bot=4.20, Z_spring=11.40, crown=14.20)
    #   Inner R: [81.80, 85.00] (w=3.2, Z_bot=4.20, Z_spring=11.40, crown=13.00)
    #   Outer R: [88.65, 90.95] (w=2.3, Z=4.35..16.5)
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

    # Horizontal rustication bands across front portico wall piers + pilasters
    rust = []
    for px0, px1 in pier_spans:
        pw = px1 - px0
        pm = 0.5 * (px0 + px1)
        z_r = Z_L1 + 0.32
        while z_r < 17.8:
            rust.append(((pm, cy0 - 0.025, z_r), (pw - 0.08, 0.05, 0.44), (0, 0, 0)))
            z_r += 0.54
    add_batched_boxes("BlockA_Portico_RusticationCourses", rust, col, cream)

    # 3 smooth arched glass portals (2 flanking + 1 monumental center with double swing doors)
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

    # 2 outer 4-story vertical rectangular green-glass strips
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

    # Symmetric blue notice boards on portico side return walls
    add_box("BlockA_Portico_NoticeBoardW", (59.62, 21.8), (0.10, 2.6, 1.65), Z_L1 + 1.15, col, blue)
    add_box("BlockA_Portico_NoticeBoardE", (94.68, 21.8), (0.10, 2.6, 1.65), Z_L1 + 1.15, col, blue)

    # Central Pavilion Mansard Roof + Iconic Semicircular Arched Pediment (Fronton)
    top_b, top_t = inset_rect(cx0 - 0.55, 19.0, cx1 + 0.55, cy1, 2.1)
    loft("BlockA_CentralPavilion_MansardLower", top_b, top_t, Z_EAVE + 0.10, Z_WING, col, slate)
    ub, ut = inset_rect(cx0 + 1.55, 21.1, cx1 - 1.55, cy1 - 2.1, 3.2)
    loft("BlockA_CentralPavilion_MansardCap", ub, ut, Z_WING, Z_DOME, col, slate)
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
        add_box(f"BlockA_RoofPenthouse_{tag}_Louver", (px, 35.86), (1.8, 0.08, 1.2), Z_EAVE + 0.55, col, iron)

    plinth_y0, plinth_y1 = 17.6, 24.0
    add_box("BlockA_Portico_TerracottaPlinth", (76.5, (plinth_y0 + plinth_y1) / 2), (36.0, plinth_y1 - plinth_y0, Z_L1 - 0.12), 0.0, col, terra)
    add_box("BlockA_Portico_PlinthCornice", (76.5, (plinth_y0 + plinth_y1) / 2 - 0.1), (36.6, plinth_y1 - plinth_y0 + 0.2, 0.12), Z_L1 - 0.12, col, pcream)
    add_box("BlockA_Portico_Floor", (76.5, (plinth_y0 + plinth_y1) / 2), (36.0, plinth_y1 - plinth_y0, 0.04), Z_L1, col, P("mat_ground_sanh_b_marble"))
    add_box("BlockA_Portico_SideReturnW", (59.2, 21.7), (0.65, 4.9, Z_EAVE - Z_L1), Z_L1, col, cream)
    add_box("BlockA_Portico_SideReturnE", (95.1, 21.7), (0.65, 4.9, Z_EAVE - Z_L1), Z_L1, col, cream)

    col_dxs = (-14.6, -9.0, -3.4, 3.4, 9.0, 14.6)
    for k, dx in enumerate(col_dxs):
        add_classical_column(f"BlockA_PorticoColumn{k}", (76.5 + dx, 19.2), 0.68, Z_L1, 18.35, col, pcream, pcream)

    # Entablature: stepped architrave, cream frieze, full-width 3D metallic gold letters, dentil cornice
    add_box("BlockA_Portico_ArchitraveLo", (77.15, 19.2), (36.5, 1.65, 0.36), 18.35, col, pcream)
    add_box("BlockA_Portico_ArchitraveHi", (77.15, 19.12), (36.9, 1.88, 0.24), 18.71, col, pcream)
    gold_mat = P("mat_gold_frieze", "mat_wall_colonial_ochre")
    add_box("BlockA_Portico_Frieze", (77.15, 19.25), (36.6, 1.38, 1.30), 18.95, col, cream)
    title_font = _pick_font_path(FONT_SANS_CANDIDATES)
    add_3d_text_mesh(
        "BlockA_Portico_3DGoldTitle",
        "TRƯỜNG ĐẠI HỌC SƯ PHẠM THÀNH PHỐ HỒ CHÍ MINH",
        (76.50, 18.47, 19.58),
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
    dentils = []
    dx_cur = 58.95
    while dx_cur <= 95.35:
        dentils.append(((dx_cur, 17.96, 20.38), (0.20, 0.22, 0.22), (0, 0, 0)))
        dx_cur += 0.42
    add_batched_boxes("BlockA_Portico_Dentils", dentils, col, pcream)
    add_box("BlockA_Portico_CorniceCap", (77.15, 18.92), (37.8, 2.65, 0.42), 20.51, col, pcream)

    # Coffered portico ceiling with deep beams behind every column + recessed downlights
    add_box("BlockA_PorticoCeiling", (77.15, 21.4), (36.5, 5.4, 0.26), 18.52, col, cream)
    coffers = [
        ((77.15, 19.35, 18.38), (36.2, 0.45, 0.34), (0, 0, 0)),
        ((77.15, 21.55, 18.38), (36.2, 0.36, 0.28), (0, 0, 0)),
        ((77.15, 23.75, 18.38), (36.2, 0.45, 0.34), (0, 0, 0)),
    ]
    for dx in col_dxs:
        coffers.append(((76.5 + dx, 21.55, 18.36), (0.58, 4.75, 0.36), (0, 0, 0)))
    add_batched_boxes("BlockA_Portico_CofferedBeams", coffers, col, pcream)
    downlights = []
    lamp_mat = P("mat_lamp_globe", "mat_pillar_white")
    for a, b in zip(col_dxs[:-1], col_dxs[1:]):
        mx = 76.5 + 0.5 * (a + b)
        for ly in (20.45, 22.65):
            downlights.append(((mx, ly, 18.50), (0.34, 0.34, 0.04), (0, 0, 0)))
    add_batched_boxes("BlockA_Portico_Downlights", downlights, col, lamp_mat)

    add_balustrade_strip("BlockA_Portico_BalustradeW", (59.0, 17.8), (69.4, 17.8), Z_L1, 1.0, 0.7, col, pcream)
    add_balustrade_strip("BlockA_Portico_BalustradeE", (83.6, 17.8), (94.0, 17.8), Z_L1, 1.0, 0.7, col, pcream)
    add_balustrade_strip("BlockA_Portico_BalustradeSideW", (59.0, 17.8), (59.0, 23.6), Z_L1, 1.0, 0.7, col, pcream)
    add_balustrade_strip("BlockA_Portico_BalustradeSideE", (94.0, 17.8), (94.0, 23.6), Z_L1, 1.0, 0.7, col, pcream)

    # Grand Stairs: 3 terracotta-red runners (zero Z-fighting offset +0.028m Z, -0.032m Y) + white cheek walls with terracotta coping
    sx0, sx1 = 69.5, 83.5
    wst = sx1 - sx0
    add_stepped_stair_flight("BlockA_GrandStairs_Lower", 76.5, wst, 9.6, 13.2, 0.0, 2.07, 12, col, pcream)
    add_box("BlockA_GrandStairs_MidLanding", (76.5, 14.1), (wst, 1.8, 2.07), 0.0, col, pcream)
    add_stepped_stair_flight("BlockA_GrandStairs_Upper", 76.5, wst, 15.0, 17.6, 2.07, Z_L1, 13, col, pcream)
    add_box("BlockA_GrandStairs_MidLandingTop", (76.5, 14.1), (wst, 1.8, 0.03), 2.072, col, P("mat_ground_sanh_b_marble"))
    add_box("BlockA_GrandStairs_MasonryPlinth", (76.5, 12.0), (wst + 1.6, 6.0, 0.35), 0.0, col, terra)
    for k, (rx_, rw_) in enumerate(((70.65, 1.45), (76.50, 2.15), (82.35, 1.45))):
        add_stepped_stair_flight(f"BlockA_Stairs_RunnerLo{k}", rx_, rw_, 9.565, 13.165, 0.028, 2.098, 12, col, red_run, solid_base=False)
        add_stepped_stair_flight(f"BlockA_Stairs_RunnerUp{k}", rx_, rw_, 14.965, 17.565, 2.098, Z_L1 + 0.028, 13, col, red_run, solid_base=False)
        add_box(f"BlockA_Stairs_RunnerLand{k}", (rx_, 14.1), (rw_, 1.82, 0.03), 2.104, col, red_run)
    for sgn, name in ((-1, "W"), (1, "E")):
        cxw = 76.5 + sgn * (wst / 2 + 0.28)
        add_sloped_ramp(f"BlockA_StairCheek{name}_Lo", cxw, 0.54, 9.6, 13.2, 0.96, 2.86, 2.95, col, pcream)
        add_sloped_ramp(f"BlockA_StairCheek{name}_Up", cxw, 0.54, 15.0, 17.6, 3.06, 4.96, 3.05, col, pcream)
        add_box(f"BlockA_StairCheek{name}_Mid", (cxw, 14.1), (0.54, 1.8, 2.86), 0.0, col, pcream)
        add_sloped_ramp(f"BlockA_StairCoping{name}_Lo", cxw, 0.64, 9.58, 13.22, 1.07, 2.97, 0.09, col, red_run)
        add_sloped_ramp(f"BlockA_StairCoping{name}_Up", cxw, 0.64, 14.98, 17.62, 3.17, 5.07, 0.09, col, red_run)
        add_box(f"BlockA_StairCopingMid{name}", (cxw, 14.1), (0.64, 1.82, 0.10), 2.88, col, red_run)
        add_sloped_ramp(f"BlockA_Handrail{name}_Lo", cxw, 0.07, 9.6, 13.2, 2.04, 3.94, 0.06, col, iron)
        add_sloped_ramp(f"BlockA_Handrail{name}_Up", cxw, 0.07, 15.0, 17.6, 4.14, 6.04, 0.06, col, iron)
        add_box(f"BlockA_HandrailMid{name}", (cxw, 14.1), (0.07, 1.8, 0.06), 3.98, col, iron)
        for yy in (9.9, 11.4, 12.9, 15.4, 16.5, 17.5):
            zz = 2.04 + (yy - 9.6) * 0.53 if yy < 13.5 else 4.14 + (yy - 15.0) * 0.73
            add_box(f"BlockA_HandrailPost{name}{yy}", (cxw, yy), (0.06, 0.06, 1.0), zz - 1.0, col, iron)
    for sgn, name in ((-1, "W"), (1, "E")):
        pcx = 76.5 + sgn * (wst / 2 + 0.55)
        a0, a1 = (180, 270) if sgn < 0 else (270, 360)
        add_curved_prism(f"BlockA_Planter{name}_Bed", (pcx, 17.4), 7.0, 7.0, 0.0, 0.55, a0, a1, 14, col, terra, grass)
        add_curved_prism(f"BlockA_Planter{name}_Soil", (pcx, 17.4), 6.7, 6.7, 0.5, 0.62, a0, a1, 14, col, grass)
        arc_b = []
        arc_boxes(pcx, 17.4, 7.05, 7.05, a0, a1, 14, 0.6, 0.12, 0.3, arc_b)
        add_batched_boxes(f"BlockA_Planter{name}_Coping", arc_b, col, pcream)
        for k in range(5):
            ang = math.radians(a0 + 10 + k * (a1 - a0 - 20) / 4)
            rr = 3.0 + (k % 2) * 1.8
            assets.place("hedge_bush", f"BlockA_Planter{name}_Shrub{k}", (pcx + rr * math.cos(ang), 17.4 + rr * math.sin(ang), 0.56), k * 65.0, col, (0.78, 0.78, 0.88))

    for idx, (ux, uy, uz) in enumerate([
        (69.25, 14.1, 3.0),
        (83.75, 14.1, 3.0),
        (62.5, 18.2, Z_L1 + 0.04),
        (68.1, 18.2, Z_L1 + 0.04),
        (84.9, 18.2, Z_L1 + 0.04),
        (90.5, 18.2, Z_L1 + 0.04),
    ]):
        assets.place("potted_bougainvillea", f"BlockA_BougainvilleaUrn_{idx:02d}", (ux, uy, uz), idx * 45.0, col)

    for k, (cx_, cy_) in enumerate(((68.0, 30.0), (85.0, 30.0), (68.0, 36.0), (85.0, 36.0))):
        add_classical_column(f"SanhA_InnerColumn{k}", (cx_, cy_), 0.5, Z_L1, 17.0, col, pcream, pcream)
    if "mat_sanh_a_compass" in P._m:
        add_uv_quad("SanhA_CompassMedallionUV", (76.5, 31.5, Z_L1 + 0.055), 6.6, 6.6, 0.0, col, P("mat_sanh_a_compass"), pitch_deg=-90.0)
    else:
        add_cylinder("SanhA_CompassMedallion", (76.5, 31.5), 3.3, Z_L1, Z_L1 + 0.06, 32, col, red_run)
        add_cylinder("SanhA_CompassMedallionInner", (76.5, 31.5), 2.6, Z_L1 + 0.06, Z_L1 + 0.09, 32, col, P("mat_wall_colonial_ochre"))
        pts = [((76.5, 31.5, Z_L1 + 0.12), (6.8, 0.18 if k % 2 == 0 else 0.1, 0.03), (0, 0, k * 45)) for k in range(4)]
        add_batched_boxes("SanhA_CompassPointers", pts, col, pcream)
    add_box("SanhA_ElevatorShaft", (64.5, 37.2), (3.6, 3.6, 16.0), Z_L1, col, red_run)
    add_box("SanhA_ElevatorDoors", (64.5, 35.35), (3.0, 0.1, 2.5), Z_L1, col, iron)
    for k, ex in enumerate((63.7, 65.3)):
        add_box(f"SanhA_ElevatorDoor{k}", (ex, 35.3), (1.2, 0.08, 2.4), Z_L1, col, P("mat_wall_light_grey"))
    add_stepped_stair_flight("SanhA_GraniteStair", 90.0, 5.0, 39.6, 33.6, Z_L1, 8.3, 20, col, terra)
    add_balustrade_strip("SanhA_StairBalustradeW", (87.5, 39.6), (87.5, 33.6), 5.6, 1.0, 0.8, col, iron)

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
        add_window_facade_strip(f"BlockA_Win_{nm}", p0, p1, FLOORS, 2.0, 1.3, 3.1, 0.9, 0.05, col, pcream, gl_dark)
    for nm, (p0, p1) in {"NorthW": ((58.5, WY1), (25.0, WY1)), "NorthE": ((128.0, EY1), (96.0, EY1)), "NorthC": ((95.0, cy1), (60.0, cy1))}.items():
        add_window_facade_strip(f"BlockA_Win_{nm}", p0, p1, FLOORS, 2.0, 1.3, 3.1, 0.9, 0.05, col, pcream, gl_dark)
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

    str_boxes = []
    for fz in (8.3, 12.45, 16.6):
        for x0, x1, y in ((26.0, 58.9, WY0), (95.4, 128.0, EY0)):
            str_boxes.append((((x0 + x1) / 2, y - 0.06, fz - 0.55), (x1 - x0, 0.2, 0.22), (0, 0, 0)))
        for x0, x1, y in ((25.0, 58.9, WY1), (95.4, 128.0, EY1)):
            str_boxes.append((((x0 + x1) / 2, y + 0.06, fz - 0.55), (x1 - x0, 0.2, 0.22), (0, 0, 0)))
    for x0, x1, y in ((24.5, 58.9, WY0), (95.4, 128.6, EY0)):
        str_boxes.append((((x0 + x1) / 2, y - 0.2, Z_EAVE - 0.2), (x1 - x0, 0.6, 0.4), (0, 0, 0)))
    add_batched_boxes("BlockA_Stringcourses_Cornices", str_boxes, col, pcream)

    pil_boxes_n, pil_boxes_s, caps, cream_cyl = [], [], [], []
    xs_n = [27.0 + i * (57.5 - 27.0) / 7 for i in range(8)] + [96.5 + i * (127.0 - 96.5) / 7 for i in range(8)]
    xs_s = [26.5, 30.5, 44.5, 48.5, 52.5, 56.5, 97.0, 101.0, 105.0, 122.0, 126.0, 128.0]
    for x in xs_n:
        pil_boxes_n.append(((x, 32.7, 1.9), (0.7, 0.7, 3.8), (0, 0, 0)))
        caps.append(((x, 32.7, 3.9), (0.9, 0.9, 0.2), (0, 0, 0)))
    for x in xs_s:
        y = 19.9 if x < 60 else 19.5
        pil_boxes_s.append(((x, y, 1.9), (0.7, 0.7, 3.8), (0, 0, 0)))
        caps.append(((x, y, 3.9), (0.9, 0.9, 0.2), (0, 0, 0)))
    add_batched_boxes("BlockA_ColonnadeNorthPillars16", pil_boxes_n, col, terra)
    add_batched_boxes("BlockA_ColonnadeSouthPillars12", pil_boxes_s, col, terra)
    add_batched_boxes("BlockA_ColonnadePillarCaps", caps, col, pcream)
    for x in (59.5, 93.8):
        add_box(f"BlockA_PorticoGroundPillar{x}", (x, 18.4), (1.0, 1.0, Z_L1 - 0.12), 0.0, col, terra)
    for cx_, cxe in ((40.0, 46.0), (112.0, 118.0)):
        pass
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

    for k, (cx_, yy) in enumerate(((46.0, 21.8), (34.0, 21.8), (106.0, 21.4), (118.0, 21.4))):
        gl, rib = [], []
        w = 5.0
        for seg, (pitch, yo, zo) in enumerate(((22, 0.0, 3.55), (14, 1.0, 3.2), (5, 2.0, 2.98))):
            gl.append(((cx_, yy - 1.5 + yo * 0.0 - 0.5 - seg * 0.0 - yo * -1.0 * 0.0 - 0.0 - yo * 0.0 - 0.0 - (0.0), zo), (w, 1.1, 0.07), (-pitch, 0, 0)))
        gl = [((cx_, yy - 2.6 + 1.05 * i, z), (w, 1.1, 0.07), (-p, 0, 0)) for i, (p, z) in enumerate(((24, 3.65), (14, 3.3), (5, 3.1)))]
        for i, (p, z) in enumerate(((24, 3.65), (14, 3.3), (5, 3.1))):
            for dx in (-w / 2, -w / 4, 0.0, w / 4, w / 2):
                rib.append(((cx_ + dx, yy - 2.6 + 1.05 * i, z - 0.02), (0.06, 1.15, 0.1), (-p, 0, 0)))
        for dx in (-w / 2 + 0.3, w / 2 - 0.3):
            rib.append(((cx_ + dx, yy - 0.85, 2.78), (0.07, 1.9, 0.07), (26, 0, 0)))
        add_batched_boxes(f"BlockA_CurvedGlassCanopy{k}", gl, col, gl_can)
        add_batched_boxes(f"BlockA_CurvedCanopyMullions{k}", rib, col, iron)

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
