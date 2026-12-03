# KIẾN TRÚC HỆ THỐNG SPRITE NORMALIZER & AI STUDIO

> Tài liệu kỹ thuật phản ánh trực tiếp trạng thái mã nguồn hiện hành của hệ thống. Khi đối chiếu hoặc sửa đổi, lấy mã nguồn đang chạy làm chuẩn.

---

## 1. TỔNG QUAN HỆ THỐNG & KIẾN TRÚC PHÂN TẦNG

**Sprite Normalizer & AI Studio** là ứng dụng web fullstack phục vụ chuẩn hóa đồ họa Pixel Art 2D, đo đạc giải phẫu/bảng màu, sinh sprite bằng AI và thử nghiệm hoạt họa cho Godot Engine 4.

Hệ thống áp dụng kiến trúc lai hai tầng:

1. **Tầng xử lý toán học & hình học 0-token (`backend/core/`):** dùng NumPy, SciPy và Pillow để cắt viền trong suốt, căn điểm neo, dò lưới pixel tự nhiên, cắt sprite sheet, trích xuất bảng màu HSV và đo tỷ lệ giải phẫu trực tiếp trên máy. Tầng này không import FastAPI, SQLAlchemy hay thư viện AI bên ngoài.
2. **Tầng AI tích hợp (Online & Local):** tách biệt làm hai lớp:
   - **Tạo ảnh & AI Vision (`backend/providers/`):** kết nối Google Gemini, OpenAI (hoặc endpoint tương thích qua `BASE_URL`) và Cloudflare Workers AI qua HTTP REST.
   - **Trợ lý AI kép theo tài khoản (`online` | `local`):** dịch thuật prompt, nâng cao prompt và Chatbot RAG sử dụng Groq + Cloudflare Embedding ở chế độ `online`, hoặc `llama.cpp` (`llama-server`) + Argos Translate ở chế độ `local`.

```mermaid
flowchart LR
    UI["Frontend React 18 + Vite<br/>(frontend/src/features)"] -->|"/api/* (REST / SSE)"| API["FastAPI Routers<br/>(backend/api/v1)"]
    API --> AUTH["Auth & Load Control<br/>(dependencies.py, load_control.py)"]
    AUTH --> SVC["Service Layer<br/>(backend/services)"]
    SVC --> CORE["Core Engine 0-token<br/>(backend/core/processing & metrics)"]
    SVC --> PROV["AI Online Providers<br/>(Gemini, OpenAI, Cloudflare, Groq)"]
    SVC --> LOCAL["Local AI Runtime & Models<br/>(AiRuntimeManager, ModelManagerService, RAG)"]
    SVC --> REPO["Repositories<br/>(backend/repositories)"]
    REPO --> DB[("SQLite (mặc định)<br/>hoặc MySQL 8+")]
    LOCAL --> FILES[("models/, tools/llama-cpp/,<br/>data/offline_rag_index/, docs/knowledge/")]
```

### Quy tắc phụ thuộc giữa các tầng

- `frontend/src/features/*` giao tiếp với Backend qua các module `*Api.js` (REST JSON, multipart upload, SSE stream và header `Authorization: Bearer <jwt>`).
- `backend/api/v1/*` tiếp nhận HTTP request, xác thực quyền qua `backend/api/dependencies.py`, kiểm soát giới hạn tải qua `backend/api/load_control.py` và ủy quyền sang `backend/services/*`. Router không viết SQL trực tiếp.
- `backend/services/*` điều phối nghiệp vụ, kết hợp `backend/core/`, `backend/providers/` và `backend/repositories/`.
- `backend/core/` (`processing/`, `metrics/`, `naming.py`, `security.py`) chỉ phụ thuộc thư viện chuẩn, `numpy`, `scipy`, `PIL`, `bcrypt`, `PyJWT` và `backend/schemas/` hoặc `backend/secret_storage.py`; không phụ thuộc router hoặc session CSDL.
- `backend/repositories/*` sở hữu toàn bộ câu lệnh SQL (SQLAlchemy `text()`) và tuần tự hóa JSON qua `serializers.py`.

---

## 2. ÁNH XẠ MODULE & GIAO TIẾP END-TO-END

### 2.1 Backend (`backend/`)

