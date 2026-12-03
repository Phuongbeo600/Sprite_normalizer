# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống & Bộ đệm dữ liệu)
# ========================================================
# io: Xử lý luồng byte trong bộ nhớ RAM cho ảnh
import io
# zipfile: Đóng gói các frame PNG để tải cùng lúc.
from zipfile import ZipFile
# typing: Định nghĩa các kiểu dữ liệu
from typing import Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# PIL (Pillow): Mở và xuất định dạng ảnh
from PIL import Image, ImageOps

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Core Normalizer)
# ========================================================
# SpriteNormalizer: Thuật toán cắt biên và căn lề điểm neo
from backend.core.processing.normalizer import SpriteNormalizer
# HeuristicPaletteAnalyzer: Ánh xạ báo cáo màu sang cấu trúc hồ sơ hiện có.
from backend.core.metrics.palette_analyzer import HeuristicPaletteAnalyzer
# analyze_sprite: Phân tích màu, lưới và viền bằng thuật toán Python.
from backend.core.metrics.pixel_art_metrics import analyze_sprite
# color_noise_statistics: Giữ thống kê màu nhất quán với thuật toán tạo palette.
from backend.core.metrics.metric_primitives import color_noise_statistics
# slice_sheet: Cắt từng ô, giữ kích thước và phần trong suốt của ô gốc.
# resize_sprite: Thu nhỏ hoặc ép kích thước từng ô theo thuật toán Nearest Neighbor
# recover_native_sprite: Khôi phục độ phân giải pixel thật từ ảnh đã bị phóng to
from backend.core.processing.sprite_editing import recover_native_sprite, slice_sheet, resize_sprite

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


