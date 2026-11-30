# Hướng Dẫn Sử Dụng: Xử Lý Ảnh, Cắt Sprite Sheet & Chuẩn Hóa (Tab Xử Lý Ảnh)

## 1. Tổng Quan Tab Xử Lý Ảnh (Workspace)

### Tab "Xử lý ảnh" dùng để làm gì và có những chế độ nào?

**Câu hỏi tương tự:** Workspace dùng để làm gì? Sự khác nhau giữa chế độ Ảnh đơn và Sprite Sheet là gì? Tôi nên chọn chế độ nào?

Tab **Xử lý ảnh** (nằm trên thanh menu bên trái khi đã mở dự án) là bàn làm việc giúp bạn chỉnh sửa, thu nhỏ, căn chỉnh và cắt ảnh nhân vật Pixel Art mà không cần dùng AI (hoạt động hoàn toàn ngoại tuyến). Tab này có 2 chế độ làm việc chính:

- **Ảnh đơn (Single):** Dùng khi ảnh của bạn chỉ chứa **một hình nhân vật duy nhất**. Bạn có thể thu nhỏ kích thước, khôi phục độ phân giải pixel gốc, cắt viền thừa và căn điểm neo.
- **Sprite Sheet:** Dùng khi ảnh của bạn là **một tấm bảng lớn chứa nhiều khung hình hoạt họa** xếp theo hàng và cột (ví dụ: 3 hàng × 5 cột = 15 khung hình bước đi). Bạn có thể cắt rời từng khung, phát thử hoạt họa, ép kích thước hàng loạt và lưu/xuất bộ khung.

---

## 2. Xử Lý Ảnh Đơn (Thu Nhỏ, Cắt Viền & Điểm Neo)

### Chức năng "Thu nhỏ ảnh (Resize)" và "Khôi phục độ phân giải thật" hoạt động thế nào?

**Câu hỏi tương tự:** Làm sao thu nhỏ ảnh pixel không bị mờ? Khôi phục độ phân giải thật là gì? Tùy chọn Khóa tỷ lệ khung hình có tác dụng gì?

Khi bạn mở một ảnh ở chế độ **Ảnh đơn**, ứng dụng sẽ tự động dò lưới pixel gốc của ảnh. Trong bảng bên phải ở mục **Thu nhỏ ảnh (Resize)**:

1. Nhập **Rộng (px)** và **Cao (px)** mong muốn (tối thiểu 1 px, tối đa theo kích thước ảnh gốc hoặc 512 px).
2. Giữ tick **Khóa tỷ lệ khung hình** nếu muốn ảnh không bị méo (khi bạn đổi chiều rộng, chiều cao sẽ tự tính theo đúng tỷ lệ cũ). Bỏ tick nếu muốn tự chỉnh tự do cả hai chiều.
3. Bấm nút **Thu nhỏ ảnh** (hoặc **Khôi phục độ phân giải thật** nếu kích thước bạn nhập trùng với lưới pixel tự nhiên mà hệ thống vừa dò ra).

*Lưu ý:* Ứng dụng dùng thuật toán giữ cạnh sắc nét (Nearest Neighbor) nên ảnh Pixel Art sau khi thu nhỏ vẫn giữ đúng từng ô vuông pixel, không bị nhòe.

### "Chuẩn hóa & Điểm neo" (Alpha Trim & Anchor) có ý nghĩa gì? Nên chọn điểm neo nào?

**Câu hỏi tương tự:** Điểm neo Bottom-Center, Center, Top-Left khác nhau thế nào? Alpha Trim là gì? Tại sao nhân vật trong game bị nhấp nhô lên xuống?

Chức năng **Chuẩn hóa & Điểm neo** thực hiện hai việc tự động:
1. **Cắt viền trong suốt thừa (Alpha Trim):** Tự động quét bỏ phần nền trong suốt dư thừa và các hạt bụi mờ sát mép (pixel có độ mờ rất thấp `alpha <= 20`) để tìm khung bao gọn nhất quanh nhân vật.
2. **Đặt nhân vật lên khung chuẩn theo Điểm neo (Anchor):** Bạn chọn kích thước khung đích (**Rộng**, **Cao** từ 1 đến 512 px) và bấm **Chuẩn hóa khung & điểm neo**.

