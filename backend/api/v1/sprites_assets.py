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
# json: Giải mã metadata và thông số các frame tải lên
import json
# typing: Định nghĩa các kiểu tùy chọn và chú thích tham số
from typing import Annotated, Any, Dict, List, Literal, Optional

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
# DuplicateNameError: Ngoại lệ khi tên ảnh đơn trùng trong cùng dự án
from backend.core.naming import DuplicateNameError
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
    ws = sprite_workspace()
    affected_sessions = ws.list_affected_ai_sessions(db, sprite_id, project_id)
    success = ws.delete_sprite(db, sprite_id, project_id)
    payload: Dict[str, Any] = {
        "status": "success" if success else "failed",
        "message": f"Đã xóa sprite ID {sprite_id} khỏi MySQL",
        "affected_ai_sessions": affected_sessions if success else [],
    }
    if success and affected_sessions:
        names = ", ".join(item["name"] for item in affected_sessions[:3])
        extra = f" và {len(affected_sessions) - 3} phiên khác" if len(affected_sessions) > 3 else ""
        payload["warning"] = (
            f"Ảnh đã được gỡ khỏi {len(affected_sessions)} phiên AI ({names}{extra}); các phiên vẫn được giữ nguyên."
        )
    return payload


@sprites_assets_router.delete("/sprites/{sprite_id}/{variant}")
def delete_sprite_variant(
    sprite_id: int,
    variant: Literal["raw", "processed"],
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Xoá phiên bản được chọn; chỉ xoá toàn bộ bản ghi khi không còn ảnh nào."""
    check_project_access(db, project_id, current_user)
    try:
        result = sprite_workspace().delete_sprite_variant(db, sprite_id, project_id, variant)
        return {"status": "success", **result}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Không thể xoá phiên bản ảnh.") from exc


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


@sprites_assets_router.get("/workspace/single-sprites")
def list_workspace_single_sprites(
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lấy danh sách ảnh đơn đã lưu trong Kho Ảnh Đơn của dự án (kiểm tra quyền sở hữu)."""
    check_project_access(db, project_id, current_user)
    try:
        items = sprite_workspace().list_single_assets(db, project_id)
        return {"status": "success", "items": items}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tải danh sách ảnh đơn: {str(exc)}") from exc


@sprites_assets_router.post("/workspace/single-sprites")
async def save_workspace_single_sprite(
    file: Annotated[UploadFile, File(description="Tệp ảnh đơn hiện tại cần lưu vào hồ sơ")],
    project_id: Annotated[int, Form(description="Mã định danh dự án")],
    name: Annotated[str, Form(description="Tên hiển thị của ảnh đơn trong kho")],
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lưu trạng thái ảnh đơn hiện tại vào `workspace_single_sprites` (không ghi vào `project_sprites`)."""
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="upload", max_requests=RATE_LIMIT_UPLOAD, current_user=current_user)

    check_project_access(db, project_id, current_user)
    try:
        raw_bytes = await file.read()
        validate_upload_file_size(raw_bytes)
        extra_meta = {"original_filename": file.filename} if file.filename else None
        saved = await run_in_threadpool(
            sprite_workspace().save_single_asset,
            db,
            project_id,
            name,
            raw_bytes,
            extra_meta,
        )
        msg = (
            f"Ảnh này giống hệt bản lưu '{saved['name']}' đã có trong Kho Ảnh Đơn."
            if saved.get("is_duplicate")
            else f"Đã lưu ảnh đơn '{saved['name']}' vào Kho Ảnh Đơn."
        )
        return {"status": "success", "message": msg, **saved}
    except HTTPException:
        raise
    except DuplicateNameError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu ảnh đơn vào hồ sơ: {str(exc)}") from exc


@sprites_assets_router.get("/workspace/single-sprites/{single_id}/image")
def get_workspace_single_sprite_image(
    single_id: int,
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Đọc dữ liệu ảnh đơn nguyên bản từ `workspace_single_sprites` thuộc đúng dự án."""
    check_project_access(db, project_id, current_user)
    img_bytes, media_type = sprite_workspace().get_single_asset_image_payload(db, single_id, project_id)
    if not img_bytes:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh đơn trong dự án.")
    return Response(content=img_bytes, media_type=media_type)


@sprites_assets_router.get("/workspace/sheet-packs")
def list_workspace_sheet_packs(
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lấy danh sách bộ frame Sheet đã lưu trong Kho Ảnh Sheet của dự án."""
    check_project_access(db, project_id, current_user)
    try:
        items = sprite_workspace().list_sheet_packs(db, project_id)
        return {"status": "success", "items": items}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tải danh sách bộ ảnh Sheet: {str(exc)}") from exc


@sprites_assets_router.post("/workspace/sheet-packs")
async def save_workspace_sheet_pack(
    files: Annotated[List[UploadFile], File(description="Danh sách các frame PNG cắt rời")],
    project_id: Annotated[int, Form(description="Mã định danh dự án")],
    name: Annotated[str, Form(description="Tên bộ ảnh Sheet hiển thị trong kho")],
    folder_name: Annotated[Optional[str], Form(description="Tên thư mục gom nhóm")] = None,
    metadata_json: Annotated[Optional[str], Form(description="Metadata lưới cắt, FPS và kích thước frame")] = None,
    frame_names_json: Annotated[Optional[str], Form(description="Danh sách tên từng frame")] = None,
    frame_indices_json: Annotated[Optional[str], Form(description="Danh sách thứ tự từng frame")] = None,
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lưu bộ frame cắt rời vào `workspace_sheet_packs` & `workspace_sheet_frames` (không ghi sang `project_sprites`)."""
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="upload", max_requests=RATE_LIMIT_UPLOAD, current_user=current_user)

    check_project_access(db, project_id, current_user)
    try:
        pack_meta = json.loads(metadata_json) if metadata_json else {}
        frame_names = json.loads(frame_names_json) if frame_names_json else []
        frame_indices = json.loads(frame_indices_json) if frame_indices_json else []
        if not isinstance(pack_meta, dict) or not isinstance(frame_names, list) or not isinstance(frame_indices, list):
            raise ValueError("Metadata hoặc danh sách thông tin frame không đúng định dạng JSON.")

        frames_payload: List[Dict[str, Any]] = []
        for pos, upload in enumerate(files, start=1):
            raw_bytes = await upload.read()
            validate_upload_file_size(raw_bytes)
            idx = int(frame_indices[pos - 1]) if pos - 1 < len(frame_indices) else pos
            fname = (
                str(frame_names[pos - 1])
                if pos - 1 < len(frame_names) and frame_names[pos - 1]
                else (upload.filename or f"frame_{idx:03}.png")
            )
            frames_payload.append({"index": idx, "name": fname, "bytes": raw_bytes})

        saved = await run_in_threadpool(
            sprite_workspace().save_sheet_asset_pack,
            db,
            project_id,
            folder_name or name,
            name,
            frames_payload,
            None,
            int(pack_meta.get("rows") or 1),
            int(pack_meta.get("columns") or 1),
            bool(pack_meta.get("auto_anchor", False)),
            int(pack_meta.get("fps") or 6),
            pack_meta.get("target_width"),
            pack_meta.get("target_height"),
            None,
            None,
            pack_meta,
        )
        msg = (
            f"Bộ {saved['frame_count']} frame này giống hệt bản lưu '{saved['sheet_name']}' đã có trong Kho Ảnh Sheet."
            if saved.get("is_duplicate")
            else f"Đã lưu bộ {saved['frame_count']} frame '{saved['sheet_name']}' vào Kho Ảnh Sheet!"
        )
        return {"status": "success", "message": msg, **saved}
    except HTTPException:
        raise
    except DuplicateNameError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu bộ ảnh Sheet: {str(exc)}") from exc


@sprites_assets_router.get("/workspace/sheet-packs/{pack_id}/frames")
def get_workspace_sheet_pack_frames(
    pack_id: int,
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Lấy danh sách các frame cắt rời của một bộ ảnh trong Kho Ảnh Sheet."""
    check_project_access(db, project_id, current_user)
    payload = sprite_workspace().get_sheet_pack_frames(db, pack_id, project_id)
    if not payload:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ ảnh Sheet trong dự án.")
    return payload


@sprites_assets_router.get("/workspace/sheet-packs/frames/{frame_id}/image")
def get_workspace_sheet_frame_image(
    frame_id: int,
    project_id: int = Query(..., description="Mã dự án"),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Tải dữ liệu nhị phân PNG của một frame cắt rời trong Kho Ảnh Sheet."""
    check_project_access(db, project_id, current_user)
    img_bytes = sprite_workspace().get_sheet_frame_image(db, frame_id, project_id)
    if not img_bytes:
        raise HTTPException(status_code=404, detail="Không tìm thấy frame trong Kho Ảnh Sheet.")
    return Response(content=img_bytes, media_type="image/png")
