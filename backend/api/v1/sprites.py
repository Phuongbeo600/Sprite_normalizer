"""
Module: backend.api.v1.sprites
Mục đích: Bộ định tuyến tổng hợp cho phân hệ Sprite (gom nhóm xử lý ảnh stateless và quản lý tài nguyên).
Ai gọi nó: `backend.api.router` và các bộ kiểm thử đơn vị/tích hợp.
Tại sao tồn tại: Giữ nguyên đường dẫn import công khai `sprites_router` cùng các biểu tượng phụ thuộc
để tương thích ngược 100% sau khi phân tách trách nhiệm thành `sprites_processing` và `sprites_assets`.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Standard Library)
# ========================================================
# (Không cần phụ thuộc trực tiếp ở tầng tổng hợp)

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo router tổng hợp gắn kết hai phân hệ con
from fastapi import APIRouter

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Sub-routers & Re-exports)
# ========================================================
# get_db: Tái xuất để giữ tương thích override dependency trong các bài kiểm thử
from backend.db import get_db
# SpriteService: Tái xuất phục vụ điểm móc kiểm thử `resized_sheet_frames`
from backend.services.sprite_service import SpriteService
# Nhóm tuyến API quản lý tài nguyên Sprite trong CSDL
from backend.api.v1.sprites_assets import (
    batch_resize_sheet,
    get_frame_image,
    get_sprite_frames,
    get_sprite_repository,
    save_raw_sprite,
    save_sliced_pack,
    sprite_repo,
    sprite_workspace,
    sprites_assets_router,
)
# Nhóm tuyến API xử lý, phân tích ảnh Sprite không lưu trạng thái
from backend.api.v1.sprites_processing import (
    analyze_character,
    analyze_sprite_colors,
    detect_sprite_resolution,
    measure_manual_regions,
    parse_manual_grid as _parse_manual_grid,
    resize_sprite,
    slice_sprite_sheet,
    sprites_processing_router,
    validate_image_upload as _validate_image_upload,
)

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

sprites_router = APIRouter(tags=["Sprite Operations"])
sprites_router.include_router(sprites_processing_router)
sprites_router.include_router(sprites_assets_router)

__all__ = [
    "sprites_router",
    "sprites_processing_router",
    "sprites_assets_router",
    "sprite_repo",
    "get_sprite_repository",
    "sprite_workspace",
    "analyze_character",
    "analyze_sprite_colors",
    "detect_sprite_resolution",
    "measure_manual_regions",
    "resize_sprite",
    "slice_sprite_sheet",
    "save_raw_sprite",
    "save_sliced_pack",
    "get_sprite_frames",
    "get_frame_image",
    "batch_resize_sheet",
    "SpriteService",
    "get_db",
    "_validate_image_upload",
    "_parse_manual_grid",
]