- **`backend/main.py`**: Khởi tạo FastAPI, chạy `init_db()` và `AiRuntimeManager.start_idle_reaper()` trong `lifespan`, đăng ký CORS (`CORS_ALLOW_ORIGINS`), endpoint `/api/assets/wallpaper` (`atelier-castle.jpg`), `/api/assets/wallpaper/project` (`atelier-hall.jpg`), gắn `api_router` và phục vụ tĩnh `frontend/dist` khi ở chế độ production.
- **`backend/api/router.py`**: Gom 11 phân hệ router con dưới tiền tố `/api` và cung cấp `/api/health`:
  - `auth.py` (`/api/auth`): `/login`, `/register`, `/profile`.
  - `users.py` (`/api/users`): quản trị người dùng dành cho Admin (`GET`, `DELETE`).
  - `projects.py` (`/api/projects`): CRUD dự án và cấu hình API tạo ảnh theo dự án (`GET/POST /{id}/api-config`, `POST /{id}/test-connection`).
  - `ai_sessions.py` (`/api/projects/{project_id}/ai-sessions`): liệt kê, xem chi tiết, tạo (`POST`) và cập nhật (`PUT`) phiên làm việc AI.
  - `sprites.py` (router tổng hợp gồm `sprites_processing.py` và `sprites_assets.py`): xử lý ảnh stateless (`/detect-resolution`, `/resize`, `/slice-sheet`, `/batch-resize-sheet`, `/analyze-colors`, `/measure-regions`, `/normalize`, `/analyze`, `/export-godot`) và CRUD kho tài nguyên (`/sprites/*`, `/workspace/single-sprites/*`, `/workspace/sheet-packs/*`).
  - `image_gen.py` (`/api/image-gen`): `/status`, `/generate`, `/local-enhancer/status|start|stop`, `/enhance-prompt/stream` (SSE).
  - `translation.py` (`/api/translate`): dịch thuật prompt đơn và hàng loạt (`POST ""`, `POST "/batch"`).
  - `testbed.py` (`/api/testbed`): quản lý bản đồ nền (`/map`, `/map/ground-y`), nhân vật và khung ô (`/characters/*`, `/characters/{char_id}/slots`).
  - `offline_chat.py` (`/api/offline-chat`): trạng thái, bật/tắt model local (`Qwen3.5-4B`), cập nhật chỉ mục RAG (`/knowledge/reindex`), CRUD phiên hội thoại (`/sessions/*`) và trả lời SSE (`/stream`).
  - `models.py` (`/api/models`): đọc manifest `backend/config/models_manifest.json`, tải/hủy/kiểm tra SHA-256/xóa theo từng model hoặc gói, đổi thư mục lưu trữ (`PUT /storage`).
  - `ai_settings.py` (`/api/ai-settings`): đọc và cập nhật chế độ `online` | `local` của tài khoản hiện tại (`GET/PUT /mode`).
- **`backend/core/`**:
  - `processing/`: `normalizer.py` (Alpha Trim & điểm neo), `masking.py` (tách nền giả/ô cờ caro, khử halo, dọn chấm rác), `character_size_normalizer.py` (đồng bộ chiều cao nhân vật và bề rộng đầu qua các frame), `sprite_editing.py` (`recover_native_sprite`, `resize_sprite`, `slice_sheet`), `mask_cleanup.py`, `palette_generator.py`, `visual_renderer.py`.
  - `metrics/`: `heuristic_analyzer.py` (phép chiếu mật độ ngang tìm `neck_y` và tỷ lệ đầu/thân), `palette_analyzer.py` (6 tiêu chí bảng màu HSV), `palette_prompt.py`, `pixel_art_metrics.py`, `pixel_grid.py`, `outline_metrics.py`, `ramp_metrics.py`, `anatomy_mapping.py`, `manual_anatomy_measurement.py`, `region_measure.py`, `character_metrics.py`, `metric_primitives.py`, `sprite_prompt.py`.
  - `naming.py` (chuẩn hóa tên Unicode NFC và tạo `normalized_name` chống trùng), `security.py` (`bcrypt` + JWT `HS256`).

### 2.2 Frontend (`frontend/src/`)

