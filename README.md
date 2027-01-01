# HCMUE 280 An Dương Vương — Sơ Đồ Kiến Trúc & Bản Đồ 3D Chuẩn Tỉ Lệ 1:1

> [!NOTE]
> **Tuyên bố miễn trừ trách nhiệm & Lưu ý pháp lý / Legal Notice & Unofficial Project Disclaimer:**
> - **Tiếng Việt:** Đây là **dự án cá nhân độc lập, phi chính thức và phi thương mại**, được thực hiện phục vụ mục đích học tập, nghiên cứu kiến trúc và dựng hình đồ họa 3D. Dự án **không đại diện, không liên kết, không giả mạo và không được bảo trợ** bởi Trường Đại học Sư phạm TP.HCM (HCMUE), Trường Đại học Sài Gòn (SGU), Trường Đại học Khoa học Tự nhiên (HCMUS), Trường THPT Chuyên Lê Hồng Phong hay bất kỳ cơ quan, tổ chức nào. Để tuân thủ quy định pháp luật và tránh rủi ro khi tài nguyên 3D được sử dụng trong các sản phẩm phái sinh/mô phỏng, **hình ảnh Quốc kỳ Việt Nam và các biểu trưng nhà nước đã được chủ động lược bỏ** khỏi toàn bộ mô hình 3D, texture, bản vẽ và ảnh kết xuất. Mọi dữ liệu nền bản đồ tham chiếu từ [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL). Mọi yêu cầu chỉnh sửa hoặc gỡ bỏ nội dung, vui lòng mở issue tại [github.com/longme179/HCMUE-in-3D/issues](https://github.com/longme179/HCMUE-in-3D/issues).
> - **English:** This is an **independent, unofficial, non-commercial personal project** created strictly for architectural study and 3D graphics exploration. It is **not affiliated with, endorsed by, or representing** Ho Chi Minh City University of Education (HCMUE) or any neighboring District 5 institution. For legal compliance across downstream 3D/sandbox/creative uses, **national flags and official state emblems are intentionally omitted** from all 3D models, textures, blueprints, and renders. Base geographic footprints reference [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL). For feedback, corrections, or removal requests, please open an issue at [github.com/longme179/HCMUE-in-3D/issues](https://github.com/longme179/HCMUE-in-3D/issues).

![Mặt tiền Dãy A HCMUE 280 An Dương Vương render Cycles](renders/hero_01_block_a_cycles.png)

Dự án xây dựng **sơ đồ mặt bằng chuẩn mét 1:1**, **hồ sơ kiến trúc đối chiếu từ video thực địa** và **mô hình 3D hoàn chỉnh trong Blender 5.2+ (`30.595,4 m²` / `3,06 ha`)** cho **Trường Đại học Sư phạm TP. Hồ Chí Minh (HCMUE) — Cơ sở chính 280 An Dương Vương, Quận 5, TP. Hồ Chí Minh**.

Toàn bộ tọa độ, kích thước, mặt đứng, mái nhà, tầng trệt mở, vật liệu PBR, bảng hiệu tiếng Việt và các mốc đặc trưng đều được đối chiếu trực tiếp từ dữ liệu địa lý OpenStreetMap (`way#140703173`), ảnh vệ tinh và `58` bảng khung hình trích từ video quay thực tế giai đoạn 2020 đến 2026. Các sơ đồ hoạt hình hướng dẫn tân sinh viên được loại trừ hoàn toàn do sai lệch hình học.

---

## 1. Hình Ảnh Toàn Cảnh Bên Ngoài (Ngoại Thất & Kiến Trúc)

| Sân trung tâm A–B–C (Cycles) | Tháp Thư viện G 11 tầng & Cây Bao Báp 1993 (Cycles) |
| :---: | :---: |
| ![Sân trung tâm A B C, bãi xe máy và Sảnh B](renders/hero_02_central_plaza_cycles.png) | ![Thư viện G với mảng gạch bông gió cam và Cây Bao Báp](renders/hero_03_library_g_baobab_cycles.png) |
| *Sảnh B mở cột đỡ, bãi xe máy trung tâm, cờ dây và mặt đứng kính Dãy C* | *Cây Bao Báp 1993 với hàng rào trắng, bảng tím và mặt đứng Thư viện G* |

| Góc nhìn Đông Nam cụm Nhà A, B, C (EEVEE) | Tháp kính cong Nhà C & Sân dù đỏ Căn tin (EEVEE) |
| :---: | :---: |
| ![Toàn cảnh góc Đông Nam Dãy A B C](renders/03_iso_southeast_abc_front.png) | ![Tháp kính tròn Dãy C và sân Căn tin dù đỏ](renders/08_block_c_rotunda_patio.png) |
| *Toàn cảnh mặt tiền 280 ADV, 4 khối cong Dãy A, Dãy B và Tháp kính Nhà C* | *Tháp kính bán nguyệt, cầu nối A–C, biển CĂN TIN và dù đỏ ngoài trời* |

| Cụm Thư viện G, Bao Báp & Giảng đường D (EEVEE) | Sân M xanh dương & Khu Trường Trung học Thực hành (EEVEE) |
| :---: | :---: |
| ![Góc nhìn Thư viện G, Cây Bao Báp và Giảng đường D](renders/09_library_g_baobab_hall_d.png) | ![Sân M xanh dương, dãy cổ Pháp mái ngói đỏ THTH, Dãy J và Dãy I](renders/10_san_m_thth_colonial_ij.png) |
| *Cây Bao Báp, Thư viện G cao `40.2 m`, nhà lắp ghép xanh dương và Giảng đường D* | *Sân bóng rổ Sân M, dãy cổ Pháp mái ngói đỏ 3 tầng, Dãy J 5 tầng và Dãy I 3 tầng* |

| Mặt bằng trực giao toàn khuôn viên 3,06 ha (EEVEE) | Mặt đứng chính đường 280 An Dương Vương (EEVEE) |
| :---: | :---: |
| ![Mặt bằng trực giao 1:1 toàn khuôn viên HCMUE](renders/01_top_ortho_site.png) | ![Mặt đứng chính Nhà A từ đường 280 An Dương Vương](renders/04_block_a_front_elevation.png) |
| *Ranh giới 3,06 ha chuẩn mét 1:1 kèm 16 công trình và khu biệt lập ĐH KHTN* | *Mặt tiền 280 ADV với cổng 1, cổng 2, cầu thang 4 làn đỏ và mái Mansard* |

---

## 2. Hình Ảnh Không Gian Bên Trong (Nội Thất & Tầng Trệt Mở)

| Sảnh A — Lầu 1 Nhà A (Cycles) | Sảnh B — Tầng trệt mở Dãy B (Cycles) |
| :---: | :---: |
| ![Nội thất Sảnh A với hoa văn la bàn 8 cánh và cầu thang đá](renders/interior_01_sanh_a_lobby.png) | ![Sảnh B tầng trệt mở với bàn học đỏ mận, máy Pepsi và cụm thang máy](renders/interior_02_sanh_b_pilotis.png) |
| *Nền đá hoa văn la bàn 8 cánh, hệ cột cổ điển và cầu thang đá granite* | *Nền gạch xám than, bàn học khung thép mặt gỗ đỏ, cụm thang máy và máy Pepsi* |

| Căn tin Dãy C — Không gian ăn uống & Sân dù đỏ (Cycles) | Nhà thi đấu TDTT — Sân thể thao & Khán đài (Cycles) |
| :---: | :---: |
| ![Căn tin Dãy C với quầy thức ăn, dù đỏ, xe Kebab và mèo trường](renders/interior_03_canteen_c_hall.png) | ![Bên trong Nhà thi đấu TDTT với sàn gỗ, giàn kèo thép và khán đài 3 bậc](renders/interior_04_gym_tdtt_arena.png) |
| *Sân dù đỏ, xe Kebab, mèo trường, biển `CĂN TIN` và quầy ăn uống tầng trệt* | *Sàn gỗ sân bóng, giàn kèo thép đen, khán đài 3 tầng và bảng `I ♥ HCMUE`* |

---

## 3. Cấu Trúc Thư Mục

```text
.
├── AGENTS.md                   # Quy tắc làm việc cho AI agent lập bản đồ & dựng 3D Blender
├── README.md                   # Tài liệu tổng quan, thư viện hình ảnh, hệ tọa độ và lệnh tái tạo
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
│   ├── hcmue_campus_3d.blend   # File Blender gốc (9 Collections, 1.852 khối lưới, nhúng 40 texture PBR)
│   ├── hcmue_campus_3d.glb     # glTF 2.0 binary (24.80 MB, đóng gói sẵn texture & UV 100%)
│   ├── hcmue_campus_3d.fbx     # Autodesk FBX (tương thích Roblox / Unity / Unreal / Maya)
│   ├── hcmue_campus_3d.obj     # Wavefront OBJ (+ hcmue_campus_3d.mtl)
│   └── textures/               # 40 texture bề mặt PBR và bảng hiệu tiếng Việt sinh tự động
├── renders/                    # 10 ảnh kết xuất EEVEE + 3 ảnh ngoại thất hero Cycles + 4 ảnh nội thất Cycles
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

---

## 4. Tái Tạo Toàn Bộ Bản Vẽ & Mô Hình 3D

Yêu cầu: **Python 3.10+** (`Pillow`, `numpy`), **Blender 5.2+**.

```bash
# 1. Sinh lại đặc tả 3D JSON và 4 bản vẽ vector SVG 1:1
python3 scripts/generate_spec_and_blueprints.py

# 2. Dựng toàn bộ mô hình 3D trong Blender headless, nhúng 40 texture PBR, xuất 4 định dạng và render 17 góc máy
blender --background --python scripts/build_hcmue_blender.py

# 3. Chạy bộ kiểm định tự động (47 tiêu chí tỉ lệ 1:1, phủ UV, texture, instancing, SVG XML và 17 ảnh render)
python3 scripts/verify_campus_3d.py
```

---

## 5. Quy Ước Hệ Tọa Độ Chuẩn Mét (Blender Z-Up)

- **Tỉ lệ:** `1.0 Blender Unit = 1.000 mét` trên cả 3 trục `X, Y, Z`.
- **Gốc `(0, 0, 0)`:** Góc Tây Nam hàng rào mặt tiền 280 An Dương Vương (`10.7606554° N, 106.6816503° E`).
- **Trục `+X` (Đông):** Dọc mặt tiền 280 An Dương Vương (`0..141.23 m`; toàn khuôn viên mở rộng đến `176.74 m` tại cổng 221 Nguyễn Văn Cừ).
- **Trục `+Y` (Bắc khuôn viên):** Đi sâu từ hàng rào 280 ADV (`Y = 0 m`) tới lưng cực Bắc Dãy I (`Y = 274.70 m`); vỉa hè nằm tại `Y = -4.2..0.0 m`, lòng đường ADV tại `Y = -18.5..-4.2 m`.
- **Trục `+Z` (Cao độ):** Độ cao tuyệt đối so với mặt sân (`0.0 m`), Sảnh B `+0.45 m`, Lầu 1 Nhà A `+4.15 m`, đỉnh mái Nhà A `+27.2 m`, đỉnh Nhà C `+39.5 m`, đỉnh Tháp Thư viện G `+40.2 m`.
- **Góc Bắc thực:** Trục `+Y` khuôn viên xoay `22.32°` ngược chiều kim đồng hồ so với hướng Đông thực.

---

## 6. Bộ Bản Vẽ CAD & Hồ Sơ Kiến Trúc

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

---

## 7. Lưu Ý Về Lịch Sử Dự Án

Bản dựng game Godot cũ (`HCMUE Tales`) đã được dừng và gỡ khỏi nhánh chính để tập trung hoàn toàn vào việc nghiên cứu, lập sơ đồ và dựng bản đồ 3D khuôn viên trường. Toàn bộ mã nguồn game trước đây vẫn được bảo toàn trong lịch sử Git (tới commit `03a5414`).
