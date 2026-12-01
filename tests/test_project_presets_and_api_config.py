# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử đơn vị & JSON)
# ========================================================
# unittest: Framework kiểm thử chuẩn của Python
import unittest
from unittest.mock import patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# sqlalchemy: Tạo SQLite bộ nhớ tạm (in-memory) phục vụ kiểm thử cô lập không cần MySQL thật
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Repositories & Services)
# ========================================================
# ProjectRepository: Quản lý dự án và cấu hình API Key
from backend.repositories.project_repository import ProjectRepository
# ProjectService: Tầng nghiệp vụ điều phối
from backend.services.project_service import ProjectService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file test backend)


class TestProjectApiConfig(unittest.TestCase):
    """
    Bộ kiểm thử đơn vị cho tính năng Cấu hình API Key theo Dự án
    trong CSDL:
    - Kiểm tra lưu và đọc trạng thái API Key riêng của từng dự án.
    - Kiểm tra che giấu key an toàn (Masked Key).
    - Xác nhận tính cô lập dữ liệu 100% giữa các dự án khác nhau.
    """

    def setUp(self):
        """Khởi tạo CSDL SQLite in-memory giả lập cấu trúc MySQL để kiểm thử nhanh chóng."""
        self.engine = create_engine("sqlite:///:memory:")
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        # Tạo bảng projects giả lập (Đầy đủ các cột user_id và ai_enabled đồng bộ với CSDL)
        self.db.execute(text("""
            CREATE TABLE projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(255) NOT NULL,
                user_id INTEGER NULL,
                ai_enabled BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                api_provider VARCHAR(50) DEFAULT 'gemini',
                gemini_api_key TEXT NULL,
                openai_api_key TEXT NULL
            )
        """))

        self.db.commit()

        # Khởi tạo repositories và service
        self.project_repo = ProjectRepository()
        self.service = ProjectService(repository=self.project_repo)

        # Tạo 2 dự án mẫu để kiểm tra tính cô lập dữ liệu
        p1 = self.project_repo.create(self.db, name="Dự án Game Hiệp Sĩ")
        p2 = self.project_repo.create(self.db, name="Dự án Game Ninja")
        self.project_1_id = p1["id"]
        self.project_2_id = p2["id"]

    def tearDown(self):
        """Dọn dẹp phiên làm việc CSDL sau mỗi bài test."""
        self.db.close()

    @patch("backend.providers.factory.AiProviderFactory.get_provider")
    def test_01_project_api_config_isolated(self, factory):
        """Kiểm tra cấu hình API Key độc lập theo từng dự án: Dự án 1 có key, Dự án 2 chưa có."""
        factory.return_value.test_connection.return_value = (True, "Hợp lệ")
        # Cập nhật key cho Dự án 1 (Google Gemini)
        self.service.update_api_config(
            db=self.db,
            project_id=self.project_1_id,
            image_gen_source="gemini",
            api_provider="gemini",
            gemini_api_key="AIzaSyTestGeminiKey1234567890"
        )

        # Đọc cấu hình Dự án 1
        cfg1 = self.service.get_api_config(self.db, self.project_1_id)
        self.assertTrue(cfg1["gemini_has_key"])
        self.assertFalse(cfg1["openai_has_key"])
        self.assertIn("...", cfg1["gemini_masked_key"])
        self.assertTrue(cfg1["gemini_masked_key"].startswith("AIzaSy"))

        # Đọc cấu hình Dự án 2 ➔ Khẳng định Dự án 2 hoàn toàn chưa có key
        cfg2 = self.service.get_api_config(self.db, self.project_2_id)
        self.assertFalse(cfg2["gemini_has_key"])
        self.assertEqual(cfg2["gemini_masked_key"], "")

    def test_03_self_healing_missing_columns(self):
        """
        Kiểm tra cơ chế Tự Phục Hồi (Self-Healing):
        Nếu bảng projects ban đầu chỉ có các cột cũ (chưa có api_provider),
        hệ thống phải tự động bổ sung cột vào bảng và cập nhật cấu hình API thành công.
        """
        # Tạo bảng projects cũ chỉ có id, name, created_at
        legacy_engine = create_engine("sqlite:///:memory:")
        LegacySession = sessionmaker(bind=legacy_engine)
        legacy_db = LegacySession()

        legacy_db.execute(text("""
            CREATE TABLE projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        legacy_db.commit()

        # Tạo dự án trên bảng cũ
        p = self.project_repo.create(legacy_db, name="Dự án Cũ Chưa Có Cột API")
        old_proj_id = p["id"]

        # Gọi update_api_config: hệ thống phải tự phục hồi thêm cột và lưu thành công
        update_result = self.project_repo.update_api_config(
            db=legacy_db,
            project_id=old_proj_id,
            api_provider="openai",
            openai_api_key="sk-proj-testkey12345678",
        )
        self.assertTrue(update_result)

        # Đọc lại kiểm tra xem key đã được lưu chính xác chưa
        cfg = self.project_repo.get_api_config(legacy_db, old_proj_id)
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg["api_provider"], "openai")
        self.assertTrue(cfg["openai_has_key"])
        self.assertEqual(cfg["_openai_raw_key"], "sk-proj-testkey12345678")

        legacy_db.close()


if __name__ == "__main__":
    unittest.main()
