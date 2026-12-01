# Đặc tả tích hợp Phiên làm việc AI (`ai_sessions`)

## Trạng thái và phạm vi

Cả Frontend và Backend cho chức năng lưu/mở lại phiên làm việc AI đều **đã được triển khai hoàn chỉnh** (hỗ trợ cả SQLite và MySQL thông qua `backend/api/v1/ai_sessions.py`, `backend/services/ai_session_service.py`, `backend/repositories/ai_session_repository.py`, `backend/schemas/ai_session.py`, và hai bảng `project_ai_sessions`, `project_ai_session_sprites` trong `backend/db_schema.py`). Nếu backend không sẵn sàng hoặc trả lỗi 4xx/5xx, frontend vẫn hiển thị lỗi thật, không báo lưu thành công hay thay bằng `localStorage`.

Quy ước dữ liệu: chỉ lưu đúng nội dung ô prompt tại thời điểm bấm Lưu (không lưu `original_prompt`, `enhanced_prompt`, `negative_prompt`, `style_preset`, lịch sử dịch hoặc trạng thái bật AI). Khi mở lại: khôi phục ảnh tham chiếu, số đo, màu, prompt và ảnh kết quả; khung gợi ý nâng cao trống; không tự gọi phân tích/dịch/nâng cao/tạo ảnh.

## Các API đã triển khai (`backend/api/v1/ai_sessions.py`)

Tất cả endpoint yêu cầu quyền truy cập dự án (`check_project_access`); xác thực JWT qua `Authorization` (kèm nhánh tương thích ngược của `get_current_user_optional`). JSON phản hồi thành công có dạng `{"status":"success","data":...}`. Lỗi trả HTTP 4xx/5xx với `detail` là chuỗi thông báo.

| Method | Path | `data` phản hồi |
|---|---|---|
| GET | `/api/projects/{project_id}/ai-sessions` | Mảng `{id, project_id, name, created_at, updated_at}` |
| GET | `/api/projects/{project_id}/ai-sessions/{session_id}` | Chi tiết phiên theo cấu trúc bên dưới |
| POST | `/api/projects/{project_id}/ai-sessions` | `{id, project_id, name}` sau khi tạo/commit thành công |
| PUT | `/api/projects/{project_id}/ai-sessions/{session_id}` | `{id, project_id, name}` sau khi cập nhật/commit thành công |

Chưa triển khai UI và endpoint `DELETE` cho phiên AI.

### Body POST/PUT

```json
{
  "name": "Hiệp sĩ giáp đỏ",
  "prompt": "Nội dung đúng trong ô prompt, kể cả xuống dòng",
  "reference_image": "data:image/png;base64,...",
  "analysis_data": {
    "native_size_wh": [96, 128],
    "metrics": null,
    "profile_data": {
      "palette_metrics": {},
      "pixel_art_report": {},
      "region_measurements": null,
      "manual_region_measurements": {}
    },
    "color_count": 12
  },
  "output_sprite_ids": [41, 42]
}
```

- `reference_image` là data URL ảnh thực tế trên frontend lúc bấm lưu, hoặc null nếu đã bỏ ảnh. BE kiểm tra kiểu/dung lượng và giải mã ảnh an toàn; không nhận đường dẫn hoặc URL bên ngoài để tải thay.
- `analysis_data` là bản chụp JSON đầy đủ từ bước Phân tích, không chỉ số lượng màu. Có thể null. Giữ dữ liệu đo thủ công, bảng màu và cấu trúc report để frontend nạp lại nguyên vẹn.
- `prompt` giữ nguyên nội dung ô, không tự dịch hoặc ghép template rồi ghi đè. Điều kiện UI: tên và prompt có nội dung. Đề xuất BE giới hạn name 150 ký tự và prompt theo giới hạn sản phẩm hiện tại.
- `output_sprite_ids` chỉ chứa ID ảnh backend đã xác nhận `saved_to_project=true`. Không chứa dữ liệu ảnh kết quả. Danh sách không lặp; PUT thay danh sách liên kết của bản lưu một cách nguyên tử, không xoá bản ghi sprite.
- Người dùng tạo thêm ảnh sau khi lưu cần bấm **Cập nhật phiên** để thêm liên kết mới. FE không sửa request tạo ảnh hiện có và không tự gắn các ảnh mới vào phiên ở backend.
- BE không tin project_id/ID ảnh từ client: kiểm tra ownership của phiên, ảnh tham chiếu và mọi ảnh kết quả trong cùng dự án.

### GET chi tiết

```json
{
  "status": "success",
  "data": {
    "id": 3,
    "project_id": 7,
    "name": "Hiệp sĩ giáp đỏ",
    "prompt": "Nội dung đã lưu",
    "reference_sprite_id": 40,
    "analysis_data": {},
    "outputs": [
      {"id": 41, "name": "knight.png", "has_raw": true, "has_processed": true, "frame_count": 15}
    ],
    "created_at": "2026-12-01T10:00:00",
    "updated_at": "2026-12-01T10:00:00"
  }
}
```

