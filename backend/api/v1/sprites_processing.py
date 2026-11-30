"""
Module: backend.api.v1.sprites_processing
Mục đích: Tuyến API xử lý, phân tích ảnh Sprite không lưu trạng thái và xuất gói Godot 4.
Ai gọi nó: `backend.api.v1.sprites` (router tổng hợp).
Tại sao tồn tại: Tách bạch nhóm nghiệp vụ xử lý ảnh stateless khỏi nhóm CRUD kho tài nguyên Sprite,
không import trực tiếp thuật toán lõi hay Repository ở tầng Router.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Bộ đệm, JSON & Kiểu dữ liệu)
# ========================================================
# base64: Chuyển các PNG đã cắt sang dữ liệu xem trước trên trình duyệt
from base64 import b64encode
# dataclasses: Chuyển đổi dataclass CharacterMetrics sang dict
from dataclasses import asdict
# io: Bộ đệm đọc byte ảnh tải lên
import io
# json: Đọc các vùng và đoạn đo gửi từ trình vẽ sprite
import json
# typing: Định nghĩa các kiểu tùy chọn và chú thích tham số
from typing import Annotated, Any, Dict, Literal, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo router, nhận file upload, Request và xử lý HTTP response
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
# PIL: Chỉ dùng ngoại lệ DecompressionBombError để bắt lỗi ảnh quá khổ
from PIL import Image

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API Middleware & Services)
# ========================================================
# dependencies: Kiểm soát danh tính người dùng qua JWT/Fallback
from backend.api.dependencies import get_current_user_optional
# load_control: Kiểm soát tải, Rate Limiting, Concurrency Limiter và giới hạn lưới
from backend.api.load_control import (
    RATE_LIMIT_IMAGE_PROC,
    check_rate_limit,
    image_proc_concurrency,
    validate_sheet_grid_limits,
    validate_upload_file_size,
)
# AnatomyService: Dịch vụ phân tích giải phẫu học và tạo ảnh trực quan
from backend.services.character.anatomy_service import AnatomyService
# SpriteService: Dịch vụ xử lý ảnh, cắt sheet, đo màu và chuẩn hóa sprite
from backend.services.sprite_service import SpriteService
# GodotExportService: Dịch vụ đóng gói tài nguyên nhân vật xuất xưởng cho Godot 4
from backend.services.testbed.godot_export_service import GodotExportService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

sprites_processing_router = APIRouter(tags=["Sprite Operations"])


def validate_image_upload(file: UploadFile) -> None:
    """Kiểm tra định dạng file tải lên có phải là hình ảnh hay không."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File tải lên phải là định dạng hình ảnh.")


def parse_manual_grid(x_cuts_json: str | None, y_cuts_json: str | None) -> tuple:
    """
    Đọc hai danh sách biên JSON và từ chối biểu mẫu thiếu hoặc sai cấu trúc.

    @param x_cuts_json Chuỗi JSON các biên cột hoặc None khi cắt đều.
    @param y_cuts_json Chuỗi JSON các biên hàng hoặc None khi cắt đều.
    @returns Cặp danh sách biên để dịch vụ kiểm tra tọa độ theo ảnh.
    """
    if x_cuts_json is None and y_cuts_json is None:
        return None, None
    if x_cuts_json is None or y_cuts_json is None:
        raise ValueError("Lưới thủ công phải cung cấp đủ x_cuts_json và y_cuts_json.")
    try:
        x_cuts, y_cuts = json.loads(x_cuts_json), json.loads(y_cuts_json)
    except (TypeError, ValueError) as error:
        raise ValueError("Biên cắt thủ công phải là danh sách JSON hợp lệ.") from error
    if not isinstance(x_cuts, list) or not isinstance(y_cuts, list):
        raise ValueError("Biên cắt thủ công phải là hai danh sách JSON.")
    return x_cuts, y_cuts


@sprites_processing_router.post("/detect-resolution")
def detect_sprite_resolution(file: Annotated[UploadFile, File()]):
    """Trả kích thước lưới nhận diện và PNG đã khôi phục nếu ảnh bị phóng to."""
    try:
        return SpriteService.detect_resolution_from_stream(file.file)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail="Không đọc được lưới pixel của ảnh.") from error


@sprites_processing_router.post("/resize")
def resize_sprite(
    file: Annotated[UploadFile, File()],
    target_width: Annotated[int, Form(ge=1)],
    target_height: Annotated[int, Form(ge=1)],
):
    """Thu nhỏ ảnh và trả PNG đúng kích thước đã chọn."""
    try:
        png_bytes = SpriteService.resize_image_stream(file.file, target_width, target_height)
        return Response(png_bytes, media_type="image/png")  # Response trả về một đối tượng luôn chứ không phải file json
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (OSError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail="Không đọc được ảnh sprite.") from error


