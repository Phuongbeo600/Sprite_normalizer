"""
Module: tests.test_storage_separation_foundation
Mục đích: Kiểm thử nền tảng tách 3 kho lưu trữ độc lập (Tạo ảnh AI, Xử lý ảnh đơn, Xử lý ảnh Sheet & Frame)
về cấu trúc MySQL/SQLite, chống ghi đè chéo theo hash, transaction nguyên tử và dọn dẹp theo dự án.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Bộ đệm & Kiểm thử)
# ========================================================
import io
import unittest
from unittest.mock import MagicMock, patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
from PIL import Image
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Schema, Repositories & Services)
# ========================================================
from backend.db_schema import bootstrap_schema, ensure_workspace_storage_columns
from backend.repositories import (
    ProjectRepository,
    SpriteRepository,
    WorkspaceSheetRepository,
    WorkspaceSingleRepository,
)
from backend.repositories.workspace_asset_repository import compute_frames_bundle_hash
from backend.services.sprite_workspace_service import SpriteWorkspaceService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không dùng CSDL thật)
# ========================================================


def _make_sheet_png(width: int = 20, height: int = 12, color=(120, 80, 220, 255)) -> bytes:
    """Sinh nhanh ảnh PNG hợp lệ kích thước nhỏ phục vụ kiểm thử cắt sheet."""
    buf = io.BytesIO()
    img = Image.new("RGBA", (width, height), color)
    try:
        img.save(buf, format="PNG")
    finally:
        img.close()
    return buf.getvalue()


class TestStorageSeparationFoundation(unittest.TestCase):
    """Kiểm thử cấu trúc nền tảng và sự độc lập hoàn toàn giữa 3 kho ảnh."""

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        with self.engine.begin() as conn:
            with patch("backend.db_schema.seed_development_users"):
                bootstrap_schema(conn)
            conn.execute(text("INSERT INTO projects (id, name, owner_scope_id) VALUES (1, 'Dự án 1', 0), (2, 'Dự án 2', 0)"))

        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)

        self.ai_repo = SpriteRepository()
        self.single_repo = WorkspaceSingleRepository()
        self.sheet_repo = WorkspaceSheetRepository()
        self.workspace_service = SpriteWorkspaceService(
            repository=self.ai_repo,
            single_repository=self.single_repo,
            sheet_repository=self.sheet_repo,
        )

    def test_mysql_and_sqlite_schemas_contain_three_isolated_vaults(self):
        """Cả lược đồ SQLite thực thi và DDL MySQL đều tạo đủ các bảng tách kho mới."""
        inspector = inspect(self.engine)
        tables = set(inspector.get_table_names())
        self.assertTrue({
            "project_sprites",
            "sprite_frames",
            "workspace_single_sprites",
            "workspace_sheet_packs",
            "workspace_sheet_frames",
        } <= tables)

        single_cols = {c["name"] for c in inspector.get_columns("workspace_single_sprites")}
        self.assertIn("image_data", single_cols)
        self.assertNotIn("raw_image_data", single_cols)
        self.assertNotIn("processed_image_data", single_cols)

        pack_cols = {c["name"] for c in inspector.get_columns("workspace_sheet_packs")}
        self.assertNotIn("sheet_image_data", pack_cols)

        frame_cols = {c["name"] for c in inspector.get_columns("workspace_sheet_frames")}
        self.assertTrue({"frame_image_data", "frame_name", "frame_index", "metadata"} <= frame_cols)

        mysql_conn = MagicMock()
        mysql_conn.dialect.name = "mysql"
        with patch("backend.db_schema.ensure_project_columns"), \
                patch("backend.db_schema.ensure_user_columns"), \
                patch("backend.db_schema.ensure_sprite_columns"), \
                patch("backend.db_schema.ensure_sprite_frame_columns"), \
                patch("backend.db_schema.ensure_ai_session_columns"), \
                patch("backend.db_schema.ensure_workspace_storage_columns"), \
                patch("backend.db_schema.seed_development_users"):
            bootstrap_schema(mysql_conn)

        ddl_calls = [str(call.args[0]) for call in mysql_conn.execute.call_args_list]
        ddl_text = "\n".join(ddl_calls)
        for table_name in ("workspace_single_sprites", "workspace_sheet_packs", "workspace_sheet_frames"):
            self.assertIn(f"CREATE TABLE IF NOT EXISTS {table_name}", ddl_text)
        single_ddl = next(c for c in ddl_calls if "CREATE TABLE IF NOT EXISTS workspace_single_sprites" in c)
        pack_ddl = next(c for c in ddl_calls if "CREATE TABLE IF NOT EXISTS workspace_sheet_packs" in c)
        self.assertIn("image_data MEDIUMBLOB NOT NULL", single_ddl)
        self.assertNotIn("raw_image_data", single_ddl)
        self.assertNotIn("processed_image_data", single_ddl)
        self.assertNotIn("sheet_image_data", pack_ddl)

    def test_same_image_hash_stored_independently_across_three_vaults(self):
        """Cùng một ảnh lưu vào cả 3 kho không ghi đè nhau và xóa độc lập."""
        shared_bytes = _make_sheet_png(20, 12, (210, 50, 90, 255))

        # 1. Lưu ở Kho Tạo ảnh AI (project_sprites)
        ai_saved = self.ai_repo.save_generated_sprite_pack(
            self.db,
            project_id=1,
            name="ai_char.png",
            raw_image_bytes=shared_bytes,
            metadata={"source": "ai_image_gen"},
        )
        ai_id = ai_saved["sprite_id"]

        # 2. Lưu cùng ảnh đó sang Kho Xử lý ảnh đơn (workspace_single_sprites)
        single_saved = self.workspace_service.save_single_asset(
            self.db,
            project_id=1,
            name="single_char.png",
            image_bytes=shared_bytes,
            metadata={"mode": "single"},
        )
        single_id = single_saved["id"]
        self.assertFalse(single_saved["is_duplicate"])

        # 3. Lưu cùng ảnh đó sang Kho Xử lý ảnh Sheet & Frame (workspace_sheet_packs + workspace_sheet_frames)
        sheet_saved = self.workspace_service.save_sheet_asset_pack(
            self.db,
            raw_bytes=shared_bytes,
            filename="sheet_char.png",
            project_id=1,
            rows=3,
            columns=5,
            folder_name="Thư mục Sheet",
            auto_anchor=False,
            fps=8,
            target_width=None,
            target_height=None,
            x_cuts=None,
            y_cuts=None,
        )
        pack_id = sheet_saved["pack_id"]
        self.assertEqual(sheet_saved["frame_count"], 15)

        # Kiểm tra cả 3 bảng đều có bản ghi độc lập, không đè tên hay metadata của nhau
        self.assertEqual(self.ai_repo.get_by_id(self.db, ai_id)["name"], "ai_char.png")
        self.assertEqual(self.single_repo.get_by_id(self.db, single_id)["name"], "single_char.png")
        self.assertEqual(self.sheet_repo.get_by_id(self.db, pack_id)["name"], "sheet_char.png")
        self.assertEqual(len(self.sheet_repo.get_pack_frames(self.db, pack_id, 1)), 15)

        # Xóa ở Kho Ảnh đơn và Kho Sheet không chạm vào bản ghi bên Kho Tạo ảnh AI
        self.assertTrue(self.single_repo.delete(self.db, single_id))
        self.assertTrue(self.sheet_repo.delete(self.db, pack_id))
        self.assertIsNone(self.single_repo.get_by_id(self.db, single_id))
        self.assertIsNone(self.sheet_repo.get_by_id(self.db, pack_id))
        self.assertEqual(self.sheet_repo.get_pack_frames(self.db, pack_id, 1), [])
        self.assertIsNotNone(self.ai_repo.get_by_id(self.db, ai_id))

    def test_sheet_pack_save_rolls_back_atomically_on_frame_error(self):
        """Lỗi khi ghi frame con phải hoàn tác cả bản ghi gói sheet cha."""
        sheet_bytes = _make_sheet_png(10, 6, (40, 180, 120, 255))
        self.db.execute(text("""
            CREATE TRIGGER fail_ws_frame_insert
            BEFORE INSERT ON workspace_sheet_frames
            WHEN NEW.frame_index = 2
            BEGIN
                SELECT RAISE(ABORT, 'Lỗi chèn frame thử nghiệm');
            END;
        """))
        self.db.commit()

        with self.assertRaises(Exception):
            self.sheet_repo.save_sheet_pack(
                self.db,
                project_id=1,
                folder_name="Test Rollback",
                sheet_name="rollback.png",
                frames=[
                    {"index": 1, "name": "f1.png", "bytes": b"1", "size": [4, 4]},
                    {"index": 2, "name": "f2.png", "bytes": b"2", "size": [4, 4]},
                ],
            )

        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM workspace_sheet_packs")).scalar(), 0)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM workspace_sheet_frames")).scalar(), 0)

    def test_delete_project_cleans_new_workspace_tables_for_target_project_only(self):
        """Xóa dự án 1 dọn sạch dữ liệu 2 kho mới của dự án 1 và giữ nguyên dự án 2."""
        img_1 = _make_sheet_png(10, 6, (10, 20, 30, 255))
        img_2 = _make_sheet_png(10, 6, (40, 50, 60, 255))
        for pid, raw in ((1, img_1), (2, img_2)):
            self.single_repo.save_single(self.db, project_id=pid, name=f"single_{pid}.png", image_bytes=raw)
            self.sheet_repo.save_sheet_pack(
                self.db,
                project_id=pid,
                folder_name="F",
                sheet_name=f"sheet_{pid}.png",
                frames=[{"index": 1, "name": "f1.png", "bytes": raw, "size": [10, 6]}],
            )

        project_repo = ProjectRepository()
        self.assertTrue(project_repo.delete(self.db, 1))
        for table in ("workspace_single_sprites", "workspace_sheet_packs", "workspace_sheet_frames"):
            pids = self.db.execute(text(f"SELECT project_id FROM {table}")).scalars().all()
            self.assertEqual(pids, [2])

    def test_legacy_workspace_migration_preserves_data_and_drops_redundant_columns(self):
        """Nâng cấp bảng cũ phải bảo toàn dữ liệu hiện có trước khi gỡ cột dư thừa."""
        legacy_engine = create_engine("sqlite:///:memory:", future=True)
        self.addCleanup(legacy_engine.dispose)
        with legacy_engine.begin() as conn:
            conn.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(255))"))
            conn.execute(text("INSERT INTO projects (id, name) VALUES (1, 'Legacy')"))
            conn.execute(text("""
                CREATE TABLE workspace_single_sprites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    file_hash VARCHAR(64) NOT NULL,
                    raw_image_data BLOB,
                    processed_image_data BLOB,
                    processing_metadata TEXT
                )
            """))
            conn.execute(
                text("""
                    INSERT INTO workspace_single_sprites
                        (project_id, name, file_hash, raw_image_data, processed_image_data)
                    VALUES
                        (1, 'raw_only.png', 'h1', :raw_b, NULL),
                        (1, 'proc.png', 'h2', :raw_b, :proc_b)
                """),
                {"raw_b": b"raw-bytes", "proc_b": b"proc-bytes"},
            )
            conn.execute(text("""
                CREATE TABLE workspace_sheet_packs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    folder_name VARCHAR(255) NOT NULL DEFAULT 'Mặc định',
                    file_hash VARCHAR(64) NOT NULL,
                    sheet_image_data BLOB NOT NULL,
                    processing_metadata TEXT
                )
            """))
            conn.execute(text("""
                CREATE TABLE workspace_sheet_frames (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pack_id INTEGER NOT NULL,
                    project_id INTEGER NOT NULL,
                    frame_index INTEGER NOT NULL,
                    frame_name VARCHAR(255) NOT NULL,
                    frame_image_data BLOB NOT NULL
                )
            """))
            conn.execute(
                text("""
                    INSERT INTO workspace_sheet_packs (id, project_id, name, file_hash, sheet_image_data)
                    VALUES (10, 1, 'pack.png', 'ph1', :sheet_b)
                """),
                {"sheet_b": b"legacy-sheet"},
            )
            conn.execute(
                text("""
                    INSERT INTO workspace_sheet_frames (pack_id, project_id, frame_index, frame_name, frame_image_data)
                    VALUES (10, 1, 1, 'f1.png', :frame_b)
                """),
                {"frame_b": b"legacy-frame"},
            )
            ensure_workspace_storage_columns(conn)

            insp = inspect(conn)
            single_cols = {c["name"] for c in insp.get_columns("workspace_single_sprites")}
            self.assertIn("image_data", single_cols)
            self.assertNotIn("raw_image_data", single_cols)
            self.assertNotIn("processed_image_data", single_cols)

            pack_cols = {c["name"] for c in insp.get_columns("workspace_sheet_packs")}
            self.assertNotIn("sheet_image_data", pack_cols)

            migrated_rows = conn.execute(
                text("SELECT name, image_data FROM workspace_single_sprites ORDER BY id")
            ).fetchall()
            self.assertEqual(migrated_rows, [("raw_only.png", b"raw-bytes"), ("proc.png", b"proc-bytes")])

        # Nếu tồn tại gói sheet cũ chưa có frame con nào thì tuyệt đối giữ nguyên cột sheet_image_data
        orphan_engine = create_engine("sqlite:///:memory:", future=True)
        self.addCleanup(orphan_engine.dispose)
        with orphan_engine.begin() as conn:
            conn.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(255))"))
            conn.execute(text("CREATE TABLE workspace_sheet_packs (id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, name VARCHAR(255) NOT NULL, file_hash VARCHAR(64) NOT NULL, sheet_image_data BLOB NOT NULL)"))
            conn.execute(text("CREATE TABLE workspace_sheet_frames (id INTEGER PRIMARY KEY AUTOINCREMENT, pack_id INTEGER NOT NULL, project_id INTEGER NOT NULL, frame_index INTEGER NOT NULL, frame_name VARCHAR(255) NOT NULL, frame_image_data BLOB NOT NULL)"))
            conn.execute(text("INSERT INTO workspace_sheet_packs (project_id, name, file_hash, sheet_image_data) VALUES (1, 'orphan.png', 'h', :b)"), {"b": b"keep-me"})
            ensure_workspace_storage_columns(conn)
            orphan_cols = {c["name"] for c in inspect(conn).get_columns("workspace_sheet_packs")}
            self.assertIn("sheet_image_data", orphan_cols)

    def test_single_unprocessed_and_arbitrary_sheet_frame_count_and_bundle_hash(self):
        """Cho phép lưu ảnh đơn chưa xử lý, lưu số lượng frame bất kỳ và tính hash theo bộ frame."""
        unprocessed_png = _make_sheet_png(8, 8, (15, 200, 120, 255))
        saved_single = self.workspace_service.save_single_asset(
            self.db,
            project_id=1,
            name="raw_unprocessed.png",
            image_bytes=unprocessed_png,
        )
        self.assertFalse(saved_single["is_duplicate"])
        self.assertEqual(
            self.single_repo.get_image_bytes(self.db, saved_single["id"], 1),
            unprocessed_png,
        )

        # Lưu bộ 260 frame cắt sẵn (không giới hạn cứng số lượng frame, không ép xử lý thêm)
        frame_a = _make_sheet_png(4, 4, (255, 0, 0, 255))
        frame_b = _make_sheet_png(4, 4, (0, 255, 0, 255))
        many_frames = [
            {
                "index": idx,
                "name": f"frame_{idx:03d}.png",
                "bytes": frame_a if idx % 2 == 1 else frame_b,
                "size": [4, 4],
            }
            for idx in range(1, 261)
        ]
        pack_260 = self.workspace_service.save_sheet_asset_pack(
            self.db,
            project_id=1,
            folder_name="Bộ 260 frame",
            filename="long_animation",
            frames=many_frames,
        )
        self.assertFalse(pack_260["is_duplicate"])
        self.assertEqual(pack_260["frame_count"], 260)
        self.assertEqual(len(self.sheet_repo.get_pack_frames(self.db, pack_260["pack_id"], 1)), 260)

        # Kiểm tra hash ổn định cho cùng bộ frame nhưng thay đổi khi đảo thứ tự frame
        pair_frames = [
            {"index": 1, "name": "f1.png", "bytes": frame_a, "size": [4, 4]},
            {"index": 2, "name": "f2.png", "bytes": frame_b, "size": [4, 4]},
        ]
        reordered_frames = [
            {"index": 1, "name": "f1.png", "bytes": frame_b, "size": [4, 4]},
            {"index": 2, "name": "f2.png", "bytes": frame_a, "size": [4, 4]},
        ]
        self.assertNotEqual(
            compute_frames_bundle_hash(pair_frames),
            compute_frames_bundle_hash(reordered_frames),
        )
        first_pair = self.workspace_service.save_sheet_asset_pack(
            self.db, project_id=1, folder_name="Pair", filename="pair_a", frames=pair_frames
        )
        dup_pair = self.workspace_service.save_sheet_asset_pack(
            self.db, project_id=1, folder_name="Pair", filename="pair_dup", frames=pair_frames
        )
        diff_order = self.workspace_service.save_sheet_asset_pack(
            self.db, project_id=1, folder_name="Pair", filename="pair_reordered", frames=reordered_frames
        )
        self.assertTrue(dup_pair["is_duplicate"])
        self.assertEqual(dup_pair["pack_id"], first_pair["pack_id"])
        self.assertFalse(diff_order["is_duplicate"])
        self.assertNotEqual(diff_order["pack_id"], first_pair["pack_id"])
