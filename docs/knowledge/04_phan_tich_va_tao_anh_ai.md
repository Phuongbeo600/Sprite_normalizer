# Hướng Dẫn Sử Dụng: Phân Tích Sprite & Tạo Ảnh AI (Phòng Rèn Ảnh AI)

## 1. Tab Phân Tích Sprite (Đo Giải Phẫu & Bảng Màu)

### Tab "Phân tích Sprite" dùng để làm gì và hoạt động có tốn phí AI không?

**Câu hỏi tương tự:** Phân tích giải phẫu sprite là gì? Tab Phân tích có cần API Key hay Internet không?

Tab **Phân tích Sprite** giúp bạn bóc tách kích thước, tỷ lệ vóc dáng và bảng màu từ một ảnh nhân vật mẫu (định dạng **PNG, JPG hoặc WebP**). Toàn bộ quá trình đo đạc hình học và phân tích màu sắc chạy bằng Python thuần trên máy, **không tốn token AI** và **không cần API Key**.

Cách sử dụng cơ bản:
1. Bấm nút **Chọn ảnh sprite mẫu** ở góc trên bên phải để nạp ảnh.
2. Hệ thống hiển thị ảnh mẫu ở cột trái (kèm kích thước `Rộng × Cao px` trên thanh tiêu đề) và bảng chỉ số ở cột phải.
3. Bạn có thể đo thủ công tỷ lệ vóc dáng, xem bảng màu trích xuất, sau đó bấm **Chuyển sang Tạo ảnh AI** (để truyền ảnh mẫu + số đo + số lượng màu sang làm chuẩn sinh ảnh) hoặc bấm nút chuyển sang **Xử lý ảnh** (kèm toàn bộ bảng màu vừa trích xuất).

### Tính năng "Đo đoạn thẳng thủ công" (11 thông số) dùng thế nào và khi nào cần dùng?

**Câu hỏi tương tự:** Đo giải phẫu thủ công là gì? Tại sao nên đo 11 thông số? Nếu bộ phận bị áo choàng che mất thì đánh dấu thế nào?

Khi bạn muốn AI vẽ nhân vật mới có **đúng tỷ lệ vóc dáng** (đầu to kiểu chibi, hay thân cao kiểu hiệp sĩ) giống ảnh mẫu, hãy dùng nút **Đo đoạn thẳng thủ công** trong thẻ **Kích thước & Tỷ lệ giải phẫu**:
1. Bấm **Đo đoạn thẳng thủ công** để mở bàn đo trực tiếp trên ảnh gốc.
2. Kéo các đoạn thẳng theo hướng dẫn màu sắc cho các bộ phận (tối đa **11 thông số** thuộc 6 nhóm: Toàn thân, Đầu, Thân, Vai & Hông, Tay, Chân — ví dụ: *Chiều cao toàn thân*, *Chiều cao đầu*, *Chiều rộng đầu*, *Chiều cao thân*, *Chiều rộng thân*, *Chiều rộng vai*...).
3. Nếu một bộ phận bị mũ, áo choàng hoặc giáp che kín không đo được, hãy đánh dấu **Che khuất** cho thông số đó thay vì đo đoán.
4. Quay lại màn hình chính của tab, các số đo thủ công sẽ được hiển thị và **ưu tiên đưa vào câu lệnh mẫu (Prompt Template)** khi bạn bấm **Chuyển sang Tạo ảnh AI**.

### Các chỉ số bảng màu và giải phẫu hiển thị trong tab Phân tích có ý nghĩa gì?

**Câu hỏi tương tự:** Tỷ lệ vóc dáng tính theo "đầu" nghĩa là gì? Chỉ số màu sắc HSV, WCAG, ramps có tác dụng gì?