@sprites_processing_router.post("/slice-sheet")
def slice_sprite_sheet(
    file: Annotated[UploadFile, File()],  # không điền gì trong File() vì là trường bắt buộc nếu người dùng không tải file lên sẽ báo lỗi
    rows: Annotated[int, Form(ge=1, le=256)],
    columns: Annotated[int, Form(ge=1, le=256)],
    output: Annotated[Literal["json", "zip"], Form()] = "json",
    auto_anchor: Annotated[bool, Form()] = False,  # tự động căn tâm, neo chân
    target_width: Annotated[Optional[int], Form(ge=1)] = None,
    target_height: Annotated[Optional[int], Form(ge=1)] = None,
    trim_outer_padding: Annotated[bool, Form()] = True,  # tự động nhận diện và gọt bỏ lề trống thừa xung quanh
    x_cuts_json: Annotated[Optional[str], Form()] = None,
    y_cuts_json: Annotated[Optional[str], Form()] = None,
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    """Cắt lưới Sprite Sheet thích ứng và trả danh sách PNG hoặc tệp ZIP (Hỗ trợ auto_anchor, ép độ phân giải & gọt lề trống)."""
    validate_sheet_grid_limits(rows, columns, target_width, target_height)
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="image_proc", max_requests=RATE_LIMIT_IMAGE_PROC, current_user=current_user)

    try:
        x_cuts, y_cuts = parse_manual_grid(x_cuts_json, y_cuts_json)
        with image_proc_concurrency:
            image = SpriteService.open_oriented_image(file.file)
            try:
                if output == "zip":
                    return Response(
                        SpriteService.sheet_zip(
                            image,
                            rows,
                            columns,
                            auto_anchor=auto_anchor,
                            target_width=target_width,
                            target_height=target_height,
                            trim_outer_padding=trim_outer_padding,
                            x_cuts=x_cuts,
                            y_cuts=y_cuts,
                        ),
                        media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="sprite-frames.zip"'},  # Cho phép tải file từ hệ thống xuống
                    )
                return {"frames": [
                    {"name": name, "width": width, "height": height, "png": b64encode(png).decode("ascii")}
                    for name, (width, height), png in SpriteService.sheet_frames(
                        image, rows, columns, auto_anchor=auto_anchor, trim_outer_padding=trim_outer_padding,
                        x_cuts=x_cuts, y_cuts=y_cuts,
                    )
                ]}
            finally:
                image.close()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (OSError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail="Không đọc được sprite sheet.") from error


@sprites_processing_router.post("/batch-resize-sheet")
def batch_resize_sheet_stateless(
    file: Annotated[UploadFile, File()],
    rows: Annotated[int, Form(ge=1, le=256)],
    columns: Annotated[int, Form(ge=1, le=256)],
    target_width: Annotated[int, Form(ge=1)],
    target_height: Annotated[int, Form(ge=1)],
    auto_anchor: Annotated[bool, Form()] = False,
    trim_outer_padding: Annotated[bool, Form()] = True,
    x_cuts_json: Annotated[Optional[str], Form()] = None,
    y_cuts_json: Annotated[Optional[str], Form()] = None,
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    """Cắt lưới Sprite Sheet và ép toàn bộ các khung hình về độ phân giải yêu cầu bằng Nearest Neighbor."""
    validate_sheet_grid_limits(rows, columns, target_width, target_height)
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="image_proc", max_requests=RATE_LIMIT_IMAGE_PROC, current_user=current_user)

    try:
        x_cuts, y_cuts = parse_manual_grid(x_cuts_json, y_cuts_json)
        with image_proc_concurrency:
            image = SpriteService.open_oriented_image(file.file)
            try:
                resized_frames = [
                    {"name": name, "width": target_width, "height": target_height,
                     "png": b64encode(png).decode("ascii")}
                    for name, _size, png in SpriteService.resized_sheet_frames(
                        image, rows, columns, target_width, target_height,
                        auto_anchor=auto_anchor, trim_outer_padding=trim_outer_padding,
                        x_cuts=x_cuts, y_cuts=y_cuts,
                    )
                ]
                return {
                    "status": "success",
                    "target_width": target_width,
                    "target_height": target_height,
                    "frame_count": len(resized_frames),
                    "frames": resized_frames,
                }
            finally:
                image.close()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (OSError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail="Không đọc được sprite sheet.") from error


