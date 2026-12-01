# Hướng Dẫn Sử Dụng: Chu Kỳ Bước Đi 3×5, Kho Tài Nguyên & Phòng Thử Nghiệm Godot 4

## 1. Bố Cục Hoạt Họa Bước Đi 3×5 (15 Khung Hình)

### Chu kỳ bước đi 3×5 gồm những hướng nhìn và khung hình nào?

**Câu hỏi tương tự:** Ma trận 15 frame sắp xếp thế nào? Hàng 1, hàng 2, hàng 3 là hướng nào? 5 cột trong Sprite Sheet là gì?

Chuẩn hoạt họa bước đi trong Sprite Normalizer & AI Studio gồm **15 khung hình** xếp thành **3 hàng × 5 cột**:
- **Hàng 1 (`down` — Mặt trước / Nhìn xuống):** Nhân vật đi hướng về phía trước màn hình (`idle_down`, `walk_down_0` đến `walk_down_3`).
- **Hàng 2 (`side` — Nhìn ngang / Đi nghiêng):** Nhân vật đi sang ngang (`idle_side`, `walk_side_0` đến `walk_side_3`). Khi nhân vật đi sang hướng ngược lại trong phòng thử nghiệm, hệ thống tự động lật ngang hình.
- **Hàng 3 (`up` — Sau lưng / Nhìn lên):** Nhân vật quay lưng đi lên phía trên (`idle_up`, `walk_up_0` đến `walk_up_3`).

Trong mỗi hàng, **5 cột** tương ứng lần lượt với:
- **Cột 1:** Đứng yên tự nhiên (`Idle`).
- **Cột 2 đến Cột 5:** 4 bước chân nối tiếp khép thành một vòng bước đi mượt mà (`Bước 1` → `Bước 2` → `Bước 3` → `Bước 4`, tương ứng các pha Contact A, Passing A, Contact B, Passing B).

### Ảnh Sprite Sheet do AI tạo ra được hậu xử lý tự động những gì?

**Câu hỏi tương tự:** Ảnh AI bị nền ô cờ caro hoặc viền trắng thì sao? Hệ thống có tự tách nền cho ảnh AI không?

Khi sinh ảnh từ AI, ảnh gốc đôi khi có nền ô cờ caro giả, viền mờ (halo) hoặc các chấm rác nhỏ. Hệ thống tự động chạy quy trình hậu xử lý cho ảnh Sprite Sheet:
- Khôi phục lưới pixel gốc và tách bỏ nền bên ngoài lẫn các vùng ô cờ kẹt giữa hai chân nhân vật.
- Khử viền halo xám-trắng bám quanh mép nhân vật và dọn các chấm rác pixel rời.
- Ép khung hình về độ phân giải mục tiêu bằng thuật toán giữ nét pixel (Nearest Neighbor) và ghép lại thành tấm sheet chuẩn 3×5 sạch sẽ.

---

## 2. Kho Tài Nguyên Dự Án (Tab Kho Tài Nguyên)

### Tab "Kho tài nguyên" lưu trữ những gì và dùng như thế nào?

**Câu hỏi tương tự:** Ảnh và nhân vật tôi làm xong nằm ở đâu? Làm sao mở lại ảnh cũ để chỉnh tiếp?

Tab **Kho tài nguyên** (Project Asset Vault) là nơi gom toàn bộ dữ liệu đã lưu của dự án hiện tại, chia thành **5 tab con**:
1. **Phiên làm việc AI:** Lưu danh sách phiên phân tích và tạo ảnh AI theo dự án (giữ ảnh tham chiếu, số đo, prompt đã lưu và các ảnh kết quả để mở lại chỉnh sửa).
2. **Kho Ảnh Tạo:** Lưu ảnh gốc, ảnh đã hậu xử lý và bộ frame từ **Tạo ảnh AI** hoặc ảnh tham chiếu. Bạn có thể chuyển chế độ xem **Lưới** hoặc **Danh sách**, bấm xem chi tiết, tải về, mở lại trong **Xử lý ảnh** hoặc gửi thẳng sang **Thử nghiệm Godot**.
3. **Kho Ảnh Xử Lý:** Lưu tách biệt **Kho Ảnh Đơn** và **Kho Ảnh Sheet** đã xử lý/cắt rời từ tab **Xử lý ảnh**.
4. **Đội Hình Godot:** Lưu các nhân vật đã ghép trong **Thử nghiệm Godot**. Bạn có thể tích chọn nhiều nhân vật và đưa cả đội hình đó vào phòng thử nghiệm cùng lúc.
5. **Bản Đồ Nền Game:** Lưu bức ảnh bản đồ nền đang dùng trong phòng thử nghiệm của dự án.

*Mẹo:* Nếu vừa lưu dữ liệu mới mà chưa thấy hiện, hãy bấm nút **Làm mới Vault** ở góc trên bên phải tab **Kho tài nguyên**.

---

## 3. Phòng Thử Nghiệm Godot (Tab Thử Nghiệm Godot)

### Tab "Thử nghiệm Godot" dùng để làm gì và điều khiển nhân vật bằng phím nào?

**Câu hỏi tương tự:** Làm sao chạy thử nhân vật trong ứng dụng? Phím di chuyển trong Godot Testbed là gì? Có kéo thả nhân vật được không?

Tab **Thử nghiệm Godot** mô phỏng trực tiếp cách nhân vật pixel di chuyển trên bản đồ 2D trước khi bạn đưa vào Godot Engine 4. Khi mới mở dự án chưa có nhân vật riêng, ứng dụng hiển thị sẵn 3 nhân vật mẫu (**Hiệp sĩ**, **Pháp sư**, **Linh hồ**) để bạn thử ngay.