- **`app/`**: `App.jsx` quản lý phiên đăng nhập, trạng thái dự án đang mở và dữ liệu chuyển tiếp giữa các tab; `ProjectTabs.jsx` dựng 6 tab dự án bằng thuộc tính `hidden` (giữ nguyên state canvas/ảnh đang chỉnh sửa khi đổi tab); `Sidebar.jsx` điều hướng theo vai trò (`admin` vs `user`).
- **`features/`**:
  - `authentication/`: `AuthModal.jsx` (màn hình đăng nhập/đăng ký với nền pixel art `frontend/public/auth-wallpaper.jpg` và khung kính mờ), `ProfileModal.jsx`, `useAuthSession.js`.
  - `projects/` & `admin/`: quản lý danh sách dự án, chuyển cảnh tải cấu hình dự án (`useProjectTransition.js`), màn hình quản trị user cho Admin.
  - `character-analysis/`: phân tích sprite mẫu, đo thủ công 11 đoạn thẳng Point-to-Point, đánh dấu che khuất, xem báo cáo màu HSV và chuyển sang `image-generation` hoặc `workspace`.
  - `image-generation/`: chọn template/prompt, dịch EN/VI, gợi ý Prompt SSE, sinh ảnh AI, xem bộ sheet hậu xử lý và lưu/khôi phục phiên qua `ai-sessions/`.
  - `workspace/`: chế độ Ảnh đơn và Sprite Sheet, dò lưới pixel, cắt lưới tự động hoặc chỉnh đường cắt thủ công (tối đa 256 frame), Batch Resize, công cụ vẽ Pixel Art (`Pencil`, `Bucket`, `Eyedropper`, `Eraser`, `Undo/Redo`) và lưu vào 2 kho Workspace độc lập.
  - `project-assets/`: Kho Tài Nguyên Dự Án (`ProjectAssets.jsx`) với **5 tab con**: `Phiên làm việc AI`, `Kho Ảnh Tạo`, `Kho Ảnh Xử Lý`, `Đội Hình Godot`, `Bản Đồ Nền Game`.
  - `godot-testbed/`: `GodotTestbed.jsx` mô phỏng di chuyển canvas, Slot Template 15 ô (`renderSlotTemplateDialog`), nhập từ kho (`VaultAssetPickerModal.jsx`), nạp/lưu bản đồ nền (`MapVaultPickerModal.jsx`) và xuất gói `.zip` cho Godot 4.
  - `ai-settings/`, `settings/`, `offline-chat/`, `help/`: chuyển đổi `online`/`local`, tải 3 gói AI Local, cửa sổ Trợ lý AI RAG nổi và trung tâm hướng dẫn từ `docs/knowledge/`.

---

## 3. CẤU TRÚC CƠ SỞ DỮ LIỆU & QUAN HỆ 14 BẢNG

`backend/db.py` đọc `MYSQL_URL` / `DATABASE_URL` hoặc biến `SPRITE_DB_BACKEND` (`sqlite` mặc định nếu không cấu hình MySQL, hoặc `mysql` với các biến `SPRITE_DB_*`). Khi khởi động, `bootstrap_schema()` trong `backend/db_schema.py` tự tạo đầy đủ **14 bảng**, chỉ mục và đồng bộ các cột bổ sung cho cả hai dialect SQLite và MySQL:

```mermaid
erDiagram
    users ||--o{ projects : "user_id (nhóm theo owner_scope_id)"
    users ||--o{ offline_chat_sessions : "user_id"
    offline_chat_sessions ||--o{ offline_chat_messages : "session_id"

    projects ||--o{ project_sprites : "project_id"
    project_sprites ||--o{ sprite_frames : "sprite_id"

    projects ||--o{ project_ai_sessions : "project_id"
    project_sprites o|--o{ project_ai_sessions : "reference_sprite_id (SET NULL)"
    project_ai_sessions ||--o{ project_ai_session_sprites : "session_id"
    project_sprites ||--o{ project_ai_session_sprites : "sprite_id"

    projects ||--o{ workspace_single_sprites : "project_id"
    projects ||--o{ workspace_sheet_packs : "project_id"
    workspace_sheet_packs ||--o{ workspace_sheet_frames : "pack_id"

    projects ||--o{ testbed_maps : "project_id"
    projects ||--o{ testbed_characters : "project_id"
    testbed_characters ||--o{ testbed_character_frames : "character_id"
```

### Danh sách 14 bảng hiện hành

