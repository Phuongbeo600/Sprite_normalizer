"""Cấu hình Groq Online cho dịch thuật và gợi ý prompt, đọc từ tệp .env (không gắn cứng khóa)."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Đọc biến môi trường & đường dẫn tệp .env)
import os
from pathlib import Path
from typing import Dict

# 2. THƯ VIỆN BÊN NGOÀI (Nạp biến môi trường từ tệp .env nếu chưa được nạp trước đó)
from dotenv import load_dotenv

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không sử dụng)

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Giá trị mặc định an toàn khi chưa cấu hình model/base_url)
_DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
_DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
_DEFAULT_ONLINE_CHAT_GROQ_MODEL = "openai/gpt-oss-120b"
_DEFAULT_CLOUDFLARE_EMBED_MODEL = "@cf/baai/bge-m3"
_DEFAULT_ONLINE_RAG_TOP_K = 4
_DEFAULT_ONLINE_RAG_MIN_SCORE = 0.42

# Đảm bảo tệp .env ở thư mục gốc dự án được nạp ngay cả khi module này được import trước backend/db.py
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
if _ENV_PATH.is_file():
    load_dotenv(dotenv_path=_ENV_PATH)


def get_groq_config() -> Dict[str, str]:
    """Đọc cấu hình Groq dùng chung cho Dịch Online và Gợi ý Prompt Online từ biến môi trường.

    @returns Từ điển gồm `api_key`, `model`, `base_url` đã chuẩn hóa.
    """
    api_key = (os.getenv("GROQ_API_KEY") or os.getenv("GROQ_TRANSLATION_API_KEY") or "").strip()
    model = (os.getenv("GROQ_MODEL") or os.getenv("GROQ_TRANSLATION_MODEL") or _DEFAULT_GROQ_MODEL).strip()
    base_url = (
        os.getenv("GROQ_BASE_URL") or os.getenv("GROQ_TRANSLATION_BASE_URL") or _DEFAULT_GROQ_BASE_URL
    ).strip().rstrip("/")
    return {
        "api_key": api_key,
        "model": model or _DEFAULT_GROQ_MODEL,
        "base_url": base_url or _DEFAULT_GROQ_BASE_URL,
    }


def get_online_chat_config() -> Dict[str, object]:
    """Đọc cấu hình độc lập cho Chatbot RAG Online (Groq LLM + Cloudflare Embedding) từ .env.

    @returns Từ điển chứa khóa/model Groq, token/account/model Cloudflare và ngưỡng Retrieval Online.
    """
    groq = get_groq_config()
    chat_model = (os.getenv("ONLINE_CHAT_GROQ_MODEL") or _DEFAULT_ONLINE_CHAT_GROQ_MODEL).strip()
    cf_token = (
        os.getenv("CLOUDFLARE_EMBEDDING_API_TOKEN") or os.getenv("CLOUDFLARE_API_TOKEN") or ""
    ).strip()
    cf_account_id = (
        os.getenv("CLOUDFLARE_EMBEDDING_ACCOUNT_ID") or os.getenv("CLOUDFLARE_ACCOUNT_ID") or ""
    ).strip()
    cf_model = (os.getenv("CLOUDFLARE_EMBEDDING_MODEL") or _DEFAULT_CLOUDFLARE_EMBED_MODEL).strip()
    try:
        top_k = max(1, min(10, int(os.getenv("ONLINE_RAG_TOP_K", str(_DEFAULT_ONLINE_RAG_TOP_K)))))
    except ValueError:
        top_k = _DEFAULT_ONLINE_RAG_TOP_K
    try:
        min_score = float(os.getenv("ONLINE_RAG_MIN_SCORE", str(_DEFAULT_ONLINE_RAG_MIN_SCORE)))
    except ValueError:
        min_score = _DEFAULT_ONLINE_RAG_MIN_SCORE

    return {
        "groq_api_key": groq["api_key"],
        "groq_model": chat_model or _DEFAULT_ONLINE_CHAT_GROQ_MODEL,
        "groq_base_url": groq["base_url"],
        "cloudflare_api_token": cf_token,
        "cloudflare_account_id": cf_account_id,
        "cloudflare_model": cf_model or _DEFAULT_CLOUDFLARE_EMBED_MODEL,
        "top_k": top_k,
        "similarity_threshold": min_score,
    }


_initial_config = get_groq_config()
GROQ_TRANSLATION_API_KEY = _initial_config["api_key"]
GROQ_TRANSLATION_MODEL = _initial_config["model"]
GROQ_TRANSLATION_BASE_URL = _initial_config["base_url"]
