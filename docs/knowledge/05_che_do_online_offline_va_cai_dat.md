# Hướng Dẫn Cấu Hình: Chế Độ Online vs AI Local, Cài Đặt Dự Án & Trợ Lý AI

## 1. So Sánh Chế Độ Online API và AI Local

### Chế độ "Mặc định (Online API)" và "Nhà phát triển (AI Local)" khác nhau như thế nào?

**Câu hỏi tương tự:** Online và Offline khác nhau gì? Tôi nên chọn chế độ Online API hay AI Local? Chuyển chế độ AI ở đâu?

Ứng dụng có 2 chế độ chạy cho nhóm 3 tính năng AI trợ giúp (**Dịch Anh ↔ Việt**, **Nâng cao Prompt** và **Trợ Lý AI / Chatbot RAG**), được chọn tại mục **Cài đặt** (khi ở ngoài danh sách dự án):

| Chức năng | Mặc định — Online API | Nhà phát triển — AI Local |
| :--- | :--- | :--- |
| **Dịch Anh ↔ Việt** | Dùng Groq API (`openai/gpt-oss-20b`), phản hồi nhanh, nhẹ máy | Dùng Argos Translate chạy trên máy, không cần Internet sau khi tải gói |
| **Nâng cao Prompt** | Dùng Groq API truyền chữ trực tiếp | Dùng model Hunyuan PromptEnhancer 7B chạy trên máy (cổng 8080) |
| **Trợ Lý AI (Chatbot)** | Dùng Groq (`openai/gpt-oss-120b`) + Cloudflare Embedding (`@cf/baai/bge-m3`) | Dùng Qwen3.5-4B (cổng 8081) + BGE-M3 Local (cổng 8082) chạy trên máy |
| **Yêu cầu cấu hình** | Cần Internet và khóa trong `.env`, **không tốn RAM/ổ cứng tải model** | Cần tải gói model (vài GB) và máy có đủ RAM trống |
| **Quản lý gói AI Local** | Ẩn hoàn toàn cho gọn giao diện | Hiển thị bảng **Quản Lý Gói AI Local** để tải/kiểm tra/xóa gói |

- **Lời khuyên cho người mới:** Nên chọn **Mặc định (Online API)** nếu máy tính RAM dưới 16 GB hoặc muốn dùng nhanh không phải tải file nặng. Chỉ chuyển sang **Nhà phát triển (AI Local)** khi bạn muốn chạy hoàn toàn không cần Internet và máy đủ RAM/ổ cứng.
- Lựa chọn chế độ được **lưu riêng theo từng tài khoản** và áp dụng ngay cho yêu cầu AI tiếp theo. Chế độ Online **không tự động chuyển sang Local** khi mất mạng hoặc thiếu cấu hình, và ngược lại.

---

## 2. Cài Đặt Dự Án & Quản Lý API Key

### Làm sao cấu hình API Key tạo ảnh (Google Gemini / OpenAI) cho từng dự án?

**Câu hỏi tương tự:** Nhập API Key ở đâu? Tại sao trong mục Cài đặt chung không có chỗ nhập API Key? Cách kiểm tra key còn hoạt động không?

Trong Sprite Normalizer & AI Studio, **mỗi dự án có thể dùng một API Key tạo ảnh riêng** (không nhập ở mục Cài đặt chung bên ngoài). Cách cấu hình:
1. Mở dự án bạn muốn thiết lập, sau đó chọn tab **Cài đặt dự án** trên thanh menu bên trái.
2. Chọn nhà cung cấp muốn dùng: **Google Gemini** hoặc **OpenAI** (nếu dùng dịch vụ tương thích OpenAI, có thể điền thêm **Base URL**; mặc định là `https://api.openai.com/v1`).
3. Dán API Key vào ô nhập (nếu dự án đã lưu key trước đó, hệ thống sẽ che bớt ký tự key để bảo mật và hiện nút để thay đổi).
4. Bấm **Kiểm tra kết nối** để xác minh key hợp lệ trước khi dùng.
5. Bấm **Lưu cấu hình** để lưu riêng cho dự án này.

*Lưu ý về thứ tự ưu tiên khóa:* Nếu dự án có lưu API Key riêng, hệ thống sẽ ưu tiên dùng **key riêng của dự án**. Nếu dự án chưa nhập key riêng nhưng máy chủ đã cấu hình sẵn khóa mặc định trong tệp `.env` (ví dụ Google Gemini, OpenAI hoặc Cloudflare Workers AI), màn hình **Tạo ảnh AI** sẽ tự nhận **nguồn mặc định của hệ thống**.

### Công tắc "Bật / Tắt tính năng AI" trong Cài đặt dự án có tác dụng gì?

**Câu hỏi tương tự:** Tại sao tab Tạo ảnh AI có chữ "Tắt" màu đỏ và ổ khóa? Chế độ an toàn AI là gì?

Ở đầu màn hình **Cài đặt dự án** có một công tắc **Bật / Tắt toàn bộ chức năng AI** của riêng dự án đó:
- Khi bạn **Tắt**, trạng thái được lưu ngay lập tức: tab **Tạo ảnh AI** sẽ hiện huy hiệu ổ khóa **Tắt** và nút **Bắt Đầu Rèn Đúc Ảnh Sprite** bị khóa để tránh bấm nhầm làm tốn lượt gọi API.
- Các công cụ không gọi API ngoài như **Phân tích Sprite**, **Xử lý ảnh**, **Kho tài nguyên** và **Thử nghiệm Godot** vẫn hoạt động bình thường.
- Để mở lại, vào **Cài đặt dự án** và gạt công tắc AI sang **Bật**.

---