| Nhóm nghiệp vụ | Bảng | Vai trò chính |
| :--- | :--- | :--- |
| **Người dùng & Dự án** | `users` | Tài khoản, vai trò (`user`/`admin`), hồ sơ, `ai_mode` (tài khoản đăng ký mới qua `UserRepository` mặc định `'online'`; tài khoản cũ nâng cấp qua `db_schema.py` giữ mặc định `'local'`). |
| | `projects` | Dự án theo `owner_scope_id`, `normalized_name` (UNIQUE theo owner), cấu hình `api_provider`, key riêng và model tạo ảnh riêng (`image_gen_source`, `gemini_image_gen_model`, `openai_image_gen_model`). |
| **Kho 1 — Ảnh Tạo AI & Tham chiếu** | `project_sprites` | Lưu cặp `raw_image_data` và `processed_image_data`, `file_hash` SHA-256 (`uq_project_sprite_hash`), `folder_name`, `is_sheet`. |
| | `sprite_frames` | Lưu từng frame con thuộc bản ghi trong `project_sprites` (dùng cho kết quả hậu xử lý sheet AI). |
| **Kho 2 — Ảnh Đơn Workspace** | `workspace_single_sprites` | Chỉ lưu `image_data` hiện tại lúc bấm Lưu từ tab Xử lý ảnh, `file_hash` chống trùng và `processing_metadata`. |
| **Kho 3 — Ảnh Sheet Workspace** | `workspace_sheet_packs` | Metadata bộ frame đã cắt từ Workspace (`name`, `folder_name`, `file_hash` tính từ tập frame, `processing_metadata`); không lưu `sheet_image_data`. |
| | `workspace_sheet_frames` | Lưu dữ liệu nhị phân từng frame rời thuộc `pack_id`, giữ thứ tự `frame_index` và kích thước/tọa độ ô cắt. |
| **Phiên làm việc AI** | `project_ai_sessions` | Lưu `name`, `normalized_name`, `reference_sprite_id`, bản chụp JSON `analysis_data` và nguyên văn `prompt`. |
| | `project_ai_session_sprites` | Bảng liên kết N-N giữa `project_ai_sessions` và các ảnh kết quả trong `project_sprites`. |
| **Phòng Thử Nghiệm Godot 4** | `testbed_maps` | Lưu bản đồ nền của dự án (`map_image_data`), `ground_y`, `show_ground_line`, `is_active`. |
| | `testbed_characters` | Thông số nhân vật trên sân diễn (`cell_width`, `cell_height`, `fps`, `scale_ratio`, `pos_x`, `order_index`). |
| | `testbed_character_frames` | Lưu từng khung hình theo khóa slot (`down_0..4`, `side_0..4`, `up_0..4`) gắn với `character_id`. |
| **Trợ lý AI RAG** | `offline_chat_sessions` | Danh sách phiên hỏi đáp theo `user_id` (dùng chung cho cả hội thoại Online và Local). |
| | `offline_chat_messages` | Lịch sử từng lượt hỏi/trả lời, `sources_json`, `status` và `request_id` (UNIQUE theo `(session_id, request_id, role)`). |

---

## 4. CƠ CHẾ PHÂN TÁCH BA KHO ẢNH

Hệ thống tách dữ liệu ảnh lưu trong CSDL thành **3 kho độc lập** để tránh trộn ảnh tạo AI với ảnh chỉnh sửa trong Workspace và giảm lưu trùng dữ liệu nhị phân:

1. **Kho Ảnh Tạo AI (`project_sprites` + `sprite_frames` — `SpriteRepository`):**
   - Chứa ảnh tạo từ `ImageGenService` (cả bản thô từ AI và bản hậu xử lý sheet + 15 frame con) và ảnh tham chiếu được lưu từ Phiên AI.
   - Khi lưu ảnh mới từ `save_raw` hoặc Phiên AI, hệ thống tính SHA-256 (`file_hash`) theo từng `project_id` để tái sử dụng bản ghi trùng thay vì lưu lặp.
2. **Kho Ảnh Đơn Workspace (`workspace_single_sprites` — `WorkspaceSingleRepository`):**
   - Lưu ảnh đơn từ tab **Xử lý ảnh** (`POST /api/workspace/single-sprites`).
   - Theo `ensure_workspace_storage_columns()`, bảng chỉ giữ một cột ảnh `image_data` (ảnh tại thời điểm bấm Lưu), đã loại bỏ cặp cột `raw_image_data` / `processed_image_data` cũ.
3. **Kho Ảnh Sheet Workspace (`workspace_sheet_packs` + `workspace_sheet_frames` — `WorkspaceSheetRepository`):**
   - Lưu bộ frame sau khi cắt lưới/Batch Resize trong tab **Xử lý ảnh** (`POST /api/workspace/sheet-packs`).
   - Mã băm `file_hash` được tính từ toàn bộ danh sách frame theo thứ tự qua `compute_frames_bundle_hash()`; bảng cha không lưu `sheet_image_data` để tránh giữ bản ghép dư thừa.

---

## 5. CÁC LUỒNG NGHIỆP VỤ CHÍNH

