"""
Module: backend.api.v1.ai_sessions
Mục đích: Tuyến API lưu, cập nhật, liệt kê và mở lại phiên làm việc AI theo dự án (/api/projects/{project_id}/ai-sessions).
Ai gọi nó: `backend.api.router` và frontend `aiSessionApi.js`.
Tại sao tồn tại: Triển khai đầy đủ hợp đồng backend phiên AI, xác thực quyền truy cập dự án qua JWT
và ủy quyền toàn bộ nghiệp vụ cho `AiSessionService`.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu dữ liệu)
# ========================================================
# typing: Khai báo kiểu từ điển và giá trị tùy chọn
from typing import Any, Dict, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo sub-router, tiếp nhận JSON body và trả mã lỗi HTTP chuẩn
from fastapi import APIRouter, Body, Depends, HTTPException, status
# pydantic: Bắt lỗi xác thực schema để chuyển thành thông báo chuỗi tiếng Việt thống nhất
from pydantic import ValidationError
# sqlalchemy: Phiên làm việc cơ sở dữ liệu
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Auth, DB, Schemas & Services)
# ========================================================
# dependencies: Xác thực JWT và kiểm tra quyền sở hữu dự án
from backend.api.dependencies import check_project_access, get_current_user_optional
# DuplicateNameError: Ngoại lệ khi trùng tên phiên trong dự án
from backend.core.naming import DuplicateNameError
# get_db: Dependency cấp phiên làm việc CSDL
from backend.db import get_db
# AiSessionUpsertRequest: Lược đồ xác thực dữ liệu tạo/cập nhật phiên AI
from backend.schemas.ai_session import AiSessionUpsertRequest
# AiSessionService: Dịch vụ nghiệp vụ phiên AI và các ngoại lệ miền
from backend.services.ai_session_service import (
    AiSessionNotFoundError,
    AiSessionService,
    AiSessionValidationError,
)

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# (Không áp dụng cho file backend)

ai_sessions_router = APIRouter(prefix="/projects/{project_id}/ai-sessions", tags=["Phiên làm việc AI"])
ai_session_service = AiSessionService()


def get_ai_session_service() -> AiSessionService:
    """Dependency cung cấp AiSessionService hỗ trợ Dependency Injection khi kiểm thử."""
    return ai_session_service


def _parse_upsert_payload(raw_payload: Any) -> AiSessionUpsertRequest:
    """Xác thực JSON đầu vào và chuẩn hóa lỗi Pydantic thành chuỗi `detail` rõ ràng theo hợp đồng API."""
    if not isinstance(raw_payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dữ liệu phiên AI phải là một đối tượng JSON hợp lệ.",
        )
    try:
        return AiSessionUpsertRequest.model_validate(raw_payload)
    except ValidationError as exc:
        first_error = exc.errors()[0] if exc.errors() else {}
        message = str(first_error.get("msg") or "Dữ liệu phiên AI không hợp lệ.")
        if message.startswith("Value error, "):
            message = message[len("Value error, "):]
        raise HTTPException(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            detail=message,
        ) from exc


@ai_sessions_router.get("")
def list_ai_sessions(
    project_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    service: AiSessionService = Depends(get_ai_session_service),
    db: Session = Depends(get_db),
):
    """Lấy danh sách các phiên làm việc AI đã lưu của dự án (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    try:
        sessions = service.list_sessions(db, project_id)
        return {"status": "success", "data": sessions}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể tải danh sách phiên AI: {str(exc)}",
        ) from exc


@ai_sessions_router.get("/{session_id}")
def get_ai_session_detail(
    project_id: int,
    session_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    service: AiSessionService = Depends(get_ai_session_service),
    db: Session = Depends(get_db),
):
    """Lấy chi tiết đầy đủ một phiên làm việc AI thuộc dự án để hiển thị hoặc mở lại."""
    check_project_access(db, project_id, current_user)
    try:
        session = service.get_session(db, project_id, session_id)
        return {"status": "success", "data": session}
    except AiSessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể tải chi tiết phiên AI: {str(exc)}",
        ) from exc


@ai_sessions_router.post("")
def create_ai_session(
    project_id: int,
    raw_payload: Any = Body(...),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    service: AiSessionService = Depends(get_ai_session_service),
    db: Session = Depends(get_db),
):
    """Tạo mới một phiên làm việc AI trong dự án và chỉ trả về thành công sau khi commit hoàn tất."""
    check_project_access(db, project_id, current_user)
    payload = _parse_upsert_payload(raw_payload)
    try:
        created = service.create_session(db, project_id, payload)
        return {"status": "success", "data": created}
    except DuplicateNameError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except AiSessionValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể lưu phiên AI: {str(exc)}",
        ) from exc


@ai_sessions_router.put("/{session_id}")
def update_ai_session(
    project_id: int,
    session_id: int,
    raw_payload: Any = Body(...),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    service: AiSessionService = Depends(get_ai_session_service),
    db: Session = Depends(get_db),
):
    """Cập nhật nguyên tử một phiên làm việc AI hiện có và danh sách ảnh kết quả liên kết."""
    check_project_access(db, project_id, current_user)
    payload = _parse_upsert_payload(raw_payload)
    try:
        updated = service.update_session(db, project_id, session_id, payload)
        return {"status": "success", "data": updated}
    except DuplicateNameError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except AiSessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AiSessionValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể cập nhật phiên AI: {str(exc)}",
        ) from exc


@ai_sessions_router.delete("/{session_id}")
def delete_ai_session(
    project_id: int,
    session_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    service: AiSessionService = Depends(get_ai_session_service),
    db: Session = Depends(get_db),
):
    """Xoá bản lưu sau khi kiểm tra quyền dự án; không xoá sprite của người dùng."""
    check_project_access(db, project_id, current_user)
    try:
        service.delete_session(db, project_id, session_id)
        return {"status": "success", "data": {"id": session_id, "project_id": project_id}}
    except AiSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Không thể xoá phiên AI. Vui lòng thử lại.") from exc