@sprites_processing_router.post("/analyze-colors")
def analyze_sprite_colors(file: UploadFile = File(...)):
    """Đo màu và đặc trưng pixel trên máy chủ ứng dụng."""
    try:
        return SpriteService.analyze_colors_from_stream(file.file)  # analyze_color-thuật toán phân tích màu và exif_transpose là xoay ảnh về đúng chiều
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail="Không đọc được ảnh để phân tích màu.") from error


@sprites_processing_router.post("/measure-regions")
def measure_manual_regions(file: UploadFile = File(...), regions_json: str = Form(...)):
    """Tính 11 số đo giải phẫu bằng Python thuần từ tọa độ điểm đo (Point-to-Point) trên ảnh gốc."""
    try:
        image = SpriteService.open_oriented_image(file.file)
        try:
            return AnatomyService.measure_manual_regions(image, json.loads(regions_json))
        finally:
            image.close()
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@sprites_processing_router.post("/normalize")
async def normalize_sprite(
    file: UploadFile = File(...),
    target_width: int = Form(64),
    target_height: int = Form(64),
    anchor: str = Form("bottom_center"),
    ground_y: Optional[int] = Form(None),
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    """Chuẩn hóa kích thước khung hình sprite, cắt viền thừa và căn lề điểm neo."""
    validate_image_upload(file)
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="image_proc", max_requests=RATE_LIMIT_IMAGE_PROC, current_user=current_user)

    try:
        contents = await file.read()
        validate_upload_file_size(contents)
        with image_proc_concurrency:
            png_bytes = await run_in_threadpool(
                SpriteService.normalize_image_bytes,
                image_bytes=contents,
                target_width=target_width,
                target_height=target_height,
                anchor=anchor,
                ground_y=ground_y,
            )
            return Response(content=png_bytes, media_type="image/png")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý sprite: {str(e)}")


@sprites_processing_router.post("/analyze")
async def analyze_character(
    file: UploadFile = File(...),
    auto_remove_bg: bool = Form(True),
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    """Đo tỷ lệ và tạo lớp phủ bằng các thuật toán Python."""
    validate_image_upload(file)
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="image_proc", max_requests=RATE_LIMIT_IMAGE_PROC, current_user=current_user)

    try:
        contents = await file.read()
        validate_upload_file_size(contents)

        def _perform_analysis():
            with image_proc_concurrency:
                image = SpriteService.open_oriented_image(io.BytesIO(contents))
                try:
                    metrics, message, annotated_b64 = AnatomyService.analyze_sprite(  # metrics chứa dữ liệu đầu , cổ, chân ở python đã tính
                        image=image, auto_remove_bg=auto_remove_bg,
                    )
                    if not metrics:
                        return None, message, None, None
                    regions = AnatomyService.measure_anatomy_regions(image, metrics, auto_remove_bg)
                    return metrics, message, annotated_b64, regions
                finally:
                    image.close()

        metrics, message, annotated_b64, regions = await run_in_threadpool(_perform_analysis)
        if not metrics:
            raise HTTPException(status_code=400, detail=message)

        return {
            "status": "success",
            "message": message,
            "metrics": asdict(metrics),
            "region_measurements": regions,
            "annotated_image": annotated_b64,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi phân tích giải phẫu: {str(e)}")


@sprites_processing_router.post("/export-godot")
def export_godot_package(
    file: Annotated[UploadFile, File()],
    rows: Annotated[int, Form(ge=1, le=256)] = 3,
    columns: Annotated[int, Form(ge=1, le=256)] = 5,
    fps: Annotated[float, Form(ge=1.0, le=60.0)] = 8.0,
    move_speed: Annotated[float, Form(ge=10.0, le=1000.0)] = 120.0,
    character_name: Annotated[str, Form()] = "Player",
    auto_anchor: Annotated[bool, Form()] = True,
    http_request: Request = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    """Đóng gói toàn bộ tài nguyên nhân vật cho Godot Engine 4 (PNG, TRES, TSCN, GD) thành file ZIP."""
    validate_sheet_grid_limits(rows, columns)
    if http_request is not None and hasattr(http_request, "headers"):
        check_rate_limit(http_request, scope="image_proc", max_requests=RATE_LIMIT_IMAGE_PROC, current_user=current_user)

    try:
        with image_proc_concurrency:
            image = SpriteService.open_oriented_image(file.file)
            try:
                zip_bytes = GodotExportService.export_godot_package(
                    image=image,
                    rows=rows,
                    columns=columns,
                    fps=fps,
                    move_speed=move_speed,
                    character_name=character_name,
                    auto_anchor=auto_anchor,
                )
            finally:
                image.close()
            clean_filename = f"{character_name.strip() or 'Player'}_godot4.zip"
            return Response(
                zip_bytes,
                media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="{clean_filename}"'},
            )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Lỗi khi đóng gói tài nguyên Godot: {str(error)}") from error
