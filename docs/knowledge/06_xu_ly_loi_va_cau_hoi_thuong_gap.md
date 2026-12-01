# Xử Lý Lỗi Thường Gặp & Câu Hỏi Khắc Phục Sự Cố

## 1. Lỗi Nút Không Bấm Được & Khóa Chức Năng

### Tại sao nút "Bắt Đầu Rèn Đúc Ảnh Sprite" không bấm được?

**Câu hỏi tương tự:** Nút tạo ảnh bị mờ không click được? Không bấm tạo ảnh AI được thì làm sao?

Nút **Bắt Đầu Rèn Đúc Ảnh Sprite** trong tab **Tạo ảnh AI** sẽ bị vô hiệu hóa trong 2 trường hợp:
1. **Ô mô tả (Prompt) đang trống:** Bạn cần nhập ít nhất một mô tả nhân vật vào ô **Mô tả nhân vật / Sprite cần tạo (Prompt)** thì nút mới sáng lên.
2. **Đang trong quá trình sinh ảnh:** Hãy chờ lượt tạo ảnh hiện tại hoàn tất.

Nếu tạo ảnh báo thiếu key hoặc model, vào **Cài đặt dự án** và kiểm tra nguồn đang dùng. Chọn **Mặc định hệ thống** thì quản trị viên cần cấu hình đủ provider/key/model trong `.env`. Chọn **Google Gemini/OpenAI** thì nhập key và model riêng của bên đó rồi bấm **Lưu cấu hình**. Backend kiểm tra trước khi lưu; nếu thất bại sẽ hiện hộp thoại và giữ cấu hình cũ. Hệ thống không tự chuyển sang nguồn khác khi key trống hoặc bị lỗi.

### Tại sao nút "Dịch", "Nâng cao Prompt" hoặc "Cắt frame hoạt họa" bị mờ?

**Câu hỏi tương tự:** Không bấm được nút dịch? Nút Cắt frame hoạt họa bị khóa? Nút Đo đoạn thẳng thủ công không bấm được?

Mỗi nút bị mờ đều do thiếu điều kiện đầu vào hoặc đang có tác vụ khác chạy:
- **Nút `Dịch ➔ EN/VI` hoặc `Nâng cao Prompt` bị mờ:** Do ô Prompt đang để trống, hoặc hệ thống đang dịch / đang chạy gợi ý / đang nạp model AI Local.
- **Nút `Đo đoạn thẳng thủ công` (tab Phân tích Sprite) bị mờ:** Bạn chưa bấm **Chọn ảnh sprite mẫu** để nạp ảnh vào.
- **Nút `Cắt frame hoạt họa` (tab Xử lý ảnh) bị mờ:** Do chưa mở ảnh, đang có thao tác khác chạy, hoặc lưới bạn nhập không hợp lệ (tổng `Số hàng × Số cột` vượt quá **256 frame**, hoặc ảnh quá nhỏ so với số hàng/cột).
- **Nút cỡ nét `1px / 2px / 3px` trên thanh công cụ vẽ bị mờ:** Bạn đang chọn công cụ **Rê khung nhìn (`H`)** hoặc **Hút màu (`I`)** — hãy chuyển sang **Bút vẽ (`B`)** hoặc **Cục tẩy (`E`)**.

---

## 2. Lỗi Chế Độ Online API, AI Local & Trợ Lý AI

### Trợ Lý AI báo "Online · Thiếu cấu hình" hoặc thiếu biến `.env` thì xử lý thế nào?

**Câu hỏi tương tự:** Chatbot Online không chạy được? Thiếu `GROQ_API_KEY` hoặc `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` là lỗi gì?

Khi ở chế độ **Mặc định (Online API)**, Trợ Lý AI cần đủ cấu hình trong tệp `.env` ở thư mục gốc dự án để kết nối Groq (trả lời) và Cloudflare Workers AI (tìm kiếm tài liệu):
- `GROQ_API_KEY`: Khóa API từ Groq (dùng chung cho Dịch, Nâng cao Prompt và Chatbot Online).
- `CLOUDFLARE_API_TOKEN` và `CLOUDFLARE_ACCOUNT_ID` (chuỗi 32 ký tự hex): Dùng cho Embedding `@cf/baai/bge-m3`.

