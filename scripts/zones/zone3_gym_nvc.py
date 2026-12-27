#!/usr/bin/env python3
"""Zone 3: Gym TDTT, blue-canopy corridor, water tower, Gate 221 Nguyen Van Cu."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from lib_arch import (
    add_batched_boxes,
    add_box,
    add_cylinder,
    add_extruded_polygon,
    add_pitched_roof_from_polygon,
    add_uv_quad,
    link_mesh_obj,
)
from lib_assets import AssetLibrary

COL = "03_Zone3_Gym_Gate221"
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
        self.yaw = math.degrees(math.atan2(dy, dx))

    def pt(self, along_m, inward_m):
        return (self.o[0] + self.u[0] * along_m + self.n[0] * inward_m, self.o[1] + self.u[1] * along_m + self.n[1] * inward_m)

    def box(self, along_m, inward_m, zc, sa, sb, sz, rx=0.0, ry=0.0, dyaw=0.0):
        x, y = self.pt(along_m, inward_m)
        return ((x, y, zc), (sa, sb, sz), (rx, ry, self.yaw + dyaw))


def _sphere(name, xy_z, r, col, mat):
    bm = bmesh.new()
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    bmesh.ops.translate(bm, vec=xy_z, verts=ret["verts"])
    link_mesh_obj(name, bm, col, [mat])


def _build_gym(spec, buildings, col, mats, assets: AssetLibrary):
    b = buildings["bldg_gym_tdtt"]
    poly = b["polygonXY_m"][:-1]
    sw, se, ne, nw = poly[3], poly[2], poly[1], poly[0]

    cream = mats["mat_wall_warm_cream"]
    conc = mats["mat_wall_cool_concrete"]
    roof_m = mats["mat_roof_steel_green"]
    iron = mats["mat_metal_iron_black"]
    glass = mats["mat_glass_dark_curtain"]
    court_line = _mat(mats, "mat_court_line_white", (0.96, 0.96, 0.96, 1.0), 0.7)
    red_hdr = mats["mat_sign_red_header"]
    court = _mat(mats, "mat_court_hardwood", (0.58, 0.34, 0.16, 1.0), 0.38)
    bl_blue = _mat(mats, "mat_bleacher_blue", (0.15, 0.39, 0.92, 1.0), 0.6)
    bl_red = _mat(mats, "mat_bleacher_red", (0.86, 0.15, 0.15, 1.0), 0.6)
    bl_yel = _mat(mats, "mat_bleacher_yellow", (0.96, 0.78, 0.15, 1.0), 0.6)
    gold = _mat(mats, "mat_gold_frieze", (0.82, 0.64, 0.25, 1.0), 0.45, 0.5)
    dark_floor = _mat(mats, "mat_hall_interior_dark", (0.2, 0.19, 0.2, 1.0), 0.9)
    sign_ilh = mats.get("mat_sign_i_love_hcmue") or mats["mat_pillar_white"]

    add_extruded_polygon("Gym_Plinth", poly, 0.0, 0.35, col, conc)

    f = Frame(sw, se)
    W = f.L
    D = math.hypot(nw[0] - sw[0], nw[1] - sw[1])
    H = 7.8
    T = 0.5
    op0, op1, op_h = W * 0.5 - 3.2, W * 0.5 + 3.2, 4.7

    walls = [
        f.box((op0) / 2, T / 2, H / 2, op0, T, H),
        f.box((op1 + W) / 2, T / 2, H / 2, W - op1, T, H),
        f.box((op0 + op1) / 2, T / 2, (op_h + H) / 2, op1 - op0, T, H - op_h),
        f.box(W / 2, D - T / 2, H / 2, W, T, H),
        f.box(T / 2, D / 2, H / 2, T, D, H),
        f.box(W - T / 2, D / 2, H / 2, T, D, H),
    ]
    add_batched_boxes("Gym_CreamWalls", walls, col, cream)

    base_band = [f.box(W / 2, -0.04, 0.45, W + 0.2, 0.12, 0.9), f.box(W / 2, D + 0.04, 0.45, W + 0.2, 0.12, 0.9)]
    base_band += [f.box(-0.04, D / 2, 0.45, 0.12, D, 0.9), f.box(W + 0.04, D / 2, 0.45, 0.12, D, 0.9)]
    add_batched_boxes("Gym_BasePlinthBand", base_band, col, conc)

    pil = []
    for a in (0.3, 4.4, 8.5, op0 - 0.3, op1 + 0.3, W - 8.5, W - 4.4, W - 0.3):
        pil.append(f.box(a, -0.14, H / 2, 0.52, 0.3, H))
    for a in (0.3, 4.5, 8.7, 12.9, 17.1, 21.3, 25.5, 29.7, W - 0.3):
        pil.append(f.box(a, D + 0.14, H / 2, 0.5, 0.3, H))
    for bb in (0.3, 5.3, 10.3, 15.3, D - 0.3):
        pil.append(f.box(-0.14, bb, H / 2, 0.3, 0.5, H))
        pil.append(f.box(W + 0.14, bb, H / 2, 0.3, 0.5, H))
    pil.append(f.box(W / 2, -0.2, H - 0.18, W + 0.8, 0.42, 0.34))
    pil.append(f.box(W / 2, D + 0.2, H - 0.18, W + 0.8, 0.42, 0.34))
    add_batched_boxes("Gym_ConcretePilastersAndCornice", pil, col, conc)

    clere_g, clere_f = [], []
    z0, zh = 5.35, 1.45
    for a in (2.35, 6.45, 10.55):
        clere_g.append(f.box(a, -0.03, z0 + zh / 2, 2.3, 0.08, zh))
        clere_f.append(f.box(a, -0.06, z0 - 0.06, 2.5, 0.14, 0.12))
        clere_f.append(f.box(a, -0.06, z0 + zh + 0.06, 2.5, 0.14, 0.12))
    for a in (W - 2.35, W - 6.45, W - 10.55):
        clere_g.append(f.box(a, -0.03, z0 + zh / 2, 2.3, 0.08, zh))
        clere_f.append(f.box(a, -0.06, z0 - 0.06, 2.5, 0.14, 0.12))
        clere_f.append(f.box(a, -0.06, z0 + zh + 0.06, 2.5, 0.14, 0.12))
    for a in (2.4, 6.6, 10.8, 15.0, 19.2, 23.4, 27.6):
        clere_g.append(f.box(a, D + 0.03, z0 + zh / 2, 2.4, 0.08, zh))
        clere_f.append(f.box(a, D + 0.06, z0 - 0.06, 2.6, 0.14, 0.12))
        clere_f.append(f.box(a, D + 0.06, z0 + zh + 0.06, 2.6, 0.14, 0.12))
    for bb in (2.8, 7.8, 12.8, 17.8):
        for aa, s in ((-0.03, -1), (W + 0.03, 1)):
            clere_g.append(f.box(aa, bb, z0 + zh / 2, 0.08, 2.4, zh))
            clere_f.append(f.box(aa + s * 0.03, bb, z0 - 0.06, 0.14, 2.6, 0.12))
            clere_f.append(f.box(aa + s * 0.03, bb, z0 + zh + 0.06, 0.14, 2.6, 0.12))
    add_batched_boxes("Gym_ClerestoryGlass", clere_g, col, glass)
    add_batched_boxes("Gym_ClerestoryFrames", clere_f, col, conc)

    add_pitched_roof_from_polygon("Gym_GreenSteelRoof", poly, H, 10.5, col, roof_m, hip_inset_ratio=0.0, overhang_m=0.6)
    run = D / 2 + 0.7
    ang = math.degrees(math.atan2(10.5 - H, run))
    ribs = []
    a = 0.4
    while a < W + 0.5:
        ribs.append(f.box(a - 0.1, D * 0.25 - 0.15, H + (10.5 - H) * 0.5 + 0.06, 0.1, run, 0.07, rx=ang))
        ribs.append(f.box(a - 0.1, D * 0.75 + 0.15, H + (10.5 - H) * 0.5 + 0.06, 0.1, run, 0.07, rx=-ang))
        a += 1.1
    add_batched_boxes("Gym_RoofCorrugationRibs", ribs, col, _mat(mats, "mat_roof_steel_green_dark", (0.03, 0.28, 0.2, 1.0), 0.5, 0.3))
    cap = [f.box(W / 2 - 0.1, D / 2, 10.5 + 0.08, W + 1.0, 0.55, 0.2)]
    cap.append(f.box(W / 2 - 0.1, D / 2, 10.5 + 0.2, W + 1.2, 0.3, 0.12))
    add_batched_boxes("Gym_RoofRidgeCap", cap, col, conc)

    porch = [f.box(W / 2, -0.9, 0.09, 7.4, 1.8, 0.18), f.box(W / 2, -0.45, 0.175, 7.0, 0.9, 0.35)]
    add_batched_boxes("Gym_EntrancePorchSteps", porch, col, conc)
    frame_boxes = [
        f.box(op0 - 0.1, 0.0, op_h / 2, 0.3, 0.6, op_h),
        f.box(op1 + 0.1, 0.0, op_h / 2, 0.3, 0.6, op_h),
        f.box(W / 2, -0.05, op_h + 0.12, 6.9, 0.6, 0.26),
    ]
    add_batched_boxes("Gym_EntranceSurround", frame_boxes, col, gold)
    plaque = [f.box(W / 2, -0.3, op_h + 1.4, 5.6, 0.12, 0.9)]
    add_batched_boxes("Gym_EntrancePlaque", plaque, col, red_hdr)
    letters = []
    for i in range(12):
        letters.append(f.box(W / 2 - 2.2 + i * 0.4, -0.38, op_h + 1.4, 0.24, 0.05, 0.42))
    add_batched_boxes("Gym_EntrancePlaqueLetters", letters, col, mats["mat_pillar_white"])

    leaf_bars = []
    for side in (-1, 1):
        hinge_a = op0 + 0.15 if side < 0 else op1 - 0.15
        swing_inward_rad = math.radians(65.0)
        da = (1.0 if side < 0 else -1.0) * math.cos(swing_inward_rad)
        db = math.sin(swing_inward_rad)
        leaf_len = 3.0
        yaw_leaf = math.degrees(math.atan2(db, da))
        n_bars = 15
        for i in range(n_bars):
            t = (i + 0.5) / n_bars * leaf_len
            leaf_bars.append(f.box(hinge_a + da * t, 0.3 + db * t, 2.0, 0.045, 0.045, 3.7, dyaw=0.0))
        for z in (0.25, 1.1, 2.0, 3.5):
            leaf_bars.append(f.box(hinge_a + da * leaf_len / 2, 0.3 + db * leaf_len / 2, z, leaf_len, 0.06, 0.07, dyaw=yaw_leaf - f.yaw))
        for i in range(3):
            t = (i + 0.5) / 3 * leaf_len
            leaf_bars.append(f.box(hinge_a + da * t, 0.3 + db * t, 2.6, 0.5, 0.05, 0.5, ry=45.0, dyaw=yaw_leaf - f.yaw))
    add_batched_boxes("Gym_WroughtIronDoubleDoors", leaf_bars, col, iron)

    add_box("Gym_InteriorFloorSlab", (f.pt(W / 2, D / 2)[0], f.pt(W / 2, D / 2)[1]), (W - 1.2, D - 1.2, 0.12), 0.35, col, court, rot_xyz_deg=(0.0, 0.0, f.yaw))
    lines = []
    for ca in (W / 2 - 9.4, W / 2, W / 2 + 9.4):
        lines.append(f.box(ca, D / 2, 0.5, 0.06, 12.8, 0.02))
    lines.append(f.box(W / 2, 3.2, 0.5, 28.0, 0.06, 0.02))
    lines.append(f.box(W / 2, D - 4.4, 0.5, 28.0, 0.06, 0.02))
    for ca in (W / 2 - 14.0, W / 2 + 14.0):
        lines.append(f.box(ca, D / 2 - 0.6, 0.5, 0.06, 12.8, 0.02))
    lines.append(f.box(W / 2, D / 2 - 0.6, 0.5, 28.0, 0.06, 0.02))
    add_batched_boxes("Gym_CourtLines", lines, col, court_line)
    posts = []
    for ca in (W / 2 - 4.7, W / 2 + 4.7):
        posts.append(f.box(ca, 3.2, 0.5 + 0.75, 0.08, 0.08, 1.55))
        posts.append(f.box(ca, D - 4.4, 0.5 + 0.75, 0.08, 0.08, 1.55))
    add_batched_boxes("Gym_NetPosts", posts, col, iron)
    steps = []
    for i, m in enumerate((bl_blue, bl_red, bl_yel)):
        bb = D - T - 0.7 - (2 - i) * 1.4
        h = 0.45 * (i + 1)
        add_batched_boxes(
            f"Gym_BleacherTier{i + 1}",
            [f.box(W / 2, bb, 0.35 + h / 2, W - 9.0, 1.4, h)],
            col,
            m,
        )
    steps.append(f.box(W / 2, D - T - 0.15, 3.2, W - 4.0, 0.1, 2.4))
    add_batched_boxes("Gym_BackWallInteriorPanel", steps, col, dark_floor)
    add_batched_boxes("Gym_HoChiMinhPortrait", [f.box(W / 2, D - T - 0.25, 5.2, 1.6, 0.06, 1.9)], col, gold)

    trusses = []
    half_d = (D - 1.2) * 0.5
    chord_len = math.hypot(half_d, 10.25 - H)
    chord_ang = math.degrees(math.atan2(10.25 - H, half_d))
    for ta in (4.5, 9.5, 14.5, 19.5, 24.5, 28.5):
        if ta > W - 1.5:
            continue
        trusses.append(f.box(ta, D / 2, H - 0.15, 0.14, D - 1.2, 0.16))
        trusses.append(f.box(ta, D * 0.25 + 0.15, (H + 10.25) * 0.5, 0.14, chord_len, 0.16, rx=chord_ang))
        trusses.append(f.box(ta, D * 0.75 - 0.15, (H + 10.25) * 0.5, 0.14, chord_len, 0.16, rx=-chord_ang))
        trusses.append(f.box(ta, D / 2, (H + 10.25) * 0.5, 0.12, 0.12, 10.25 - H))
    add_batched_boxes("Gym_ExposedSteelGableTrusses", trusses, col, iron)

    for tag, a_pos in (("W", W * 0.26), ("E", W * 0.74)):
        sx, sy = f.pt(a_pos, D - T - 0.26)
        add_uv_quad(f"Gym_Sign_ILoveHCMUE_In_{tag}", (sx, sy, 3.25), 3.6, 1.26, f.yaw + 180.0, col, sign_ilh)
    ex_x, ex_y = f.pt(W * 0.5, -0.38)
    add_uv_quad("Gym_Sign_ILoveHCMUE_South", (ex_x, ex_y, op_h + 1.4), 3.8, 1.32, f.yaw, col, sign_ilh)

    for ai, a_pos in enumerate((6.0, 12.0, 18.0, 24.0)):
        ac_x, ac_y = f.pt(a_pos, D + 0.32)
        assets.place("ac_outdoor_unit", f"Gym_AC_North_{ai:02d}", (ac_x, ac_y, 2.8), f.yaw + 180.0, col)
    wt_x, wt_y = f.pt(2.4, D + 1.45)
    assets.place("rooftop_water_tank", "Gym_ServiceWaterTank_01", (wt_x, wt_y, 0.0), f.yaw, col)
    tb_x, tb_y = f.pt(op1 + 2.4, -1.35)
    assets.place("trash_bin_dual", "Gym_TrashBin_Entrance", (tb_x, tb_y, 0.0), f.yaw, col)
    bn_x, bn_y = f.pt(op0 - 2.6, -1.55)
    assets.place("vnpt_stone_bench", "Gym_Bench_Entrance", (bn_x, bn_y, 0.0), f.yaw, col)

    return f, W, D


def _build_corridor_tower(col, mats, gym_frame, W, D):
    blue = mats["mat_metal_shed_blue"]
    conc = mats["mat_wall_cool_concrete"]
    iron = mats["mat_metal_iron_black"]
    roof_conc = mats["mat_roof_concrete_grey"]

    cx0, cx1, cy0, cy1 = 158.4, 172.0, 115.2, 118.6
    boxes = []
    cols_b = []
    xs = [cx0 + i * (cx1 - cx0) / 4 for i in range(5)]
    for x in xs:
        for y in (cy0 + 0.15, cy1 - 0.15):
            cols_b.append(((x, y, 1.65), (0.2, 0.2, 3.3), (0, 0, 0)))
    add_batched_boxes("Corridor_BlueCanopyColumns", cols_b, col, mats["mat_pillar_white"])
    ang = 4.0
    boxes.append((((cx0 + cx1) / 2, (cy0 + cy1) / 2, 3.45), (cx1 - cx0 + 0.6, 3.9, 0.1), (ang, 0.0, 0.0)))
    add_batched_boxes("Corridor_BlueCanopyRoof", boxes, col, blue)
    ribs = []
    x = cx0
    while x < cx1:
        ribs.append(((x, (cy0 + cy1) / 2, 3.53), (0.07, 3.95, 0.05), (ang, 0, 0)))
        x += 0.9
    add_batched_boxes("Corridor_BlueCanopyRibs", ribs, col, mats["mat_canopy_ribbed_white"])
    add_box("Corridor_Slab", ((cx0 + cx1) / 2, (cy0 + cy1) / 2), (cx1 - cx0, 3.4, 0.1), 0.0, col, mats["mat_ground_sidewalk"])

    tx, ty = 163.5, 128.5
    legs = []
    for sx in (-1.4, 1.4):
        for sy in (-1.4, 1.4):
            legs.append(((tx + sx, ty + sy, 4.3), (0.38, 0.38, 8.6), (0, 0, 0)))
    for z in (2.5, 5.5):
        legs.append(((tx, ty - 1.4, z), (2.8, 0.2, 0.25), (0, 0, 0)))
        legs.append(((tx, ty + 1.4, z), (2.8, 0.2, 0.25), (0, 0, 0)))
        legs.append(((tx - 1.4, ty, z), (0.2, 2.8, 0.25), (0, 0, 0)))
        legs.append(((tx + 1.4, ty, z), (0.2, 2.8, 0.25), (0, 0, 0)))
    for sgn in (-1, 1):
        for ax in ("x", "y"):
            if ax == "x":
                legs.append(((tx, ty + 1.4 * sgn, 4.0), (3.4, 0.1, 0.1), (0, 28.0 * sgn, 0)))
            else:
                legs.append(((tx + 1.4 * sgn, ty, 4.0), (0.1, 3.4, 0.1), (28.0 * sgn, 0, 0)))
    add_batched_boxes("WaterTower_ConcreteLegsAndBracing", legs, col, conc)
    add_cylinder("WaterTower_Platform", (tx, ty), 2.2, 8.6, 8.85, 16, col, roof_conc)
    add_cylinder("WaterTower_Tank", (tx, ty), 2.0, 8.85, 12.6, 20, col, conc)
    add_cylinder("WaterTower_TankBand", (tx, ty), 2.06, 10.4, 10.7, 20, col, roof_conc)
    add_cylinder("WaterTower_Dome", (tx, ty), 2.0, 12.6, 13.6, 20, col, roof_conc, top_radius=0.5)
    ladder = [((tx + 2.15, ty, 6.4), (0.05, 0.05, 12.0), (0, 0, 0))]
    for i in range(24):
        ladder.append(((tx + 2.15, ty, 0.5 + i * 0.5), (0.05, 0.5, 0.04), (0, 0, 0)))
    add_batched_boxes("WaterTower_Ladder", ladder, col, iron)


def _build_gate(col, mats, assets: AssetLibrary):
    brick = _mat(mats, "mat_wall_brown_brick", (0.45, 0.2, 0.13, 1.0), 0.85)
    blue = mats["mat_metal_shed_blue"]
    green = mats["mat_roof_steel_green"]
    iron = mats["mat_metal_iron_black"]
    cream = mats["mat_wall_cream_white"]
    conc = mats["mat_wall_cool_concrete"]
    lamp = _mat(mats, "mat_lamp_globe", (0.98, 0.98, 0.94, 1.0), 0.2)
    sign_221 = mats.get("mat_sign_221_nvc") or blue

    gx, gy = 175.0, 109.0
    half = 3.4
    pillars, caps, bands = [], [], []
    for sy in (-half, half):
        y = gy + sy
        pillars.append(((gx, y, 1.95), (0.8, 0.8, 3.9), (0, 0, 0)))
        caps.append(((gx, y, 4.05), (1.0, 1.0, 0.2), (0, 0, 0)))
        caps.append(((gx, y, 0.12), (0.95, 0.95, 0.24), (0, 0, 0)))
        for z in (0.9, 1.8, 2.7):
            bands.append(((gx, y, z), (0.88, 0.88, 0.06), (0, 0, 0)))
        _sphere(f"Gate221_GlobeLamp_{'S' if sy < 0 else 'N'}", (gx, y, 4.2 + 0.34), 0.34, col, lamp)
        add_cylinder(f"Gate221_LampNeck_{'S' if sy < 0 else 'N'}", (gx, y), 0.12, 4.15, 4.3, 8, col, iron)
    add_batched_boxes("Gate221_BrickPillars", pillars, col, brick)
    add_batched_boxes("Gate221_PillarCapsAndBases", caps + bands, col, conc)

    add_batched_boxes("Gate221_BlueHeaderBeam", [((gx, gy, 3.62), (0.26, 5.9, 0.7), (0, 0, 0))], col, blue)
    add_uv_quad("Gate221_Sign_221NVC", (gx + 0.15, gy, 3.62), 5.6, 0.96, 90.0, col, sign_221, double_sided=False)
    add_uv_quad("Gate221_Sign_221NVC_In", (gx - 0.15, gy, 3.62), 5.6, 0.96, -90.0, col, sign_221, double_sided=False)

    leaves = []
    for sy in (-1, 1):
        y_h = gy + sy * (half - 0.4)
        length = 2.9
        for i in range(14):
            t = (i + 0.5) / 14 * length
            leaves.append(((gx - 0.2 - t, y_h - sy * 0.15, 1.35), (0.05, 0.05, 2.5), (0, 0, 0)))
        for z in (0.22, 1.0, 1.7, 2.4):
            leaves.append(((gx - 0.2 - length / 2, y_h - sy * 0.15, z), (length, 0.06, 0.07), (0, 0, 0)))
        for i in range(6):
            leaves.append(((gx - 0.2 - (i + 0.5) * length / 6, y_h - sy * 0.15, 2.58), (0.14, 0.05, 0.22), (0, 0, 45)))
    add_batched_boxes("Gate221_DarkGreenIronGateLeavesOpen", leaves, col, green)

    for tag, y0, y1 in (("North", gy + half + 0.4, 134.4), ("South", 88.0, gy - half - 0.4)):
        length = y1 - y0
        base = [((gx, (y0 + y1) / 2, 0.55), (0.45, length, 1.1), (0, 0, 0))]
        base.append(((gx, (y0 + y1) / 2, 1.2), (0.6, length, 0.14), (0, 0, 0)))
        add_batched_boxes(f"Gate221_BoundaryWallBase_{tag}", base, col, cream)
        n = max(2, int(length / 4.0) + 1)
        pil = [((gx, y0 + length * i / (n - 1), 1.3), (0.5, 0.5, 2.6), (0, 0, 0)) for i in range(n)]
        add_batched_boxes(f"Gate221_BoundaryPilasters_{tag}", pil, col, cream)
        bars = []
        m = int(length / 0.18)
        for i in range(m):
            bars.append(((gx, y0 + (i + 0.5) * length / m, 1.8), (0.04, 0.04, 1.2), (0, 0, 0)))
        bars.append(((gx, (y0 + y1) / 2, 2.38), (0.05, length, 0.06), (0, 0, 0)))
        add_batched_boxes(f"Gate221_BoundaryIronRailing_{tag}", bars, col, iron)
    add_batched_boxes("Gate221_NorthReturnWallToGym", [(((175.0 + 157.8) / 2, 134.4, 0.6), (17.2, 0.4, 1.2), (0, 0, 0))], col, cream)
    add_batched_boxes("Gate221_SouthGateSidewalkPad", [((gx - 2.2, gy, 0.05), (5.0, 8.4, 0.1), (0, 0, 0))], col, mats["mat_ground_sidewalk"])

    assets.place("saigon_street_lamp", "Gate221_StreetLamp_01", (173.4, 104.2, 0.0), 90.0, col)
    assets.place("trash_bin_dual", "Gate221_TrashBin_01", (173.2, 113.4, 0.0), -90.0, col)
    scooter_keys = ("motorbike_scooter_red", "motorbike_scooter_white", "motorbike_scooter_blue")
    for idx, (mx, my) in enumerate(((171.8, 104.4), (170.6, 104.4), (169.4, 104.4))):
        assets.place(scooter_keys[idx % len(scooter_keys)], f"Gate221_Motorbike_{idx:02d}", (mx, my, 0.0), 0.0, col)


def build(spec, buildings, cols, mats, assets=None) -> None:
    if assets is None:
        assets = AssetLibrary(mats)
    col = cols[COL]
    f, W, D = _build_gym(spec, buildings, col, mats, assets)
    _build_corridor_tower(col, mats, f, W, D)
    _build_gate(col, mats, assets)
