# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (URL & Kiểu dữ liệu)
# ========================================================
# urlparse: Nhận diện chính xác tên miền máy chủ DeepSeek.
from urllib.parse import urlparse
# typing: Khai báo kiểu dữ liệu
from typing import Optional, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# requests: Gửi HTTP POST tới OpenAI API hoặc máy chủ Proxy
import requests

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# BaseAiProvider, AiProviderError: Lớp cơ sở trừu tượng và ngoại lệ chuẩn hóa
from .base import BaseAiProvider, AiProviderError

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


class OpenAiProvider(BaseAiProvider):
    """
    Kết nối kiểm tra OpenAI Chat Completions (hoặc máy chủ Proxy/Gateway tương thích).
    Chuẩn hóa mã lỗi HTTP (400, 401, 403, 404, 429, 5xx) và tôn trọng mô hình người dùng chỉ định.
    """

    DEFAULT_BASE_URL = "https://api.openai.com/v1"
    DEFAULT_MODEL = "gpt-6-luna"
    PROXY_MODELS = ("gpt-4o-mini", "gpt-4o", "chatgpt-4o-latest", DEFAULT_MODEL)

    @classmethod
    def _models_for_base(cls, base_url: str) -> Tuple[str, ...]:#cls class trỏ luôn vào biến hiện tại
        """Giữ thứ tự model tương thích với proxy đã cấu hình."""
        if urlparse(base_url).hostname == "api.deepseek.com":
            return ("deepseek-chat",)
        return (cls.DEFAULT_MODEL,) if base_url.lower() == cls.DEFAULT_BASE_URL else cls.PROXY_MODELS

    @staticmethod
    def _parse_and_raise_error(resp: requests.Response, target_model: str, clean_key: str):
        """
        Phân tích mã phản hồi HTTP và nội dung lỗi từ OpenAI API,
        che dấu khóa API bảo mật và ném ngoại lệ chuẩn hóa AiProviderError.

        @param {requests.Response} resp Đối tượng phản hồi từ requests.
        @param {str} target_model Tên mô hình mục tiêu đang được gọi.
        @param {str} clean_key Khóa API đang dùng để làm sạch nếu bị rò rỉ trong phản hồi.
        @raises {AiProviderError} Ngoại lệ chứa mã HTTP và thông điệp lỗi tiếng Việt rõ ràng.
        """
        status = resp.status_code
        raw_text = resp.text or ""
        if clean_key in raw_text:
            raw_text = raw_text.replace(clean_key, "[REDACTED_API_KEY]")

        clean_msg = ""
        try:
            err_json = resp.json().get("error", {})
            clean_msg = err_json.get("message", "").strip()
        except Exception:
            clean_msg = raw_text[:200].strip()

        if clean_key in clean_msg:
            clean_msg = clean_msg.replace(clean_key, "[REDACTED_API_KEY]")

        if status == 401:
            raise AiProviderError(
                message="OpenAI API (401): Khóa API không hợp lệ hoặc đã hết hạn. Vui lòng kiểm tra lại API Key.",
                status_code=401,
                provider="openai",
            )
        elif status == 403:
            raise AiProviderError(
                message=f"OpenAI API (403): Quyền truy cập bị từ chối đối với mô hình '{target_model}'. Chi tiết: {clean_msg}",
                status_code=403,
                provider="openai",
            )
        elif status == 404:
            raise AiProviderError(
                message=f"OpenAI API (404): Mô hình '{target_model}' không tồn tại hoặc tài khoản không có quyền truy cập.",
                status_code=404,
                provider="openai",
            )
        elif status == 429:
            raise AiProviderError(
                message="OpenAI API (429): Đã vượt quá hạn mức sử dụng (Rate limit / Quota / Insufficient credit). Vui lòng kiểm tra hạn ngạch tài khoản.",
                status_code=429,
                provider="openai",
            )
        elif status == 400:
            raise AiProviderError(
                message=f"OpenAI API (400): Yêu cầu không hợp lệ. Chi tiết: {clean_msg}",
                status_code=400,
                provider="openai",
            )
        else:
            raise AiProviderError(
                message=f"OpenAI API ({status}): Máy chủ OpenAI gặp sự cố tạm thời. Chi tiết: {clean_msg}",
                status_code=status,
                provider="openai",
            )

    def test_connection(
        self,
        api_key: str,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Kiểm tra nhanh kết nối tới OpenAI API hoặc máy chủ Proxy.

        @param {str} api_key Khóa OpenAI API.
        @param {Optional[str]} base_url Địa chỉ máy chủ (mặc định https://api.openai.com/v1).
        @param {Optional[str]} model Tên mô hình chỉ định để kiểm tra kết nối.
        @returns {Tuple[bool, str]} (Trạng thái kết nối, Thông điệp phản hồi).
        """
        clean_key = (api_key or "").strip()
        if not clean_key:
            return False, "Chưa cung cấp OpenAI API Key để kiểm tra."

        clean_base = (base_url or self.DEFAULT_BASE_URL).rstrip("/")
        headers = {
            "Authorization": f"Bearer {clean_key}",#Xin quyền truy cập open ai bằng key
        }
        target_model = (model or self._models_for_base(clean_base)[0]).strip()#Chọn models
        # Tra cứu metadata model (0 token), hỗ trợ kiểm tra cả model tạo ảnh lẫn model chat
        url = f"{clean_base}/models/{target_model}"

        try:
            resp = requests.get(url, headers=headers, timeout=12)
            if resp.status_code == 200:
                return True, f"200 OK — API Key hợp lệ và mô hình '{target_model}' sẵn sàng sử dụng (0 token)."
            if resp.status_code == 401:
                return False, "401 Unauthorized — API Key không hợp lệ, đã hết hạn hoặc bị thu hồi."
            if resp.status_code == 403:
                return False, "403 Forbidden — API Key bị hạn chế quyền hoặc tài khoản chưa bật thanh toán."
            if resp.status_code == 404:
                return False, f"404 Not Found — API Key hợp lệ nhưng tên mô hình '{target_model}' không tồn tại hoặc tài khoản chưa được cấp quyền dùng."

            try:
                self._parse_and_raise_error(resp, target_model, clean_key)
            except AiProviderError as ape:
                return False, ape.message

            return False, f"OpenAI báo lỗi ({resp.status_code}): {resp.text[:120]}"
        except requests.RequestException as e:
            err_msg = str(e).replace(clean_key, "[REDACTED_API_KEY]")
            return False, f"Không thể kết nối máy chủ OpenAI ({clean_base}): {err_msg}"