Cách điều khiển nhân vật đang được chọn:
- **`W` hoặc Mũi tên lên (`↑`):** Đi lên trên (phát hàng 3 — hướng sau lưng).
- **`S` hoặc Mũi tên xuống (`↓`):** Đi xuống dưới (phát hàng 1 — hướng mặt trước).
- **`A` hoặc Mũi tên trái (`←`):** Đi sang trái (phát hàng 2 — tự lật hướng trái).
- **`D` hoặc Mũi tên phải (`→`):** Đi sang phải (phát hàng 2 — hướng phải).
- **Kéo thả bằng chuột:** Bạn có thể nhấn giữ chuột trực tiếp vào nhân vật trên sân khấu để kéo đặt tới bất kỳ vị trí nào nhằm so sánh tỷ lệ chiều cao giữa các nhân vật.

### Làm sao thêm nhân vật của tôi vào phòng thử nghiệm Godot?

**Câu hỏi tương tự:** Cách nạp bộ 15 frame vào Godot Testbed? Slot Template 15 ô dùng thế nào? Có lấy ảnh từ Kho tài nguyên được không?

Trong tab **Thử nghiệm Godot**, bạn có nhiều cách đưa nhân vật vào thử:
- **Chuyển trực tiếp từ tab khác:** Bấm nút gửi sang Godot từ kết quả của tab **Tạo ảnh AI** hoặc từ mục **Kho ảnh Sprite / Đội hình Godot** trong **Kho tài nguyên**.
- **Chọn từ Kho tài nguyên ngay trong Testbed:** Mở hộp thoại chọn tài nguyên từ **2 nguồn**: **Kho Ảnh Tạo AI** (cho chọn phiên bản ảnh gốc hoặc ảnh đã xử lý nếu tồn tại) và **Kho Ảnh Sheet** (nạp trực tiếp các frame rời theo đúng thứ tự khi khớp cấu hình 5 frame 1 hướng hoặc 15 frame 3 hướng, không ghép lại Sheet hay tự resize).
- **Ghép từng ô bằng Khung 15 ô mẫu (Slot Template):** Bấm **Thêm nhân vật** để mở bảng 15 ô có nhãn rõ ràng (`idle_down`, `walk_down_0`... đến `walk_up_3`). Bạn có thể kéo thả từng ảnh lẻ vào đúng ô, nạp hàng loạt để hệ thống tự gán, đổi chỗ hai ô, đổi chỗ cả hàng, dịch chuyển thứ tự trong hàng hoặc xóa hàng rồi xem trước hoạt họa 3 hướng ngay trong hộp thoại trước khi xác nhận.

### Các nút hiển thị hỗ trợ và bản đồ nền trong Thử nghiệm Godot có tác dụng gì?

**Câu hỏi tương tự:** Đường màu xanh mặt đất (Ground Y) là gì? Làm sao đổi nền bản đồ game? Phóng to nhân vật thế nào?

Phòng thử nghiệm cung cấp các công cụ kiểm tra trực quan:
- **Bản đồ nền (Map):** Bấm **Tải Map nền** để chọn **Nhập từ máy** hoặc **Nhập từ kho** (lấy bản đồ đã lưu trong Kho Map dự án), sau đó bấm **Lưu Map** khi muốn lưu cố định bản đồ hiện tại vào cơ sở dữ liệu dự án.
- **Đường mặt đất (`Ground Y`):** Điều chỉnh mốc giới hạn độ cao mặt đất nơi nhân vật di chuyển và bật/tắt đường kẻ mặt đất.
- **Lớp kiểm tra (Debug):** Bật/tắt khung va chạm (**Collision**), điểm neo chân (**Origin**), đường gióng (**Guidelines**), lưới sàn (**Floor Grid**) và chỉnh mức phóng to pixel (**Zoom**), tốc độ chạy (**Speed**), tốc độ khung hình (**FPS**) hoặc độ phóng đại (**Scale**) cho từng nhân vật.

---

## 4. Xuất Tài Nguyên Sang Godot Engine 4

### Làm sao xuất nhân vật sang Godot Engine 4 và gói `.zip` chứa những tệp nào?

**Câu hỏi tương tự:** Xuất file `.tres` và `.tscn` cho Godot 4 ở đâu? Sau khi tải file ZIP Godot về tôi phải làm gì?

Trong tab **Thử nghiệm Godot**, chọn nhân vật bạn muốn xuất và bấm nút **Xuất gói Godot 4** (Export). Hệ thống sẽ tạo và tải về một tệp nén dạng `<TênNhânVật>_godot4.zip` chứa đầy đủ bộ tài nguyên sẵn dùng cho Godot Engine 4:
- Tệp ảnh **Sprite Sheet (`.png`)** đã chuẩn hóa.
- Tệp tài nguyên hoạt họa **`SpriteFrames` (`.tres`)** đã khai báo sẵn các chuỗi hoạt họa theo hướng.
- Tệp màn cảnh nhân vật (**`.tscn`**) cấu hình sẵn nút `CharacterBody2D`.
- Tệp mã điều khiển di chuyển cơ bản (**`.gd`** — GDScript).

*Lưu ý:* Với nhân vật được nhập trực tiếp từ các frame rời trong **Kho Ảnh Sheet** (không có sheet tổng đi kèm), nút xuất ZIP hiện được tạm khóa kèm thông báo trên giao diện; bạn vẫn chạy thử và lưu nhân vật bình thường.

*Cách sử dụng trong Godot 4:* Chỉ cần giải nén toàn bộ nội dung tệp `.zip` vào thư mục dự án (`res://`) của Godot Engine 4, mở tệp `.tscn` là có thể chạy thử nhân vật di chuyển 4 hướng ngay mà không cần tự cắt frame lại.
