# 1. THƯ VIỆN NỀN TẢNG PYTHON
# Không cần thư viện nền tảng bổ sung.

# 2. THƯ VIỆN BÊN NGOÀI (Câu lệnh SQL)
from sqlalchemy import text

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
from backend.development_seed import seed_development_users

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
# Lược đồ hiện tại giữ nguyên chính sách di chuyển cột.

def ensure_project_columns(conn_or_session):
    """
    Đảm bảo các cột lưu cấu hình API Key tồn tại trong bảng 'projects'.
    Tự động thêm cột nếu bảng đã tồn tại từ trước mà chưa có các cột này.

    @param conn_or_session Kết nối (Connection) hoặc phiên (Session) CSDL MySQL.
    """
    columns_to_ensure = [
        ("api_provider", "VARCHAR(50) DEFAULT 'gemini'"),
        ("gemini_api_key", "TEXT NULL"),
        ("openai_api_key", "TEXT NULL"),
        ("openai_base_url", "VARCHAR(255) DEFAULT 'https://api.openai.com/v1'"),
        ("ai_enabled", "BOOLEAN DEFAULT TRUE"),
        ("vision_model", "VARCHAR(100) NULL"),
        ("image_gen_model", "VARCHAR(100) NULL"),
        ("chat_model", "VARCHAR(100) NULL"),
        ("user_id", "INT NULL")
    ]
    for col_name, col_type in columns_to_ensure:
        try:
            conn_or_session.execute(text(f"ALTER TABLE projects ADD COLUMN {col_name} {col_type};"))
        except Exception:
            # Bỏ qua nếu cột đã tồn tại (lỗi trùng tên cột 1060 trong MySQL)
            pass


def ensure_preset_columns(conn_or_session):
    """
    Đảm bảo các cột mở rộng tồn tại trong bảng 'project_character_presets'.
    Bổ sung cột frame_actions_data lưu ma trận chi tiết 15 frames hoạt họa.

    @param conn_or_session Kết nối hoặc phiên làm việc CSDL MySQL.
    """
    try:
        conn_or_session.execute(text("ALTER TABLE project_character_presets ADD COLUMN frame_actions_data JSON NULL;"))
    except Exception:
        pass

    # Ảnh tham chiếu gốc được giữ nguyên dưới dạng Data URL, bản ghi cũ nhận NULL.
    try:
        conn_or_session.execute(text("ALTER TABLE project_character_presets ADD COLUMN reference_image LONGTEXT NULL;"))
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
    try:
        conn_or_session.execute(text("CREATE INDEX idx_project_sprite_hash ON project_sprites (project_id, file_hash);"))
    except Exception:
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
    """Khởi tạo đầy đủ 10 bảng nghiệp vụ và chỉ mục theo chuẩn SQLite (chế độ Desktop)."""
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
            user_id INTEGER NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            api_provider VARCHAR(50) DEFAULT 'gemini',
            gemini_api_key TEXT NULL,
            openai_api_key TEXT NULL,
            openai_base_url VARCHAR(255) DEFAULT 'https://api.openai.com/v1',
            ai_enabled BOOLEAN DEFAULT 1,
            vision_model VARCHAR(100) NULL,
            image_gen_model VARCHAR(100) NULL,
            chat_model VARCHAR(100) NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS project_character_presets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name VARCHAR(255) NOT NULL,
            sprite_name VARCHAR(255) NULL,
            metrics_data TEXT NULL,
            profile_data TEXT NULL,
            frame_actions_data TEXT NULL,
            reference_image TEXT NULL,
            new_character_concept VARCHAR(255) NOT NULL,
            outfit_and_colors TEXT NULL,
            weapons_and_props TEXT NULL,
            stature_rule VARCHAR(100) NULL,
            target_direction VARCHAR(100) DEFAULT 'Front / Down view',
            positive_prompt TEXT NOT NULL,
            negative_prompt TEXT NOT NULL,
            technical_notes TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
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
            UNIQUE (project_id, file_hash),
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_project_folder ON project_sprites (project_id, folder_name);",
        "CREATE INDEX IF NOT EXISTS idx_project_sprite_hash ON project_sprites (project_id, file_hash);",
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
    )
    for sql in statements:
        conn.execute(text(sql))

    ensure_user_columns(conn)
    seed_development_users(conn)
    ensure_project_columns(conn)
    ensure_preset_columns(conn)
    ensure_sprite_columns(conn)
    ensure_sprite_frame_columns(conn)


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
            openai_api_key TEXT NULL,
            openai_base_url VARCHAR(255) DEFAULT 'https://api.openai.com/v1',
            ai_enabled BOOLEAN DEFAULT TRUE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Bổ sung các cột lưu API và user_id nếu bảng projects đã tồn tại từ các phiên bản cũ
    ensure_project_columns(conn)

    # Gán các dự án cũ chưa có user_id cho tài khoản Admin (id = 1)
    try:
        conn.execute(text("UPDATE projects SET user_id = 1 WHERE user_id IS NULL;"))
    except Exception:
        pass

   

    # Tạo bảng project_character_presets liên kết với projects(id)
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS project_character_presets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            sprite_name VARCHAR(255) NULL,
            metrics_data JSON NULL,
            profile_data JSON NULL,
            frame_actions_data JSON NULL,
            reference_image LONGTEXT NULL,
            new_character_concept VARCHAR(255) NOT NULL,
            outfit_and_colors TEXT NULL,
            weapons_and_props TEXT NULL,
            stature_rule VARCHAR(100) NULL,
            target_direction VARCHAR(100) DEFAULT 'Front / Down view',
            positive_prompt LONGTEXT NOT NULL,
            negative_prompt LONGTEXT NOT NULL,
            technical_notes TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_preset_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """))

    # Tự động kiểm tra và thêm cột frame_actions_data nếu bảng preset đã tạo trước đó
    ensure_preset_columns(conn)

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
