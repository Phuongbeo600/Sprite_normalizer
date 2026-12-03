"""
Module: backend.schemas.ai_session
Mục đích: Định nghĩa lược đồ Pydantic kiểm định dữ liệu vào/ra cho API lưu và mở lại phiên làm việc AI.
Ai gọi nó: `backend.api.v1.ai_sessions`, `backend.services.ai_session_service`.
Tại sao tồn tại: Đảm bảo hợp đồng dữ liệu chặt chẽ, chỉ lưu đúng nội dung prompt và ảnh thuộc dự án,
không lưu gợi ý nâng cao, lịch sử dịch hay thông tin khóa API.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu dữ liệu & Biểu thức chính quy)
# ========================================================
# re: Kiểm tra định dạng Data URL ảnh Base64 an toàn
import re
# typing: Định nghĩa kiểu từ điển, danh sách và giá trị tùy chọn
from typing import Any, Dict, List, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# pydantic: Xác thực dữ liệu yêu cầu đầu vào theo hợp đồng API
from pydantic import BaseModel, Field, field_validator

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# naming: Chuẩn hóa tên Unicode NFC, khoảng trắng và giới hạn khớp cột CSDL
from backend.core.naming import AI_SESSION_NAME_MAX_LENGTH, normalize_display_name

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# Giới hạn tên phiên, độ dài prompt và định dạng ảnh tham chiếu được chấp nhận
MAX_AI_SESSION_NAME_LENGTH = AI_SESSION_NAME_MAX_LENGTH
MAX_AI_SESSION_PROMPT_LENGTH = 10000
MAX_AI_SESSION_OUTPUT_IDS = 100
DATA_URL_IMAGE_PATTERN = re.compile(
    r"^data:image/(png|jpeg|jpg|webp|gif|bmp);base64,[A-Za-z0-9+/=\s]+$",
    re.IGNORECASE,
)


class AiSessionUpsertRequest(BaseModel):
    """
    Lược đồ dữ liệu dùng chung cho tạo mới (POST) và cập nhật (PUT) phiên làm việc AI.
    Giữ nguyên nội dung `prompt` (kể cả ký tự xuống dòng) và toàn bộ cấu trúc JSON `analysis_data`.
    """

    name: str = Field(..., description="Tên bản lưu phiên làm việc AI (tối đa 150 ký tự)")
    prompt: str = Field(..., description="Nội dung nguyên bản trong ô prompt tại thời điểm bấm Lưu")
    reference_image: Optional[str] = Field(
        None,
        description="Chuỗi Data URL ảnh tham chiếu (data:image/...;base64,...) hoặc null nếu đã bỏ ảnh",
    )
    analysis_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Bản chụp JSON đầy đủ kết quả phân tích kích thước, số đo và màu sắc",
    )
    analysis_image: Optional[str] = Field(None, description="Ảnh gốc nạp ở Phân tích, độc lập ảnh Tạo ảnh")
    analysis_snapshot: Optional[Dict[str, Any]] = Field(None, description="Số đo và màu tương ứng ảnh Phân tích; null với phiên cũ")
    output_sprite_ids: List[int] = Field(
        default_factory=list,
        description="Danh sách mã định danh ảnh kết quả đã lưu vào Kho Tài Nguyên dự án",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Chuẩn hóa Unicode NFC, khoảng trắng và kiểm tra độ dài tên phiên khớp với CSDL."""
        return normalize_display_name(value, max_length=MAX_AI_SESSION_NAME_LENGTH, label="Tên phiên")

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        """Kiểm tra prompt có nội dung và giữ nguyên hoàn toàn chuỗi gốc (không cắt bỏ xuống dòng)."""
        if not value.strip():
            raise ValueError("Nội dung prompt không được để trống.")
        if len(value) > MAX_AI_SESSION_PROMPT_LENGTH:
            raise ValueError(f"Nội dung prompt không được vượt quá {MAX_AI_SESSION_PROMPT_LENGTH} ký tự.")
        return value

    @field_validator("reference_image", "analysis_image")
    @classmethod
    def validate_reference_image(cls, value: Optional[str]) -> Optional[str]:
        """Chỉ chấp nhận chuỗi Data URL ảnh Base64 hợp lệ; từ chối URL hoặc đường dẫn ngoài."""
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            return None
        if not DATA_URL_IMAGE_PATTERN.match(trimmed):
            raise ValueError("Ảnh tham chiếu phải là chuỗi Data URL ảnh Base64 hợp lệ (PNG, JPEG, WEBP, GIF, BMP).")
        return trimmed

    @field_validator("output_sprite_ids")
    @classmethod
    def validate_output_sprite_ids(cls, values: List[int]) -> List[int]:
        """Loại bỏ ID trùng lặp nhưng giữ nguyên thứ tự và xác minh mọi ID đều là số nguyên dương."""
        if len(values) > MAX_AI_SESSION_OUTPUT_IDS:
            raise ValueError(f"Số lượng ảnh kết quả liên kết tối đa là {MAX_AI_SESSION_OUTPUT_IDS}.")
        deduplicated: List[int] = []
        seen = set()
        for sprite_id in values:
            if sprite_id <= 0:
                raise ValueError("Mã ảnh kết quả phải là số nguyên dương.")
            if sprite_id not in seen:
                seen.add(sprite_id)
                deduplicated.append(sprite_id)
        return deduplicated