class SpriteService:
    """Xử lý ảnh sprite và đóng gói kết quả xuất."""

    @staticmethod
    def encode_png(image: Image.Image) -> bytes:
        """Mã hóa ảnh thành PNG trong bộ nhớ và tự động giải phóng buffer."""
        with io.BytesIO() as buffer:
            image.save(buffer, format="PNG")
            return buffer.getvalue()

    @classmethod
    def sheet_frames(
        cls,
        image: Image.Image,
        rows: int,
        columns: int,
        auto_anchor: bool = False,
        trim_outer_padding: bool = True,
        x_cuts: list[int] | None = None,
        y_cuts: list[int] | None = None,
    ):
        """Trả tên, kích thước và PNG cho mỗi ô của sheet (tự động đóng frame để giải phóng RAM)."""
        for index, frame in enumerate(slice_sheet(
            image, rows, columns, auto_anchor=auto_anchor,
            trim_outer_padding=trim_outer_padding, x_cuts=x_cuts, y_cuts=y_cuts,
        ), start=1):
            try:
                yield f"frame_{index:03}.png", frame.size, cls.encode_png(frame)
            finally:
                frame.close()

    @classmethod
    def resized_sheet_frames(cls, image, rows, columns, target_width, target_height,
                             auto_anchor=False, trim_outer_padding=True, x_cuts=None, y_cuts=None):
        """Cắt và ép các ô, trả tên, kích thước và PNG để từng API tự định dạng kết quả (giải phóng RAM từng frame).

        @param image Ảnh sheet đã được bên gọi áp dụng hướng EXIF.
        @returns Bộ lặp tên frame, kích thước đích và dữ liệu PNG.
        """
        yield from cls.resize_frames(
            cls.sheet_frames(image, rows, columns, auto_anchor=auto_anchor,
                             trim_outer_padding=trim_outer_padding, x_cuts=x_cuts, y_cuts=y_cuts),
            target_width, target_height,
        )

    @classmethod
    def resize_frames(cls, frames, target_width, target_height, keep_ratio=False):
        """Ép danh sách frame đã cắt; dùng chung với ép sheet hàng loạt."""
        for name, _size, png in frames:
            with Image.open(io.BytesIO(png)) as frame:
                if keep_ratio:
                    # Pillow đệm trong suốt, neo đáy giữa và lấy mẫu Nearest Neighbor.
                    with frame.convert("RGBA") as rgba:
                        resized = ImageOps.pad(rgba, (target_width, target_height),
                                               method=Image.Resampling.NEAREST,
                                               color=(0, 0, 0, 0), centering=(0.5, 1.0))
                else:
                    resized = resize_sprite(frame, target_width, target_height)
                try:
                    yield name, resized.size, cls.encode_png(resized)
                finally:
                    resized.close()

    @classmethod
    def sheet_zip(
        cls,
        image: Image.Image,
        rows: int,
        columns: int,
        auto_anchor: bool = False,
        target_width: Optional[int] = None,
        target_height: Optional[int] = None,
        trim_outer_padding: bool = True,
        x_cuts: list[int] | None = None,
        y_cuts: list[int] | None = None,
    ) -> bytes:
        """Đóng gói các PNG theo đúng thứ tự hiển thị (Hỗ trợ ép kích thước Nearest Neighbor và gọt lề trống)."""
        use_godot_names = (rows, columns) == (3, 5)
        directions = ("down", "side", "up")
        with io.BytesIO() as buffer:
            with ZipFile(buffer, "w") as archive:
                frames = cls.sheet_frames(
                    image, rows, columns, auto_anchor=auto_anchor,
                    trim_outer_padding=trim_outer_padding, x_cuts=x_cuts, y_cuts=y_cuts,
                )
                for index, (name, (w, h), png) in enumerate(frames):
                    if use_godot_names:
                        row, column = divmod(index, columns)
                        direction = directions[row]
                        name = f"idle_{direction}.png" if column == 0 else f"walk_{direction}_{column - 1}.png"
                    if target_width and target_height and (target_width != w or target_height != h):
                        with Image.open(io.BytesIO(png)) as frame_img:
                            resized = resize_sprite(frame_img, width=target_width, height=target_height)
                            try:
                                archive.writestr(name, cls.encode_png(resized))
                            finally:
                                resized.close()
                    else:
                        archive.writestr(name, png)
            return buffer.getvalue()
    @staticmethod
    def analyze_colors(image: Image.Image) -> dict:
        """Trả báo cáo đo màu cục bộ và đặc tả bảng màu dùng trong Studio tích hợp thuật toán LibreSprite."""
        analyzer = HeuristicPaletteAnalyzer()
        report = analyze_sprite(image)
        if "error" in report:
            libresprite_res = analyzer.create_libresprite_palette(image, max_colors=256)
            fallback_metrics = analyzer.analyze_palette(image).model_dump()
            fallback_metrics["raw_colors_count"] = libresprite_res["raw_colors_count"]
            fallback_metrics["libresprite_palette"] = libresprite_res["palette"]
            return {"palette_metrics": fallback_metrics, "pixel_art_report": None}

        libresprite_res = analyzer.create_libresprite_palette(image, max_colors=256)
        metrics = analyzer.from_pixel_art_report(report)
        metrics_dict = metrics.model_dump()

        raw_count = libresprite_res["raw_colors_count"]
        clean_count = metrics.total_colors
        noise_stats = color_noise_statistics(raw_count, clean_count)
        ai_noise = noise_stats["ai_intermediate_colors"]
        has_warning = noise_stats["has_ai_noise_warning"]

        metrics_dict["raw_colors_count"] = raw_count
        metrics_dict["ai_intermediate_colors"] = ai_noise
        metrics_dict["has_ai_noise_warning"] = has_warning
        metrics_dict["libresprite_palette"] = libresprite_res["palette"]

        # Đồng bộ vào pixel_art_report để frontend hiển thị
        report["palette"]["raw_colors_count"] = raw_count
        report["palette"]["clean_colors_count"] = clean_count
        report["palette"]["ai_intermediate_colors"] = ai_noise
        report["palette"]["has_ai_noise_warning"] = has_warning
        report["palette"]["libresprite_palette"] = libresprite_res["palette"]

        return {
            "palette_metrics": metrics_dict,
            "pixel_art_report": report,
        }

    @staticmethod
    def normalize_image_bytes(
        image_bytes: bytes,
        target_width: int = 64,
        target_height: int = 64,
        anchor: str = "bottom_center",
        ground_y: Optional[int] = None
    ) -> bytes:
        """
        Chuẩn hóa khung hình sprite từ mảng byte và trả về mảng byte PNG đã xử lý.

        @param {bytes} image_bytes Dữ liệu nhị phân ảnh tải lên.
        @param {int} target_width Chiều rộng khung hình đích.
        @param {int} target_height Chiều cao khung hình đích.
        @param {str} anchor Điểm neo căn chỉnh ('bottom_center', 'center', 'top_left').
        @param {Optional[int]} ground_y Mốc chân tiếp đất sinh học để tránh lơ lửng do bóng.
        @returns {bytes} Mảng byte hình ảnh PNG đã căn chỉnh hoàn hảo.
        """
        with Image.open(io.BytesIO(image_bytes)) as image:
            normalizer = SpriteNormalizer(
                target_width=target_width,
                target_height=target_height,
                anchor=anchor
            )
            normalized_img = normalizer.normalize_frame(image, ground_y=ground_y)
            try:
                return SpriteService.encode_png(normalized_img)
            finally:
                normalized_img.close()

    @staticmethod
    def open_oriented_image(source_stream) -> Image.Image:
        """Mở ảnh từ luồng byte/file và áp dụng đúng hướng EXIF."""
        with Image.open(source_stream) as source:
            return ImageOps.exif_transpose(source)

    @classmethod
    def detect_resolution_from_stream(cls, source_stream) -> dict:
        """Nhận diện lưới pixel thật và trả PNG đã khôi phục nếu ảnh bị phóng to."""
        oriented = cls.open_oriented_image(source_stream)
        try:
            image, scale = recover_native_sprite(oriented)
            try:
                from base64 import b64encode
                return {
                    "width": image.width,
                    "height": image.height,
                    "scale": scale,
                    "png": b64encode(cls.encode_png(image)).decode("ascii") if scale > 1 else None,
                }
            finally:
                if image is not oriented:
                    image.close()
        finally:
            oriented.close()

    @classmethod
    def resize_image_stream(cls, source_stream, target_width: int, target_height: int) -> bytes:
        """Thu nhỏ hoặc thay đổi kích thước ảnh từ luồng file theo Nearest Neighbor."""
        oriented = cls.open_oriented_image(source_stream)
        try:
            resized = resize_sprite(oriented, target_width, target_height)
            try:
                return cls.encode_png(resized)
            finally:
                resized.close()
        finally:
            oriented.close()

    @classmethod
    def analyze_colors_from_stream(cls, source_stream) -> dict:
        """Mở ảnh theo hướng EXIF và phân tích màu sắc, bảng màu LibreSprite."""
        oriented = cls.open_oriented_image(source_stream)
        try:
            return cls.analyze_colors(oriented)
        finally:
            oriented.close()