**Cách xử lý:**
1. Mở tệp `.env` (tham khảo mẫu `.env.example`), điền đúng các biến bị báo thiếu trên banner cảnh báo của cửa sổ **Trợ Lý AI**.
2. Khởi động lại máy chủ Backend, sau đó bấm **Làm mới** trong ngăn thông số của **Trợ Lý AI**.
3. *Mẹo:* Nếu không muốn cấu hình API Online, bạn có thể ra mục **Cài đặt** (ngoài dự án) chuyển sang chế độ **Nhà phát triển (AI Local)** và tải gói **Chatbot RAG Offline**.

### Tại sao xuất hiện thông báo "Tính năng này chỉ khả dụng ở chế độ AI Local" (lỗi 501)?

**Câu hỏi tương tự:** Bấm bật model local báo lỗi 501? Tại sao không thấy nút "AI Local: Bật (8080)" hay bảng Quản lý gói AI Local?

Đây là cơ chế bảo vệ có chủ đích của ứng dụng:
- Khi tài khoản đang ở chế độ **Mặc định (Online API)**, hệ thống **ẩn hoàn toàn** các nút khởi động model Local (như `AI Local: Bật (8080)`, `Khởi động Qwen3.5-4B` và bảng **Quản Lý Gói AI Local**) và chặn các yêu cầu khởi chạy model trên máy để không tốn RAM ngoài ý muốn.
- Nếu bạn thực sự muốn dùng model chạy trên máy, hãy quay lại màn hình ngoài dự án → chọn **Cài đặt** → đổi **Chế độ AI** sang **Nhà phát triển (AI Local)**.

### Ở chế độ AI Local, máy bị chậm, thiếu RAM hoặc báo thiếu model thì làm sao?

**Câu hỏi tương tự:** Chatbot Local báo chưa có model? Máy giật lag khi chạy Qwen hoặc Hunyuan? Giải phóng RAM thế nào?

1. **Báo thiếu model Local:** Ra ngoài danh sách dự án → mở mục **Cài đặt** → vào **Quản Lý Gói AI Local** để bấm tải gói còn thiếu (*Chatbot RAG Offline*, *Prompt Enhancer Offline* hoặc *Dịch thuật Offline*). Sau khi tải xong, có thể bấm kiểm tra tính toàn vẹn SHA-256 ngay trên thẻ gói.
2. **Máy bị nặng hoặc báo không đủ RAM:**
   - Trong cửa sổ **Trợ Lý AI**, bấm biểu tượng thanh trượt → bấm nút **Giải phóng RAM** để tắt `Qwen3.5-4B` khi không dùng nữa.
   - Trong tab **Tạo ảnh AI**, bấm nút **AI Local: Bật (8080)** để tắt `Hunyuan 7B` sau khi đã gợi ý xong prompt.
   - Tránh bật đồng thời cả Prompt Enhancer 7B và Chatbot RAG 4B trên máy dưới 16 GB RAM; nếu máy cấu hình yếu, nên chuyển sang chế độ **Mặc định (Online API)**.

---

## 3. Lỗi Chất Lượng Ảnh, Cắt Lưới & Lưu/Xuất Kết Quả

### Nhân vật bị giật, nhảy lên xuống hoặc lệch chân khi chạy hoạt họa thì sửa thế nào?

**Câu hỏi tương tự:** Tại sao khi chạy thử trong Godot nhân vật bị rung lắc? Làm sao để tất cả các frame đứng thẳng hàng?

