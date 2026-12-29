#!/usr/bin/env python3
"""Zone 2: Block B (7F open Sanh B pilotis), Block C (11F East rotunda + Canteen), skybridges, Card-Swipe Booth."""

from __future__ import annotations

import math
import random

import bmesh
from mathutils import Euler, Vector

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


def _add_organic_pergola_vines(
    name: str,
    x_spans: list[tuple[float, float]],
    y_front: float,
    y_back: float,
    z_top: float,
    post_xy_list: list[tuple[float, float]],
    col,
    stem_mat,
    canopy_mat,
    vine_mat,
    flower_mat=None,
    seed: int = 2026,
) -> None:
    """Organic pergola greenery: slender woody stems, smooth-shaded irregular foliage tufts, drooping tendrils & blossom accents."""
    rng = random.Random(seed)
    bm_stems = bmesh.new()
    bm_canopy = bmesh.new()
    bm_vine = bmesh.new()
    bm_flower = bmesh.new()

    def _add_tube_segment(bm, p0: Vector, p1: Vector, r0: float, r1: float, segs: int = 5) -> None:
        vec = p1 - p0
        ln = vec.length
        if ln < 1e-4:
            return
        z_axis = vec.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(z_axis.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        x_axis = up.cross(z_axis).normalized()
        y_axis = z_axis.cross(x_axis).normalized()
        ring0, ring1 = [], []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            off0 = (x_axis * ca + y_axis * sa) * r0
            off1 = (x_axis * ca + y_axis * sa) * r1
            ring0.append(bm.verts.new(p0 + off0))
            ring1.append(bm.verts.new(p1 + off1))
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ring0[s], ring0[sn], ring1[sn], ring1[s]))
            f.smooth = True

    def _add_organic_tuft(bm, center: tuple[float, float, float], rx: float, ry: float, rz: float) -> None:
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        verts = res["verts"]
        rot = Euler(
            (rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45), rng.uniform(0.0, math.tau)),
            "XYZ",
        ).to_matrix()
        cx, cy, cz = center
        for v in verts:
            jitter = rng.uniform(0.72, 1.24)
            p = Vector((v.co.x * rx * jitter, v.co.y * ry * jitter, v.co.z * rz * jitter))
            p = rot @ p
            v.co = Vector((cx + p.x, cy + p.y, cz + p.z))
        for v in verts:
            for f in v.link_faces:
                f.smooth = True

    # 1. Climbing woody stems & foliage spiraling gently up pergola posts
    for px, py in post_xy_list:
        ang0 = rng.uniform(0.0, math.tau)
        n_steps = 6
        prev_pt = Vector((px + math.cos(ang0) * 0.10, py + math.sin(ang0) * 0.10, 0.25))
        for s in range(1, n_steps + 1):
            t = s / n_steps
            ang = ang0 + t * 3.4
            rad = 0.10 + rng.uniform(-0.015, 0.025)
            cur_pt = Vector((px + math.cos(ang) * rad, py + math.sin(ang) * rad, 0.25 + (z_top - 0.30) * t))
            _add_tube_segment(bm_stems, prev_pt, cur_pt, 0.026 * (1.0 - 0.35 * t), 0.022 * (1.0 - 0.35 * t))
            if s >= 2:
                target_bm = bm_vine if (s % 2 == 0) else bm_canopy
                _add_organic_tuft(
                    target_bm,
                    (cur_pt.x + math.cos(ang) * 0.06, cur_pt.y + math.sin(ang) * 0.06, cur_pt.z),
                    rng.uniform(0.11, 0.18),
                    rng.uniform(0.11, 0.18),
                    rng.uniform(0.10, 0.17),
                )
            prev_pt = cur_pt

    # 2. Overhead meandering woody runners, layered organic canopy tufts & drooping front tendrils
    y_depth = max(0.8, y_back - y_front)
    for x0, x1 in x_spans:
        span = x1 - x0
        # 3 meandering longitudinal woody runners across the rafters
        for r_idx in range(3):
            ry_base = y_front + y_depth * (0.20 + 0.30 * r_idx)
            n_r = max(5, int(round(span / 2.2)))
            prev_r = Vector((x0, ry_base + rng.uniform(-0.18, 0.18), z_top + 0.03))
            for k in range(1, n_r + 1):
                tk = k / n_r
                cur_r = Vector((
                    x0 + span * tk,
                    ry_base + math.sin(tk * math.pi * 2.5 + r_idx) * 0.24 + rng.uniform(-0.10, 0.10),
                    z_top + 0.04 + rng.uniform(-0.03, 0.05),
                ))
                _add_tube_segment(bm_stems, prev_r, cur_r, 0.024, 0.022)
                prev_r = cur_r

        # Layered organic canopy clusters (natural gaps so timber pergola rafters peek through)
        n_clusters = max(14, int(round(span * 3.0)))
        for _ in range(n_clusters):
            vx = rng.uniform(x0 - 0.12, x1 + 0.12)
            vy = rng.uniform(y_front - 0.12, y_back + 0.12)
            vz = z_top + rng.uniform(0.04, 0.24)
            target_bm = bm_canopy if rng.random() < 0.55 else bm_vine
            _add_organic_tuft(
                target_bm,
                (vx, vy, vz),
                rng.uniform(0.22, 0.40),
                rng.uniform(0.18, 0.34),
                rng.uniform(0.10, 0.20),
            )
            if flower_mat is not None and rng.random() < 0.18:
                _add_organic_tuft(
                    bm_flower,
                    (vx + rng.uniform(-0.14, 0.14), vy + rng.uniform(-0.14, 0.14), vz + rng.uniform(0.04, 0.12)),
                    rng.uniform(0.09, 0.16),
                    rng.uniform(0.09, 0.16),
                    rng.uniform(0.07, 0.12),
                )

        # Graceful drooping leafy vine tendrils along front eave (and sparse back edge)
        n_tendrils = max(8, int(round(span * 1.35)))
        for k in range(n_tendrils):
            tx = x0 + span * ((k + rng.uniform(0.15, 0.85)) / n_tendrils)
            ty = y_front - rng.uniform(0.02, 0.16)
            drop_len = rng.uniform(0.45, 1.08)
            n_seg = 4
            prev_t = Vector((tx, ty, z_top + 0.02))
            for s in range(1, n_seg + 1):
                ts = s / n_seg
                cur_t = Vector((
                    tx + math.sin(ts * 3.1 + k) * 0.07,
                    ty - 0.04 * ts + rng.uniform(-0.02, 0.02),
                    z_top + 0.02 - drop_len * ts,
                ))
                _add_tube_segment(bm_stems, prev_t, cur_t, 0.014 * (1.0 - 0.5 * ts), 0.010 * (1.0 - 0.5 * ts), segs=4)
                taper = 1.0 - 0.42 * ts
                _add_organic_tuft(
                    bm_vine if (s % 2 == 1) else bm_canopy,
                    (cur_t.x, cur_t.y, cur_t.z),
                    rng.uniform(0.09, 0.15) * taper,
                    rng.uniform(0.08, 0.14) * taper,
                    rng.uniform(0.11, 0.18) * taper,
                )
                prev_t = cur_t
            if flower_mat is not None and rng.random() < 0.22:
                _add_organic_tuft(
                    bm_flower,
                    (tx, ty - 0.04, z_top - drop_len * 0.45),
                    rng.uniform(0.08, 0.13),
                    rng.uniform(0.08, 0.13),
                    rng.uniform(0.08, 0.12),
                )

    if len(bm_stems.verts) > 0:
        link_mesh_obj(f"{name}_VineStems", bm_stems, col, [stem_mat])
    else:
        bm_stems.free()
    if len(bm_canopy.verts) > 0:
        link_mesh_obj(f"{name}_VinesCanopy", bm_canopy, col, [canopy_mat])
    else:
        bm_canopy.free()
    if len(bm_vine.verts) > 0:
        link_mesh_obj(f"{name}_VinesDrape", bm_vine, col, [vine_mat])
    else:
        bm_vine.free()
    if flower_mat is not None and len(bm_flower.verts) > 0:
        link_mesh_obj(f"{name}_VinesBougainvillea", bm_flower, col, [flower_mat])
    else:
        bm_flower.free()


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
    concrete = P("mat_wall_cool_concrete", "mat_wall_light_grey")
    glass = P("mat_glass_dark_curtain")
    iron = P("mat_metal_iron_black")
    inox = P("mat_chrome_inox", "mat_pillar_white")
    maroon = P("mat_table_maroon", "mat_stairs_red_runner")
    sign_b = P("mat_sign_letter_b", "mat_metal_shed_blue")
    wood_louver = P("mat_wood_pergola_redbrown", "mat_bark_trunk")
    canopy_leaf = P("mat_foliage_canopy")
    vine_leaf = P("mat_vine_foliage", "mat_foliage_canopy")
    lamp_glow = P("mat_lamp_globe", "mat_pillar_white")
    blue = P("mat_metal_shed_blue")
    red_banner = P("mat_sign_red_header")
    yellow = P("mat_line_yellow")

    z_plinth = 0.45
    z_l1 = 4.20
    z_roof = 26.00
    z_top = 26.80
    floor_h = (z_roof - z_l1) / 6.0
    upper_zs = [z_l1 + i * floor_h for i in range(6)]

    add_extruded_polygon("BlockB_SanhB_MarbleFloor", poly, 0.0, z_plinth, col, grey, slate_floor)
    add_box("BlockB_South_MarblePlinth", (63.0, 68.8), (58.0, 2.8, z_plinth), 0.0, col, grey, slate_floor)
    plinth_trims = [
        ((63.0, 67.40, z_plinth - 0.055), (58.12, 0.16, 0.11), (0, 0, 0)),
        ((63.0, 67.35, z_plinth - 0.15), (58.06, 0.08, 0.09), (0, 0, 0)),
        ((33.96, 68.80, z_plinth - 0.055), (0.14, 2.86, 0.11), (0, 0, 0)),
        ((92.04, 68.80, z_plinth - 0.055), (0.14, 2.86, 0.11), (0, 0, 0)),
    ]
    add_batched_boxes("BlockB_South_PlinthEdgeTrim", plinth_trims, col, base_dark)

    ramp_posts, ramp_grooves, ramp_tactile = [], [], []
    ramp_pitch_deg = math.degrees(math.atan2(z_plinth, 67.42 - 65.0))
    for tag, rx in (("W", 58.0), ("E", 81.6)):
        add_sloped_ramp(f"BlockB_SouthRamp_{tag}", rx, 3.2, 65.0, 67.42, 0.0, z_plinth, 0.45, col, slate_floor)
        for side in (-1.55, 1.55):
            add_sloped_ramp(f"BlockB_RampRail_{tag}_{side:+.1f}", rx + side, 0.06, 65.1, 67.4, 0.90, z_plinth + 0.90, 0.06, col, inox)
            add_sloped_ramp(f"BlockB_RampMidRail_{tag}_{side:+.1f}", rx + side, 0.045, 65.1, 67.4, 0.56, z_plinth + 0.56, 0.045, col, inox)
            for t_p in (0.0, 0.5, 1.0):
                py_r = 65.15 + (67.38 - 65.15) * t_p
                pz_r = z_plinth * t_p
                ramp_posts.append(((rx + side, py_r, pz_r + 0.46), (0.06, 0.06, 0.92), (0, 0, 0)))
                ramp_posts.append(((rx + side, py_r, pz_r + 0.03), (0.14, 0.14, 0.06), (0, 0, 0)))
        for g in range(9):
            tg = (g + 0.5) / 9.0
            gy = 65.08 + (67.34 - 65.08) * tg
            gz = z_plinth * tg + 0.008
            ramp_grooves.append(((rx, gy, gz), (2.82, 0.05, 0.014), (ramp_pitch_deg, 0.0, 0.0)))
        ramp_tactile.append(((rx, 64.86, 0.018), (3.10, 0.24, 0.012), (0, 0, 0)))
        ramp_tactile.append(((rx, 67.56, z_plinth + 0.007), (3.10, 0.24, 0.012), (0, 0, 0)))
    add_batched_boxes("BlockB_RampStanchions", ramp_posts, col, inox)
    add_batched_boxes("BlockB_RampAntiSlipGrooves", ramp_grooves, col, base_dark)
    add_batched_boxes("BlockB_RampTactileStrips", ramp_tactile, col, yellow)

    perg_bases, perg_timber, perg_post_xy = [], [], []
    y_front, y_back = 65.30, 67.24
    y_mid = (y_front + y_back) * 0.5
    perg_spans = [(36.0, 55.5), (61.0, 78.5)]
    for x0, x1 in perg_spans:
        span = x1 - x0
        cx_p = (x0 + x1) * 0.5
        n_posts = max(4, int(round(span / 3.25)) + 1)
        for i in range(n_posts):
            px = x0 + span * (i / (n_posts - 1))
            for py in (y_front, y_back):
                perg_bases.append(((px, py, 0.09), (0.22, 0.22, 0.18), (0, 0, 0)))
                perg_timber.append(((px, py, 1.72), (0.16, 0.16, 3.08), (0, 0, 0)))
                if i % 2 == 0 or py == y_front:
                    perg_post_xy.append((px, py))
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
    add_batched_boxes("BlockB_SanhB_PergolaBases", perg_bases, col, base_dark)
    add_batched_boxes("BlockB_SanhB_PergolaTimber", perg_timber, col, wood_louver)
    _add_organic_pergola_vines(
        "BlockB_SanhB_Pergola",
        perg_spans,
        y_front,
        y_back,
        3.48,
        perg_post_xy,
        col,
        base_dark,
        canopy_leaf,
        vine_leaf,
        P("mat_bougainvillea", "mat_sign_red_header"),
        seed=2026,
    )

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

    # Sanh B ceiling structural grid beams & linear LED light bars
    ceil_beams, ceil_led_housings, ceil_led_glow = [], [], []
    for cy_b in (71.2, 77.6, 84.4, 91.2):
        bx0, bx1 = (35.2, 91.5) if cy_b < 77.0 else (35.2, 128.0)
        ceil_beams.append((((bx0 + bx1) * 0.5, cy_b, z_l1 - 0.20), (bx1 - bx0, 0.36, 0.40), (0, 0, 0)))
    for cx_b in col_xs[:11]:
        by0 = 71.2 if cx_b <= 91.5 else 77.6
        by1 = 91.2
        ceil_beams.append(((cx_b, (by0 + by1) * 0.5, z_l1 - 0.20), (0.34, by1 - by0, 0.40), (0, 0, 0)))
    for lx in (42.4, 49.7, 56.9, 64.2, 71.4, 78.7, 85.9, 93.2, 100.4):
        for ly in (74.4, 81.0, 87.8):
            if 65.5 <= lx <= 76.5 and 81.5 <= ly <= 90.0:
                continue
            if lx > 91.5 and ly < 77.6:
                continue
            ceil_led_housings.append(((lx, ly, z_l1 - 0.05), (2.40, 0.18, 0.07), (0, 0, 0)))
            ceil_led_glow.append(((lx, ly, z_l1 - 0.095), (2.28, 0.12, 0.03), (0, 0, 0)))
    add_batched_boxes("BlockB_Pilotis_CeilingBeams", ceil_beams, col, white)
    add_batched_boxes("BlockB_Pilotis_LEDHousings", ceil_led_housings, col, inox)
    add_batched_boxes("BlockB_Pilotis_LEDLightBars", ceil_led_glow, col, lamp_glow)

    # Campus notice boards & hanging red/yellow banners on Sanh B structural columns
    col_board_frames, col_board_blue, col_board_paper = [], [], []
    for ncx, ncy in ((64.2, 77.6), (78.7, 77.6), (64.2, 84.4), (78.7, 84.4)):
        col_board_frames.append(((ncx, ncy - 0.35, z_plinth + 1.55), (0.58, 0.06, 0.86), (0, 0, 0)))
        col_board_blue.append(((ncx, ncy - 0.375, z_plinth + 1.55), (0.50, 0.03, 0.78), (0, 0, 0)))
        col_board_paper.append(((ncx - 0.11, ncy - 0.392, z_plinth + 1.64), (0.18, 0.015, 0.24), (0, 0, 0)))
        col_board_paper.append(((ncx + 0.11, ncy - 0.392, z_plinth + 1.64), (0.18, 0.015, 0.24), (0, 0, 0)))
        col_board_paper.append(((ncx, ncy - 0.392, z_plinth + 1.36), (0.36, 0.015, 0.22), (0, 0, 0)))
    add_batched_boxes("BlockB_Pilotis_NoticeBoardFrames", col_board_frames, col, inox)
    add_batched_boxes("BlockB_Pilotis_NoticeBoardBacking", col_board_blue, col, blue)
    add_batched_boxes("BlockB_Pilotis_NoticeBoardSheets", col_board_paper, col, pil)

    col_banners_red, col_banners_yel, col_banner_rods = [], [], []
    for bcx in (56.95, 85.95):
        col_banner_rods.append(((bcx, 70.82, z_plinth + 3.02), (0.64, 0.05, 0.04), (0, 0, 0)))
        col_banner_rods.append(((bcx, 70.82, z_plinth + 1.18), (0.64, 0.05, 0.04), (0, 0, 0)))
        col_banners_red.append(((bcx, 70.84, z_plinth + 2.10), (0.56, 0.03, 1.82), (0, 0, 0)))
        col_banners_yel.append(((bcx, 70.82, z_plinth + 2.74), (0.42, 0.02, 0.14), (0, 0, 0)))
        col_banners_yel.append(((bcx, 70.82, z_plinth + 2.10), (0.34, 0.02, 0.42), (0, 0, 0)))
    add_batched_boxes("BlockB_Pilotis_BannerRods", col_banner_rods, col, inox)
    add_batched_boxes("BlockB_Pilotis_ColumnBannersRed", col_banners_red, col, red_banner)
    add_batched_boxes("BlockB_Pilotis_ColumnBannersGold", col_banners_yel, col, yellow)

    add_box("BlockB_Ground_WestStairCore", (36.2, 94.5), (4.6, 7.6, z_l1 - z_plinth), z_plinth, col, white)
    add_box("BlockB_Ground_EastStairCore", (125.6, 94.5), (6.6, 7.6, z_l1 - z_plinth), z_plinth, col, white)

    add_box("BlockB_SanhB_ElevatorCore", (71.0, 85.8), (10.4, 7.2, z_l1 - z_plinth), z_plinth, col, white)
    add_box("BlockB_SanhB_CoreBaseboard", (71.0, 85.8), (10.52, 7.32, 0.45), z_plinth, col, base_dark)
    elev_stripes, elev_doors, elev_frames, elev_jambs, elev_disp_glow = [], [], [], [], []
    for ex in (67.8, 71.0, 74.2):
        # Recessed brushed-inox double-leaf elevator doors with crisp jamb surround
        elev_doors.append(((ex - 0.34, 82.19, z_plinth + 1.15), (0.65, 0.06, 2.28), (0, 0, 0)))
        elev_doors.append(((ex + 0.34, 82.19, z_plinth + 1.15), (0.65, 0.06, 2.28), (0, 0, 0)))
        elev_frames.append(((ex, 82.16, z_plinth + 1.15), (0.035, 0.08, 2.28), (0, 0, 0)))
        elev_jambs.append(((ex - 0.72, 82.14, z_plinth + 1.16), (0.09, 0.14, 2.34), (0, 0, 0)))
        elev_jambs.append(((ex + 0.72, 82.14, z_plinth + 1.16), (0.09, 0.14, 2.34), (0, 0, 0)))
        elev_jambs.append(((ex, 82.14, z_plinth + 2.33), (1.53, 0.14, 0.09), (0, 0, 0)))
        # Floor indicator display bezel + glowing LED strip above door
        elev_frames.append(((ex, 82.08, z_plinth + 2.55), (0.46, 0.05, 0.18), (0, 0, 0)))
        elev_disp_glow.append(((ex, 82.05, z_plinth + 2.55), (0.34, 0.03, 0.09), (0, 0, 0)))
        # Burgundy stone surround pilasters + header band
        elev_stripes.append(((ex - 0.94, 82.14, z_plinth + 1.85), (0.34, 0.10, 3.65), (0, 0, 0)))
        elev_stripes.append(((ex + 0.94, 82.14, z_plinth + 1.85), (0.34, 0.10, 3.65), (0, 0, 0)))
        elev_stripes.append(((ex, 82.14, z_plinth + 2.58), (2.22, 0.09, 0.44), (0, 0, 0)))
    # Call button faceplates between elevators
    for bx_c in (69.40, 72.60):
        elev_jambs.append(((bx_c, 82.08, z_plinth + 1.12), (0.14, 0.04, 0.28), (0, 0, 0)))
        elev_disp_glow.append(((bx_c, 82.055, z_plinth + 1.17), (0.04, 0.02, 0.04), (0, 0, 0)))
        elev_disp_glow.append(((bx_c, 82.055, z_plinth + 1.07), (0.04, 0.02, 0.04), (0, 0, 0)))
    add_batched_boxes("BlockB_Elevators_Doors", elev_doors, col, inox)
    add_batched_boxes("BlockB_Elevators_DoorJambs", elev_jambs, col, grey)
    add_batched_boxes("BlockB_Elevators_DoorSeams", elev_frames, col, iron)
    add_batched_boxes("BlockB_Elevators_Indicators", elev_disp_glow, col, lamp_glow)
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

    balc_slabs, balc_drip_ledges, balc_rail_caps = [], [], []
    louver_strips, vert_brown_louvers, louver_transoms = [], [], []
    corr_lamp_body, corr_lamp_glow = [], []
    sw_louver_bays = [(34.8, 43.45), (44.55, 57.45), (58.55, 71.45), (72.55, 85.45), (86.55, 91.4)]
    slat_pitch = 0.42
    for idx, fz in enumerate(upper_zs):
        rail_spacing = 0.42 if idx < 2 else 1.2
        balc_slabs.append(((63.0, 69.65, fz + 0.10), (58.0, 1.05, 0.22), (0, 0, 0)))
        balc_drip_ledges.append(((63.0, 69.08, fz + 0.17), (58.14, 0.12, 0.07), (0, 0, 0)))
        balc_rail_caps.append(((63.0, 69.18, fz + 1.24), (57.70, 0.08, 0.045), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SW_F{idx+2}", (34.2, 69.18), (91.8, 69.18), fz + 0.21, 1.02, rail_spacing, col, pil)

        balc_slabs.append(((100.2, 75.40, fz + 0.10), (16.0, 1.05, 0.22), (0, 0, 0)))
        balc_drip_ledges.append(((100.2, 74.83, fz + 0.17), (16.12, 0.12, 0.07), (0, 0, 0)))
        balc_rail_caps.append(((100.2, 74.92, fz + 1.24), (15.70, 0.08, 0.045), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SE1_F{idx+2}", (92.4, 74.92), (108.0, 74.92), fz + 0.21, 1.02, rail_spacing, col, pil)

        balc_slabs.append(((124.2, 75.90, fz + 0.10), (10.4, 1.05, 0.22), (0, 0, 0)))
        balc_drip_ledges.append(((124.2, 75.33, fz + 0.17), (10.52, 0.12, 0.07), (0, 0, 0)))
        balc_rail_caps.append(((124.2, 75.42, fz + 1.24), (10.30, 0.08, 0.045), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_SE2_F{idx+2}", (119.1, 75.42), (129.3, 75.42), fz + 0.21, 1.02, 1.2, col, pil)

        balc_slabs.append(((81.55, 99.45, fz + 0.10), (95.4, 1.05, 0.22), (0, 0, 0)))
        balc_drip_ledges.append(((81.55, 100.02, fz + 0.17), (95.54, 0.12, 0.07), (0, 0, 0)))
        balc_rail_caps.append(((81.55, 99.92, fz + 1.24), (95.20, 0.08, 0.045), (0, 0, 0)))
        add_balustrade_strip(f"BlockB_BalcRail_N_F{idx+2}", (34.0, 99.92), (129.1, 99.92), fz + 0.21, 1.02, 1.4, col, pil)

        louver_strips.append(((63.0, 69.14, fz + 0.02), (58.0, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((81.55, 99.96, fz + 0.02), (95.4, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((100.2, 74.88, fz + 0.02), (16.0, 0.10, 0.26), (0, 0, 0)))
        louver_strips.append(((124.2, 75.38, fz + 0.02), (10.4, 0.10, 0.26), (0, 0, 0)))

        # Corridor ceiling fluorescent tube housings along SW & SE1 & N corridors
        z_tube = fz + floor_h - 0.06
        for lx_f in range(38, 90, 7):
            corr_lamp_body.append(((float(lx_f), 69.72, z_tube + 0.03), (1.35, 0.14, 0.05), (0, 0, 0)))
            corr_lamp_glow.append(((float(lx_f), 69.72, z_tube - 0.01), (1.26, 0.08, 0.035), (0, 0, 0)))
        for lx_f in (96.0, 104.0):
            corr_lamp_body.append(((lx_f, 75.46, z_tube + 0.03), (1.35, 0.14, 0.05), (0, 0, 0)))
            corr_lamp_glow.append(((lx_f, 75.46, z_tube - 0.01), (1.26, 0.08, 0.035), (0, 0, 0)))
        for lx_f in range(40, 126, 12):
            corr_lamp_body.append(((float(lx_f), 99.40, z_tube + 0.03), (1.35, 0.14, 0.05), (0, 0, 0)))
            corr_lamp_glow.append(((float(lx_f), 99.40, z_tube - 0.01), (1.26, 0.08, 0.035), (0, 0, 0)))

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
                for tz_frac in (0.34, 0.67):
                    louver_transoms.append(((bmid, 69.52, z_bot + (z_top_l - z_bot) * tz_frac), (bspan, 0.22, 0.055), (0, 0, 0)))
                n_slats = max(3, int(round(bspan / slat_pitch)))
                for s in range(n_slats):
                    sx = bx0 + bspan * ((s + 0.5) / n_slats)
                    vert_brown_louvers.append(((sx, 69.55, z_mid_l), (0.075, 0.24, slat_h), (0, 0, 0)))
            se_x0, se_x1 = 92.8, 107.8
            se_span = se_x1 - se_x0
            se_mid = (se_x0 + se_x1) * 0.5
            vert_brown_louvers.append(((se_mid, 75.35, z_bot + 0.03), (se_span, 0.18, 0.06), (0, 0, 0)))
            vert_brown_louvers.append(((se_mid, 75.35, z_top_l - 0.03), (se_span, 0.18, 0.06), (0, 0, 0)))
            for tz_frac in (0.34, 0.67):
                louver_transoms.append(((se_mid, 75.32, z_bot + (z_top_l - z_bot) * tz_frac), (se_span, 0.22, 0.055), (0, 0, 0)))
            n_se = max(6, int(round(se_span / slat_pitch)))
            for s in range(n_se):
                sx = se_x0 + se_span * ((s + 0.5) / n_se)
                vert_brown_louvers.append(((sx, 75.35, z_mid_l), (0.075, 0.24, slat_h), (0, 0, 0)))
    for lx in (33.55, 129.65):
        for k in range(18):
            louver_strips.append(((lx, 84.5, z_l1 + 0.6 + k * 1.18), (0.28, 5.2, 0.14), (0, 0, 0)))
    pilasters = []
    downspouts, pipe_straps = [], []
    for px in (44.0, 58.0, 72.0, 86.0):
        pilasters.append(((px, 69.55, (z_l1 + z_roof) * 0.5), (0.95, 1.25, z_roof - z_l1 + 0.6), (0, 0, 0)))
        # Vertical PVC rainwater downspouts tucked neatly alongside each South pilaster
        dx_p = px + 0.54
        dy_p = 69.92
        downspouts.append(((dx_p, dy_p, (z_plinth + 0.35 + z_roof) * 0.5), (0.11, 0.11, z_roof - z_plinth - 0.35), (0, 0, 0)))
        downspouts.append(((dx_p, dy_p - 0.12, z_plinth + 0.32), (0.11, 0.24, 0.11), (0, 0, 0)))
        for fz in upper_zs:
            pipe_straps.append(((dx_p, dy_p, fz + 1.80), (0.15, 0.15, 0.05), (0, 0, 0)))
    for cx_d, cy_d in ((34.10, 99.15), (129.05, 99.15)):
        downspouts.append(((cx_d, cy_d, (z_plinth + 0.35 + z_roof) * 0.5), (0.11, 0.11, z_roof - z_plinth - 0.35), (0, 0, 0)))
        for fz in upper_zs:
            pipe_straps.append(((cx_d, cy_d, fz + 1.80), (0.15, 0.15, 0.05), (0, 0, 0)))
    add_batched_boxes("BlockB_South4WhitePilasters", pilasters, col, pil)
    add_batched_boxes("BlockB_BalconySlabs", balc_slabs, col, white)
    add_batched_boxes("BlockB_BalconyDripLedges", balc_drip_ledges, col, pil)
    add_batched_boxes("BlockB_BalconyHandrailCaps", balc_rail_caps, col, inox)
    add_batched_boxes("BlockB_HorizGreyLouvers", louver_strips, col, louver)
    add_batched_boxes("BlockB_UpperVertBrownLouvers", vert_brown_louvers, col, wood_louver)
    add_batched_boxes("BlockB_LouverHorizTransoms", louver_transoms, col, iron)
    add_batched_boxes("BlockB_CorridorLampHousings", corr_lamp_body, col, grey)
    add_batched_boxes("BlockB_CorridorFluorescentTubes", corr_lamp_glow, col, lamp_glow)
    add_batched_boxes("BlockB_RainwaterDownspouts", downspouts, col, grey)
    add_batched_boxes("BlockB_DownspoutStraps", pipe_straps, col, iron)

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

    parapet_boxes, parapet_coping = [], []
    n_p = len(ccw)
    for i in range(n_p):
        x0, y0 = ccw[i]
        x1, y1 = ccw[(i + 1) % n_p]
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 0.2:
            continue
        yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
        parapet_boxes.append((((x0 + x1) * 0.5, (y0 + y1) * 0.5, z_roof + 0.40), (ln, 0.32, 0.80), (0, 0, yaw)))
        parapet_coping.append((((x0 + x1) * 0.5, (y0 + y1) * 0.5, z_roof + 0.83), (ln + 0.06, 0.40, 0.07), (0, 0, yaw)))
    add_batched_boxes("BlockB_RoofParapet", parapet_boxes, col, white)
    add_batched_boxes("BlockB_RoofParapetCoping", parapet_coping, col, inox)
    add_box("BlockB_RoofPenthouse", (71.0, 85.8), (11.5, 8.2, z_top - z_roof), z_roof, col, white, roof_w)

    # Rooftop pitched corrugated metal shed + ridge cap, purlin edge trim, gable louver vents
    shed_mat = P("mat_canopy_ribbed_white", "mat_roof_white_slab")
    shed_poly = [[60.0, 77.5], [126.0, 77.5], [126.0, 96.5], [60.0, 96.5]]
    add_pitched_roof_from_polygon("BlockB_RoofPitchedMetalShed", shed_poly, z_roof + 0.15, z_top, col, shed_mat, hip_inset_ratio=0.05)
    shed_poly_se = [[108.5, 67.5], [118.8, 67.5], [118.8, 77.6], [108.5, 77.6]]
    add_pitched_roof_from_polygon("BlockB_RoofPitchedMetalShed_SE", shed_poly_se, z_roof + 0.15, z_top, col, shed_mat, hip_inset_ratio=0.05)

    shed_trim = [
        # Main shed ridge cap & 4 perimeter purlin fascia trims
        ((93.0, 87.0, z_top + 0.04), (60.0, 0.34, 0.09), (0, 0, 0)),
        ((93.0, 77.46, z_roof + 0.18), (66.2, 0.14, 0.18), (0, 0, 0)),
        ((93.0, 96.54, z_roof + 0.18), (66.2, 0.14, 0.18), (0, 0, 0)),
        ((59.96, 87.0, z_roof + 0.18), (0.14, 19.2, 0.18), (0, 0, 0)),
        ((126.04, 87.0, z_roof + 0.18), (0.14, 19.2, 0.18), (0, 0, 0)),
        # SE shed ridge cap & perimeter purlin fascia trims
        ((113.65, 72.55, z_top + 0.04), (9.4, 0.28, 0.08), (0, 0, 0)),
        ((113.65, 67.46, z_roof + 0.18), (10.4, 0.14, 0.18), (0, 0, 0)),
        ((108.46, 72.55, z_roof + 0.18), (0.14, 10.2, 0.18), (0, 0, 0)),
        ((118.84, 72.55, z_roof + 0.18), (0.14, 10.2, 0.18), (0, 0, 0)),
    ]
    gable_vents = [
        ((60.2, 87.0, z_roof + 0.44), (0.20, 3.6, 0.36), (0, 0, 0)),
        ((125.8, 87.0, z_roof + 0.44), (0.20, 3.6, 0.36), (0, 0, 0)),
        ((113.65, 67.70, z_roof + 0.44), (2.6, 0.20, 0.34), (0, 0, 0)),
    ]
    add_batched_boxes("BlockB_RoofShed_RidgeAndPurlinTrim", shed_trim, col, inox)
    add_batched_boxes("BlockB_RoofShed_GableLouvers", gable_vents, col, louver)

    # Rooftop HVAC chiller units & steel tank frames
    hvac_bodies, hvac_grilles = [], []
    for hx, hy in ((53.2, 83.2), (53.2, 88.6)):
        hvac_bodies.append(((hx, hy, z_roof + 0.65), (2.6, 1.5, 1.15), (0, 0, 0)))
        hvac_grilles.append(((hx - 0.65, hy, z_roof + 1.24), (0.95, 0.95, 0.06), (0, 0, 0)))
        hvac_grilles.append(((hx + 0.65, hy, z_roof + 1.24), (0.95, 0.95, 0.06), (0, 0, 0)))
        hvac_bodies.append(((hx + 1.9, hy, z_roof + 0.48), (1.4, 0.45, 0.38), (0, 0, 0)))
    add_batched_boxes("BlockB_RoofHVAC_Units", hvac_bodies, col, concrete)
    add_batched_boxes("BlockB_RoofHVAC_FanGrilles", hvac_grilles, col, iron)

    add_uv_quad("BlockB_Sign_LetterB_South", (58.0, 68.86, 22.8), 1.65, 1.65, 0.0, col, sign_b)
    add_uv_quad("BlockB_Sign_LetterB_West", (33.48, 84.5, 22.8), 1.65, 1.65, -90.0, col, sign_b)

    assets.place("rooftop_water_tank", "BlockB_RoofWaterTank_01", (43.0, 86.0, z_roof), 0.0, col)
    assets.place("rooftop_water_tank", "BlockB_RoofWaterTank_02", (46.8, 86.0, z_roof), 0.0, col)
    ac_brackets = []
    for fi, fz in enumerate(upper_zs[:5]):
        for ai, ax in enumerate((46.0, 62.0, 78.0, 94.0, 110.0)):
            assets.place("ac_outdoor_unit", f"BlockB_AC_N_F{fi+2}_{ai}", (ax, 99.18, fz + 2.35), 180.0, col)
            for dx_b in (-0.32, 0.32):
                ac_brackets.append(((ax + dx_b, 99.14, fz + 2.32), (0.05, 0.46, 0.05), (0, 0, 0)))
                ac_brackets.append(((ax + dx_b, 98.96, fz + 2.12), (0.05, 0.05, 0.42), (0, 0, 0)))
        for wy_ac in (78.5, 91.5):
            assets.place("ac_outdoor_unit", f"BlockB_AC_W_F{fi+2}_{wy_ac:.0f}", (33.42, wy_ac, fz + 2.35), -90.0, col)
            for dy_b in (-0.32, 0.32):
                ac_brackets.append(((33.48, wy_ac + dy_b, fz + 2.32), (0.46, 0.05, 0.05), (0, 0, 0)))
                ac_brackets.append(((33.66, wy_ac + dy_b, fz + 2.12), (0.05, 0.05, 0.42), (0, 0, 0)))
    add_batched_boxes("BlockB_AC_MountingBrackets", ac_brackets, col, iron)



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
    lamp_glow = P("mat_lamp_globe", "mat_pillar_white")
    red_flag = P("mat_sign_red_header")
    yellow = P("mat_line_yellow")
    wood_shelf = P("mat_wood_pergola_redbrown", "mat_bark_trunk")
    louver = P("mat_wall_louver_charcoal")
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
        add_cylinder(f"BlockC_ColonnadePillar_{idx}", (vx, vy), 0.36, 0.16, z_l1 - 0.35, 14, col, terra_c)
        add_cylinder(f"BlockC_ColonnadeBase_{idx}", (vx, vy), 0.45, 0.16, 0.58, 14, col, cream)
        add_cylinder(f"BlockC_ColonnadeCap_{idx}", (vx, vy), 0.37, z_l1 - 0.58, z_l1 - 0.35, 14, col, cream, 0.46)
    for px in (117.0, 129.0, 136.0, 143.0, 149.5):
        add_cylinder(f"BlockC_SouthColonnade_{px:.0f}", (px, 44.35), 0.36, 0.16, z_l1 - 0.35, 14, col, terra_c)
        add_cylinder(f"BlockC_SouthColonnadeBase_{px:.0f}", (px, 44.35), 0.45, 0.16, 0.58, 14, col, cream)
        add_cylinder(f"BlockC_SouthColonnadeCap_{px:.0f}", (px, 44.35), 0.37, z_l1 - 0.58, z_l1 - 0.35, 14, col, cream, 0.46)

    for k, (ix, iy) in enumerate(((124.0, 52.0), (135.0, 52.0), (146.0, 52.0), (146.0, 60.0))):
        add_cylinder(f"BlockC_CanteenInnerCol_{k}", (ix, iy), 0.38, 0.16, z_l1 - 0.35, 14, col, cream)
        add_cylinder(f"BlockC_CanteenInnerBase_{k}", (ix, iy), 0.47, 0.16, 0.56, 14, col, terra_c)
        add_cylinder(f"BlockC_CanteenInnerCap_{k}", (ix, iy), 0.39, z_l1 - 0.58, z_l1 - 0.35, 14, col, terra_c, 0.47)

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

    # Stainless serving counter top trim, tray rail, sneeze-guard posts, illuminated menu strip & condiment shelves
    counter_inox = [
        ((131.0, 61.5, 1.225), (17.12, 1.48, 0.04), (0, 0, 0)),
        ((131.0, 60.62, 1.06), (16.80, 0.06, 0.05), (0, 0, 0)),
        ((131.0, 60.62, 0.96), (16.80, 0.05, 0.04), (0, 0, 0)),
        ((131.0, 60.90, 1.87), (16.60, 0.08, 0.045), (0, 0, 0)),
    ]
    for sx_p in (122.8, 125.5, 128.2, 131.0, 133.8, 136.5, 139.2):
        counter_inox.append(((sx_p, 60.90, 1.54), (0.045, 0.06, 0.68), (0, 0, 0)))
        counter_inox.append(((sx_p, 60.72, 1.01), (0.04, 0.18, 0.04), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_StainlessCounterTrim", counter_inox, col, inox)

    menu_frame = [
        ((131.0, 63.88, 3.53), (14.20, 0.16, 0.07), (0, 0, 0)),
        ((131.0, 63.88, 2.72), (14.20, 0.16, 0.07), (0, 0, 0)),
        ((123.92, 63.88, 3.125), (0.08, 0.16, 0.86), (0, 0, 0)),
        ((138.08, 63.88, 3.125), (0.08, 0.16, 0.86), (0, 0, 0)),
    ]
    menu_glow = [
        ((126.4, 63.87, 3.125), (4.20, 0.04, 0.60), (0, 0, 0)),
        ((131.0, 63.87, 3.125), (4.20, 0.04, 0.60), (0, 0, 0)),
        ((135.6, 63.87, 3.125), (4.20, 0.04, 0.60), (0, 0, 0)),
    ]
    add_batched_boxes("BlockC_Canteen_MenuBoardFrame", menu_frame, col, iron)
    add_batched_boxes("BlockC_Canteen_IlluminatedMenuStrip", menu_glow, col, lamp_glow)

    shelves_wood, shelves_brackets = [], []
    for sz_s in (1.28, 1.72, 2.16):
        shelves_wood.append(((131.0, 63.78, sz_s), (13.6, 0.36, 0.045), (0, 0, 0)))
        for bx_s in (124.8, 128.0, 131.0, 134.0, 137.2):
            shelves_brackets.append(((bx_s, 63.86, sz_s - 0.10), (0.045, 0.26, 0.18), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_CondimentShelves", shelves_wood, col, wood_shelf)
    add_batched_boxes("BlockC_Canteen_ShelfBrackets", shelves_brackets, col, inox)

    # Canteen hall interior ceiling ribs, ceiling fans & warm pendant lights
    cant_beams, cant_fans, cant_shades, cant_bulbs = [], [], [], []
    for cy_cb in (48.2, 54.8, 60.4):
        cant_beams.append(((134.5, cy_cb, z_l1 - 0.44), (31.0, 0.30, 0.22), (0, 0, 0)))
    for fx in (125.0, 134.0, 143.0):
        for fy in (49.2, 56.2):
            cant_fans.append(((fx, fy, 3.55), (0.05, 0.05, 0.58), (0, 0, 0)))
            cant_fans.append(((fx, fy, 3.24), (0.28, 0.28, 0.10), (0, 0, 0)))
            for ang_f in (0.0, 90.0):
                cant_fans.append(((fx, fy, 3.25), (1.36, 0.14, 0.025), (0, 0, ang_f)))
    for px_l in (122.0, 128.8, 135.6, 142.4):
        for py_l in (47.2, 52.4, 57.6):
            cant_shades.append(((px_l, py_l, 3.50), (0.03, 0.03, 0.68), (0, 0, 0)))
            cant_shades.append(((px_l, py_l, 3.16), (0.34, 0.34, 0.14), (0, 0, 0)))
            cant_bulbs.append(((px_l, py_l, 3.06), (0.16, 0.16, 0.10), (0, 0, 0)))
    add_batched_boxes("BlockC_Canteen_CeilingBeams", cant_beams, col, cream)
    add_batched_boxes("BlockC_Canteen_CeilingFans", cant_fans, col, iron)
    add_batched_boxes("BlockC_Canteen_PendantShades", cant_shades, col, iron)
    add_batched_boxes("BlockC_Canteen_PendantBulbs", cant_bulbs, col, lamp_glow)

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

    v_mulls, v_mull_caps, h_spandrels_cream, h_spandrels_terra, h_mulls, h_mull_caps = [], [], [], [], [], []
    slab_chamfer_lips, tower_pilasters, crown_terra_trim = [], [], []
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
                    slab_chamfer_lips.append(((cx_e + outward_nx * 0.06, cy_e + outward_ny * 0.06, fz + 0.34), (ln + 0.16, 0.14, 0.06), (0, 0, yaw)))
                    west_bow_mulls.append(((cx_e, cy_e, fz + fh * 0.5), (ln + 0.06, 0.11, 0.08), (0, 0, yaw)))
                else:
                    h_spandrels_cream.append(((cx_e, cy_e, fz - 0.08), (ln + 0.16, 0.30, 0.48), (0, 0, yaw)))
            continue

        # Non-West edges: full 10F where X >= x_recess, or start at z_podium_top where overhanging the West podium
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

        n_seg = max(1, int(round(ln / 2.0)))
        for s in range(n_seg):
            t = s / n_seg
            mx = x0 + dx * t + outward_nx * 0.07
            my = y0 + dy * t + outward_ny * 0.07
            m_zm = z_upper_mid if mx < x_recess else z_tower_mid
            m_h = pier_h if mx < x_recess else tower_h
            v_mulls.append(((mx, my, m_zm), (0.14, 0.16, m_h), (0, 0, yaw)))
            v_mull_caps.append(((mx + outward_nx * 0.06, my + outward_ny * 0.06, m_zm), (0.065, 0.06, m_h), (0, 0, yaw)))

        cx_e = (x0 + x1) * 0.5 + outward_nx * 0.09
        cy_e = (y0 + y1) * 0.5 + outward_ny * 0.09
        tx_e = (x0 + x1) * 0.5 + outward_nx * 0.10
        ty_e = (y0 + y1) * 0.5 + outward_ny * 0.10
        start_fl = 1 if touches_recess else 0
        for fl in range(start_fl, n_upper + 1):
            fz = z_l1 + fl * fh
            if fl < n_upper:
                h_spandrels_cream.append(((cx_e, cy_e, fz + 0.08), (ln + 0.14, 0.26, 0.54), (0, 0, yaw)))
                slab_chamfer_lips.append(((cx_e + outward_nx * 0.06, cy_e + outward_ny * 0.06, fz + 0.34), (ln + 0.18, 0.14, 0.06), (0, 0, yaw)))
                h_spandrels_terra.append(((tx_e, ty_e, fz - 0.235), (ln + 0.16, 0.28, 0.09), (0, 0, yaw)))
                h_mulls.append(((cx_e, cy_e, fz + fh * 0.5), (ln + 0.06, 0.12, 0.09), (0, 0, yaw)))
                h_mull_caps.append(((cx_e + outward_nx * 0.04, cy_e + outward_ny * 0.04, fz + fh * 0.5), (ln + 0.08, 0.05, 0.05), (0, 0, yaw)))
                h_mull_caps.append(((cx_e + outward_nx * 0.03, cy_e + outward_ny * 0.03, fz + fh * 0.78), (ln + 0.06, 0.05, 0.045), (0, 0, yaw)))
            else:
                h_spandrels_cream.append(((cx_e, cy_e, fz - 0.08), (ln + 0.16, 0.30, 0.48), (0, 0, yaw)))
                slab_chamfer_lips.append(((cx_e + outward_nx * 0.07, cy_e + outward_ny * 0.07, fz + 0.16), (ln + 0.20, 0.16, 0.07), (0, 0, yaw)))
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
                slab_chamfer_lips.append(((scx + outward_nx * 0.06, scy + outward_ny * 0.06, z_l1 + 0.34), (sln + 0.12, 0.14, 0.06), (0, 0, yaw)))
                h_spandrels_terra.append(((scx + outward_nx * 0.01, scy + outward_ny * 0.01, z_l1 - 0.235), (sln + 0.12, 0.28, 0.09), (0, 0, yaw)))
                h_mulls.append(((scx, scy, z_l1 + fh * 0.5), (sln + 0.04, 0.12, 0.09), (0, 0, yaw)))

    add_batched_boxes("BlockC_Rotunda_VerticalMullions", v_mulls, col, iron)
    add_batched_boxes("BlockC_Rotunda_AluminumMullionCaps", v_mull_caps, col, inox)
    add_batched_boxes("BlockC_Rotunda_HorizTransoms", h_mulls, col, iron)
    add_batched_boxes("BlockC_Rotunda_AluminumTransomCaps", h_mull_caps, col, inox)
    add_batched_boxes("BlockC_WestBow_SilverMullions", west_bow_mulls, col, inox)
    add_batched_boxes("BlockC_Tower_CreamSpandrels", h_spandrels_cream, col, cream_warm)
    add_batched_boxes("BlockC_Tower_ChamferedSlabLips", slab_chamfer_lips, col, pil)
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
    crown_safety_rails = []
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
        if onx >= -0.5:
            upper_crown_band.append((((x0 + x1) * 0.5 + onx * 0.08, (y0 + y1) * 0.5 + ony * 0.08, z_crown_top - 0.18), (ln + 0.14, 0.22, 0.36), (0, 0, yaw)))
    # Perimeter rooftop safety railing around lower crown terrace (strictly <= 39.55 m)
    rail_poly = inset_polygon(ccw, 0.45)
    n_rp = len(rail_poly)
    for i in range(n_rp):
        rx0, ry0 = rail_poly[i]
        rx1, ry1 = rail_poly[(i + 1) % n_rp]
        rln = math.hypot(rx1 - rx0, ry1 - ry0)
        if rln < 0.25:
            continue
        ryaw = math.degrees(math.atan2(ry1 - ry0, rx1 - rx0))
        crown_safety_rails.append((((rx0 + rx1) * 0.5, (ry0 + ry1) * 0.5, z_crown_mid + 1.02), (rln + 0.04, 0.05, 0.05), (0, 0, ryaw)))
        crown_safety_rails.append((((rx0 + rx1) * 0.5, (ry0 + ry1) * 0.5, z_crown_mid + 0.56), (rln + 0.04, 0.04, 0.04), (0, 0, ryaw)))
        n_posts = max(1, int(round(rln / 3.2)))
        for p in range(n_posts):
            tp = p / n_posts
            crown_safety_rails.append(((rx0 + (rx1 - rx0) * tp, ry0 + (ry1 - ry0) * tp, z_crown_mid + 0.52), (0.05, 0.05, 1.04), (0, 0, 0)))
    add_batched_boxes("BlockC_RoofCrown_UpperTerraBand", upper_crown_band, col, terra_c)
    add_batched_boxes("BlockC_RoofCrown_SafetyRailing", crown_safety_rails, col, inox)

    # Rooftop mechanical penthouse + louvers + central lightning mast (strictly <= 40.18 m)
    add_box("BlockC_RoofMechPenthouse", (134.0, 56.0), (9.6, 6.4, 0.55), z_crown_top - 0.05, col, cream_warm, roof_w)
    add_box("BlockC_RoofMechPenthouse_Louvers", (134.0, 52.78), (6.4, 0.08, 0.36), z_crown_top + 0.06, col, louver)
    add_cylinder("BlockC_Roof_LightningMast", (134.0, 56.0), 0.045, z_crown_top, 40.18, 10, col, inox, 0.015)
    add_box("BlockC_Roof_LightningBase", (134.0, 56.0), (0.42, 0.42, 0.12), z_crown_top, col, grey)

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
        (154.5, 35.8),
    ]
    for idx, (ux, uy) in enumerate(umbrella_spots):
        assets.place("market_umbrella_red", f"CanteenPatio_RedUmbrella_{idx:02d}", (ux, uy, 0.0), idx * 17.0, col)
        assets.place("canteen_table_set", f"CanteenPatio_TableSet_{idx:02d}", (ux, uy, 0.0), 0.0, col)

    # Overhead festive pennant string lines with sagged cables across Canteen patio
    patio_poles = [(134.0, 30.8), (143.5, 30.8), (153.0, 30.8)]
    pole_boxes = []
    for px_p, py_p in patio_poles:
        pole_boxes.append(((px_p, py_p, 1.90), (0.09, 0.09, 3.80), (0, 0, 0)))
        pole_boxes.append(((px_p, py_p, 0.14), (0.28, 0.28, 0.28), (0, 0, 0)))
    add_batched_boxes("CanteenPatio_FestiveStringPoles", pole_boxes, col, iron)

    string_spans = [
        ((134.0, 44.1, 3.72), (134.0, 30.8, 3.72)),
        ((143.5, 44.1, 3.72), (143.5, 30.8, 3.72)),
        ((153.0, 44.1, 3.72), (153.0, 30.8, 3.72)),
        ((134.0, 30.8, 3.72), (143.5, 30.8, 3.72)),
        ((143.5, 30.8, 3.72), (153.0, 30.8, 3.72)),
        ((134.0, 44.1, 3.72), (143.5, 30.8, 3.72)),
        ((143.5, 44.1, 3.72), (153.0, 30.8, 3.72)),
    ]
    cables, penn_red, penn_yel, penn_blu = [], [], [], []
    p_idx = 0
    for (ax0, ay0, az0), (ax1, ay1, az1) in string_spans:
        sdx, sdy = ax1 - ax0, ay1 - ay0
        slen = math.hypot(sdx, sdy)
        syaw = math.degrees(math.atan2(sdy, sdx))
        n_segs = max(8, int(round(slen / 1.1)))
        sag_max = 0.42
        for k in range(n_segs):
            t0 = k / n_segs
            t1 = (k + 1) / n_segs
            z0_s = az0 - sag_max * 4.0 * t0 * (1.0 - t0)
            z1_s = az0 - sag_max * 4.0 * t1 * (1.0 - t1)
            seg_len = math.hypot(slen / n_segs, z1_s - z0_s)
            pitch_y = -math.degrees(math.atan2(z1_s - z0_s, slen / n_segs))
            tm = (t0 + t1) * 0.5
            zm = (z0_s + z1_s) * 0.5
            cables.append(((ax0 + sdx * tm, ay0 + sdy * tm, zm), (seg_len + 0.02, 0.022, 0.022), (0.0, pitch_y, syaw)))
            if 0 < k < n_segs - 1:
                fx, fy, fz = ax0 + sdx * tm, ay0 + sdy * tm, zm - 0.19
                bucket = (penn_red, penn_yel, penn_blu, penn_red)[p_idx % 4]
                bucket.append(((fx, fy, fz), (0.28, 0.025, 0.34), (0.0, 0.0, syaw)))
                p_idx += 1
    add_batched_boxes("CanteenPatio_PennantCables", cables, col, iron)
    add_batched_boxes("CanteenPatio_PennantsRed", penn_red, col, red_flag)
    add_batched_boxes("CanteenPatio_PennantsYellow", penn_yel, col, yellow)
    add_batched_boxes("CanteenPatio_PennantsBlue", penn_blu, col, blue)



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
    inox = P("mat_chrome_inox", "mat_pillar_white")
    lamp_glow = P("mat_lamp_globe", "mat_pillar_white")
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
            add_cylinder(f"LinkAC_SupportBase_{ix}_{iy}", (px, py), 0.40, 0.0, 0.36, 12, col, grey)
    add_box("LinkAC_DeckSlab", (cx, cy), (w, d, 0.35), 4.0, col, grey)
    add_box("LinkAC_RoofSlab", (cx, cy), (w + 0.4, d, 0.35), 7.45, col, grey, roof_g)

    ac_truss, ac_fascia, ac_lights = [], [], []
    ac_fascia.append(((x0 - 0.22, cy, 7.64), (0.08, d + 0.12, 0.38), (0, 0, 0)))
    ac_fascia.append(((x1 + 0.22, cy, 7.64), (0.08, d + 0.12, 0.38), (0, 0, 0)))
    ac_fascia.append(((cx, cy, 3.94), (w + 0.12, d, 0.12), (0, 0, 0)))
    for k in range(3):
        ly_ac = y0 + 2.0 + k * (d - 4.0) / 2.0
        ac_lights.append(((cx, ly_ac, 3.86), (1.8, 0.14, 0.04), (0, 0, 0)))
    for tag, sx in (("W", x0 + 0.14), ("E", x1 - 0.14)):
        out_s = -1.0 if tag == "W" else 1.0
        add_box(f"LinkAC_LowWall_{tag}", (sx, cy), (0.24, d, 0.85), 4.35, col, grey)
        add_box(f"LinkAC_GlassBand_{tag}", (sx, cy), (0.08, d - 0.8, 1.95), 5.20, col, glass_c)
        add_box(f"LinkAC_TopBeam_{tag}", (sx, cy), (0.24, d, 0.30), 7.15, col, grey)
        add_balustrade_strip(f"LinkAC_Guardrail_{tag}", (sx + out_s * 0.18, y0 + 0.4), (sx + out_s * 0.18, y1 - 0.4), 4.35, 1.05, 1.4, col, iron)
        mulls = []
        n_bays_ac = 5
        bay_d = (d - 1.2) / n_bays_ac
        diag_len = math.hypot(bay_d, 1.90)
        diag_ang = math.degrees(math.atan2(1.90, bay_d))
        for k in range(n_bays_ac + 1):
            my = y0 + 0.6 + k * bay_d
            mulls.append(((sx, my, 6.18), (0.14, 0.09, 1.98), (0, 0, 0)))
            if k < n_bays_ac:
                ym = my + bay_d * 0.5
                sgn_d = 1.0 if k % 2 == 0 else -1.0
                ac_truss.append(((sx + out_s * 0.08, ym, 6.18), (0.07, diag_len, 0.07), (sgn_d * diag_ang, 0.0, 0.0)))
        mulls.append(((sx, cy, 6.18), (0.12, d - 0.8, 0.07), (0, 0, 0)))
        add_batched_boxes(f"LinkAC_Mullions_{tag}", mulls, col, iron)
    add_batched_boxes("LinkAC_SteelTrussDiagonals", ac_truss, col, iron)
    add_batched_boxes("LinkAC_RoofFasciaTrim", ac_fascia, col, inox)
    add_batched_boxes("LinkAC_WalkwayLights", ac_lights, col, lamp_glow)

    sb_cx, sb_cy = 119.0, 71.7
    sb_w, sb_d = 10.4, 9.5
    add_box("SkybridgeBC_FloorL3", (sb_cx, sb_cy), (sb_w, sb_d, 0.38), 11.6, col, white)
    add_box("SkybridgeBC_FloorL4", (sb_cx, sb_cy), (sb_w, sb_d, 0.34), 15.0, col, white)
    add_box("SkybridgeBC_RoofSlab", (sb_cx, sb_cy), (sb_w + 0.3, sb_d, 0.40), 18.2, col, white, roof_w)

    sb_truss, sb_fascia, sb_transoms = [], [], []
    # Under-deck steel box girders & roof fascia coping
    for gx in (sb_cx - sb_w * 0.36, sb_cx + sb_w * 0.36):
        sb_truss.append(((gx, sb_cy, 11.38), (0.32, sb_d + 0.4, 0.44), (0, 0, 0)))
    sb_fascia.append(((sb_cx - sb_w * 0.5 - 0.16, sb_cy, 18.42), (0.09, sb_d + 0.10, 0.44), (0, 0, 0)))
    sb_fascia.append(((sb_cx + sb_w * 0.5 + 0.16, sb_cy, 18.42), (0.09, sb_d + 0.10, 0.44), (0, 0, 0)))
    for tag, sx in (("W", sb_cx - sb_w * 0.5 + 0.14), ("E", sb_cx + sb_w * 0.5 - 0.14)):
        out_s = -1.0 if tag == "W" else 1.0
        add_box(f"SkybridgeBC_SpandrelL3_{tag}", (sx, sb_cy), (0.26, sb_d, 0.90), 11.98, col, white)
        add_box(f"SkybridgeBC_GlassL3_{tag}", (sx, sb_cy), (0.08, sb_d - 0.6, 2.12), 12.88, col, glass_c)
        add_box(f"SkybridgeBC_SpandrelL4_{tag}", (sx, sb_cy), (0.26, sb_d, 0.90), 15.34, col, white)
        add_box(f"SkybridgeBC_GlassL4_{tag}", (sx, sb_cy), (0.08, sb_d - 0.6, 1.96), 16.24, col, glass_c)
        sb_transoms.append(((sx + out_s * 0.05, sb_cy, 13.94), (0.08, sb_d - 0.5, 0.07), (0, 0, 0)))
        sb_transoms.append(((sx + out_s * 0.05, sb_cy, 17.22), (0.08, sb_d - 0.5, 0.07), (0, 0, 0)))
        mulls = []
        n_bays_sb = 4
        bay_sb = (sb_d * 0.88) / n_bays_sb
        for k in range(n_bays_sb + 1):
            my = sb_cy - sb_d * 0.44 + k * bay_sb
            mulls.append(((sx, my, 15.1), (0.14, 0.10, 6.4), (0, 0, 0)))
            if k < n_bays_sb:
                ym = my + bay_sb * 0.5
                sgn_d = 1.0 if k % 2 == 0 else -1.0
                for z_mid_t, h_t in ((13.94, 2.02), (17.22, 1.88)):
                    dlen = math.hypot(bay_sb, h_t)
                    dang = math.degrees(math.atan2(h_t, bay_sb))
                    sb_truss.append(((sx + out_s * 0.09, ym, z_mid_t), (0.07, dlen, 0.07), (sgn_d * dang, 0.0, 0.0)))
        add_batched_boxes(f"SkybridgeBC_Mullions_{tag}", mulls, col, iron)
    add_batched_boxes("SkybridgeBC_SteelTrussDiagonals", sb_truss, col, iron)
    add_batched_boxes("SkybridgeBC_RoofFascia", sb_fascia, col, inox)
    add_batched_boxes("SkybridgeBC_AluminumTransoms", sb_transoms, col, inox)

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

    _add_organic_pergola_vines(
        "CardBooth_VinePergola",
        [(6.4, 16.0)],
        46.0,
        50.0,
        3.68,
        pergola_posts,
        col,
        P("mat_bark_trunk", "mat_wall_louver_charcoal"),
        leaf,
        P("mat_vine_foliage", "mat_foliage_canopy"),
        P("mat_bougainvillea", "mat_sign_red_header"),
        seed=42,
    )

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


def build_central_parking_courtyard(P, col, assets: AssetLibrary) -> None:
    """Central Parking Courtyard (West-half motorbike bays, wheel stops, walkway dividers & wayfinding signposts)."""
    white_line = P("mat_court_line_white", "mat_pillar_white")
    yellow_line = P("mat_line_yellow")
    concrete = P("mat_wall_cool_concrete", "mat_wall_light_grey")
    iron = P("mat_metal_iron_black")
    inox = P("mat_chrome_inox", "mat_pillar_white")
    blue = P("mat_metal_shed_blue")
    pil = P("mat_pillar_white")

    # Crisp painted bay dividers & pedestrian boundary crosswalk (z=0.039..0.045, zero Z-fighting with Zone 0 LOT_TOP=0.025)
    z_paint = 0.042
    white_dividers, yellow_accents = [], []
    # Pedestrian walkway zebra stripes at X=55.5 separating West-half parking from clean East plaza
    for k in range(18):
        zy = 44.6 + k * 1.20
        white_dividers.append(((55.65, zy, z_paint), (1.35, 0.42, 0.008), (0, 0, 0)))
    # Crisp painted yellow safety aisle borders along the two central drive lanes (Y=51.4 & Y=57.2)
    for ay_l in (51.35, 57.15):
        yellow_accents.append(((39.0, ay_l, z_paint), (30.4, 0.12, 0.008), (0, 0, 0)))
    # Angled motorbike bay tick marks in the central West gap (X=35.6..38.4)
    for by_t in (45.2, 47.0, 48.8, 50.2, 58.6, 60.4, 62.2, 64.0):
        white_dividers.append(((37.0, by_t, z_paint), (2.4, 0.07, 0.008), (0.0, 0.0, 22.0)))
    add_batched_boxes("CentralPlaza_PaintedBayDividers", white_dividers, col, white_line)
    add_batched_boxes("CentralPlaza_PaintedAisleLines", yellow_accents, col, yellow_line)

    # Concrete wheel-stop curbs with yellow safety caps along West-half parking rows
    curb_concrete, curb_yellow = [], []
    for cy_c in (44.32, 52.52, 65.48):
        for cx_c in (25.8, 29.8, 33.8, 41.2, 45.2, 49.2, 53.0):
            curb_concrete.append(((cx_c, cy_c, 0.09), (1.65, 0.18, 0.13), (0, 0, 0)))
            curb_yellow.append(((cx_c - 0.45, cy_c, 0.158), (0.36, 0.185, 0.014), (0, 0, 0)))
            curb_yellow.append(((cx_c + 0.45, cy_c, 0.158), (0.36, 0.185, 0.014), (0, 0, 0)))
    add_batched_boxes("CentralPlaza_WheelStopCurbs", curb_concrete, col, concrete)
    add_batched_boxes("CentralPlaza_WheelStopCaps", curb_yellow, col, yellow_line)

    # Angled motorbike rows in non-overlapping West-half parking gaps (strictly X <= 54.0 m)
    moto_mix = [
        "motorbike_scooter_white",
        "motorbike_scooter_red",
        "motorbike_scooter_black",
        "motorbike_scooter_blue",
        "motorbike_scooter_cream",
        "motorbike_sport_grey",
        "motorbike_underbone_silver",
    ]
    assets.place_row(
        moto_mix,
        "CentralPlaza_AngledMotoRow_S",
        (36.9, 45.5),
        (36.9, 50.1),
        4,
        0.025,
        24.0,
        col,
        yaw_jitter_deg=6.0,
        pos_jitter_m=0.05,
        seed=2101,
    )
    assets.place_row(
        moto_mix,
        "CentralPlaza_AngledMotoRow_N",
        (36.8, 58.6),
        (36.8, 63.8),
        4,
        0.025,
        -156.0,
        col,
        yaw_jitter_deg=6.0,
        pos_jitter_m=0.05,
        seed=2102,
    )
    assets.place_row(
        moto_mix,
        "CentralPlaza_AngledMotoRow_W",
        (22.4, 51.8),
        (22.4, 56.2),
        4,
        0.025,
        62.0,
        col,
        yaw_jitter_deg=7.0,
        pos_jitter_m=0.05,
        seed=2103,
    )

    # Campus wayfinding signposts at strategic Central Plaza junctions
    post_bases, post_poles, post_blades_blue, post_blades_white = [], [], [], []
    wayfinding_spots = [
        (57.2, 65.2, 0.0),
        (57.2, 43.8, 0.0),
        (98.5, 43.8, -15.0),
    ]
    for sx_w, sy_w, syaw_w in wayfinding_spots:
        post_bases.append(((sx_w, sy_w, 0.12), (0.56, 0.32, 0.24), (0.0, 0.0, syaw_w)))
        rad = math.radians(syaw_w)
        dx_p, dy_p = math.cos(rad) * 0.22, math.sin(rad) * 0.22
        post_poles.append(((sx_w - dx_p, sy_w - dy_p, 1.45), (0.065, 0.065, 2.68), (0.0, 0.0, syaw_w)))
        post_poles.append(((sx_w + dx_p, sy_w + dy_p, 1.45), (0.065, 0.065, 2.68), (0.0, 0.0, syaw_w)))
        post_blades_blue.append(((sx_w, sy_w, 2.58), (0.96, 0.06, 0.30), (0.0, 0.0, syaw_w)))
        for bi, bz in enumerate((2.16, 1.84, 1.52)):
            target = post_blades_white if bi % 2 == 0 else post_blades_blue
            target.append(((sx_w, sy_w, bz), (0.86, 0.045, 0.22), (0.0, 0.0, syaw_w)))
    add_batched_boxes("CentralPlaza_WayfindingBases", post_bases, col, concrete)
    add_batched_boxes("CentralPlaza_WayfindingPosts", post_poles, col, iron)
    add_batched_boxes("CentralPlaza_WayfindingBladesBlue", post_blades_blue, col, blue)
    add_batched_boxes("CentralPlaza_WayfindingBladesWhite", post_blades_white, col, pil)
    add_batched_boxes("CentralPlaza_WayfindingCaps", [((sx, sy, 2.79), (0.62, 0.10, 0.05), (0.0, 0.0, syaw)) for sx, sy, syaw in wayfinding_spots], col, inox)


def build(spec, buildings, cols, mats, assets=None) -> None:
    if assets is None:
        assets = AssetLibrary(mats)
    col = cols[COL]
    P = Palette(mats)
    build_block_b(buildings, P, col, assets)
    build_block_c(buildings, P, col, assets)
    build_links_and_card_booth(spec, buildings, P, col)
    build_central_parking_courtyard(P, col, assets)

