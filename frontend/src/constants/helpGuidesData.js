// 1. THƯ VIỆN NỀN TẢNG (Dữ liệu hướng dẫn theo luồng thao tác thực tế)
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (HelpCenter đọc dữ liệu này)
// 4. CẤU HÌNH (Nội dung cho người sử dụng, không chứa key hoặc tài khoản mẫu)

const paragraph = (content) => ({ type: 'paragraph', content });
const note = (title, content, level = 'tip') => ({ type: 'callout', title, content, level });
const steps = (title, items) => ({ type: 'steps', title, items: items.map(([title, desc], index) => ({ step: index + 1, title, desc })) });
const table = (title, headers, rows) => ({ type: 'table', title, headers, rows });

export const HELP_GUIDE_CATEGORIES = [
  {
    id: 'getting-started', title: 'Bắt đầu với dự án', icon: 'Sparkles',
    description: 'Tạo dự án và nắm thứ tự từ ảnh mẫu đến tài nguyên game.',
    articles: [
      { id: 'concepts', title: 'Luồng làm việc từ đầu đến cuối', summary: 'Ảnh tham chiếu → phân tích → prompt → tạo ảnh → chỉnh sửa → thử nghiệm và xuất.', blocks: [
        paragraph('Sprite là ảnh nhân vật hoặc vật thể dùng trong game. Sprite sheet chứa nhiều khung hình trên một tấm ảnh. Bạn có thể bắt đầu bằng ảnh mẫu để tạo ảnh mới, hoặc đưa sprite sheet có sẵn vào Workspace để xử lý.'),
        steps('Một quy trình đầy đủ', [
          ['Mở hoặc tạo dự án', 'Mỗi dự án có kho tài nguyên và cấu hình tạo ảnh riêng.'],
          ['Phân tích ảnh tham chiếu', 'Nạp ảnh, đo kích thước cần dùng và phân tích bảng màu. Chuyển ảnh cùng dữ liệu đo sang Tạo ảnh.'],
          ['Viết prompt và tạo ảnh', 'Nhập mô tả nhân vật; có thể dùng gợi ý nâng cao hoặc dịch trước khi tạo.'],
          ['Kiểm tra và chỉnh sửa', 'So sánh ảnh API trả về với ảnh sau xử lý. Mở Workspace nếu cần cắt, chỉnh pixel hoặc chuẩn hoá lại.'],
          ['Lưu và sử dụng lại', 'Dùng kho sprite cho ảnh kết quả; lưu phiên AI khi cần giữ cả ảnh tham chiếu, số đo, màu và prompt.'],
          ['Thử nghiệm và xuất', 'Đưa nhân vật vào Godot Testbed, kiểm tra chuyển động rồi xuất gói tài nguyên.'],
        ]),
        note('Có sprite sheet sẵn?', 'Bạn có thể đi thẳng vào Workspace; không bắt buộc dùng AI để tạo ảnh.'),
      ] },
      { id: 'auth-accounts', title: 'Đăng nhập và mở dự án', summary: 'Dùng tài khoản của bạn và chọn đúng dự án trước khi lưu tài nguyên.', blocks: [
        paragraph('Đăng nhập hoặc đăng ký từ màn hình tài khoản. Từ danh sách dự án, tạo dự án mới hoặc mở dự án đã có. Tài nguyên được đọc và lưu trong phạm vi dự án đang mở.'),
        note('Kiểm tra tên dự án', 'Trước khi lưu phiên, thêm ảnh hoặc xoá tài nguyên, kiểm tra tên dự án ở đầu màn hình.'),
      ] },
      { id: 'manage-projects', title: 'Ảnh sprite và phiên AI khác nhau thế nào?', summary: 'Chọn loại bản lưu phù hợp với dữ liệu bạn muốn giữ.', blocks: [
        table('Hai cách lưu để dùng lại', ['Mục', 'Dữ liệu giữ lại'], [
          ['Kho Ảnh Sprite', 'Ảnh gốc từ API hoặc tệp đã nhập, ảnh đã xử lý và các frame còn tồn tại.'],
          ['Phiên làm việc AI', 'Ảnh tham chiếu, số đo, kết quả phân tích màu, nội dung ô prompt và liên kết tới ảnh kết quả đã lưu.'],
        ]),
        note('Ảnh gốc có hai ngữ cảnh', 'Ảnh tham chiếu là ảnh bạn nhập để đo và định hướng tạo nhân vật. Trong chi tiết kết quả, “Ảnh gốc” là ảnh trước xử lý của chính bản lưu sprite đó.'),
      ] },
    ],
  },
  {
    id: 'analysis-prompt', title: 'Ảnh mẫu và phân tích', icon: 'ScanSearch',
    description: 'Nạp ảnh, đo kích thước và lấy bảng màu để dùng khi tạo ảnh.',
    articles: [
      { id: 'anatomy-metrics', title: 'Nạp ảnh, đo kích thước và phân tích màu', summary: 'Chuẩn bị ảnh tham chiếu và chuyển đủ dữ liệu sang bước tạo ảnh.', blocks: [
        steps('Chuẩn bị ảnh mẫu', [
          ['Nạp ảnh tham chiếu', 'Chọn ảnh rõ nhân vật, đủ đầu và chân; ảnh có nền trong suốt giúp quan sát dễ hơn.'],
          ['Đo kích thước', 'Dùng công cụ đo trên ảnh để đánh dấu các đoạn cần thiết. Kiểm tra lại điểm đầu và cuối của phép đo.'],
          ['Phân tích bảng màu', 'Chạy phân tích màu để xem màu và số lượng màu đo được từ ảnh.'],
          ['Chuyển sang Tạo ảnh', 'Dùng nút chuyển từ màn hình Phân tích để mang ảnh, kích thước và dữ liệu đo sang bước tiếp theo.'],
        ]),
        note('Dữ liệu đo dùng để làm gì?', 'Dữ liệu tham chiếu được dùng khi dựng yêu cầu tạo ảnh và chuẩn hoá kích thước nhân vật sau khi API trả ảnh. Chỉ nhập mô tả không thay thế cho việc đo ảnh mẫu.'),
      ] },
      { id: 'matrix-15-frames', title: 'Hiểu lưới hoạt hoạ 3 × 5', summary: 'Ba góc nhìn, mỗi góc gồm tư thế đứng và bốn pha bước đi.', blocks: [
        paragraph('Template tạo ảnh hiện yêu cầu đúng 15 frame, sắp thành 3 hàng × 5 cột. Đây là các góc nhìn và pha đi bộ, không phải năm nhóm hành động tấn công, trúng đòn hay gục ngã.'),
        table('Các hàng trong yêu cầu tạo ảnh', ['Hàng', 'Góc nhìn'], [['1', 'Nhìn chính diện'], ['2', 'Nhìn ngang 90°, quay trái trong yêu cầu tạo ảnh'], ['3', 'Nhìn từ phía sau']]),
        table('Các cột trong mỗi hàng', ['Cột', 'Tư thế'], [['1', 'Đứng tự nhiên (Idle)'], ['2', 'Tiếp đất A'], ['3', 'Chuyển bước A'], ['4', 'Tiếp đất B'], ['5', 'Chuyển bước B']]),
        note('Kiểm tra kết quả thực tế', 'AI có thể tạo sai ô hoặc sai tư thế. Sau xử lý, hàng nhìn ngang có thể được lật theo hướng dùng trong Testbed; hãy kiểm tra ảnh và các frame trước khi xuất.'),
      ] },
    ],
  },
  {
    id: 'image-generation', title: 'Cấu hình và tạo ảnh AI', icon: 'Sparkles',
    description: 'Chọn nguồn API, viết prompt và so sánh kết quả trước/sau xử lý.',
    articles: [
      { id: 'ai-providers', title: 'Chọn nguồn API và lưu cấu hình', summary: 'Phân biệt Mặc định hệ thống, Google Gemini và OpenAI.', blocks: [
        table('Nguồn cấu hình tạo ảnh', ['Lựa chọn', 'Cách sử dụng'], [['Mặc định hệ thống', 'Dùng cấu hình hệ thống đang có. Nhà cung cấp thực tế được ghi trên thanh Nguồn API, có thể là Cloudflare.'], ['Google Gemini', 'Dùng key và model Gemini riêng của dự án.'], ['OpenAI', 'Dùng key và model OpenAI riêng của dự án.']]),
        steps('Chuyển nguồn đang dùng', [['Chọn nguồn', 'Bấm vào một lựa chọn để chỉnh biểu mẫu. Thao tác này chưa chuyển API đang sử dụng.'], ['Lưu và sử dụng', 'Hệ thống kiểm tra cấu hình trước khi lưu. Nếu không hợp lệ, sửa key/model theo thông báo rồi thử lại.'], ['Xem thanh Nguồn API', 'Thanh phía trên phản ánh nguồn, nhà cung cấp và model thực sự đã lưu.']]),
        note('Kiểm tra kết nối không phải lưu', 'Nút Kiểm tra kết nối dùng để thử cấu hình. Chỉ sau khi lưu thành công, lựa chọn mới có hiệu lực. Chuyển sang mặc định không xoá key riêng đã lưu.'),
      ] },
      { id: 'write-and-generate', title: 'Viết prompt, dùng gợi ý và tạo ảnh', summary: 'Ô prompt là nội dung bạn quyết định sử dụng; gợi ý nâng cao chỉ thay thế khi được áp dụng.', blocks: [
        steps('Từ mô tả tới ảnh kết quả', [['Nhập mô tả nhân vật', 'Mô tả ngoại hình, trang phục, màu sắc và phụ kiện trong ô prompt.'], ['Nâng cao prompt nếu cần', 'Dùng gợi ý AI, đọc lại rồi bấm áp dụng nếu phù hợp. Gợi ý chưa áp dụng không thay đổi nội dung ô prompt.'], ['Dịch nếu cần', 'Kiểm tra nội dung sau khi dịch. Chế độ AI Online/Local của chức năng hỗ trợ tách biệt với nhà cung cấp tạo ảnh.'], ['Tạo ảnh', 'Bấm nút tạo ảnh. Template hệ thống ghép mô tả cùng quy tắc bố cục và dữ liệu tham chiếu; không cần tự nhập toàn bộ template.'], ['Xem kết quả', 'So sánh ảnh gốc từ API, sheet sau xử lý và các frame. Dữ liệu đo tham chiếu được dùng để co ảnh khi có đủ điều kiện.']]),
        note('Tạo ảnh và lưu phiên là hai thao tác', 'Ảnh kết quả đã lưu vào kho không có nghĩa toàn bộ ảnh tham chiếu, số đo, màu và prompt đã được lưu thành một phiên. Dùng nút Lưu phiên khi muốn mở lại đầy đủ.'),
      ] },
    ],
  },
  {
    id: 'sprite-processing', title: 'Workspace và chuẩn hoá ảnh', icon: 'Image',
    description: 'Cắt frame, chỉnh ảnh và chuẩn hoá trước khi dùng trong game.',
    articles: [
      { id: 'bounding-box-anchor', title: 'Cắt frame và căn chỉnh trong Workspace', summary: 'Chọn lưới phù hợp, kiểm tra vùng ảnh và điểm neo chân.', blocks: [
        steps('Xử lý một sprite sheet', [['Mở đúng ảnh', 'Từ chi tiết kho sprite, chọn ảnh gốc hoặc ảnh đã xử lý rồi mở Workspace. Bạn cũng có thể nhập tệp riêng.'], ['Kiểm tra cách chia ô', 'Đặt hàng/cột hoặc lưới cắt phù hợp với ảnh thực tế. Không ép mọi sheet thành 3 × 5 nếu nguồn có bố cục khác.'], ['Chuẩn hoá và chỉnh sửa', 'Kiểm tra vùng bao nhân vật, kích thước khung và điểm neo. Dùng công cụ chỉnh pixel nếu cần sửa chi tiết.'], ['Xem lại các frame', 'Kiểm tra phần đầu, vũ khí, chân và khoảng trống giữa các khung trước khi lưu hoặc đưa sang Testbed.']]),
        note('Không lẫn hai phiên bản ảnh', 'Mở ảnh gốc không được hiểu là nạp lại các frame của ảnh đã xử lý. Chọn đúng phiên bản trong Chi tiết trước khi thao tác.'),
      ] },
    ],
  },
  {
    id: 'saved-assets', title: 'Lưu và mở lại trong dự án', icon: 'BookOpen',
    description: 'Quản lý ảnh trong kho và khôi phục công việc bằng phiên AI.',
    articles: [
      { id: 'sprite-vault', title: 'Chọn ảnh, tải về và xoá trong kho sprite', summary: 'Thao tác ở danh sách và thao tác trong Chi tiết có phạm vi khác nhau.', blocks: [
        steps('Làm việc với một bản lưu', [['Mở Chi tiết', 'Từ Kho Ảnh Sprite, bấm Chi tiết để xem các phiên bản ảnh còn tồn tại.'], ['Chọn phiên bản', 'Bấm ảnh gốc hoặc ảnh đã xử lý. Viền và dấu chọn cho biết ảnh đang được thao tác.'], ['Chọn hành động', 'Tải PNG, mở Workspace hoặc thử Godot sẽ dùng đúng ảnh được chọn.']]),
        table('Phạm vi xoá', ['Vị trí / hành động', 'Dữ liệu bị xoá'], [['Xoá bản lưu ở danh sách', 'Toàn bộ sprite và frame đi kèm.'], ['Xoá ảnh gốc trong Chi tiết', 'Ảnh gốc của bản lưu; giữ ảnh đã xử lý và frame nếu còn.'], ['Xoá ảnh đã xử lý trong Chi tiết', 'Ảnh đã xử lý và frame của nó; giữ ảnh gốc nếu còn.'], ['Xoá phiên bản cuối cùng', 'Xoá luôn bản ghi không còn ảnh.']]),
        note('Đọc kỹ xác nhận', 'Xoá là thay đổi dữ liệu đã lưu, không chỉ ẩn ảnh trên giao diện. Ảnh đang được phiên AI tham chiếu cũng có thể không mở lại được sau khi bị xoá.', 'warning'),
      ] },
      { id: 'ai-sessions', title: 'Lưu phiên AI và mở lại để chỉnh sửa', summary: 'Giữ ảnh tham chiếu, số đo, màu, prompt và các liên kết ảnh kết quả.', blocks: [
        steps('Lưu và mở lại một phiên', [['Chuẩn bị nội dung', 'Chuyển ảnh và kết quả phân tích sang Tạo ảnh. Nhập hoặc chỉnh nội dung ô prompt.'], ['Lưu phiên', 'Mở nút Lưu phiên AI, nhập tên rồi xác nhận Lưu phiên vào dự án. Nếu đang chỉnh bản đã có, dùng Cập nhật phiên; dùng Lưu thành bản mới để tạo bản riêng.'], ['Liên kết thêm kết quả', 'Sau khi tạo thêm ảnh đã được lưu vào kho, bấm cập nhật phiên để giữ các liên kết mới.'], ['Xem từ dự án', 'Trong kho tài nguyên, mở Phiên làm việc AI, chọn một bản lưu rồi xem chi tiết.'], ['Mở lại để chỉnh sửa', 'Nạp lại ảnh, số đo, màu, prompt và ảnh kết quả vào các màn hình tương ứng. Thao tác mở lại không tự chạy AI.']]),
        note('Chỉ một nội dung prompt được lưu', 'Phiên giữ đúng chữ trong ô prompt lúc bấm lưu. Gợi ý nâng cao ở khung riêng không được lưu; nếu đã áp dụng vào ô prompt thì nội dung đó được lưu như nội dung thông thường.'),
        note('Ảnh kết quả vẫn nằm trong kho', 'Liên kết Xem ảnh trong kho dẫn tới bản lưu sprite. Nếu ảnh đã bị xoá, phần dữ liệu còn lại của phiên vẫn có thể xem được. Chỉ coi là đã lưu khi giao diện báo lưu thành công.'),
      ] },
    ],
  },
  {
    id: 'godot-engine', title: 'Thử nghiệm và xuất Godot', icon: 'Gamepad2',
    description: 'Kiểm tra chuyển động và đóng gói tài nguyên cho Godot 4.',
    articles: [
      { id: 'godot-testbed', title: 'Kiểm tra nhân vật trong Godot Testbed', summary: 'Xem lại frame và chuyển động trước khi xuất ZIP.', blocks: [
        steps('Kiểm tra trước khi xuất', [['Đưa ảnh vào Testbed', 'Chọn ảnh trong Chi tiết kho sprite hoặc chuyển từ màn hình tạo/xử lý ảnh.'], ['Kiểm tra khung hình', 'Xem thứ tự frame, hướng nhìn, điểm neo và kích thước của nhân vật. Điều chỉnh các ô hoạt hoạ khi cần.'], ['Thử di chuyển', 'Dùng WASD để di chuyển; TAB đổi nhân vật, phím số chọn nhanh. Có thể kéo chuột để đổi vị trí trong sân thử.'], ['Lưu hoặc xuất', 'Lưu nhân vật để dùng lại trong dự án. Khi đủ điều kiện xuất, tải gói ZIP Godot 4 từ nút Xuất.']]),
        note('Xuất tài nguyên, không phải trò chơi hoàn chỉnh', 'Gói xuất phục vụ việc đưa nhân vật vào Godot. Kiểm tra các cảnh báo về frame và bố cục nếu nút xuất đang bị khoá.'),
      ] },
    ],
  },
  {
    id: 'account-security', title: 'Tài khoản và trợ giúp', icon: 'Users',
    description: 'Quản lý hồ sơ và biết chỗ kiểm tra khi gặp lỗi.',
    articles: [
      { id: 'profile-modal-guide', title: 'Hồ sơ tài khoản và kiểm tra lỗi thường gặp', summary: 'Phân biệt lỗi cấu hình, lỗi AI và dữ liệu chưa được lưu.', blocks: [
        paragraph('Mở hồ sơ từ khu vực tài khoản để xem hoặc chỉnh thông tin được hỗ trợ. Không đưa API key vào prompt, tên bản lưu hoặc ảnh chụp chia sẻ công khai.'),
        { type: 'faq', title: 'Khi thao tác chưa cho kết quả', items: [
          { q: 'Đã chọn OpenAI nhưng thanh trên vẫn ghi nhà cung cấp khác?', a: 'Lựa chọn trong biểu mẫu chưa có hiệu lực cho đến khi Lưu và sử dụng thành công. Xem thanh Nguồn API để biết cấu hình thực tế.' },
          { q: 'Gợi ý nâng cao hoặc dịch không hoạt động?', a: 'Kiểm tra chế độ AI Online/Local và thông báo của đúng chức năng. Key tạo ảnh không phải cấu hình chung cho mọi chức năng AI.' },
          { q: 'Mất số đo sau khi tải lại trang?', a: 'Dữ liệu chưa lưu thành phiên có thể chỉ nằm trong phiên làm việc trên trình duyệt. Mở lại bản lưu trong Phiên làm việc AI nếu đã lưu thành công.' },
          { q: 'Lưu hoặc mở phiên báo lỗi?', a: 'Giữ nội dung đang nhập, đọc thông báo và thử lại. Không coi thao tác là đã lưu nếu máy chủ chưa xác nhận thành công.' },
        ] },
      ] },
    ],
  },
];