Nguyên nhân phổ biến là các khung hình chưa cùng điểm neo chân hoặc lưới cắt ban đầu bị lệch:
1. Đưa tấm Sprite Sheet vào tab **Xử lý ảnh** (chế độ **Sprite Sheet**).
2. Tick chọn **Chỉnh đường cắt thủ công** nếu khoảng cách giữa các nhân vật không đều, kéo đường cắt ôm gọn từng khung.
3. Tick chọn **Căn tâm & neo chân (Bottom-Center)** trước khi bấm **Cắt frame hoạt họa**.
4. Nếu kích thước từng ô quá lớn hoặc không đồng chuẩn, chạy thêm **Ép độ phân giải frame (Batch Resize)** về chuẩn như `48×48` hoặc `64×64`.
5. Bấm **Lưu bộ Frame vào Thư mục** rồi nạp lại vào **Thử nghiệm Godot** để kiểm tra với lớp hiển thị **Origin** (điểm neo chân) và **Guidelines**.

### Ảnh AI bị dính nền trắng/ô cờ caro hoặc chấm rác pixel thì xử lý ra sao?

**Câu hỏi tương tự:** Xóa nền thừa và đốm rác trên ảnh sprite ở đâu? Làm sao làm sạch viền nhân vật?

Hệ thống đã có bộ hậu xử lý tự động cho ảnh sinh từ tab **Tạo ảnh AI** (tự tách nền ngoài, hốc giữa hai chân, khử viền halo và lọc chấm rác). Nếu vẫn còn sót vài điểm ảnh thừa hoặc bạn dùng ảnh tải từ bên ngoài:
1. Mở ảnh trong tab **Xử lý ảnh**.
2. Phóng to ảnh, bật **Lưới ô pixel** để nhìn rõ từng ô vuông.
3. Chọn **Cục tẩy (`E`)** (cỡ 1px hoặc 2px) để xóa các chấm rác thừa về trong suốt, hoặc chọn **Thùng sơn (`G`)** / **Bút vẽ (`B`)** kết hợp **Hút màu (`I`)** để tô lại các điểm bị lem.
4. Chạy **Chuẩn hóa khung & điểm neo** (với ảnh đơn) hoặc **Cắt frame hoạt họa** (với Sprite Sheet) rồi tải về.

### Tại sao tôi tải ảnh lên nhưng hệ thống báo "Ảnh này đã tồn tại trong dự án"?

**Câu hỏi tương tự:** Tải ảnh lên bị báo trùng lặp có phải lỗi không? Ảnh có bị mất không?

Đây **không phải là lỗi**. Hệ thống tính mã nhận diện duy nhất (**SHA-256**) cho mỗi ảnh gốc bạn tải vào dự án. Nếu bạn nạp lại đúng tệp ảnh đã từng lưu trước đó trong cùng dự án, ứng dụng sẽ tự động tái sử dụng bản ghi cũ để tiết kiệm dung lượng cơ sở dữ liệu và tránh tạo nhiều bản sao trùng lặp trong **Kho tài nguyên**.

### Tôi tạo ảnh hoặc chỉnh sửa xong nhưng tải lại trang (F5) thì bị mất?

**Câu hỏi tương tự:** Làm sao để không bị mất công sức khi đóng trình duyệt? Khi nào dữ liệu mới thực sự được lưu?

Khi bạn chuyển qua lại giữa 6 tab bên trong cùng một dự án, ứng dụng tự động giữ nguyên giao diện đang làm dở. Tuy nhiên, nếu bạn tải lại trang (`F5`), đóng trình duyệt hoặc bấm quay ra ngoài danh sách dự án, các thay đổi **chưa bấm lưu** sẽ biến mất. Hãy nhớ:
- **Ở tab Xử lý ảnh (Sprite Sheet):** Bấm **Lưu bộ Frame vào Thư mục** (để lưu vào Kho tài nguyên) hoặc **Tải tất cả (ZIP)** về máy.
- **Ở tab Xử lý ảnh (Ảnh đơn):** Bấm **Tải ảnh PNG** nếu cần bản sao trên máy tính.
- **Ở tab Cài đặt dự án & Hồ sơ cá nhân:** Luôn bấm **Lưu cấu hình** / **Lưu thay đổi** sau khi chỉnh sửa.
- **Ở tab Thử nghiệm Godot:** Bấm xác nhận khi ghép **Slot Template** để lưu nhân vật vào cơ sở dữ liệu dự án, và bấm **Xuất gói Godot 4** để tải tệp `.zip` sao lưu.