Cách chọn **Điểm neo (Anchor)**:
- **Dưới và giữa (`Bottom-Center` — Khuyên dùng cho game):** Đặt chân nhân vật nằm chính giữa mép dưới khung. Đây là chuẩn tốt nhất cho nhân vật đứng/đi trên mặt đất để các khung hình không bị nhảy lên xuống.
- **Chính giữa (`Center`):** Đặt nhân vật vào đúng tâm khung hình, phù hợp cho vật phẩm, biểu tượng, đạn bay hoặc quái bay.
- **Góc trên bên trái (`Top-Left`):** Gắn nhân vật sát góc trên trái, thường dùng cho thành phần giao diện (UI) hoặc ô gạch bản đồ.

### Tại sao cần cắt sát khung và chuẩn hóa điểm neo trước khi đưa nhân vật vào game?

**Câu hỏi tương tự:** Cắt viền thừa có cắt vào người nhân vật không? Làm chuẩn hóa điểm neo để làm gì? Tại sao nhân vật quay đầu trái phải bị giật?

"Cắt viền thừa" (Alpha Trim) **chỉ cắt bỏ phần khoảng trống trong suốt dư thừa và bụi mờ xung quanh**, hoàn toàn **không cắt vào người nhân vật**, rồi dán lại nhân vật vào đúng vị trí chuẩn trên khung mới. Việc này giải quyết 4 lỗi phổ biến khi làm game 2D (như Godot 4):
1. **Hết giật và nhảy lên xuống:** Chân nhân vật ở mọi khung hình đều đứng cố định tại đúng một điểm trên mặt đất.
2. **Khớp hộp va chạm (Hitbox / Collision):** Nhân vật không bị đứng lệch so với tường hoặc va chạm ảo từ xa.
3. **Lật hướng trái/phải mượt mà (Flip H):** Vì nhân vật nằm chính giữa trục ngang nên khi quay đầu không bị nhảy cóc sang vị trí khác.
4. **Dễ ghép Sprite Sheet đồng đều:** Mọi khung hình có cùng kích thước chuẩn (ví dụ `64 × 64 px`), bỏ khoảng trống dư thừa và đưa vào game cắt lưới chính xác ngay.

### "Chuẩn hóa & Điểm neo" có tự động thu nhỏ hay phóng to nhân vật không?

**Câu hỏi tương tự:** Bỏ nhân vật nhỏ vào khung 64x64 nó có tự phóng to lên không? Chuẩn hóa điểm neo có resize nhân vật không?

Chức năng này **chỉ tự thu nhỏ khi nhân vật lớn hơn khung đích**, và **không tự phóng to khi nhân vật nhỏ hơn khung**:
- **Nếu nhân vật to hơn khung đích** (ví dụ nhân vật sau khi cắt viền là `100 × 128 px`, khung đích `64 × 64 px`): Hệ thống tự thu nhỏ giữ nguyên tỷ lệ xuống `50 × 64 px` bằng thuật toán giữ nét pixel (Nearest Neighbor) rồi dán vào khung `64 × 64 px`.
- **Nếu nhân vật nhỏ hơn khung đích** (ví dụ nhân vật `32 × 40 px`, khung đích `64 × 64 px`): Hệ thống **giữ nguyên kích thước `32 × 40 px`** và chỉ thêm khoảng trống trong suốt xung quanh cho đủ `64 × 64 px`. Cách này tránh tình trạng tư thế ngồi/cúi bị phóng to bất thường làm lệch tỷ lệ cơ thể so với tư thế đứng.

### "Chuẩn hóa & Điểm neo" khác gì với "Thu nhỏ ảnh" và "Hậu xử lý ảnh API tạo ảnh AI"?

**Câu hỏi tương tự:** Chuẩn hóa điểm neo có giống xử lý ảnh gốc API tạo ảnh trả về không? Khi nào dùng Resize, khi nào dùng Chuẩn hóa điểm neo?

Ba cơ chế này phục vụ các mục đích khác nhau:
- **Thu nhỏ ảnh (Resize):** Chỉ ép kích thước toàn bộ bức ảnh hiện có (kể cả khoảng trống thừa), không cắt viền và không căn lại vị trí nhân vật.
- **Chuẩn hóa & Điểm neo (tab Xử lý ảnh):** Dành cho **1 ảnh đơn** (đã có nền trong suốt) để tự cắt khoảng trống thừa, thu nhỏ nếu tràn khung và đặt nhân vật vào đúng điểm neo bạn chọn (`Bottom-Center`, `Center`, `Top-Left`). Không tách nền trắng hay ô cờ caro.
- **Hậu xử lý ảnh gốc API trả về (tab Tạo ảnh AI):** Chạy **tự động** cho **cả tấm Sprite Sheet 3×5 (15 frame)** thô do AI sinh ra — bao gồm khôi phục lưới pixel thật, tự tách nền giả/ô cờ caro, đục hốc giữa hai chân, khử viền halo, dọn chấm rác, đồng bộ kích thước nhân vật cả 15 frame (bám theo ảnh mẫu nếu có), neo chân `Bottom-Center` rồi ghép lại thành sheet sạch.

