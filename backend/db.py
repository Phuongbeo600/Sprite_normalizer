# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống & Đường dẫn)
# ========================================================
# os: Đọc biến môi trường hệ thống từ file .env
import os
# pathlib: Định vị chính xác đường dẫn file cấu hình .env ở thư mục gốc
from pathlib import Path
# typing: Khai báo kiểu cho URL kết nối CSDL
from typing import Any

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# dotenv: Nạp biến môi trường từ file .env vào os.environ
from dotenv import load_dotenv
# sqlalchemy: Tạo URL kết nối, quản lý engine MySQL/SQLite, lắng nghe sự kiện PRAGMA và thực thi SQL an toàn
from sqlalchemy import URL, create_engine, event
# sessionmaker: Tạo phiên làm việc (Session) thực hiện truy vấn an toàn
from sqlalchemy.orm import sessionmaker

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# app_paths: Phân giải đường dẫn tệp .env, tệp SQLite và nhận diện chế độ Desktop
from backend.app_paths import get_env_file, get_sqlite_db_path, is_desktop_mode
# db_schema: Sở hữu lược đồ và giữ các hàm di chuyển cột được tái xuất.
from backend.db_schema import (
    bootstrap_schema, ensure_project_columns, ensure_preset_columns, ensure_user_columns,
    ensure_sprite_columns, ensure_sprite_frame_columns,
)

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)

# Nạp file cấu hình .env từ thư mục dữ liệu người dùng hoặc thư mục gốc dự án
env_path = get_env_file()
load_dotenv(dotenv_path=env_path)

# Các biến môi trường nhận diện hệ thống đã cấu hình máy chủ MySQL tường minh
_MYSQL_ENV_KEYS = (
    "SPRITE_DB_HOST",
    "SPRITE_DB_USER",
    "SPRITE_DB_PASSWORD",
    "SPRITE_DB_NAME",
    "MYSQLHOST",
    "MYSQLUSER",
    "MYSQLDATABASE",
)


def _has_explicit_mysql_config() -> bool:
    """Kiểm tra người dùng hoặc máy chủ đã khai báo tường minh thông số kết nối MySQL hay chưa."""
    return any(bool(os.getenv(key, "").strip()) for key in _MYSQL_ENV_KEYS)


def resolve_database_url() -> Any:
    """
    Xác định URL kết nối CSDL theo môi trường vận hành:
    - Ưu tiên `MYSQL_URL` / `DATABASE_URL` nếu được truyền tường minh (hỗ trợ cả MySQL và SQLite).
    - Hỗ trợ chọn trực tiếp qua `SPRITE_DB_BACKEND=sqlite|mysql`.
    - Ở chế độ Desktop không cấu hình MySQL: tự động dùng SQLite nhúng trong thư mục dữ liệu người dùng.
    - Ở chế độ Dev/Server: giữ nguyên mặc định MySQL như hiện tại.
    """
    # Hỗ trợ tự động các biến môi trường của Railway (MYSQL_URL, DATABASE_URL hoặc MYSQLHOST, MYSQLUSER...)
    raw_db_url = (os.getenv("MYSQL_URL") or os.getenv("DATABASE_URL") or "").strip()
    if raw_db_url:
        if raw_db_url.lower().startswith("sqlite"):
            return raw_db_url
        # Chuẩn hóa tiền tố giao thức cho SQLAlchemy pymysql (mysql:// -> mysql+pymysql://)
        if raw_db_url.startswith("mysql://"):
            raw_db_url = raw_db_url.replace("mysql://", "mysql+pymysql://", 1)
        # Bảo đảm charset utf8mb4 hỗ trợ tiếng Việt
        if "charset=" not in raw_db_url:
            sep = "&" if "?" in raw_db_url else "?"
            raw_db_url = f"{raw_db_url}{sep}charset=utf8mb4"
        return raw_db_url

    backend_choice = os.getenv("SPRITE_DB_BACKEND", "").strip().lower()
    use_sqlite = backend_choice == "sqlite" or (
        backend_choice != "mysql" and is_desktop_mode() and not _has_explicit_mysql_config()
    )
    if use_sqlite:
        sqlite_path = get_sqlite_db_path()
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{sqlite_path.as_posix()}"

    # Tra cứu các biến môi trường chuẩn của dự án hoặc biến môi trường riêng lẻ của Railway
    db_user = os.getenv("SPRITE_DB_USER") or os.getenv("MYSQLUSER") or "sprite_app" #Lấy ten tài khoản từ env, nếu không có mặc định để sprite_app
    db_password = os.getenv("SPRITE_DB_PASSWORD") or os.getenv("MYSQLPASSWORD") or ""
    db_host = os.getenv("SPRITE_DB_HOST") or os.getenv("MYSQLHOST") or "127.0.0.1"
    db_port = int(os.getenv("SPRITE_DB_PORT") or os.getenv("MYSQLPORT") or 3306)
    db_name = os.getenv("SPRITE_DB_NAME") or os.getenv("MYSQLDATABASE") or "sprite_normalizer"

    # Tạo địa chỉ URL kết nối CSDL MySQL với mã hóa utf8mb4 hỗ trợ tiếng Việt đầy đủ
    return URL.create(
        drivername="mysql+pymysql",
        username=db_user,
        password=db_password,
        host=db_host,
        port=db_port,
        database=db_name,
        query={"charset": "utf8mb4"}, # Dùng bảng mã tiếng việt
    )


