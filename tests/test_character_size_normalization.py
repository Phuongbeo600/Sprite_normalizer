"""
Kiểm thử tự động cho tính năng tự động chuẩn hóa kích thước nhân vật sau khi tạo ảnh:
- Độ chính xác co giãn độc lập trục Y (chiều cao toàn thân) và trục X (chiều rộng đầu).
- Ưu tiên các frame chính diện để xác định chiều rộng đầu đại diện trên sheet 3x5.
- Tính nhất quán chuyển động animation (cùng một cặp hệ số, đồng nhất đường chân).
- Bảo toàn đặc trưng Pixel Art (Nearest Neighbor, không sinh màu trung gian, giữ nền trong suốt).
- Các trường hợp biên: thiếu số đo, frame rỗng, tràn canvas và tích hợp pipeline hậu xử lý.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử, Bộ đệm & Base64)
# ========================================================
# base64: Đóng gói và giải mã ảnh PNG kiểm thử
from base64 import b64decode, b64encode
# io: Tạo luồng PNG trong bộ nhớ RAM không ghi đĩa
import io
# unittest & mock: Khung kiểm thử chuẩn và giả lập AI Provider (0 token)
import unittest
from unittest.mock import patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# numpy: Kiểm tra kênh alpha và bảng màu pixel đầu ra
import numpy as np
# PIL (Pillow): Khởi tạo ảnh nhân vật Pixel Art tổng hợp cho các ca kiểm thử
from PIL import Image

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Core & Services cần kiểm thử)
# ========================================================
# HeuristicAnalyzer: Đo lại kết quả sau chuẩn hóa để đối chiếu độ chính xác
from backend.core.metrics.heuristic_analyzer import HeuristicAnalyzer
# Các hàm cốt lõi chuẩn hóa kích thước nhân vật cho bộ animation
from backend.core.processing.character_size_normalizer import (
    CharacterSizeTarget,
    extract_reference_size_target,
    normalize_animation_frames_to_reference,
)
# Schemas yêu cầu và phản hồi tạo ảnh AI
from backend.schemas.image_gen import GeneratedImageItem, ImageGenRequest, ImageGenResponse
# Dịch vụ tạo ảnh và dịch vụ hậu xử lý ảnh
from backend.services.image_gen_service import ImageGenService
from backend.services.image_post_processing_service import ImagePostProcessingService

# ========================================================
# 4. CẤU HÌNH & BẢNG MÀU KIỂM THỬ (Test Constants)
# ========================================================
# Bảng màu rời rạc 4 màu dùng để kiểm chứng tuyệt đối không phát sinh màu trung gian
COLOR_HEAD = (240, 200, 120, 255)
COLOR_NECK = (180, 130, 90, 255)
COLOR_BODY = (190, 50, 70, 255)
COLOR_LEGS = (60, 80, 150, 255)
ALLOWED_PALETTE = {COLOR_HEAD, COLOR_NECK, COLOR_BODY, COLOR_LEGS}


def _draw_pixel_character(
    canvas_w: int,
    canvas_h: int,
    head_w: int,
    head_h: int,
    neck_w: int,
    neck_h: int,
    body_w: int,
    body_h: int,
    bottom_margin: int = 2,
    bg_color: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> Image.Image:
    """
    Vẽ một nhân vật Pixel Art có cấu trúc Đầu -> Hõm cổ -> Thân/Chân rõ ràng trên canvas.
    Cho phép kiểm soát chính xác chiều cao tổng (`head_h + neck_h + body_h`) và chiều rộng đầu (`head_w`).
    """
    img = Image.new("RGBA", (canvas_w, canvas_h), bg_color)
    total_h = head_h + neck_h + body_h
    y_bottom = canvas_h - bottom_margin
    y_top = max(0, y_bottom - total_h)
    cx = canvas_w // 2

    def _fill(x_center: int, width: int, y0: int, y1: int, color: tuple[int, int, int, int]) -> None:
        left = max(0, x_center - width // 2)
        right = min(canvas_w, left + width)
        top = max(0, y0)
        bottom = min(canvas_h, y1)
        if left < right and top < bottom:
            img.paste(color, (left, top, right, bottom))

    # Vẽ phần đầu (bao gồm cả phần tóc/mũ có bề rộng head_w)
    _fill(cx, head_w, y_top, y_top + head_h, COLOR_HEAD)
    # Vẽ phần hõm cổ hẹp hơn đầu và thân để HeuristicAnalyzer xác định đúng neck_y
    _fill(cx, neck_w, y_top + head_h, y_top + head_h + neck_h, COLOR_NECK)
    # Vẽ phần thân trên và chân
    leg_split = y_top + head_h + neck_h + max(1, body_h // 2)
    _fill(cx, body_w, y_top + head_h + neck_h, leg_split, COLOR_BODY)
    _fill(cx, max(neck_w, body_w - 2), leg_split, y_top + total_h, COLOR_LEGS)
    return img


def _encode_png_b64(image: Image.Image) -> str:
    """Mã hóa ảnh PIL sang chuỗi Base64 PNG phục vụ giả lập phản hồi API."""
    with io.BytesIO() as buf:
        image.save(buf, format="PNG")
        return b64encode(buf.getvalue()).decode("ascii")


def _build_sheet_from_frames(frames: list[Image.Image], rows: int = 3, cols: int = 5) -> Image.Image:
    """Ghép danh sách frame kích thước bằng nhau thành tấm Sprite Sheet 3x5."""
    cell_w, cell_h = frames[0].size
    sheet = Image.new("RGBA", (cell_w * cols, cell_h * rows), (0, 0, 0, 0))
    for idx, frame in enumerate(frames):
        sheet.paste(frame, ((idx % cols) * cell_w, (idx // cols) * cell_h))
    return sheet


class TestCharacterSizeNormalization(unittest.TestCase):
    """Kiểm thử toàn diện thuật toán chuẩn hóa kích thước nhân vật và tích hợp hậu xử lý."""

    def setUp(self):
        # Ẩn log nhiễu khi chạy bộ test tự động
        logger_patch = patch("backend.services.image_post_processing_service.logger")
        logger_patch.start()
        self.addCleanup(logger_patch.stop)

    def test_independent_xy_scaling_matches_height_and_head_width_and_pixel_quality(self):
        """Trục Y khớp chiều cao toàn thân, trục X khớp chiều rộng đầu, không sinh màu trung gian."""
        # Arrange: Nhân vật gốc (cao 36px, đầu rộng 16px, lề đáy 4px trên canvas 64x64)
        ref_img = _draw_pixel_character(
            64, 64, head_w=16, head_h=12, neck_w=6, neck_h=3, body_w=24, body_h=21, bottom_margin=4
        )
        ref_metrics = HeuristicAnalyzer.analyze(ref_img, auto_remove_solid_bg=False)
        self.assertIsNotNone(ref_metrics)
        self.assertEqual(ref_metrics.visible_height, 36)
        self.assertEqual(ref_metrics.head_width, 16)

        target = extract_reference_size_target((64, 64), reference_metrics=ref_metrics.to_dict())
        self.assertIsNotNone(target)
        self.assertAlmostEqual(target.height_px, 36.0)
        self.assertAlmostEqual(target.head_width_px, 16.0)
        self.assertEqual(target.bottom_margin_px, 4)

        # Nhân vật mới nhỏ hơn và mảnh hơn (cao 24px, đầu rộng 10px, thân rộng 14px)
        new_frames = [
            _draw_pixel_character(
                64, 64, head_w=10, head_h=8, neck_w=4, neck_h=2, body_w=14, body_h=14, bottom_margin=10
            )
            for _ in range(5)
        ]

        # Act
        normalized, plan = normalize_animation_frames_to_reference(
            new_frames, (64, 64), target, front_indices=range(5)
        )

        # Assert: Kiểm tra hệ số co giãn độc lập (scale_y = 36/24 = 1.5, scale_x = 16/10 = 1.6)
        self.assertIsNotNone(plan)
        self.assertAlmostEqual(plan.scale_y, 1.5, places=3)
        self.assertAlmostEqual(plan.scale_x, 1.6, places=3)
        self.assertEqual(plan.overflow_factor, 1.0)

        for img in normalized:
            self.assertEqual(img.size, (64, 64))
            measured = HeuristicAnalyzer.analyze(img, auto_remove_solid_bg=False)
            self.assertIsNotNone(measured)
            # Chiều cao toàn thân và chiều rộng đầu phải khớp kích thước gốc (sai số tối đa 1px do làm tròn)
            self.assertLessEqual(abs(measured.visible_height - 36), 1)
            self.assertLessEqual(abs(measured.head_width - 16), 1)
            # Đường chân cố định đúng lề đáy 4px (y_max = 64 - 4 - 1 = 59)
            self.assertEqual(measured.visible_y_max, 59)

            # Kiểm chứng chất lượng Pixel Art: không sinh màu trung gian và bảo toàn nền trong suốt
            arr = np.array(img)
            opaque_pixels = arr[arr[:, :, 3] > 0]
            unique_colors = {tuple(int(v) for v in px) for px in np.unique(opaque_pixels, axis=0)}
            self.assertTrue(unique_colors.issubset(ALLOWED_PALETTE))
            transparent_pixels = arr[arr[:, :, 3] == 0]
            self.assertGreater(len(transparent_pixels), 0)
            self.assertTrue(np.all(transparent_pixels[:, :3] == 0))

    def test_front_frames_prioritized_for_representative_head_width(self):
        """Ưu tiên hàng frame chính diện (chỉ số 0..4) để đo chiều rộng đầu, không bị góc nghiêng làm lệch."""
        # Arrange: Hàng 0 (chính diện) đầu rộng 12px; Hàng 1 & 2 (nghiêng/lưng) đầu hẹp 8px
        frames = []
        for row in range(3):
            head_w = 12 if row == 0 else 8
            for _col in range(5):
                frames.append(
                    _draw_pixel_character(
                        64, 64, head_w=head_w, head_h=8, neck_w=4, neck_h=2, body_w=14, body_h=14, bottom_margin=5
                    )
                )

        target = CharacterSizeTarget(height_px=36.0, head_width_px=18.0, bottom_margin_px=2)

        # Act
        normalized, plan = normalize_animation_frames_to_reference(
            frames, (64, 64), target, front_indices=range(0, 5)
        )

        # Assert: Dùng trung vị đầu hàng chính diện (12px) thay vì toàn bộ 15 frame (8px)
        self.assertIsNotNone(plan)
        self.assertTrue(plan.used_front_frames)
        self.assertAlmostEqual(plan.measured_head_width_px, 12.0)
        self.assertAlmostEqual(plan.scale_x, 18.0 / 12.0, places=3)
        self.assertAlmostEqual(plan.scale_y, 36.0 / 24.0, places=3)

        # Các frame chính diện đạt chiều rộng đầu ~18px, còn frame góc nghiêng vẫn hẹp hơn tự nhiên (~12px)
        front_measured = HeuristicAnalyzer.analyze(normalized[0], auto_remove_solid_bg=False)
        side_measured = HeuristicAnalyzer.analyze(normalized[5], auto_remove_solid_bg=False)
        self.assertLessEqual(abs(front_measured.head_width - 18), 1)
        self.assertLess(side_measured.head_width, front_measured.head_width)

    def test_animation_consistency_preserves_motion_and_aligns_feet(self):
        """Cùng một cặp hệ số cho cả bộ animation: giữ nhịp nhún/vung tay và khóa chung đường chân."""
        # Arrange: Tạo chuỗi 5 frame gồm frame đứng thẳng (cao 24, rộng 14) và frame nhún/sải (cao 20, rộng 18)
        standing = lambda: _draw_pixel_character(
            64, 64, head_w=10, head_h=8, neck_w=4, neck_h=2, body_w=14, body_h=14, bottom_margin=8
        )
        crouched_stride = lambda: _draw_pixel_character(
            64, 64, head_w=10, head_h=8, neck_w=4, neck_h=2, body_w=18, body_h=10, bottom_margin=3
        )
        frames = [standing(), crouched_stride(), standing(), crouched_stride(), standing()]
        target = CharacterSizeTarget(height_px=36.0, head_width_px=15.0, bottom_margin_px=4)

        # Act
        normalized, plan = normalize_animation_frames_to_reference(
            frames, (64, 64), target, front_indices=range(5)
        )

        # Assert: Frame nhún vẫn thấp hơn frame đứng và sải tay vẫn rộng hơn frame đứng
        self.assertIsNotNone(plan)
        m_stand = HeuristicAnalyzer.analyze(normalized[0], auto_remove_solid_bg=False)
        m_crouch = HeuristicAnalyzer.analyze(normalized[1], auto_remove_solid_bg=False)
        self.assertGreater(m_stand.visible_height, m_crouch.visible_height)
        self.assertGreater(m_crouch.visible_width, m_stand.visible_width)
        # Toàn bộ frame phải khóa trên cùng một đường chân cố định
        foot_ys = [HeuristicAnalyzer.analyze(img, auto_remove_solid_bg=False).visible_y_max for img in normalized]
        self.assertEqual(len(set(foot_ys)), 1)

    def test_overflow_guard_prevents_clipping_wide_frames(self):
        """Khi một frame động quá rộng vượt canvas đích, giảm đều toàn bộ chuỗi để không cắt mất chi tiết."""
        # Arrange: Canvas đích hẹp 32x48; frame bình thường rộng 16, frame vung vũ khí rộng 28
        normal_frame = _draw_pixel_character(
            48, 48, head_w=10, head_h=8, neck_w=4, neck_h=2, body_w=16, body_h=14, bottom_margin=2
        )
        wide_frame = _draw_pixel_character(
            48, 48, head_w=10, head_h=8, neck_w=4, neck_h=2, body_w=28, body_h=14, bottom_margin=2
        )
        frames = [normal_frame, wide_frame, normal_frame, normal_frame, normal_frame]
        target = CharacterSizeTarget(height_px=36.0, head_width_px=16.0, bottom_margin_px=2)

        # Act: Nếu không có Overflow Guard, frame rộng 28 * 1.6 = 45 > 32px sẽ bị tràn
        normalized, plan = normalize_animation_frames_to_reference(
            frames, (32, 48), target, front_indices=range(5)
        )

        # Assert: Overflow Guard kích hoạt (k < 1.0), frame rộng nhất vừa khít <= 32px không bị cắt
        self.assertIsNotNone(plan)
        self.assertLess(plan.overflow_factor, 1.0)
        for img in normalized:
            self.assertEqual(img.size, (32, 48))
            measured = HeuristicAnalyzer.analyze(img, auto_remove_solid_bg=False)
            self.assertLessEqual(measured.visible_width, 32)
            self.assertLessEqual(measured.visible_height, 48)
        m_norm = HeuristicAnalyzer.analyze(normalized[0], auto_remove_solid_bg=False)
        m_wide = HeuristicAnalyzer.analyze(normalized[1], auto_remove_solid_bg=False)
        self.assertGreater(m_wide.visible_width, m_norm.visible_width)

    def test_handles_empty_frames_and_partial_reference_metrics_safely(self):
        """An toàn khi có frame rỗng, toàn bộ frame rỗng, thiếu head_width hoặc chỉ có báo cáo đo thủ công."""
        # 1. Một vài frame rỗng xen kẽ vẫn không ảnh hưởng đến frame có nội dung
        valid_frame = _draw_pixel_character(
            48, 48, head_w=10, head_h=8, neck_w=4, neck_h=2, body_w=14, body_h=14, bottom_margin=4
        )
        empty_frame = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
        target_height_only = CharacterSizeTarget(height_px=36.0, head_width_px=None, bottom_margin_px=2)

        normalized, plan = normalize_animation_frames_to_reference(
            [empty_frame, valid_frame, empty_frame], (48, 48), target_height_only
        )
        self.assertIsNotNone(plan)
        # Khi thiếu head_width, trục X tự dự phòng bằng scale_y
        self.assertAlmostEqual(plan.scale_x, plan.scale_y, places=4)
        self.assertIsNone(normalized[0].getbbox())
        self.assertIsNotNone(normalized[1].getbbox())
        self.assertIsNone(normalized[2].getbbox())

        # 2. Toàn bộ frame rỗng trả về canvas trong suốt không crash
        all_empty, empty_plan = normalize_animation_frames_to_reference(
            [empty_frame, empty_frame], (32, 32), target_height_only
        )
        self.assertIsNone(empty_plan)
        self.assertEqual([img.size for img in all_empty], [(32, 32), (32, 32)])
        self.assertTrue(all(img.getbbox() is None for img in all_empty))

        # 3. Ưu tiên số đo người dùng tự đo thủ công ghi đè lên số đo tự động `metrics`
        auto_metrics = {
            "canvas_width": 64,
            "canvas_height": 64,
            "visible_height": 30,
            "head_width": 12,
            "visible_y_max": 59,
        }
        manual_report = {
            "image_size_px": [128, 128],
            "measurements": {
                "body_height": {"value_px": 76.0, "status": "measured", "occluded": False},
                "head_width": {"value_px": 36.0, "status": "measured", "occluded": False},
            },
            "raw_anatomy_metrics": {"body_height": 76.0, "head_width": 36.0},
        }
        manual_target = extract_reference_size_target(
            (64, 64), reference_metrics=auto_metrics, manual_region_measurements=manual_report
        )
        self.assertIsNotNone(manual_target)
        # Quy đổi từ 128x128 sang 64x64: 76/2 = 38px và 36/2 = 18px (thắng auto 30px / 12px)
        self.assertAlmostEqual(manual_target.height_px, 38.0)
        self.assertAlmostEqual(manual_target.head_width_px, 18.0)
        # Lề chân vẫn được kế thừa từ metrics tự động (64 - 60 = 4px)
        self.assertEqual(manual_target.bottom_margin_px, 4)

    def test_pipeline_integration_with_post_processing_and_image_gen_service(self):
        """Tích hợp hoàn chỉnh vào ImageGenService -> ImagePostProcessingService với Provider giả lập."""
        # Arrange: Tạo ảnh gốc (64x64) và sheet 3x5 có nền trắng giả cần tách
        ref_img = _draw_pixel_character(
            64, 64, head_w=16, head_h=12, neck_w=6, neck_h=3, body_w=22, body_h=21, bottom_margin=4
        )
        ref_metrics = HeuristicAnalyzer.analyze(ref_img, auto_remove_solid_bg=False).to_dict()
        ref_b64 = _encode_png_b64(ref_img)

        sheet_frames = []
        for row in range(3):
            head_w = 10 if row == 0 else 8
            for col in range(5):
                # Tạo biến thiên bước đi nhẹ ở cột 1 và 3
                body_h = 12 if col in (1, 3) else 14
                sheet_frames.append(
                    _draw_pixel_character(
                        48,
                        48,
                        head_w=head_w,
                        head_h=8,
                        neck_w=4,
                        neck_h=2,
                        body_w=14,
                        body_h=body_h,
                        bottom_margin=6,
                        bg_color=(255, 255, 255, 255),
                    )
                )
        sheet_img = _build_sheet_from_frames(sheet_frames, rows=3, cols=5)
        sheet_b64 = _encode_png_b64(sheet_img)
        generated_item = GeneratedImageItem(
            id="gen_norm_test",
            b64_data=sheet_b64,
            data_url=f"data:image/png;base64,{sheet_b64}",
        )
        mock_response = ImageGenResponse(
            provider_used="openai", model_used="mock-model", images=[generated_item]
        )

        # Act: Gọi qua ImageGenService (mock toàn bộ bước gọi API ngoài, chi phí 0 token)
        request = ImageGenRequest(
            prompt="pixel princess walk cycle",
            image=f"data:image/png;base64,{ref_b64}",
            native_size_wh=(64, 64),
            metrics=ref_metrics,
        )
        with patch(
            "backend.services.image_gen_service.AiCredentialsService.resolve_image_configuration",
            return_value={"api_key": "mock-key", "provider": "openai", "base_url": None, "model": "mock-model", "ready": True},
        ), patch(
            "backend.services.image_gen_service.load_fixed_reference_image_2_b64",
            return_value=None,
        ), patch(
            "backend.services.image_gen_service.build_prompt_from_request",
            return_value="mock prompt",
        ), patch(
            "backend.services.image_gen_service.ImageGenProviderFactory.get_provider",
        ) as factory:
            factory.return_value.generate_images.return_value = mock_response
            response = ImageGenService.generate_images(request)

        # Assert: Pipeline hậu xử lý thành công, đủ 15 frame, kích thước khớp nhân vật gốc và ghép sheet đúng
        post = response.images[0].post_processing
        self.assertIsNotNone(post)
        self.assertEqual(post.status, "success")
        self.assertEqual(len(post.frames), 15)
        self.assertIsNotNone(post.sheet_b64_data)

        with Image.open(io.BytesIO(b64decode(post.sheet_b64_data))) as composed_sheet:
            self.assertEqual(composed_sheet.size, (64 * 5, 64 * 3))

        # Kiểm tra frame đứng chính diện (index 0): chiều cao ~36px, đầu rộng ~16px, đường chân khớp lề đáy 4px
        with Image.open(io.BytesIO(b64decode(post.frames[0].b64_data))) as frame0:
            self.assertEqual(frame0.size, (64, 64))
            m0 = HeuristicAnalyzer.analyze(frame0, auto_remove_solid_bg=False)
            self.assertIsNotNone(m0)
            self.assertLessEqual(abs(m0.visible_height - 36), 1)
            self.assertLessEqual(abs(m0.head_width - 16), 1)
            self.assertEqual(m0.visible_y_max, 59)

        # Kiểm tra nhánh tự đo ảnh gốc khi người dùng không truyền reference_metrics từ Tab Phân tích
        direct_result = ImagePostProcessingService.process(
            generated_item, (64, 64), reference_image_b64=ref_b64
        )
        self.assertEqual(direct_result.status, "success")
        with Image.open(io.BytesIO(b64decode(direct_result.frames[0].b64_data))) as direct_f0:
            m_direct = HeuristicAnalyzer.analyze(direct_f0, auto_remove_solid_bg=False)
            self.assertLessEqual(abs(m_direct.visible_height - 36), 1)
            self.assertLessEqual(abs(m_direct.head_width - 16), 1)

    def test_reference_height_matches_each_idle_and_scales_walk_with_its_direction(self):
        """Chiều cao tham chiếu áp dụng cho từng hướng, ưu tiên số đo tay hơn số đo tự động."""
        frames = []
        for idle_height in (24, 30, 36):
            for offset in (0, -4, 2, -2, 0):
                frames.append(_draw_pixel_character(
                    64, 64, head_w=12, head_h=8, neck_w=5, neck_h=3,
                    body_w=19, body_h=idle_height + offset - 11, bottom_margin=4,
                ))
        sheet = _build_sheet_from_frames(frames)
        sheet_b64 = _encode_png_b64(sheet)
        item = GeneratedImageItem(id="manual_height", b64_data=sheet_b64, data_url=f"data:image/png;base64,{sheet_b64}")
        reference = {"canvas_width": 64, "canvas_height": 64, "visible_height": 32,
                     "visible_y_max": 59, "head_width": 28}
        reference_image = _draw_pixel_character(64, 64, 12, 8, 5, 3, 19, 21, bottom_margin=4)
        reference_b64 = _encode_png_b64(reference_image)

        for manual_height in (None, 28, 42):
            with self.subTest(manual_height=manual_height):
                height = manual_height if manual_height is not None else 32
                report = None if manual_height is None else {
                    "image_size_px": [64, 64],
                    "measurements": {"body_height": {"value_px": manual_height, "status": "measured"}},
                }
                result = ImagePostProcessingService.process(
                    item, (64, 64), reference_metrics=reference if report else None,
                    manual_region_measurements=report, reference_image_b64=reference_b64,
                )

                self.assertEqual(result.status, "success")
                self.assertEqual(len(result.frames), 15)
                for row, idle_height in enumerate((24, 30, 36)):
                    for col, offset in enumerate((0, -4, 2, -2, 0)):
                        with Image.open(io.BytesIO(b64decode(result.frames[row * 5 + col].b64_data))) as img:
                            left, top, right, bottom = img.getchannel("A").getbbox()
                        self.assertEqual(bottom - top, round((idle_height + offset) * height / idle_height))
                        if report is not None:
                            self.assertEqual(right - left, 19)
                        self.assertEqual(bottom, 60)

    def test_manual_height_keeps_thin_head_and_foot_rows_when_shrinking(self):
        """Thu chiều cao giữ cả hàng pixel ở đỉnh đầu và dưới gót làm mốc đo."""
        frame = _draw_pixel_character(48, 48, 12, 8, 5, 3, 19, 17, bottom_margin=10)
        frame.putpixel((24, 8), COLOR_HEAD)
        frame.putpixel((24, 39), COLOR_LEGS)
        target = CharacterSizeTarget(height_px=10, height_is_manual=True)

        normalized, _ = normalize_animation_frames_to_reference(
            [frame], (48, 48), target, direction_columns=5,
        )

        self.assertEqual(normalized[0].getchannel("A").getbbox()[1::2], (38, 48))

    def test_side_row_frames_are_mirrored_right_while_front_and_back_preserved(self):
        """Hàng 2 (Side View, index 5..9) phải được lật ngang sang phải; Hàng 1 và Hàng 3 giữ nguyên."""
        # Arrange: Tạo 15 frame đặt dấu mốc màu xanh lá lệch sang TRÁI trên đầu nhân vật
        marker_color = (20, 220, 40, 255)
        frames = []
        for _ in range(15):
            tile = _draw_pixel_character(
                32, 32, head_w=12, head_h=8, neck_w=4, neck_h=2, body_w=20, body_h=12, bottom_margin=2
            )
            # Đặt điểm đánh dấu hướng mặt ở mép trái vùng đầu (x = 10..12, nằm bên trái tâm nhân vật x = 16)
            tile.paste(marker_color, (10, 10, 13, 14))
            frames.append(tile)

        sheet = _build_sheet_from_frames(frames, rows=3, cols=5)
        sheet_b64 = _encode_png_b64(sheet)
        item = GeneratedImageItem(id="mirror_side", b64_data=sheet_b64, data_url=f"data:image/png;base64,{sheet_b64}")

        # Act
        result = ImagePostProcessingService.process(item, (32, 32))

        # Assert: So vị trí điểm đánh dấu so với tâm ngang của chính nhân vật trên cả 15 frame
        self.assertEqual(result.status, "success")
        self.assertEqual(len(result.frames), 15)
        for idx, frame_item in enumerate(result.frames):
            with Image.open(io.BytesIO(b64decode(frame_item.b64_data))) as img:
                arr = np.asarray(img)
                _char_ys, char_xs = np.where(arr[:, :, 3] > 0)
                char_center_x = (float(char_xs.min()) + float(char_xs.max())) / 2.0
                _ys, xs = np.where(
                    (arr[:, :, 0] == marker_color[0])
                    & (arr[:, :, 1] == marker_color[1])
                    & (arr[:, :, 2] == marker_color[2])
                    & (arr[:, :, 3] == 255)
                )
                self.assertGreater(len(xs), 0)
                mean_x = float(np.mean(xs))
                if 5 <= idx <= 9:
                    # Hàng 2 (Side): điểm đánh dấu đã lật sang nửa PHẢI của nhân vật
                    self.assertGreater(mean_x, char_center_x)
                else:
                    # Hàng 1 (Front) và Hàng 3 (Back): giữ nguyên ở nửa TRÁI của nhân vật
                    self.assertLess(mean_x, char_center_x)


if __name__ == "__main__":
    unittest.main()
