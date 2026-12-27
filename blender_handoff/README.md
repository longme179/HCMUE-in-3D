# HCMUE 280 An Duong Vuong — Blender 3D & Architectural Handoff Package (v2.0 Video-Verified)

This package contains the unified 1:1 metric architectural specification, CAD-grade vector blueprints, modular Blender 5.2+ 3D campus reconstruction (`1,835` meshes, `211,940` vertices, `167,536` polygons), universal 3D exports (`.blend`, `.glb`, `.fbx`, `.obj`/`.mtl`), and 10 multi-angle verification renders for **Ho Chi Minh City University of Education (HCMUE), Main Campus — 280 An Duong Vuong, District 5, Ho Chi Minh City** (`30,595.4 m2` / `3.06 ha`).

Every architectural massing, facade, roof, open pilotis, and landmark detail was cross-checked exclusively against **real campus footage** (16 HD campus tours, vlogs, and drone videos across 42 timestamped contact sheets) and satellite imagery. Simplified freshman orientation cartoon diagrams were excluded.

## 1. Directory Map

| Path | Purpose |
| :--- | :--- |
| `hcmue_campus_3d_spec.json` | Single source of truth in **Blender Z-up right-handed meters**. Contains exact 30-vertex campus boundary, all 16 primary OSM building polygons, 8 auxiliary structures, curved sub-volumes, column grids, stairs, ramps, skybridges, 59 named PBR materials, floor-by-floor schedules, landmarks, and camera presets. |
| `models/hcmue_campus_3d.blend` | Native **Blender 5.2.6 LTS** scene organized into 9 clean Collections with `1,835` named objects, recessed windows, balconies, louvers, pitched/Mansard roofs, curved glass bays, open ground floors, botanical foliage, vehicles, Sun rig, and 10 cameras. |
| `models/hcmue_campus_3d.glb` | Universal glTF 2.0 binary 3D model (`18 MB`, Y-up per glTF spec, `1 unit = 1 meter`). |
| `models/hcmue_campus_3d.fbx` | Autodesk FBX exchange model (`6.5 MB`, Y-up, `-Z` forward, ready for Roblox/Unity/Unreal/Maya). |
| `models/hcmue_campus_3d.obj` (+ `.mtl`) | Wavefront OBJ/MTL exchange model (`16 MB`, Z-up, Y-forward, `1 unit = 1 meter`). |
| `models/scene_inventory.json` | Machine-readable inventory of all `1,835` mesh objects, vertex/polygon counts, collection assignments, and world bounding boxes. |
| `blueprints/01_master_site_plan_1to1.svg` | Full 3.06 ha 1:1 metric site plan with 20 m Blender coordinate grid, OSM footprints, curved Block A/C bays, gates, roads, fenced HCMUS enclave, North arrow (`+22.32 deg` true North), and scale bar. |
| `blueprints/02_zone1_zone2_architectural_plan.svg` | Detailed architectural plan of Zone 1 and Zone 2 (Block A colonnade, cores, 4 curved bays, 2 curved stair planters, Grand Stairs, Lau 1 compass lobby, 6 portico columns, Central Parking, Block B Sanh B `+0.45 m` plinth + 2 ramps, Block C Canteen + East rotunda + red-umbrella patio, Link A-C, B-C skybridge & canopy). |
| `blueprints/03_elevations_and_sections.svg` | South Front Elevation along 280 An Duong Vuong and full North-South Longitudinal Section (`Y = 0 m` to `Y = 274.7 m`) at 1:1 metric heights. |
| `blueprints/04_zone3_to_zone6_north_plan.svg` | Detailed metric plan of Zones 3–6 (Gym TDTT, Gate 221 NVC, 11F Library Tower G, 1993 Baobab, Hall D, fenced HCMUS enclave + Toxic Plant Alley, Block H + black fire escape, Blue Court M + blue metal shed, Block K, West Wing, THTH Colonial Red-Roof, Block J 5F, Block I 3F, NW Canteen). |
| `renders/01..10_*.png` | Ten headless Blender renders covering top ortho, SW/SE campus overviews, South front elevation, Block A portico close-up, Sanh B & Canteen interior/plinth view, Block C rotunda & patio, Library G / Baobab / Hall D, and North Campus (San M, THTH Colonial, Block J & I). |
| `scripts/lib_arch.py` | Shared Blender 5.2+ architectural primitive library (extruded polygons, curved prisms, classical columns, stepped stairs, pitched hip/gable roofs, recessed window strips, balustrades, botanical trees, royal palms, Baobab, cars, motorbikes). |
| `scripts/zones/zone0..6_*.py` | Seven independent modular zone scripts (`zone0_terrain_foliage_props.py`, `zone1_gate_block_a.py`, `zone2_parking_b_c.py`, `zone3_gym_nvc.py`, `zone4_library_g_d.py`, `zone5_block_h_san_m.py`, `zone6_thth_ij.py`). |
| `scripts/build_hcmue_blender.py` | Orchestrator rebuilding `.blend`, `.glb`, `.fbx`, `.obj`/`.mtl`, `scene_inventory.json`, and all 10 renders directly from `hcmue_campus_3d_spec.json` and `scripts/zones/`. |
| `scripts/generate_spec_and_blueprints.py` | Reproducible generator for `hcmue_campus_3d_spec.json` and all 4 SVG blueprints. |
| `scripts/verify_blender_handoff.py` | Automated 36-check audit verifying exports, 1:1 bounds (`Z in [0.0, 40.2] m`, `Y_max = 274.55 m`), collection density, SVG XML validity, and all 10 renders. |