## 3. Quản Lý Gói AI Local (Khi Chọn Chế Độ Nhà Phát Triển)

### Các gói AI Local gồm những gói nào và cần bao nhiêu dung lượng, RAM?

**Câu hỏi tương tự:** Tải model offline ở đâu? Máy tôi cần bao nhiêu RAM và dung lượng ổ cứng để chạy AI Local?

Khi bạn chọn chế độ **Nhà phát triển (AI Local)** trong mục **Cài đặt**, bảng **Quản Lý Gói AI Local (Tải Theo Nhu Cầu)** sẽ hiện ra (kèm thông số **RAM trống**, **Ổ đĩa trống** và trạng thái **Runtime AI Local**) với **3 gói độc lập**:
1. **Chatbot RAG Offline:** Gồm *Qwen3.5-4B* (~2,55 GB, khuyến nghị tối thiểu 5 GB RAM) và *BGE-M3 Embedding* (~605 MB, tối thiểu 1,5 GB RAM). Cần tự động tải kèm Runtime `llama-server`.
2. **Prompt Enhancer Offline:** Gồm *Hunyuan PromptEnhancer 7B* (~4,3 GB, khuyến nghị tối thiểu 8,5 GB RAM). Cần tự động tải kèm Runtime `llama-server`.
3. **Dịch thuật Offline (EN ⇄ VI):** Gồm *Argos Translate* (~100 MB, tối thiểu 512 MB RAM). Nhẹ, không cần Runtime `llama-server`.

Bạn chỉ cần tải gói nào bạn thật sự dùng. Hệ thống tự tải Runtime (khi cần) và kiểm tra mã toàn vẹn **SHA-256** tự động.

### Có thể đổi thư mục lưu model AI Local sang ổ đĩa khác không?

**Câu hỏi tương tự:** Ổ C bị đầy, làm sao chuyển thư mục lưu model sang ổ D hoặc ổ E? Tại sao ô đổi thư mục bị khóa không gõ được?

Bạn hoàn toàn có thể đổi thư mục lưu trữ:
1. Vào **Cài đặt** (ở chế độ **AI Local**), tìm mục **Thư mục lưu trữ model AI Local**.
2. Nhập đường dẫn thư mục mới (ví dụ: `D:\SpriteModels`) và bấm **Lưu thư mục**. Hệ thống sẽ tự động nhận diện các file model đã có sẵn trong thư mục đó.
3. *Tại sao ô nhập bị khóa?* Khi đang có gói **đang tải xuống** hoặc có **model AI Local đang chạy trong RAM**, hệ thống tạm khóa ô đổi thư mục để tránh lỗi tệp. Hãy chờ tải xong hoặc tắt model đang chạy rồi đổi lại.

---

## 4. Sử Dụng Trợ Lý AI (Chatbot Ở Góc Dưới Phải)

### Cách mở và sử dụng Trợ Lý AI hỏi đáp ngay trong ứng dụng?

**Câu hỏi tương tự:** Nút Trợ Lý AI ở góc màn hình dùng để làm gì? Cách xem lịch sử chat và mở rộng khung chat?

Ở góc dưới cùng bên phải màn hình luôn có nút bong bóng **Trợ Lý AI** (kèm chấm tròn màu báo trạng thái sẵn sàng/đang tải/lỗi). Nhấp vào để mở cửa sổ trò chuyện (bạn có thể thu gọn lại bất cứ lúc nào mà không mất cuộc hội thoại đang mở):
- **Tạo cuộc trò chuyện mới:** Bấm biểu tượng thêm cuộc trò chuyện trên thanh tiêu đề cửa sổ chat.
- **Lịch sử cuộc trò chuyện:** Bấm biểu tượng đồng hồ (**Lịch sử**) để xem lại, đổi tên hoặc xóa các đoạn chat cũ.
- **Mở rộng / Thu nhỏ cửa sổ:** Bấm biểu tượng phóng to để đọc câu trả lời dài dễ hơn.
- **Bảng thông số (biểu tượng thanh trượt):**
  - Ở chế độ **Online API:** Hiển thị 3 thẻ trạng thái (**LLM Groq**, **Embedding Cloudflare**, **Kho tri thức**) cùng nút **Làm mới** và **Cập nhật chỉ mục**.
  - Ở chế độ **AI Local:** Hiển thị trạng thái **Qwen3.5-4B**, **BGE-M3**, **RAM trống**, cùng nút **Khởi động Qwen3.5-4B**, **Giải phóng RAM** và **Cập nhật chỉ mục**.

### Khi nào cần bấm nút "Cập nhật chỉ mục" trong Trợ Lý AI?

**Câu hỏi tương tự:** Kho tri thức báo "Cần đồng bộ" là gì? Tại sao Chatbot chưa biết tài liệu mới thêm vào `docs/knowledge/`?

Trợ Lý AI (cả bản **Online API** và **AI Local**) đều đọc chung nguồn tài liệu Markdown trong thư mục `docs/knowledge/` nhưng lưu hai chỉ mục tìm kiếm tách biệt nhau (`data/offline_rag_index/online/` cho Online và `data/offline_rag_index/` cho Local).
- Khi tài liệu trong `docs/knowledge/` vừa được thêm mới hoặc chỉnh sửa, thẻ **Kho tri thức** sẽ báo **Cần đồng bộ**.
- Bạn chỉ cần mở biểu tượng thanh trượt trên cửa sổ **Trợ Lý AI** và bấm **Cập nhật chỉ mục**. Sau khi đồng bộ xong, trạng thái sẽ chuyển sang **Đã đồng bộ** và Trợ Lý AI sẽ trả lời dựa trên kiến thức mới nhất.
