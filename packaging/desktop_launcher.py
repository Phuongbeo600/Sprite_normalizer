"""
Module: packaging.desktop_launcher
Mục đích: Điểm khởi nhập (Entry Point) cho ứng dụng Desktop Sprite Normalizer đóng gói bằng PyInstaller.
Ai gọi nó: Tệp thực thi `SpriteNormalizer.exe` hoặc chạy thử trực tiếp bằng Python.
Tại sao tồn tại: Tự động chọn cổng localhost khả dụng, khởi chạy máy chủ FastAPI phục vụ Frontend
đã build, tự động mở trình duyệt mặc định và đảm bảo dọn dẹp sạch Backend cùng các tiến trình AI Local khi thoát.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống, Mạng, Tiến trình & Nhật ký)
# ========================================================
# argparse: Hỗ trợ cờ điều khiển dòng lệnh (vd `--no-browser`, `--port`)
import argparse
# atexit: Bảo đảm dọn dẹp tài nguyên AI Local ngay cả khi tiến trình kết thúc bình thường
import atexit
# ctypes: Đăng ký trình bắt sự kiện đóng cửa sổ Console trên Windows (CTRL_CLOSE_EVENT)
import ctypes
# logging: Ghi nhật ký vận hành ra tệp bền vững trong `%LOCALAPPDATA%\SpriteNormalizer\logs`
import logging
# multiprocessing: Kích hoạt freeze_support() bắt buộc cho bản đóng gói PyInstaller trên Windows
import multiprocessing
# os: Thiết lập biến môi trường chế độ Desktop trước khi nạp các module backend
import os
# signal: Bắt tín hiệu ngắt Ctrl+C (SIGINT) và tín hiệu dừng hệ thống (SIGTERM)
import signal
# socket: Dò tìm cổng TCP khả dụng trên giao diện loopback 127.0.0.1
import socket
# sys: Truy cập thông số hệ điều hành và luồng chuẩn
import sys
# threading: Chạy luồng phụ thăm dò `/health` để mở trình duyệt đúng thời điểm sẵn sàng
import threading
# time: Điều nhịp chu kỳ thăm dò `/health`
import time
# urllib.request: Gửi yêu cầu HTTP GET nhẹ kiểm tra điểm `/health` mà không phụ thuộc thêm thư viện ngoài
import urllib.error
import urllib.request
# webbrowser: Mở giao diện ứng dụng trên trình duyệt mặc định của người dùng
import webbrowser
# pathlib: Xác định gốc dự án khi chạy thử từ mã nguồn
from pathlib import Path
# typing: Khai báo kiểu dữ liệu cho các hàm tiện ích
from typing import Optional

# Bảo đảm có thể import `backend.*` khi chạy trực tiếp từ mã nguồn chưa đóng gói
if not getattr(sys, "frozen", False):
    _PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
    if _PROJECT_ROOT not in sys.path:
        sys.path.insert(0, _PROJECT_ROOT)

# Khóa cứng chế độ Desktop và chỉ lắng nghe cục bộ trước khi nạp `backend.main`
os.environ.setdefault("APP_MODE", "desktop")
os.environ.setdefault("SPRITE_DESKTOP_MODE", "1")
os.environ.setdefault("UVICORN_HOST", "127.0.0.1")

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# uvicorn: Máy chủ ASGI chạy nhúng FastAPI trong cùng tiến trình Desktop
import uvicorn

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Đường dẫn & Ứng dụng FastAPI)
# ========================================================
# app_paths: Tạo và truy xuất thư mục dữ liệu bền vững, logs và bản dựng frontend
from backend.app_paths import (
    ensure_user_data_dirs,
    get_frontend_dist_dir,
    get_logs_dir,
    get_sqlite_db_path,
    get_user_data_dir,
)
# AiRuntimeManager: Đóng toàn bộ tiến trình llama-server AI Local đang chạy khi thoát
from backend.services.ai_runtime_manager import AiRuntimeManager

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ LAUNCHER (Desktop Constants)
# ========================================================
APP_TITLE = "Sprite Normalizer & AI Studio (Desktop)"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PREFERRED_PORT = 8000
MAX_PORT_SCAN_OFFSET = 50
HEALTH_POLL_TIMEOUT_SECONDS = 30.0
HEALTH_POLL_INTERVAL_SECONDS = 0.25

logger = logging.getLogger("sprite_desktop_launcher")
_shutdown_lock = threading.Lock()
_shutdown_completed = False
_win_console_handler_ref = None  # Giữ tham chiếu callback tránh bị GC thu hồi trên Windows


def configure_console_utf8() -> None:
    """Bảo đảm stdout/stderr xuất tiếng Việt UTF-8 an toàn trên mọi cấu hình Console Windows."""
    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def configure_desktop_logging() -> Path:
    """
    Khởi tạo bộ ghi nhật ký cho phiên chạy Desktop vào `<user_data_dir>/logs/desktop.log`.

    @returns {Path} Đường dẫn tệp nhật ký đang ghi.
    """
    ensure_user_data_dirs()
    log_path = get_logs_dir() / "desktop.log"
    handlers = [logging.FileHandler(log_path, encoding="utf-8")]
    if sys.stdout is not None:
        handlers.append(logging.StreamHandler(sys.stdout))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )
    return log_path


def _is_port_available(host: str, port: int) -> bool:
    """Kiểm tra một cổng TCP trên máy cục bộ có thể bind ngay lập tức hay không."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def find_available_port(
    host: str = DEFAULT_HOST,
    preferred_port: int = DEFAULT_PREFERRED_PORT,
) -> int:
    """
    Tìm cổng localhost khả dụng: ưu tiên cổng chỉ định, quét tiếp 50 cổng kế cận,
    sau cùng xin hệ điều hành cấp phát cổng động (ephemeral port).

    @param {str} host Địa chỉ loopback lắng nghe (mặc định 127.0.0.1).
    @param {int} preferred_port Cổng ưu tiên thử trước.
    @returns {int} Số hiệu cổng khả dụng.
    """
    for candidate in range(preferred_port, preferred_port + MAX_PORT_SCAN_OFFSET + 1):
        if _is_port_available(host, candidate):
            return candidate

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _wait_and_open_browser(
    url: str,
    health_url: str,
    stop_event: threading.Event,
    timeout_seconds: float = HEALTH_POLL_TIMEOUT_SECONDS,
) -> None:
    """
    Chờ máy chủ FastAPI phản hồi HTTP 200 tại `/health` rồi tự động mở trình duyệt mặc định.

    @param {str} url Địa chỉ giao diện ứng dụng sẽ mở.
    @param {str} health_url Địa chỉ endpoint kiểm tra sức khỏe `/health`.
    @param {threading.Event} stop_event Cờ báo dừng nếu ứng dụng đóng trước khi kịp mở trình duyệt.
    @param {float} timeout_seconds Thời gian chờ tối đa tính bằng giây.
    """
    deadline = time.monotonic() + timeout_seconds
    while not stop_event.is_set() and time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    logger.info("Máy chủ đã sẵn sàng tại %s — đang mở trình duyệt mặc định.", url)
                    webbrowser.open(url, new=1)
                    return
        except (urllib.error.URLError, OSError):
            pass
        stop_event.wait(HEALTH_POLL_INTERVAL_SECONDS)

    if not stop_event.is_set():
        logger.warning("Hết thời gian chờ /health, không tự động mở trình duyệt (%s).", url)


