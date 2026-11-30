"""
Module: backend.services.offline_chat.rag.embedding_service
Mục đích: Giao tiếp mô hình BGE-M3 cục bộ qua AiRuntimeManager để tạo vector chuẩn hóa L2.
Ai gọi nó: `KnowledgeIndexer` (lúc cập nhật chỉ mục) và `DocumentRetriever` (lúc nhúng câu hỏi).
Tại sao tồn tại: Cô lập logic gọi endpoint /v1/embeddings và chuẩn hóa vector phục vụ Cosine Similarity.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Môi trường, Regex & Kiểu dữ liệu)
# ========================================================
import os
import re
from typing import List, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# numpy: Lưu trữ ma trận float32 và chuẩn hóa L2 cho phép tính Cosine Similarity
import numpy as np
# requests: Gửi batch văn bản tới BGE-M3 Local hoặc Cloudflare Workers AI
import requests

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Internal modules)
# ========================================================
# AiProviderError: Lỗi chuẩn cho nhà cung cấp AI Online
from backend.providers.base import AiProviderError
# AiRuntimeManager: Nạp lười BGE-M3 khi cần và bảo vệ slot trong suốt thời gian nhúng vector (chế độ Local)
from backend.services.ai_runtime_manager import AiRuntimeManager
from backend.services.local_ai_execution import check_cancelled

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ HỆ THỐNG (Embedding Constants)
# ========================================================
from backend.config.translation_config import get_online_chat_config

EMBEDDING_MODEL_ID = "bge-m3-q8_0"
CLOUDFLARE_EMBEDDING_PROVIDER_ID = "cloudflare_workers_ai"
CLOUDFLARE_EMBEDDING_MODEL_ID = "@cf/baai/bge-m3"
EMBEDDING_BATCH_SIZE = int(os.getenv("OFFLINE_RAG_EMBED_BATCH_SIZE", "16"))
EMBEDDING_TIMEOUT_SECONDS = float(os.getenv("OFFLINE_RAG_EMBED_TIMEOUT", "120"))
CLOUDFLARE_EMBEDDING_TIMEOUT_SECONDS = float(os.getenv("ONLINE_RAG_EMBED_TIMEOUT", "45"))
_ACCOUNT_ID_RE = re.compile(r"^[a-fA-F0-9]{32}$")


def normalize_vectors(matrix: np.ndarray) -> np.ndarray:
    """Chuẩn hóa L2 từng hàng của ma trận vector để tích vô hướng chính là Cosine Similarity."""
    arr = np.asarray(matrix, dtype=np.float32)
    if arr.size == 0:
        return arr.reshape(0, 0) if arr.ndim < 2 else arr
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    safe_norms = np.where(norms > 1e-12, norms, 1.0)
    return (arr / safe_norms).astype(np.float32)


class EmbeddingService:
    """Dịch vụ chuyển đổi văn bản thành vector embedding đã chuẩn hóa L2 bằng BGE-M3."""

    MODEL_ID = EMBEDDING_MODEL_ID

    @classmethod
    def embed_texts(cls, texts: List[str]) -> np.ndarray:
        """
        Nhúng danh sách văn bản bằng BGE-M3 cục bộ và trả về ma trận float32 đã chuẩn hóa L2.

        @param {List[str]} texts Danh sách đoạn văn bản cần chuyển sang vector.
        @returns {np.ndarray} Ma trận vector kích thước (len(texts), dim), float32, L2-normalized.
        """
        clean_texts = [t.strip() if isinstance(t, str) and t.strip() else " " for t in texts]
        if not clean_texts:
            return np.zeros((0, 0), dtype=np.float32)

        all_rows: List[List[float]] = []
        batch_size = max(1, EMBEDDING_BATCH_SIZE)

        with AiRuntimeManager.use_slot("bge_m3_embedding") as base_url:
            endpoint = f"{base_url}/v1/embeddings"
            for start in range(0, len(clean_texts), batch_size):
                check_cancelled()
                batch = clean_texts[start : start + batch_size]
                resp = requests.post(
                    endpoint,
                    json={"model": cls.MODEL_ID, "input": batch},
                    timeout=(10.0, EMBEDDING_TIMEOUT_SECONDS),
                )
                try:
                    if resp.status_code != 200:
                        detail = (resp.text or "").strip()[:300]
                        raise RuntimeError(
                            f"Máy chủ BGE-M3 trả lỗi HTTP {resp.status_code}: {detail or 'Lỗi không xác định'}"
                        )
                    payload = resp.json()
                finally:
                    resp.close()
                check_cancelled()
                data = payload.get("data") or []
                if len(data) != len(batch):
                    raise RuntimeError(
                        f"Số vector BGE-M3 trả về ({len(data)}) không khớp số đoạn gửi lên ({len(batch)})."
                    )
                # Sắp xếp đúng theo trường index phòng trường hợp server trả lệch thứ tự
                sorted_items = sorted(data, key=lambda item: item.get("index", 0))
                for item in sorted_items:
                    vec = item.get("embedding")
                    if not isinstance(vec, list) or not vec:
                        raise RuntimeError("Dữ liệu vector từ BGE-M3 không hợp lệ hoặc rỗng.")
                    all_rows.append(vec)

        return normalize_vectors(np.asarray(all_rows, dtype=np.float32))

    @classmethod
    def embed_query(cls, query: str) -> np.ndarray:
        """Nhúng một câu truy vấn đơn lẻ thành vector 1D float32 chuẩn hóa L2."""
        matrix = cls.embed_texts([query])
        return matrix[0]


class CloudflareEmbeddingService:
    """Dịch vụ nhúng vector Online qua Cloudflare Workers AI (@cf/baai/bge-m3), chuẩn hóa L2."""

    PROVIDER_ID = CLOUDFLARE_EMBEDDING_PROVIDER_ID
    MODEL_ID = CLOUDFLARE_EMBEDDING_MODEL_ID

    @classmethod
    def _resolve_credentials(
        cls,
        api_token: Optional[str] = None,
        account_id: Optional[str] = None,
        model: Optional[str] = None,
    ) -> tuple[str, str, str]:
        """Xác thực thông tin cấu hình Cloudflare trước khi gọi mạng."""
        cfg = get_online_chat_config()
        token = (api_token if api_token is not None else str(cfg["cloudflare_api_token"])).strip()
        account = (account_id if account_id is not None else str(cfg["cloudflare_account_id"])).strip()
        selected_model = (model if model is not None else str(cfg["cloudflare_model"])).strip() or cls.MODEL_ID
        if not token:
            raise AiProviderError("Chưa cấu hình CLOUDFLARE_API_TOKEN cho Embedding Online trong .env.", 503, "cloudflare")
        if not _ACCOUNT_ID_RE.match(account):
            raise AiProviderError(
                "CLOUDFLARE_ACCOUNT_ID chưa cấu hình hoặc không hợp lệ (cần chuỗi 32 ký tự hex).",
                503,
                "cloudflare",
            )
        return token, account, selected_model

    @staticmethod
    def _raise_for_status(status_code: int) -> None:
        """Ánh xạ mã lỗi HTTP từ Cloudflare Workers AI sang AiProviderError rõ nghĩa."""
        messages_by_status = {
            400: "Cloudflare Workers AI từ chối yêu cầu embedding. Kiểm tra độ dài hoặc nội dung văn bản.",
            401: "CLOUDFLARE_API_TOKEN không hợp lệ hoặc đã hết hạn.",
            403: "CLOUDFLARE_API_TOKEN thiếu quyền Workers AI hoặc sai Account ID.",
            429: "Cloudflare Workers AI đã hết hạn mức hoặc bị giới hạn tốc độ. Vui lòng thử lại sau.",
        }
        status = status_code if status_code in messages_by_status else 502
        raise AiProviderError(
            messages_by_status.get(status, "Dịch vụ Cloudflare Embedding đang gặp lỗi. Vui lòng thử lại sau."),
            status,
            "cloudflare",
        )

    @classmethod
    def embed_texts(
        cls,
        texts: List[str],
        *,
        api_token: Optional[str] = None,
        account_id: Optional[str] = None,
        model: Optional[str] = None,
    ) -> np.ndarray:
        """Nhúng danh sách văn bản qua Cloudflare Workers AI và chuẩn hóa L2 giống BGE-M3 Local."""
        clean_texts = [t.strip() if isinstance(t, str) and t.strip() else " " for t in texts]
        if not clean_texts:
            return np.zeros((0, 0), dtype=np.float32)

        token, account, selected_model = cls._resolve_credentials(api_token, account_id, model)
        endpoint = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{selected_model}"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        all_rows: List[List[float]] = []
        batch_size = max(1, EMBEDDING_BATCH_SIZE)
        for start in range(0, len(clean_texts), batch_size):
            check_cancelled()
            batch = clean_texts[start : start + batch_size]
            try:
                resp = requests.post(
                    endpoint,
                    json={"text": batch},
                    headers=headers,
                    timeout=(10.0, CLOUDFLARE_EMBEDDING_TIMEOUT_SECONDS),
                )
            except requests.Timeout:
                raise AiProviderError("Cloudflare Embedding quá thời gian chờ. Vui lòng thử lại.", 504, "cloudflare") from None
            except requests.RequestException:
                raise AiProviderError("Không thể kết nối Cloudflare Workers AI. Kiểm tra Internet và thử lại.", 502, "cloudflare") from None

            try:
                if resp.status_code != 200:
                    cls._raise_for_status(resp.status_code)
                payload = resp.json()
            except AiProviderError:
                raise
            except ValueError:
                raise AiProviderError("Cloudflare Workers AI trả dữ liệu JSON không hợp lệ.", 502, "cloudflare") from None
            finally:
                resp.close()

            check_cancelled()
            if payload.get("success") is False:
                raise AiProviderError("Cloudflare Workers AI báo lỗi khi tạo vector embedding.", 502, "cloudflare")
            result = payload.get("result") or {}
            vectors = result.get("data")
            if not isinstance(vectors, list) or len(vectors) != len(batch):
                raise AiProviderError(
                    "Số vector Cloudflare Embedding trả về không khớp số đoạn gửi lên.",
                    502,
                    "cloudflare",
                )
            for vec in vectors:
                if not isinstance(vec, list) or not vec:
                    raise AiProviderError("Dữ liệu vector từ Cloudflare Embedding không hợp lệ hoặc rỗng.", 502, "cloudflare")
                all_rows.append(vec)

        return normalize_vectors(np.asarray(all_rows, dtype=np.float32))

    @classmethod
    def embed_query(cls, query: str) -> np.ndarray:
        """Nhúng một câu truy vấn đơn lẻ qua Cloudflare Workers AI thành vector 1D float32 chuẩn hóa L2."""
        matrix = cls.embed_texts([query])
        return matrix[0]
