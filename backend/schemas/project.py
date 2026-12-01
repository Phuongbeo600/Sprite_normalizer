# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu dữ liệu)
# ========================================================
# typing: Định nghĩa các kiểu danh sách, từ điển, tùy chọn giá trị
from typing import List, Optional, Any, Literal

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# pydantic: Kiểm tra tính hợp lệ dữ liệu gửi lên và phản hồi
from pydantic import BaseModel, Field

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
from backend.core.naming import PROJECT_NAME_MAX_LENGTH

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


class ProjectCreateRequest(BaseModel):
    """Schema dữ liệu tạo dự án mới."""
    name: str = Field(..., min_length=1, max_length=PROJECT_NAME_MAX_LENGTH, description="Tên dự án sprite")


class ProjectItem(BaseModel):
    """Schema chi tiết từng dự án."""
    id: int
    name: str
    created_at: Optional[Any] = None


class ProjectListResponse(BaseModel):
    """Schema phản hồi danh sách các dự án."""
    status: str = "success"
    data: List[ProjectItem]


class ProjectApiConfigRequest(BaseModel):
    """Schema cập nhật cấu hình API Key và mô hình của riêng dự án trong MySQL."""
    api_provider: Optional[Literal["gemini", "openai"]] = Field(None, description="Nhà cung cấp các nghiệp vụ khác, giữ nguyên nếu không gửi")
    gemini_api_key: Optional[str] = Field(None, description="Khóa Google Gemini API")
    openai_api_key: Optional[str] = Field(None, description="Khóa OpenAI API")
    image_gen_source: Literal["system", "gemini", "openai"] = Field(..., description="Nguồn cấu hình tạo ảnh được chọn")
    gemini_image_gen_model: Optional[str] = Field(None, max_length=100, description="Model tạo ảnh riêng của Gemini")
    openai_image_gen_model: Optional[str] = Field(None, max_length=100, description="Model tạo ảnh riêng của OpenAI")


class ProjectTestConnectionRequest(BaseModel):
    """Schema kiểm tra kết nối API Key của dự án."""
    image_gen_source: Literal["system", "gemini", "openai"] = Field(..., description="Nguồn cấu hình cần kiểm tra")
    api_key: Optional[str] = Field(None, description="Khóa API truyền trực tiếp (nếu có)")
    model: Optional[str] = Field(None, description="Mô hình cần thử nghiệm")
