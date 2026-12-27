# HCMUE Campus Mapping & 3D Architecture Agent Workflow

This repository develops the **1:1 metric architectural blueprints and Blender 3D campus map** of **Ho Chi Minh City University of Education (HCMUE), Main Campus — 280 An Duong Vuong, District 5, HCMC (`3.06 ha`)**. Game development has been retired from this repository; do not add game engines, game loops, or pixel-art pipelines.

## 1. Evidence & Real-World Accuracy Rules (Non-Negotiable)
1. **Real footage only:** Verify architectural massing, roof shapes, facades, colors, openings, signage, and ground layouts strictly from real campus videos (TikTok vlogs, YouTube campus tours/POV/flycams), satellite imagery, and OpenStreetMap (`research/raw/osm_hcmue.json`).
2. **Never use simplified cartoon orientation diagrams:** Freshman orientation cartoon maps frequently distort building shapes, floor counts, and relative positions. Never cite or copy them.
3. **1:1 Metric Blender Z-Up Contract:**
   - `1.0 Blender Unit = 1.000 meter` on `X, Y, Z`.
   - Origin `(0, 0, 0)` sits at the SW corner of the 280 An Duong Vuong frontage fence.
   - `+X` = Campus East along 280 ADV; `+Y` = Campus North into campus (`0..274.7 m`); `+Z` = Up (`0.0..40.2 m`).
   - True North is rotated `+22.32 deg` CCW from `+Y`.
4. **Preserve verified site facts** documented in `docs/ARCHITECTURAL_EVIDENCE.md` (no front rectangular lawns behind the 280 ADV fence except 2 curved stair planters; Block A's 4 curved volumes + rectangular trapezoidal Mansard cap; Block B's pitched rooftop metal shed + 4 South pilasters + open Sanh B pilotis; Block C's East blue-glass rotunda + bronze louvers; Library G's centered L3-L5 orange breeze-block panel + Baobab white picket fence; fenced HCMUS enclave #9 & #10; Blue San M court + East blue shed; THTH French Colonial red-tile middle wing; warm-cream 5F Block J; 3F Block I).

## 2. Engineering & Verification (`pstack`)
1. Read `~/.gemini/config/plugins/pstack/docs/harness/antigravity.md` once per session before invoking any `pstack` skill.
2. Keep `data/hcmue_campus_3d_spec.json` as the single source of truth; keep each campus zone isolated in its own module under `scripts/zones/zone0..6_*.py` sharing primitives from `scripts/lib_arch.py`.
3. Run `no-comments` (`comment-sicko`) on modified Python scripts before final review.
4. Before declaring done, pass the full deterministic build and verification suite:
   - `python3 scripts/generate_spec_and_blueprints.py`
   - `blender --background --python scripts/build_hcmue_blender.py`
   - `python3 scripts/verify_campus_3d.py` (`errors=0`, strict 1:1 bounds, valid SVG XML, all 4 model formats `.blend`/`.glb`/`.fbx`/`.obj`+`.mtl`, and all 10 non-blank renders)
   - Visual QA inspection of updated renders (`renders/*.png`) and rasterized blueprints against real-video evidence frames.
5. Keep raw downloaded videos and extracted frame sheets inside `research/raw/` (gitignored). Never commit credentials, cookies, `.blend1` backups, or raw `.mp4` files.
6. Keep responses concise and unslopped (`unslop` skill).
