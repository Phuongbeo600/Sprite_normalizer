# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Khởi tạo package)
# ========================================================
# (Không có phụ thuộc nền tảng)

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# (Không phụ thuộc trực tiếp thư viện bên ngoài ở tầng package)

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Aggregated Router)
# ========================================================
# Nạp lười `api_router` qua __getattr__ để việc import `backend.api.dependencies`
# hoặc `backend.api.load_control` không kéo theo toàn bộ router và gây circular import.


def __getattr__(name: str):
    """Nạp lười `api_router` khi có thành phần truy cập `from backend.api import api_router`."""
    if name == "api_router":
        from .router import api_router
        return api_router
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

__all__ = ["api_router"]
