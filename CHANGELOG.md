# Nhật Ký Thay Đổi (Changelog)

Mọi thay đổi đáng chú ý của dự án **Sprite Normalizer & AI Studio** đều được ghi nhận tại tệp này theo chuẩn [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/) và quy tắc đánh số phiên bản [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-01

Phiên bản phát hành chính thức đầu tiên của **Sprite Normalizer & AI Studio** (`VERSION: 1.0.0`).

### Đã thêm
- **Xử lý & Chuẩn hóa Sprite 2D (0-token):** Cắt viền trong suốt (Alpha Trim), căn điểm neo (`Bottom-Center`, `Center`, `Top-Left`), dò lưới pixel tự nhiên (`recover_native_sprite`), thu nhỏ giữ nét Nearest Neighbor, cắt Sprite Sheet tự động hoặc chỉnh đường cắt thủ công (tối đa 256 frame), ép kích thước hàng loạt (`Batch Resize`) và bộ công cụ vẽ Pixel Art trên canvas (`Pencil`, `Bucket`, `Eyedropper`, `Eraser`, `Undo/Redo`).
- **Phân tích Giải phẫu & Bảng màu:** Đo thủ công 11 thông số đoạn thẳng Point-to-Point, đánh dấu vùng che khuất, tìm hõm cổ (`neck_y`) và trích xuất 6 tiêu chí màu sắc không gian HSV (kỷ nguyên 8/16/32-bit, màu chủ đạo, cel-shading, hue-shifting, kiểu viền, độ bão hòa và tương phản WCAG).
- **Tạo ảnh AI & Hậu xử lý Sheet 3×5:** Hỗ trợ cấu hình linh hoạt theo dự án hoặc hệ thống cho Google Gemini, OpenAI (và endpoint tương thích) cùng Cloudflare Workers AI (`flux-2-klein-4b`, `flux-1-schnell`); tự động khôi phục lưới pixel, tách nền giả/ô cờ caro, khử viền halo, dọn chấm rác, đồng bộ tỷ lệ nhân vật qua các frame và ghép sheet 3×5.
- **Phiên làm việc AI (`ai_sessions`):** Lưu, cập nhật và khôi phục nguyên trạng phiên phân tích/tạo ảnh theo dự án (`project_ai_sessions`, `project_ai_session_sprites`) gồm ảnh tham chiếu, số đo giải phẫu, bảng màu, prompt và gallery kết quả mà không gọi lại AI.
- **Kho Tài Nguyên phân tách 3 kho ảnh:** Quản lý riêng biệt **Kho Ảnh Tạo AI** (`project_sprites`, `sprite_frames`), **Kho Ảnh Đơn Workspace** (`workspace_single_sprites`) và **Kho Ảnh Sheet Workspace** (`workspace_sheet_packs`, `workspace_sheet_frames`) kèm chống trùng lặp bằng mã băm SHA-256 và chuẩn hóa tên Unicode (`normalized_name`).
- **Phòng Thử Nghiệm Godot Engine 4 (`GodotTestbed`):** Chạy thử chuyển động theo cấu hình 5 frame (1 hướng) hoặc 15 frame (3 hướng), Slot Template 15 ô, nhập từ Kho Tài Nguyên (Kho Ảnh Tạo AI chọn bản gốc/đã xử lý hoặc Kho Ảnh Sheet nạp trực tiếp frame rời), lưu bản đồ nền thủ công (`Lưu Map`), nạp bản đồ từ máy hoặc từ kho (`MapVaultPickerModal`) và xuất trọn gói `.zip` (`character_sheet.png`, `character_frames.tres`, `Player.tscn`, `player.gd`).
- **Chế độ AI kép (`online` | `local`) & Chatbot RAG:** Chuyển đổi theo từng tài khoản giữa **Online API** (Groq dịch 2 chiều, Groq SSE gợi ý prompt, Chatbot RAG Groq `openai/gpt-oss-120b` + Cloudflare `@cf/baai/bge-m3`) và **AI Local** (`Argos Translate`, `Hunyuan PromptEnhancer 7B`, `Qwen3.5-4B` + `BGE-M3 Local` qua `AiRuntimeManager` và `ModelManagerService` tải 3 gói theo nhu cầu có kiểm tra SHA-256); dùng chung kho tri thức Markdown tại `docs/knowledge/`.
- **Cơ sở dữ liệu & Hạ tầng triển khai:** Hỗ trợ mặc định **SQLite** (chạy ngay không cần cài máy chủ CSDL) và tùy chọn **MySQL 8+** với khởi tạo/đồng bộ lược đồ 14 bảng tự động (`backend/db_schema.py`), tiện ích khởi chạy cục bộ (`setup.bat`, `run.bat`, `run.py`), đóng gói `Dockerfile` + `railway.json` và quy trình CI/CD trên GitHub Actions (`.github/workflows/ci.yml`, `.github/workflows/release.yml`).
- **Kiểm thử & Tài liệu:** Bộ kiểm thử đơn vị/tích hợp Backend (`unittest`) và kiểm thử logic/hook Frontend (`node:test`) cùng tài liệu kiến trúc (`docs/ARCHITECTURE.md`) và hướng dẫn sử dụng (`docs/knowledge/`).

### Bảo mật
- Băm mật khẩu người dùng bằng `bcrypt` kèm cơ chế tự động nâng cấp mật khẩu plaintext cũ khi đăng nhập; xác thực phiên bằng JWT (`HS256`) và phân quyền Admin RBAC + kiểm soát sở hữu tài nguyên theo dự án (`check_project_access`, `check_sprite_access`).
- Hỗ trợ bảo vệ API Key lưu cục bộ trên Windows bằng DPAPI (`SPRITE_ENCRYPT_SECRETS=true`), giới hạn upload/rate limiting (`load_control.py`), tắt mặc định tài khoản demo ở môi trường `production`, hoàn thiện `.gitignore` / `.env.example` và quét thông tin nhạy cảm (`secret-scan`) trong CI.

### Ghi chú phát hành
- Với nhân vật được nạp trực tiếp từ frame rời của **Kho Ảnh Sheet** vào `GodotTestbed` (không ghép sheet tổng), tính năng xuất gói `.zip` tạm thời được khóa trên giao diện; các nguồn nhập từ Sprite Sheet hoặc Slot Template vẫn xuất bình thường.