def _cleanup_runtime_resources() -> None:
    """Giải phóng toàn bộ tiến trình AI Local (llama-server) đúng một lần duy nhất."""
    global _shutdown_completed
    with _shutdown_lock:
        if _shutdown_completed:
            return
        _shutdown_completed = True
    try:
        logger.info("Đang giải phóng các tiến trình AI Local...")
        AiRuntimeManager.shutdown_all()
        logger.info("Đã giải phóng xong toàn bộ tài nguyên AI Local.")
    except Exception as err:
        logger.warning("Cảnh báo khi dọn dẹp AI Local: %s", err)


def _register_shutdown_handlers(
    server: uvicorn.Server,
    stop_event: threading.Event,
) -> None:
    """
    Đăng ký các cơ chế bắt sự kiện tắt máy chủ an toàn cho cả tín hiệu POSIX lẫn sự kiện đóng cửa sổ Windows.
    """
    def _trigger_shutdown(reason: str) -> None:
        logger.info("Nhận yêu cầu dừng ứng dụng (%s)...", reason)
        stop_event.set()
        server.should_exit = True
        _cleanup_runtime_resources()

    def _signal_handler(signum, _frame):
        _trigger_shutdown(f"signal={signum}")

    signal.signal(signal.SIGINT, _signal_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _signal_handler)

    if sys.platform == "win32":
        global _win_console_handler_ref
        handler_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_ulong)

        def _console_ctrl_handler(ctrl_type: int) -> bool:
            # 0=CTRL_C, 1=CTRL_BREAK, 2=CTRL_CLOSE, 5=CTRL_LOGOFF, 6=CTRL_SHUTDOWN
            if ctrl_type in (0, 1, 2, 5, 6):
                _trigger_shutdown(f"win_ctrl={ctrl_type}")
                return True
            return False

        _win_console_handler_ref = handler_type(_console_ctrl_handler)
        try:
            ctypes.windll.kernel32.SetConsoleCtrlHandler(_win_console_handler_ref, True)
            ctypes.windll.kernel32.SetConsoleTitleW(APP_TITLE)
        except Exception:
            pass

    atexit.register(_cleanup_runtime_resources)


