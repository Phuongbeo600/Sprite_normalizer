"""
Module: backend.version
Mục đích: Nguồn đọc phiên bản ứng dụng thống nhất từ tệp `VERSION` ở thư mục gốc.
Ai gọi nó: `backend.main`, `backend.api.router` và các kịch bản phát hành.
Tại sao tồn tại: Tránh khai báo cứng phiên bản rải rác giữa Backend, Frontend và quy trình phát hành.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Đọc tệp & Đường dẫn)
# ========================================================
# functools: Lưu đệm kết quả đọc tệp phiên bản trong bộ nhớ
from functools import lru_cache
# pathlib: Xác định đường dẫn tệp VERSION tương đối theo gốc dự án
from pathlib import Path

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# (Không phụ thuộc thư viện bên ngoài)

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# (Không phụ thuộc module nội bộ để tránh vòng lặp import)

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ HỆ THỐNG (Version Fallback)
# ========================================================
DEFAULT_APP_VERSION = "1.0.0"
VERSION_FILE_PATH = Path(__file__).resolve().parents[1] / "VERSION"


@lru_cache(maxsize=1)
def get_app_version() -> str:
    """
    Đọc chuỗi phiên bản chuẩn Semantic Versioning từ tệp `VERSION` ở thư mục gốc dự án.

    @returns {str} Chuỗi phiên bản hợp lệ (ví dụ: `"1.0.0"`), dự phòng về `DEFAULT_APP_VERSION` nếu tệp vắng mặt.
    """
    try:
        raw_value = VERSION_FILE_PATH.read_text(encoding="utf-8").strip()
        return raw_value or DEFAULT_APP_VERSION
    except OSError:
        return DEFAULT_APP_VERSION
