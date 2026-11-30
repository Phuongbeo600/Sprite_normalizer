"""
Module: backend.app_paths
Mục đích: Quản lý tập trung toàn bộ đường dẫn chương trình và đường dẫn dữ liệu người dùng.
Ai gọi nó: `backend.db`, `backend.main`, `backend.secret_storage`, `backend.services.local_ai_config`,
`backend.services.reference_image_assets`, `backend.services.offline_chat.rag.indexer`.
Tại sao tồn tại: Tách bạch thư mục chương trình (chỉ đọc, có thể ghi đè khi nâng cấp ứng dụng)
và thư mục dữ liệu người dùng (bền vững chứa DB SQLite, model AI, RAG index, cấu hình và logs),
tương thích đồng thời môi trường phát triển, Server/Docker và bản đóng gói PyInstaller.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống, JSON & Đường dẫn)
# ========================================================
# json: Đọc cấu hình đường dẫn tùy chọn (vd thư mục lưu model AI) từ config.json
import json
# os: Đọc biến môi trường định cấu hình chế độ chạy và ghi đè đường dẫn
import os
# pathlib: Thao tác đường dẫn đa nền tảng an toàn
from pathlib import Path
# sys: Phát hiện môi trường đóng gói PyInstaller (sys.frozen, sys._MEIPASS) và nền tảng HĐH
import sys
# typing: Khai báo kiểu từ điển cấu hình tùy chọn
from typing import Any, Dict

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# (Thuần thư viện chuẩn Python để có thể nạp ở giai đoạn khởi động sớm nhất)

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# (Không phụ thuộc module nội bộ để tránh vòng lặp import)

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ ĐƯỜNG DẪN (App Constants)
# ========================================================
APP_DATA_FOLDER_NAME = "SpriteNormalizer"
_TRUTHY_VALUES = {"1", "true", "yes", "on"}
_FALSY_VALUES = {"0", "false", "no", "off"}


def is_frozen_app() -> bool:
    """Kiểm tra ứng dụng đang chạy từ bản đóng gói PyInstaller hay mã nguồn Python."""
    return bool(getattr(sys, "frozen", False))


def is_desktop_mode() -> bool:
    """
    Xác định ứng dụng đang vận hành ở chế độ Desktop độc lập hay chế độ Dev/Server.
    Ưu tiên biến môi trường `APP_MODE` / `SPRITE_DESKTOP_MODE`, mặc định True khi đã đóng gói PyInstaller.
    """
    app_mode = os.getenv("APP_MODE", "").strip().lower()
    if app_mode == "desktop":
        return True
    if app_mode in {"server", "development", "dev", "production", "prod"}:
        return False

    desktop_flag = os.getenv("SPRITE_DESKTOP_MODE", "").strip().lower()
    if desktop_flag in _TRUTHY_VALUES:
        return True
    if desktop_flag in _FALSY_VALUES:
        return False

    return is_frozen_app()


def get_bundle_root() -> Path:
    """
    Trả về thư mục gốc chứa mã nguồn và tài nguyên tĩnh đi kèm bản phát hành (read-only).
    Trong PyInstaller trả về `sys._MEIPASS`; trong môi trường phát triển trả về gốc dự án.
    """
    if is_frozen_app():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def get_app_install_dir() -> Path:
    """
    Trả về thư mục cài đặt thực tế của tệp thực thi ứng dụng (chứa `tools/`, `frontend/dist/` khi đóng gói).
    """
    if is_frozen_app():
        return Path(sys.executable).resolve().parent
    return get_bundle_root()


def _default_os_user_data_dir() -> Path:
    """Xác định thư mục dữ liệu người dùng tiêu chuẩn theo hệ điều hành hiện tại."""
    if sys.platform == "win32":
        base = os.getenv("LOCALAPPDATA")
        root = Path(base) if base else (Path.home() / "AppData" / "Local")
        return root / APP_DATA_FOLDER_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DATA_FOLDER_NAME
    xdg = os.getenv("XDG_DATA_HOME")
    root = Path(xdg) if xdg else (Path.home() / ".local" / "share")
    return root / APP_DATA_FOLDER_NAME


def get_user_data_dir() -> Path:
    """
    Trả về thư mục dữ liệu người dùng bền vững (bảo toàn khi cập nhật phiên bản):
    - Ưu tiên `SPRITE_DATA_DIR` nếu được chỉ định tường minh.
    - Ở chế độ Desktop/Đóng gói: dùng `%LOCALAPPDATA%\\SpriteNormalizer` (Windows) hoặc chuẩn OS.
    - Ở chế độ Dev/Server: dùng thư mục gốc dự án để tương thích 100% với cấu trúc hiện có.
    """
    override = os.getenv("SPRITE_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if is_desktop_mode():
        return _default_os_user_data_dir()
    return get_bundle_root()


def get_config_file() -> Path:
    """Đường dẫn tệp cấu hình JSON cục bộ (`config.json`) trong thư mục dữ liệu người dùng."""
    return get_user_data_dir() / "config.json"


def load_user_config() -> Dict[str, Any]:
    """Đọc an toàn tệp `config.json` của người dùng; trả về từ điển rỗng nếu chưa tồn tại hoặc lỗi định dạng."""
    cfg_path = get_config_file()
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def get_env_file() -> Path:
    """Đường dẫn tệp `.env` ưu tiên trong thư mục dữ liệu người dùng, dự phòng về thư mục dự án."""
    user_env = get_user_data_dir() / ".env"
    if user_env.is_file() or is_desktop_mode():
        return user_env
    return get_bundle_root() / ".env"


def get_sqlite_db_path() -> Path:
    """Đường dẫn tệp cơ sở dữ liệu SQLite nhúng trong thư mục dữ liệu người dùng."""
    override = os.getenv("SPRITE_SQLITE_PATH", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return get_user_data_dir() / "sprite_normalizer.db"


def get_logs_dir() -> Path:
    """Thư mục lưu nhật ký vận hành ứng dụng."""
    return get_user_data_dir() / "logs"


def get_models_dir() -> Path:
    """
    Xác định thư mục lưu trữ các tệp model AI Local (GGUF):
    Ưu tiên `SPRITE_MODELS_DIR` -> `models_dir` trong `config.json` -> `<user_data_dir>/models`.
    """
    override = os.getenv("SPRITE_MODELS_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    custom_dir = load_user_config().get("models_dir")
    if isinstance(custom_dir, str) and custom_dir.strip():
        return Path(custom_dir.strip()).expanduser().resolve()
    return get_user_data_dir() / "models"


def resolve_model_path(dev_relative_path: str, desktop_filename: str, env_var: str = "") -> Path:
    """
    Phân giải đường dẫn tệp model GGUF tương thích cả chế độ Desktop lẫn cấu trúc dự án Dev hiện tại.
    Không di chuyển hoặc ghi đè các tệp model hiện có trong thư mục phát triển.

    @param {str} dev_relative_path Đường dẫn tương đối trong repo (vd `models/prompt_enhancer/promptenhancer-7b-Q4_K_M.gguf`).
    @param {str} desktop_filename Tên tệp chuẩn trong thư mục `models/` của người dùng.
    @param {str} env_var Tên biến môi trường cho phép ghi đè đường dẫn trực tiếp (nếu có).
    @returns {Path} Đường dẫn tệp model hiệu lực.
    """
    if env_var:
        explicit = os.getenv(env_var, "").strip()
        if explicit:
            return Path(explicit).expanduser().resolve()

    models_dir_candidate = get_models_dir() / desktop_filename
    dev_candidate = get_bundle_root() / dev_relative_path

    if is_desktop_mode():
        if models_dir_candidate.is_file():
            return models_dir_candidate
        if dev_candidate.is_file():
            return dev_candidate
        return models_dir_candidate

    # Chế độ phát triển: ưu tiên giữ đúng vị trí cũ trong repo nếu tồn tại, không làm gián đoạn dev
    if dev_candidate.is_file():
        return dev_candidate
    if models_dir_candidate.is_file():
        return models_dir_candidate
    return dev_candidate


def get_llama_server_exe() -> Path:
    """Đường dẫn tệp thực thi `llama-server` phục vụ chạy model GGUF cục bộ."""
    override = os.getenv("LLAMA_SERVER_EXE", "").strip()
    if override:
        return Path(override).expanduser().resolve()

    exe_name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    install_candidate = get_app_install_dir() / "tools" / "llama-cpp" / exe_name
    if install_candidate.is_file():
        return install_candidate
    return get_bundle_root() / "tools" / "llama-cpp" / exe_name


def get_frontend_dist_dir() -> Path:
    """Đường dẫn thư mục bản dựng tĩnh React (`frontend/dist`)."""
    bundle_dist = get_bundle_root() / "frontend" / "dist"
    if (bundle_dist / "index.html").is_file():
        return bundle_dist
    return get_app_install_dir() / "frontend" / "dist"


def get_reference_assets_dir() -> Path:
    """Đường dẫn thư mục chứa Ảnh tham chiếu số 2 cố định (Layout & Pose 3x5)."""
    candidates = (
        get_bundle_root() / "backend" / "assets" / "reference_image_2",
        get_app_install_dir() / "assets" / "reference_image_2",
        get_app_install_dir() / "backend" / "assets" / "reference_image_2",
    )
    for path in candidates:
        if path.is_dir():
            return path
    return candidates[0]


def get_knowledge_dir() -> Path:
    """Đường dẫn thư mục kho tri thức Markdown phục vụ Chatbot RAG Offline."""
    override = os.getenv("OFFLINE_RAG_KNOWLEDGE_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    bundle_docs = get_bundle_root() / "docs" / "knowledge"
    if bundle_docs.is_dir():
        return bundle_docs
    return get_app_install_dir() / "docs" / "knowledge"


def get_rag_index_dir() -> Path:
    """Đường dẫn thư mục lưu chỉ mục vector NPZ/JSON của RAG Offline (thuộc dữ liệu người dùng)."""
    override = os.getenv("OFFLINE_RAG_INDEX_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return get_user_data_dir() / "data" / "offline_rag_index"


def ensure_user_data_dirs() -> Path:
    """Tạo sẵn các thư mục dữ liệu người dùng cần thiết mà không ghi đè tệp hiện có."""
    user_dir = get_user_data_dir()
    for folder in (user_dir, get_logs_dir(), get_models_dir(), get_rag_index_dir()):
        folder.mkdir(parents=True, exist_ok=True)
    return user_dir
