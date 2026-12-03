# 1. THƯ VIỆN NỀN TẢNG PYTHON
# Không cần thư viện nền tảng bổ sung.

# 2. THƯ VIỆN BÊN NGOÀI (Câu lệnh SQL)
from sqlalchemy import inspect, text

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
from backend.core.naming import AI_SESSION_NAME_MAX_LENGTH, PROJECT_NAME_MAX_LENGTH, name_comparison_key
from backend.development_seed import seed_development_users

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
# Lược đồ hiện tại giữ nguyên chính sách di chuyển cột.

def _backfill_scoped_normalized_names(
    conn_or_session,
    table_name: str,
    scope_col: str,
    max_length: int,
) -> None:
    """
    Điền `normalized_name` theo từng phạm vi cho các bản ghi cũ chưa có giá trị.
    Nếu dữ liệu lịch sử đã có bản ghi trùng tên trong cùng phạm vi, bản ghi cũ hơn giữ
    khóa chuẩn hóa, các bản ghi trùng phía sau giữ NULL để không làm hỏng tạo chỉ mục UNIQUE
    và vẫn bảo toàn nguyên vẹn tên gốc của người dùng.
    """
    rows = conn_or_session.execute(
        text(f"SELECT id, {scope_col} AS scope_id, name, normalized_name FROM {table_name} ORDER BY id ASC")
    ).mappings().all()
    if not rows or all(row["normalized_name"] is not None for row in rows):
        return

    used_keys = set()
    for row in rows:
        if row["normalized_name"]:
            used_keys.add((row["scope_id"], row["normalized_name"]))

    update_sql = text(f"UPDATE {table_name} SET normalized_name = :norm WHERE id = :id")
    for row in rows:
        if row["normalized_name"] is not None:
            continue
        key = name_comparison_key(row["name"] or "")[:max_length]
        if not key or (row["scope_id"], key) in used_keys:
            continue
        used_keys.add((row["scope_id"], key))
        conn_or_session.execute(update_sql, {"norm": key, "id": row["id"]})


def ensure_project_columns(conn_or_session):
    """
    Đảm bảo các cột lưu cấu hình API Key và ràng buộc chống trùng tên tồn tại trong bảng 'projects'.
    Tự động thêm cột nếu bảng đã tồn tại từ trước mà chưa có các cột này.

    @param conn_or_session Kết nối (Connection) hoặc phiên (Session) CSDL MySQL.
    """
    connection = conn_or_session.connection() if hasattr(conn_or_session, "get_bind") else conn_or_session
    inspector = inspect(connection)
    existing_columns = {column["name"] for column in inspector.get_columns("projects")}
    existing_indexes = {idx["name"] for idx in inspector.get_indexes("projects")}
    existing_constraints = {c["name"] for c in inspector.get_unique_constraints("projects") if c.get("name")}
    columns_to_ensure = [
        ("api_provider", "VARCHAR(50) DEFAULT 'gemini'"),
        ("gemini_api_key", "TEXT NULL"),
        ("openai_api_key", "TEXT NULL"),
        ("image_gen_source", "VARCHAR(20) NULL"),
        ("gemini_image_gen_model", "VARCHAR(100) NULL"),
        ("openai_image_gen_model", "VARCHAR(100) NULL"),
        ("user_id", "INT NULL"),
        ("owner_scope_id", "INT NOT NULL DEFAULT 0"),
        ("normalized_name", f"VARCHAR({PROJECT_NAME_MAX_LENGTH}) NULL"),
    ]
    for col_name, col_type in columns_to_ensure:
        if col_name in existing_columns:
            # Bỏ qua nếu cột đã tồn tại (lỗi trùng tên cột 1060 trong MySQL)
            continue
        conn_or_session.execute(text(f"ALTER TABLE projects ADD COLUMN {col_name} {col_type};"))

    # Đồng bộ phạm vi chủ sở hữu (0 đại diện cho dự án công khai chưa gán user_id)
    if "user_id" in existing_columns or "user_id" not in existing_columns:
        conn_or_session.execute(text(
            "UPDATE projects SET owner_scope_id = COALESCE(user_id, 0) WHERE owner_scope_id != COALESCE(user_id, 0);"
        ))

    if "name" in existing_columns:
        _backfill_scoped_normalized_names(conn_or_session, "projects", "owner_scope_id", PROJECT_NAME_MAX_LENGTH)

    if "uq_project_owner_normalized_name" not in (existing_indexes | existing_constraints):
        try:
            conn_or_session.execute(text(
                "CREATE UNIQUE INDEX uq_project_owner_normalized_name ON projects (owner_scope_id, normalized_name);"
            ))
        except Exception:
            pass

    # Chỉ đọc mô hình cũ khi cả hai cột nguồn thực sự còn tồn tại.
    legacy_model = "NULLIF(TRIM(image_gen_model), '')" if {"image_gen_model", "api_provider"} <= existing_columns else "NULL"

    # NULL đánh dấu dữ liệu cũ chưa chuyển; không suy luận lại nguồn sau lần đầu.
    conn_or_session.execute(text(f"""
        UPDATE projects SET
            gemini_image_gen_model = COALESCE(gemini_image_gen_model,
                CASE WHEN api_provider = 'gemini' THEN {legacy_model} END,
                'gemini-nano-banana-2.1'),
            openai_image_gen_model = COALESCE(openai_image_gen_model,
                CASE WHEN api_provider = 'openai' THEN {legacy_model} END,
                'gpt-image-2.6-sunburst'),
            image_gen_source = CASE
                WHEN api_provider = 'gemini' AND NULLIF(TRIM(gemini_api_key), '') IS NOT NULL THEN 'gemini'
                WHEN api_provider = 'openai' AND NULLIF(TRIM(openai_api_key), '') IS NOT NULL THEN 'openai'
                ELSE 'system' END
        WHERE image_gen_source IS NULL
    """))


