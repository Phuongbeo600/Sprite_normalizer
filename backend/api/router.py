# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Khởi tạo router)
# ========================================================
# (Không có phụ thuộc nền tảng)

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# APIRouter: Bộ định tuyến chính của FastAPI để gom các sub-router
from fastapi import APIRouter

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (V1 Sub-routers)
# ========================================================
# projects_router: Phân hệ quản lý dự án CRUD MySQL (/api/projects)
from backend.api.v1.projects import projects_router
# ai_sessions_router: Phân hệ lưu và mở lại phiên làm việc AI theo dự án (/api/projects/{id}/ai-sessions)
from backend.api.v1.ai_sessions import ai_sessions_router
# sprites_router: Phân hệ chuẩn hóa và phân tích giải phẫu (/api/normalize, /api/analyze)
from backend.api.v1.sprites import sprites_router
# image_gen_router: Phân hệ tạo ảnh nhân vật / sprite bằng mô hình AI (/api/image-gen)
from backend.api.v1.image_gen import image_gen_router
# translation_router: Phân hệ dịch thuật prompt 2 chiều offline không cần API key (/api/translate)
from backend.api.v1.translation import translation_router
# testbed_router: Phân hệ phòng thử nghiệm Godot Testbed lưu nhân vật, 15 ô rời và map nền (/api/testbed)
from backend.api.v1.testbed import testbed_router
# auth_router: Phân hệ xác thực đăng nhập & đăng ký người dùng (/api/auth)
from backend.api.v1.auth import auth_router
# users_router: Phân hệ quản trị tài khoản người dùng dành cho Admin (/api/users)
from backend.api.v1.users import users_router
# offline_chat_router: Phân hệ Chatbot RAG Offline độc lập dùng Qwen3.5-4B & BGE-M3 (/api/offline-chat)
from backend.api.v1.offline_chat import offline_chat_router
# models_router: Phân hệ quản lý và tải model AI Local (/api/models)
from backend.api.v1.models import models_router
# ai_settings_router: Cấu hình chế độ AI theo tài khoản.
from backend.api.v1.ai_settings import ai_settings_router
# get_app_version: Đọc phiên bản ứng dụng thống nhất từ tệp VERSION
from backend.version import get_app_version

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

api_router = APIRouter(prefix="/api")

# Gắn các sub-router phân hệ vào router chính
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(projects_router)
api_router.include_router(ai_sessions_router)
api_router.include_router(sprites_router)
api_router.include_router(image_gen_router)
api_router.include_router(translation_router)
api_router.include_router(testbed_router)
api_router.include_router(offline_chat_router)
api_router.include_router(models_router)
api_router.include_router(ai_settings_router)


@api_router.get("/health", tags=["Health Check"])
def health_check():
    """Kiểm tra trạng thái hoạt động và phiên bản hiện tại của máy chủ backend."""
    return {
        "status": "ok",
        "version": get_app_version(),
        "message": "Sprite Normalizer Backend is running smoothly!",
    }
