"""API cấu hình chế độ AI của tài khoản hiện tại."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Không sử dụng)

# 2. THƯ VIỆN BÊN NGOÀI (Định tuyến HTTP)
from fastapi import APIRouter, Depends

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Xác thực, schema và nghiệp vụ)
from backend import db as database
from backend.api.ai_mode_dependencies import get_ai_user
from backend.schemas.ai_mode import AiModeSettings
from backend.services.ai_mode_service import AiModeService

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Đường dẫn cấu hình)
ai_settings_router = APIRouter(prefix="/ai-settings", tags=["Cấu hình chế độ AI"])


@ai_settings_router.get("/mode", response_model=AiModeSettings)
def get_ai_mode(user: dict = Depends(get_ai_user)):
    """Đọc chế độ AI theo JWT.

    @param user Tài khoản hiện tại đã xác thực.
    @returns Cấu hình chế độ AI của tài khoản.
    """
    return {"ai_mode": AiModeService.get_mode(user)}


@ai_settings_router.put("/mode", response_model=AiModeSettings)
def update_ai_mode(request: AiModeSettings, user: dict = Depends(get_ai_user)):
    """Lưu chế độ AI, không cho client lựa chọn ID tài khoản khác.

    @param request Chế độ hợp lệ; user tài khoản từ JWT.
    @returns Cấu hình đã lưu bền vững trong CSDL.
    """
    with database.SessionLocal() as db:
        return AiModeService.save_mode(db, user["id"], request.ai_mode)
