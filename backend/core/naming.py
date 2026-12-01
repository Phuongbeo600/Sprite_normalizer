"""
Module: backend.core.naming
Mục đích: Chuẩn hóa tên hiển thị và sinh khóa so sánh trùng lặp thuần túy dùng chung giữa các tầng.
Ai gọi nó: `backend.schemas`, `backend.services`, `backend.repositories`, `backend.db_schema`.
Tại sao tồn tại: Đảm bảo một nguồn chuẩn hóa duy nhất (Unicode NFC, gộp khoảng trắng, không phân biệt hoa/thường)
mà hoàn toàn độc lập với cơ sở dữ liệu hay giao thức web.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Chuẩn hóa Unicode)
# ========================================================
# unicodedata: Chuẩn hóa chuỗi Unicode về dạng dựng sẵn (NFC) để tránh trùng ký tự gõ khác kiểu dấu
import unicodedata

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# (Không phụ thuộc thư viện bên ngoài)

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# (Độc lập hoàn toàn với các tầng khác)

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# Giới hạn độ dài đồng bộ với cột VARCHAR thực tế trong CSDL
PROJECT_NAME_MAX_LENGTH = 255
AI_SESSION_NAME_MAX_LENGTH = 150


class DuplicateNameError(ValueError):
    """Ngoại lệ miền khi tên thực thể trùng với một bản ghi khác trong cùng phạm vi."""


def normalize_display_name(raw_name: str, *, max_length: int, label: str = "Tên") -> str:
    """
    Chuẩn hóa tên hiển thị theo quy tắc thống nhất:
    - Chuyển Unicode sang dạng NFC.
    - Cắt khoảng trắng đầu/cuối và gộp nhiều khoảng trắng liên tiếp thành một dấu cách.
    - Kiểm tra không rỗng và không vượt quá giới hạn ký tự của CSDL.

    @param raw_name Chuỗi tên thô do người dùng nhập.
    @param max_length Số ký tự tối đa khớp với cột tên trong CSDL.
    @param label Tên gọi thực thể để hiển thị thông báo lỗi tiếng Việt rõ ràng.
    @returns {str} Chuỗi tên đã chuẩn hóa hợp lệ.
    """
    if not isinstance(raw_name, str):
        raise ValueError(f"{label} phải là chuỗi ký tự hợp lệ.")
    nfc_text = unicodedata.normalize("NFC", raw_name)
    cleaned = " ".join(nfc_text.split())
    if not cleaned:
        raise ValueError(f"{label} không được để trống.")
    if len(cleaned) > max_length:
        raise ValueError(f"{label} không được vượt quá {max_length} ký tự.")
    return cleaned


def name_comparison_key(raw_name: str) -> str:
    """
    Sinh khóa so sánh chống trùng tên (Unicode NFC + gộp khoảng trắng + không phân biệt hoa/thường).

    @param raw_name Chuỗi tên cần tạo khóa so sánh.
    @returns {str} Khóa chuẩn hóa dùng cho kiểm tra trùng và lưu chỉ mục UNIQUE.
    """
    if not isinstance(raw_name, str):
        return ""
    nfc_text = unicodedata.normalize("NFC", raw_name)
    return " ".join(nfc_text.split()).casefold()
