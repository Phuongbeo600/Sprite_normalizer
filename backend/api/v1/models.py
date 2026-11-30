"""
Module: backend.api.v1.models
Mục đích: Tuyến REST API quản lý và tải xuống các gói model AI Local (Prompt Enhancer, Chatbot RAG, Dịch thuật Offline).
Ai gọi nó: Giao diện Tab Cài đặt (`LocalModelsManager.jsx`) và các kịch bản kiểm thử tích hợp.
Tại sao tồn tại: Cung cấp giao diện HTTP chuẩn hóa dùng chung cho cả chế độ Web và Desktop (Single Codebase).
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu dữ liệu)
# ========================================================
# typing: Khai báo kiểu tùy chọn cho thông tin người dùng xác thực
from typing import Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo router, Dependency Injection và mã lỗi HTTP
from fastapi import APIRouter, Depends, HTTPException
# pydantic: Xác thực thân yêu cầu đổi thư mục lưu trữ
from pydantic import BaseModel, Field

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Xác thực, Đường dẫn & Dịch vụ Model)
# ========================================================
# get_current_user_optional: Xác thực JWT khi gọi API thay đổi cấu hình/tải/xóa model
from backend.api.dependencies import get_current_user_optional
# ModelManagerService: Dịch vụ xử lý toàn bộ nghiệp vụ tải, xác minh, xóa và đổi thư mục model
from backend.services.model_manager_service import ModelManagerError, ModelManagerService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

models_router = APIRouter(prefix="/models", tags=["Local AI Models Manager"])


class UpdateModelsStorageRequest(BaseModel):
    """Yêu cầu thay đổi thư mục lưu trữ các tệp model AI Local."""

    models_dir: str = Field(..., min_length=1, description="Đường dẫn thư mục lưu trữ model mới.")


def _require_model_write_permission(current_user: Optional[dict] = Depends(get_current_user_optional)) -> None:
    """Yêu cầu phiên đăng nhập hợp lệ cho các thao tác tải, hủy tải, xóa hoặc đổi thư mục model."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để quản lý model AI Local.")


@models_router.get("")
def list_local_models():
    """Liệt kê toàn bộ model AI Local, trạng thái cài đặt, tiến trình tải và tài nguyên máy."""
    try:
        return ModelManagerService.list_models()
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.post("/{model_id}/download")
def download_local_model(
    model_id: str,
    _: None = Depends(_require_model_write_permission),
):
    """Bắt đầu tải mới hoặc tiếp tục tải gián đoạn (HTTP Range) một gói model AI Local."""
    try:
        return {"status": "started", "model": ModelManagerService.start_download(model_id)}
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.post("/{model_id}/cancel")
def cancel_local_model_download(
    model_id: str,
    _: None = Depends(_require_model_write_permission),
):
    """Hủy tiến trình đang tải xuống (giữ lại phần đã tải `.part` để tiếp tục sau)."""
    try:
        return {"status": "cancelled", "model": ModelManagerService.cancel_download(model_id)}
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.post("/{model_id}/verify")
def verify_local_model(model_id: str):
    """Kiểm tra tính toàn vẹn định dạng và mã băm SHA-256 của tệp model đã cài đặt."""
    try:
        return ModelManagerService.verify_model(model_id)
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.delete("/{model_id}")
def delete_local_model(
    model_id: str,
    _: None = Depends(_require_model_write_permission),
):
    """Xóa tệp model khỏi ổ đĩa (bị chặn nếu model đang được sử dụng hoặc đang tải)."""
    try:
        return {"status": "deleted", "model": ModelManagerService.delete_model(model_id)}
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.put("/storage")
def update_models_storage_dir(
    payload: UpdateModelsStorageRequest,
    _: None = Depends(_require_model_write_permission),
):
    """Thay đổi thư mục lưu trữ model AI Local và lưu bền vững vào `config.json`."""
    try:
        return ModelManagerService.set_models_dir(payload.models_dir)
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.post("/packs/{pack_id}/download")
def download_ai_pack(
    pack_id: str,
    _: None = Depends(_require_model_write_permission),
):
    """Tải trọn gói một chức năng AI (tự động cài runtime llama.cpp nếu thiếu và tải các model phụ thuộc)."""
    try:
        return ModelManagerService.start_pack_download(pack_id)
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.post("/packs/{pack_id}/cancel")
def cancel_ai_pack_download(
    pack_id: str,
    _: None = Depends(_require_model_write_permission),
):
    """Tạm dừng / hủy tiến trình tải của một gói AI (giữ lại phần đã tải để tiếp tục sau)."""
    try:
        return ModelManagerService.cancel_pack_download(pack_id)
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)


@models_router.delete("/packs/{pack_id}")
def delete_ai_pack(
    pack_id: str,
    _: None = Depends(_require_model_write_permission),
):
    """Xóa toàn bộ tệp model thuộc một gói AI khỏi ổ đĩa (bị chặn nếu đang sử dụng)."""
    try:
        return ModelManagerService.delete_pack(pack_id)
    except ModelManagerError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message)
