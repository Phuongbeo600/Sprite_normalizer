"""
Module: backend.core.processing.character_size_normalizer
Mục đích: Tự động chuẩn hóa kích thước nhân vật cho chuỗi frame animation theo số đo nhân vật gốc.
Ai gọi nó: `backend.services.image_post_processing_service` và bộ kiểm thử tự động `tests/`.
Tại sao tồn tại: Co giãn độc lập trục Y (theo chiều cao toàn thân) và trục X (theo chiều rộng vùng đầu)
bằng cùng một cặp hệ số cho toàn bộ bộ animation để giữ nguyên chuyển động, bảo toàn đặc trưng Pixel Art
(Nearest Neighbor, không mờ, không sinh màu trung gian) và căn chỉnh đồng nhất vị trí chân nhân vật.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Cấu trúc dữ liệu, Toán học & Thống kê)
# ========================================================
# dataclass: Khai báo cấu trúc dữ liệu tham chiếu kích thước và kế hoạch co giãn bất biến
from dataclasses import dataclass
# math: Kiểm tra giá trị số hữu hạn khi đọc tham số đo từ Tab Phân tích
import math
# statistics: Tính trung vị (median) kích thước đại diện cho chuỗi frame chống nhiễu
from statistics import median
# typing: Khai báo kiểu dữ liệu cho danh sách ảnh, ánh xạ số đo và giá trị tùy chọn
from typing import Any, List, Mapping, Optional, Sequence, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# PIL (Pillow): Cắt hộp bao, khởi tạo canvas RGBA trong suốt và dán frame sau co giãn
from PIL import Image

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Core Metrics & Sprite Editing)
# ========================================================
# HeuristicAnalyzer: Tái sử dụng thuật toán đo chiều cao toàn thân và chiều rộng vùng đầu
from backend.core.metrics.heuristic_analyzer import HeuristicAnalyzer
# resize_sprite: Tái sử dụng phép co giãn Nearest Neighbor bảo toàn Pixel Art và kênh Alpha
from backend.core.processing.sprite_editing import resize_sprite

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ THUẬT TOÁN (Constants)
# ========================================================
# Giới hạn tỷ lệ chênh lệch giữa trục X và trục Y để tránh bóp méo dị dạng khi một phép đo bị nhiễu
MIN_ANISOTROPY_RATIO = 0.55
MAX_ANISOTROPY_RATIO = 1.80


@dataclass(frozen=True)
class CharacterSizeTarget:
    """Thông số kích thước mục tiêu của nhân vật gốc đã quy đổi theo hệ tọa độ canvas đích."""

    height_px: float
    head_width_px: Optional[float] = None
    bottom_margin_px: int = 0
    height_is_manual: bool = False


@dataclass(frozen=True)
class _FrameMeasurement:
    """Kết quả đo hộp bao toàn thân và chiều rộng vùng đầu của một frame đơn lẻ."""

    bbox: Tuple[int, int, int, int]
    width: int
    height: int
    head_width: int


@dataclass(frozen=True)
class SequenceScalePlan:
    """Kế hoạch co giãn chung và tỷ lệ trục Y riêng khi biết bố cục theo hướng."""

    scale_x: float
    scale_y: float
    measured_height_px: float
    measured_head_width_px: Optional[float]
    overflow_factor: float
    used_front_frames: bool
    direction_scales_y: Tuple[float, ...] = ()


def _parse_positive_float(value: Any) -> Optional[float]:
    """Kiểm tra và ép kiểu số thực dương hữu hạn, loại trừ kiểu boolean và giá trị lỗi."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    return numeric if math.isfinite(numeric) and numeric > 0.0 else None


