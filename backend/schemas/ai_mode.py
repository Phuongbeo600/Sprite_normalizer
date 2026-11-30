"""Hợp đồng cấu hình chế độ AI theo tài khoản."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu chế độ hợp lệ)
from typing import Literal

# 2. THƯ VIỆN BÊN NGOÀI (Kiểm tra dữ liệu)
from pydantic import BaseModel, ConfigDict

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không sử dụng)

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)


class AiModeSettings(BaseModel):
    """Chỉ nhận hai chế độ, không cho client gửi ID tài khoản hoặc cấu hình thừa."""

    model_config = ConfigDict(extra="forbid")
    ai_mode: Literal["online", "local"]