def ensure_ai_session_columns(conn_or_session):
    """
    Đảm bảo cột `normalized_name` và chỉ mục UNIQUE `(project_id, normalized_name)`
    tồn tại trong bảng `project_ai_sessions` để chống trùng tên phiên trong cùng dự án.
    """
    connection = conn_or_session.connection() if hasattr(conn_or_session, "get_bind") else conn_or_session
    inspector = inspect(connection)
    existing_columns = {column["name"] for column in inspector.get_columns("project_ai_sessions")}
    existing_indexes = {idx["name"] for idx in inspector.get_indexes("project_ai_sessions")}
    existing_constraints = {c["name"] for c in inspector.get_unique_constraints("project_ai_sessions") if c.get("name")}

    # Chỉ bổ sung cột nullable; không sửa hoặc suy diễn ảnh/số đo của các phiên cũ.
    snapshot_type = "TEXT NULL" if connection.dialect.name == "sqlite" else "LONGTEXT NULL"
    for column_name, column_type in (("analysis_sprite_id", "INTEGER NULL"), ("analysis_snapshot", snapshot_type)):
        if column_name not in existing_columns:
            conn_or_session.execute(text(f"ALTER TABLE project_ai_sessions ADD COLUMN {column_name} {column_type};"))

    if "normalized_name" not in existing_columns:
        conn_or_session.execute(text(
            f"ALTER TABLE project_ai_sessions ADD COLUMN normalized_name VARCHAR({AI_SESSION_NAME_MAX_LENGTH}) NULL;"
        ))

    _backfill_scoped_normalized_names(
        conn_or_session, "project_ai_sessions", "project_id", AI_SESSION_NAME_MAX_LENGTH
    )

    if "uq_ai_session_project_normalized_name" not in (existing_indexes | existing_constraints):
        try:
            conn_or_session.execute(text(
                "CREATE UNIQUE INDEX uq_ai_session_project_normalized_name ON project_ai_sessions (project_id, normalized_name);"
            ))
        except Exception:
            pass


