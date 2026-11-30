# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Lớp trừu tượng & Kiểu dữ liệu)
# ========================================================
# abc: Định nghĩa lớp trừu tượng (Abstract Base Class) và phương thức trừu tượng
from abc import ABC, abstractmethod
# typing: Khai báo kiểu dữ liệu cho gợi ý mã nguồn
from typing import Optional, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# (Không có phụ thuộc bên ngoài)

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# (Không có phụ thuộc nội bộ)

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


class AiProviderError(RuntimeError):
    """
    Ngoại lệ chuẩn hóa cho các lỗi trả về từ nhà cung cấp AI bên thứ ba.
    Bao gồm mã lỗi HTTP (status_code), thông điệp đã làm sạch và tên nhà cung cấp.
    """

    def __init__(self, message: str, status_code: int = 502, provider: str = "ai"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.provider = provider


class BaseAiProvider(ABC):
    """
    Interface cơ sở trừu tượng cho các nhà cung cấp trí tuệ nhân tạo (AI Providers).
    Áp dụng Strategy Pattern và tính Đa hình (Polymorphism) để:
    - Cách ly toàn bộ logic HTTP kiểm tra kết nối của từng hãng (Google, OpenAI, Proxy, v.v.).
    - Cho phép mở rộng thêm Provider mới mà không phải sửa mã cũ (OCP).
    """

    @abstractmethod
    def test_connection(
        self,
        api_key: str,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Kiểm tra tính hợp lệ và khả năng kết nối của API Key.

        @param {str} api_key Khóa API cần kiểm tra.
        @param {Optional[str]} base_url Địa chỉ máy chủ (dành cho proxy hoặc custom gateway).
        @param {Optional[str]} model Tên mô hình AI tùy chọn để kiểm tra.
        @returns {Tuple[bool, str]} (Thành công/Thất bại, Thông điệp giải thích).
        """
        pass