### 5.1 Luồng Tạo Ảnh AI & AI Providers

1. **Phân giải cấu hình (`AiCredentialsService`):**
   - Cho `image_gen` (`resolve_image_configuration`): kiểm tra cấu hình nguồn được chỉ định hoặc lưu trong `projects.image_gen_source` (`system` | `gemini` | `openai`), đọc `gemini_image_gen_model` / `openai_image_gen_model` hoặc cấu hình hệ thống trong `.env`. Nếu thiếu key/model ở nguồn đang chọn, hệ thống báo lỗi rõ ràng, không tự rơi âm thầm sang nguồn khác.
   - Cho Vision / phân tích chung (`resolve_credentials`): áp dụng thứ tự ưu tiên **1. Request -> 2. Project DB -> 3. Biến môi trường `.env`**.
2. **Biên dịch prompt & ảnh tham chiếu:** `image_gen_prompts.py` + `image_gen_prompt_template.py` ghép prompt từ mô tả nhân vật, dữ liệu giải phẫu (ưu tiên số đo thủ công 11 thông số nếu có) và số lượng màu. Nếu prompt chứa tiếng Việt có dấu, hệ thống gọi `TranslationService` (hoặc lấy từ cache RAM) dịch sang tiếng Anh. Ảnh tham chiếu bố cục số 2 được nạp từ `backend/assets/reference_image_2/` qua `reference_image_assets.py`.
3. **Gọi Provider (`ImageGenProviderFactory`):**
   - `gemini` (`GeminiImagenProvider`)
   - `openai` (`OpenAiDalleProvider`)
   - `cloudflare` (`CloudflareWorkersAiProvider`): hỗ trợ `@cf/black-forest-labs/flux-2-klein-4b` (multipart, tự thu ảnh tham chiếu tối đa `511×511` bằng Nearest Neighbor không cắt ảnh) và `@cf/black-forest-labs/flux-1-schnell` (JSON text-only 1:1).
4. **Hậu xử lý & Lưu trữ:** `ImagePostProcessingService` khôi phục lưới pixel (`recover_native_sprite`), tách nền giả/ô cờ caro (`BackgroundMaskExtractor`), khử viền halo, dọn chấm rác, đồng bộ kích thước nhân vật theo frame chuẩn (`character_size_normalizer.py`) và ghép sheet 3×5. Sau đó `save_generated_images_to_project()` giải mã Base64 và ghi vào `project_sprites` + `sprite_frames`.

### 5.2 Luồng Phân Tích, Xử Lý Ảnh Đơn & Xử Lý Ảnh Sheet

- **Phân tích mẫu (`sprites_processing.py`):**
  - `/api/analyze`: gọi `HeuristicAnalyzer` (đo hộp bao, tìm hõm cổ `neck_y`, tỷ lệ `heads_tall`) và `HeuristicPaletteAnalyzer` (6 tiêu chí HSV, WCAG contrast, shading ramps, hue-shifting, kiểu viền) trả kết quả JSON trực tiếp (không cần API key).
  - `/api/measure-regions`: gọi `region_measure.measure_region()` tính bề rộng vùng đa giác/đoạn thẳng phục vụ đo giải phẫu thủ công 11 thông số.
- **Xử lý ảnh đơn (`Workspace` chế độ Single):** gọi `/api/detect-resolution` để ước lượng lưới pixel tự nhiên, `/api/resize` để thu nhỏ Nearest Neighbor, `/api/normalize` (`SpriteNormalizer` cắt alpha `<= 20` và neo theo `Bottom-Center` / `Center` / `Top-Left`), chỉnh sửa pixel trên canvas và lưu vào `workspace_single_sprites`.
- **Xử lý ảnh Sheet (`Workspace` chế độ Sheet):** gọi `/api/slice-sheet` (chia đều tự động hoặc nhận `manual_x_cuts`/`manual_y_cuts`, tối đa 256 frame; tùy chọn căn neo `Bottom-Center`), chạy `/api/batch-resize-sheet` nếu cần ép kích thước đồng loạt, sau đó lưu bộ frame rời vào `workspace_sheet_packs` + `workspace_sheet_frames` (hoặc tải ZIP về máy).

### 5.3 Luồng Lưu & Khôi Phục Phiên Làm Việc AI (`ai_sessions`)