Quan trọng: mỗi phần tử `outputs` dùng trường **id** là project_sprites.id. FE lấy ảnh từ API sprites hiện có bằng ID, không dùng URL ảnh do endpoint phiên cung cấp. Nếu ảnh đã bị xoá, có thể bỏ phần tử hoặc trả cờ has_raw/has_processed=false; reference_sprite_id trả null khi không còn ảnh raw để nạp.

## Cấu trúc dữ liệu đã triển khai (`backend/db_schema.py` & `AiSessionRepository`)

- `project_ai_sessions`: `id`, `project_id` (FK `projects`, `ON DELETE CASCADE`), `name`, `normalized_name` (UNIQUE `(project_id, normalized_name)`), `reference_sprite_id` (FK `project_sprites`, `ON DELETE SET NULL`), `analysis_data` JSON/TEXT, `prompt` TEXT, `created_at`, `updated_at`.
- `project_ai_session_sprites`: `session_id` (FK phiên), `sprite_id` (FK `project_sprites`), cặp duy nhất `(session_id, sprite_id)`; giữ thứ tự tạo/ID ổn định khi trả `outputs`.
- Tái sử dụng ảnh tham chiếu trong `project_sprites.raw_image_data` theo SHA-256 cùng dự án; chưa có thì tạo bản raw mới. Ảnh kết quả và frame tiếp tục dùng `project_sprites`/`sprite_frames`, không lưu bản sao Base64 trong bảng phiên.
- Tạo/cập nhật phiên, ảnh tham chiếu nếu cần và liên kết ảnh trong cùng transaction qua `AiSessionService` / `AiSessionRepository`. Không đổi key, provider/model hoặc cấu hình API khi mở phiên.
- Xóa dự án sẽ `CASCADE` xuống phiên; xóa ảnh tham chiếu trong kho chỉ đặt `reference_sprite_id = NULL` (`ON DELETE SET NULL`), không xóa ngược cả phiên. Frontend có cảnh báo ảnh thiếu khi khôi phục.

## API ảnh hiện có được frontend tái sử dụng

- GET `/api/sprites?project_id=...` cho mở đúng Chi tiết từ liên kết trong phiên.
- GET `/api/sprites/{id}/raw?project_id=...`, `/processed?project_id=...`.
- GET `/api/sprites/{id}/frames` → `{frames:[{id, frame_name,...}]}`.
- GET `/api/sprites/frames/{frame_id}/image`.

Tất cả qua header xác thực có sẵn. Ảnh/frames không tồn tại trả 404; lỗi quyền/mạng không được biến thành dữ liệu thành công rỗng.

## Điểm nối frontend

- `frontend/src/features/ai-sessions/aiSessionApi.js`: bốn API phiên mới, lỗi/timeout, tải ảnh có JWT.
- `sessionData.js`: body lưu và hydrate dữ liệu từ kho; không bao gồm gợi ý nâng cao hoặc key.
- `AiSessionContext.jsx`: phạm vi theo project; khôi phục đồng thời hai tab và gallery, huỷ yêu cầu cũ.
- `AiSessionSaveBar.jsx`: Lưu/Cập nhật/Lưu thành bản mới; chỉ báo thành công sau response hợp lệ.
- `AiSessionLibrary.jsx`: danh sách, chi tiết, liên kết Kho ảnh, Mở lại để chỉnh sửa.
- `character-analysis/useAnalysisSession.js`: nhận restoreRequest; giữ snapshot metrics/profile mà không gọi phân tích.
- `image-generation/useImageGeneration.js`: nhận restoreRequest; điền prompt/ảnh/số đo/gallery và huỷ tác vụ cũ. ImageGeneration xoá gợi ý nâng cao khi mở bản lưu.

## Checklist tích hợp

1. Chưa có API: FE hiển thị lỗi thật, không giả lưu.
2. Lưu trước tạo ảnh và sau tạo ảnh; POST mới, PUT cập nhật, nút Lưu thành bản mới tạo ID mới.
3. Prompt nâng cao chưa áp dụng không được lưu; đã áp dụng vào ô thì lưu đúng nội dung ô.
4. Đổi dự án không lẫn phiên/ảnh; request cũ bị huỷ và response khác project bị từ chối.
5. Mở lại hiển thị đúng số đo/màu/prompt, gợi ý nâng cao trống, không có lượt gọi AI.
6. Gallery lấy đúng raw/processed/frame đã lưu; ảnh chỉ còn processed vẫn mở được, ảnh thiếu được cảnh báo.
7. Xem ảnh trong kho mở đúng bản ghi; kiểm tra ownership của mọi ID để ngăn liên kết chéo dự án.
