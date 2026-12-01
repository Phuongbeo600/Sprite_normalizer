# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểu dữ liệu)
# ========================================================
# typing: Khai báo kiểu dữ liệu
from typing import Optional, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# requests: Gửi HTTP POST tới Google Generative Language REST API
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


class GeminiProvider(BaseAiProvider):
    """
    Hiện thực hóa kiểm tra kết nối tới Google Gemini API.
    Hỗ trợ bảo mật khóa API qua Header và chuẩn hóa mã lỗi HTTP (400, 401, 403, 404, 429, 5xx).
    """

    DEFAULT_MODEL = "gemini-2.5-flash"
    API_URL_TEMPLATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    @staticmethod
    def _parse_and_raise_error(resp: requests.Response, target_model: str, clean_key: str):
        """
        Phân tích mã phản hồi HTTP và nội dung lỗi từ Google Gemini API,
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
                message="Google Gemini API (401): Khóa API không hợp lệ hoặc đã hết hạn. Vui lòng kiểm tra lại API Key.",
                status_code=401,
                provider="gemini",
            )
        elif status == 403:
            if "billing" in clean_msg.lower() or "free tier" in clean_msg.lower():
                raise AiProviderError(
                    message=(
                        "Google Gemini API (403): Dự án Google Cloud / AI Studio chưa bật thanh toán (Billing) "
                        "hoặc khu vực không hỗ trợ gói miễn phí. Vui lòng kích hoạt thanh toán tại https://aistudio.google.com/billing."
                    ),
                    status_code=403,
                    provider="gemini",
                )
            raise AiProviderError(
                message=f"Google Gemini API (403): Quyền truy cập bị từ chối đối với mô hình '{target_model}'. Chi tiết: {clean_msg}",
                status_code=403,
                provider="gemini",
            )
        elif status == 404:
            raise AiProviderError(
                message=f"Google Gemini API (404): Mô hình '{target_model}' không tồn tại hoặc đã ngừng hỗ trợ trên tài khoản này.",
                status_code=404,
                provider="gemini",
            )
        elif status == 429:
            raise AiProviderError(
                message="Google Gemini API (429): Đã vượt quá hạn mức sử dụng (Rate limit / Quota exceeded). Vui lòng thử lại sau.",
                status_code=429,
                provider="gemini",
            )
        elif status == 400:
            raise AiProviderError(
                message=f"Google Gemini API (400): Yêu cầu không hợp lệ. Chi tiết: {clean_msg}",
                status_code=400,
                provider="gemini",
            )
        else:
            raise AiProviderError(
                message=f"Google Gemini API ({status}): Máy chủ nhà cung cấp gặp sự cố tạm thời. Chi tiết: {clean_msg}",
                status_code=status,
                provider="gemini",
            )

    def test_connection(
        self,
        api_key: str,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Kiểm tra nhanh kết nối tới Google Gemini API bằng phương thức gửi qua Header bảo mật.

        @param {str} api_key Khóa Google Gemini API.
        @param {Optional[str]} base_url Không bắt buộc với Gemini.
        @param {Optional[str]} model Tên mô hình kiểm tra (mặc định gemini-2.5-flash).
        @returns {Tuple[bool, str]} (Trạng thái kết nối, Thông điệp phản hồi).
        """
        clean_key = (api_key or "").strip()
        if not clean_key:
            return False, "Chưa cung cấp Google Gemini API Key để kiểm tra."

        test_model = (model or self.DEFAULT_MODEL).strip()
        # Tra cứu metadata model (0 token), hỗ trợ kiểm tra cả model tạo ảnh Imagen lẫn Gemini
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{test_model}"
        headers = {
            "x-goog-api-key": clean_key,
        }

        try:
            resp = requests.get(url, headers=headers, timeout=12)
            if resp.status_code == 200:
                return True, f"200 OK — API Key hợp lệ và mô hình '{test_model}' sẵn sàng sử dụng (0 token)."
            if resp.status_code == 401:
                return False, "401 Unauthorized — Google Gemini API Key không hợp lệ hoặc đã bị thu hồi."
            if resp.status_code == 403:
                return False, "403 Forbidden — API Key bị hạn chế quyền hoặc chưa bật thanh toán cho dự án Google Cloud."
            if resp.status_code == 404:
                return False, f"404 Not Found — API Key hợp lệ nhưng tên mô hình '{test_model}' không tồn tại hoặc tài khoản chưa được cấp quyền dùng."

            # Bóc tách lỗi chi tiết cho người dùng
            try:
                self._parse_and_raise_error(resp, test_model, clean_key)
            except AiProviderError as ape:
                return False, ape.message

            return False, f"Google Gemini báo lỗi ({resp.status_code}): {resp.text[:120]}"
        except requests.RequestException as e:
            err_msg = str(e).replace(clean_key, "[REDACTED_API_KEY]")
            return False, f"Lỗi kết nối mạng tới Google Gemini: {err_msg}"