```mermaid
sequenceDiagram
    participant UI as Tab Tạo Ảnh AI / Kho Tài Nguyên
    participant API as ai_sessions.py (/api/projects/{id}/ai-sessions)
    participant SVC as AiSessionService
    participant REPO as AiSessionRepository
    participant DB as SQLite / MySQL

    UI->>API: POST/PUT (name, prompt, reference_image?, analysis_data?, output_sprite_ids[])
    API->>SVC: upsert_session(db, project_id, payload)
    SVC->>SVC: Kiểm tra định dạng/kích thước ảnh tham chiếu & ownership output_sprite_ids
    SVC->>REPO: Tìm/tạo reference_sprite theo SHA-256, upsert phiên & ghi đè bảng liên kết trong 1 transaction
    REPO->>DB: COMMIT project_ai_sessions + project_ai_session_sprites
    API-->>UI: {id, project_id, name}

    UI->>API: GET /api/projects/{id}/ai-sessions/{session_id}
    API->>REPO: Đọc metadata phiên + danh sách outputs từ project_sprites/sprite_frames
    API-->>UI: Khôi phục reference_sprite_id, analysis_data, prompt, outputs (không gọi AI)
```

- Khi khôi phục phiên, Frontend (`AiSessionContext.jsx` + `sessionData.js`) nạp lại nguyên trạng ảnh tham chiếu, số đo giải phẫu, màu sắc, prompt đã lưu và gallery kết quả qua `/api/sprites/{id}/raw|processed|frames` mà không kích hoạt phân tích, dịch hoặc tạo ảnh mới.

### 5.4 Luồng Phòng Thử Nghiệm Godot Engine 4 (`GodotTestbed`)

- **Nạp nhân vật vào sân diễn:** hỗ trợ 3 đường nhập trong `GodotTestbed.jsx`:
  1. Nhập từ Sprite Sheet trên máy hoặc chuyển tiếp từ Tab khác.
  2. Ghép thủ công qua **Slot Template** (5 frame 1 hướng hoặc 15 frame 3 hướng: `down_0..4`, `side_0..4`, `up_0..4`).
  3. **Nhập từ Kho tài nguyên (`VaultAssetPickerModal.jsx`):** chỉ cho chọn từ **2 nguồn**:
     - **Kho Ảnh Tạo AI (`project_sprites`):** chỉ hiển thị phiên bản thực sự tồn tại (`raw` hoặc `processed`) để nạp vào Testbed.
     - **Kho Ảnh Sheet (`workspace_sheet_packs` + `workspace_sheet_frames`):** kiểm tra tương thích số lượng/thứ tự frame với cấu hình 5 hoặc 15 ô của Testbed rồi nạp trực tiếp từng frame rời, **không ghép lại Sheet, không cắt lại và không tự resize**.
- **Lưu & Nạp Bản đồ nền:** việc lưu bản đồ nền thực hiện thủ công qua nút **Lưu Map** (`POST /api/testbed/map` ghi vào `testbed_maps`), tải lên qua menu **Nhập từ máy** hoặc **Nhập từ kho** (`MapVaultPickerModal.jsx`); cập nhật `ground_y` đồng bộ qua `PUT /api/testbed/map/ground-y`.
- **Lưu nhân vật & Xuất Godot 4 (`.zip`):** lưu nhân vật 15 ô xuống `testbed_characters` + `testbed_character_frames`. Chức năng **Xuất gói Godot 4** (`/api/export-godot` -> `GodotExportService.export_godot_package`) nhận ảnh Sprite Sheet để xuất `character_sheet.png`, `character_frames.tres`, `Player.tscn` và `player.gd`. Với nhân vật nhập trực tiếp từ frame rời của Kho Ảnh Sheet (`isDirectFramesOnly`), nút xuất ZIP hiện **tạm thời bị vô hiệu hóa** trên UI kèm thông báo giải thích vì pipeline xuất hiện tại xuất từ sheet tổng.

---

## 6. CHẾ ĐỘ AI KÉP, OFFLINE RAG & MODEL MANAGER

### 6.1 Phân tách chế độ `online` vs `local`

- Chế độ AI được lưu theo tài khoản tại `users.ai_mode` (`ai_settings.py`, `AiModeService`) cho 3 tính năng trợ giúp: Dịch thuật, Gợi ý Prompt SSE và Trợ lý Chat RAG.
- `ai_mode_dependencies.py` (`require_local_ai`) chặn các endpoint bật tiến trình model local với mã lỗi `501` khi tài khoản đang ở chế độ `online`. Chế độ `online` và `local` không tự chuyển đổi ngầm sang nhau khi gặp lỗi.

