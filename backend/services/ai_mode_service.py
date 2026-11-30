"""Chính sách chế độ AI; chưa tích hợp nhà cung cấp Online."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Không sử dụng)

# 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Lưu cấu hình tài khoản)
from backend.repositories.user_repository import UserRepository

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Lỗi nghiệp vụ Online)
ONLINE_NOT_CONFIGURED_CODE = "AI_ONLINE_NOT_CONFIGURED"
ONLINE_NOT_CONFIGURED_MESSAGE = (
    "Chế độ Online chưa được cấu hình API. Vui lòng chọn chế độ Nhà phát triển (Local) trong Cài đặt để sử dụng AI hiện tại."
)


class AiOnlineNotConfiguredError(RuntimeError):
    """Báo Online chưa sẵn sàng, không tự chuyển sang Local."""


class AiModeService:
    """Đọc, lưu lựa chọn và kiểm tra khả năng thực thi, không gọi model."""

    @staticmethod
    def get_mode(user: dict) -> str:
        """Đọc chế độ từ tài khoản đã xác thực.

        @param user Bản ghi tài khoản do backend đọc từ CSDL.
        @returns Chế độ hợp lệ; tài khoản cũ mặc định Local.
        """
        return user.get("ai_mode") or "local"

    @staticmethod
    def save_mode(db, user_id: int, mode: str) -> dict:
        """Lưu lựa chọn độc lập theo tài khoản.

        @param db Phiên CSDL; user_id mã tài khoản; mode chế độ muốn lưu.
        @returns Cấu hình đã lưu, không kèm khóa API.
        """
        if mode not in {"online", "local"}:
            raise ValueError("Chế độ AI không hợp lệ.")
        UserRepository().update_ai_mode(db, user_id, mode)
        return {"ai_mode": mode}

    @staticmethod
    def require_local(user: dict) -> None:
        """Chặn nhánh Online trước khi gọi pipeline Local.

        @param user Tài khoản đã xác thực, giữ cố định cho request hiện tại.
        @returns None nếu đang dùng Local; ném lỗi khi Online chưa cấu hình.
        """
        if AiModeService.get_mode(user) == "online":
            raise AiOnlineNotConfiguredError(ONLINE_NOT_CONFIGURED_MESSAGE)