def ensure_workspace_storage_columns(conn_or_session):
    """
    Đồng bộ cấu trúc tối giản cho 2 kho Workspace độc lập trên cả MySQL và SQLite:
    - `workspace_single_sprites`: chỉ dùng `image_data`, loại bỏ `raw_image_data` và `processed_image_data`.
    - `workspace_sheet_packs`: chỉ lưu thông tin quản lý bộ ảnh, loại bỏ `sheet_image_data`.
    Kiểm tra an toàn dữ liệu hiện có trước khi chuyển đổi/xóa cột để tránh mất dữ liệu.
    """
    connection = conn_or_session.connection() if hasattr(conn_or_session, "get_bind") else conn_or_session
    inspector = inspect(connection)
    is_sqlite = _is_sqlite(connection)
    existing_tables = set(inspector.get_table_names())

    if "workspace_single_sprites" in existing_tables:
        single_cols = {col["name"] for col in inspector.get_columns("workspace_single_sprites")}
        if "image_data" not in single_cols:
            blob_type = "BLOB NULL" if is_sqlite else "MEDIUMBLOB NULL"
            conn_or_session.execute(text(f"ALTER TABLE workspace_single_sprites ADD COLUMN image_data {blob_type};"))
            if {"processed_image_data", "raw_image_data"} & single_cols:
                has_proc = "processed_image_data" in single_cols
                has_raw = "raw_image_data" in single_cols
                source_expr = (
                    "COALESCE(processed_image_data, raw_image_data)"
                    if (has_proc and has_raw)
                    else ("processed_image_data" if has_proc else "raw_image_data")
                )
                conn_or_session.execute(text(f"UPDATE workspace_single_sprites SET image_data = {source_expr} WHERE image_data IS NULL;"))

        # Chỉ loại bỏ các cột ảnh dư thừa khi chắc chắn không còn dòng nào bị mất ảnh (image_data đã đầy đủ hoặc bảng trống)
        missing_image_count = conn_or_session.execute(
            text("SELECT COUNT(*) FROM workspace_single_sprites WHERE image_data IS NULL;")
        ).scalar() or 0
        if missing_image_count == 0:
            if not is_sqlite:
                conn_or_session.execute(text("ALTER TABLE workspace_single_sprites MODIFY COLUMN image_data MEDIUMBLOB NOT NULL;"))
            for legacy_col in ("raw_image_data", "processed_image_data"):
                if legacy_col in single_cols:
                    try:
                        conn_or_session.execute(text(f"ALTER TABLE workspace_single_sprites DROP COLUMN {legacy_col};"))
                    except Exception:
                        pass

    if "workspace_sheet_packs" in existing_tables:
        pack_cols = {col["name"] for col in inspector.get_columns("workspace_sheet_packs")}
        if "sheet_image_data" in pack_cols:
            # Bảo đảm an toàn: chỉ bỏ `sheet_image_data` nếu bảng chưa có dữ liệu hoặc mọi gói đều đã có frame con
            orphan_packs = conn_or_session.execute(text("""
                SELECT COUNT(*) FROM workspace_sheet_packs p
                WHERE NOT EXISTS (SELECT 1 FROM workspace_sheet_frames f WHERE f.pack_id = p.id);
            """)).scalar() or 0
            if orphan_packs == 0:
                try:
                    conn_or_session.execute(text("ALTER TABLE workspace_sheet_packs DROP COLUMN sheet_image_data;"))
                except Exception:
                    pass


def ensure_user_columns(conn_or_session):
    """
    Đảm bảo các cột thông tin cá nhân mở rộng tồn tại trong bảng 'users':
    - Họ, Tên đệm, Tên, Họ tên đầy đủ, và Ảnh đại diện (Avatar Base64/URL).

    @param conn_or_session Kết nối hoặc phiên làm việc CSDL MySQL.
    """
    user_cols = [
        ("last_name", "VARCHAR(50) NULL"),
        ("middle_name", "VARCHAR(50) NULL"),
        ("first_name", "VARCHAR(50) NULL"),
        ("full_name", "VARCHAR(150) NULL"),
        ("avatar_url", "LONGTEXT NULL"),
        # Tài khoản có sẵn tiếp tục dùng Local sau khi nâng cấp.
        ("ai_mode", "VARCHAR(10) NOT NULL DEFAULT 'local'")
    ]
    for col_name, col_type in user_cols:
        try:
            conn_or_session.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_type};"))
        except Exception:
            pass