### 6.2 Quản lý Runtime & Gói Model Local

`ModelManagerService` đọc cấu hình từ `backend/config/models_manifest.json` để tải, hủy, kiểm tra SHA-256 và xóa 3 gói độc lập:

| Gói (`pack_id`) | Thành phần | Đường dẫn dev mặc định | Cổng `llama-server` | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| `rag_chatbot` | `Qwen3.5-4B-Q4_K_M.gguf` & `bge-m3-q8_0.gguf` | `models/rag_chatbot/llm/` & `embedding/` | `8081` & `8082` | Cần runtime `llama-cpp-win-x64` (`tools/llama-cpp/`) |
| `prompt_enhancer` | `promptenhancer-7b-Q4_K_M.gguf` | `models/prompt_enhancer/` | `8080` | Cần runtime `llama-cpp-win-x64` |
| `offline_translation` | Argos Translate EN ⇄ VI (`v1.9`) | `models/translation/` | Không dùng server | Chạy trong tiến trình Python qua `argostranslate` |

`AiRuntimeManager` (`backend/services/ai_runtime_manager.py`) điều phối khởi chạy lười (`llama-server.exe`), giới hạn hàng đợi suy luận (`InferenceQueue`), kiểm tra RAM khả dụng qua `psutil` (`LOCAL_AI_MIN_FREE_RAM_MB`, mặc định `4096` MB) và tự thu hồi tiến trình nhàn rỗi bằng idle reaper chạy nền.

### 6.3 Pipeline Chatbot RAG (`backend/services/offline_chat/`)

- **Nguồn tri thức dùng chung:** cả hai chế độ `online` và `local` đều đọc tệp Markdown trong `docs/knowledge/`, nhưng lưu chỉ mục vector tách biệt tại `data/offline_rag_index/` (Local `bge-m3-q8_0`) và `data/offline_rag_index/online/` (Cloudflare `@cf/baai/bge-m3`).
- **Lập chỉ mục tăng dần (`KnowledgeIndexer`):** tính SHA-256 từng tệp Markdown trong `docs/knowledge/`, chỉ embed lại phần thay đổi rồi lưu ma trận vector L2-normalized xuống `vectors.npz` + `metadata.json`.
- **Truy vấn & Sinh câu trả lời (`OfflineChatService`):** chuẩn hóa L2 vector truy vấn, tìm đoạn có Cosine Similarity vượt ngưỡng, giới hạn ngân sách ký tự ngữ cảnh và stream SSE từ `Qwen3.5-4B` (chế độ `local`) hoặc Groq `openai/gpt-oss-120b` (chế độ `online`), đồng thời lưu bền vững vào `offline_chat_sessions` / `offline_chat_messages`.

---

## 7. XÁC THỰC, PHÂN QUYỀN & BẢO MẬT

- **Mật khẩu (`backend/core/security.py`):** băm bằng `bcrypt` (có muối ngẫu nhiên). Khi đăng nhập tài khoản cũ lưu plaintext trong CSDL, `verify_password()` hỗ trợ kiểm tra qua `hmac.compare_digest` và đánh dấu `needs_rehash=True` để tự nâng cấp sang Bcrypt.
- **JWT HS256:** `resolve_jwt_secret()` (`backend/secret_storage.py`) ưu tiên biến `JWT_SECRET_KEY`, nếu trống thì tự sinh khóa 256-bit lưu tại `.jwt_secret` trong thư mục dữ liệu người dùng. Thời hạn mặc định `ACCESS_TOKEN_EXPIRE_MINUTES=1440`.
- **Bảo vệ API Key lưu cục bộ:** `protect_secret()` / `reveal_secret()` hỗ trợ mã hóa bằng Windows DPAPI (`dpapi:v1:`) khi `SPRITE_ENCRYPT_SECRETS=true` trên Windows.
- **Xác thực & Kiểm soát truy cập (`backend/api/dependencies.py`):**
  - `get_current_user_optional` ưu tiên giải mã JWT Bearer token trong header `Authorization`; **hiện vẫn giữ nhánh fallback đọc `user_id`/`role`/`admin_role` từ Query parameter để tương thích ngược**.
  - `require_admin_user` kiểm tra `role == "admin"` (401/403).
  - `check_project_access` và `check_sprite_access` xác minh quyền sở hữu tài nguyên theo từng dự án (Admin hoặc dự án công khai `user_id IS NULL` mới được phép ngoài chủ sở hữu).