### Làm sao so sánh ảnh trước và sau khi xử lý, và tải ảnh đơn về máy?

**Câu hỏi tương tự:** Cách xem lại ảnh gốc sau khi chuẩn hóa? Làm thế nào để lưu ảnh đơn đã xử lý?

Sau khi bấm **Thu nhỏ ảnh** hoặc **Chuẩn hóa khung & điểm neo**, mục **Kết quả xử lý** sẽ hiện ra ở bảng bên phải:
- Bấm chuyển qua lại giữa hai nút **Ảnh gốc** và **Kết quả** để so sánh trực tiếp trên bàn vẽ.
- Bấm nút **Tải ảnh PNG** để tải tệp ảnh kết quả dạng PNG nền trong suốt về máy tính (tên tệp mặc định dạng `ten_anh-processed.png`).
- Ngoài ra, ảnh gốc và ảnh đã xử lý còn được hệ thống tự động lưu vào **Kho tài nguyên** của dự án đang mở.

---

## 3. Cắt Lưới Sprite Sheet & Chỉnh Đường Cắt Thủ Công

### Cách cắt một tấm Sprite Sheet thành từng khung hình (frame) hoạt họa?

**Câu hỏi tương tự:** Làm sao tách Sprite Sheet 3x5 thành 15 ảnh? Giới hạn tối đa bao nhiêu frame? Thông số Số hàng và Số cột nhập thế nào?

Để tách một tấm ảnh Sprite Sheet trong tab **Xử lý ảnh**:
1. Chuyển sang chế độ **Sprite Sheet** và mở ảnh từ máy tính (hoặc nhận ảnh chuyển từ tab **Tạo ảnh AI**).
2. Trong bảng **Sprite Sheet Studio → Cắt lưới Sprite Sheet**, nhập **Số hàng** và **Số cột** khớp với bố cục ảnh (ví dụ mặc định của ứng dụng là **3 hàng** × **5 cột** = 15 frame).
3. Tick chọn **Căn tâm & neo chân (Bottom-Center)** nếu bạn muốn mỗi khung sau khi cắt được tự động căn chỉnh nhân vật vào giữa đáy khung.
4. Bấm **Cắt frame hoạt họa**.

*Giới hạn:* Tổng số ô (`Số hàng × Số cột`) tối đa là **256 frame**, và kích thước ảnh gốc phải đủ lớn để chia cho số hàng, số cột bạn nhập. Nếu ảnh không chia hết, hệ thống sẽ tự động căn giữa lưới và bỏ đều phần viền dư hai bên.

### Tại sao cắt lưới tự động bị lệch nhân vật và cách dùng "Chỉnh đường cắt thủ công"?

**Câu hỏi tương tự:** Nhân vật bị cắt mất tay chân khi chia lưới? Cách kéo đường cắt bằng tay trên Sprite Sheet?

Nếu ảnh Sprite Sheet (đặc biệt là ảnh do AI vẽ) có khoảng cách giữa các nhân vật không đều nhau, việc chia đều tự động có thể cắt phạm vào tay, mũ hoặc vũ khí. Cách khắc phục:
1. Tick vào ô **Chỉnh đường cắt thủ công** trong mục **Cắt lưới Sprite Sheet**.
2. Trên bàn vẽ sẽ hiện các đường kẻ dọc, ngang và mép ngoài. Bạn dùng chuột **kéo từng đường cắt** vào đúng khoảng trống giữa các nhân vật.
3. Để chỉnh siêu chính xác: bấm chọn một đường cắt rồi nhấn **phím mũi tên** để dịch **1 px**, hoặc giữ **Shift + phím mũi tên** để dịch **10 px**.
4. Nếu muốn làm lại từ đầu, bấm **Chia đều lại đường cắt**. Nếu đang xem một frame lẻ, bấm **Về sheet gốc để chỉnh đường cắt**.
5. Bấm **Cắt frame hoạt họa**. Các ô có kích thước chênh lệch sẽ được tự động đệm nền trong suốt về cùng một kích thước để giữ nguyên tỷ lệ nhân vật.

