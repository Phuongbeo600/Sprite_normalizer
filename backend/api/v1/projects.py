# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Cấu trúc & Kiểu dữ liệu)
# ========================================================
# typing: Khai báo kiểu dữ liệu từ điển, tùy chọn
from typing import Dict, Any, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo sub-router, xử lý Form và Dependency Injection
from fastapi import APIRouter, Depends, Form, HTTPException
# sqlalchemy: Phiên làm việc cơ sở dữ liệu
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Services, Database & Schemas)
# ========================================================
# get_db: Dependency cấp phiên MySQL
from backend.db import get_db
# get_current_user_optional, check_project_access: Dependency xác thực và kiểm tra quyền sở hữu dự án
from backend.api.dependencies import get_current_user_optional, check_project_access
# DuplicateNameError: Ngoại lệ khi trùng tên dự án trong phạm vi chủ sở hữu
from backend.core.naming import DuplicateNameError
# ProjectService: Dịch vụ nghiệp vụ quản lý dự án
from backend.services.project_service import ProjectService, ImageConfigurationValidationError
# Schemas: DTO cấu hình API dự án
from backend.schemas.project import (
    ProjectApiConfigRequest,
    ProjectTestConnectionRequest
)

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

projects_router = APIRouter(prefix="/projects", tags=["Quản lý Dự án"])
project_service = ProjectService()


def get_project_service() -> ProjectService:
    """Dependency cung cấp ProjectService hỗ trợ Dependency Injection."""
    return project_service


# Export lại các schemas đảm bảo tương thích ngược 100%
__all__ = [
    "projects_router",
    "project_service",
    "get_project_service",
    "ProjectApiConfigRequest",
    "ProjectTestConnectionRequest"
]


@projects_router.get("")
def list_projects(
    user_id: Optional[int] = None,
    role: Optional[str] = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Đọc danh sách dự án từ MySQL theo phân quyền người dùng/admin (hỗ trợ JWT Bearer Token hoặc Query fallback)."""
    effective_user_id = user_id if user_id is not None else (current_user.get("id") if current_user else None)
    effective_role = role if role is not None else (current_user.get("role") if current_user else None)
    projects = project_service.get_all_projects(db, user_id=effective_user_id, role=effective_role)
    return {"status": "success", "data": projects}


@projects_router.post("")
def create_project(
    name: str = Form(...),
    user_id: Optional[int] = Form(None),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Tạo một dự án mới trong MySQL có gắn quyền sở hữu của user_id (hỗ trợ tự động nhận diện từ JWT)."""
    effective_user_id = user_id if user_id is not None else (current_user.get("id") if current_user else None)
    try:
        new_project = project_service.create_project(db, name, user_id=effective_user_id)
        return {
            "status": "success",
            "message": "Tạo dự án thành công!",
            "data": new_project
        }
    except DuplicateNameError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu dự án: {str(e)}")


@projects_router.get("/{project_id}")
def get_project(
    project_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Lấy thông tin chi tiết một dự án theo ID (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    project = project_service.get_project_by_id(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    return {"status": "success", "data": project}


@projects_router.put("/{project_id}")
def update_project(
    project_id: int,
    name: str = Form(...),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Cập nhật tên dự án (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    try:
        success = project_service.update_project(db, project_id, name)
        if not success:
            raise HTTPException(status_code=404, detail="Không tìm thấy dự án để cập nhật.")
        return {"status": "success", "message": "Cập nhật dự án thành công!"}
    except DuplicateNameError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Lỗi khi cập nhật dự án: {str(e)}")


@projects_router.delete("/{project_id}")
def delete_project(
    project_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Xóa một dự án theo ID (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    try:
        success = project_service.delete_project(db, project_id)
        if not success:
            raise HTTPException(status_code=404, detail="Không tìm thấy dự án để xóa.")
        return {"status": "success", "message": "Đã xóa dự án thành công!"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Lỗi khi xóa dự án: {str(e)}")


# ========================================================
# CÁC ENDPOINTS CẤU HÌNH API KEY CỦA RIÊNG TỪNG DỰ ÁN
# ========================================================
@projects_router.get("/{project_id}/api-config")
def get_project_api_config(
    project_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Kiểm tra và lấy trạng thái API Key của dự án từ CSDL MySQL (có kiểm tra quyền sở hữu):
    - Trả về gemini_has_key / openai_has_key (True/False).
    - Trả về gemini_masked_key / openai_masked_key (dạng AIzaSy...****).
    - Trả về nguồn tạo ảnh và model độc lập của Gemini/OpenAI, cùng model nghiệp vụ khác.
    - Tuyệt đối không trả về raw key đầy đủ ra client.
    """
    check_project_access(db, project_id, current_user)
    try:
        config = project_service.get_api_config(db, project_id)
        # Ẩn key thật khi trả về cho client
        safe_config = {
            "project_id": config["project_id"],
            "project_name": config["project_name"],
            "api_provider": config["api_provider"],
            "gemini_has_key": config["gemini_has_key"],
            "gemini_masked_key": config["gemini_masked_key"],
            "openai_has_key": config["openai_has_key"],
            "openai_masked_key": config["openai_masked_key"],
            "image_gen_source": config["image_gen_source"],
            "gemini_image_gen_model": config["gemini_image_gen_model"],
            "openai_image_gen_model": config["openai_image_gen_model"],
        }
        return {"status": "success", "data": safe_config}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi đọc cấu hình API: {str(e)}")


@projects_router.post("/{project_id}/api-config")
def update_project_api_config(
    project_id: int,
    req: ProjectApiConfigRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Lưu hoặc cập nhật chìa khóa API Key và các mô hình được chọn vào đúng dự án trong CSDL MySQL (có kiểm tra quyền sở hữu).
    """
    check_project_access(db, project_id, current_user)
    try:
        project_service.update_api_config(
            db=db,
            project_id=project_id,
            api_provider=req.api_provider,
            gemini_api_key=req.gemini_api_key,
            openai_api_key=req.openai_api_key,
            image_gen_source=req.image_gen_source,
            gemini_image_gen_model=req.gemini_image_gen_model,
            openai_image_gen_model=req.openai_image_gen_model,
        )
        return {
            "status": "success",
            "message": "Đã lưu cấu hình API và các mô hình vào dự án thành công trong MySQL!"
        }
    except ImageConfigurationValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Lỗi lưu cấu hình API: {str(e)}")


@projects_router.post("/{project_id}/test-connection")
def test_project_connection(
    project_id: int,
    req: ProjectTestConnectionRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Kiểm tra nhanh kết nối API Key cho dự án (có kiểm tra quyền sở hữu).
    Ưu tiên khóa API truyền trực tiếp từ client (khi đang nhập), nếu thiếu sẽ đọc khóa đã lưu trong MySQL.
    """
    check_project_access(db, project_id, current_user)
    try:
        return project_service.test_project_connection(
            db=db,
            project_id=project_id,
            api_key=req.api_key,
            image_gen_source=req.image_gen_source,
            model=req.model,
        )
    except Exception as e:
        return {
            "status": "error",
            "message": f"Lỗi khi kiểm tra kết nối: {str(e)}",
            "provider": req.image_gen_source
        }
