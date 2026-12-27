# HCMUE 280 An Dương Vương — Sơ Đồ Kiến Trúc & Bản Đồ 3D Chuẩn Tỉ Lệ 1:1

Dự án xây dựng **sơ đồ mặt bằng chuẩn mét 1:1**, **hồ sơ kiến trúc đối chiếu từ video thực địa** và **mô hình 3D hoàn chỉnh trong Blender 5.2+ (`30.595,4 m²` / `3,06 ha`)** cho **Trường Đại học Sư phạm TP. Hồ Chí Minh (HCMUE) — Cơ sở chính 280 An Dương Vương, Quận 5, TP. Hồ Chí Minh**.

Toàn bộ tọa độ, kích thước, mặt đứng, mái nhà, tầng trệt mở và các mốc đặc trưng đều được đối chiếu trực tiếp từ dữ liệu địa lý OpenStreetMap (`way#140703173`), ảnh vệ tinh và video quay thực tế (flycam, vlog, campus tour). Các sơ đồ hoạt hình đơn giản hướng dẫn tân sinh viên được loại trừ hoàn toàn do sai lệch hình học.

## 1. Cấu Trúc Thư Mục

```text
.
├── AGENTS.md                   # Quy tắc làm việc cho AI agent lập bản đồ & dựng 3D Blender
├── README.md                   # Tài liệu tổng quan, hệ tọa độ và lệnh tái tạo
├── data/                       # Nguồn dữ liệu JSON chuẩn mét 1:1
│   ├── hcmue_campus_3d_spec.json
│   ├── campus_micro_data.json
│   ├── campus_macro_data.json
│   └── scene_inventory.json
├── blueprints/                 # 4 bản vẽ CAD vector SVG 1:1 + bộ sơ đồ 2D tham khảo
│   ├── 01_master_site_plan_1to1.svg
│   ├── 02_zone1_zone2_architectural_plan.svg
│   ├── 03_elevations_and_sections.svg
│   ├── 04_zone3_to_zone6_north_plan.svg
│   └── reference_2d/
├── models/                     # Mô hình 3D 1:1 dựng bằng Blender 5.2.6 LTS
│   ├── hcmue_campus_3d.blend   # File Blender gốc (9 Collections, 1.851 khối lưới, nhúng 40 texture PBR)
│   ├── hcmue_campus_3d.glb     # glTF 2.0 binary (đóng gói sẵn texture & UV 100%)
│   ├── hcmue_campus_3d.fbx     # Autodesk FBX (tương thích Roblox / Unity / Unreal / Maya)
│   ├── hcmue_campus_3d.obj     # Wavefront OBJ (+ hcmue_campus_3d.mtl)
│   └── textures/               # 40 texture bề mặt PBR và bảng hiệu tiếng Việt sinh tự động
├── renders/                    # 10 ảnh kết xuất EEVEE đa góc nhìn + 3 ảnh hero Cycles
├── scripts/                    # Pipeline Python/Blender mô đun theo từng phân khu
│   ├── generate_spec_and_blueprints.py
│   ├── build_hcmue_blender.py
│   ├── verify_campus_3d.py
│   ├── lib_arch.py
│   ├── lib_materials.py        # Sinh texture PBR, bảng hiệu tiếng Việt & ánh sáng Sài Gòn
│   ├── lib_assets.py           # Thư viện 34 mẫu 3D asset instancing (xe máy, bàn ghế, cây cối, thiết bị)
│   └── zones/
│       ├── zone0_terrain_foliage_props.py
│       ├── zone1_gate_block_a.py
│       ├── zone2_parking_b_c.py
│       ├── zone3_gym_nvc.py
│       ├── zone4_library_g_d.py
│       ├── zone5_block_h_san_m.py
│       └── zone6_thth_ij.py
├── docs/                       # Hồ sơ bằng chứng video thực địa, mặt bằng & danh bạ phòng
└── research/raw/               # Dữ liệu GIS gốc (OSM/Nominatim/K51) & video thực địa cục bộ (gitignored)
```

## 2. Tái Tạo Toàn Bộ Bản Vẽ & Mô Hình 3D

Yêu cầu: **Python 3.10+** (`Pillow`, `numpy`), **Blender 5.2+**.

```bash
# 1. Sinh lại đặc tả 3D JSON và 4 bản vẽ vector SVG 1:1
python3 scripts/generate_spec_and_blueprints.py

# 2. Dựng toàn bộ mô hình 3D trong Blender headless, nhúng 40 texture PBR, xuất 4 định dạng và render 10 ảnh EEVEE + 3 ảnh hero Cycles
blender --background --python scripts/build_hcmue_blender.py

# 3. Chạy bộ kiểm định tự động (43 tiêu chí tỉ lệ 1:1, phủ UV, texture, instancing, SVG XML và 13 ảnh render)
python3 scripts/verify_campus_3d.py
```