def _parse_non_negative_int(value: Any) -> Optional[int]:
    """Kiểm tra và ép kiểu số nguyên không âm hữu hạn."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        return None
    return int(round(numeric))


def _extract_from_metrics_dict(
    metrics: Mapping[str, Any],
    target_w: int,
    target_h: int,
) -> Tuple[Optional[float], Optional[float], Optional[int]]:
    """
    Trích xuất chiều cao toàn thân, chiều rộng đầu và khoảng đệm đáy từ báo cáo HeuristicAnalyzer,
    đồng thời quy đổi tỷ lệ sang hệ tọa độ canvas đích nếu độ phân giải khác nhau.

    @param {Mapping[str, Any]} metrics Từ điển số đo từ Tab Phân tích.
    @param {int} target_w Chiều rộng canvas đích.
    @param {int} target_h Chiều cao canvas đích.
    @returns {Tuple[Optional[float], Optional[float], Optional[int]]} (height_px, head_width_px, bottom_margin_px).
    """
    src_w = _parse_positive_float(metrics.get("canvas_width"))
    src_h = _parse_positive_float(metrics.get("canvas_height"))
    ratio_x = (target_w / src_w) if src_w else 1.0
    ratio_y = (target_h / src_h) if src_h else 1.0

    raw_height = _parse_positive_float(metrics.get("visible_height"))
    raw_head_w = _parse_positive_float(metrics.get("head_width"))

    height_px = (raw_height * ratio_y) if raw_height is not None else None
    head_width_px = (raw_head_w * ratio_x) if raw_head_w is not None else None

    bottom_margin: Optional[int] = None
    y_max = _parse_non_negative_int(metrics.get("visible_y_max"))
    if src_h is not None and y_max is not None:
        raw_margin = max(0.0, src_h - float(y_max + 1))
        bottom_margin = min(target_h - 1, max(0, int(round(raw_margin * ratio_y))))

    return height_px, head_width_px, bottom_margin


def _read_manual_metric_px(manual_report: Mapping[str, Any], key: str) -> Optional[float]:
    """Đọc giá trị pixel của một thông số trong báo cáo đo thủ công (hỗ trợ cả `measurements` và `raw_anatomy_metrics`)."""
    measurements = manual_report.get("measurements")
    if isinstance(measurements, Mapping) and key in measurements:
        entry = measurements.get(key)
        if isinstance(entry, Mapping):
            if bool(entry.get("occluded")) or entry.get("status") == "occluded":
                return None
            val = _parse_positive_float(entry.get("value_px"))
            if val is not None:
                return val

    raw_metrics = manual_report.get("raw_anatomy_metrics")
    if isinstance(raw_metrics, Mapping):
        return _parse_positive_float(raw_metrics.get(key))
    return None


def _extract_from_manual_report(
    manual_report: Mapping[str, Any],
    target_w: int,
    target_h: int,
) -> Tuple[Optional[float], Optional[float]]:
    """
    Trích xuất chiều cao toàn thân và chiều rộng đầu từ báo cáo đo thủ công (Point-to-Point) nếu có.

    @param {Mapping[str, Any]} manual_report Báo cáo `manual_region_measurements`.
    @param {int} target_w Chiều rộng canvas đích.
    @param {int} target_h Chiều cao canvas đích.
    @returns {Tuple[Optional[float], Optional[float]]} (height_px, head_width_px).
    """
    image_size = manual_report.get("image_size_px")
    ratio_x = 1.0
    ratio_y = 1.0
    if isinstance(image_size, (list, tuple)) and len(image_size) == 2:
        src_w = _parse_positive_float(image_size[0])
        src_h = _parse_positive_float(image_size[1])
        if src_w and src_h:
            ratio_x = target_w / src_w
            ratio_y = target_h / src_h

    raw_height = _read_manual_metric_px(manual_report, "body_height")
    raw_head_w = _read_manual_metric_px(manual_report, "head_width")
    height_px = (raw_height * ratio_y) if raw_height is not None else None
    head_width_px = (raw_head_w * ratio_x) if raw_head_w is not None else None
    return height_px, head_width_px


def extract_reference_size_target(
    target_canvas_wh: Tuple[int, int],
    reference_metrics: Optional[Mapping[str, Any]] = None,
    manual_region_measurements: Optional[Mapping[str, Any]] = None,
    reference_image: Optional[Image.Image] = None,
) -> Optional[CharacterSizeTarget]:
    """
    Xác định chiều cao toàn thân và chiều rộng đầu mục tiêu từ số đo nhân vật gốc ở Tab Phân tích.
    Thứ tự ưu tiên: số đo người dùng tự đo (`manual_region_measurements`) -> số đo tự động (`metrics`) -> tự đo từ ảnh gốc.

    @param {Tuple[int, int]} target_canvas_wh Kích thước canvas đích (width, height).
    @param {Optional[Mapping[str, Any]]} reference_metrics Số đo `metrics` từ Tab Phân tích.
    @param {Optional[Mapping[str, Any]]} manual_region_measurements Số đo thủ công từ Tab Phân tích.
    @param {Optional[Image.Image]} reference_image Ảnh nhân vật gốc (dùng khi thiếu số đo sẵn).
    @returns {Optional[CharacterSizeTarget]} Thông số mục tiêu hoặc None nếu không đủ dữ liệu tham chiếu.
    """
    target_w, target_h = target_canvas_wh
    if target_w < 1 or target_h < 1:
        return None

    height_px: Optional[float] = None
    head_width_px: Optional[float] = None
    bottom_margin: Optional[int] = None

    # Bước 1: Ưu tiên cao nhất số đo người dùng tự đo thủ công (Point-to-Point) ở Tab Phân tích
    if isinstance(manual_region_measurements, Mapping):
        height_px, head_width_px = _extract_from_manual_report(
            manual_region_measurements, target_w, target_h
        )
    height_is_manual = height_px is not None

    # Bước 2: Lấy lề chân và bổ sung thông số còn thiếu từ số đo tự động `metrics` ở Tab Phân tích
    if isinstance(reference_metrics, Mapping):
        auto_h, auto_head_w, bottom_margin = _extract_from_metrics_dict(
            reference_metrics, target_w, target_h
        )
        if height_px is None:
            height_px = auto_h
        if head_width_px is None:
            head_width_px = auto_head_w

    # Bước 3: Tự đo trực tiếp trên ảnh gốc bằng HeuristicAnalyzer nếu vẫn thiếu thông số
    if (height_px is None or head_width_px is None or bottom_margin is None) and reference_image is not None:
        analyzed = HeuristicAnalyzer.analyze(reference_image, auto_remove_solid_bg=True)
        if analyzed is not None:
            img_h, img_head_w, img_margin = _extract_from_metrics_dict(
                analyzed.to_dict(), target_w, target_h
            )
            if height_px is None:
                height_px = img_h
            if head_width_px is None:
                head_width_px = img_head_w
            if bottom_margin is None:
                bottom_margin = img_margin

    if height_px is None:
        return None

    clamped_h = min(float(target_h), max(1.0, height_px))
    clamped_head_w = (
        min(float(target_w), max(1.0, head_width_px))
        if head_width_px is not None
        else None
    )
    safe_margin = min(target_h - 1, max(0, bottom_margin or 0))
    return CharacterSizeTarget(
        height_px=clamped_h,
        head_width_px=clamped_head_w,
        bottom_margin_px=safe_margin,
        height_is_manual=height_is_manual,
    )


def _measure_frame(frame: Image.Image) -> Optional[_FrameMeasurement]:
    """Đo chiều cao toàn thân và chiều rộng vùng đầu của một frame đã loại bỏ nền."""
    metrics = HeuristicAnalyzer.analyze(frame, auto_remove_solid_bg=False)
    if metrics is None or metrics.visible_width < 1 or metrics.visible_height < 1:
        return None
    bbox = (
        metrics.visible_x_min,
        metrics.visible_y_min,
        metrics.visible_x_max + 1,
        metrics.visible_y_max + 1,
    )
    return _FrameMeasurement(
        bbox=bbox,
        width=metrics.visible_width,
        height=metrics.visible_height,
        head_width=metrics.head_width,
    )


def _compute_direction_scales_y(
    measurements: Sequence[Optional[_FrameMeasurement]],
    columns: int,
    target_height: float,
    default_scale: float,
) -> Tuple[float, ...]:
    """Tính tỷ lệ chiều cao cho mỗi hàng, ưu tiên dáng đứng ở cột đầu.

    @param measurements Số đo các frame theo thứ tự hàng trước, cột sau.
    @param columns Số frame trên mỗi hàng tương ứng với một hướng nhìn.
    @param target_height Chiều cao nhân vật do người dùng đo, theo canvas đích.
    @param default_scale Tỷ lệ dự phòng khi cả hàng rỗng.
    @returns Các tỷ lệ trục Y theo thứ tự hàng.
    """
    scales = []
    for start in range(0, len(measurements), columns):
        idle = measurements[start]
        if idle is not None:
            scales.append(target_height / idle.height)
            continue
        # Nếu thiếu dáng đứng, lấy trung vị các frame còn lại trong cùng hướng.
        heights = [item.height for item in measurements[start:start + columns] if item is not None]
        scales.append(target_height / median(heights) if heights else default_scale)
    return tuple(scales)


def compute_sequence_scale_plan(
    measurements: Sequence[Optional[_FrameMeasurement]],
    target: CharacterSizeTarget,
    target_canvas_wh: Tuple[int, int],
    front_indices: Optional[Sequence[int]] = None,
    direction_columns: Optional[int] = None,
) -> Optional[SequenceScalePlan]:
    """
    Tính một cặp hệ số co giãn độc lập (scale_x, scale_y) dùng chung cho toàn bộ bộ animation.
    Khi biết bố cục, trục Y dùng dáng đứng từng hướng làm mốc.
    Khi thiếu bố cục, dùng trung vị chiều cao toàn bộ dãy frame làm mốc trục Y.

    @param {Sequence[Optional[_FrameMeasurement]]} measurements Danh sách kết quả đo từng frame.
    @param {CharacterSizeTarget} target Thông số mục tiêu của nhân vật gốc.
    @param {Tuple[int, int]} target_canvas_wh Kích thước canvas đích (width, height).
    @param {Optional[Sequence[int]]} front_indices Chỉ số các frame chính diện (vd hàng 0 của sheet 3x5).
    @param direction_columns Số cột của lưới có dáng đứng ở cột đầu mỗi hàng.
    @returns {Optional[SequenceScalePlan]} Kế hoạch co giãn chung hoặc None nếu toàn bộ frame rỗng.
    """
    valid = [item for item in measurements if item is not None]
    if not valid:
        return None

    target_w, target_h = target_canvas_wh
    measured_h = float(median(item.height for item in valid))

    # Ưu tiên các frame chính diện để xác định chiều rộng đầu đại diện (tránh ảnh hưởng góc nhìn nghiêng)
    front_heads = [
        measurements[idx].head_width
        for idx in (front_indices or ())
        if 0 <= idx < len(measurements)
        and measurements[idx] is not None
        and measurements[idx].head_width > 0
    ]
    used_front_frames = bool(front_heads)
    if front_heads:
        measured_head_w: Optional[float] = float(median(front_heads))
    else:
        all_heads = [item.head_width for item in valid if item.head_width > 0]
        measured_head_w = float(median(all_heads)) if all_heads else None

    # Bước 1: Tính hệ số co giãn trục Y theo chiều cao toàn thân (giữ 1.0 nếu sai lệch < 0.5 px)
    scale_y = 1.0 if abs(measured_h - target.height_px) < 0.5 else (target.height_px / measured_h)

    direction_scales_y = ()
    if direction_columns is not None and direction_columns > 0:
        direction_scales_y = _compute_direction_scales_y(
            measurements, direction_columns, target.height_px, scale_y,
        )

    # Bước 2: Tính hệ số co giãn trục X theo chiều rộng vùng đầu, fallback về scale_y nếu thiếu số đo đầu
    if direction_scales_y and target.height_is_manual:
        scale_x = 1.0
    elif target.head_width_px is not None and measured_head_w is not None and measured_head_w > 0.0:
        raw_scale_x = (
            1.0
            if abs(measured_head_w - target.head_width_px) < 0.5
            else (target.head_width_px / measured_head_w)
        )
        # Giới hạn biên chênh lệch giữa X và Y để tránh bóp méo bất thường khi gặp frame lỗi
        min_x = scale_y * MIN_ANISOTROPY_RATIO
        max_x = scale_y * MAX_ANISOTROPY_RATIO
        scale_x = min(max_x, max(min_x, raw_scale_x))
    else:
        scale_x = scale_y

    # Bước 3: Kiểm soát tràn khung canvas chung cho toàn bộ chuỗi animation để không cắt mất chi tiết
    max_projected_w = max(max(1, int(round(item.width * scale_x))) for item in valid)
    overflow_factor = min(1.0, target_w / max_projected_w)
    if not direction_scales_y:
        max_projected_h = max(max(1, int(round(item.height * scale_y))) for item in valid)
        overflow_factor = min(overflow_factor, target_h / max_projected_h)
        scale_y *= overflow_factor
    # Với lưới có dáng đứng, giới hạn chiều rộng độc lập để giữ chiều cao đã đặt.
    scale_x *= overflow_factor

    return SequenceScalePlan(
        scale_x=scale_x,
        scale_y=scale_y,
        measured_height_px=measured_h,
        measured_head_width_px=measured_head_w,
        overflow_factor=overflow_factor,
        used_front_frames=used_front_frames,
        direction_scales_y=direction_scales_y,
    )


def _resize_with_vertical_edges(frame: Image.Image, width: int, height: int) -> Image.Image:
    """Lấy mẫu Nearest Neighbor, giữ hàng trên cùng và dưới cùng khi thu chiều cao.

    @param frame Phần nhân vật đã cắt sát hộp bao.
    @param width Chiều rộng cần dán vào canvas.
    @param height Chiều cao cần dán vào canvas.
    @returns Ảnh RGBA sau khi đổi kích thước.
    """
    if height >= frame.height or height == 1:
        return resize_sprite(frame, width, height)

    # Ánh xạ tâm hàng đầu và cuối của ảnh đích về đúng tâm hai hàng biên của ảnh nguồn.
    step_y = (frame.height - 1) / (height - 1)
    return frame.transform(
        (width, height), Image.Transform.AFFINE,
        (frame.width / width, 0, 0, 0, step_y, (1 - step_y) / 2),
        resample=Image.Resampling.NEAREST,
    )


def normalize_animation_frames_to_reference(
    frames: Sequence[Image.Image],
    target_canvas_wh: Tuple[int, int],
    target: CharacterSizeTarget,
    front_indices: Optional[Sequence[int]] = None,
    direction_columns: Optional[int] = None,
) -> Tuple[List[Image.Image], Optional[SequenceScalePlan]]:
    """
    Chuẩn hóa kích thước theo số đo tham chiếu, giữ nền trong suốt và căn chung đường chân.
    Với lưới theo hướng, dùng cùng tỷ lệ chiều cao cho dáng đứng và các bước đi của từng hướng.

    @param {Sequence[Image.Image]} frames Danh sách ảnh PIL các frame đã cắt và tách nền.
    @param {Tuple[int, int]} target_canvas_wh Kích thước canvas đích (width, height).
    @param {CharacterSizeTarget} target Thông số mục tiêu của nhân vật gốc.
    @param {Optional[Sequence[int]]} front_indices Chỉ số các frame chính diện dùng để đo chiều rộng đầu.
    @param direction_columns Số cột mỗi hướng để áp dụng số đo tay cho dáng đứng và các bước đi.
    @returns {Tuple[List[Image.Image], Optional[SequenceScalePlan]]} Danh sách ảnh đã chuẩn hóa và kế hoạch co giãn.
    """
    target_w, target_h = target_canvas_wh
    if target_w < 1 or target_h < 1:
        raise ValueError("Kích thước canvas đích phải gồm hai số pixel dương.")

    measurements = [_measure_frame(frame) for frame in frames]
    plan = compute_sequence_scale_plan(
        measurements, target, target_canvas_wh, front_indices=front_indices,
        direction_columns=direction_columns,
    )
    if plan is None:
        empty_frames = [Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0)) for _ in frames]
        return empty_frames, None

    # Tính trước kích thước từng frame để khóa chung một đường chân cố định, không cắt đỉnh đầu ở frame cao nhất
    projected_sizes: List[Optional[Tuple[int, int]]] = []
    max_final_h = 0
    for index, item in enumerate(measurements):
        if item is None:
            projected_sizes.append(None)
            continue
        new_w = min(target_w, max(1, int(round(item.width * plan.scale_x))))
        scale_y = plan.scale_y
        if plan.direction_scales_y and direction_columns:
            scale_y = plan.direction_scales_y[index // direction_columns]
        new_h = min(target_h, max(1, int(round(item.height * scale_y))))
        projected_sizes.append((new_w, new_h))
        if new_h > max_final_h:
            max_final_h = new_h

    effective_bottom_margin = min(target.bottom_margin_px, max(0, target_h - max_final_h))

    resize_frame = _resize_with_vertical_edges if plan.direction_scales_y else resize_sprite
    normalized_frames: List[Image.Image] = []
    for frame, item, dims in zip(frames, measurements, projected_sizes):
        canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        if item is None or dims is None:
            normalized_frames.append(canvas)
            continue

        new_w, new_h = dims
        rgba = frame if frame.mode == "RGBA" else frame.convert("RGBA")
        trimmed = None
        resized = None
        try:
            trimmed = rgba.crop(item.bbox)
            if (new_w, new_h) != trimmed.size:
                resized = resize_frame(trimmed, new_w, new_h)
            else:
                resized = trimmed

            # Căn giữa ngang và cố định đường chân (Bottom-Center Anchor) đồng nhất mọi frame
            pos_x = (target_w - new_w) // 2
            pos_y = target_h - effective_bottom_margin - new_h
            # Dán trực tiếp không alpha-blend lên nền (0,0,0,0) để bảo toàn nguyên vẹn từng pixel RGBA
            canvas.paste(resized, (pos_x, pos_y))
            normalized_frames.append(canvas)
        finally:
            if resized is not None and resized is not trimmed:
                resized.close()
            if trimmed is not None:
                trimmed.close()
            if rgba is not frame:
                rgba.close()

    return normalized_frames, plan
