"""
Module: backend.api.v1.sprites_assets
Mục đích: Tuyến API quản lý kho tài nguyên Sprite và khung hình cắt rời trong CSDL (/api/sprites/*).
Ai gọi nó: `backend.api.v1.sprites` (router tổng hợp).
Tại sao tồn tại: Tách bạch nghiệp vụ lưu trữ/truy xuất tài nguyên Sprite khỏi nhóm xử lý ảnh stateless;
toàn bộ truy cập dữ liệu đi qua `SpriteWorkspaceService`, không chạy SQL trực tiếp ở tầng Router.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Bộ đệm, Mã hóa & Kiểu)
# ========================================================
# base64: Mã hóa các frame đã ép kích thước sang Base64 cho trình duyệt
from base64 import b64encode
# io: Bộ đệm đọc byte ảnh tải lên
import io
# typing: Định nghĩa các kiểu tùy chọn và chú thích tham số
from typing import Annotated, Any, Dict, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo router, tiếp nhận multipart upload và trả về HTTP response
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
# sqlalchemy: Phiên làm việc CSDL
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API Middleware, DB & Services)
# ========================================================
# dependencies: Kiểm soát danh tính người dùng và quyền sở hữu dự án/sprite
from backend.api.dependencies import check_project_access, check_sprite_access, get_current_user_optional
# load_control: Kiểm soát tải, Rate Limiting, Concurrency Limiter và giới hạn kích thước
from backend.api.load_control import (
    RATE_LIMIT_UPLOAD,
    check_rate_limit,
    image_proc_concurrency,
    validate_sheet_grid_limits,
    validate_upload_file_size,
)
# parse_manual_grid: Tái sử dụng hàm đọc tọa độ lưới cắt thủ công từ router xử lý
from backend.api.v1.sprites_processing import parse_manual_grid
# get_db: Dependency cấp phiên làm việc CSDL
from backend.db import get_db
# SpriteRepository: Khởi tạo thực thể mặc định cấp cho SpriteWorkspaceService (giữ điểm tiêm kiểm thử)
from backend.repositories.sprite_repository import SpriteRepository
# SpriteService: Dịch vụ cắt và ép kích thước hàng loạt frame
from backend.services.sprite_service import SpriteService
# SpriteWorkspaceService: Điều phối nghiệp vụ lưu trữ và truy xuất kho Sprite
from backend.services.sprite_workspace_service import SpriteWorkspaceService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

sprites_assets_router = APIRouter(tags=["Sprite Operations"])
sprite_repo = SpriteRepository()


def get_sprite_repository() -> SpriteRepository:
    """Dependency cung cấp instance SpriteRepository hỗ trợ Dependency Injection."""
    return sprite_repo


def sprite_workspace() -> SpriteWorkspaceService:
    """Cấp dịch vụ với repository hiện tại, giữ tương thích điểm tiêm kiểm thử."""
    return SpriteWorkspaceService(sprite_repo)


@sprites_assets_router.get("/sprites")
def list_project_sprites(
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lấy danh sách các tấm ảnh sprite đã lưu của dự án (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    try:
        sprites = sprite_workspace().list_sprites(db, project_id)
        return {"status": "success", "sprites": sprites}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy danh sách sprite: {str(exc)}")


@sprites_assets_router.post("/sprites/save-raw")
async def save_raw_sprite(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    name: Optional[str] = Form(None),
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lưu ảnh thô ban đầu vào CSDL với cơ chế băm SHA-256 chống lưu trùng lặp (có kiểm tra quyền sở hữu)."""
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="upload", max_requests=RATE_LIMIT_UPLOAD, current_user=current_user)

    check_project_access(db, project_id, current_user)
    try:
        raw_bytes = await file.read()
        validate_upload_file_size(raw_bytes)
        return await run_in_threadpool(sprite_workspace().save_raw, db, raw_bytes, file.filename, name, project_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu ảnh gốc vào CSDL: {str(exc)}")


@sprites_assets_router.post("/sprites/{sprite_id}/save-processed")
async def save_processed_sprite(
    sprite_id: int,
    file: UploadFile = File(...),
    project_id: int = Form(...),
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lưu trực tiếp ảnh sau khi đã tối ưu/chuẩn hóa vào cột processed_image_data (có kiểm tra quyền sở hữu)."""
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="upload", max_requests=RATE_LIMIT_UPLOAD, current_user=current_user)

    check_project_access(db, project_id, current_user)
    try:
        proc_bytes = await file.read()
        validate_upload_file_size(proc_bytes)
        return await run_in_threadpool(sprite_workspace().save_processed, db, proc_bytes, file.filename, sprite_id, project_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu ảnh tối ưu: {str(exc)}")


@sprites_assets_router.get("/sprites/{sprite_id}/raw")
def get_raw_sprite_image(
    sprite_id: int,
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Tải ra dữ liệu ảnh gốc thật dạng image/png từ CSDL (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    raw_data = sprite_workspace().get_raw_image(db, sprite_id, project_id)
    if not raw_data:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh gốc trong MySQL.")
    return Response(content=raw_data, media_type="image/png")


@sprites_assets_router.get("/sprites/{sprite_id}/processed")
def get_processed_sprite_image(
    sprite_id: int,
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Tải ra dữ liệu ảnh tối ưu thật dạng image/png từ CSDL (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    proc_data = sprite_workspace().get_processed_image(db, sprite_id, project_id)
    if not proc_data:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh tối ưu trong MySQL.")
    return Response(content=proc_data, media_type="image/png")


@sprites_assets_router.delete("/sprites/{sprite_id}")
def delete_sprite(
    sprite_id: int,
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Xóa vĩnh viễn tấm ảnh sprite và toàn bộ khung cắt liên quan khỏi CSDL (có kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    success = sprite_workspace().delete_sprite(db, sprite_id, project_id)
    return {"status": "success" if success else "failed", "message": f"Đã xóa sprite ID {sprite_id} khỏi MySQL"}


@sprites_assets_router.post("/sprites/save-sliced-pack")
async def save_sliced_pack(
    file: Annotated[UploadFile, File(description="Tệp ảnh Sprite Sheet gốc")],
    project_id: Annotated[int, Form(description="Mã định danh dự án")],
    rows: Annotated[int, Form(description="Số hàng trong lưới")],
    columns: Annotated[int, Form(description="Số cột trong lưới")],
    folder_name: Annotated[str, Form(description="Tên thư mục gom nhóm")] = "Mặc định",
    auto_anchor: Annotated[bool, Form(description="Tự động căn tâm và neo chân")] = False,
    fps: Annotated[int, Form(description="Tốc độ khung hình hoạt họa")] = 6,
    target_width: Annotated[Optional[int], Form(description="Chiều rộng mục tiêu cho từng frame (nếu ép kích thước)")] = None,
    target_height: Annotated[Optional[int], Form(description="Chiều cao mục tiêu cho từng frame (nếu ép kích thước)")] = None,
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
    x_cuts_json: Annotated[Optional[str], Form()] = None,
    y_cuts_json: Annotated[Optional[str], Form()] = None,
):
    """Lưu trọn gói bộ Sprite Sheet và toàn bộ các khung hình đã cắt rời vào CSDL (có kiểm tra quyền sở hữu)."""
    validate_sheet_grid_limits(rows, columns, target_width, target_height)
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="upload", max_requests=RATE_LIMIT_UPLOAD, current_user=current_user)

    check_project_access(db, project_id, current_user)
    try:
        x_cuts, y_cuts = parse_manual_grid(x_cuts_json, y_cuts_json)
        raw_bytes = await file.read()
        validate_upload_file_size(raw_bytes)
        with image_proc_concurrency:
            return await run_in_threadpool(
                sprite_workspace().save_sliced_pack,
                db, raw_bytes, file.filename, project_id, rows, columns, folder_name,
                auto_anchor, fps, target_width, target_height, x_cuts, y_cuts,
            )
    except HTTPException:
        raise
    except ValueError as exc:
        if x_cuts_json is not None or y_cuts_json is not None:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu bộ frame vào thư mục: {str(exc)}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu bộ frame vào thư mục: {str(exc)}")


@sprites_assets_router.get("/sprites/{sprite_id}/frames")
def get_sprite_frames(
    sprite_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lấy danh sách các frame cắt rời của một tấm Sprite Sheet trong CSDL (có kiểm tra quyền sở hữu)."""
    check_sprite_access(db, sprite_id, current_user)
    try:
        return sprite_workspace().get_frames(db, sprite_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy danh sách frame: {str(exc)}")


@sprites_assets_router.get("/sprites/frames/{frame_id}/image")
def get_frame_image(
    frame_id: int,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Tải ảnh nhị phân trực tiếp của một frame cắt rời từ CSDL dạng image/png (có kiểm tra quyền sở hữu)."""
    ws = sprite_workspace()
    owner_sprite_id = ws.get_frame_sprite_id(db, frame_id)
    if owner_sprite_id is not None:
        check_sprite_access(db, owner_sprite_id, current_user)

    img_bytes = ws.get_frame_image(db, frame_id)
    if not img_bytes:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh frame trong MySQL.")
    return Response(content=img_bytes, media_type="image/png")


@sprites_assets_router.post("/sprites/batch-resize-sheet")
async def batch_resize_sheet(
    file: UploadFile = File(..., description="Tệp ảnh Sprite Sheet gốc"),
    rows: int = Form(..., description="Số hàng trong lưới"),
    columns: int = Form(..., description="Số cột trong lưới"),
    target_width: int = Form(..., description="Chiều rộng mục tiêu cho từng frame"),
    target_height: int = Form(..., description="Chiều cao mục tiêu cho từng frame"),
    auto_anchor: bool = Form(False, description="Tự động căn tâm và neo chân"),
    x_cuts_json: Annotated[Optional[str], Form()] = None,
    y_cuts_json: Annotated[Optional[str], Form()] = None,
):
    """Ép kích thước hàng loạt toàn bộ các frame trong Sprite Sheet bằng Nearest Neighbor."""
    if target_width < 1 or target_height < 1:
        raise HTTPException(status_code=400, detail="Chiều rộng và chiều cao mục tiêu phải >= 1 pixel.")

    try:
        x_cuts, y_cuts = parse_manual_grid(x_cuts_json, y_cuts_json)
        raw_bytes = await file.read()

        def _perform_batch_resize():
            img = SpriteService.open_oriented_image(io.BytesIO(raw_bytes))
            try:
                return [
                    {"name": name, "size": [target_width, target_height], "png": b64encode(png).decode("utf-8")}
                    for name, _size, png in SpriteService.resized_sheet_frames(
                        img, rows, columns, target_width, target_height,
                        auto_anchor=auto_anchor, x_cuts=x_cuts, y_cuts=y_cuts,
                    )
                ]
            finally:
                img.close()

        frames_result = await run_in_threadpool(_perform_batch_resize)
        return {
            "status": "success",
            "rows": rows,
            "columns": columns,
            "target_width": target_width,
            "target_height": target_height,
            "frame_count": len(frames_result),
            "frames": frames_result,
        }
    except ValueError as exc:
        if x_cuts_json is not None or y_cuts_json is not None:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        raise HTTPException(status_code=500, detail=f"Lỗi khi ép kích thước frame hàng loạt: {str(exc)}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi ép kích thước frame hàng loạt: {str(exc)}")