def ensure_sprite_columns(conn_or_session):
    """
    Đảm bảo các cột mở rộng tồn tại trong bảng 'project_sprites':
    - Cột file_hash (VARCHAR(64) NULL): Mã băm SHA-256 của ảnh nhị phân để ngăn chặn lưu trùng lặp.
    - Cột folder_name (VARCHAR(150) NULL): Tên thư mục gom nhóm tài nguyên.
    - Cột is_sheet (BOOLEAN DEFAULT TRUE): Cờ đánh dấu đây là ảnh Sprite Sheet hoàn chỉnh.

    @param conn_or_session Kết nối hoặc phiên làm việc CSDL MySQL.
    """
    sprite_cols = [
        ("file_hash", "VARCHAR(64) NULL"),
        ("folder_name", "VARCHAR(150) NULL DEFAULT 'Mặc định'"),
        ("is_sheet", "BOOLEAN DEFAULT TRUE")
    ]
    for col_name, col_type in sprite_cols:
        try:
            conn_or_session.execute(text(f"ALTER TABLE project_sprites ADD COLUMN {col_name} {col_type};"))
        except Exception:
            pass
    # Tạo chỉ mục UNIQUE (project_id, file_hash) chống Race Condition và bảo đảm tính toàn vẹn dữ liệu
    try:
        conn_or_session.execute(text("CREATE UNIQUE INDEX uq_project_sprite_hash ON project_sprites (project_id, file_hash);"))
    except Exception:
        # Bỏ qua nếu ràng buộc UNIQUE hoặc chỉ mục đã tồn tại từ trước
        pass


def ensure_sprite_frame_columns(conn_or_session):
    """
    Đảm bảo các cột mở rộng tồn tại trong bảng 'sprite_frames':
    - Cột frame_name (VARCHAR(255) NULL): Tên tệp khung hình con.
    - Cột metadata (JSON NULL): Thông số kích thước và tọa độ ô cắt.
    - Cột project_id (INT NULL): Mã dự án liên kết.

    @param conn_or_session Kết nối hoặc phiên làm việc CSDL MySQL.
    """
    frame_cols = [
        ("frame_name", "VARCHAR(255) NULL"),
        ("metadata", "JSON NULL"),
        ("project_id", "INT NULL")
    ]
    for col_name, col_type in frame_cols:
        try:
            conn_or_session.execute(text(f"ALTER TABLE sprite_frames ADD COLUMN {col_name} {col_type};"))
        except Exception:
            pass


def _is_sqlite(conn_or_session) -> bool:
    """Kiểm tra kết nối hoặc phiên SQLAlchemy hiện tại đang dùng dialect SQLite hay không."""
    dialect = getattr(conn_or_session, "dialect", None)
    if dialect is None and hasattr(conn_or_session, "get_bind"):
        bind = conn_or_session.get_bind()
        dialect = getattr(bind, "dialect", None)
    return getattr(dialect, "name", "") == "sqlite"


