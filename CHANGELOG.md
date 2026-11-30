# Nhật Ký Thay Đổi (Changelog)

Mọi thay đổi đáng chú ý của dự án **Sprite Normalizer & AI Studio** đều được ghi nhận tại tệp này theo chuẩn [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/) và quy tắc đánh số phiên bản [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Đã thêm
- Bộ quy trình CI/CD trên GitHub Actions: `.github/workflows/ci.yml` (kiểm thử Backend, build Frontend, kiểm tra Docker build và quét thông tin nhạy cảm) và `.github/workflows/release.yml` (đóng gói bản Web Local Portable `.zip` kèm `SHA256SUMS.txt` khi đẩy tag `v*`).
- Nguồn quản lý phiên bản thống nhất tại tệp `VERSION` và `backend/version.py`.
- Kho tri thức FAQ đầy đủ cho người dùng mới tại `docs/knowledge/` dùng chung cho Chatbot RAG Online và AI Local.

### Đã thay đổi
- Cập nhật `Dockerfile` và `.dockerignore` để đưa `docs/knowledge/` vào Docker image và loại bỏ hoàn toàn model nặng, tệp bí mật và dữ liệu tạm khỏi build context.
- Bổ sung `healthcheckPath: "/api/health"` vào `railway.json` phục vụ kiểm tra sức khỏe dịch vụ trên Railway.

### Đã sửa
- Cập nhật mock path HTTP trong `tests/test_reference_image_2_packaging.py` khớp với `backend.providers.image_gen.base._post`.

## [1.0.0] - 2026-11-30

### Đã thêm
- **Xử lý & Chuẩn hóa Sprite 2D (0-token):** Cắt viền Alpha Trim, điểm neo `Bottom-Center / Center / Top-Left`, dò lưới pixel tự nhiên, cắt Sprite Sheet tự động & chỉnh đường cắt thủ công (tối đa 256 frame), ép độ phân giải hàng loạt (Batch Resize) và bộ công cụ vẽ Pixel Art.
- **Phân tích Giải phẫu & Màu sắc:** Đo đoạn thẳng thủ công 11 thông số, đánh dấu che khuất và trích xuất bảng màu/chỉ số HSV.
- **Tạo ảnh AI & Hậu xử lý 3×5:** Hỗ trợ Google Gemini, OpenAI và Cloudflare Workers AI kèm hậu xử lý tách nền, khử viền halo và ghép Sprite Sheet 3×5.
- **Chế độ AI Online & AI Local:** Hỗ trợ chuyển đổi theo tài khoản giữa **Online API** (Groq dịch 2 chiều, Groq SSE gợi ý Prompt, Chatbot RAG Online Groq 120B + Cloudflare `@cf/baai/bge-m3`) và **AI Local** (Argos Translate, Hunyuan 7B, Qwen3.5-4B + BGE-M3 Local, quản lý 3 gói tải theo nhu cầu qua Model Manager).
- **Kho Tài Nguyên & Phòng Thử Nghiệm Godot 4:** Quản lý 4 danh mục tài nguyên theo dự án, thử nghiệm di chuyển 4 hướng, Slot Template 15 ô và xuất trọn gói `.zip` tương thích Godot Engine 4.