## 2. Coordinate Contract (Blender Z-Up Right-Handed Meters)

- **Scale:** `1.0 Blender Unit = 1.000 meter` on X, Y, Z.
- **Origin `(0.0, 0.0, 0.0)`:** Southwest corner of the 280 An Duong Vuong perimeter fence (`10.7606554 N, 106.6816503 E`).
- **`+X` (Campus East):** Along 280 An Duong Vuong frontage (`X = 0.0..141.23 m`; full campus `X = -4.5..176.74 m`).
- **`+Y` (Campus North):** From 280 ADV fence (`Y = 0.0 m`) to northern rear of Block I (`Y = 274.70 m`). Sidewalk sits at `Y = -4.2..0.0 m`; An Duong Vuong street sits at `Y = -18.5..-4.2 m`.
- **`+Z` (Up):** Absolute vertical elevation above yard datum (`0.0 m`).
- **True North Alignment:** Campus local `+Y` is rotated `22.32 deg` counter-clockwise from true East.

## 3. Real-Video Verified Architectural Details (Do Not Revert)

1. **Front Forecourt (`280 ADV`):** Zero rectangular lawns behind the wrought-iron fence; paved parking/driveway with **only two curved quarter-circle planter beds** flanking Block A's Grand Stairs, plus 8 Royal Palms (4 framing each South curved glass bay).
2. **Block A (`118.2 m x 24.3 m`, 6F, `27.2 m`):** Four true curved volumes (West/East rounded apses + 2 protruding South semicircular glass stairwell bays), stepped Grand Stairs with 4 red-brick runners rising to Lau 1 (`+4.15 m`), 6 classical portico columns with gold frieze lettering, double-height Sanh A with 8-point compass floor medallion + 4 interior columns + burgundy elevators, continuous dark-slate Mansard wings with semicircular white-arched dormers, and a **rectangular trapezoidal Mansard central cap** with stepped white cornice (no circular hemisphere dome).
3. **Block B (`95.9 m x 32.0 m`, 7F, `26.8 m`):** Fully open walkable Sanh B pilotis on white square columns with dark brown baseboards, `+0.45 m` South marble plinth + 2 sloped ramps with double handrails, central 3-elevator core + Pepsi machine + 18 maroon-topped study tables, South facade with **4 tall white structural pilasters** + recessed balconies/louvers, and a **large pitched corrugated metal roof shed** inside the rooftop parapet.
4. **Block C (`59.6 m x 23.6 m`, 11F, `39.5 m`):** Semicircular East blue-glass rotunda + curved SW glass bay with mullions, white vertical balustrade slats + **horizontal bronze/dark-brown upper sun-louvers**, open ground-floor Can tin Su pham (counter, minimart, 12 lockers, rear cream arches, yellow-orange `CAN TIN` header, curved SW lobby canopy on 3 tan columns), Kebab cart, 5 red patio umbrellas, Link A-C skybridge, B-C upper skybridge (L3-L4), and B-C ribbed canopy walkway.
5. **West Spine & Parking Pergolas:** Continuous **curved cyan/teal polycarbonate arched bike canopy** draped with green vines along the West boundary wall (`Y = 48..104 m`), plus the **reddish-brown wooden vine-draped pergola ("Ngo Giao Thuong")** along the West edge of the A-B parking yard.
6. **Zone 3 (Gym TDTT & Gate 221 NVC):** Dark-green corrugated steel gable roof over exposed steel trusses, continuous high clerestory ribbon windows, red-brown interior court + 3-color bleachers, concrete water tower, and brown-brick Gate 221 NVC pillars with globe lamps.
7. **Zone 4 (Library Tower G 11F, Baobab, Hall D, HCMUS Enclave):** Library G (`40.2 m`) has overhanging dark-charcoal ground colonnade + recessed dark-glass lobby + West wheelchair ramp + L2 planted terrace, symmetrical white vertical piers framing dark-teal glass + **centered square terracotta-orange perforated breeze-block panel on Floors 3–5** + East stair lattice + white rooftop pergola crown. The 1993 Baobab stands beside the West ramp enclosed by a **white metal picket fence** with purple plaque. Neighbor buildings #9 and #10 (HCMUS) sit strictly behind a chain-link separation fence beside the Toxic Experimental Plants rack.
8. **Zones 5 & 6 (North Campus & THTH):** Block H (4F white + yellow `H` + blue West awning + 4-story exposed black steel exterior fire-escape staircase), vibrant blue San M basketball court with East blue prefabricated metal shed, Block K (5F), West Wing (3F), French Colonial THTH (3F ochre-yellow, hipped deep-red clay-tile roof + 3-tier projecting veranda eaves on diagonal iron brackets + olive-green shutters + giant heritage shade tree), **warm-cream** 5F Block J (protruding East stair core, folding iron gate, red LED marquee, red wooden school drum), and 3F Block I (X-braced rails, wall-mounted L1 hoop, NW red-tile Canteen with NESCAFE umbrellas).

## 4. Rebuilding & Extending in Blender

```bash
python3 blender_handoff/scripts/generate_spec_and_blueprints.py && \
blender --background --python blender_handoff/scripts/build_hcmue_blender.py && \
python3 blender_handoff/scripts/verify_blender_handoff.py
```

Each zone lives in its own isolated Python module under `blender_handoff/scripts/zones/`, allowing another AI agent to refine or swap individual buildings without breaking neighboring zones or the 1:1 coordinate contract.
