# Hướng Dẫn Bắt Đầu: Tổng Quan Ứng Dụng, Tài Khoản & Quản Lý Dự Án

## 1. Giới Thiệu Chung & Quy Trình Cho Người Mới

### Ứng dụng Sprite Normalizer & AI Studio dùng để làm gì?

**Câu hỏi tương tự:** Phần mềm này làm được những gì? Tôi không biết lập trình hay vẽ giỏi có dùng được không?

**Sprite Normalizer & AI Studio** là công cụ giúp bạn tạo, đo đạc, cắt khung và chuẩn hóa nhân vật đồ họa Pixel Art cho game 2D (đặc biệt tương thích với Godot Engine 4). Bạn **không cần biết lập trình** vẫn có thể sử dụng hoàn chỉnh các tính năng chính:
- Đo đạc tỷ lệ nhân vật và trích xuất bảng màu từ ảnh mẫu.
- Nhờ AI vẽ tấm Sprite Sheet nhân vật từ câu mô tả tiếng Việt hoặc tiếng Anh.
- Cắt tách từng khung hình hoạt họa, căn chỉnh chân đứng thẳng hàng để nhân vật không bị giật khi chạy, và chỉnh sửa trực tiếp từng điểm ảnh (pixel).
- Chạy thử nhân vật di chuyển 4 hướng trên bản đồ mẫu và xuất trọn gói `.zip` để đưa thẳng vào Godot 4.

### Người dùng mới nên bắt đầu từ đâu và thao tác theo thứ tự nào?

**Câu hỏi tương tự:** Lần đầu mở ứng dụng tôi phải làm gì trước? Quy trình làm một nhân vật game từ đầu đến cuối gồm mấy bước?

Nếu bạn mới dùng lần đầu, hãy đi theo đúng **6 bước** sau:
1. **Đăng nhập hoặc Đăng ký tài khoản** bằng email `@gmail.com` ở màn hình đầu tiên.
2. **Tạo dự án mới** tại màn hình **Dự án**, sau đó bấm mở dự án đó lên.
3. *(Tùy chọn, nếu muốn dùng AI tạo ảnh)* Vào mục **Cài đặt dự án** trên thanh menu bên trái để kiểm tra xem hệ thống đã có sẵn cấu hình hay cần nhập API Key (Google Gemini hoặc OpenAI), và đảm bảo công tắc AI đang **Bật**.
4. **Phân tích ảnh mẫu (không bắt buộc):** Vào tab **Phân tích Sprite**, tải một ảnh mẫu để đo tỷ lệ vóc dáng và lấy bảng màu, rồi bấm **Chuyển sang Tạo ảnh AI** hoặc chuyển sang **Xử lý ảnh**.
5. **Tạo hoặc xử lý ảnh:** Dùng tab **Tạo ảnh AI** để sinh Sprite Sheet mới, hoặc vào thẳng tab **Xử lý ảnh** nếu bạn đã có sẵn ảnh nhân vật trên máy để cắt lưới, thu nhỏ và căn điểm neo chân.
6. **Chạy thử & Xuất game:** Đưa bộ ảnh sang tab **Thử nghiệm Godot** để điều khiển thử bằng phím `W A S D` / mũi tên và bấm xuất tệp `.zip` cho Godot 4.

### Tôi cần chuẩn bị những gì trước khi sử dụng ứng dụng?

**Câu hỏi tương tự:** Cần chuẩn bị ảnh hay tài khoản gì không? Có bắt buộc phải có API Key mới dùng được không?

Tùy vào mục đích sử dụng, bạn chỉ cần chuẩn bị:
- **Nếu chỉ cắt ảnh, chuẩn hóa, vẽ pixel, đo giải phẫu và thử nghiệm Godot:** Bạn **không cần API Key** và **không cần mạng Internet cho bước xử lý ảnh**. Chỉ cần có sẵn tệp ảnh nhân vật định dạng **PNG, JPG hoặc WebP** (khuyên dùng PNG nền trong suốt).
- **Nếu muốn dùng chức năng Tạo ảnh AI:** Cần có kết nối Internet và cấu hình API Key tạo ảnh (dùng khóa mặc định hệ thống nếu đã thiết lập sẵn trong `.env`, hoặc nhập khóa riêng của Google Gemini / OpenAI trong **Cài đặt dự án**).
- **Nếu muốn dùng Dịch Anh ⇄ Việt, Nâng cao Prompt và Trợ Lý AI:** Ở chế độ **Mặc định (Online API)** cần cấu hình khóa Groq/Cloudflare trong `.env` của máy chủ; ở chế độ **Nhà phát triển (AI Local)** cần tải các gói model về máy trong mục **Cài đặt**.

---

## 2. Tài Khoản, Hồ Sơ Cá Nhân & Phân Quyền

### Cách đăng ký tài khoản mới và tại sao hệ thống báo lỗi tên tài khoản?

**Câu hỏi tương tự:** Tạo tài khoản thế nào? Tại sao tôi nhập tên đăng nhập bị báo đỏ không đăng ký được?

Ở màn hình đăng nhập ban đầu, chuyển sang tab **Đăng ký** và điền:
1. **Họ**, **Tên đệm** (tùy chọn) và **Tên** (bắt buộc — dùng để hiển thị trên thanh bên trái).
2. **Tên tài khoản:** Bắt buộc phải có định dạng **Gmail hợp lệ kết thúc bằng `@gmail.com`** (ví dụ: `nguyenvana@gmail.com`). Nếu thiếu `@gmail.com` hoặc viết sai cú pháp, hệ thống sẽ báo lỗi ngay lập tức.
3. **Mật khẩu** và **Xác nhận mật khẩu** (hai ô phải khớp nhau).
4. Bấm nút đăng ký — hệ thống sẽ tạo tài khoản và tự động đăng nhập cho bạn.

