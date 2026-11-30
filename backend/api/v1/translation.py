# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Khởi tạo router & xử lý ngoại lệ)
# ========================================================
# (Không có phụ thuộc nền tảng)

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# APIRouter, HTTPException: Định nghĩa các tuyến API và xử lý phản hồi HTTP
from fastapi import APIRouter, Depends, HTTPException, Request

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Schemas & Services)
# ========================================================
# Schemas: Cấu trúc dữ liệu yêu cầu và phản hồi cho dịch thuật
from backend.schemas.translation import (
    TranslationRequest,
    BatchTranslationRequest,
    TranslationResponse,
    BatchTranslationResponse,
)
# TranslationService: Dịch vụ dịch thuật offline bằng mô hình nơ-ron CTranslate2
from backend.services.translation_service import TranslationService
from backend.api.ai_mode_dependencies import get_ai_execution_user
from backend.api.load_control import check_rate_limit, RATE_LIMIT_AI_CHAT
from backend.providers.base import AiProviderError

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


translation_router = APIRouter(
    prefix="/translate", tags=["Translation (Local / Online)"],
)


@translation_router.post("", response_model=TranslationResponse)
def translate_text(req: TranslationRequest, http_request: Request = None, user: dict = Depends(get_ai_execution_user)):
    """
    Dịch một đoạn văn bản đơn lẻ (EN ⇄ VI) hoàn toàn offline trên máy cục bộ.
    Phục vụ chuyển đổi câu Prompt giữa tiếng Anh và tiếng Việt cho người dùng dễ hiểu.
    
    @param req: Yêu cầu gồm text, ngôn ngữ nguồn và ngôn ngữ đích
    @returns: Kết quả dịch thuật kèm trạng thái
    """
    configuration = TranslationService.configuration_for_mode(user.get("ai_mode") if isinstance(user, dict) else "local")
    if http_request is not None:
        check_rate_limit(http_request, scope="translation", max_requests=RATE_LIMIT_AI_CHAT, current_user=user)
    try:
        translated = TranslationService.translate(
            text=req.text,
            source_lang=req.source_lang,
            target_lang=req.target_lang,
            **({"configuration": configuration} if configuration["mode"] == "online" else {}),
        )
        return TranslationResponse(
            status="success",
            translated_text=translated,
            source_lang=req.source_lang,
            target_lang=req.target_lang
        )
    except AiProviderError as exc:
        raise HTTPException(exc.status_code, exc.message) from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi dịch thuật offline: {str(exc)}")


@translation_router.post("/batch", response_model=BatchTranslationResponse)
def translate_batch(req: BatchTranslationRequest, http_request: Request = None, user: dict = Depends(get_ai_execution_user)):
    """
    Dịch đồng loạt danh sách các đoạn văn bản (ví dụ: mảng 5 frame hoạt họa cùng một lúc).
    
    @param req: Yêu cầu gồm danh sách texts, ngôn ngữ nguồn và ngôn ngữ đích
    @returns: Mảng kết quả dịch tương ứng
    """
    configuration = TranslationService.configuration_for_mode(user.get("ai_mode") if isinstance(user, dict) else "local")
    if http_request is not None:
        check_rate_limit(http_request, scope="translation", max_requests=RATE_LIMIT_AI_CHAT, current_user=user)
    try:
        results = TranslationService.translate_batch(
            texts=req.texts,
            source_lang=req.source_lang,
            target_lang=req.target_lang,
            **({"configuration": configuration} if configuration["mode"] == "online" else {}),
        )
        return BatchTranslationResponse(
            status="success",
            translated_texts=results,
            source_lang=req.source_lang,
            target_lang=req.target_lang
        )
    except AiProviderError as exc:
        raise HTTPException(exc.status_code, exc.message) from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi dịch đồng loạt offline: {str(exc)}")