def _bootstrap_sqlite_schema(conn) -> None:
    """Khởi tạo đầy đủ 14 bảng nghiệp vụ và chỉ mục theo chuẩn SQLite (chế độ Desktop)."""
    statements = (
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(100) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) NOT NULL DEFAULT 'user',
            last_name VARCHAR(50) NULL,
            middle_name VARCHAR(50) NULL,
            first_name VARCHAR(50) NULL,
            full_name VARCHAR(150) NULL,
            avatar_url TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(255) NOT NULL,
            normalized_name VARCHAR(255) NULL,
            user_id INTEGER NULL,
            owner_scope_id INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            api_provider VARCHAR(50) DEFAULT 'gemini',
            gemini_api_key TEXT NULL,
            openai_api_key TEXT NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS project_sprites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(255) NOT NULL,
            file_hash VARCHAR(64) NULL,
            folder_name VARCHAR(150) NULL DEFAULT 'Mặc định',
            is_sheet BOOLEAN DEFAULT 1,
            raw_image_data BLOB NULL,
            processed_image_data BLOB NULL,
            processing_metadata TEXT NULL,
            status VARCHAR(50) DEFAULT 'raw',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_project_folder ON project_sprites (project_id, folder_name);",
        """
        CREATE TABLE IF NOT EXISTS sprite_frames (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sprite_id INTEGER NOT NULL,
            project_id INTEGER NULL,
            frame_index INTEGER NOT NULL,
            frame_name VARCHAR(255) NULL,
            frame_image_data BLOB NOT NULL,
            metadata TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sprite_id) REFERENCES project_sprites(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_sprite_frames_sprite ON sprite_frames (sprite_id);",
        """
        CREATE TABLE IF NOT EXISTS testbed_maps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(255) NOT NULL,
            map_image_data BLOB NOT NULL,
            ground_y INTEGER DEFAULT 540,
            show_ground_line BOOLEAN DEFAULT 1,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_testbed_maps_project ON testbed_maps (project_id, is_active);",
        """
        CREATE TABLE IF NOT EXISTS testbed_characters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(255) NOT NULL,
            cell_width INTEGER DEFAULT 32,
            cell_height INTEGER DEFAULT 48,
            fps INTEGER DEFAULT 8,
            scale_ratio REAL DEFAULT 1.0,
            pos_x INTEGER DEFAULT 260,
            order_index INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_testbed_chars_project ON testbed_characters (project_id, order_index);",
        """
        CREATE TABLE IF NOT EXISTS testbed_character_frames (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            character_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            slot_key VARCHAR(64) NOT NULL,
            frame_image_data BLOB NOT NULL,
            direction VARCHAR(32) DEFAULT 'down',
            frame_index INTEGER DEFAULT 0,
            duration_ms INTEGER DEFAULT 125,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (character_id, slot_key),
            FOREIGN KEY (character_id) REFERENCES testbed_characters(id) ON DELETE CASCADE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS offline_chat_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title VARCHAR(120) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_offline_sessions_user_updated ON offline_chat_sessions (user_id, updated_at);",
        """
        CREATE TABLE IF NOT EXISTS offline_chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role VARCHAR(20) NOT NULL,
            content TEXT NOT NULL,
            sources_json TEXT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'completed',
            request_id VARCHAR(64) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (session_id, request_id, role),
            FOREIGN KEY (session_id) REFERENCES offline_chat_sessions(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_offline_msgs_session_id ON offline_chat_messages (session_id, id);",
        """
        CREATE TABLE IF NOT EXISTS project_ai_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(150) NOT NULL,
            normalized_name VARCHAR(150) NULL,
            reference_sprite_id INTEGER NULL,
            analysis_data TEXT NULL,
            prompt TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY (reference_sprite_id) REFERENCES project_sprites(id) ON DELETE SET NULL
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_project_ai_sessions_project_updated ON project_ai_sessions (project_id, updated_at);",
        """
        CREATE TABLE IF NOT EXISTS project_ai_session_sprites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            sprite_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (session_id, sprite_id),
            FOREIGN KEY (session_id) REFERENCES project_ai_sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (sprite_id) REFERENCES project_sprites(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_ai_session_sprites_sprite ON project_ai_session_sprites (sprite_id);",
        """
        CREATE TABLE IF NOT EXISTS workspace_single_sprites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(255) NOT NULL,
            file_hash VARCHAR(64) NULL,
            image_data BLOB NOT NULL,
            processing_metadata TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (project_id, file_hash),
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_ws_single_project ON workspace_single_sprites (project_id, id);",
        """
        CREATE TABLE IF NOT EXISTS workspace_sheet_packs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(255) NOT NULL,
            folder_name VARCHAR(150) NOT NULL DEFAULT 'Mặc định',
            file_hash VARCHAR(64) NULL,
            processing_metadata TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (project_id, file_hash),
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_ws_sheet_project_folder ON workspace_sheet_packs (project_id, folder_name);",
        """
        CREATE TABLE IF NOT EXISTS workspace_sheet_frames (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pack_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            frame_index INTEGER NOT NULL,
            frame_name VARCHAR(255) NULL,
            frame_image_data BLOB NOT NULL,
            metadata TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (pack_id) REFERENCES workspace_sheet_packs(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_ws_sheet_frames_pack ON workspace_sheet_frames (pack_id, frame_index);",
    )
    for sql in statements:
        conn.execute(text(sql))

    ensure_user_columns(conn)
    seed_development_users(conn)
    ensure_project_columns(conn)
    ensure_sprite_columns(conn)
    ensure_sprite_frame_columns(conn)
    ensure_ai_session_columns(conn)
    ensure_workspace_storage_columns(conn)


def bootstrap_schema(conn):
    """Tạo lược đồ trên kết nối và giao dịch do bên gọi sở hữu (tự nhận diện SQLite hoặc MySQL)."""
    if _is_sqlite(conn):
        _bootstrap_sqlite_schema(conn)
        return

    #  Tạo bảng users lưu tài khoản và phân quyền
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(100) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) NOT NULL DEFAULT 'user',
            last_name VARCHAR(50) NULL,
            middle_name VARCHAR(50) NULL,
            first_name VARCHAR(50) NULL,
            full_name VARCHAR(150) NULL,
            avatar_url LONGTEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tự động cập nhật cột nếu bảng users đã tạo từ trước
    ensure_user_columns(conn)

    seed_development_users(conn)

    #  Tạo bảng projects nếu chưa tồn tại
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS projects (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            user_id INT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            api_provider VARCHAR(50) DEFAULT 'gemini',
            gemini_api_key TEXT NULL,
            openai_api_key TEXT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Bổ sung các cột lưu API và user_id nếu bảng projects đã tồn tại từ các phiên bản cũ
    ensure_project_columns(conn)

    # Gán các dự án cũ chưa có user_id cho tài khoản Admin (id = 1)
    try:
        conn.execute(text("UPDATE projects SET user_id = 1 WHERE user_id IS NULL;"))
    except Exception:
        pass

   

    #  Tạo bảng project_sprites lưu kho ảnh gốc và ảnh đã chuẩn hóa của dự án
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS project_sprites (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            file_hash VARCHAR(64) NULL,
            folder_name VARCHAR(150) NULL DEFAULT 'Mặc định',
            is_sheet BOOLEAN DEFAULT TRUE,
            raw_image_data MEDIUMBLOB NULL,
            processed_image_data MEDIUMBLOB NULL,
            processing_metadata JSON NULL,
            status VARCHAR(50) DEFAULT 'raw',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_project_folder (project_id, folder_name),
            UNIQUE KEY uq_project_sprite_hash (project_id, file_hash),
            CONSTRAINT fk_sprite_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tự động kiểm tra và thêm các cột mở rộng nếu bảng project_sprites đã tạo trước đó
    ensure_sprite_columns(conn)

    #  Tạo bảng sprite_frames lưu các khung hình cắt rời từ Sprite Sheet
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS sprite_frames (
            id INT AUTO_INCREMENT PRIMARY KEY,
            sprite_id INT NOT NULL,
            project_id INT NULL,
            frame_index INT NOT NULL,
            frame_name VARCHAR(255) NULL,
            frame_image_data MEDIUMBLOB NOT NULL,
            metadata JSON NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_sprite_frames_sprite (sprite_id),
            CONSTRAINT fk_frame_sprite FOREIGN KEY (sprite_id) REFERENCES project_sprites(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tự động kiểm tra và thêm các cột mở rộng nếu bảng sprite_frames đã tạo trước đó
    ensure_sprite_frame_columns(conn)

    # Tạo bảng offline_chat_sessions lưu danh sách hội thoại Chatbot RAG Offline theo người dùng
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS offline_chat_sessions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            title VARCHAR(120) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_offline_sessions_user_updated (user_id, updated_at),
            CONSTRAINT fk_offline_session_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tạo bảng offline_chat_messages lưu từng lượt hỏi đáp, nguồn RAG và trạng thái sinh câu trả lời
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS offline_chat_messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            role VARCHAR(20) NOT NULL,
            content LONGTEXT NOT NULL,
            sources_json JSON NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'completed',
            request_id VARCHAR(64) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_offline_msgs_session_id (session_id, id),
            UNIQUE KEY uq_offline_msgs_session_req_role (session_id, request_id, role),
            CONSTRAINT fk_offline_msg_session FOREIGN KEY (session_id) REFERENCES offline_chat_sessions(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tạo các bảng phòng thử nghiệm Testbed nếu môi trường MySQL mới hoàn toàn
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS testbed_maps (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            map_image_data MEDIUMBLOB NOT NULL,
            ground_y INT DEFAULT 540,
            show_ground_line BOOLEAN DEFAULT TRUE,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_testbed_maps_project (project_id, is_active),
            CONSTRAINT fk_testbed_map_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS testbed_characters (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            cell_width INT DEFAULT 32,
            cell_height INT DEFAULT 48,
            fps INT DEFAULT 8,
            scale_ratio FLOAT DEFAULT 1.0,
            pos_x INT DEFAULT 260,
            order_index INT DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_testbed_chars_project (project_id, order_index),
            CONSTRAINT fk_testbed_char_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS testbed_character_frames (
            id INT AUTO_INCREMENT PRIMARY KEY,
            character_id INT NOT NULL,
            project_id INT NOT NULL,
            slot_key VARCHAR(64) NOT NULL,
            frame_image_data MEDIUMBLOB NOT NULL,
            direction VARCHAR(32) DEFAULT 'down',
            frame_index INT DEFAULT 0,
            duration_ms INT DEFAULT 125,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_testbed_char_slot (character_id, slot_key),
            CONSTRAINT fk_testbed_frame_char FOREIGN KEY (character_id) REFERENCES testbed_characters(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tạo bảng project_ai_sessions lưu các phiên phân tích & tạo ảnh AI theo dự án
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS project_ai_sessions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(150) NOT NULL,
            normalized_name VARCHAR(150) NULL,
            reference_sprite_id INT NULL,
            analysis_data JSON NULL,
            prompt TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_project_ai_sessions_project_updated (project_id, updated_at),
            UNIQUE KEY uq_ai_session_project_normalized_name (project_id, normalized_name),
            CONSTRAINT fk_ai_session_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            CONSTRAINT fk_ai_session_ref_sprite FOREIGN KEY (reference_sprite_id) REFERENCES project_sprites(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))
    ensure_ai_session_columns(conn)

    # Tạo bảng project_ai_session_sprites liên kết phiên AI với các ảnh kết quả trong kho project_sprites
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS project_ai_session_sprites (
            id INT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            sprite_id INT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_ai_session_sprite (session_id, sprite_id),
            INDEX idx_ai_session_sprites_sprite (sprite_id),
            CONSTRAINT fk_ai_session_sprite_session FOREIGN KEY (session_id) REFERENCES project_ai_sessions(id) ON DELETE CASCADE,
            CONSTRAINT fk_ai_session_sprite_item FOREIGN KEY (sprite_id) REFERENCES project_sprites(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tạo bảng workspace_single_sprites lưu trữ độc lập ảnh đơn từ Workspace (chỉ lưu ảnh hiện tại lúc bấm Lưu)
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS workspace_single_sprites (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            file_hash VARCHAR(64) NULL,
            image_data MEDIUMBLOB NOT NULL,
            processing_metadata JSON NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_ws_single_project (project_id, id),
            UNIQUE KEY uq_ws_single_project_hash (project_id, file_hash),
            CONSTRAINT fk_ws_single_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tạo bảng workspace_sheet_packs (thông tin quản lý bộ ảnh) và workspace_sheet_frames (từng frame rời)
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS workspace_sheet_packs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            folder_name VARCHAR(150) NOT NULL DEFAULT 'Mặc định',
            file_hash VARCHAR(64) NULL,
            processing_metadata JSON NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_ws_sheet_project_folder (project_id, folder_name),
            UNIQUE KEY uq_ws_sheet_project_hash (project_id, file_hash),
            CONSTRAINT fk_ws_sheet_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS workspace_sheet_frames (
            id INT AUTO_INCREMENT PRIMARY KEY,
            pack_id INT NOT NULL,
            project_id INT NOT NULL,
            frame_index INT NOT NULL,
            frame_name VARCHAR(255) NULL,
            frame_image_data MEDIUMBLOB NOT NULL,
            metadata JSON NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_ws_sheet_frames_pack (pack_id, frame_index),
            CONSTRAINT fk_ws_sheet_frame_pack FOREIGN KEY (pack_id) REFERENCES workspace_sheet_packs(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))
    ensure_workspace_storage_columns(conn)