- **Chiều cao nhân vật & Tỷ lệ vóc dáng (số đầu):** Cho biết nhân vật cao bao nhiêu pixel và thân cao gấp mấy lần chiều cao đầu (ví dụ: ~2 đầu là dáng Chibi dễ thương, ~3–4 đầu là dáng game Pixel cổ điển).
- **Khung đầu (`W × H`) & Khung thân (`W × H`):** Kích thước vùng đầu và thân được ước lượng dựa trên vị trí hõm cổ (`neck_y`).
- **Bảng màu & Phong cách Pixel Art:** Trích xuất các ô màu chủ đạo (swatches) cùng các chỉ số màu không gian HSV (độ bão hòa trung bình, độ tương phản WCAG, số dải đổ bóng — ramps, mức dịch sắc độ — hue-shifting). Khi bạn bấm nút chuyển sang **Xử lý ảnh**, toàn bộ bảng màu này sẽ được nạp sẵn vào cột **Bảng màu** để bạn vẽ chỉnh sửa đồng bộ tông màu.

---

## 2. Tab Tạo Ảnh AI (Phòng Rèn Ảnh AI)

### Cách sử dụng tab "Tạo ảnh AI" để vẽ nhân vật Pixel Art?

**Câu hỏi tương tự:** Làm sao tạo ảnh nhân vật bằng AI? Viết mô tả tiếng Việt có tạo ảnh được không?

Tab **Tạo ảnh AI** (Phòng Rèn Ảnh AI) cho phép bạn sinh ảnh nhân vật Pixel Art / Sprite Sheet từ mô tả văn bản (Prompt):
1. Kiểm tra huy hiệu trạng thái ở góc trên bên phải xem đã hiện **Đã cấu hình** (nhà cung cấp và tên model) hay đang báo **Chưa nạp API Key**.
2. Nhập mô tả nhân vật vào ô **Mô tả nhân vật / Sprite cần tạo (Prompt)**.
   - *Ví dụ:* `Hiệp sĩ Dark Fantasy phong cách pixel art 16-bit, mặc giáp thép đen viền tím phát sáng, cầm trường kiếm ánh bạc`.
3. *(Tùy chọn)* Dùng nút **Nâng cao Prompt** để AI gợi ý thêm chi tiết trang phục, phụ kiện, hoặc nút **Dịch ➔ EN / Dịch ➔ VI** để kiểm tra bản tiếng Anh.
4. Bấm nút **Bắt Đầu Rèn Đúc Ảnh Sprite** và chờ hệ thống sinh ảnh kèm hậu xử lý.

*Lưu ý về tiếng Việt:* Bạn hoàn toàn có thể nhập mô tả **tiếng Việt có dấu**. Khi bấm tạo ảnh, hệ thống tự động nhận diện văn bản tiếng Việt có dấu và dịch sang tiếng Anh trước khi gửi đến mô hình tạo ảnh (hoặc lấy ngay bản tiếng Anh đã lưu trong bộ nhớ đệm RAM nếu bạn vừa bấm dịch trước đó). Lưu ý hệ thống hiện chỉ tự nhận diện tiếng Việt **có dấu** (tiếng Việt không dấu sẽ không được tự dịch).

### Nút "Dịch ➔ EN / Dịch ➔ VI" và "Nâng cao Prompt" khác nhau thế nào?

**Câu hỏi tương tự:** Nâng cao Prompt có làm hỏng kích thước hay bố cục sprite không? Bấm dịch qua lại nhiều lần có tốn nhiều API không?

