# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử cô lập)
import unittest
from unittest.mock import MagicMock, patch

# 2. THƯ VIỆN BÊN NGOÀI (CSDL trong bộ nhớ)
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Khởi tạo và nâng cấp lược đồ)
from backend.db_schema import bootstrap_schema, ensure_project_columns
from backend.repositories.project_repository import ProjectRepository

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
# Không sử dụng CSDL được cấu hình của ứng dụng.


class TestDbSchemaCleanup(unittest.TestCase):
    """Bảo vệ lược đồ mới và dữ liệu cấu hình từ phiên bản cũ."""

    def setUp(self):
        """Tạo kết nối SQLite tạm hoàn toàn độc lập."""
        self.engine = create_engine("sqlite:///:memory:")
        self.conn = self.engine.connect()
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.conn.close)

    def test_fresh_schema_omits_deleted_fields_and_duplicate_hash_index(self):
        """Lược đồ mới giữ duy nhất chỉ mục chống trùng sprite."""
        with patch("backend.db_schema.seed_development_users"):
            bootstrap_schema(self.conn)
        inspector = inspect(self.conn)
        columns = {column["name"] for column in inspector.get_columns("projects")}
        self.assertFalse(columns & {"ai_enabled", "image_gen_model", "ai_model", "groq_api_key", "vision_model", "chat_model"})
        self.assertTrue({"api_provider", "image_gen_source"} <= columns)
        frame_columns = {column["name"] for column in inspector.get_columns("sprite_frames")}
        self.assertFalse(frame_columns & {"bounding_box", "direction"})
        indexes = [index for index in inspector.get_indexes("project_sprites")
                   if index["column_names"] == ["project_id", "file_hash"]]
        constraints = [constraint for constraint in inspector.get_unique_constraints("project_sprites")
                       if constraint["column_names"] == ["project_id", "file_hash"]]
        self.assertEqual([(index["name"], index["unique"]) for index in indexes],
                         [("uq_project_sprite_hash", 1)])
        self.assertEqual(constraints, [])

    def test_legacy_migration_preserves_keys_models_and_survives_column_removal(self):
        """Chuyển cấu hình đúng một lần và không phục hồi cột đã dọn."""
        self.conn.execute(text("""CREATE TABLE projects (
            id INTEGER PRIMARY KEY, api_provider TEXT, image_gen_model TEXT,
            ai_enabled BOOLEAN, gemini_api_key TEXT, openai_api_key TEXT,
            image_gen_source TEXT, gemini_image_gen_model TEXT, openai_image_gen_model TEXT)"""))
        self.conn.execute(text("""INSERT INTO projects VALUES
            (1, 'gemini', ' legacy-gemini ', 1, 'gemini-key', 'openai-key', NULL, NULL, 'saved-openai'),
            (2, 'openai', 'legacy-openai', 1, 'inactive-key', 'active-key', NULL, NULL, NULL),
            (3, 'openai', 'stale-model', 1, 'key-a', 'key-b', 'system', 'saved-a', 'saved-b')"""))
        ensure_project_columns(self.conn)
        rows = self.conn.execute(text("""SELECT id, image_gen_source, gemini_image_gen_model,
            openai_image_gen_model, gemini_api_key, openai_api_key FROM projects ORDER BY id""")).all()
        self.assertEqual([tuple(row) for row in rows], [
            (1, "gemini", "legacy-gemini", "saved-openai", "gemini-key", "openai-key"),
            (2, "openai", "gemini-nano-banana-2.1", "legacy-openai", "inactive-key", "active-key"),
            (3, "system", "saved-a", "saved-b", "key-a", "key-b"),
        ])
        self.conn.execute(text("ALTER TABLE projects DROP COLUMN image_gen_model"))
        self.conn.execute(text("ALTER TABLE projects DROP COLUMN ai_enabled"))
        with patch("backend.db_schema.seed_development_users"):
            bootstrap_schema(self.conn)
            bootstrap_schema(self.conn)
        self.assertEqual(self.conn.execute(text("""SELECT id, image_gen_source, gemini_image_gen_model,
            openai_image_gen_model, gemini_api_key, openai_api_key FROM projects ORDER BY id""")).all(), rows)
        self.assertFalse({column["name"] for column in inspect(self.conn).get_columns("projects")}
                         & {"ai_enabled", "image_gen_model"})

    def test_fresh_and_repeated_bootstrap_exclude_character_preset_table(self):
        """Khởi tạo mới và lặp lại không tái tạo bảng preset đã loại bỏ."""
        with patch("backend.db_schema.seed_development_users"):
            for _ in range(2):
                bootstrap_schema(self.conn)
                tables = set(inspect(self.conn).get_table_names())
                self.assertNotIn("project_character_presets", tables)
                self.assertEqual(len(tables), 14)
                self.assertTrue({
                    "projects",
                    "project_sprites",
                    "project_ai_sessions",
                    "project_ai_session_sprites",
                    "workspace_single_sprites",
                    "workspace_sheet_packs",
                    "workspace_sheet_frames",
                    "offline_chat_messages",
                } <= tables)

    def test_delete_project_without_legacy_table_preserves_other_projects(self):
        """Xóa dữ liệu phụ thuộc đúng dự án mà không gửi truy vấn tới bảng preset cũ."""
        with patch("backend.db_schema.seed_development_users"):
            bootstrap_schema(self.conn)
        with Session(bind=self.conn) as db:
            repo = ProjectRepository()
            removed = repo.create(db, name="Dự án cần xóa")["id"]
            retained = repo.create(db, name="Dự án cần giữ")["id"]
            for project_id in (removed, retained):
                db.execute(text("INSERT INTO project_sprites (project_id, name) VALUES (:id, 'sprite')"),
                           {"id": project_id})
                db.execute(text("INSERT INTO testbed_maps (project_id, name, map_image_data) VALUES (:id, 'map', X'01')"),
                           {"id": project_id})
            db.commit()
            with patch.object(db, "execute", wraps=db.execute) as execute:
                self.assertTrue(repo.delete(db, removed))
            self.assertFalse(any("project_character_presets" in str(call.args[0])
                                 for call in execute.call_args_list))
            self.assertIsNone(repo.get_by_id(db, removed))
            self.assertIsNotNone(repo.get_by_id(db, retained))
            for table in ("project_sprites", "testbed_maps"):
                self.assertEqual(db.execute(text(f"SELECT project_id FROM {table}")).scalars().all(), [retained])

    def test_missing_legacy_columns_initializes_defaults(self):
        """CSDL đã dọn vẫn nâng cấp được bản ghi chưa có nguồn."""
        self.conn.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY)"))
        self.conn.execute(text("INSERT INTO projects (id) VALUES (1)"))
        ensure_project_columns(self.conn)
        self.assertEqual(tuple(self.conn.execute(text("""SELECT image_gen_source,
            gemini_image_gen_model, openai_image_gen_model FROM projects""")).one()),
            ("system", "gemini-nano-banana-2.1", "gpt-image-2.6-sunburst"))

    def test_inspects_columns_once_and_skips_existing_columns(self):
        """Không chạy ALTER khi tất cả cột cần dùng đã tồn tại."""
        self.conn.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY)"))
        ensure_project_columns(self.conn)
        with patch("backend.db_schema.inspect", wraps=inspect) as inspector, \
                patch.object(self.conn, "execute", wraps=self.conn.execute) as execute:
            ensure_project_columns(self.conn)
        inspector.assert_called_once_with(self.conn)
        self.assertFalse(any("ALTER TABLE" in str(call.args[0]) for call in execute.call_args_list))

    def test_mysql_bootstrap_omits_deleted_fields_without_connecting(self):
        """Kiểm tra DDL MySQL qua kết nối giả, không truy cập máy chủ."""
        conn = MagicMock()
        conn.dialect.name = "mysql"
        with patch("backend.db_schema.ensure_project_columns"), \
                patch("backend.db_schema.ensure_user_columns"), \
                patch("backend.db_schema.ensure_sprite_columns"), \
                patch("backend.db_schema.ensure_sprite_frame_columns"), \
                patch("backend.db_schema.ensure_ai_session_columns"), \
                patch("backend.db_schema.ensure_workspace_storage_columns"), \
                patch("backend.db_schema.seed_development_users"):
            bootstrap_schema(conn)
        statements = [str(call.args[0]) for call in conn.execute.call_args_list]
        self.assertNotIn("project_character_presets", "\n".join(statements))
        project_ddl = next(sql for sql in statements if "CREATE TABLE IF NOT EXISTS projects (" in sql)
        self.assertNotIn("ai_enabled", project_ddl)
        self.assertNotIn("image_gen_model", project_ddl)
        sprite_ddl = next(sql for sql in statements if "CREATE TABLE IF NOT EXISTS project_sprites (" in sql)
        self.assertIn("UNIQUE KEY uq_project_sprite_hash", sprite_ddl)
        self.assertNotIn("idx_project_sprite_hash", "\n".join(statements))