def parse_args(argv: Optional[list] = None) -> argparse.Namespace:
    """Phân tích tham số dòng lệnh tùy chọn cho Desktop Launcher."""
    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("UVICORN_PORT", str(DEFAULT_PREFERRED_PORT))),
        help="Cổng ưu tiên trên localhost (tự đổi sang cổng trống nếu đang bận).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        default=os.getenv("SPRITE_NO_BROWSER", "").strip().lower() in {"1", "true", "yes"},
        help="Không tự động mở trình duyệt mặc định khi khởi động.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list] = None) -> int:
    """Khởi chạy hoàn chỉnh ứng dụng Desktop Sprite Normalizer."""
    multiprocessing.freeze_support()
    configure_console_utf8()
    args = parse_args(argv)
    log_path = configure_desktop_logging()

    host = DEFAULT_HOST
    port = find_available_port(host=host, preferred_port=args.port)
    os.environ["UVICORN_PORT"] = str(port)
    url = f"http://{host}:{port}"
    health_url = f"{url}/health"

    # Nạp ứng dụng FastAPI sau khi đã thiết lập đầy đủ môi trường Desktop và đường dẫn dữ liệu
    from backend.main import app as fastapi_app

    frontend_dist = get_frontend_dist_dir()
    if not (frontend_dist / "index.html").is_file():
        logger.warning("Không tìm thấy giao diện Frontend đã build tại %s", frontend_dist)

    print("=" * 64)
    print(f"  {APP_TITLE}")
    print(f"  Giao diện Web : {url}")
    print(f"  Dữ liệu cục bộ: {get_user_data_dir()}")
    print(f"  CSDL SQLite   : {get_sqlite_db_path()}")
    print(f"  Nhật ký chạy  : {log_path}")
    print("  Nhấn Ctrl+C hoặc đóng cửa sổ này để thoát ứng dụng an toàn.")
    print("=" * 64)

    config = uvicorn.Config(
        app=fastapi_app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
        timeout_keep_alive=10,
        timeout_graceful_shutdown=10,
    )
    server = uvicorn.Server(config)
    stop_event = threading.Event()
    _register_shutdown_handlers(server, stop_event)

    if not args.no_browser:
        browser_thread = threading.Thread(
            target=_wait_and_open_browser,
            args=(url, health_url, stop_event),
            name="desktop-open-browser",
            daemon=True,
        )
        browser_thread.start()

    try:
        server.run()
    finally:
        stop_event.set()
        _cleanup_runtime_resources()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
