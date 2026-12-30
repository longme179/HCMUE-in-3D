#!/usr/bin/env python3
"""Generate unified Blender Z-up 3D architectural spec JSON and CAD-style SVG blueprints
for HCMUE (280 An Duong Vuong, District 5, HCMC) from verified repository data."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
MICRO_DATA_PATH = DATA_DIR / "campus_micro_data.json"
BLUEPRINTS_DIR = REPO_ROOT / "blueprints"
SPEC_OUT_PATH = DATA_DIR / "hcmue_campus_3d_spec.json"

BUILDING_SHORT_LABELS: dict[str, str] = {
    "bldg_gate2_bookshop": "NXB / CONG 2",
    "bldg_block_a": "NHA A (6T)",
    "bldg_link_a_c": "NOI A-C",
    "bldg_block_c": "NHA C (11T)",
    "bldg_block_b": "NHA B / SANH B (7T)",
    "bldg_gym_tdtt": "NHA THI DAU TDTT",
    "bldg_hall_d": "GIANG DUONG D (3T)",
    "bldg_library_g": "THU VIEN G (11T)",
    "bldg_hcmus_enclave_west": "DH KHTN (3T)",
    "bldg_hcmus_nuclear_lab": "LAB KHTN",
    "bldg_block_h_south": "PHU TRO D (3T)",
    "bldg_north_westwing": "TOA H / TT TIN HOC (4T)",
    "bldg_north_eastwing_k": "DAY K (5T)",
    "bldg_thth_colonial_mid": "CO PHAP THTH (3T)",
    "bldg_block_j_thth": "DAY J THTH (5T)",
    "bldg_block_i": "DAY I THTH (3T)",
}

VERTICAL_LABEL_BUILDINGS = {
    "bldg_block_h_south",
    "bldg_hcmus_nuclear_lab",
    "bldg_north_westwing",
    "bldg_north_eastwing_k",
    "bldg_block_j_thth",
}

BUILDING_SPECS: dict[str, dict[str, Any]] = {
    "bldg_gate2_bookshop": {
        "collection": "01_Zone1_Gate_BlockA",
        "height_m": 4.27,
        "ground_floor_h_m": 4.27,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_cream_white",
        "ground_material": "mat_wall_mint_plaster",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "sub_volumes": [
            {
                "id": "gate2_guard_booth",
                "shape": "box",
                "center_xy": [8.5, 1.7],
                "size_xyz": [4.17, 3.2, 4.27],
                "z_min": 0.0,
                "material": "mat_wall_cream_white",
                "roof_material": "mat_sign_red_header",
                "note": "White guard booth with terracotta base, blue notice cabinet, and red-white top header sign",
            },
            {
                "id": "gate2_bookshop_main",
                "shape": "box",
                "center_xy": [3.4, 6.25],
                "size_xyz": [6.0, 12.3, 4.12],
                "z_min": 0.0,
                "material": "mat_wall_cream_white",
                "roof_material": "mat_roof_concrete_grey",
                "note": "NXB DHSP Bookshop & Photocopy shop with deep-blue storefront awning",
            },
        ],
    },
    "bldg_block_a": {
        "collection": "01_Zone1_Gate_BlockA",
        "height_m": 27.2,
        "wing_height_m": 25.9,
        "ground_floor_h_m": 4.15,
        "floor_elevations_m": [0.0, 4.15, 7.70, 11.25, 14.80, 18.35, 21.70],
        "roof_type": "mansard_slate_with_central_arched_pediment",
        "wall_material": "mat_wall_block_a_cream",
        "ground_material": "mat_wall_terracotta",
        "roof_material": "mat_roof_mansard_slate",
        "open_ground_pilotis": True,
        "confidence": "verified",
        "architectural_notes": [
            "118.2m x 24.3m neoclassical H-bar with 4 true curved volumes verified on satellite: West/East rounded end apses and 2 protruding South semicircular glass stairwell bays with horizontal cream spandrel bands.",
            "Central mansard roof features the iconic semicircular blank white neoclassical arched pediment/fronton above a dentil cornice and full-width 3D metallic gold frieze lettering ('TRUONG DAI HOC SU PHAM THANH PHO HO CHI MINH').",
            "Grand Central Front Stairs (17.0m wide, 3 terracotta-red tile runners, stepped white cheek walls with terracotta coping) ascend directly to Lau 1 Portico Deck (Z=4.15m) with solid masonry plinth beneath.",
            "Lau 1 Portico Deck carries 6 tall unfluted white classical columns on stepped plinths fronting a horizontally rusticated cream back wall with 5 openings (1 grand center arch + 2 flanking arches with radial fanlights + 2 outer 4-story vertical green-glass strips) and a coffered ceiling.",
            "Ground floor is open colonnade on terracotta masonry base/pillars and cream inner columns, with enclosed classroom/office cores (Doan-Hoi, NXB, IT Center, Medical, Agribank) and curved cantilevered South glass canopies.",
        ],
        "curved_volumes": [
            {
                "id": "block_a_west_apse",
                "center_xy": [21.0, 29.6],
                "rx_m": 3.6,
                "ry_m": 10.8,
                "roof_ry_m": 10.4,
                "angle_start_deg": 90.0,
                "angle_end_deg": 270.0,
                "z_ground": [0.0, 4.15],
                "z_upper": [4.15, 21.70],
                "z_roof": [21.70, 25.90],
                "wall_material_ground": "mat_wall_terracotta",
                "wall_material_upper": "mat_wall_block_a_cream",
                "roof_material": "mat_roof_mansard_slate",
            },
            {
                "id": "block_a_east_apse",
                "center_xy": [132.0, 29.6],
                "rx_m": 3.6,
                "ry_m": 10.8,
                "roof_ry_m": 10.4,
                "angle_start_deg": -90.0,
                "angle_end_deg": 90.0,
                "z_ground": [0.0, 4.15],
                "z_upper": [4.15, 21.70],
                "z_roof": [21.70, 25.90],
                "wall_material_ground": "mat_wall_terracotta",
                "wall_material_upper": "mat_wall_block_a_cream",
                "roof_material": "mat_roof_mansard_slate",
            },
            {
                "id": "block_a_west_glass_stair_bay",
                "center_xy": [36.15, 18.55],
                "rx_m": 3.35,
                "ry_m": 2.45,
                "roof_ry_m": 2.35,
                "angle_start_deg": 180.0,
                "angle_end_deg": 360.0,
                "z_ground": [0.0, 4.15],
                "z_upper": [4.15, 21.70],
                "z_roof": [21.70, 24.40],
                "wall_material_ground": "mat_wall_terracotta",
                "wall_material_upper": "mat_glass_stair_blue",
                "roof_material": "mat_roof_mansard_slate",
            },
            {
                "id": "block_a_east_glass_stair_bay",
                "center_xy": [116.85, 18.55],
                "rx_m": 3.35,
                "ry_m": 2.45,
                "roof_ry_m": 2.35,
                "angle_start_deg": 180.0,
                "angle_end_deg": 360.0,
                "z_ground": [0.0, 4.15],
                "z_upper": [4.15, 21.70],
                "z_roof": [21.70, 24.40],
                "wall_material_ground": "mat_wall_terracotta",
                "wall_material_upper": "mat_glass_stair_blue",
                "roof_material": "mat_roof_mansard_slate",
            },
        ],
        "grand_stairs": {
            "x_center": 76.5,
            "width_m": 17.0,
            "lower_flight": {"y_start": 7.80, "y_end": 11.30, "z_start": 0.0, "z_end": 1.95},
            "mid_landing": {"y_start": 11.30, "y_end": 12.80, "z": 1.95},
            "upper_flight": {"y_start": 12.80, "y_end": 16.30, "z_start": 1.95, "z_end": 4.15},
            "red_runner_count": 3,
            "cheek_wall_width_m": 0.60,
        },
        "portico_columns_x": [61.9, 67.5, 73.1, 79.9, 85.5, 91.1],
        "portico_columns_y": 16.8,
        "portico_columns_radius_m": 0.54,
        "portico_columns_z": [4.15, 18.35],
        "sanh_a_interior_columns_xy": [
            [71.2, 21.8],
            [81.8, 21.8],
            [71.2, 29.2],
            [81.8, 29.2],
        ],
        "ground_north_pillars_count": 16,
        "ground_north_pillars_x_range": [21.5, 131.5],
        "ground_north_pillars_y": 40.15,
        "ground_south_pillars_x": [21.5, 28.0, 42.5, 50.0, 58.0, 65.5, 87.5, 95.0, 103.0, 110.5, 125.0, 131.5],
        "ground_south_pillars_y": 19.05,
        "curved_front_planters": [
            {"id": "planter_stairs_west", "center_xy": [67.3, 16.2], "rx_m": 5.8, "ry_m": 5.4, "h_m": 0.34, "angle_start_deg": 180.0, "angle_end_deg": 270.0},
            {"id": "planter_stairs_east", "center_xy": [85.7, 16.2], "rx_m": 5.8, "ry_m": 5.4, "h_m": 0.34, "angle_start_deg": 270.0, "angle_end_deg": 360.0},
        ],
    },
    "bldg_link_a_c": {
        "collection": "02_Zone2_Parking_BlockB_BlockC",
        "height_m": 7.8,
        "ground_floor_h_m": 4.0,
        "roof_type": "flat_skybridge",
        "wall_material": "mat_wall_light_grey",
        "ground_material": "mat_pillar_white",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": True,
        "confidence": "verified_upper_inferred_ground_clearance",
        "architectural_notes": [
            "Elevated upper-floor covered skybridge connecting Block A East Wing to Block C South side (Z=4.0..7.8m), open silver tubular rail on one side and aluminum sliding windows on the other.",
        ],
    },
    "bldg_block_c": {
        "collection": "02_Zone2_Parking_BlockB_BlockC",
        "height_m": 39.5,
        "ground_floor_h_m": 4.0,
        "floor_elevations_m": [0.0] + [round(4.0 + i * 3.55, 2) for i in range(10)],
        "roof_type": "stepped_terracotta_crown",
        "wall_material": "mat_glass_block_c_blue",
        "ground_material": "mat_wall_terracotta_canteen",
        "roof_material": "mat_roof_terracotta_tile",
        "open_ground_pilotis": True,
        "confidence": "verified",
        "architectural_notes": [
            "11-level academic tower (Ground Canteen + Floors 1-10) with iconic semicircular East blue-glass rotunda (true OSM polygon X=151.6..161.35) and West bow/curved SW glass bay.",
            "Ground Floor houses Can tin Su pham: open white/cream colonnade, enclosed food counter + minimart core (32m x 9.6m), 12-door lockers, rear cream semicircular arches, opening south onto red-umbrella patio and Kebab cart.",
            "Floors 1-10 feature indoor double-loaded corridors behind accordion iron gates (odd rooms left, even rooms right), 3 elevators inside the East rotunda, KOICA L6 shoe rack, CREFAP L10.",
        ],
        "curved_sw_bay": {
            "center_xy": [104.3, 46.3],
            "rx_m": 2.8,
            "ry_m": 2.8,
            "angle_start_deg": 180.0,
            "angle_end_deg": 270.0,
            "z_range": [4.0, 39.5],
        },
        "canteen_core": {
            "center_xy": [131.5, 56.7],
            "size_xyz": [32.0, 9.6, 3.92],
        },
    },
    "bldg_block_b": {
        "collection": "02_Zone2_Parking_BlockB_BlockC",
        "height_m": 26.8,
        "ground_floor_h_m": 4.0,
        "floor_elevations_m": [0.0, 4.0, 7.8, 11.6, 15.4, 19.2, 23.0],
        "roof_type": "flat_white_parapet",
        "wall_material": "mat_wall_block_b_white",
        "ground_material": "mat_pillar_white",
        "roof_material": "mat_roof_white_slab",
        "open_ground_pilotis": True,
        "confidence": "verified",
        "architectural_notes": [
            "Largest building on campus (2,617 m2, 95.9m x 32.0m, 7 levels). Ground floor Sanh B is fully open-sided walkable pilotis on 0.72m square white concrete columns with dark brown baseboards.",
            "South approach features +0.45m raised marble plinth (X=43..101m, Y=64.1..66.9m) with two 5.0m wide walkable ramps at X=58.0m and X=81.6m.",
            "Central elevator/stair core (14m x 10m) houses 3 burgundy-striped elevators and Pepsi vending machine. Upper floors have hybrid indoor corridor + open exterior balcony with grey sun louvers.",
            "Elevated B-C Skybridge links Block B East Wing (L3-L4, Z=11.6..18.6m) directly into Block C North facade.",
        ],
        "sanh_b_plinth": {
            "center_xy": [72.0, 65.5],
            "size_xyz": [58.0, 2.8, 0.45],
            "ramps_x": [58.0, 81.6],
            "ramp_width_m": 5.0,
            "ramp_run_m": 1.30,
            "ramp_y_start": 62.83,
            "ramp_y_end": 64.13,
        },
        "elevator_core": {"center_xy": [81.6, 85.6], "size_xyz": [14.0, 10.0, 3.92]},
    },
    "bldg_gym_tdtt": {
        "collection": "03_Zone3_Gym_Gate221",
        "height_m": 10.5,
        "eave_height_m": 7.8,
        "ground_floor_h_m": 7.8,
        "roof_type": "gable_steel_green",
        "wall_material": "mat_wall_warm_cream",
        "ground_material": "mat_wall_warm_cream",
        "roof_material": "mat_roof_steel_green",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "Indoor sports arena (31.9m x 21.2m) with dark-green steel truss gable roof, cream walls, decorative double iron gates, reddish-brown synthetic court inside, and 3-color (blue/red/yellow) concrete bleachers.",
        ],
    },
    "bldg_hall_d": {
        "collection": "04_Zone4_LibraryG_HallD",
        "height_m": 11.5,
        "ground_floor_h_m": 3.9,
        "roof_type": "flat_louvered",
        "wall_material": "mat_wall_cool_concrete",
        "ground_material": "mat_wall_cool_concrete",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "3-story rectangular lecture hall (43.2m x 12.0m) along the Y=108m East-West road with horizontal concrete sun-breakers; North rear borders HCMUS canteen trade alley.",
        ],
    },
    "bldg_library_g": {
        "collection": "04_Zone4_LibraryG_HallD",
        "height_m": 40.2,
        "ground_floor_h_m": 4.2,
        "floor_elevations_m": [0.0] + [round(4.2 + i * 3.6, 2) for i in range(10)],
        "roof_type": "flat_modern_parapet",
        "wall_material": "mat_wall_library_g_white",
        "ground_material": "mat_glass_dark_curtain",
        "roof_material": "mat_roof_white_slab",
        "open_ground_pilotis": True,
        "confidence": "verified",
        "architectural_notes": [
            "11-story Library & Professors Tower (Nagecco 618 m2 site footprint, X=16.6..48.2m, Y=158.2..178.2m, H=40.2m), directly south of San M basketball court and east of Ho Boi Lam Son.",
            "Iconic symmetrical 31m South & North tripartite facades: crisp white side piers with narrow staggered vertical window slits, central dark-teal/charcoal louvered glass curtain wall, centered L3-L5 terracotta-orange breeze-block square cutout in thick white frame, L8-L9 horizontal recessed loggia, and rooftop white crown pergola.",
            "Ground floor has double-height glass curtain lobby with white book line-art decals, stainless-steel North entry ramp facing San M & Baobab Tree (11.6, 179.4), turnstiles, and 24/7 Book Return Station.",
        ],
        "north_ramp": {"center_xy": [25.0, 179.2], "size_xyz": [8.5, 1.8, 0.45]},
    },
    "bldg_hcmus_enclave_west": {
        "collection": "04_Zone4_LibraryG_HallD",
        "height_m": 11.5,
        "ground_floor_h_m": 3.8,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_hcmus_yellow",
        "ground_material": "mat_wall_hcmus_yellow",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified_neighbor_enclave",
        "architectural_notes": [
            "EXTERNAL NEIGHBOR (HCMUS / DH KHTN) inside OSM polygon indentation! 3-story pale yellow building with breeze-block corridors, strictly separated from HCMUE West Spine by chain-link security fence.",
        ],
    },
    "bldg_hcmus_nuclear_lab": {
        "collection": "04_Zone4_LibraryG_HallD",
        "height_m": 7.8,
        "ground_floor_h_m": 3.9,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_hcmus_yellow",
        "ground_material": "mat_wall_hcmus_yellow",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified_neighbor_enclave",
        "architectural_notes": [
            "EXTERNAL NEIGHBOR (HCMUS Nuclear Physics Lab, 2F pale yellow). Narrow sunny alley on its East side holds the famous 'Cay thi nghiem CO DOC' (Toxic Experimental Plants) rack.",
        ],
    },
    "bldg_block_h_south": {
        "collection": "04_Zone4_LibraryG_HallD",
        "height_m": 11.4,
        "ground_floor_h_m": 3.8,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_light_grey",
        "ground_material": "mat_wall_light_grey",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "3-story low-rise white/light-grey academic annex (way#1085632347, X=55.1..72.4m, Y=111.6..141.1m, H=11.4m) immediately West of Hall D along the Y=108m internal road.",
        ],
    },
    "bldg_north_westwing": {
        "collection": "05_Zone5_North_BlockH_CourtM",
        "height_m": 14.8,
        "ground_floor_h_m": 3.8,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_block_b_white",
        "ground_material": "mat_wall_block_b_white",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "4-story white Block H / IT Center & West Wing framing San M basketball court (49.2m long), backing directly onto Lam Son Swimming Pool, with yellow 'H' sign & blue IT Center awning on its South gable facing the West Road.",
        ],
    },
    "bldg_north_eastwing_k": {
        "collection": "05_Zone5_North_BlockH_CourtM",
        "height_m": 18.6,
        "ground_floor_h_m": 3.8,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_block_b_white",
        "ground_material": "mat_wall_block_b_white",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "5-story white lab/classroom wing (Day K) framing East side of San M with black iron balcony railings; paired with blue prefabricated metal equipment shed along its West base.",
        ],
    },
    "bldg_thth_colonial_mid": {
        "collection": "06_Zone6_THTH_BlockI_J",
        "height_m": 12.5,
        "eave_height_m": 9.8,
        "ground_floor_h_m": 3.4,
        "roof_type": "hipped_colonial_red_tile",
        "wall_material": "mat_wall_colonial_ochre",
        "ground_material": "mat_wall_colonial_ochre",
        "roof_material": "mat_roof_colonial_red_tile",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "Iconic 3-story French colonial ochre-yellow building with deep red clay-tile hipped roof and 3-tier projecting veranda eaves supported by diagonal iron brackets, olive-green wooden louver shutters, and curved South porch facing San M.",
        ],
        "south_porch": {"center_xy": [34.0, 234.7], "size_xyz": [7.5, 2.2, 4.0]},
    },
    "bldg_block_j_thth": {
        "collection": "06_Zone6_THTH_BlockI_J",
        "height_m": 18.8,
        "ground_floor_h_m": 3.8,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_warm_cream",
        "ground_material": "mat_wall_warm_cream",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "5-story modern High School Practice (THTH) main block (warm cream/pale ochre plaster) with protruding East central stair core ('J' sign, curved L2-L3 balconies, cat-eye glass-block L4 window), 5 entry steps, red LED marquee, and red wooden school drum.",
        ],
        "east_stair_core": {"center_xy": [9.0, 253.9], "size_xyz": [2.6, 6.4, 18.8]},
    },
    "bldg_block_i": {
        "collection": "06_Zone6_THTH_BlockI_J",
        "height_m": 11.6,
        "ground_floor_h_m": 3.8,
        "roof_type": "flat_parapet",
        "wall_material": "mat_wall_block_i_cream",
        "ground_material": "mat_wall_block_i_cream",
        "roof_material": "mat_roof_concrete_grey",
        "open_ground_pilotis": False,
        "confidence": "verified",
        "architectural_notes": [
            "3-story modernized northernmost block (plaque I.101) with pale cream walls, X-braced steel corridor railings, red brick planter boxes, and wall-mounted basketball hoop on Lau 1 balcony facing THTH Flag Courtyard.",
        ],
    },
}

MATERIALS: dict[str, dict[str, Any]] = {
    "mat_ground_asphalt_street": {"rgba": [0.22, 0.23, 0.26, 1.0], "roughness": 0.88, "metallic": 0.0, "desc": "280 ADV & 221 NVC street asphalt"},
    "mat_ground_campus_drive": {"rgba": [0.48, 0.46, 0.43, 1.0], "roughness": 0.85, "metallic": 0.0, "desc": "Sun-bleached Saigon campus asphalt/paver yard"},
    "mat_ground_sidewalk": {"rgba": [0.70, 0.67, 0.61, 1.0], "roughness": 0.82, "metallic": 0.0, "desc": "40x40cm terrazzo sidewalk & plaza tile"},
    "mat_ground_sanh_b_marble": {"rgba": [0.84, 0.82, 0.78, 1.0], "roughness": 0.35, "metallic": 0.0, "desc": "Sanh B +0.45m polished cream-grey marble plinth"},
    "mat_ground_canteen_patio": {"rgba": [0.78, 0.62, 0.49, 1.0], "roughness": 0.75, "metallic": 0.0, "desc": "Warm terracotta-cream outdoor canteen pavers"},
    "mat_ground_court_blue": {"rgba": [0.14, 0.44, 0.82, 1.0], "roughness": 0.65, "metallic": 0.0, "desc": "San M vibrant blue basketball court surface (2025-2026)"},
    "mat_ground_grass": {"rgba": [0.24, 0.56, 0.22, 1.0], "roughness": 0.92, "metallic": 0.0, "desc": "Tropical campus grass (West pocket park, 2 stair planters, Block H north strip)"},
    "mat_ground_curb_redwhite": {"rgba": [0.82, 0.22, 0.18, 1.0], "roughness": 0.75, "metallic": 0.0, "desc": "Saigon red-and-white painted street curb"},
    "mat_wall_block_a_cream": {"rgba": [0.94, 0.91, 0.84, 1.0], "roughness": 0.72, "metallic": 0.0, "desc": "Block A neoclassical warm cream-white stucco"},
    "mat_wall_terracotta": {"rgba": [0.76, 0.40, 0.28, 1.0], "roughness": 0.78, "metallic": 0.0, "desc": "Block A ground floor terracotta masonry & columns"},
    "mat_wall_terracotta_canteen": {"rgba": [0.80, 0.48, 0.36, 1.0], "roughness": 0.74, "metallic": 0.0, "desc": "Block C warm terracotta canteen accents"},
    "mat_wall_cream_white": {"rgba": [0.95, 0.95, 0.93, 1.0], "roughness": 0.72, "metallic": 0.0, "desc": "Guard booth / bookshop white stucco"},
    "mat_wall_mint_plaster": {"rgba": [0.76, 0.89, 0.82, 1.0], "roughness": 0.74, "metallic": 0.0, "desc": "Ground-floor mint classroom corridor walls"},
    "mat_wall_block_b_white": {"rgba": [0.96, 0.97, 0.98, 1.0], "roughness": 0.68, "metallic": 0.0, "desc": "Block B / Block H / Block K bright white concrete"},
    "mat_wall_light_grey": {"rgba": [0.85, 0.87, 0.90, 1.0], "roughness": 0.74, "metallic": 0.0, "desc": "Modern light grey plaster (Block J, Link A-C, West Wing)"},
    "mat_wall_warm_cream": {"rgba": [0.95, 0.91, 0.79, 1.0], "roughness": 0.76, "metallic": 0.0, "desc": "Gym TDTT warm cream exterior"},
    "mat_wall_cool_concrete": {"rgba": [0.78, 0.82, 0.86, 1.0], "roughness": 0.80, "metallic": 0.0, "desc": "Hall D concrete louver facade"},
    "mat_wall_library_g_white": {"rgba": [0.95, 0.96, 0.99, 1.0], "roughness": 0.60, "metallic": 0.0, "desc": "Library Tower G crisp white architectural concrete"},
    "mat_wall_louver_charcoal": {"rgba": [0.16, 0.20, 0.26, 1.0], "roughness": 0.55, "metallic": 0.35, "desc": "Library G charcoal horizontal sun louvers & fire escape steel"},
    "mat_wall_orange_lattice": {"rgba": [0.88, 0.38, 0.14, 1.0], "roughness": 0.76, "metallic": 0.0, "desc": "Library G terracotta-orange stair core breeze blocks"},
    "mat_wall_hcmus_yellow": {"rgba": [0.95, 0.89, 0.55, 1.0], "roughness": 0.80, "metallic": 0.0, "desc": "HCMUS neighbor enclave pale yellow facade"},
    "mat_wall_colonial_ochre": {"rgba": [0.90, 0.71, 0.22, 1.0], "roughness": 0.78, "metallic": 0.0, "desc": "THTH French colonial ochre-yellow stucco"},
    "mat_wall_block_i_cream": {"rgba": [0.97, 0.95, 0.79, 1.0], "roughness": 0.74, "metallic": 0.0, "desc": "Block I modernized pale cream facade"},
    "mat_pillar_white": {"rgba": [0.95, 0.94, 0.91, 1.0], "roughness": 0.64, "metallic": 0.0, "desc": "Sanh B & Block C structural white concrete columns"},
    "mat_glass_stair_blue": {"rgba": [0.18, 0.42, 0.46, 0.78], "roughness": 0.10, "metallic": 0.18, "desc": "Block A curved stairwell & portico green-teal architectural glass"},
    "mat_glass_block_c_blue": {"rgba": [0.18, 0.46, 0.56, 0.85], "roughness": 0.14, "metallic": 0.22, "desc": "Block C reflective teal-blue glass tower curtain wall"},
    "mat_glass_dark_curtain": {"rgba": [0.14, 0.26, 0.30, 0.78], "roughness": 0.12, "metallic": 0.25, "desc": "Library Tower G & wing dark green-teal curtain glass"},
    "mat_glass_canopy": {"rgba": [0.28, 0.58, 0.62, 0.55], "roughness": 0.15, "metallic": 0.10, "desc": "Block A curved cantilevered glass canopy"},
    "mat_roof_mansard_slate": {"rgba": [0.42, 0.38, 0.34, 1.0], "roughness": 0.72, "metallic": 0.06, "desc": "Block A warm stone-grey/taupe shingled Mansard roof"},
    "mat_roof_concrete_grey": {"rgba": [0.56, 0.59, 0.63, 1.0], "roughness": 0.84, "metallic": 0.0, "desc": "Standard flat concrete roof slab"},
    "mat_roof_white_slab": {"rgba": [0.87, 0.89, 0.92, 1.0], "roughness": 0.78, "metallic": 0.0, "desc": "White waterproofed roof slab (Block B, Library G)"},
    "mat_roof_terracotta_tile": {"rgba": [0.72, 0.35, 0.20, 1.0], "roughness": 0.76, "metallic": 0.0, "desc": "Block C stepped terracotta roof crown"},
    "mat_roof_steel_green": {"rgba": [0.08, 0.42, 0.30, 1.0], "roughness": 0.52, "metallic": 0.45, "desc": "Gym TDTT dark-green corrugated steel roof"},
    "mat_roof_colonial_red_tile": {"rgba": [0.66, 0.17, 0.14, 1.0], "roughness": 0.74, "metallic": 0.0, "desc": "THTH French colonial deep red clay roof tiles"},
    "mat_metal_iron_black": {"rgba": [0.12, 0.13, 0.16, 1.0], "roughness": 0.42, "metallic": 0.78, "desc": "Wrought-iron 280 ADV fence, gates, fire escape"},
    "mat_metal_shed_blue": {"rgba": [0.16, 0.46, 0.78, 1.0], "roughness": 0.48, "metallic": 0.50, "desc": "San M blue prefabricated shed & West spine blue canopy"},
    "mat_canopy_ribbed_white": {"rgba": [0.88, 0.92, 0.96, 0.80], "roughness": 0.38, "metallic": 0.05, "desc": "Block B-C translucent white ribbed walkway canopy"},
    "mat_stairs_red_runner": {"rgba": [0.70, 0.18, 0.16, 1.0], "roughness": 0.75, "metallic": 0.0, "desc": "Block A Grand Stairs 4 maroon-red brick runners"},
    "mat_sign_red_header": {"rgba": [0.78, 0.15, 0.15, 1.0], "roughness": 0.50, "metallic": 0.05, "desc": "Red-white HCMUE gate header & canteen umbrellas"},
    "mat_foliage_canopy": {"rgba": [0.18, 0.48, 0.20, 1.0], "roughness": 0.85, "metallic": 0.0, "desc": "Campus shade trees, oil trees, royal palms"},
    "mat_bark_trunk": {"rgba": [0.38, 0.28, 0.20, 1.0], "roughness": 0.90, "metallic": 0.0, "desc": "Tree trunks & Baobab bottle trunk"},
    "mat_fence_hcmus": {"rgba": [0.48, 0.52, 0.58, 0.65], "roughness": 0.45, "metallic": 0.65, "desc": "Chain-link separation fence around HCMUS enclave"},
    "mat_wood_olive_shutter": {"rgba": [0.36, 0.40, 0.22, 1.0], "roughness": 0.80, "metallic": 0.0, "desc": "Olive-green timber louvre shutters"},
    "mat_gold_frieze": {"rgba": [0.90, 0.68, 0.16, 1.0], "roughness": 0.26, "metallic": 0.84, "desc": "Metallic 3D gold ornamental frieze lettering & emblem trim"},
    "mat_table_maroon": {"rgba": [0.45, 0.10, 0.12, 1.0], "roughness": 0.70, "metallic": 0.0, "desc": "Maroon canteen tables"},
    "mat_car_sedan_silver": {"rgba": [0.74, 0.76, 0.79, 1.0], "roughness": 0.35, "metallic": 0.60, "desc": "Parked sedan, silver paint"},
    "mat_car_sedan_dark": {"rgba": [0.10, 0.11, 0.14, 1.0], "roughness": 0.35, "metallic": 0.55, "desc": "Parked sedan, dark paint"},
    "mat_motorbike_blue": {"rgba": [0.12, 0.30, 0.70, 1.0], "roughness": 0.50, "metallic": 0.30, "desc": "Parked motorbike, blue body"},
    "mat_motorbike_red": {"rgba": [0.75, 0.14, 0.12, 1.0], "roughness": 0.50, "metallic": 0.30, "desc": "Parked motorbike, red body"},
    "mat_court_line_white": {"rgba": [0.96, 0.96, 0.94, 1.0], "roughness": 0.60, "metallic": 0.0, "desc": "White court / road / zebra paint lines"},
    "mat_line_yellow": {"rgba": [0.95, 0.78, 0.12, 1.0], "roughness": 0.60, "metallic": 0.0, "desc": "Yellow parking stall / centre lines"},
    "mat_bleacher_blue": {"rgba": [0.14, 0.34, 0.74, 1.0], "roughness": 0.65, "metallic": 0.0, "desc": "Blue bleacher seating"},
    "mat_bleacher_red": {"rgba": [0.78, 0.16, 0.14, 1.0], "roughness": 0.65, "metallic": 0.0, "desc": "Red bleacher seating"},
    "mat_bleacher_yellow": {"rgba": [0.94, 0.78, 0.16, 1.0], "roughness": 0.65, "metallic": 0.0, "desc": "Yellow bleacher seating"},
    "mat_lamp_globe": {"rgba": [0.98, 0.96, 0.86, 1.0], "roughness": 0.30, "metallic": 0.0, "desc": "Street lamp opal globes"},
    "mat_stone_bench": {"rgba": [0.62, 0.60, 0.56, 1.0], "roughness": 0.90, "metallic": 0.0, "desc": "VNPT stone benches / tree pits / stepping stones"},
    "mat_canopy_poly_cyan": {"rgba": [0.16, 0.60, 0.72, 0.76], "roughness": 0.30, "metallic": 0.06, "desc": "West boundary curved cyan/teal polycarbonate bike canopy"},
    "mat_wood_pergola_redbrown": {"rgba": [0.44, 0.20, 0.12, 1.0], "roughness": 0.82, "metallic": 0.0, "desc": "Ngo Giao Thuong reddish-brown timber pergola"},
    "mat_vine_foliage": {"rgba": [0.22, 0.56, 0.22, 1.0], "roughness": 0.86, "metallic": 0.0, "desc": "Climbing green vines draped over West canopy & pergola"},
}


def build_unified_spec() -> dict[str, Any]:
    micro = json.loads(MICRO_DATA_PATH.read_text(encoding="utf-8"))

    buildings_out: list[dict[str, Any]] = []
    for b in micro["buildings"]:
        bid = b["id"]
        spec_extra = BUILDING_SPECS[bid]
        buildings_out.append({
            "id": bid,
            "osmWayId": b.get("osmWayId"),
            "code": b.get("code"),
            "name": b.get("name"),
            "zone": b.get("zone"),
            "owner": b.get("owner", "HCMUE"),
            "category": b.get("category"),
            "floors": b.get("floors"),
            "floorLabel": b.get("floorLabel"),
            "areaM2": b.get("areaM2"),
            "bboxBlenderM": {
                "xMin": b["bbox"]["xMin"],
                "xMax": b["bbox"]["xMax"],
                "yMin": b["bbox"]["yMin"],
                "yMax": b["bbox"]["yMax"],
                "zMin": 0.0,
                "zMax": spec_extra["height_m"],
                "widthM": b["bbox"]["widthM"],
                "depthM": b["bbox"]["depthM"],
                "heightM": spec_extra["height_m"],
                "cx": b["bbox"]["cx"],
                "cy": b["bbox"]["cy"],
            },
            "polygonXY_m": b["polygonM"],
            "verifiedBy": b.get("verifiedBy", []),
            "palette": b.get("palette", {}),
            "circulation": b.get("circulation", {}),
            "floorPlan": b.get("floorPlan", {}),
            "microDetails": b.get("microDetails", []),
            **spec_extra,
        })

    auxiliary_structures = [
        {
            "id": "bldg_flc_branch1",
            "collection": "01_Zone1_Gate_BlockA",
            "name": "CN1 Trung tam Ngoai ngu DHSP (East Front Corner)",
            "bboxBlenderM": {"xMin": 137.0, "xMax": 151.0, "yMin": 0.4, "yMax": 14.0, "zMin": 0.0, "zMax": 4.2},
            "polygonXY_m": [[137.0, 0.4], [151.0, 0.4], [151.0, 14.0], [137.0, 14.0]],
            "wall_material": "mat_wall_cream_white",
            "roof_material": "mat_roof_concrete_grey",
            "confidence": "verified",
        },
        {
            "id": "bldg_west_neighbor_context",
            "collection": "01_Zone1_Gate_BlockA",
            "name": "West Streetfront Neighbor Context (Photo Shop / Techcombank)",
            "bboxBlenderM": {"xMin": -16.0, "xMax": -0.4, "yMin": 0.25, "yMax": 14.75, "zMin": 0.0, "zMax": 8.2},
            "polygonXY_m": [[-16.0, 0.25], [-0.4, 0.25], [-0.4, 14.75], [-16.0, 14.75]],
            "wall_material": "mat_wall_light_grey",
            "roof_material": "mat_roof_concrete_grey",
            "confidence": "context_massing",
        },
        {
            "id": "struct_skybridge_bc",
            "collection": "02_Zone2_Parking_BlockB_BlockC",
            "name": "Elevated Skybridge Block B <-> Block C (L3-L4)",
            "center_xy": [119.0, 71.7],
            "size_xyz": [10.4, 9.5, 6.8],
            "z_min": 11.6,
            "wall_material": "mat_wall_block_b_white",
            "roof_material": "mat_roof_white_slab",
            "confidence": "verified",
        },
        {
            "id": "struct_canopy_bc",
            "collection": "02_Zone2_Parking_BlockB_BlockC",
            "name": "Covered Ribbed Canopy Walkway Block B <-> Block C",
            "center_xy": [136.5, 71.5],
            "size_xyz": [12.0, 6.2, 0.22],
            "z_min": 3.55,
            "columns_xy": [[131.0, 68.8], [136.5, 68.8], [142.0, 68.8], [131.0, 74.2], [136.5, 74.2], [142.0, 74.2]],
            "wall_material": "mat_pillar_white",
            "roof_material": "mat_canopy_ribbed_white",
            "confidence": "verified",
        },
        {
            "id": "struct_card_booth",
            "collection": "02_Zone2_Parking_BlockB_BlockC",
            "name": "Parking Card-Swipe Booth & Vine Canopy",
            "center_xy": [13.0, 48.0],
            "size_xyz": [5.5, 3.6, 3.2],
            "z_min": 0.0,
            "wall_material": "mat_metal_shed_blue",
            "roof_material": "mat_foliage_canopy",
            "confidence": "verified",
        },
        {
            "id": "struct_san_m_blue_shed",
            "collection": "05_Zone5_North_BlockH_CourtM",
            "name": "San M East Prefabricated Blue Metal Equipment Shed (2025-2026)",
            "center_xy": [44.6, 205.0],
            "size_xyz": [2.8, 30.0, 3.2],
            "z_min": 0.0,
            "wall_material": "mat_metal_shed_blue",
            "roof_material": "mat_metal_shed_blue",
            "confidence": "verified",
        },
        {
            "id": "struct_thth_canteen_nw",
            "collection": "06_Zone6_THTH_BlockI_J",
            "name": "THTH NW Corner Red-Tile Canteen (NESCAFE Umbrellas)",
            "center_xy": [12.0, 261.5],
            "size_xyz": [6.2, 4.6, 3.6],
            "z_min": 0.0,
            "wall_material": "mat_wall_colonial_ochre",
            "roof_material": "mat_roof_colonial_red_tile",
            "confidence": "verified",
        },
        {
            "id": "struct_thth_covered_alley",
            "collection": "06_Zone6_THTH_BlockI_J",
            "name": "Covered Shortcut Alley (San M <-> THTH Flag Courtyard)",
            "center_xy": [9.9, 241.8],
            "size_xyz": [2.4, 13.0, 3.2],
            "z_min": 0.0,
            "wall_material": "mat_pillar_white",
            "roof_material": "mat_canopy_ribbed_white",
            "confidence": "verified",
        },
    ]

    gates_precise = [
        {
            "id": "gate_1_main",
            "code": "GATE 1 (CLOSED)",
            "name": "Cong chinh 1 — 280 An Duong Vuong (Closed on normal days)",
            "center_xy": [75.12, 0.0],
            "clear_width_m": 8.0,
            "pillar_height_m": 4.0,
            "gate_height_m": 2.7,
            "is_open": False,
        },
        {
            "id": "gate_2_west",
            "code": "GATE 2 (OPEN)",
            "name": "Cong 2 — Student & Motorbike Daily Entrance (280 ADV)",
            "center_xy": [13.81, 0.0],
            "clear_width_m": 6.0,
            "pillar_height_m": 3.68,
            "gate_height_m": 2.5,
            "is_open": True,
        },
        {
            "id": "gate_3_nvc",
            "code": "GATE 221 NVC",
            "name": "Cong phu — 221 Nguyen Van Cu (East Street Entrance)",
            "center_xy": [175.0, 109.0],
            "clear_width_m": 6.0,
            "pillar_height_m": 4.2,
            "gate_height_m": 2.6,
            "is_open": True,
        },
    ]

    landmarks_and_trees = {
        "baobab_tree": {
            "id": "landmark_baobab_1993",
            "name": "Cay Bao Bap (Adansonia digitata L., Angola 1993)",
            "center_xy": [11.6, 179.4],
            "trunk_radius_m": 0.85,
            "canopy_radius_m": 4.2,
            "height_m": 11.0,
            "planter_radius_m": 2.0,
        },
        "thth_heritage_tree": {
            "id": "landmark_thth_heritage_tree",
            "name": "Giant Heritage Shade Tree in front of THTH Colonial Porch",
            "center_xy": [34.0, 231.0],
            "trunk_radius_m": 0.60,
            "canopy_radius_m": 5.2,
            "height_m": 13.0,
        },
        "street_oil_trees_y": -3.75,
        "street_oil_trees_x": [-12.0, -2.0, 9.2, 19.6, 29.8, 39.8, 49.8, 59.6, 82.8, 92.8, 102.8, 112.8, 122.8, 132.8, 144.0, 155.0],
        "front_royal_palms_xy": [[x, 1.7] for x in [24.0, 32.0, 40.5, 51.0, 99.0, 112.0, 121.0, 129.0]],
        "north_block_a_palms_xy": [[x, 44.3] for x in [28.0, 40.0, 52.0, 64.0, 86.0]],
        "west_pocket_park_trees_xy": [[2.8, y] for y in [16.0, 24.5, 33.0, 41.5]],
        "central_parking_trees_xy": [[20.5, 48.5], [20.5, 59.5]],
        "canteen_red_umbrellas_xy": [[142.0, 32.0], [149.5, 32.0], [156.5, 32.0], [145.5, 25.5], [154.0, 25.5]],
        "flagpoles_xy": [
            {"id": "flagpole_front_block_a", "xy": [65.5, 2.8], "height_m": 11.5},
            {"id": "flagpole_thth_courtyard", "xy": [34.0, 255.5], "height_m": 10.0},
        ],
        "hcmus_separation_fence_polyline_xy": [
            [5.2, 115.0],
            [5.8, 151.5],
            [39.0, 151.5],
            [39.0, 130.5],
            [27.0, 130.5],
            [26.2, 114.8],
            [5.2, 115.0],
        ],
        "specialPropsAndNooks": micro.get("specialPropsAndNooks", []),
    }

    cameras = [
        {
            "id": "Cam_01_Top_Ortho_Site",
            "type": "ORTHO",
            "location": [86.0, 134.0, 260.0],
            "target": [86.0, 134.0, 0.0],
            "ortho_scale": 305.0,
            "resolution": [1400, 1900],
            "render_file": "01_top_ortho_site.png",
        },
        {
            "id": "Cam_02_Iso_SW_Overview",
            "type": "PERSP",
            "location": [-115.0, -105.0, 165.0],
            "target": [78.0, 128.0, 12.0],
            "lens_mm": 35.0,
            "resolution": [1600, 1000],
            "render_file": "02_iso_southwest_overview.png",
        },
        {
            "id": "Cam_03_Zone12_ABC_Front",
            "type": "PERSP",
            "location": [168.0, -58.0, 56.0],
            "target": [86.0, 42.0, 10.0],
            "lens_mm": 34.0,
            "resolution": [1600, 1000],
            "render_file": "03_iso_southeast_abc_front.png",
        },
        {
            "id": "Cam_04_BlockA_South_Elevation",
            "type": "ORTHO",
            "location": [76.5, -90.0, 14.5],
            "target": [76.5, 25.0, 14.5],
            "ortho_scale": 152.0,
            "resolution": [1800, 680],
            "render_file": "04_block_a_front_elevation.png",
        },
        {
            "id": "Cam_05_Zone2_SanhB_Canteen",
            "type": "PERSP",
            "location": [30.0, 45.0, 21.0],
            "target": [108.0, 68.0, 6.0],
            "lens_mm": 26.0,
            "resolution": [1600, 1000],
            "render_file": "05_zone2_sanh_b_canteen.png",
        },
        {
            "id": "Cam_06_Zone4to6_North_Overview",
            "type": "PERSP",
            "location": [172.0, 88.0, 132.0],
            "target": [48.0, 182.0, 12.0],
            "lens_mm": 26.0,
            "resolution": [1600, 1000],
            "render_file": "06_zone4_to_6_north_overview.png",
        },
    ]

    return {
        "schemaVersion": "1.0.0-blender-handoff",
        "project": "HCMUE 280 An Duong Vuong — 1:1 Architectural Blueprint & 3D Handoff",
        "coordinateSystem": {
            "engineTarget": "Blender (Right-Handed, Z-Up, Metric)",
            "unitScale": "1.0 Blender Unit = 1.000 meter",
            "origin": "Southwest frontage corner at 280 An Duong Vuong fence (lat 10.7606554, lon 106.6816503)",
            "axes": {
                "+X": "Campus East along 280 An Duong Vuong frontage (0..141.23m frontage; -4.5..176.74m total)",
                "+Y": "Campus North into campus (0m at 280 ADV fence to 274.70m at Block I rear; -18.5..0m is sidewalk & 280 ADV street)",
                "+Z": "Vertical elevation above yard datum (0.0m ground; +0.45m Sanh B plinth; +4.15m Block A Lau 1; +40.2m Library G roof)",
            },
            "rotationDegCCWFromTrueEast": 22.32,
            "conversionFromGodot": {
                "X_blender": "X_godot",
                "Y_blender": "-Z_godot",
                "Z_blender": "Y_godot",
            },
            "conversionFromOSM": {
                "X_blender": "x_osm",
                "Y_blender": "y_osm",
                "Z_blender": "elevation_m",
            },
        },
        "siteCorrectionsApplied": [
            "No front rectangular lawns behind 280 ADV fence; full paved driveway/parking plaza with ONLY two curved quarter-circle planter beds flanking Block A Grand Stairs.",
            "Block A includes 4 true 3D curved volumes verified from satellite: West & East rounded end apses plus 2 protruding South semicircular glass stairwell bays.",
            "Block A Grand Stairs rise directly to Lau 1 Portico Deck (+4.15m) with solid masonry plinth beneath (no vehicle underpass).",
            "Block B Sanh B is fully open-sided walkable pilotis with +0.45m South marble plinth and two 5.0m ramps.",
            "Block C includes the iconic semicircular East blue-glass rotunda (true OSM polygon), curved SW corner glass bay, ground-floor open Canteen + red-umbrella patio, Link A-C skybridge, and B-C ribbed canopy walkway.",
            "Library Tower G is 11 stories (40.2m) with open overhanging dark-column glass base and the 1993 Baobab tree beside its West ramp.",
            "Buildings #9 and #10 are external HCMUS (DH KHTN) enclave buildings enclosed by chain-link separation fence.",
            "San M is painted vibrant blue (2025-2026) with a blue prefabricated shed on its East edge; THTH Colonial Red-Roof building is the 3-story middle wing between San M and Flag Courtyard; Block J is 5 stories; Block I is 3 stories.",
        ],
        "campusGeometry": micro["campusGeometry"],
        "streetContext": {
            "anDuongVuongStreet": {"xMin": -28.0, "xMax": 184.0, "yMin": -18.5, "yMax": -4.2},
            "anDuongVuongSidewalk": {"xMin": -28.0, "xMax": 184.0, "yMin": -4.2, "yMax": 0.0},
            "saigonCurbY": -4.2,
            "saigonCurbHeightM": 0.16,
            "nguyenVanCuStreet": {"xMin": 176.7, "xMax": 192.0, "yMin": 95.0, "yMax": 142.0},
            "westPocketPark": {"xMin": -0.35, "xMax": 6.1, "yMin": 14.0, "yMax": 45.0},
            "blockHNorthGrassStrip": {"xMin": 14.0, "xMax": 45.0, "yMin": 181.2, "yMax": 182.4},
        },
        "gates": gates_precise,
        "outdoorZones": micro["outdoorZones"],
        "internalPaths": micro["internalPaths"],
        "buildings": buildings_out,
        "auxiliaryStructures": auxiliary_structures,
        "landmarksAndTrees": landmarks_and_trees,
        "materials": MATERIALS,
        "neighbors": micro.get("neighbors", []),
        "transitions": micro.get("transitions", []),
        "cameras": cameras,
        "blindSpotsAndInferredDetails": [
            "Under Block A Grand Stairs: inferred as solid terracotta masonry plinth based on video elevation; no open underpass shown.",
            "Block A rear (North) ground bays: open terracotta colonnade inferred uniformly across North face.",
            "Block B outer North/East/West perimeter step height: South +0.45m plinth verified; North/East/West modeled flush with yard.",
            "Link A-C ground clearance: upper skybridge verified; ground-level support columns inferred at 4.0m clear height.",
            "Library Tower G rear/North facade & interior floor-plate partitions above L6: exterior massing and L1-L6 functions verified; rear window pattern inferred.",
            "North West Wing & Block K exact room numbering: 3F and 5F massing verified; room numbers follow standard K.101+ template.",
        ],
    }


def _svg_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _poly_points(pts: list[list[float]], tx, ty) -> str:
    return " ".join(f"{tx(p[0]):.1f},{ty(p[1]):.1f}" for p in pts)


def _arc_points(cx: float, cy: float, rx: float, ry: float, a0: float, a1: float, steps: int = 24) -> list[list[float]]:
    pts = []
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * (i / steps))
        pts.append([cx + rx * math.cos(t), cy + ry * math.sin(t)])
    return pts


def _curved_planter_polygon(pl: dict[str, Any]) -> list[list[float]]:
    cx, cy = pl["center_xy"]
    return [[cx, cy]] + _arc_points(cx, cy, pl["rx_m"], pl["ry_m"], pl["angle_start_deg"], pl["angle_end_deg"], 16)


def _svg_header(w: int, h: int, title: str, subtitle: str, include_hcmus_hatch: bool = False) -> list[str]:
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">']
    if include_hcmus_hatch:
        lines.extend([
            "<defs>",
            '  <pattern id="hcmusHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">',
            '    <rect width="8" height="8" fill="#FEF9C3"/>',
            '    <line x1="0" y1="0" x2="0" y2="8" stroke="#DC2626" stroke-width="1.6" stroke-opacity="0.55"/>',
            "  </pattern>",
            "</defs>",
        ])
    lines.extend([
        f'<rect width="{w}" height="{h}" fill="#0F172A"/>',
        f'<rect x="20" y="20" width="{w - 40}" height="{h - 40}" rx="8" fill="#F8FAFC" stroke="#1E293B" stroke-width="2"/>',
        f'<text x="45" y="58" font-family="DejaVu Sans, sans-serif" font-size="22" font-weight="bold" fill="#0F172A">{_svg_escape(title)}</text>',
        f'<text x="45" y="83" font-family="DejaVu Sans, sans-serif" font-size="12.5" fill="#475569">{_svg_escape(subtitle)}</text>',
    ])
    return lines


def _svg_grid(
    lines: list[str],
    tx,
    ty,
    x_vals: range,
    y_vals: range,
    x_clip: tuple[float, float],
    y_clip: tuple[float, float],
    x_lbl_y: float,
    y_lbl_x: float,
) -> None:
    for gx in x_vals:
        px = tx(gx)
        if x_clip[0] <= px <= x_clip[1]:
            lines.append(f'<line x1="{px:.1f}" y1="{y_clip[0]:.1f}" x2="{px:.1f}" y2="{y_clip[1]:.1f}" stroke="#CBD5E1" stroke-width="0.75" stroke-dasharray="3,3"/>')
            lines.append(f'<text x="{px:.1f}" y="{x_lbl_y:.1f}" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="10" fill="#475569">X={gx}</text>')
    for gy in y_vals:
        py = ty(gy)
        if y_clip[0] <= py <= y_clip[1]:
            lines.append(f'<line x1="{x_clip[0]:.1f}" y1="{py:.1f}" x2="{x_clip[1]:.1f}" y2="{py:.1f}" stroke="#CBD5E1" stroke-width="0.75" stroke-dasharray="3,3"/>')
            lines.append(f'<text x="{y_lbl_x:.1f}" y="{py + 3.5:.1f}" text-anchor="end" font-family="DejaVu Sans Mono, monospace" font-size="10" fill="#475569">Y={gy}</text>')


def _svg_badge(
    lines: list[str],
    x: float,
    y: float,
    text: str,
    subtext: str = "",
    font_size: float = 10.0,
    text_color: str = "#0F172A",
    bg_color: str = "#FFFFFF",
    border_color: str = "#94A3B8",
    rotate_deg: float = 0.0,
) -> None:
    char_w = font_size * 0.62
    max_len = max(len(text), len(subtext))
    bw = max(44.0, max_len * char_w + 12.0)
    bh = (font_size * 2.55 + 6.0) if subtext else (font_size * 1.45 + 6.0)
    transform = f' transform="rotate({rotate_deg:.1f} {x:.1f} {y:.1f})"' if abs(rotate_deg) > 0.1 else ""
    lines.append(f"<g{transform}>")
    lines.append(
        f'  <rect x="{x - bw * 0.5:.1f}" y="{y - bh * 0.5:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
        f'rx="3.5" fill="{bg_color}" fill-opacity="0.93" stroke="{border_color}" stroke-width="0.9"/>'
    )
    if subtext:
        lines.append(
            f'  <text x="{x:.1f}" y="{y - 2.0:.1f}" text-anchor="middle" font-family="DejaVu Sans, sans-serif" '
            f'font-size="{font_size:.1f}" font-weight="bold" fill="{text_color}">{_svg_escape(text)}</text>'
        )
        lines.append(
            f'  <text x="{x:.1f}" y="{y + font_size * 1.05:.1f}" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" '
            f'font-size="{max(8.0, font_size - 1.5):.1f}" fill="#334155">{_svg_escape(subtext)}</text>'
        )
    else:
        lines.append(
            f'  <text x="{x:.1f}" y="{y + font_size * 0.35:.1f}" text-anchor="middle" font-family="DejaVu Sans, sans-serif" '
            f'font-size="{font_size:.1f}" font-weight="bold" fill="{text_color}">{_svg_escape(text)}</text>'
        )
    lines.append("</g>")


def _zone_fill(b: dict[str, Any]) -> tuple[str, str]:
    bid = b["id"]
    if b.get("owner") == "HCMUS":
        return ("url(#hcmusHatch)", "#B45309")
    if bid == "bldg_thth_colonial_mid":
        return ("#FDE047", "#991B1B")
    if bid == "bldg_block_a":
        return ("#E2E8F0", "#7C2D12")
    if bid == "bldg_block_c":
        return ("#BAE6FD", "#0369A1")
    if bid == "bldg_library_g":
        return ("#DBEAFE", "#1D4ED8")
    if b.get("category") == "sports":
        return ("#A7F3D0", "#065F46")
    if b.get("category") == "highschool":
        return ("#FEF9C3", "#854D0E")
    return ("#F1F5F9", "#334155")


def write_svg_01_master_site(spec: dict[str, Any]) -> None:
    w, h = 1580, 2060
    scale = 6.1
    ox, oy = 148.0, 1885.0
    tx = lambda x: ox + x * scale
    ty = lambda y: oy - y * scale

    lines = _svg_header(
        w,
        h,
        "HCMUE 280 AN DUONG VUONG — 1:1 MASTER ARCHITECTURAL SITE PLAN (BLENDER Z-UP METERS)",
        "Area: 30,595.4 m2 (3.06 ha) | X in [-4.5, 176.7] m, Y in [0.0, 274.7] m | Origin (0,0,0) = SW 280 ADV Fence | True North = +22.32 deg CCW from +Y",
        include_hcmus_hatch=True,
    )
    _svg_grid(lines, tx, ty, range(-20, 200, 20), range(0, 290, 20), (80.0, 1295.0), (110.0, ty(-20)), ty(-24), 74.0)

    lines.append(f'<rect x="{tx(-18):.1f}" y="{ty(-4.2):.1f}" width="{205 * scale:.1f}" height="{14.3 * scale:.1f}" fill="#334155" opacity="0.85"/>')
    lines.append(f'<rect x="{tx(-18):.1f}" y="{ty(0.0):.1f}" width="{205 * scale:.1f}" height="{4.2 * scale:.1f}" fill="#CBD5E1"/>')
    lines.append(f'<text x="{tx(75):.1f}" y="{ty(-11.5):.1f}" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="15" font-weight="bold" fill="#F8FAFC">DUONG AN DUONG VUONG (280 ADV FRONTAGE, Y = 0.0m)</text>')
    lines.append(f'<rect x="{tx(176.7):.1f}" y="{ty(140):.1f}" width="{13 * scale:.1f}" height="{45 * scale:.1f}" fill="#334155" opacity="0.85"/>')
    lines.append(f'<text x="{tx(183.2):.1f}" y="{ty(118):.1f}" text-anchor="middle" transform="rotate(-90 {tx(183.2):.1f} {ty(118):.1f})" font-family="DejaVu Sans, sans-serif" font-size="12" font-weight="bold" fill="#F8FAFC">221 NGUYEN VAN CU</text>')

    lines.append(f'<polygon points="{_poly_points(spec["campusGeometry"]["boundaryPolygonM"], tx, ty)}" fill="#E2E8F0" fill-opacity="0.55" stroke="#0F172A" stroke-width="2.5"/>')

    zone_colors = {"parking": "#CBD5E1", "canteen": "#FED7AA", "courtyard": "#E2E8F0", "sports_blue": "#3B82F6"}
    zone_label_overrides = {
        "parking_central_west": (56.0, 54.0, "CENTRAL PARKING"),
        "parking_west_lane": (9.5, 76.0, "WEST LANE"),
        "canteen_patio": (149.5, 25.5, "CANTEEN PATIO"),
        "library_car_plaza": (44.0, 155.8, "LIBRARY PLAZA"),
        "san_m_blue_court": (25.5, 207.0, "SAN M BLUE COURT"),
        "thth_flag_courtyard": (34.0, 255.5, "THTH FLAG YARD"),
    }
    for oz in spec["outdoorZones"]:
        fill = zone_colors.get(oz["type"], "#E2E8F0")
        op = "0.80" if oz["type"] == "sports_blue" else "0.65"
        lines.append(
            f'<rect x="{tx(oz["x"]):.1f}" y="{ty(oz["y"] + oz["h"]):.1f}" '
            f'width="{oz["w"] * scale:.1f}" height="{oz["h"] * scale:.1f}" '
            f'fill="{fill}" fill-opacity="{op}" stroke="#64748B" stroke-width="1" stroke-dasharray="3,2"/>'
        )
        lx_z, ly_z, ltxt = zone_label_overrides.get(oz["id"], (oz["x"] + oz["w"] * 0.5, oz["y"] + oz["h"] * 0.5, oz["id"].upper()))
        rot = -90.0 if oz["id"] == "parking_west_lane" else 0.0
        _svg_badge(lines, tx(lx_z), ty(ly_z), ltxt, font_size=9.0, text_color="#1E3A8A" if oz["type"] == "sports_blue" else "#334155", rotate_deg=rot)

    lines.append(f'<rect x="{tx(-0.35):.1f}" y="{ty(45.0):.1f}" width="{6.45 * scale:.1f}" height="{31.0 * scale:.1f}" fill="#86EFAC" stroke="#15803D" stroke-width="1"/>')
    lines.append(f'<rect x="{tx(10.0):.1f}" y="{ty(180.8):.1f}" width="{44.0 * scale:.1f}" height="{3.0 * scale:.1f}" fill="#86EFAC" stroke="#15803D" stroke-width="1"/>')
    for pl in BUILDING_SPECS["bldg_block_a"]["curved_front_planters"]:
        lines.append(f'<polygon points="{_poly_points(_curved_planter_polygon(pl), tx, ty)}" fill="#4ADE80" stroke="#166534" stroke-width="1.3"/>')

    for p in spec["internalPaths"]:
        lines.append(f'<polyline points="{_poly_points(p["polylineM"], tx, ty)}" fill="none" stroke="#64748B" stroke-width="5.0" stroke-linecap="round" stroke-linejoin="round" opacity="0.45"/>')

    for b in spec["buildings"]:
        fill, stroke = _zone_fill(b)
        lines.append(f'<polygon points="{_poly_points(b["polygonXY_m"], tx, ty)}" fill="{fill}" stroke="{stroke}" stroke-width="2.0"/>')
        if b["id"] == "bldg_block_a":
            for cv in b["curved_volumes"]:
                pts = _arc_points(cv["center_xy"][0], cv["center_xy"][1], cv["rx_m"], cv["ry_m"], cv["angle_start_deg"], cv["angle_end_deg"], 18)
                lines.append(f'<polygon points="{_poly_points(pts, tx, ty)}" fill="{"#7DD3FC" if "glass" in cv["id"] else "#CBD5E1"}" stroke="#7C2D12" stroke-width="1.5"/>')
            lines.append(f'<rect x="{tx(68.0):.1f}" y="{ty(16.3):.1f}" width="{17.0 * scale:.1f}" height="{8.5 * scale:.1f}" fill="#FCA5A5" stroke="#991B1B" stroke-width="1.4"/>')
        bb = b["bboxBlenderM"]
        short_lbl = BUILDING_SHORT_LABELS[b["id"]]
        dim_lbl = f'{bb["widthM"]:.0f}x{bb["depthM"]:.0f}m | H={bb["heightM"]:.1f}m'
        rot = -90.0 if b["id"] in VERTICAL_LABEL_BUILDINGS else 0.0
        cx_lbl, cy_lbl = bb["cx"], bb["cy"]
        if b["id"] == "bldg_gate2_bookshop":
            cx_lbl, cy_lbl = 6.2, 6.8
        _svg_badge(lines, tx(cx_lbl), ty(cy_lbl), short_lbl, dim_lbl, font_size=9.2, border_color=stroke, rotate_deg=rot)

    for aux in spec["auxiliaryStructures"]:
        if "polygonXY_m" in aux:
            lines.append(f'<polygon points="{_poly_points(aux["polygonXY_m"], tx, ty)}" fill="#E2E8F0" stroke="#475569" stroke-width="1.3"/>')
        else:
            cx, cy = aux["center_xy"]
            sx_a, sy_a, _ = aux["size_xyz"]
            col = "#38BDF8" if "shed" in aux["id"] or "canopy" in aux["id"] else "#FCA5A5" if "canteen" in aux["id"] else "#CBD5E1"
            lines.append(f'<rect x="{tx(cx - sx_a * 0.5):.1f}" y="{ty(cy + sy_a * 0.5):.1f}" width="{sx_a * scale:.1f}" height="{sy_a * scale:.1f}" fill="{col}" fill-opacity="0.75" stroke="#1E293B" stroke-width="1.2"/>')

    fence_pts = spec["landmarksAndTrees"]["hcmus_separation_fence_polyline_xy"]
    lines.append(f'<polyline points="{_poly_points(fence_pts, tx, ty)}" fill="none" stroke="#DC2626" stroke-width="2.2" stroke-dasharray="6,3"/>')

    bao = spec["landmarksAndTrees"]["baobab_tree"]
    bx_b, by_b = bao["center_xy"]
    lines.append(f'<circle cx="{tx(bx_b):.1f}" cy="{ty(by_b):.1f}" r="{bao["canopy_radius_m"] * scale * 0.55:.1f}" fill="#15803D" fill-opacity="0.88" stroke="#052E16" stroke-width="1.6"/>')
    lines.append(f'<line x1="{tx(bx_b):.1f}" y1="{ty(by_b):.1f}" x2="{tx(42.5):.1f}" y2="{ty(121.0):.1f}" stroke="#14532D" stroke-width="1.4"/>')
    _svg_badge(lines, tx(38.0), ty(120.5), "BAOBAB (1993)", font_size=9.0, text_color="#14532D", border_color="#15803D")

    for g in spec["gates"]:
        gx, gy = g["center_xy"]
        lines.append(f'<circle cx="{tx(gx):.1f}" cy="{ty(gy):.1f}" r="6.5" fill="#EF4444" stroke="#FFFFFF" stroke-width="2"/>')
        if g["id"] == "gate_3_nvc":
            _svg_badge(lines, tx(162.5), ty(108.5), g["code"], font_size=9.5, text_color="#B91C1C", border_color="#EF4444")
        else:
            _svg_badge(lines, tx(gx), ty(-3.4), g["code"], font_size=9.5, text_color="#B91C1C", border_color="#EF4444")

    lx, ly = 1170, 140
    lines.extend([
        f'<rect x="{lx}" y="{ly}" width="370" height="750" rx="6" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.5"/>',
        f'<text x="{lx + 16}" y="{ly + 28}" font-family="DejaVu Sans, sans-serif" font-size="15" font-weight="bold" fill="#0F172A">BLENDER HANDOFF LEGEND</text>',
        f'<text x="{lx + 16}" y="{ly + 50}" font-family="DejaVu Sans Mono, monospace" font-size="11" fill="#334155">1.0 BU = 1.000 m | Z-Up RH</text>',
        f'<text x="{lx + 16}" y="{ly + 68}" font-family="DejaVu Sans Mono, monospace" font-size="11" fill="#334155">X: East | Y: North | Z: Up</text>',
    ])
    legend_items = [
        ("#E2E8F0", "#7C2D12", "Block A (6F, 27.2m, 4 curved bays)"),
        ("#F1F5F9", "#334155", "Block B (7F, 26.8m, Open Sanh B)"),
        ("#BAE6FD", "#0369A1", "Block C (11F, 39.5m, Curved Glass)"),
        ("#DBEAFE", "#1D4ED8", "Library G (11F, 40.2m, Open Base)"),
        ("#A7F3D0", "#065F46", "Gym TDTT (2F, 10.5m, Green Steel)"),
        ("#FDE047", "#991B1B", "THTH Colonial (3F, 12.5m, Red Tile)"),
        ("#FEF9C3", "#854D0E", "THTH Block J (5F) & Block I (3F)"),
        ("url(#hcmusHatch)", "#DC2626", "HCMUS Neighbor Enclave (Fenced)"),
        ("#3B82F6", "#1D4ED8", "San M Blue Sports Court (2025-26)"),
        ("#4ADE80", "#166534", "Verified Grass / Curved Planters"),
    ]
    for idx, (fcol, scol, label) in enumerate(legend_items):
        ry = ly + 92 + idx * 30
        lines.append(f'<rect x="{lx + 16}" y="{ry}" width="24" height="16" fill="{fcol}" stroke="{scol}" stroke-width="1.5"/>')
        lines.append(f'<text x="{lx + 50}" y="{ry + 13}" font-family="DejaVu Sans, sans-serif" font-size="11.5" fill="#1E293B">{_svg_escape(label)}</text>')

    zones_summary = [
        "ZONE 1: 280 ADV, Gate 1 & 2, Block A",
        "ZONE 2: Parking, Sanh B, Block C, A-C",
        "ZONE 3: Gym TDTT & Gate 221 NVC",
        "ZONE 4: Tower G, Baobab, Hall D, HCMUS",
        "ZONE 5: Block H, San M Blue, Block K",
        "ZONE 6: THTH Colonial, Block J & I",
    ]
    lines.append(f'<text x="{lx + 16}" y="{ly + 420}" font-family="DejaVu Sans, sans-serif" font-size="13" font-weight="bold" fill="#0F172A">6 CAMPUS ZONES (COLLECTIONS)</text>')
    for i, zt in enumerate(zones_summary):
        lines.append(f'<text x="{lx + 16}" y="{ly + 444 + i * 22}" font-family="DejaVu Sans Mono, monospace" font-size="10.5" fill="#334155">{_svg_escape(zt)}</text>')

    nx, ny = lx + 210, ly + 640
    lines.extend([
        f'<circle cx="{nx}" cy="{ny}" r="38" fill="#F8FAFC" stroke="#334155" stroke-width="1.5"/>',
        f'<line x1="{nx}" y1="{ny + 28}" x2="{nx}" y2="{ny - 28}" stroke="#0F172A" stroke-width="2.5"/>',
        f'<polygon points="{nx},{ny - 34} {nx - 6},{ny - 20} {nx + 6},{ny - 20}" fill="#0F172A"/>',
        f'<text x="{nx}" y="{ny - 44}" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="11" font-weight="bold" fill="#0F172A">+Y CAMPUS NORTH</text>',
        f'<line x1="{nx}" y1="{ny}" x2="{nx - 13:.1f}" y2="{ny - 30:.1f}" stroke="#DC2626" stroke-width="1.8" stroke-dasharray="3,2"/>',
        f'<text x="{nx - 50}" y="{ny - 18}" text-anchor="end" font-family="DejaVu Sans, sans-serif" font-size="10.5" font-weight="bold" fill="#DC2626">True N (+22.3°)</text>',
        f'<rect x="{lx + 24}" y="{ly + 716}" width="{50 * scale:.1f}" height="8" fill="#0F172A"/>',
        f'<rect x="{lx + 24}" y="{ly + 716}" width="{25 * scale:.1f}" height="8" fill="#94A3B8"/>',
        f'<text x="{lx + 24}" y="{ly + 709}" font-family="DejaVu Sans Mono, monospace" font-size="10" fill="#0F172A">0m</text>',
        f'<text x="{lx + 24 + 25 * scale:.1f}" y="{ly + 709}" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="10" fill="#0F172A">25m</text>',
        f'<text x="{lx + 24 + 50 * scale:.1f}" y="{ly + 709}" text-anchor="end" font-family="DejaVu Sans Mono, monospace" font-size="10" fill="#0F172A">50m</text>',
    ])

    lines.append("</svg>")
    (BLUEPRINTS_DIR / "01_master_site_plan_1to1.svg").write_text("\n".join(lines), encoding="utf-8")


def write_svg_02_zone12_detail(spec: dict[str, Any]) -> None:
    w, h = 1900, 1280
    scale = 9.5
    ox, oy = 165.0, 1060.0
    tx = lambda x: ox + x * scale
    ty = lambda y: oy - y * scale

    lines = _svg_header(
        w,
        h,
        "ZONE 1 & ZONE 2 DETAILED ARCHITECTURAL PLAN (GROUND COLONNADES, CURVED BAYS, STAIRS & SANH B)",
        "Extent: X in [-10, 170] m, Y in [-12, 104] m | Column grids, Block A curved apses & glass bays, Grand Stairs (+4.15m), Sanh B +0.45m plinth & ramps, Block C Canteen & rotunda",
    )
    _svg_grid(lines, tx, ty, range(-10, 175, 10), range(-10, 110, 10), (65.0, 1850.0), (100.0, ty(-12)), ty(-15), 60.0)

    lines.append(f'<rect x="{tx(-10):.1f}" y="{ty(-4.2):.1f}" width="{180 * scale:.1f}" height="{7.8 * scale:.1f}" fill="#334155" opacity="0.82"/>')
    lines.append(f'<rect x="{tx(-10):.1f}" y="{ty(0.0):.1f}" width="{180 * scale:.1f}" height="{4.2 * scale:.1f}" fill="#CBD5E1"/>')
    lines.append(f'<rect x="{tx(0.0):.1f}" y="{ty(102.0):.1f}" width="{166 * scale:.1f}" height="{102.0 * scale:.1f}" fill="#E2E8F0" fill-opacity="0.5"/>')

    lines.append(f'<rect x="{tx(-0.35):.1f}" y="{ty(45.0):.1f}" width="{6.45 * scale:.1f}" height="{31.0 * scale:.1f}" fill="#86EFAC" stroke="#15803D" stroke-width="1.3"/>')
    _svg_badge(lines, tx(2.9), ty(29.5), "WEST POCKET PARK", font_size=9.0, text_color="#166534", border_color="#15803D", rotate_deg=-90.0)

    lines.append(f'<rect x="{tx(137.0):.1f}" y="{ty(43.4):.1f}" width="{24.0 * scale:.1f}" height="{22.4 * scale:.1f}" fill="#FED7AA" stroke="#C2410C" stroke-width="1.2"/>')
    for ux, uy in spec["landmarksAndTrees"]["canteen_red_umbrellas_xy"]:
        lines.append(f'<circle cx="{tx(ux):.1f}" cy="{ty(uy):.1f}" r="11" fill="#EF4444" fill-opacity="0.85" stroke="#7F1D1D" stroke-width="1.2"/>')
    lines.append(f'<rect x="{tx(141.5):.1f}" y="{ty(40.1):.1f}" width="{2.0 * scale:.1f}" height="{1.2 * scale:.1f}" fill="#F59E0B" stroke="#78350F" stroke-width="1.2"/>')
    _svg_badge(lines, tx(149.2), ty(21.8), "SAN NHA C PATIO", "KEBAB + 5 UMBRELLAS + CAT", font_size=9.2, text_color="#9A3412", border_color="#C2410C")

    lines.append(f'<rect x="{tx(21.0):.1f}" y="{ty(40.5):.1f}" width="{111.0 * scale:.1f}" height="{21.8 * scale:.1f}" fill="#F1F5F9" stroke="#7C2D12" stroke-width="2"/>')
    lines.append(f'<rect x="{tx(21.0):.1f}" y="{ty(34.6):.1f}" width="{29.5 * scale:.1f}" height="{10.0 * scale:.1f}" fill="#BBF7D0" stroke="#15803D" stroke-width="1.2"/>')
    lines.append(f'<rect x="{tx(88.0):.1f}" y="{ty(34.6):.1f}" width="{30.0 * scale:.1f}" height="{10.0 * scale:.1f}" fill="#BBF7D0" stroke="#15803D" stroke-width="1.2"/>')
    lines.append(f'<rect x="{tx(66.5):.1f}" y="{ty(26.8):.1f}" width="{20.0 * scale:.1f}" height="{10.42 * scale:.1f}" fill="#FDBA74" stroke="#9A3412" stroke-width="1.4"/>')
    lines.append(f'<circle cx="{tx(76.5):.1f}" cy="{ty(25.2):.1f}" r="{3.2 * scale:.1f}" fill="none" stroke="#B45309" stroke-width="1.8" stroke-dasharray="4,2"/>')
    _svg_badge(lines, tx(76.5), ty(25.2), "SANH A (L1 +4.15m)", "COMPASS LOBBY", font_size=9.2, text_color="#7C2D12", border_color="#B45309")
    _svg_badge(lines, tx(35.8), ty(29.6), "WEST CORE", "DOAN-HOI P.001", font_size=9.2, text_color="#14532D", border_color="#15803D")
    _svg_badge(lines, tx(103.0), ty(29.6), "EAST CORE", "IT CENTER / AGRIBANK", font_size=9.2, text_color="#14532D", border_color="#15803D")

    for cv in BUILDING_SPECS["bldg_block_a"]["curved_volumes"]:
        pts = _arc_points(cv["center_xy"][0], cv["center_xy"][1], cv["rx_m"], cv["ry_m"], cv["angle_start_deg"], cv["angle_end_deg"], 20)
        lines.append(f'<polygon points="{_poly_points(pts, tx, ty)}" fill="{"#7DD3FC" if "glass" in cv["id"] else "#FED7AA"}" stroke="#7C2D12" stroke-width="1.8"/>')
    for pl in BUILDING_SPECS["bldg_block_a"]["curved_front_planters"]:
        lines.append(f'<polygon points="{_poly_points(_curved_planter_polygon(pl), tx, ty)}" fill="#4ADE80" stroke="#166534" stroke-width="1.5"/>')

    lines.append(f'<rect x="{tx(68.0):.1f}" y="{ty(16.3):.1f}" width="{17.0 * scale:.1f}" height="{8.5 * scale:.1f}" fill="#FEF3C7" stroke="#991B1B" stroke-width="1.6"/>')
    for r_off in (-5.8, -1.9, 1.9, 5.8):
        lines.append(f'<rect x="{tx(76.5 + r_off - 0.8):.1f}" y="{ty(16.2):.1f}" width="{1.6 * scale:.1f}" height="{8.3 * scale:.1f}" fill="#DC2626" opacity="0.65"/>')
    _svg_badge(lines, tx(76.5), ty(5.3), "GRAND STAIRS -> L1 (+4.15m)", font_size=9.5, text_color="#7F1D1D", border_color="#991B1B")

    for cx_col in BUILDING_SPECS["bldg_block_a"]["portico_columns_x"]:
        lines.append(f'<circle cx="{tx(cx_col):.1f}" cy="{ty(16.8):.1f}" r="{0.56 * scale:.1f}" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.5"/>')
    for i in range(16):
        px = 21.5 + i * ((131.5 - 21.5) / 15.0)
        lines.append(f'<rect x="{tx(px - 0.35):.1f}" y="{ty(40.5):.1f}" width="{0.7 * scale:.1f}" height="{0.7 * scale:.1f}" fill="#C2410C"/>')
    for sx_p in BUILDING_SPECS["bldg_block_a"]["ground_south_pillars_x"]:
        lines.append(f'<rect x="{tx(sx_p - 0.35):.1f}" y="{ty(19.4):.1f}" width="{0.7 * scale:.1f}" height="{0.7 * scale:.1f}" fill="#C2410C"/>')

    for b in spec["buildings"]:
        if b["id"] in ("bldg_gate2_bookshop", "bldg_block_b", "bldg_block_c", "bldg_link_a_c"):
            fill, stroke = _zone_fill(b)
            lines.append(f'<polygon points="{_poly_points(b["polygonXY_m"], tx, ty)}" fill="{fill}" fill-opacity="0.88" stroke="{stroke}" stroke-width="2.0"/>')
    _svg_badge(lines, tx(5.7), ty(6.3), "BOOKSHOP", "GUARD BOOTH", font_size=8.8, border_color="#334155")
    _svg_badge(lines, tx(117.2), ty(38.8), "LINK A-C", "Z=4..7.8m", font_size=8.8, border_color="#334155")

    flc = next(a for a in spec["auxiliaryStructures"] if a["id"] == "bldg_flc_branch1")
    lines.append(f'<polygon points="{_poly_points(flc["polygonXY_m"], tx, ty)}" fill="#E0F2FE" stroke="#0369A1" stroke-width="1.6"/>')
    _svg_badge(lines, tx(144.0), ty(7.2), "FLC CN1", "4.2m", font_size=9.5, text_color="#0369A1", border_color="#0369A1")

    lines.append(f'<rect x="{tx(43.0):.1f}" y="{ty(66.9):.1f}" width="{58.0 * scale:.1f}" height="{2.8 * scale:.1f}" fill="#FDE68A" stroke="#B45309" stroke-width="1.5"/>')
    for rx in (58.0, 81.6):
        lines.append(f'<rect x="{tx(rx - 2.5):.1f}" y="{ty(64.1):.1f}" width="{5.0 * scale:.1f}" height="{1.4 * scale:.1f}" fill="#F59E0B" stroke="#78350F" stroke-width="1.3"/>')
    lines.append(f'<rect x="{tx(74.6):.1f}" y="{ty(90.6):.1f}" width="{14.0 * scale:.1f}" height="{10.0 * scale:.1f}" fill="#CBD5E1" stroke="#334155" stroke-width="1.5"/>')
    for rx in (-39, -29, -19, -9, 9, 19, 29, 39):
        for ry in (74.6, 83.1, 92.1):
            lines.append(f'<rect x="{tx(81.6 + rx - 0.36):.1f}" y="{ty(ry + 0.36):.1f}" width="{0.72 * scale:.1f}" height="{0.72 * scale:.1f}" fill="#1E293B"/>')
    _svg_badge(lines, tx(81.6), ty(85.6), "BLOCK B — SANH B OPEN PILOTIS", "7F | H=26.8m", font_size=10.0, border_color="#334155")
    _svg_badge(lines, tx(72.0), ty(65.5), "SANH B MARBLE PLINTH (+0.45m) + 2 RAMPS", font_size=9.0, text_color="#92400E", border_color="#B45309")

    lines.append(f'<rect x="{tx(115.5):.1f}" y="{ty(61.5):.1f}" width="{32.0 * scale:.1f}" height="{9.6 * scale:.1f}" fill="#BBF7D0" stroke="#0369A1" stroke-width="1.4"/>')
    _svg_badge(lines, tx(131.5), ty(56.7), "BLOCK C — CANTEEN + 11F GLASS TOWER", "H=39.5m", font_size=9.5, text_color="#0C4A6E", border_color="#0369A1")
    _svg_badge(lines, tx(156.2), ty(55.0), "ROTUNDA", font_size=8.5, text_color="#0369A1", border_color="#0369A1", rotate_deg=-90.0)

    lines.append(f'<rect x="{tx(113.8):.1f}" y="{ty(76.4):.1f}" width="{10.4 * scale:.1f}" height="{9.5 * scale:.1f}" fill="#38BDF8" fill-opacity="0.35" stroke="#0284C7" stroke-width="1.8" stroke-dasharray="5,3"/>')
    _svg_badge(lines, tx(119.0), ty(71.7), "B-C SKYBRIDGE", "L3-L4", font_size=8.5, text_color="#0369A1", border_color="#0284C7")
    lines.append(f'<rect x="{tx(130.5):.1f}" y="{ty(74.6):.1f}" width="{12.0 * scale:.1f}" height="{6.2 * scale:.1f}" fill="#E0F2FE" fill-opacity="0.7" stroke="#0284C7" stroke-width="1.4"/>')
    _svg_badge(lines, tx(136.5), ty(71.5), "B-C CANOPY", "Z=3.6m", font_size=8.5, text_color="#0369A1", border_color="#0284C7")

    _svg_badge(lines, tx(58.0), ty(53.5), "CENTRAL OPEN-AIR PARKING LOT (90m x 26m — NO ROOF)", font_size=11.0, text_color="#334155")
    lines.append(f'<rect x="{tx(10.2):.1f}" y="{ty(49.8):.1f}" width="{5.5 * scale:.1f}" height="{3.6 * scale:.1f}" fill="#0284C7" stroke="#0F172A" stroke-width="1.4"/>')
    _svg_badge(lines, tx(13.0), ty(52.3), "CARD BOOTH", font_size=8.8, text_color="#0369A1", border_color="#0284C7")

    for g in spec["gates"][:2]:
        gx, _ = g["center_xy"]
        lines.append(f'<line x1="{tx(gx - g["clear_width_m"] * 0.5):.1f}" y1="{ty(0):.1f}" x2="{tx(gx + g["clear_width_m"] * 0.5):.1f}" y2="{ty(0):.1f}" stroke="#EF4444" stroke-width="5"/>')
        _svg_badge(lines, tx(gx), ty(-2.8), f'{g["code"]} ({g["clear_width_m"]:.0f}m)', font_size=9.5, text_color="#B91C1C", border_color="#EF4444")

    lines.append("</svg>")
    (BLUEPRINTS_DIR / "02_zone1_zone2_architectural_plan.svg").write_text("\n".join(lines), encoding="utf-8")


def write_svg_03_elevations(spec: dict[str, Any]) -> None:
    w, h = 1900, 1180
    lines = _svg_header(
        w,
        h,
        "HCMUE ARCHITECTURAL ELEVATIONS & LONGITUDINAL SECTION (1:1 METRIC HEIGHTS)",
        "Top: South Front Elevation along 280 An Duong Vuong | Bottom: North-South Longitudinal Section from Y=0m to Y=274.7m",
    )
    bmap = {b["id"]: b["bboxBlenderM"] for b in spec["buildings"]}

    sx, sz = 10.0, 9.4
    ox1, oz1 = 120.0, 520.0
    tx1 = lambda x: ox1 + x * sx
    tz1 = lambda z: oz1 - z * sz

    lines.append('<text x="45" y="108" font-family="DejaVu Sans, sans-serif" font-size="14.5" font-weight="bold" fill="#1E293B">A. SOUTH FRONT ELEVATION (VIEWING NORTH FROM 280 AN DUONG VUONG)</text>')
    for gz in range(0, 45, 5):
        py = tz1(gz)
        lines.append(f'<line x1="95" y1="{py:.1f}" x2="1820" y2="{py:.1f}" stroke="#CBD5E1" stroke-width="0.8" stroke-dasharray="4,3"/>')
        ly_off = -4.0 if gz == 0 else 4.0
        lines.append(f'<text x="88" y="{py + ly_off:.1f}" text-anchor="end" font-family="DejaVu Sans Mono, monospace" font-size="10.5" fill="#475569">+{gz}m</text>')

    bg = bmap["bldg_library_g"]
    bc = bmap["bldg_block_c"]
    ba = bmap["bldg_block_a"]
    lines.append(f'<rect x="{tx1(bg["xMin"]):.1f}" y="{tz1(bg["heightM"]):.1f}" width="{bg["widthM"] * sx:.1f}" height="{bg["heightM"] * sz:.1f}" fill="#DBEAFE" fill-opacity="0.55" stroke="#1D4ED8" stroke-width="1.3" stroke-dasharray="5,3"/>')
    _svg_badge(lines, tx1(bg["cx"]), tz1(bg["heightM"] + 2.2), f'LIBRARY G (+{bg["heightM"]:.1f}m, BG)', font_size=9.5, text_color="#1D4ED8", border_color="#1D4ED8")

    lines.append(f'<rect x="{tx1(bc["xMin"]):.1f}" y="{tz1(bc["heightM"]):.1f}" width="{bc["widthM"] * sx:.1f}" height="{bc["heightM"] * sz:.1f}" fill="#BAE6FD" fill-opacity="0.65" stroke="#0369A1" stroke-width="1.5" stroke-dasharray="5,3"/>')
    _svg_badge(lines, tx1(bc["cx"]), tz1(bc["heightM"] + 2.2), f'BLOCK C GLASS TOWER (+{bc["heightM"]:.1f}m, BG)', font_size=9.5, text_color="#0369A1", border_color="#0369A1")

    lines.append(f'<rect x="{tx1(ba["xMin"]):.1f}" y="{tz1(4.15):.1f}" width="{ba["widthM"] * sx:.1f}" height="{4.15 * sz:.1f}" fill="#D97757" stroke="#7C2D12" stroke-width="1.6"/>')
    lines.append(f'<rect x="{tx1(ba["xMin"]):.1f}" y="{tz1(21.70):.1f}" width="{ba["widthM"] * sx:.1f}" height="{17.55 * sz:.1f}" fill="#F8FAFC" stroke="#334155" stroke-width="1.8"/>')
    lines.append(f'<polygon points="{tx1(17.8):.1f},{tz1(21.70):.1f} {tx1(19.5):.1f},{tz1(25.90):.1f} {tx1(133.5):.1f},{tz1(25.90):.1f} {tx1(135.2):.1f},{tz1(21.70):.1f}" fill="#334155" stroke="#0F172A" stroke-width="1.6"/>')
    lines.append(f'<polygon points="{tx1(62.5):.1f},{tz1(21.70):.1f} {tx1(64.5):.1f},{tz1(27.20):.1f} {tx1(88.5):.1f},{tz1(27.20):.1f} {tx1(90.5):.1f},{tz1(21.70):.1f}" fill="#1E293B" stroke="#0F172A" stroke-width="1.8"/>')
    for bx in (36.15, 116.85):
        lines.append(f'<rect x="{tx1(bx - 3.35):.1f}" y="{tz1(21.70):.1f}" width="{6.70 * sx:.1f}" height="{17.55 * sz:.1f}" fill="#38BDF8" fill-opacity="0.72" stroke="#0369A1" stroke-width="1.6"/>')
        lines.append(f'<rect x="{tx1(bx - 3.15):.1f}" y="{tz1(24.40):.1f}" width="{6.30 * sx:.1f}" height="{2.70 * sz:.1f}" fill="#334155" stroke="#0F172A" stroke-width="1.4"/>')
    for cx_col in (64.6, 68.4, 72.2, 80.8, 84.6, 88.4):
        lines.append(f'<rect x="{tx1(cx_col - 0.55):.1f}" y="{tz1(18.35):.1f}" width="{1.10 * sx:.1f}" height="{14.20 * sz:.1f}" fill="#FFFFFF" stroke="#475569" stroke-width="1.3"/>')
    lines.append(f'<rect x="{tx1(68.0):.1f}" y="{tz1(4.15):.1f}" width="{17.0 * sx:.1f}" height="{4.15 * sz:.1f}" fill="#FCA5A5" stroke="#991B1B" stroke-width="1.5"/>')
    lines.append(f'<rect x="{tx1(0.4):.1f}" y="{tz1(4.27):.1f}" width="{10.6 * sx:.1f}" height="{4.27 * sz:.1f}" fill="#F1F5F9" stroke="#334155" stroke-width="1.5"/>')
    lines.append(f'<rect x="{tx1(137.0):.1f}" y="{tz1(4.20):.1f}" width="{14.0 * sx:.1f}" height="{4.20 * sz:.1f}" fill="#E0F2FE" stroke="#0369A1" stroke-width="1.5"/>')
    lines.append(f'<line x1="80" y1="{oz1:.1f}" x2="1830" y2="{oz1:.1f}" stroke="#0F172A" stroke-width="2.5"/>')
    _svg_badge(lines, tx1(76.5), tz1(29.8), "BLOCK A CENTRAL MANSARD CAP (+27.2m) | WINGS (+25.9m) | L1 (+4.15m)", font_size=10.0, border_color="#7C2D12")
    _svg_badge(lines, tx1(5.7), tz1(6.8), "BOOKSHOP (+4.3m)", font_size=8.8, border_color="#334155")
    _svg_badge(lines, tx1(144.0), tz1(6.8), "FLC CN1 (+4.2m)", font_size=8.8, text_color="#0369A1", border_color="#0369A1")

    sy2, sz2 = 5.85, 8.8
    oy2, oz2 = 145.0, 1060.0
    ty2 = lambda y: oy2 + y * sy2
    tz2 = lambda z: oz2 - z * sz2

    lines.append('<text x="45" y="612" font-family="DejaVu Sans, sans-serif" font-size="14.5" font-weight="bold" fill="#1E293B">B. NORTH-SOUTH LONGITUDINAL SECTION (280 ADV Y=0m -&gt; BLOCK I Y=274.7m)</text>')
    for gz in range(0, 45, 5):
        py = tz2(gz)
        lines.append(f'<line x1="95" y1="{py:.1f}" x2="1830" y2="{py:.1f}" stroke="#CBD5E1" stroke-width="0.8" stroke-dasharray="4,3"/>')
        ly_off = -4.0 if gz == 0 else 4.0
        lines.append(f'<text x="88" y="{py + ly_off:.1f}" text-anchor="end" font-family="DejaVu Sans Mono, monospace" font-size="10.5" fill="#475569">+{gz}m</text>')
    for gy in range(0, 290, 20):
        px = ty2(gy)
        lines.append(f'<line x1="{px:.1f}" y1="640" x2="{px:.1f}" y2="{oz2 + 12:.1f}" stroke="#CBD5E1" stroke-width="0.7" stroke-dasharray="3,3"/>')
        lines.append(f'<text x="{px:.1f}" y="{oz2 + 28:.1f}" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="10" fill="#475569">Y={gy}m</text>')

    bj = bmap["bldg_block_j_thth"]
    lines.append(f'<rect x="{ty2(bc["yMin"]):.1f}" y="{tz2(bc["heightM"]):.1f}" width="{bc["depthM"] * sy2:.1f}" height="{bc["heightM"] * sz2:.1f}" fill="#BAE6FD" fill-opacity="0.45" stroke="#0369A1" stroke-width="1.3" stroke-dasharray="4,3"/>')
    _svg_badge(lines, ty2(bc["cy"]), tz2(bc["heightM"] + 2.2), f'BLOCK C ({bc["heightM"]:.1f}m, E)', font_size=9.0, text_color="#0369A1", border_color="#0369A1")
    lines.append(f'<rect x="{ty2(bj["yMin"]):.1f}" y="{tz2(bj["heightM"]):.1f}" width="{bj["depthM"] * sy2:.1f}" height="{bj["heightM"] * sz2:.1f}" fill="#E2E8F0" fill-opacity="0.45" stroke="#64748B" stroke-width="1.2" stroke-dasharray="4,3"/>')
    _svg_badge(lines, ty2(bj["cy"]), tz2(bj["heightM"] + 2.2), f'BLOCK J ({bj["heightM"]:.1f}m, W)', font_size=9.0, text_color="#475569", border_color="#64748B")

    section_defs = [
        ("bldg_block_a", "#E2E8F0", "#7C2D12", "BLOCK A (27.2m)"),
        ("bldg_block_b", "#F1F5F9", "#334155", "BLOCK B (26.8m)"),
        ("bldg_library_g", "#DBEAFE", "#1D4ED8", "TOWER G (40.2m)"),
        ("bldg_block_h_south", "#F8FAFC", "#475569", "ANNEX 3F (11.4m)"),
        ("bldg_thth_colonial_mid", "#FDE047", "#991B1B", "THTH COL (12.5m)"),
        ("bldg_block_i", "#FEF9C3", "#854D0E", "BLOCK I (11.6m)"),
    ]
    for bid, fcol, scol, lbl in section_defs:
        bm = bmap[bid]
        lines.append(f'<rect x="{ty2(bm["yMin"]):.1f}" y="{tz2(bm["heightM"]):.1f}" width="{bm["depthM"] * sy2:.1f}" height="{bm["heightM"] * sz2:.1f}" fill="{fcol}" stroke="{scol}" stroke-width="1.8"/>')
        if bid in ("bldg_block_a", "bldg_block_b", "bldg_library_g"):
            lines.append(f'<rect x="{ty2(bm["yMin"]):.1f}" y="{tz2(4.1):.1f}" width="{bm["depthM"] * sy2:.1f}" height="{4.1 * sz2:.1f}" fill="#CBD5E1" fill-opacity="0.65" stroke="{scol}" stroke-width="1.2"/>')
        lbl_z = bm["heightM"] + (2.6 if bid != "bldg_thth_colonial_mid" else -4.5)
        _svg_badge(lines, ty2(bm["cy"]), tz2(lbl_z), lbl, font_size=9.2, text_color=scol, border_color=scol)

    lines.append(f'<polygon points="{ty2(7.8):.1f},{tz2(0):.1f} {ty2(16.3):.1f},{tz2(4.15):.1f} {ty2(16.3):.1f},{tz2(0):.1f}" fill="#FCA5A5" stroke="#991B1B" stroke-width="1.4"/>')
    lines.append(f'<rect x="{ty2(64.1):.1f}" y="{tz2(0.45):.1f}" width="{3.0 * sy2:.1f}" height="{0.45 * sz2:.1f}" fill="#F59E0B"/>')
    lines.append(f'<line x1="{ty2(181.0):.1f}" y1="{oz2 - 2:.1f}" x2="{ty2(233.0):.1f}" y2="{oz2 - 2:.1f}" stroke="#2563EB" stroke-width="6"/>')
    _svg_badge(lines, ty2(207.0), oz2 - 20.0, "SAN M BLUE COURT (52m)", font_size=9.5, text_color="#1D4ED8", border_color="#2563EB")
    lines.append(f'<line x1="80" y1="{oz2:.1f}" x2="1835" y2="{oz2:.1f}" stroke="#0F172A" stroke-width="2.5"/>')

    lines.append("</svg>")
    (BLUEPRINTS_DIR / "03_elevations_and_sections.svg").write_text("\n".join(lines), encoding="utf-8")


def write_svg_04_north_zones(spec: dict[str, Any]) -> None:
    w, h = 1780, 1520
    scale = 7.6
    ox, oy = 148.0, 1420.0
    tx = lambda x: ox + x * scale
    ty = lambda y: oy - (y - 100.0) * scale

    lines = _svg_header(
        w,
        h,
        "ZONES 3 TO 6 DETAILED PLAN (GYM TDTT, GATE 221 NVC, TOWER G 11F, HCMUS ENCLAVE, SAN M & THTH)",
        "Extent: X in [-6, 185] m, Y in [100, 278] m | Exact OSM polygons, Baobab (1993), Toxic Plant Alley, HCMUS fenced enclave, Block H fire escape, Blue Court M & THTH Colonial Red-Roof",
        include_hcmus_hatch=True,
    )
    _svg_grid(lines, tx, ty, range(0, 190, 10), range(100, 285, 10), (75.0, 1730.0), (100.0, ty(100)), ty(97.2), 70.0)

    lines.append(f'<rect x="{tx(0):.1f}" y="{ty(111.8):.1f}" width="{182 * scale:.1f}" height="{7.5 * scale:.1f}" fill="#CBD5E1"/>')
    _svg_badge(lines, tx(95.0), ty(108.0), "EAST-WEST ASPHALT ROAD (Y=108m) -> GATE 221 NGUYEN VAN CU", font_size=10.0, text_color="#334155")

    north_zone_labels = {
        "library_car_plaza": (44.0, 156.0, "LIBRARY CAR PLAZA"),
        "san_m_blue_court": (25.5, 207.0, "SAN M BLUE COURT (35x52m)"),
        "thth_flag_courtyard": (34.0, 255.5, "THTH FLAG COURTYARD"),
    }
    for oz in spec["outdoorZones"]:
        if oz["y"] >= 130:
            col = "#3B82F6" if oz["type"] == "sports_blue" else "#E2E8F0"
            lines.append(f'<rect x="{tx(oz["x"]):.1f}" y="{ty(oz["y"] + oz["h"]):.1f}" width="{oz["w"] * scale:.1f}" height="{oz["h"] * scale:.1f}" fill="{col}" fill-opacity="0.82" stroke="#1E3A8A" stroke-width="1.4"/>')
            lx_z, ly_z, ltxt = north_zone_labels.get(oz["id"], (oz["x"] + oz["w"] * 0.5, oz["y"] + oz["h"] * 0.5, oz["id"].upper()))
            _svg_badge(lines, tx(lx_z), ty(ly_z), ltxt, font_size=9.5, text_color="#1D4ED8" if oz["type"] == "sports_blue" else "#334155")

    lines.append(f'<rect x="{tx(10):.1f}" y="{ty(180.8):.1f}" width="{44 * scale:.1f}" height="{3.0 * scale:.1f}" fill="#86EFAC" stroke="#15803D" stroke-width="1.2"/>')

    for b in spec["buildings"]:
        if b["bboxBlenderM"]["yMax"] > 105:
            fill, stroke = _zone_fill(b)
            lines.append(f'<polygon points="{_poly_points(b["polygonXY_m"], tx, ty)}" fill="{fill}" stroke="{stroke}" stroke-width="2.0"/>')
            bb = b["bboxBlenderM"]
            rot = -90.0 if b["id"] in VERTICAL_LABEL_BUILDINGS else 0.0
            _svg_badge(
                lines,
                tx(bb["cx"]),
                ty(bb["cy"]),
                BUILDING_SHORT_LABELS[b["id"]],
                f'{bb["widthM"]:.1f}x{bb["depthM"]:.1f}m | H={bb["heightM"]:.1f}m',
                font_size=9.2,
                border_color=stroke,
                rotate_deg=rot,
            )

    lines.append(f'<rect x="{tx(54.3):.1f}" y="{ty(172.1):.1f}" width="{2.0 * scale:.1f}" height="{5.2 * scale:.1f}" fill="#1E293B"/>')
    lines.append(f'<rect x="{tx(43.2):.1f}" y="{ty(220.0):.1f}" width="{2.8 * scale:.1f}" height="{30.0 * scale:.1f}" fill="#0284C7" stroke="#0F172A" stroke-width="1.2"/>')
    lines.append(f'<rect x="{tx(8.9):.1f}" y="{ty(263.8):.1f}" width="{6.2 * scale:.1f}" height="{4.6 * scale:.1f}" fill="#F87171" stroke="#991B1B" stroke-width="1.4"/>')
    _svg_badge(lines, tx(12.2), ty(256.5), "NW CANTEEN", font_size=8.2, text_color="#991B1B", border_color="#DC2626")
    lines.append(f'<rect x="{tx(8.7):.1f}" y="{ty(248.3):.1f}" width="{2.4 * scale:.1f}" height="{13.0 * scale:.1f}" fill="#BAE6FD" fill-opacity="0.7" stroke="#0284C7" stroke-width="1.2"/>')

    fence_pts = spec["landmarksAndTrees"]["hcmus_separation_fence_polyline_xy"]
    lines.append(f'<polyline points="{_poly_points(fence_pts, tx, ty)}" fill="none" stroke="#DC2626" stroke-width="2.5" stroke-dasharray="6,3"/>')

    bao = spec["landmarksAndTrees"]["baobab_tree"]
    bx_b, by_b = bao["center_xy"]
    lines.append(f'<circle cx="{tx(bx_b):.1f}" cy="{ty(by_b):.1f}" r="{bao["canopy_radius_m"] * scale * 0.7:.1f}" fill="#15803D" fill-opacity="0.88" stroke="#052E16" stroke-width="1.8"/>')
    lines.append(f'<line x1="{tx(bx_b):.1f}" y1="{ty(by_b):.1f}" x2="{tx(bx_b - 6.0):.1f}" y2="{ty(by_b + 2.0):.1f}" stroke="#14532D" stroke-width="1.6"/>')
    _svg_badge(lines, tx(bx_b - 7.5), ty(by_b + 2.5), "BAOBAB (1993)", font_size=9.5, text_color="#14532D", border_color="#15803D")

    thth_t = spec["landmarksAndTrees"]["thth_heritage_tree"]
    lines.append(f'<circle cx="{tx(thth_t["center_xy"][0]):.1f}" cy="{ty(thth_t["center_xy"][1]):.1f}" r="{thth_t["canopy_radius_m"] * scale * 0.55:.1f}" fill="#16A34A" fill-opacity="0.82" stroke="#052E16" stroke-width="1.6"/>')

    lines.append(f'<circle cx="{tx(42.0):.1f}" cy="{ty(144.0):.1f}" r="7.5" fill="#A855F7" stroke="#FFFFFF" stroke-width="2"/>')
    _svg_badge(lines, tx(46.0), ty(148.5), "TOXIC PLANT ALLEY", font_size=8.8, text_color="#6B21A8", border_color="#A855F7")

    lines.append(f'<circle cx="{tx(175.0):.1f}" cy="{ty(109.0):.1f}" r="8.5" fill="#EF4444" stroke="#FFFFFF" stroke-width="2"/>')
    _svg_badge(lines, tx(167.0), ty(115.0), "GATE 221 NVC", font_size=10.0, text_color="#B91C1C", border_color="#EF4444")

    cx_box, cy_box = tx(74), ty(270)
    lines.extend([
        f'<rect x="{cx_box:.1f}" y="{cy_box:.1f}" width="830" height="720" rx="8" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.5"/>',
        f'<text x="{cx_box + 20:.1f}" y="{cy_box + 34:.1f}" font-family="DejaVu Sans, sans-serif" font-size="16" font-weight="bold" fill="#0F172A">NORTH CAMPUS ARCHITECTURAL REBUILD NOTES (BLENDER)</text>',
    ])
    notes = [
        ("1. Library Tower G (11 Floors, H=40.2m)", "Open ground colonnade (H=4.2m) on dark charcoal columns + full-height dark-framed glass lobby + West wheelchair ramp beside 1993 Baobab. Upper 10 floors: white concrete frame, charcoal horizontal louvers, terracotta-orange stair core breeze blocks, white circular/square NW breeze blocks."),
        ("2. HCMUS Neighbor Enclave (#9 & #10)", "20.0x35.6m (3F, 11.5m) and 8.0x19.6m (2F, 7.8m) pale yellow buildings inside OSM indentation. MUST be separated by chain-link fence. East alley holds 'Cay thi nghiem CO DOC' rack."),
        ("3. Gym TDTT (H=10.5m) & Gate 221 NVC", "31.9x21.2m indoor sports hall with dark-green steel gable roof (eave 7.8m, ridge 10.5m), cream walls, red-brown synthetic court, 3-color concrete bleachers. Gate 221 NVC has 2 brown-brick pillars with globe lamps."),
        ("4. Hall D (3 Floors, H=11.5m)", "43.2x12.0m rectangular lecture hall with horizontal concrete sun louvers along Y=108m road; rear borders HCMUS canteen trade alley."),
        ("5. Block H (4F, H=15.2m) & San M Blue Court", "White 4-story IT/Home-Ec block with large yellow 'H' + blue West awning and exposed black steel fire-escape stairs on East end. 3.0m grass strip separates Block H from San M vibrant blue basketball court (35x52m)."),
        ("6. Block K (5F, 18.6m) & West Wing (3F, 11.2m)", "Flank East and West edges of San M. Blue prefabricated steel equipment shed (2.8x30x3.2m) sits along West base of Block K."),
        ("7. THTH Colonial Red-Roof (3F, H=12.5m)", "Ochre-yellow walls, deep red hipped clay-tile roof, 3-tier projecting veranda eaves with iron brackets, olive-green louver shutters, curved South porch + giant heritage shade tree."),
        ("8. Block J (5F, 18.8m) & Block I (3F, 11.6m)", "Block J has protruding East central stair core ('J' sign, curved L2-L3 balconies, cat-eye glass-block L4), 5 entry steps, red LED bar, school drum. Block I has X-braced steel railings, wall-mounted L1 hoop, and NW red-tile Canteen (NESCAFE umbrellas)."),
    ]
    cur_y = cy_box + 66
    for title, body in notes:
        lines.append(f'<text x="{cx_box + 20:.1f}" y="{cur_y:.1f}" font-family="DejaVu Sans, sans-serif" font-size="12.5" font-weight="bold" fill="#0F172A">{_svg_escape(title)}</text>')
        cur_y += 18
        chunk = ""
        for word in body.split():
            if len(chunk) + len(word) + 1 > 100:
                lines.append(f'<text x="{cx_box + 30:.1f}" y="{cur_y:.1f}" font-family="DejaVu Sans, sans-serif" font-size="11" fill="#334155">{_svg_escape(chunk)}</text>')
                cur_y += 16
                chunk = word
            else:
                chunk = (chunk + " " + word).strip()
        if chunk:
            lines.append(f'<text x="{cx_box + 30:.1f}" y="{cur_y:.1f}" font-family="DejaVu Sans, sans-serif" font-size="11" fill="#334155">{_svg_escape(chunk)}</text>')
            cur_y += 24

    lines.append("</svg>")
    (BLUEPRINTS_DIR / "04_zone3_to_zone6_north_plan.svg").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BLUEPRINTS_DIR.mkdir(parents=True, exist_ok=True)

    spec = build_unified_spec()
    SPEC_OUT_PATH.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"WROTE_SPEC: {SPEC_OUT_PATH} ({len(spec['buildings'])} buildings, {len(spec['auxiliaryStructures'])} auxiliary structures, {len(spec['materials'])} materials)")

    write_svg_01_master_site(spec)
    write_svg_02_zone12_detail(spec)
    write_svg_03_elevations(spec)
    write_svg_04_north_zones(spec)
    print(f"WROTE_SVGS: 4 CAD blueprints in {BLUEPRINTS_DIR}")


if __name__ == "__main__":
    main()
