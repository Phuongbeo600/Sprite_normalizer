"""
Kiểm thử tự động cho Giai đoạn 1 — Nền tảng đóng gói và phát hành Desktop:
- Quản lý đường dẫn tập trung (tách thư mục chương trình vs dữ liệu người dùng, tương thích PyInstaller).
- Tích hợp SQLite nhúng song song MySQL (đầy đủ 10 bảng, WAL, Foreign Keys, upsert Testbed, nâng cấp không mất dữ liệu).
- Bảo mật phát hành: tự sinh JWT Secret bền vững, tắt tài khoản demo ở chế độ Desktop/Prod,
  mã hóa API Key bằng Windows DPAPI và giới hạn mạng/CORS cục bộ.
- Kiểm tra phụ thuộc `psutil` trong `backend/requirements.txt`.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử, Hệ thống & Tệp tạm)
# ========================================================
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Paths, DB, Security & Repositories)
# ========================================================
from backend import app_paths
from backend.secret_storage import (
    DPAPI_PREFIX,
    is_dpapi_available,
    protect_secret,
    resolve_jwt_secret,
    unprotect_secret,
)
from backend.db import create_db_engine, resolve_database_url
from backend.db_schema import bootstrap_schema
from backend.development_seed import is_demo_accounts_enabled
from backend.main import get_cors_config, get_uvicorn_config
from backend.repositories.offline_chat_repository import OfflineChatRepository
from backend.repositories.project_repository import ProjectRepository
from backend.repositories.sprite_repository import SpriteRepository
from backend.repositories.testbed_character_repository import TestbedCharacterRepository
from backend.repositories.testbed_frame_repository import TestbedFrameRepository
from backend.repositories.testbed_map_repository import TestbedMapRepository
from backend.repositories.user_repository import UserRepository

# ========================================================
# 4. CẤU HÌNH KIỂM THỬ (Test Constants)
# ========================================================
_CLEAN_DB_ENV = {
    "MYSQL_URL": "",
    "DATABASE_URL": "",
    "SPRITE_DB_BACKEND": "",
    "SPRITE_DB_HOST": "",
    "SPRITE_DB_USER": "",
    "SPRITE_DB_PASSWORD": "",
    "SPRITE_DB_NAME": "",
    "MYSQLHOST": "",
    "MYSQLUSER": "",
    "MYSQLDATABASE": "",
}


class TestDesktopFoundation(unittest.TestCase):
    """Kiểm thử toàn diện 4 trụ cột Giai đoạn 1: Đường dẫn, SQLite, Dependencies và Bảo mật."""

    def test_app_paths_separates_bundle_and_user_data_and_supports_pyinstaller(self):
        """Chế độ Desktop và PyInstaller tách bạch thư mục chương trình với dữ liệu người dùng và đọc config.json."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            user_dir = tmp_root / "user_data"
            custom_models = tmp_root / "D_drive_models"
            user_dir.mkdir(parents=True, exist_ok=True)
            (user_dir / "config.json").write_text(
                json.dumps({"models_dir": str(custom_models)}), encoding="utf-8"
            )

            with patch.dict(
                os.environ,
                {"APP_MODE": "desktop", "SPRITE_DATA_DIR": str(user_dir), "SPRITE_MODELS_DIR": ""},
                clear=False,
            ):
                self.assertTrue(app_paths.is_desktop_mode())
                self.assertEqual(app_paths.get_user_data_dir(), user_dir.resolve())
                self.assertEqual(app_paths.get_sqlite_db_path(), user_dir.resolve() / "sprite_normalizer.db")
                self.assertEqual(app_paths.get_models_dir(), custom_models.resolve())
                self.assertEqual(app_paths.get_rag_index_dir(), user_dir.resolve() / "data" / "offline_rag_index")
                self.assertEqual(app_paths.get_logs_dir(), user_dir.resolve() / "logs")

            # Giả lập chạy trong bản đóng gói PyInstaller (`sys.frozen = True`, `sys._MEIPASS`)
            fake_meipass = tmp_root / "bundle_internal"
            fake_exe = tmp_root / "install_dir" / "SpriteNormalizer.exe"
            with patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "_MEIPASS", str(fake_meipass), create=True), \
                 patch.object(sys, "executable", str(fake_exe)), \
                 patch.dict(os.environ, {"APP_MODE": "", "SPRITE_DESKTOP_MODE": ""}, clear=False):
                self.assertTrue(app_paths.is_frozen_app())
                self.assertTrue(app_paths.is_desktop_mode())
                self.assertEqual(app_paths.get_bundle_root(), fake_meipass.resolve())
                self.assertEqual(app_paths.get_app_install_dir(), fake_exe.parent.resolve())

    def test_database_url_resolution_selects_sqlite_in_desktop_and_keeps_mysql_in_dev(self):
        """Desktop không có MySQL dùng SQLite; Dev/Server hoặc khi có biến MySQL vẫn giữ nguyên MySQL."""
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "desktop_data"
            desktop_env = {**_CLEAN_DB_ENV, "APP_MODE": "desktop", "SPRITE_DATA_DIR": str(data_dir)}
            with patch.dict(os.environ, desktop_env, clear=False):
                url = str(resolve_database_url())
                self.assertTrue(url.startswith("sqlite:///"))
                self.assertIn("sprite_normalizer.db", url)

            # Nếu vẫn ở Desktop nhưng người dùng khai báo MySQL tường minh -> ưu tiên MySQL
            mysql_env = {**desktop_env, "SPRITE_DB_HOST": "127.0.0.1"}
            with patch.dict(os.environ, mysql_env, clear=False):
                url = str(resolve_database_url())
                self.assertTrue(url.startswith("mysql+pymysql://"))

            # Ở chế độ Dev mặc định (không đặt APP_MODE=desktop) -> giữ nguyên MySQL
            dev_env = {**_CLEAN_DB_ENV, "APP_MODE": "development", "SPRITE_DESKTOP_MODE": "false"}
            with patch.dict(os.environ, dev_env, clear=False):
                url = str(resolve_database_url())
                self.assertTrue(url.startswith("mysql+pymysql://"))

    def test_sqlite_file_full_schema_repositories_upgrade_safety_and_dpapi_keys(self):
        """Khởi tạo đủ 10 bảng trên tệp SQLite thật, CRUD xuyên suốt repo, bảo toàn dữ liệu khi bootstrap lại."""
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "sprite_normalizer.db"
            engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
            SessionTest = sessionmaker(bind=engine)
            try:
                # 1. Bootstrap chế độ Desktop (tắt demo accounts -> không tạo admin/1)
                with patch.dict(os.environ, {"APP_MODE": "desktop", "SPRITE_ENABLE_DEMO_ACCOUNTS": ""}, clear=False):
                    with engine.begin() as conn:
                        bootstrap_schema(conn)
                        fk_on = conn.execute(text("PRAGMA foreign_keys;")).scalar()
                        journal = conn.execute(text("PRAGMA journal_mode;")).scalar()
                        self.assertEqual(fk_on, 1)
                        self.assertEqual(str(journal).lower(), "wal")

                        tables = {
                            row[0]
                            for row in conn.execute(
                                text("SELECT name FROM sqlite_master WHERE type='table';")
                            ).fetchall()
                        }
                        expected_tables = {
                            "users", "projects", "project_character_presets",
                            "project_sprites", "sprite_frames",
                            "testbed_maps", "testbed_characters", "testbed_character_frames",
                            "offline_chat_sessions", "offline_chat_messages",
                        }
                        self.assertTrue(expected_tables.issubset(tables))
                        user_count = conn.execute(text("SELECT COUNT(*) FROM users;")).scalar()
                        self.assertEqual(user_count, 0)

                # 2. Thực thi CRUD đầy đủ qua các Repository trên tệp SQLite thật
                with SessionTest() as db:
                    user_repo = UserRepository()
                    project_repo = ProjectRepository()
                    sprite_repo = SpriteRepository()
                    map_repo = TestbedMapRepository()
                    char_repo = TestbedCharacterRepository()
                    frame_repo = TestbedFrameRepository()
                    chat_repo = OfflineChatRepository()

                    created_user = user_repo.create(db, username="artist_local", password="hashed_pwd", role="user")
                    proj = project_repo.create(db, name="Game RPG 2D", user_id=created_user["id"])

                    # Lưu API Key trong chế độ Desktop -> được bảo vệ DPAPI trên Windows và giải mã trong suốt khi đọc
                    raw_key = "AIzaSyDesktopSecretKey987654321"
                    with patch.dict(os.environ, {"APP_MODE": "desktop", "SPRITE_ENCRYPT_SECRETS": ""}, clear=False):
                        updated = project_repo.update_api_config(
                            db, project_id=proj["id"], api_provider="gemini", gemini_api_key=raw_key
                        )
                        self.assertTrue(updated)
                        stored_in_db = db.execute(
                            text("SELECT gemini_api_key FROM projects WHERE id = :id"), {"id": proj["id"]}
                        ).scalar()
                        if is_dpapi_available():
                            self.assertTrue(stored_in_db.startswith(DPAPI_PREFIX))
                            self.assertNotIn(raw_key, stored_in_db)

                        cfg = project_repo.get_api_config(db, proj["id"])
                        self.assertEqual(cfg["_gemini_raw_key"], raw_key)
                        self.assertTrue(cfg["gemini_has_key"])

                    # Lưu Sprite, Testbed Map, Character, Upsert Frame (insert + update) và Offline Chat
                    sprite_id = sprite_repo.save_raw_sprite(
                        db, proj["id"], "hero.png", b"png_bytes", metadata={}
                    )
                    self.assertGreater(sprite_id, 0)
                    map_id = map_repo.save_map(db, proj["id"], "forest.png", b"map_bytes", ground_y=480)
                    self.assertGreater(map_id, 0)
                    self.assertEqual(map_repo.get_active_map(db, proj["id"])["ground_y"], 480)

                    char_id = char_repo.create_character(db, proj["id"], "Knight")
                    self.assertTrue(frame_repo.save_or_update_slot(db, char_id, proj["id"], "down_0", b"frame_v1"))
                    self.assertTrue(frame_repo.save_or_update_slot(db, char_id, proj["id"], "down_0", b"frame_v2"))
                    slots = frame_repo.get_character_slots(db, char_id)
                    self.assertEqual(len(slots), 1)
                    self.assertEqual(slots[0]["frame_image_data"], b"frame_v2")

                    session_row = chat_repo.create(db, created_user["id"], "Hỏi về Pixel Art")
                    self.assertGreater(session_row["id"], 0)

                # 3. Giả lập nâng cấp phiên bản: chạy bootstrap_schema lần 2 phải bảo toàn 100% dữ liệu cũ
                with engine.begin() as conn:
                    bootstrap_schema(conn)
                    remaining_projects = conn.execute(text("SELECT COUNT(*) FROM projects;")).scalar()
                    self.assertEqual(remaining_projects, 1)

                # 4. Xóa dự án bằng chuẩn ANSI SQL hoạt động sạch trên SQLite (xóa hết bảng con)
                with SessionTest() as db:
                    self.assertTrue(ProjectRepository().delete(db, proj["id"]))
                    self.assertEqual(db.execute(text("SELECT COUNT(*) FROM testbed_character_frames;")).scalar(), 0)
                    self.assertEqual(db.execute(text("SELECT COUNT(*) FROM project_sprites;")).scalar(), 0)
            finally:
                engine.dispose()

    def test_security_hardening_jwt_dpapi_demo_accounts_and_desktop_cors(self):
        """Kiểm tra tự sinh JWT bền vững, giải mã DPAPI an toàn, tắt demo accounts và giới hạn CORS Desktop."""
        # 1. Tự sinh JWT Secret bền vững theo thư mục dữ liệu người dùng
        with tempfile.TemporaryDirectory() as tmp:
            secret_file = Path(tmp) / ".jwt_secret"
            with patch.dict(os.environ, {"JWT_SECRET_KEY": ""}, clear=False):
                first_secret = resolve_jwt_secret(secret_file=secret_file)
                second_secret = resolve_jwt_secret(secret_file=secret_file)
                self.assertEqual(len(first_secret), 64)
                self.assertEqual(first_secret, second_secret)
                self.assertTrue(secret_file.is_file())
                if is_dpapi_available():
                    self.assertTrue(secret_file.read_text(encoding="utf-8").startswith(DPAPI_PREFIX))

            # Tôn trọng JWT_SECRET_KEY nếu được truyền từ biến môi trường (Server/Docker)
            with patch.dict(os.environ, {"JWT_SECRET_KEY": "server-env-jwt-secret"}, clear=False):
                self.assertEqual(resolve_jwt_secret(secret_file=secret_file), "server-env-jwt-secret")

        # 2. DPAPI roundtrip, tương thích ngược plaintext và chịu lỗi khi chuỗi mã hóa hỏng
        self.assertEqual(unprotect_secret("plain-legacy-key"), "plain-legacy-key")
        self.assertEqual(unprotect_secret(f"{DPAPI_PREFIX}not-valid-base64!!!"), "")
        if is_dpapi_available():
            enc = protect_secret("sk-test-dpapi-secret", force_dpapi=True)
            self.assertTrue(enc.startswith(DPAPI_PREFIX))
            self.assertEqual(protect_secret(enc, force_dpapi=True), enc)
            self.assertEqual(unprotect_secret(enc), "sk-test-dpapi-secret")

        # 3. Chính sách tắt tài khoản demo trong chế độ Desktop/Production
        with patch.dict(os.environ, {"APP_MODE": "desktop", "SPRITE_ENABLE_DEMO_ACCOUNTS": ""}, clear=False):
            self.assertFalse(is_demo_accounts_enabled())
        with patch.dict(os.environ, {"APP_MODE": "development", "APP_ENV": "production", "SPRITE_ENABLE_DEMO_ACCOUNTS": ""}, clear=False):
            self.assertFalse(is_demo_accounts_enabled())
        with patch.dict(os.environ, {"APP_MODE": "desktop", "SPRITE_ENABLE_DEMO_ACCOUNTS": "true"}, clear=False):
            self.assertTrue(is_demo_accounts_enabled())

        # 4. Mạng và CORS chế độ Desktop chỉ mở localhost/127.0.0.1
        with patch.dict(os.environ, {"APP_MODE": "desktop", "CORS_ALLOW_ORIGINS": "", "UVICORN_HOST": ""}, clear=False):
            cors = get_cors_config()
            self.assertEqual(cors["allow_origins"], [])
            self.assertIn("127\\.0\\.0\\.1", cors["allow_origin_regex"])
            uv_cfg = get_uvicorn_config()
            self.assertEqual(uv_cfg["host"], "127.0.0.1")
            self.assertEqual(uv_cfg["workers"], 1)
            self.assertFalse(uv_cfg["reload"])

    def test_requirements_txt_includes_psutil(self):
        """Đảm bảo `psutil` đã được khai báo trong `backend/requirements.txt` và có thể import."""
        req_text = (app_paths.get_bundle_root() / "backend" / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("psutil", req_text.lower())
        import psutil  # noqa: F401


if __name__ == "__main__":
    unittest.main()
