# Tài Liệu Bàn Giao Phiên Làm Việc — Gán Nhãn & Huấn Luyện YOLOv8 (50 Ảnh Chính Diện)

**Thời điểm bàn giao:** 2026-11-25  
**Nhánh & Commit hiện tại:** `main` @ `7590501` (`feat(ai): tách cấu hình API, sửa tạo ảnh và lưu ảnh hồ sơ`)  
**Trạng thái Git chưa commit:** Chỉ sửa [`.gitignore`](../.gitignore) để loại trừ thư mục `dataset_50_to_label/`. Không sửa code Backend hay Frontend.

---

## 1. Những Gì Đã Hoàn Thành

1. **Lọc thủ công & kiểm duyệt bằng mắt bộ 50 ảnh sạch:**
   - Đã chạy pipeline lọc sơ bộ trên Kaggle (`bitincng/pixel-art-yolov8n-finetuning`) và kiểm duyệt trực tiếp từng ô ảnh bằng mắt để loại sạch: sprite cưỡi ngựa, góc chéo 3/4, nhân vật quay lưng (`Back View`), orc/quái da xanh, nhân vật cầm giáo dài chắn ngang, bộ xương (`Skeleton`).
   - Toàn bộ **50 ảnh** đều là nhân vật hình người đứng thẳng chính diện (**Front View**), kích thước `64x64` và `128x128` PNG nền trong suốt.
2. **Đóng gói sẵn bộ dữ liệu chờ gán nhãn trong workspace:**
   - Thư mục ảnh: `dataset_50_to_label/images/` (`sprite_01.png` đến `sprite_50.png` — đủ 50 tệp).
   - Ảnh lưới xem nhanh: `dataset_50_to_label/preview_50_grid.png`.
   - Danh sách 5 nhãn chuẩn: `dataset_50_to_label/classes.txt` theo thứ tự:
     1. `head`
     2. `neck`
     3. `torso`
     4. `arm`
     5. `leg`
3. **Bảo vệ Git & Môi trường Kaggle:**
   - Đã thêm `dataset_50_to_label/` vào `.gitignore` (mục 8).
   - Máy đã cài Kaggle CLI (`v2.2.5`, tài khoản `bitincng`) sẵn sàng đẩy/kéo notebook huấn luyện GPU trên Kaggle khi có nhãn.

---

## 2. Việc Người Dùng Đang Làm (Gán Nhãn Thủ Công Trên CVAT)

Người dùng đang tạo Project trên **CVAT** để tự gán nhãn cho 50 ảnh trong `dataset_50_to_label/images/`.

### Cấu hình nhãn chuẩn trong CVAT (tab `Raw`):
```json
[
  { "name": "head", "color": "#2ecc71", "type": "rectangle" },
  { "name": "neck", "color": "#f1c40f", "type": "rectangle" },
  { "name": "torso", "color": "#3498db", "type": "rectangle" },
  { "name": "arm", "color": "#e67e22", "type": "rectangle" },
  { "name": "leg", "color": "#e74c3c", "type": "rectangle" }
]
```

### Quy ước vẽ box đồng nhất:
- `head`: Từ đỉnh đầu/mũ xuống hết cằm/mũ giáp.
- `neck`: Dải ngang mảnh (`2–5 px`) giữa đáy đầu và đường vai/giáp ngực (dùng làm mốc học `neck_y`).
- `torso`: Thân áo/giáp ở giữa, không trùm ra hai cánh tay.
- `arm`: 2 box riêng cho tay trái & tay phải.
- `leg`: 2 box riêng cho chân trái & chân phải (với `sprite_05`, `sprite_42` mặc áo choàng trắng dài, bo quanh phần chân/bàn chân lộ bên dưới).

---

## 3. Việc Cần Làm Ở Phiên Làm Việc Mới (Sau Khi Người Dùng Gán Xong)

Khi chuyển sang phiên mới, người dùng sẽ mang theo tệp `.zip` đã **Export** từ CVAT (định dạng `Ultralytics YOLO Detection 1.0` hoặc `YOLO 1.1`, kèm `images` và `labels`). AI ở phiên mới sẽ thực hiện lần lượt:

1. **Kiểm tra chất lượng nhãn trước khi train:**
   - Kiểm tra đủ 50 ảnh + 50 file `.txt`, thứ tự class ID khớp `0: head, 1: neck, 2: torso, 3: arm, 4: leg`.
   - Vẽ thử bounding box từ file nhãn lên ảnh lưới (`overlay check`) để đảm bảo không lệch tọa độ/sai ID class.
2. **Chia tập & Augmentation đúng chuẩn Pixel Art:**
   - Chia Train / Valid / Test khoảng `35 / 10 / 5` ảnh (nên chia từ tập ảnh gốc rồi mới augment tập Train bằng **lật ngang `Horizontal Flip`** + chỉnh sáng nhẹ; **không xoay nghiêng, không blur**).
3. **Fine-tune YOLOv8n trên GPU Kaggle & Đánh giá trọng số:**
   - Đẩy dataset đã gán nhãn lên Kaggle Dataset và chạy fine-tune trên notebook `bitincng/pixel-art-yolov8n-finetuning`.
   - Báo cáo đầy đủ trọng số & chỉ số nghiệm thu: `mAP50`, `mAP50-95`, `Precision`, `Recall` từng class (`head`, `neck`, `torso`, `arm`, `leg`), `Confusion Matrix`, và kiểm tra trực quan ảnh dự đoán trên tập Test + ảnh hiệp sĩ mẫu trước khi tích hợp `best.pt` vào hệ thống.

---

## 4. Ràng Buộc Bắt Buộc Của Dự Án (Theo `GEMINI.md`)

- 100% chú thích code, docstring và giải thích phải bằng **Tiếng Việt**.
- Không import CSDL/Router vào `backend/core/`.
- Mọi tệp mới tạo (dữ liệu, cache, artifacts, trọng số nặng) phải đánh giá để thêm vào `.gitignore` nếu cần.
- Luôn giữ nguyên các chú thích do người dùng viết và đề xuất thông điệp Git Commit theo chuẩn Conventional Commits tiếng Việt ở cuối câu trả lời.
