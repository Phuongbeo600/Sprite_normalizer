# Phiên AI: ảnh Phân tích riêng và xoá phiên

## Phạm vi
- Trong chi tiết phiên có nút Xoá phiên, hỏi xác nhận. Chỉ xoá bản lưu phiên và liên kết; ảnh trong kho giữ nguyên.
- Ảnh gốc Phân tích và bản chụp số đo/màu được lưu riêng với ảnh tham chiếu Tạo ảnh. Mở lại khôi phục đúng từng tab.
- Không xoá/reset dữ liệu cũ. Migration chỉ thêm cột nullable analysis_sprite_id và analysis_snapshot (TEXT trên SQLite, LONGTEXT trên MySQL). Client cũ cập nhật mà không gửi trường mới sẽ giữ nguyên dữ liệu Phân tích đã lưu.
- Phiên cũ vẫn khôi phục theo ảnh tham chiếu như trước; không tự tạo lại ảnh gốc đã thiếu. Chi tiết phiên cũ ghi rõ chưa lưu ảnh Phân tích riêng.
- Chặn lưu khi ảnh chưa đọc xong kích thước; lưu và xoá không chạy đồng thời.

## Kiểm chứng
- Backend: 385 bài unittest đạt, CSDL tạm/in-memory. Bao gồm migration lặp lại không đổi hàng cũ, xoá giữ ảnh, kiểm tra quyền và rollback khi lỗi commit.
- Frontend: 16 bài thuộc phiên AI đạt (8 cũ và 8 bổ sung), gồm nạp hai ảnh, khôi phục số đo, đợi đọc ảnh, khoá lưu/xoá và xác nhận xoá.
- Toàn bộ frontend: 86/110 đạt; 24 lỗi trùng đúng các lỗi trên bản gốc trước khi sửa (78/102 đạt). Không phát sinh lỗi mới.
- Vite build đạt; còn cảnh báo chunk lớn và URL wallpaper xử lý lúc chạy như trước. Không kiểm thử xoá trên dữ liệu người dùng thật.

## Các lỗi frontend có sẵn được giữ nguyên ngoài phạm vi
- Hồ sơ báo lỗi hết phiên đăng nhập thay vì coi là tải thành công danh sách rỗng
- Hồ sơ báo lỗi mất kết nối thay vì coi là tải thành công danh sách rỗng
- Hồ sơ báo lỗi phản hồi lỗi không có JSON thay vì coi là tải thành công danh sách rỗng
- changing projects cancels stale work and duplicate submissions do not send requests
- chuyển dự án hạ khung kết quả đang mở để không che form của dự án mới
- chuyển sang dự án có cấu hình hợp lệ sẽ xóa lỗi cấu hình của dự án trước
- hook timeout clears loading and permits an explicit retry
- invalid generation payload releases loading without adding broken gallery entries
- kho tài nguyên chỉ tải một đợt khi mở, tải lại khi quay lại tab và không tải khi ẩn
- kết quả tự mở khi tạo thành công; sửa prompt và xem lại không mất nội dung hoặc ảnh
- loading clears after errors and retry displays actual provider and model
- lỗi nhập key vào model được hiển thị thay vì báo sẵn sàng hoặc thiếu key chung chung
- nhận sheet không tự lưu; chỉ lưu khi người dùng bấm Lưu nhân vật và giữ id cũ khi cập nhật
- nút tạo ảnh gửi đồng thời ảnh mẫu và prompt chính đến backend
- nạp bộ frame chuyển tiếp bảo toàn biên, dữ liệu xuất ZIP và lưu kho
- phiên tạo ảnh giữ nguồn mặc định hệ thống để giao diện hiển thị
- status timeout clears configuration loading and reports its cause
- tests\frontend\godot_vault_picker.mjs
- thay sheet ghi ảnh mới theo id cũ và dữ liệu đã lưu ghép được sau tải lại
- tạo thành công lần tiếp theo đưa ảnh mới lên trước và mở lại khung kết quả
- tạo ảnh báo lỗi API và không gửi prompt rỗng
- tạo ảnh giữ payload một ảnh vuông, đồng bộ prompt và thêm kết quả mới lên trước
- ép frame giữ biên gốc và dùng kích thước mới cho ZIP, tên gói và lưu kho
- đang tạo lại và khi lỗi giữ form mở, không xóa ảnh kết quả cũ
