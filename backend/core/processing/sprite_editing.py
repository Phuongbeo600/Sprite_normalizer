"""Thay đổi độ phân giải và cắt sprite sheet theo lưới."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON
# Iterator: Duyệt từng frame theo thứ tự hàng.
from collections.abc import Iterator

# 2. THƯ VIỆN BÊN NGOÀI
# Pillow: Lấy mẫu pixel và cắt từng ô.
from PIL import Image
# NumPy: Đọc dữ liệu RGBA để dò lưới pixel.
import numpy as np

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
# Thuật toán dùng chung với phân tích màu để dò và khôi phục lưới.
from backend.core.metrics.pixel_art_metrics import detect_pixel_grid, restore_native

# 4. ĐỊNH DẠNG GIAO DIỆN VÀ MÀU SẮC
# Không áp dụng cho backend.

# Tổng pixel của toàn bộ frame thủ công sau đệm: tối đa 128 MiB RGBA thô,
# chưa tính chi phí bộ nhớ ảnh nguồn, bản ghép và thư viện xử lý.
MAX_MANUAL_GRID_PIXELS = 32 * 1024 * 1024


def recover_native_sprite(image: Image.Image) -> tuple[Image.Image, float]:
    """Khôi phục mỗi ô của lưới đã nhận diện về một pixel."""
    source = image.convert("RGBA")
    rgba = np.asarray(source)
    grid = detect_pixel_grid(rgba, min_edges_per_axis=3)
    if grid.period == 1:
        return image, 1.0

    # Khi lưới gần hệ số nguyên, kiểm tra xem ảnh có phải bản phóng pixel chính xác.
    factor = round(grid.period)
    if not (image.width % factor or image.height % factor):
        size = (image.width // factor, image.height // factor)
        candidate = source.resize(size, Image.Resampling.NEAREST)
        if candidate.resize(image.size, Image.Resampling.NEAREST).tobytes() == source.tobytes():
            return candidate, float(factor)

    return Image.fromarray(restore_native(rgba, grid)), grid.period


def resize_sprite(image: Image.Image, width: int, height: int) -> Image.Image:
    """Thu nhỏ hoặc điều chỉnh kích thước ảnh RGBA theo số pixel yêu cầu (Nearest Neighbor)."""
    if width < 1 or height < 1:
        raise ValueError("Kích thước mới phải lớn hơn hoặc bằng 1 pixel.")
    return image.convert("RGBA").resize((width, height), Image.Resampling.NEAREST)


def _validate_manual_cuts(cuts: list[int], count: int, extent: int, axis: str) -> None:
    """Kiểm tra biên cắt nguyên, tăng nghiêm ngặt và nằm trong ảnh gốc.

    @param cuts Danh sách biên của một trục.
    @param count Số ô trên trục.
    @param extent Kích thước ảnh trên trục.
    @param axis Tên trục dùng trong thông báo lỗi.
    @returns None khi dữ liệu hợp lệ.
    """
    if not isinstance(cuts, list) or len(cuts) != count + 1:
        raise ValueError(f"Biên {axis} phải là danh sách gồm {count + 1} tọa độ.")
    if any(type(value) is not int for value in cuts):
        raise ValueError(f"Tọa độ biên {axis} phải là số nguyên, không chấp nhận boolean.")
    if cuts[0] < 0 or cuts[-1] > extent or any(left >= right for left, right in zip(cuts, cuts[1:])):
        raise ValueError(f"Biên {axis} phải tăng nghiêm ngặt trong đoạn từ 0 đến {extent}.")


def _fit_axis_to_gaps(mask: np.ndarray, nominal_cuts: list[int], label: str) -> list[int]:
    """Giữ biên an toàn và dời biên đang cắt vào nét sang khe trống gần nhất.

    @param mask Mặt nạ nhân vật với trục cần xét ở chiều đầu tiên.
    @param nominal_cuts Các biên xuất phát tính theo lưới đều.
    @param label Tên trục để thông báo chính xác hàng hoặc cột có vấn đề.
    @returns Các biên mới theo thứ tự, giữ các pixel nội dung ở mép ảnh.
    """
    occupied = np.any(mask, axis=1)
    lines = np.flatnonzero(occupied)
    if not lines.size:
        return nominal_cuts

    # Hai dải nội dung liên tiếp cách nhau ít nhất một hàng pixel trong suốt.
    gaps = [int((left + right + 1) // 2) for left, right in zip(lines[:-1], lines[1:]) if right - left > 1]
    cuts = nominal_cuts.copy()
    cuts[0] = min(cuts[0], int(lines[0]))
    cuts[-1] = max(cuts[-1], int(lines[-1]) + 1)
    for index, cut in enumerate(nominal_cuts[1:-1], start=1):
        before, after = mask[cut - 1], mask[cut]
        # Kiểm tra cả nét chéo để nhận ra hai hàng pixel vẫn thuộc cùng một hình.
        crossing = np.any(before & after) or np.any(before[:-1] & after[1:]) or np.any(before[1:] & after[:-1])
        if not crossing:
            continue

        # Mỗi biên chỉ tìm trong vùng gần nó hơn hai biên bên cạnh.
        lower = (nominal_cuts[index - 1] + cut) / 2
        upper = (cut + nominal_cuts[index + 1]) / 2
        nearby = [gap for gap in gaps if lower <= gap <= upper and gap > cuts[index - 1]]
        if not nearby:
            raise ValueError(
                f"Không tìm thấy khe trong suốt an toàn giữa {label} {index} và {index + 1}. "
                "Hãy kiểm tra lại số hàng, số cột hoặc chỉnh đường cắt thủ công trong Xử lý ảnh."
            )
        cuts[index] = min(nearby, key=lambda gap: abs(gap - cut))
    return cuts


def _slice_padded_grid(source_image, x_cuts, y_cuts, normalizer, auto_anchor, alpha_threshold):
    """Cắt các ô có kích thước khác nhau rồi đệm về chung một canvas RGBA.

    @param source_image Sprite sheet đang cắt.
    @param x_cuts Biên các cột theo pixel của sheet.
    @param y_cuts Biên các hàng theo pixel của sheet.
    @param normalizer Bộ xác định hộp bao phần hiển thị.
    @param auto_anchor Bật căn giữa ngang và neo chân.
    @param alpha_threshold Ngưỡng alpha xác định pixel nội dung.
    @returns Các frame đã đệm theo thứ tự hàng.
    """
    width = max(right - left for left, right in zip(x_cuts, x_cuts[1:]))
    height = max(bottom - top for top, bottom in zip(y_cuts, y_cuts[1:]))
    frame_count = (len(x_cuts) - 1) * (len(y_cuts) - 1)
    if width * height * frame_count > MAX_MANUAL_GRID_PIXELS:
        raise ValueError(f"Tổng số pixel của các khung sau đệm vượt giới hạn {MAX_MANUAL_GRID_PIXELS} pixel.")
    for top, bottom in zip(y_cuts, y_cuts[1:]):
        for left, right in zip(x_cuts, x_cuts[1:]):
            canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            with source_image.crop((left, top, right, bottom)) as cell:
                if auto_anchor:
                    bbox = normalizer.get_bounding_box(cell, alpha_threshold=alpha_threshold)
                    if bbox:
                        # Nội dung luôn vừa canvas lớn nhất nên chỉ cắt và neo, không cần thu phóng.
                        with cell.crop(bbox) as content:
                            canvas.paste(content, ((width - content.width) // 2, height - content.height))
                else:
                    # Dán không dùng mặt nạ để giữ nguyên RGB và alpha của từng pixel.
                    canvas.paste(cell, ((width - cell.width) // 2, height - cell.height))
            yield canvas


def slice_sheet(
    image: Image.Image,
    rows: int,
    columns: int,
    auto_anchor: bool = False,
    trim_outer_padding: bool = True,
    alpha_threshold: int = 20,
    x_cuts: list[int] | None = None,
    y_cuts: list[int] | None = None,
) -> Iterator[Image.Image]:
    """
    Cắt lưới Sprite Sheet tổng quát thành các frame đều nhau:
    - Hỗ trợ trim_outer_padding (Content-Aware): Tự động phát hiện và gọt bỏ khoảng lề trống thừa xung quanh
      (đặc biệt hiệu quả với ảnh AI sinh ra có lề rộng 2 bên) trước khi chia lưới.
    - Thuật toán căn giữa lưới (Center Margin): tự động cân bằng phần dư pixel sang 2 bên mép viền.
    - Khi bật chế độ tự động và có alpha, dời biên đang cắt vào nét sang khe trong suốt.
    - Hoạt động với mọi kích thước ảnh, không ép buộc phải chia hết chẵn.
    - Hỗ trợ auto_anchor: tự động căn giữa ngang và neo chân sát đáy cho từng frame.
    @param x_cuts Biên cột theo pixel ảnh gốc đã chuẩn hóa EXIF, gồm cả hai mép ngoài.
    @param y_cuts Biên hàng theo pixel ảnh gốc đã chuẩn hóa EXIF, gồm cả hai mép ngoài.
    @param trim_outer_padding Bật gọt lề và dò khe; tắt để giữ lưới chia đều.
    @returns Các frame theo thứ tự hàng, đệm về cùng kích thước khi lưới không đều.
    """
    if rows < 1 or columns < 1 or rows * columns > 256:
        raise ValueError("Lưới cắt phải có từ 1 đến 256 frame.")

    # SpriteNormalizer: Dùng để phát hiện vùng nội dung thực và chuẩn hóa frame
    from .normalizer import SpriteNormalizer
    normalizer = SpriteNormalizer(anchor="bottom_center")

    source_image = image.convert("RGBA")

    if x_cuts is not None or y_cuts is not None:
        if x_cuts is None or y_cuts is None:
            raise ValueError("Lưới thủ công phải cung cấp đủ biên cột và biên hàng.")
        _validate_manual_cuts(x_cuts, columns, source_image.width, "X")
        _validate_manual_cuts(y_cuts, rows, source_image.height, "Y")
        # Cắt trực tiếp trên ảnh gốc, bỏ qua gọt lề để bảo toàn hệ tọa độ đã kéo.
        yield from _slice_padded_grid(source_image, x_cuts, y_cuts, normalizer, auto_anchor, alpha_threshold)
        return

    # Tự động gọt bỏ lề trống thừa (Content-Aware Padding Trim) khi phát hiện lề trống lớn bất thường
    trimmed_to_content = False
    if trim_outer_padding:
        bbox = normalizer.get_bounding_box(source_image, alpha_threshold=alpha_threshold)
        if bbox:
            xmin, ymin, xmax, ymax = bbox
            cell_w_nominal = source_image.width / columns
            left_m = xmin
            right_m = source_image.width - xmax

            # Chỉ gọt khi phát hiện lề thừa hai bên đáng kể (lớn hơn 30% bề rộng một ô danh định hoặc lề trái > 50% ô)
            if (left_m >= cell_w_nominal * 0.3 and right_m >= cell_w_nominal * 0.3) or (left_m > cell_w_nominal * 0.5):
                source_image = source_image.crop((xmin, ymin, xmax, ymax))
                trimmed_to_content = True

    # Kích thước chuẩn của từng ô frame sau khi đã xử lý lề
    width = source_image.width // columns
    height = source_image.height // rows
    if width < 1 or height < 1:
        raise ValueError("Kích thước ảnh quá nhỏ so với số hàng hoặc số cột yêu cầu.")

    # Tính lề đệm đối xứng để đưa lưới cắt vào chính giữa ảnh, bỏ phần pixel lẻ ở rìa
    margin_x = (source_image.width % columns) // 2
    margin_y = (source_image.height % rows) // 2

    if trim_outer_padding and (rows > 1 or columns > 1):
        nominal_x = [margin_x + index * width for index in range(columns + 1)]
        nominal_y = [margin_y + index * height for index in range(rows + 1)]
        with source_image.getchannel("A") as alpha:
            mask = np.asarray(alpha) > alpha_threshold
        # Ảnh nền đặc không cung cấp thông tin alpha để suy ra khe giữa các ô.
        if trimmed_to_content or not mask.all():
            adjusted_y = _fit_axis_to_gaps(mask, nominal_y, "hàng")
            adjusted_x = _fit_axis_to_gaps(mask.T, nominal_x, "cột")
            if adjusted_x != nominal_x or adjusted_y != nominal_y:
                yield from _slice_padded_grid(
                    source_image, adjusted_x, adjusted_y, normalizer, auto_anchor, alpha_threshold,
                )
                return

    frame_normalizer = None
    if auto_anchor:
        frame_normalizer = SpriteNormalizer(target_width=width, target_height=height, anchor="bottom_center")

    for row in range(rows):
        for column in range(columns):
            left = margin_x + column * width
            top = margin_y + row * height
            cell = source_image.crop((left, top, left + width, top + height))
            if auto_anchor and frame_normalizer is not None:
                cell = frame_normalizer.normalize_frame(cell, alpha_threshold=alpha_threshold)
            yield cell
