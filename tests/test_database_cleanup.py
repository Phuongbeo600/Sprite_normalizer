# 1. THƯ VIỆN NỀN TẢNG (Nạp công cụ và kiểm thử)
import importlib.util
import json
import unittest
from pathlib import Path

# 2. THƯ VIỆN BÊN NGOÀI (CSDL kiểm thử cô lập)
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Công cụ không tự kết nối CSDL khi import)
spec = importlib.util.spec_from_file_location("db_cleanup", Path(__file__).resolve().parents[1] / "tools/maintenance/cleanup_legacy_database.py")
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)


class TestDatabaseCleanup(unittest.TestCase):
    """Hợp nhất an toàn dữ liệu ảnh và gỡ đúng phần schema cũ đã được duyệt."""

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        self.conn = self.engine.connect()
        self.conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        self.conn.exec_driver_sql("""CREATE TABLE projects (id INTEGER PRIMARY KEY, image_gen_source TEXT,
            ai_enabled INTEGER, ai_model TEXT, groq_api_key TEXT, image_gen_model TEXT)""")
        self.conn.exec_driver_sql("INSERT INTO projects (id,image_gen_source) VALUES (1,'system')")
        self.conn.exec_driver_sql("""CREATE TABLE project_sprites (id INTEGER PRIMARY KEY, project_id INTEGER,
            name TEXT, raw_image_data BLOB, processed_image_data BLOB, processing_metadata TEXT,
            status TEXT, folder_name TEXT, is_sheet INTEGER, file_hash TEXT, created_at TEXT, updated_at TEXT)""")
        self.conn.exec_driver_sql("CREATE UNIQUE INDEX uq_project_sprite_hash ON project_sprites(project_id,file_hash)")
        self.conn.exec_driver_sql("CREATE INDEX idx_project_sprite_hash ON project_sprites(project_id,file_hash)")
        self.conn.exec_driver_sql("""CREATE TABLE sprite_frames (id INTEGER PRIMARY KEY, sprite_id INTEGER REFERENCES project_sprites(id) ON DELETE CASCADE,
            project_id INTEGER, frame_index INTEGER, frame_name TEXT, frame_image_data BLOB, metadata TEXT,
            bounding_box TEXT, direction TEXT)""")

    def tearDown(self):
        self.conn.close()
        self.engine.dispose()

    def sprite(self, entity_id, raw=b"same-image", processed=None, metadata=None):
        """Tạo bản ghi ảnh giả, không sử dụng dữ liệu người dùng."""
        self.conn.execute(text("""INSERT INTO project_sprites
            (id,project_id,name,raw_image_data,processed_image_data,processing_metadata,status,folder_name,is_sheet)
            VALUES (:id,1,:name,:raw,:processed,:metadata,'raw','Thử nghiệm',1)"""),
            {"id": entity_id, "name": f"image-{entity_id}", "raw": raw, "processed": processed,
             "metadata": json.dumps(metadata or {})})

    def frame(self, sprite_id, data=b"frame"):
        """Gắn một frame để kiểm tra không bị xóa nhầm khi hợp nhất."""
        self.conn.execute(text("""INSERT INTO sprite_frames
            (sprite_id,project_id,frame_index,frame_name,frame_image_data,metadata)
            VALUES (:id,1,1,'frame.png',:data,'{}')"""), {"id": sprite_id, "data": data})

    def test_dry_run_does_not_write(self):
        self.sprite(1)
        self.sprite(2)
        plan = cleanup.plan_sprite_cleanup(self.conn)
        self.assertEqual(len(plan["merges"]), 1)
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 2)
        self.assertIsNone(self.conn.execute(text("SELECT file_hash FROM project_sprites LIMIT 1")).scalar())

    def test_merge_keeps_frames_processed_image_and_historical_metadata(self):
        self.sprite(1, processed=b"processed", metadata={"old": "kept", "shared": "first"})
        self.sprite(2, metadata={"current": "kept", "shared": "second"})
        self.frame(2)
        result = cleanup.apply_sprite_cleanup(self.conn)
        row = self.conn.execute(text("SELECT * FROM project_sprites")).mappings().one()
        self.assertEqual(row["id"], 2)
        self.assertEqual(row["processed_image_data"], b"processed")
        metadata = json.loads(row["processing_metadata"])
        self.assertEqual(metadata["current"], "kept")
        self.assertEqual(metadata["old"], "kept")
        self.assertEqual(metadata["shared"], "second")
        self.assertEqual(metadata["cleanup_merged_sprites"][0]["processing_metadata"]["shared"], "first")
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM sprite_frames WHERE sprite_id=2")).scalar(), 1)
        self.assertEqual(result["deleted_sprite_ids"], [1])
        self.assertTrue(row["file_hash"])

    def test_conflicting_processed_variants_are_not_deleted_or_hash_collided(self):
        self.sprite(1, processed=b"variant-one")
        self.sprite(2, processed=b"variant-two")
        result = cleanup.apply_sprite_cleanup(self.conn)
        self.assertEqual(result["deleted_sprite_ids"], [])
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 2)
        self.assertEqual(len(result["skipped_groups"]), 1)

    def test_conflicting_frame_packs_are_kept(self):
        self.sprite(1)
        self.sprite(2)
        self.frame(1, b"first")
        self.frame(2, b"second")
        self.assertEqual(cleanup.apply_sprite_cleanup(self.conn)["deleted_sprite_ids"], [])
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM sprite_frames")).scalar(), 2)

    def test_reference_from_another_table_prevents_deletion(self):
        self.sprite(1)
        self.sprite(2, processed=b"processed")
        self.conn.exec_driver_sql("CREATE TABLE other_assets (sprite_id INTEGER REFERENCES project_sprites(id))")
        self.conn.exec_driver_sql("INSERT INTO other_assets VALUES (1)")
        result = cleanup.apply_sprite_cleanup(self.conn)
        self.assertEqual(result["deleted_sprite_ids"], [])
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 2)

    def test_repeated_cleanup_is_idempotent(self):
        self.sprite(1)
        self.sprite(2)
        cleanup.apply_sprite_cleanup(self.conn)
        self.assertEqual(cleanup.apply_sprite_cleanup(self.conn)["deleted_sprite_ids"], [])
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 1)

    def test_changed_plan_aborts_before_mutation(self):
        self.sprite(1)
        self.sprite(2)
        expected = cleanup.plan_sprite_cleanup(self.conn)
        self.sprite(3)
        with self.assertRaises(ValueError):
            cleanup.apply_sprite_cleanup(self.conn, expected_plan=expected)
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 3)

    def test_even_identical_frame_packs_keep_frame_ids(self):
        self.sprite(1)
        self.sprite(2)
        self.frame(1)
        self.frame(2)
        self.assertEqual(cleanup.apply_sprite_cleanup(self.conn)["deleted_sprite_ids"], [])
        self.assertEqual(self.conn.execute(text("SELECT COUNT(*) FROM sprite_frames")).scalar(), 2)

    def test_drops_only_approved_columns_and_redundant_index(self):
        result = cleanup.drop_legacy_schema(self.conn)
        self.assertEqual({c["name"] for c in inspect(self.conn).get_columns("projects")}, {"id", "image_gen_source"})
        self.assertNotIn("direction", {c["name"] for c in inspect(self.conn).get_columns("sprite_frames")})
        self.assertEqual([i["name"] for i in inspect(self.conn).get_indexes("project_sprites")], ["uq_project_sprite_hash"])
        self.assertEqual(len(result["dropped_columns"]), 6)

    def test_pending_api_migration_blocks_schema_drop(self):
        self.conn.exec_driver_sql("UPDATE projects SET image_gen_source=NULL")
        with self.assertRaises(ValueError):
            cleanup.drop_legacy_schema(self.conn)
        self.assertIn("ai_enabled", {c["name"] for c in inspect(self.conn).get_columns("projects")})

    def test_backup_target_rejects_same_database_on_different_server(self):
        original = make_url("mysql+pymysql://local@127.0.0.1:3306/test_db")
        other = make_url("mysql+pymysql://local@other.example:3306/test_db")
        manifest = {"database": "test_db", "server_identity_sha256": cleanup.database_identity(original)}
        cleanup.verify_backup_target(manifest, original)
        with self.assertRaises(ValueError):
            cleanup.verify_backup_target(manifest, other)