*Lưu ý:* Tài khoản mới tạo mặc định được đặt ở chế độ **Online API**.

### Làm sao đổi ảnh đại diện, sửa họ tên, đổi Gmail hoặc đổi mật khẩu?

**Câu hỏi tương tự:** Nút chỉnh sửa hồ sơ cá nhân ở đâu? Ảnh đại diện tối đa mấy MB?

Để chỉnh sửa thông tin cá nhân:
1. Nhấp chuột vào **khung ảnh đại diện và tên tài khoản** ở góc dưới cùng bên trái thanh điều hướng (Sidebar).
2. Hộp thoại **Hồ Sơ & Cài Đặt Tài Khoản** sẽ mở ra, cho phép bạn:
   - **Đổi ảnh đại diện:** Chọn ảnh PNG, JPG, SVG hoặc WebP từ máy tính (dung lượng **tối đa 4 MB**).
   - **Sửa Họ, Tên đệm, Tên** và **Tên tài khoản Gmail** (tài khoản thường vẫn bắt buộc giữ đuôi `@gmail.com`).
   - **Đổi mật khẩu:** Phải nhập đúng **Mật khẩu hiện tại**, sau đó nhập **Mật khẩu mới** và **Xác nhận mật khẩu mới**.
3. Bấm **Lưu thay đổi** để cập nhật. Để thoát tài khoản, bấm biểu tượng **Đăng xuất** ngay cạnh thẻ tài khoản ở đáy thanh bên trái.

### Giao diện Người dùng thường và Quản trị viên (Admin) khác nhau thế nào?

**Câu hỏi tương tự:** Tại sao đăng nhập vào chỉ thấy mục Quản lý tài khoản mà không thấy Dự án?

Hệ thống phân tách rõ hai vai trò:
- **Người dùng thường:** Khi ở ngoài dự án thấy 3 mục ở thanh bên trái: **Dự án**, **Cài đặt** và **Hướng dẫn**. Khi mở một dự án, thanh bên trái chuyển sang 6 tab làm việc: **Phân tích Sprite**, **Tạo ảnh AI**, **Xử lý ảnh**, **Kho tài nguyên**, **Thử nghiệm Godot**, và **Cài đặt dự án**.
- **Quản trị viên (Admin):** Chỉ hiển thị duy nhất màn hình **Quản lý tài khoản** để quản trị danh sách người dùng trong hệ thống, không mở không gian làm việc dự án.

---

## 3. Quản Lý Dự Án & Lưu Trữ Dữ Liệu

### Cách tạo, tìm kiếm, mở và xóa dự án? Xóa dự án có khôi phục được không?

**Câu hỏi tương tự:** Tạo dự án mới ở đâu? Đổi cách xem lưới và danh sách dự án thế nào? Xóa nhầm dự án có mất hết ảnh không?

Tại màn hình **Dự án** (màn hình đầu tiên sau khi đăng nhập tài khoản thường):
- **Tạo dự án:** Bấm nút tạo dự án mới, nhập tên dự án (**tối đa 255 ký tự**) và xác nhận.
- **Tìm kiếm & đổi chế độ xem:** Gõ tên vào ô *Tìm kiếm bản vẽ dự án theo tên...* để lọc nhanh, hoặc bấm nút chuyển đổi giữa chế độ **Thẻ lưới (Grid)** và **Danh sách (List)**.
- **Mở dự án:** Nhấp vào thẻ dự án để vào không gian làm việc 6 tab. Muốn quay lại danh sách, bấm nút **← Quay lại danh sách dự án** ở thanh trên cùng.
- **Xóa dự án:** Bấm nút xóa trên thẻ dự án và xác nhận. **Cảnh báo:** Xóa dự án sẽ xóa vĩnh viễn toàn bộ dữ liệu bên trong (ảnh sprite, bộ frame, nhân vật Godot, bản đồ nền, hồ sơ preset, cấu hình API của dự án đó) và **không thể khôi phục**.

### Dữ liệu dự án, ảnh và nhân vật của tôi được lưu ở đâu?

**Câu hỏi tương tự:** Ảnh tôi tải lên hay tạo ra có bị mất khi tắt trình duyệt không? Ứng dụng lưu dữ liệu vào SQLite hay MySQL?

Mọi dự án, tài khoản, hồ sơ phân tích, ảnh sprite (gốc và đã xử lý), bộ 15 frame, nhân vật Godot, bản đồ nền và lịch sử trò chuyện Trợ Lý AI đều được **lưu cố định trong cơ sở dữ liệu** của hệ thống:
- **Mặc định dễ dùng:** Lưu tại tệp SQLite cục bộ `sprite_normalizer.db` ngay trong thư mục dự án (chạy ngay không cần cài đặt máy chủ CSDL riêng).
- **Chế độ máy chủ (khi cấu hình `SPRITE_DB_BACKEND=mysql`):** Lưu trong cơ sở dữ liệu MySQL theo cấu hình `.env`.

Ngoài ra:
- Khi bạn tải lại cùng một ảnh gốc vào cùng một dự án, hệ thống kiểm tra mã băm **SHA-256** để tự động tái sử dụng và **tránh lưu trùng lặp**.
- Khi chuyển qua lại giữa 6 tab bên trong cùng một dự án, ứng dụng **giữ nguyên trạng thái đang làm dở** ở từng tab (không bị mất ảnh hay chữ đang gõ). Tuy nhiên, nếu bạn tải lại trang trình duyệt (`F5`) hoặc quay ra ngoài danh sách dự án, các thao tác **chưa bấm Lưu** sẽ không còn.