### Chức năng "Ép độ phân giải frame (Batch Resize)" dùng để làm gì?

**Câu hỏi tương tự:** Làm sao thu nhỏ đồng loạt tất cả 15 frame về 64x64 hoặc 32x32? Batch Resize là gì?

Sau khi đã bấm **Cắt frame hoạt họa**, mục **Ép độ phân giải frame (Batch Resize)** sẽ xuất hiện để giúp bạn đổi kích thước đồng loạt toàn bộ các frame vừa cắt về cùng một chuẩn pixel cho game:
1. Chọn nhanh một trong các kích thước phổ biến: **16×16**, **32×32**, **48×48**, **64×64**, **128×128**, hoặc tự nhập **Chiều rộng (px)** và **Chiều cao (px)** (từ 1 đến 2048 px).
2. Giữ tick **Khóa tỷ lệ khung hình** nếu muốn giữ đúng tỷ lệ gốc của từng ô, hoặc bỏ tick để ép thành khung vuông chính xác.
3. Bấm nút **Ép toàn bộ [N] frame**. Hệ thống sẽ cập nhật lại toàn bộ các khung hình để bạn xem thử, lưu vào thư mục hoặc xuất ZIP.

---

## 4. Công Cụ Vẽ Pixel Art, Bảng Màu & Lưu/Xuất Kết Quả

### Các công cụ vẽ pixel trên thanh công cụ có tác dụng và phím tắt gì?

**Câu hỏi tương tự:** Có thể sửa trực tiếp từng pixel bị lem trên ảnh không? Phím tắt bút vẽ, tẩy, đổ màu, hoàn tác là gì?

Trong tab **Xử lý ảnh**, khi đã mở ảnh bạn có thể chỉnh sửa trực tiếp từng điểm ảnh bằng thanh công cụ vẽ phía trên bàn vẽ:
- **Bút vẽ (Pencil) `[B]`:** Vẽ từng ô pixel theo màu đang chọn. Hỗ trợ 3 cỡ nét **1px**, **2px**, **3px**.
- **Thùng sơn (Bucket Fill) `[G]`:** Đổ màu nhanh cho cả vùng pixel liền kề có cùng màu.
- **Hút màu (Eyedropper) `[I]`:** Chấm vào một điểm bất kỳ trên ảnh để lấy đúng màu đó.
- **Cục tẩy (Eraser) `[E]`:** Xóa điểm ảnh về nền trong suốt (hỗ trợ cỡ 1px, 2px, 3px).
- **Rê khung nhìn (Hand Pan) `[H]`:** Kéo di chuyển vùng nhìn khi đang phóng to ảnh.
- **Lưới ô pixel:** Bật/tắt đường kẻ phân tách từng ô pixel khi phóng to.
- **Hoàn tác `[Ctrl+Z]`** và **Làm lại `[Ctrl+Y]`:** Quay lại hoặc làm lại các nét vẽ trước đó.

Bên cạnh đó, cột **Bảng màu (Palette)** cho phép chọn màu nhanh (tự động nhận bảng màu nếu ảnh được chuyển từ tab **Phân tích Sprite**), thêm màu mới hoặc xóa bớt màu không dùng.

### Làm thế nào để lưu bộ frame vào dự án hoặc tải tất cả về máy?

**Câu hỏi tương tự:** Xuất Sprite Sheet ra file ZIP thế nào? Lưu bộ frame vào Kho tài nguyên ở đâu?

Sau khi cắt Sprite Sheet xong, mở mục **Xuất tài nguyên (Export)** ở bảng bên phải:
- **Lưu bộ Frame vào Thư mục:** Mở hộp thoại đặt tên thư mục và lưu toàn bộ các frame đã cắt (kèm thông số lưới và kích thước đã ép nếu có) vào mục **Kho ảnh Sprite** trong tab **Kho tài nguyên** của dự án. Từ đó bạn có thể nạp thẳng sang **Thử nghiệm Godot**.
- **Tải frame PNG:** Tải riêng 1 khung hình bạn đang chọn xem trên thanh thời gian (Timeline).
- **Tải tất cả (ZIP):** Đóng gói toàn bộ các frame đã cắt thành một tệp `.zip` tải về máy tính.
- **Xem sheet gốc:** Quay lại xem toàn bộ tấm Sprite Sheet ban đầu thay vì một frame lẻ.