## 3. Quy Ước Hệ Tọa Độ Chuẩn Mét (Blender Z-Up)

- **Tỉ lệ:** `1.0 Blender Unit = 1.000 mét` trên cả 3 trục `X, Y, Z`.
- **Gốc `(0, 0, 0)`:** Góc Tây Nam hàng rào mặt tiền 280 An Dương Vương (`10.7606554° N, 106.6816503° E`).
- **Trục `+X` (Đông):** Dọc mặt tiền 280 An Dương Vương (`0..141.23 m`; toàn khuôn viên mở rộng đến `176.74 m` tại cổng 221 Nguyễn Văn Cừ).
- **Trục `+Y` (Bắc khuôn viên):** Đi sâu từ hàng rào 280 ADV (`Y = 0 m`) tới lưng cực Bắc Dãy I (`Y = 274.70 m`); vỉa hè nằm tại `Y = -4.2..0.0 m`, lòng đường ADV tại `Y = -18.5..-4.2 m`.
- **Trục `+Z` (Cao độ):** Độ cao tuyệt đối so với mặt sân (`0.0 m`), Sảnh B `+0.45 m`, Lầu 1 Nhà A `+4.15 m`, đỉnh mái Nhà A `+27.2 m`, đỉnh Nhà C `+39.5 m`, đỉnh Tháp Thư viện G `+40.2 m`.
- **Góc Bắc thực:** Trục `+Y` khuôn viên xoay `22.32°` ngược chiều kim đồng hồ so với hướng Đông thực.

## 4. Bộ Bản Vẽ, Mô Hình & Hồ Sơ Kiến Trúc

### Bản vẽ CAD Vector (SVG 1:1)
- [blueprints/01_master_site_plan_1to1.svg](blueprints/01_master_site_plan_1to1.svg) — Mặt bằng tổng thể `3,06 ha` kèm lưới `20 m`, 16 khối công trình, ranh ĐH KHTN, Cây Bao Báp và la bàn Bắc thực.
- [blueprints/02_zone1_zone2_architectural_plan.svg](blueprints/02_zone1_zone2_architectural_plan.svg) — Chi tiết Vùng 1 và Vùng 2 (Nhà A, 4 khối cong, cầu thang lớn lên Lầu 1, Sảnh A, Bãi xe trung tâm, Sảnh B `+0.45 m`, Nhà C Căn tin, cầu nối A–C và B–C).
- [blueprints/03_elevations_and_sections.svg](blueprints/03_elevations_and_sections.svg) — Mặt đứng chính đường 280 An Dương Vương và mặt cắt dọc Bắc–Nam (`Y = 0..274.7 m`).
- [blueprints/04_zone3_to_zone6_north_plan.svg](blueprints/04_zone3_to_zone6_north_plan.svg) — Chi tiết Vùng 3 đến Vùng 6 (Nhà thi đấu TDTT, Cổng 221 NVC, Tháp G 11 tầng, Giảng đường D, cụm ĐH KHTN, Tòa H, Sân M xanh dương, Dãy K, Dãy cổ Pháp THTH, Dãy J 5 tầng, Dãy I 3 tầng).

### Tài liệu đối chiếu thực địa
- [docs/ARCHITECTURAL_EVIDENCE.md](docs/ARCHITECTURAL_EVIDENCE.md) — Hồ sơ chi tiết các đặc điểm kiến trúc xác nhận trực tiếp từ `58` bảng khung hình video HD và flycam giai đoạn 2020 đến 2026.
- [docs/HCMUE_GROUND_FLOOR_BLUEPRINT.md](docs/HCMUE_GROUND_FLOOR_BLUEPRINT.md) — Đặc tả tầng trệt mở và các sảnh chính (Nhà A, Sảnh B, Nhà C, Tháp G).
- [docs/hcmue-280adv-micro-blueprint.md](docs/hcmue-280adv-micro-blueprint.md) — Hồ sơ phân tích chi tiết 6 phân khu từ cổng đến mọi ngóc ngách.
- [docs/hcmue-campus-directory-and-routing.md](docs/hcmue-campus-directory-and-routing.md) — Danh bạ 23 Khoa/Tổ, 21 Phòng/Trung tâm, 36 ngành đào tạo và mạng lưới lối đi thực tế.
- [docs/hcmue-280adv-macro-report.md](docs/hcmue-280adv-macro-report.md) — Báo cáo tổng quan địa lý và tứ cận khuôn viên.

## 5. Lưu Ý Về Lịch Sử Dự Án

Bản dựng game Godot cũ (`HCMUE Tales`) đã được dừng và gỡ khỏi nhánh chính để tập trung hoàn toàn vào việc nghiên cứu, lập sơ đồ và dựng bản đồ 3D khuôn viên trường. Toàn bộ mã nguồn game trước đây vẫn được bảo toàn trong lịch sử Git (tới commit `03a5414`).
