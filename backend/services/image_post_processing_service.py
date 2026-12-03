"""Điều phối hậu xử lý sheet AI, giữ nguyên ảnh provider khi bất kỳ bước nào lỗi."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON
# base64, binascii: Giải mã/mã hóa ảnh Base64 an toàn cho sheet và ảnh mẫu tham chiếu
from base64 import b64decode, b64encode
import binascii
# collections.abc: Khai báo kiểu ánh xạ cho dữ liệu số đo giải phẫu từ Tab Phân tích
from collections.abc import Mapping
# io: Bộ đệm ảnh PNG trong bộ nhớ RAM
import io
# logging: Ghi nhận thông số hậu xử lý và cảnh báo dự phòng
import logging
# typing: Khai báo kiểu tùy chọn cho dữ liệu số đo tham chiếu
from typing import Any

# 2. THƯ VIỆN BÊN NGOÀI
# PIL (Pillow): Đọc, chuẩn hóa EXIF và ghép ảnh Sprite Sheet RGBA
from PIL import Image, ImageOps, UnidentifiedImageError

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
# image_proc_concurrency, validate_sheet_grid_limits: Kiểm soát đồng thời và giới hạn lưới sheet
from backend.api.load_control import image_proc_concurrency, validate_sheet_grid_limits
# CharacterSizeTarget, extract_reference_size_target, normalize_animation_frames_to_reference:
# Chuẩn hóa kích thước nhân vật đồng nhất cho chuỗi animation theo chiều cao toàn thân và chiều rộng đầu
from backend.core.processing.character_size_normalizer import (
    CharacterSizeTarget,
    extract_reference_size_target,
    normalize_animation_frames_to_reference,
)
# BackgroundMaskExtractor, BackgroundSpec: Phân tích và tách nền giả, khử halo, dọn chấm rác
from backend.core.processing.masking import BackgroundMaskExtractor, BackgroundSpec
# recover_native_sprite: Khôi phục lưới pixel thật trước khi tách nền và cắt frame
from backend.core.processing.sprite_editing import recover_native_sprite
# Schemas hậu xử lý ảnh sinh ra từ AI
from backend.schemas.image_gen import GeneratedImageItem, ImagePostProcessingResult, ProcessedFrame
# SpriteService: Cắt lưới sheet, mã hóa PNG và phương án dự phòng ép khung hình
from backend.services.sprite_service import SpriteService

# 4. CẤU HÌNH
logger = logging.getLogger(__name__)


class ImagePostProcessingService:
    @staticmethod
    def _safe_analyze_background(native: Image.Image) -> BackgroundSpec | None:
        """Phân tích nền trên toàn sheet đã khôi phục lưới; trả về None nếu lỗi hoặc không chắc chắn."""
        try:
            return BackgroundMaskExtractor.analyze_background(native)
        except Exception:
            logger.exception('Phân tích nền giả thất bại; giữ nguyên nền gốc.')
            return None

    @staticmethod
    def _remove_frames_background(frames: list, bg_spec: BackgroundSpec | None) -> list:
        """Tách nền giả, khử viền halo và dọn chấm rác từng frame; giữ frame gốc nếu xử lý lỗi."""
        cleaned_frames = []
        for name, size, png in frames:
            try:
                with Image.open(io.BytesIO(png)) as frame_img:
                    if bg_spec is not None:
                        cleaned = BackgroundMaskExtractor.remove_background_with_spec(
                            frame_img, bg_spec, clean_specks=True
                        )
                    else:
                        cleaned = BackgroundMaskExtractor.clean_frame_specks(frame_img)
                    try:
                        cleaned_frames.append((name, size, SpriteService.encode_png(cleaned)))
                    finally:
                        if cleaned is not frame_img:
                            cleaned.close()
            except Exception:
                logger.exception('Tách nền frame %s thất bại; giữ nguyên frame gốc.', name)
                cleaned_frames.append((name, size, png))
        return cleaned_frames

    @staticmethod
    def _compose_processed_sheet(
        frame_pngs: list[bytes],
        rows: int,
        columns: int,
        frame_width: int,
        frame_height: int,
    ) -> str:
        """Ghép các khung hình đã chuẩn hóa thành một tấm Sprite Sheet PNG hoàn chỉnh dạng Base64."""
        canvas = Image.new('RGBA', (columns * frame_width, rows * frame_height), (0, 0, 0, 0))
        try:
            for index, png in enumerate(frame_pngs):
                row_idx = index // columns
                col_idx = index % columns
                with Image.open(io.BytesIO(png)) as tile:
                    canvas.paste(tile, (col_idx * frame_width, row_idx * frame_height))
            return b64encode(SpriteService.encode_png(canvas)).decode('ascii')
        finally:
            canvas.close()

    @staticmethod
    def _clean_sheet_before_slicing(
        oriented: Image.Image,
        native: Image.Image,
    ) -> tuple[Image.Image, Image.Image, BackgroundSpec | None]:
        """Tách nền giả trước khi cắt lưới để `trim_outer_padding` gọt đúng lề trống; trả (native_đích, sheet_đã_sạch, bg_spec)."""
        bg_spec = ImagePostProcessingService._safe_analyze_background(native)
        working_native = native

        # Nếu quá trình hạ lưới làm nhòe ô cờ mịn ở ảnh gốc, thử tách nền trên ảnh gốc rồi khôi phục lại lưới
        if bg_spec is None and native is not oriented:
            raw_spec = ImagePostProcessingService._safe_analyze_background(oriented)
            if raw_spec is not None:
                cleaned_oriented = BackgroundMaskExtractor.remove_background_with_spec(oriented, raw_spec)
                try:
                    rebuilt_native, _ = recover_native_sprite(cleaned_oriented)
                finally:
                    if cleaned_oriented is not oriented:
                        cleaned_oriented.close()
                if native is not oriented:
                    native.close()
                return rebuilt_native, rebuilt_native, raw_spec

        if bg_spec is None:
            return working_native, working_native, None

        cleaned_sheet = BackgroundMaskExtractor.remove_background_with_spec(working_native, bg_spec)
        return working_native, cleaned_sheet, bg_spec

    @staticmethod
    def _decode_reference_image(reference_image_b64: str | None) -> Image.Image | None:
        """Giải mã ảnh nhân vật gốc từ chuỗi Base64/Data URL; trả về None nếu dữ liệu không hợp lệ."""
        if not reference_image_b64 or not reference_image_b64.strip():
            return None
        cleaned = reference_image_b64.strip()
        encoded = cleaned.split(',', 1)[1] if cleaned.startswith('data:') and ',' in cleaned else cleaned
        try:
            raw_bytes = b64decode(''.join(encoded.split()), validate=True)
            with Image.open(io.BytesIO(raw_bytes)) as source:
                return ImageOps.exif_transpose(source).convert('RGBA')
        except (binascii.Error, ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError):
            logger.warning('Không thể giải mã ảnh tham chiếu gốc để đo kích thước mục tiêu.')
            return None

    @staticmethod
    def _resolve_reference_size_target(
        target_canvas_wh: tuple[int, int],
        reference_metrics: Mapping[str, Any] | None,
        manual_region_measurements: Mapping[str, Any] | None,
        reference_image_b64: str | None,
    ) -> CharacterSizeTarget | None:
        """Trích xuất chiều cao toàn thân và chiều rộng đầu mục tiêu từ số đo Tab Phân tích hoặc ảnh gốc."""
        try:
            target = extract_reference_size_target(
                target_canvas_wh,
                reference_metrics=reference_metrics,
                manual_region_measurements=manual_region_measurements,
            )
            if target is not None and target.head_width_px is not None:
                return target
            if not reference_image_b64:
                return target
            ref_img = ImagePostProcessingService._decode_reference_image(reference_image_b64)
            if ref_img is None:
                return target
            try:
                return extract_reference_size_target(
                    target_canvas_wh,
                    reference_metrics=reference_metrics,
                    manual_region_measurements=manual_region_measurements,
                    reference_image=ref_img,
                )
            finally:
                ref_img.close()
        except Exception:
            logger.exception('Đọc số đo kích thước nhân vật gốc thất bại; dùng cơ chế ép khung dự phòng.')
            return None

    @staticmethod
    def _resize_frames_to_canvas(
        frames: list,
        width: int,
        height: int,
        size_target: CharacterSizeTarget | None,
        columns: int = 5,
    ) -> list[tuple[str, tuple[int, int], bytes]]:
        """Chuẩn hóa 15 frame theo kích thước nhân vật gốc (nếu có) hoặc dự phòng bằng ImageOps.pad."""
        if size_target is None:
            return list(SpriteService.resize_frames(frames, width, height, keep_ratio=True))

        pil_frames: list[Image.Image] = []
        normalized_imgs: list[Image.Image] = []
        try:
            for _name, _size, png in frames:
                with Image.open(io.BytesIO(png)) as opened:
                    pil_frames.append(opened.convert('RGBA'))

            # Hàng đầu tiên (chỉ số 0..columns-1) là các frame chính diện trên sheet 3x5 chuẩn
            front_indices = range(0, min(columns, len(pil_frames)))
            normalized_imgs, plan = normalize_animation_frames_to_reference(
                pil_frames,
                (width, height),
                size_target,
                front_indices=front_indices,
                direction_columns=columns,
            )
            if plan is not None:
                logger.info(
                    'Chuẩn hóa kích thước nhân vật: ref=(H=%.1f, headW=%s), gen=(H=%.1f, headW=%s), '
                    'scale=(X=%.3f, Y=%.3f), scale_y_by_direction=%s, overflow_k=%.3f, front_only=%s',
                    size_target.height_px,
                    size_target.head_width_px,
                    plan.measured_height_px,
                    plan.measured_head_width_px,
                    plan.scale_x,
                    plan.scale_y,
                    plan.direction_scales_y,
                    plan.overflow_factor,
                    plan.used_front_frames,
                )

            return [
                (name, img.size, SpriteService.encode_png(img))
                for (name, _size, _png), img in zip(frames, normalized_imgs)
            ]
        finally:
            for img in normalized_imgs:
                img.close()
            for img in pil_frames:
                img.close()

    @staticmethod
    def _mirror_side_row_frames(
        frames: list[tuple[str, tuple[int, int], bytes]],
        columns: int = 5,
        side_row_index: int = 1,
    ) -> list[tuple[str, tuple[int, int], bytes]]:
        """
        Lật gương ngang 5 frame Hàng 2 (Side View) từ quay trái sang quay phải
        để đồng nhất quy ước hướng mặc định với Testbed và Godot (`flip_h = direction.x < 0`).
        """
        oriented_frames: list[tuple[str, tuple[int, int], bytes]] = []
        for index, (name, size, png) in enumerate(frames):
            if (index // columns) != side_row_index:
                oriented_frames.append((name, size, png))
                continue
            with Image.open(io.BytesIO(png)) as frame_img:
                mirrored = ImageOps.mirror(frame_img)
                try:
                    oriented_frames.append((name, mirrored.size, SpriteService.encode_png(mirrored)))
                finally:
                    mirrored.close()
        return oriented_frames

    @staticmethod
    def process(
        image: GeneratedImageItem,
        native_size_wh: tuple[int, int] | None,
        reference_metrics: Mapping[str, Any] | None = None,
        manual_region_measurements: Mapping[str, Any] | None = None,
        reference_image_b64: str | None = None,
    ) -> ImagePostProcessingResult:
        """Đo lưới → phân tích & tách nền sheet → cắt 15 frame → làm sạch từng frame → chuẩn hóa kích thước nhân vật → lật Hàng 2 quay phải → ghép sheet."""
        step = 'resolution'
        labels = {'resolution': 'kiểm tra độ phân giải thật', 'decode': 'đọc ảnh gốc',
                  'grid': 'đo lưới', 'slice': 'cắt sheet', 'resize': 'ép độ phân giải'}
        try:
            if native_size_wh is None:
                return ImagePostProcessingResult(status='skipped', failed_step=step,
                    message='AI đã tạo ảnh thành công. Chưa hậu xử lý: thiếu độ phân giải thật từ Tab Phân tích; giữ ảnh gốc.')
            width, height = native_size_wh
            validate_sheet_grid_limits(3, 5, width, height)
            if width < 1 or height < 1:
                raise ValueError('Độ phân giải thật phải gồm hai số pixel dương.')
            step = 'decode'
            raw = b64decode(image.b64_data, validate=True)
            with image_proc_concurrency, Image.open(io.BytesIO(raw)) as source, ImageOps.exif_transpose(source) as oriented:
                step = 'grid'
                native, _scale = recover_native_sprite(oriented)
                cleaned_sheet = native
                try:
                    # Phân tích và tách nền trước khi cắt để lề trống ngoài sheet được gọt chính xác
                    native, cleaned_sheet, bg_spec = ImagePostProcessingService._clean_sheet_before_slicing(
                        oriented, native
                    )
                    step = 'slice'
                    frames = list(SpriteService.sheet_frames(cleaned_sheet, 3, 5))
                    if len(frames) != 15:
                        raise ValueError(f'Sheet 3×5 cần đủ 15 frame, nhận được {len(frames)}.')
                    # Làm sạch bổ sung từng frame (phòng trường hợp sau cắt mới lộ mép nền hoặc hốc kín)
                    frames = ImagePostProcessingService._remove_frames_background(frames, bg_spec)
                    step = 'resize'
                    size_target = ImagePostProcessingService._resolve_reference_size_target(
                        (width, height),
                        reference_metrics=reference_metrics,
                        manual_region_measurements=manual_region_measurements,
                        reference_image_b64=reference_image_b64,
                    )
                    resized_frames = ImagePostProcessingService._resize_frames_to_canvas(
                        frames, width, height, size_target, columns=5
                    )
                    # Lật ngang Hàng 2 (Side View) sang quay phải đúng chuẩn Testbed và Godot Engine
                    resized_frames = ImagePostProcessingService._mirror_side_row_frames(
                        resized_frames, columns=5, side_row_index=1
                    )
                    processed = []
                    frame_pngs = []
                    for index, (name, size, png) in enumerate(resized_frames):
                        data = b64encode(png).decode('ascii')
                        frame_pngs.append(png)
                        processed.append(ProcessedFrame(id=f'{image.id}_{index + 1:03}', name=name,
                            b64_data=data, data_url=f'data:image/png;base64,{data}',
                            width=size[0], height=size[1], row=index // 5, column=index % 5,
                            aspect_ratio=f'{width}:{height}'))
                    if len(processed) != 15:
                        raise ValueError('Ép độ phân giải không trả đủ 15 frame.')
                    # Ghép 15 frame đã chuẩn hóa thành tấm Sprite Sheet sau hậu xử lý để lưu và hiển thị
                    sheet_b64 = ImagePostProcessingService._compose_processed_sheet(
                        frame_pngs, rows=3, columns=5, frame_width=width, frame_height=height
                    )
                    return ImagePostProcessingResult(
                        status='success',
                        message='Đã chuẩn hóa 15 frame.',
                        frames=processed,
                        sheet_b64_data=sheet_b64,
                        sheet_data_url=f'data:image/png;base64,{sheet_b64}',
                    )
                finally:
                    if cleaned_sheet is not native and cleaned_sheet is not oriented:
                        cleaned_sheet.close()
                    if native is not oriented:
                        native.close()
        except Exception as error:
            logger.exception('Image post-processing failed at %s', step)
            return ImagePostProcessingResult(status='error', failed_step=step,
                message=f'AI đã tạo ảnh thành công. Hậu xử lý lỗi tại bước {labels[step]}: {error}. Giữ ảnh gốc.')
