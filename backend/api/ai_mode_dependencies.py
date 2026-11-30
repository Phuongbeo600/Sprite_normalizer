"""Xác thực và ánh xạ lỗi chế độ AI ở biên HTTP."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu header tùy chọn)
from typing import Optional

# 2. THƯ VIỆN BÊN NGOÀI (Dependency và phản hồi lỗi)
from fastapi import Depends, Header, HTTPException

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Phiên ngắn và chính sách AI)
from backend import db as database
from backend.api.dependencies import authenticate_jwt_bearer
from backend.services.ai_mode_service import (
    AiModeService, AiOnlineNotConfiguredError, ONLINE_NOT_CONFIGURED_CODE,
)

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)


def get_ai_user(authorization: Optional[str] = Header(default=None)) -> dict:
    """Đọc tài khoản bằng JWT rồi đóng DB trước khi stream hoặc chạy model.

    @param authorization Header JWT Bearer của tài khoản hiện tại.
    @returns Bản ghi tài khoản cùng chế độ AI trong CSDL.
    """
    with database.SessionLocal() as db:
        return authenticate_jwt_bearer(authorization, db)


def get_ai_execution_user(authorization: Optional[str] = Header(default=None)) -> dict:
    """Giữ Local cho API vốn cho phép khách; có JWT thì bắt buộc đọc chế độ tài khoản.

    @param authorization JWT tùy chọn của endpoint AI hiện có.
    @returns Tài khoản thật khi có JWT, hoặc ngữ cảnh Local tương thích API cũ.
    """
    if not authorization:
        return {"ai_mode": "local"}
    return get_ai_user(authorization)


def require_local_ai(user: dict = Depends(get_ai_execution_user)) -> dict:
    """Chuyển lỗi nghiệp vụ chưa cấu hình Online thành HTTP có mã lỗi ổn định.

    @param user Tài khoản đã xác thực và cấu hình chốt tại đầu request.
    @returns Tài khoản dùng Local; Online trả 501 trước mọi tác vụ AI.
    """
    try:
        AiModeService.require_local(user)
    except AiOnlineNotConfiguredError as exc:
        raise HTTPException(
            status_code=501, detail=str(exc),
            headers={"X-AI-Error-Code": ONLINE_NOT_CONFIGURED_CODE},
        ) from exc
    return user