def create_db_engine(db_url: Any):
    """Khởi tạo SQLAlchemy Engine tối ưu riêng cho từng hệ quản trị (SQLite WAL + FK hoặc MySQL Pool)."""
    is_sqlite = "sqlite" in str(db_url).lower()
    if is_sqlite:
        eng = create_engine(
            db_url,
            connect_args={"check_same_thread": False, "timeout": 30},
            pool_pre_ping=True,
        )

        @event.listens_for(eng, "connect")
        def _configure_sqlite_connection(dbapi_conn, _connection_record):
            """Bật ràng buộc khóa ngoại ON DELETE CASCADE và chế độ WAL cho SQLite đa luồng."""
            cursor = dbapi_conn.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys = ON;")
                if ":memory:" not in str(db_url).lower():
                    cursor.execute("PRAGMA journal_mode = WAL;")
                    cursor.execute("PRAGMA synchronous = NORMAL;")
            finally:
                cursor.close()

        return eng

    return create_engine(
        db_url,
        pool_pre_ping=True,       # Tự động kiểm tra tính sống còn của kết nối trước khi checkout
        pool_recycle=DB_POOL_RECYCLE,
        pool_size=DB_POOL_SIZE,
        max_overflow=DB_MAX_OVERFLOW,
        pool_timeout=DB_POOL_TIMEOUT,
    )


# Cấu hình các tham số Hồ kết nối (Connection Pool) tập trung, tối ưu cho môi trường đa tiến trình Multi-Worker
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))           # Duy trì sẵn 10 kết nối thường trực cho mỗi Worker
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "10"))     # Cho phép mở rộng thêm tối đa 10 kết nối khi đột biến tải
DB_POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))     # Thời gian chờ tối đa 30 giây trước khi báo lỗi nghẽn Pool
DB_POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "280"))    # Tái tạo kết nối trước 300 giây chống lỗi 'MySQL server has gone away'

database_url = resolve_database_url()
engine = create_db_engine(database_url) # Tạo engine kết nối CSDL với code python, pool_pre_ping là nếu không dùng Myspl sẽ tự động đóng
SessionLocal = sessionmaker(bind=engine) # Đối tượng , phiển dùng riêng cho từng chức năng



def init_db():
    """
    Khởi tạo và tự động cập nhật cấu trúc các bảng trong cơ sở dữ liệu MySQL:
    1. Bảng users: Quản lý tài khoản đăng nhập (Admin tối cao và Người dùng thường, Họ tên, Gmail, Avatar).
    2. Bảng projects: Mở rộng các cột lưu API Key, AI enabled và user_id sở hữu.
    3. Bảng project_character_presets: Lưu trữ lịch sử chỉ số giải phẫu pixel, prompt và ma trận 15 frame.
    4. Bảng project_sprites: Lưu trữ kho ảnh sprite gốc và đã chuẩn hóa, băm SHA-256 chống trùng.
    """
    try:
        with engine.begin() as conn:
            bootstrap_schema(conn)
    except Exception as e:
        # Ghi log cảnh báo an toàn tránh lỗi Unicode trên console Windows
        try:
            print(f"[CẢNH BÁO CSDL]: Khởi tạo bảng MySQL: {e}")
        except Exception:
            pass


def get_db():
    """
    Cung cấp một phiên làm việc (Session) MySQL cho API và tự động đóng phiên khi yêu cầu kết thúc.
    Tự động hoàn trả kết nối về Connection Pool và rollback nếu có ngoại lệ chưa xử lý.
    
    @yields {Session} Phiên làm việc cơ sở dữ liệu.
    """
    session = SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()