Ngay phía trên ô nhập mô tả có hai công cụ hỗ trợ viết Prompt:
- **Nút `Dịch ➔ EN` / `Dịch ➔ VI`:** Dịch nội dung trong ô mô tả qua lại giữa tiếng Việt và tiếng Anh. Hệ thống lưu **bộ nhớ đệm RAM hai chiều** riêng cho chế độ Online và Local, nên khi bạn bấm đổi qua lại giữa bản tiếng Việt và tiếng Anh mà không sửa chữ, ứng dụng lấy lại ngay từ RAM **không tốn thêm lượt gọi API**.
- **Nút `Nâng cao Prompt`:** Nhờ AI gợi ý bổ sung chi tiết về ngoại hình, trang phục, vũ khí, phụ kiện và chất liệu theo luồng chữ chạy trực tiếp (streaming). AI chỉ làm giàu phần mô tả nhân vật, **không tự ý thay đổi kích thước hay bố cục lưới sprite**. Sau khi gợi ý hiện ra ở khung bên dưới, bạn có thể dịch thử bản gợi ý, bấm **Áp dụng** để đưa vào ô Prompt chính, **Thử lại**, **Dừng** hoặc **Đóng**.

### Làm sao cải thiện chất lượng ảnh AI khi kết quả chưa đúng ý?

**Câu hỏi tương tự:** Ảnh AI tạo ra bị sai dáng, thừa chi tiết hoặc không giống mẫu thì sửa thế nào? Cách viết prompt Pixel Art đẹp?

Để ảnh sinh ra sạch, đúng phong cách game và dễ cắt frame:
1. **Mô tả rõ ràng, ngắn gọn từng lớp:** Nêu rõ *nhân vật là ai* + *trang phục chính* + *màu chủ đạo* + *vũ khí/phụ kiện nhỏ*. Tránh nhồi nhét quá nhiều hiệu ứng ánh sáng phức tạp hoặc nền cảnh rườm rà.
2. **Dùng ảnh mẫu và đo giải phẫu trước:** Nạp ảnh tham chiếu ở tab **Phân tích Sprite**, đo các thông số quan trọng (như chiều cao toàn thân, chiều cao đầu, bề rộng vai) rồi bấm **Chuyển sang Tạo ảnh AI** để hệ thống bám theo độ phân giải gốc (`W × H`) và tỷ lệ nhân vật.
3. **Tận dụng nút `Nâng cao Prompt`:** Bắt đầu bằng 1 câu ngắn tiếng Việt (ví dụ: *"Pháp sư đội mũ chóp tím cầm gậy gỗ"*), bấm **Nâng cao Prompt** để AI viết thành mô tả rõ nét hơn, rồi chỉnh lại vài chi tiết theo ý bạn.
4. **Hậu xử lý bổ sung trong tab Xử lý ảnh:** Nếu ảnh sau khi sinh vẫn còn vài pixel lem hoặc hơi lệch ô, hãy bấm chuyển sang **Xử lý ảnh** để dùng **Chỉnh đường cắt thủ công** và **Cục tẩy (`E`) / Bút vẽ (`B`)** tinh chỉnh nhanh.

### Sau khi tạo ảnh AI xong, tôi có thể làm gì tiếp với kết quả?

**Câu hỏi tương tự:** Ảnh AI tạo xong có tự lưu không? Làm sao đưa ảnh AI sang cắt lưới hoặc chạy thử Godot?

Khi ảnh tạo xong, khung kết quả sẽ mở rộng để bạn thao tác ngay:
- **Phóng to xem chi tiết:** Nhấp vào ảnh kết quả để mở hộp thoại xem rõ từng pixel.
- **Tải ảnh PNG:** Tải trực tiếp ảnh gốc (raw) hoặc ảnh sheet đã qua hậu xử lý về máy tính.
- **Chuyển sang Xử lý ảnh (Workspace):** Đưa thẳng ảnh sang tab **Xử lý ảnh** để cắt lưới, chỉnh đường cắt thủ công, ép độ phân giải hoặc sửa pixel.
- **Chuyển sang Thử nghiệm Godot:** Đưa thẳng ảnh sang tab **Thử nghiệm Godot** để điều khiển chạy thử.
- **Mở Kho tài nguyên:** Ảnh tạo thành công đã được hệ thống tự động lưu vào **Kho tài nguyên → Kho Ảnh Sprite** của dự án để bạn dùng lại bất cứ lúc nào.
