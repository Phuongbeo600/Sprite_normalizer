"""
Module: backend.app_paths
Mục đích: Quản lý tập trung đường dẫn dữ liệu, cấu hình, model AI Local, RAG index và tài nguyên tĩnh cho hệ thống Web.
Ai gọi nó: `backend.db`, `backend.main`, `backend.secret_storage`, `backend.services.local_ai_config`,
`backend.services.model_manager_service`, `backend.services.reference_image_assets`, `backend.services.offline_chat.rag.indexer`.
Tại sao tồn tại: Tránh hardcode đường dẫn rải rác trong mã nguồn và hỗ trợ người dùng cấu hình thư mục lưu model qua `config.json` hoặc biến môi trường.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống, JSON & Đường dẫn)
# ========================================================
# json: Đọc và ghi cấu hình đường dẫn tùy chọn (vd thư mục lưu model AI) trong config.json
import json
# os: Đọc biến môi trường ghi đè đường dẫn khi triển khai Web/Server
import os
# pathlib: Thao tác đường dẫn đa nền tảng an toàn
from pathlib import Path
# sys: Nhận diện tên tệp thực thi theo hệ điều hành (Windows/Linux/macOS)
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
# (Các đường dẫn được phân giải tương đối theo gốc dự án hoặc biến môi trường)


def get_bundle_root() -> Path:
    """Trả về thư mục gốc của kho mã nguồn dự án."""
    return Path(__file__).resolve().parents[1]


def get_user_data_dir() -> Path:
    """
    Trả về thư mục dữ liệu ứng dụng:
    - Ưu tiên `SPRITE_DATA_DIR` nếu được chỉ định tường minh (hữu ích cho Docker volume hoặc test).
    - Mặc định sử dụng thư mục gốc dự án.
    """
    override = os.getenv("SPRITE_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return get_bundle_root()


def get_config_file() -> Path:
    """Đường dẫn tệp cấu hình JSON cục bộ (`config.json`)."""
    return get_user_data_dir() / "config.json"


def load_user_config() -> Dict[str, Any]:
    """Đọc an toàn tệp `config.json`; trả về từ điển rỗng nếu chưa tồn tại hoặc lỗi định dạng."""
    cfg_path = get_config_file()
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_user_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Cập nhật nguyên tử (atomic write) tệp `config.json` mà không làm mất các khóa khác.

    @param {Dict[str, Any]} updates Các khóa cấu hình cần ghi mới hoặc cập nhật.
    @returns {Dict[str, Any]} Toàn bộ nội dung cấu hình sau khi đã lưu.
    """
    cfg_path = get_config_file()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    merged = load_user_config()
    merged.update(updates)
    tmp_path = cfg_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(cfg_path)
    return merged


def get_models_manifest_path() -> Path:
    """Đường dẫn tệp khai báo danh sách model AI Local (`backend/config/models_manifest.json`)."""
    return get_bundle_root() / "backend" / "config" / "models_manifest.json"


def get_env_file() -> Path:
    """Đường dẫn tệp `.env` ưu tiên trong thư mục dữ liệu, dự phòng về thư mục gốc dự án."""
    user_env = get_user_data_dir() / ".env"
    if user_env.is_file():
        return user_env
    return get_bundle_root() / ".env"


def get_sqlite_db_path() -> Path:
    """Đường dẫn tệp cơ sở dữ liệu SQLite (khi bật `SPRITE_DB_BACKEND=sqlite`)."""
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
    Phân giải đường dẫn tệp model GGUF:
    Ưu tiên biến môi trường -> cấu trúc thư mục con trong `get_models_dir()` -> vị trí chuẩn trong dự án -> tệp phẳng trong `get_models_dir()`.

    @param {str} dev_relative_path Đường dẫn tương đối trong repo (vd `models/prompt_enhancer/promptenhancer-7b-Q4_K_M.gguf`).
    @param {str} desktop_filename Tên tệp chuẩn trong thư mục `models/`.
    @param {str} env_var Tên biến môi trường cho phép ghi đè đường dẫn trực tiếp (nếu có).
    @returns {Path} Đường dẫn tệp model hiệu lực.
    """
    if env_var:
        explicit = os.getenv(env_var, "").strip()
        if explicit:
            return Path(explicit).expanduser().resolve()

    models_dir = get_models_dir()
    normalized_rel = dev_relative_path.replace("\\", "/").lstrip("/")
    subpath = normalized_rel[len("models/"):] if normalized_rel.startswith("models/") else normalized_rel

    candidates = (
        models_dir / subpath if subpath else models_dir / desktop_filename,
        get_bundle_root() / dev_relative_path,
        models_dir / desktop_filename,
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def get_llama_server_exe() -> Path:
    """Đường dẫn tệp thực thi `llama-server` phục vụ chạy model GGUF cục bộ."""
    override = os.getenv("LLAMA_SERVER_EXE", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    exe_name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    return get_bundle_root() / "tools" / "llama-cpp" / exe_name


def get_frontend_dist_dir() -> Path:
    """Đường dẫn thư mục bản dựng tĩnh React (`frontend/dist`)."""
    return get_bundle_root() / "frontend" / "dist"


def get_reference_assets_dir() -> Path:
    """Đường dẫn thư mục chứa Ảnh tham chiếu số 2 cố định (Layout & Pose 3x5)."""
    return get_bundle_root() / "backend" / "assets" / "reference_image_2"


def get_knowledge_dir() -> Path:
    """Đường dẫn thư mục kho tri thức Markdown phục vụ Chatbot RAG Offline."""
    override = os.getenv("OFFLINE_RAG_KNOWLEDGE_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return get_bundle_root() / "docs" / "knowledge"


def get_rag_index_dir() -> Path:
    """Đường dẫn thư mục lưu chỉ mục vector NPZ/JSON của RAG Offline."""
    override = os.getenv("OFFLINE_RAG_INDEX_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return get_user_data_dir() / "data" / "offline_rag_index"


def ensure_user_data_dirs() -> Path:
    """Tạo sẵn các thư mục dữ liệu cần thiết mà không ghi đè tệp hiện có."""
    user_dir = get_user_data_dir()
    for folder in (user_dir, get_logs_dir(), get_models_dir(), get_rag_index_dir()):
        folder.mkdir(parents=True, exist_ok=True)
    return user_dir
