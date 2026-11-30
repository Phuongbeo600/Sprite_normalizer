"""
Module: backend.secret_storage
Mục đích: Bảo vệ khóa bí mật cục bộ (API Key, JWT Secret) bằng Windows DPAPI và tự sinh JWT Secret an toàn.
Ai gọi nó: `backend.core.security` và `backend.repositories.project_repository`.
Tại sao tồn tại: Đảm bảo API Key lưu trên máy người dùng không lộ dạng plaintext trong SQLite và
mỗi máy cài ứng dụng sở hữu một khóa ký JWT ngẫu nhiên 256-bit độc lập, không cần cài thư viện mã hóa ngoài.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Mã hóa OS, Base64, Hệ thống & Logging)
# ========================================================
# base64, binascii: Mã hóa/giải mã dữ liệu nhị phân DPAPI thành chuỗi ASCII an toàn lưu trong cột TEXT
import base64
import binascii
# ctypes: Gọi trực tiếp hàm CryptProtectData/CryptUnprotectData của Windows DPAPI (không cần thư viện ngoài)
import ctypes
from ctypes import wintypes
# logging: Ghi cảnh báo khi giải mã thất bại (vd: DB được sao chép sang máy khác)
import logging
# os, secrets, sys: Đọc biến môi trường, sinh khóa ngẫu nhiên mật mã học và kiểm tra HĐH
import os
from pathlib import Path
import secrets
import sys
# typing: Khai báo kiểu giá trị tùy chọn
from typing import Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# (Thuần thư viện chuẩn Python và API sẵn có của hệ điều hành Windows)

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Quản lý đường dẫn)
# ========================================================
# app_paths: Xác định chế độ Desktop và thư mục dữ liệu người dùng để lưu khóa JWT
from backend.app_paths import get_user_data_dir, is_desktop_mode

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ MÃ HÓA (Constants)
# ========================================================
logger = logging.getLogger(__name__)

# Tiền tố nhận diện chuỗi đã được mã hóa bằng Windows DPAPI
DPAPI_PREFIX = "dpapi:v1:"
# Cờ tắt hộp thoại UI của Windows DPAPI khi chạy trong tiến trình nền
_CRYPTPROTECT_UI_FORBIDDEN = 0x01
# Tên tệp lưu khóa ký JWT tự sinh trong thư mục dữ liệu người dùng
_JWT_SECRET_FILENAME = ".jwt_secret"
_TRUTHY_VALUES = {"1", "true", "yes", "on"}
_FALSY_VALUES = {"0", "false", "no", "off"}


class _DATA_BLOB(ctypes.Structure):
    """Cấu trúc DATA_BLOB chuẩn của Windows CryptoAPI cho CryptProtectData/CryptUnprotectData."""

    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def is_dpapi_available() -> bool:
    """Kiểm tra hệ điều hành hiện tại có hỗ trợ Windows DPAPI hay không."""
    return sys.platform == "win32"


def should_encrypt_local_secrets() -> bool:
    """
    Xác định có bật mã hóa API Key cục bộ bằng Windows DPAPI hay không:
    - Tôn trọng biến môi trường `SPRITE_ENCRYPT_SECRETS` nếu được cấu hình rõ.
    - Mặc định bật khi chạy chế độ Desktop trên Windows; tắt ở chế độ Dev/Server để không xáo trộn CSDL dev.
    """
    flag = os.getenv("SPRITE_ENCRYPT_SECRETS", "").strip().lower()
    if flag in _FALSY_VALUES:
        return False
    if flag in _TRUTHY_VALUES:
        return is_dpapi_available()
    return is_dpapi_available() and is_desktop_mode()


def _dpapi_encrypt_bytes(raw_bytes: bytes) -> bytes:
    """Mã hóa mảng byte gắn với tài khoản người dùng Windows hiện tại thông qua CryptProtectData."""
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL

    buf = ctypes.create_string_buffer(raw_bytes, len(raw_bytes))
    blob_in = _DATA_BLOB(len(raw_bytes), buf)
    blob_out = _DATA_BLOB()

    if not crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        "SpriteNormalizerSecret",
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    ):
        raise ctypes.WinError()

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_decrypt_bytes(encrypted_bytes: bytes) -> bytes:
    """Giải mã mảng byte đã bảo vệ bằng Windows DPAPI cho tài khoản Windows hiện tại."""
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL

    buf = ctypes.create_string_buffer(encrypted_bytes, len(encrypted_bytes))
    blob_in = _DATA_BLOB(len(encrypted_bytes), buf)
    blob_out = _DATA_BLOB()

    if not crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    ):
        raise ctypes.WinError()

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def protect_secret(plaintext: Optional[str], force_dpapi: bool = False) -> Optional[str]:
    """
    Bảo vệ chuỗi bí mật (API Key) trước khi lưu xuống CSDL cục bộ.
    Trả về chuỗi gắn tiền tố `dpapi:v1:` nếu bật DPAPI trên Windows, ngược lại giữ nguyên an toàn.

    @param {Optional[str]} plaintext Chuỗi bí mật dạng rõ (hoặc đã mã hóa sẵn).
    @param {bool} force_dpapi Ép sử dụng DPAPI (dùng cho khóa hệ thống hoặc kiểm thử trên Windows).
    @returns {Optional[str]} Chuỗi đã bảo vệ hoặc None nếu chuỗi rỗng.
    """
    if plaintext is None:
        return None
    cleaned = plaintext.strip()
    if not cleaned:
        return None
    if cleaned.startswith(DPAPI_PREFIX):
        return cleaned

    use_dpapi = (force_dpapi and is_dpapi_available()) or should_encrypt_local_secrets()
    if not use_dpapi:
        return cleaned

    try:
        encrypted = _dpapi_encrypt_bytes(cleaned.encode("utf-8"))
        encoded = base64.b64encode(encrypted).decode("ascii")
        return f"{DPAPI_PREFIX}{encoded}"
    except Exception as exc:
        logger.warning("Không thể mã hóa chuỗi bí mật bằng Windows DPAPI: %s", exc)
        return cleaned


def unprotect_secret(stored_value: Optional[str]) -> str:
    """
    Giải mã chuỗi bí mật đọc từ CSDL cục bộ.
    - Tương thích ngược 100% với chuỗi plaintext sẵn có trong CSDL phát triển.
    - Nếu chuỗi mã hóa DPAPI không giải mã được (vd: đổi máy/tài khoản Windows), trả về chuỗi rỗng an toàn.

    @param {Optional[str]} stored_value Giá trị lưu trong CSDL.
    @returns {str} Chuỗi bí mật gốc để sử dụng trong RAM hoặc chuỗi rỗng nếu không giải mã được.
    """
    if not stored_value:
        return ""
    cleaned = stored_value.strip()
    if not cleaned:
        return ""
    if not cleaned.startswith(DPAPI_PREFIX):
        return cleaned

    if not is_dpapi_available():
        logger.warning("Phát hiện chuỗi khóa mã hóa Windows DPAPI trên nền tảng không hỗ trợ; bỏ qua khóa này.")
        return ""

    payload = cleaned[len(DPAPI_PREFIX):]
    try:
        raw_encrypted = base64.b64decode(payload, validate=True)
        return _dpapi_decrypt_bytes(raw_encrypted).decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError, OSError) as exc:
        logger.warning("Không thể giải mã khóa API bằng Windows DPAPI (có thể đã chuyển máy): %s", exc)
        return ""


def _read_persisted_jwt_secret(secret_file: Path) -> Optional[str]:
    """Đọc và giải mã khóa JWT đã lưu trong thư mục dữ liệu người dùng nếu hợp lệ."""
    if not secret_file.is_file():
        return None
    try:
        stored = secret_file.read_text(encoding="utf-8").strip()
        secret = unprotect_secret(stored)
        return secret if len(secret) >= 32 else None
    except OSError:
        return None


def _write_persisted_jwt_secret(secret_file: Path, secret_value: str) -> None:
    """Lưu bền vững khóa JWT mới sinh (mã hóa bằng DPAPI trên Windows hoặc quyền 0600 trên POSIX)."""
    try:
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        to_store = protect_secret(secret_value, force_dpapi=True) or secret_value
        secret_file.write_text(to_store, encoding="utf-8")
        if sys.platform != "win32":
            os.chmod(secret_file, 0o600)
    except OSError as exc:
        logger.warning("Không thể lưu tệp JWT Secret cục bộ tại %s: %s", secret_file, exc)


def resolve_jwt_secret(secret_file: Optional[Path] = None) -> str:
    """
    Phân giải khóa bí mật ký JWT:
    1. Ưu tiên biến môi trường `JWT_SECRET_KEY` (dành cho Server/Docker/Dev có cấu hình tường minh).
    2. Tự động đọc hoặc sinh mới khóa ngẫu nhiên 256-bit bền vững trong thư mục dữ liệu người dùng
       (bảo vệ bằng Windows DPAPI), thay thế hoàn toàn chuỗi bí mật mặc định cố định trong mã nguồn.

    @param {Optional[Path]} secret_file Đường dẫn tệp lưu khóa tùy chọn (phục vụ kiểm thử cô lập).
    @returns {str} Chuỗi khóa bí mật JWT tối thiểu 64 ký tự hex (256-bit).
    """
    env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret

    target_file = secret_file or (get_user_data_dir() / _JWT_SECRET_FILENAME)
    existing = _read_persisted_jwt_secret(target_file)
    if existing:
        return existing

    generated = secrets.token_hex(32)
    _write_persisted_jwt_secret(target_file, generated)
    return generated