- **Tài khoản mẫu & Giới hạn tải:**
  - `backend/development_seed.py` chỉ khởi tạo/đồng bộ `admin` và `origin@gmail.com` khi `APP_ENV != production` (hoặc `SPRITE_ENABLE_DEMO_ACCOUNTS=true`).
  - `backend/api/load_control.py` áp dụng giới hạn kích thước upload (`MAX_UPLOAD_MB`), kích thước lưới sheet (tối đa 256 frame), rate limiting và semaphore đồng thời cho tác vụ xử lý ảnh.

---

## 8. TRẠNG THÁI TRIỂN KHAI & NỢ KỸ THUẬT

### 8.1 Chức năng đã triển khai hoàn chỉnh
- Toàn bộ 14 bảng CSDL trên cả SQLite và MySQL, phân tách 3 kho ảnh và Phiên làm việc AI.
- Phân tích hình học & bảng màu 0-token, Workspace Single + Sheet (cắt thủ công tối đa 256 frame, Batch Resize, Pixel Editor), tạo ảnh AI kèm hậu xử lý sheet 3×5 (Gemini, OpenAI, Cloudflare Workers AI), Godot Testbed (nhập từ Kho Tạo AI / Kho Sheet, quản lý Map thủ công, xuất ZIP chuẩn Godot 4 cho nguồn sheet) và chế độ AI `online`/`local` + RAG + Model Manager.

### 8.2 Hạn chế & Nợ kỹ thuật đã ghi nhận trong mã nguồn
1. **Độ bão hòa chưa tính trọng số diện tích (`backend/core/metrics/palette_analyzer.py`):** `_calculate_saturation_and_contrast()` đang lấy trung bình cộng trên các màu độc nhất (`hsv_colors`) thay vì nhân trọng số số pixel.
2. **Độ tương phản lấy cực trị toàn ảnh (`backend/core/metrics/palette_analyzer.py`):** lấy `lum_max` và `lum_min` trên toàn sprite nên sprite có viền tối luôn cho chỉ số tương phản cao.
3. **Nhánh fallback query parameters trong xác thực (`backend/api/dependencies.py`):** `get_current_user_optional` vẫn giữ đọc `user_id` / `role` từ query string bên cạnh JWT Bearer nhằm tương thích ngược.
4. **Xuất ZIP cho nhân vật frame rời trong Godot Testbed:** `GodotTestbed.jsx` tạm khóa nút xuất ZIP với nhân vật có `isDirectFramesOnly` (nạp trực tiếp từ frame rời của Kho Ảnh Sheet) vì `GodotExportService` hiện xuất từ một tấm sheet đầu vào.
5. **Trạng thái theo dõi Git phát hiện trong lần rà soát:** tệp `backend/repositories/workspace_asset_repository.py` đang tồn tại ở trạng thái untracked trong working tree dù đã được `SpriteWorkspaceService` import sử dụng.

---

## 9. HƯỚNG DẪN MỞ RỘNG & KIỂM THỬ

### 9.1 Điểm mở rộng chính
- **Thêm Provider Vision:** tạo lớp kế thừa `BaseAiProvider` trong `backend/providers/` và đăng ký vào `AiProviderFactory._registry` trong `backend/providers/factory.py`.
- **Thêm Provider Tạo ảnh AI:** tạo lớp kế thừa `BaseImageGenProvider` trong `backend/providers/image_gen/` và đăng ký vào `ImageGenProviderFactory._registry` trong `backend/providers/image_gen/factory.py`.
- **Thêm tiêu chí đo màu / hình học:** bổ sung helper trong `backend/core/metrics/palette_analyzer.py` hoặc `heuristic_analyzer.py`, cập nhật schema tại `backend/schemas/character/palette.py`.
- **Thêm gói hoặc thay đổi model AI Local:** cập nhật `backend/config/models_manifest.json` và ánh xạ slot trong `backend/services/local_ai_config.py`.

### 9.2 Chạy kiểm thử và kiểm tra build
```bash
# Kiểm thử Backend (Python unittest, chạy độc lập trên SQLite)
python -m unittest discover -s tests -p "test_*.py" -v

# Kiểm thử logic & hook Frontend (Node built-in test runner)
node --test tests/frontend/*.mjs

# Kiểm tra đóng gói Frontend (React 18 + Vite 6)
npm --prefix frontend run build
```
*(Ghi chú: không chạy các lệnh trên trong các bước chỉ rà soát tài liệu; cấu hình môi trường mẫu chi tiết xem tại [.env.example](../.env.example).)*
