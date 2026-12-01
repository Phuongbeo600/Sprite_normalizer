"""
Module: backend.services.ai_credentials_service
Mục đích: Dịch vụ hợp nhất phân giải thông tin xác thực AI (API Key, Provider, Base URL) và kiểm tra cờ AI của dự án.
Ai gọi nó: `ImageGenService`, `project_service`.
Tại sao tồn tại: Giải quyết dứt điểm Code Smell SM-05 (DRY Violation) - loại bỏ việc lặp lại 4 lần logic bóc tách thông tin xác thực và 5 lần kiểm tra trạng thái cờ `ai_enabled` của dự án.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống, Logging & Kiểu)
# ========================================================
# logging: Ghi nhận nhật ký cảnh báo lỗi kết nối CSDL
import logging
# os: Đọc biến môi trường hệ thống
import os
# typing: Khai báo kiểu bộ giá trị, tùy chọn, từ điển
from typing import Optional, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# sqlalchemy: Phiên làm việc cơ sở dữ liệu
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Database & Services)
# ========================================================
# SessionLocal: Tạo phiên làm việc CSDL MySQL khi không có session truyền vào
from backend.db import SessionLocal
# ProjectService: Dịch vụ dự án hỗ trợ đọc cấu hình API Key từ CSDL
from backend.services.project_service import ProjectService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


class AiCredentialsService:
    """
    Dịch vụ Hợp Nhất Phân Giải Thông Tin Xác Thực AI (AI Credentials & Status Resolver).

    Quy tắc nghiệp vụ chuẩn hóa:
    1. Thứ tự ưu tiên thông tin xác thực:
       - Mức 1: Khóa API, Provider hoặc Base URL truyền trực tiếp từ Client.
       - Mức 2: Cấu hình lưu trữ trong CSDL của Dự án (nếu có `project_id`).
       - Mức 3: Biến môi trường hệ thống toàn cục (`.env` / `os.getenv`).
    """

    @staticmethod
    def _scope_value(scope: str, name: str) -> Optional[str]:
        """Đọc giá trị không rỗng của nghiệp vụ chat hoặc analysis từ môi trường."""
        if scope not in {"chat", "analysis"}:
            return None
        return os.getenv(f"{scope.upper()}_{name}", "").strip() or None

    @classmethod
    def resolve_credentials(
        cls,
        project_id: Optional[int] = None,
        api_key: Optional[str] = None,
        provider: Optional[str] = None,
        base_url: Optional[str] = None,
        db: Optional[Session] = None,
        project_service: Optional[ProjectService] = None,
        scope: str = "general",
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """
        Xác định thông tin xác thực hiệu lực (API Key, Provider, Base URL) theo đúng thứ tự ưu tiên nghiệp vụ.

        @param {Optional[int]} project_id Mã dự án (nếu có).
        @param {Optional[str]} api_key Khóa API truyền trực tiếp.
        @param {Optional[str]} provider Nhà cung cấp AI truyền trực tiếp.
        @param {Optional[str]} base_url Địa chỉ máy chủ proxy truyền trực tiếp.
        @param {Optional[Session]} db Phiên CSDL tùy chọn.
        @param {Optional[ProjectService]} project_service Đối tượng ProjectService tùy chọn.
        @param {str} scope Nghiệp vụ chat, analysis hoặc general để chọn cấu hình môi trường riêng.
        @returns {Tuple[Optional[str], str, Optional[str]]} (api_key, provider, base_url).
        """
        if scope == "image_gen":
            config = cls.resolve_image_configuration(project_id, api_key, provider, db=db, project_service=project_service)
            return config["api_key"], config["provider"], config["base_url"]

        # Cấu hình nghiệp vụ được ưu tiên trước CSDL; tham số trực tiếp vẫn đứng đầu.
        scoped_provider = cls._scope_value(scope, "AI_PROVIDER")
        use_scope = not provider or not scoped_provider or provider.strip().lower() == scoped_provider.lower()
        eff_key = api_key or (cls._scope_value(scope, "API_KEY") if use_scope else None)
        eff_prov = provider or scoped_provider
        eff_base = base_url or (cls._scope_value(scope, "BASE_URL") if use_scope else None)

        # 1. Tra cứu CSDL dự án nếu thiếu key và có project_id
        if not eff_key and project_id:
            try:
                service = project_service or ProjectService()
                if db is not None:
                    eff_key, eff_prov, eff_base = service.resolve_project_credentials(
                        db=db,
                        project_id=project_id,
                        api_key=eff_key,
                        provider=eff_prov,
                        base_url=eff_base,
                    )
                else:
                    with SessionLocal() as session:
                        eff_key, eff_prov, eff_base = service.resolve_project_credentials(
                            db=session,
                            project_id=project_id,
                            api_key=eff_key,
                            provider=eff_prov,
                            base_url=eff_base,
                        )
            except Exception as exc:
                logging.warning(f"Không thể đọc cấu hình API Key từ CSDL dự án {project_id}: {exc}")

        # 2. Tra cứu biến môi trường hệ thống (.env) nếu vẫn chưa có
        clean_provider = (eff_prov or os.getenv("AI_PROVIDER", "gemini")).lower().strip()
        clean_base = eff_base or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")

        if not eff_key:
            env_var = "OPENAI_API_KEY" if clean_provider == "openai" else "GEMINI_API_KEY"
            eff_key = os.getenv(env_var)

        return eff_key, clean_provider, clean_base

    @classmethod
    def resolve_model(
        cls,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        project_id: Optional[int] = None,
        model_type: str = "vision",
        db: Optional[Session] = None,
        project_service: Optional[ProjectService] = None,
        scope: str = "general",
    ) -> Optional[str]:
        """
        Xác định tên mô hình hiệu dụng theo thứ tự ưu tiên:
        1. Model truyền trực tiếp từ Client.
        2. Model cấu hình theo nghiệp vụ trong biến môi trường.
        3. Biến môi trường hệ thống (GEMINI_MODEL hoặc OPENAI_MODEL).

        @param {Optional[str]} provider Nhà cung cấp AI ('gemini' hoặc 'openai').
        @param {Optional[str]} model Tên mô hình truyền trực tiếp (nếu có).
        @param {Optional[int]} project_id Mã dự án (nếu có).
        @param {str} model_type Loại mô hình: 'vision', 'image_gen' hoặc 'chat'.
        @param {Optional[Session]} db Phiên CSDL tùy chọn.
        @param {Optional[ProjectService]} project_service Đối tượng ProjectService tùy chọn.
        @param {str} scope Nghiệp vụ chat, analysis hoặc general để chọn mô hình riêng.
        @returns {Optional[str]} Tên mô hình hiệu dụng hoặc None nếu để mặc định theo Provider.
        """
        if scope == "image_gen" or model_type == "image_gen":
            return cls.resolve_image_configuration(
                project_id, provider=provider, model=model, db=db, project_service=project_service)["model"]

        # 1. Ưu tiên model truyền trực tiếp cho các nghiệp vụ khác.
        if model and model.strip():
            return model.strip()

        # Mô hình nghiệp vụ đi cùng khóa và địa chỉ nghiệp vụ trong môi trường.
        scoped_provider = cls._scope_value(scope, "AI_PROVIDER")
        scoped_model = cls._scope_value(scope, "MODEL")
        if scoped_model and (not provider or not scoped_provider or provider.strip().lower() == scoped_provider.lower()):
            return scoped_model

        # 3. Biến môi trường hệ thống
        clean_provider = (provider or os.getenv("AI_PROVIDER", "gemini")).lower().strip()
        env_var = "OPENAI_MODEL" if clean_provider == "openai" else "GEMINI_MODEL"
        env_model = os.getenv(env_var)
        return env_model.strip() if env_model and env_model.strip() else None

    @classmethod
    def resolve_image_configuration(
        cls, project_id=None, api_key=None, provider=None, model=None,
        db=None, project_service=None, source=None, project_config=None,
    ) -> dict:
        """Đọc một bộ cấu hình tạo ảnh theo nguồn rõ ràng, không ghép nguồn hay tự chuyển khi thiếu.

        @param source Nguồn system/gemini/openai dùng để xem trước; bỏ trống dùng lựa chọn đã lưu.
        @param project_config Cấu hình ứng viên khi kiểm tra trước lưu, chưa ghi vào CSDL.
        @returns Cấu hình nội bộ và lý do chưa sẵn sàng; không gửi key thật ra giao diện.
        """
        config = project_config
        if config is None:
            config = {}
            if project_id:
                service = project_service or ProjectService()
                if db is not None:
                    config = service.get_api_config(db, project_id)
                else:
                    with SessionLocal() as session:
                        config = service.get_api_config(session, project_id)
        selected_source = source or config.get("image_gen_source") or "system"
        if selected_source not in {"system", "gemini", "openai"}:
            raise ValueError("Nguồn cấu hình tạo ảnh không được hỗ trợ.")

        if selected_source == "system":
            effective_provider = os.getenv("IMAGE_GEN_PROVIDER", "").strip().lower()
            key = os.getenv("IMAGE_GEN_API_KEY", "").strip()
            resolved_model = os.getenv("IMAGE_GEN_MODEL", "").strip()
            if effective_provider == "cloudflare":
                key = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
                resolved_model = os.getenv("CLOUDFLARE_MODEL_ID", "").strip() or resolved_model
            config_source = "system"
        else:
            effective_provider = selected_source
            key = (config.get(f"_{selected_source}_raw_key") or "").strip()
            resolved_model = (config.get(f"{selected_source}_image_gen_model") or "").strip()
            config_source = "project"

        # Tham số gọi trực tiếp chỉ dùng trọn bộ key/provider/model, không mượn từ nguồn đã lưu.
        if api_key and api_key.strip():
            effective_provider = (provider or "").strip().lower()
            key = api_key.strip()
            resolved_model = (model or "").strip()
            config_source = "request"
        elif provider or model:
            # Không gửi secret đã lưu tới endpoint hoặc bộ cấu hình bị request thay đổi.
            if ((provider and provider.strip().lower() != effective_provider)
                    or (model and model.strip() != resolved_model)):
                raise ValueError("Không được ghi đè cấu hình đã lưu. Hãy chọn và lưu nguồn trong Cài đặt dự án.")

        from backend.providers.image_gen.factory import ImageGenProviderFactory
        image_provider = ImageGenProviderFactory.get_provider(effective_provider)
        # Địa chỉ tạo ảnh cố định trong provider; không đọc từ env, request hoặc dự án.
        resolved_base = getattr(image_provider, "DEFAULT_BASE_URL", None)
        if resolved_model and (resolved_model.startswith(("sk-", "AIza")) or resolved_model == key):
            raise ValueError("Cấu hình IMAGE_GEN_MODEL/model tạo ảnh không hợp lệ: hãy nhập tên model, không phải API key.")
        if effective_provider == "gemini" and key.startswith("sk-"):
            raise ValueError("IMAGE_GEN_PROVIDER/nhà cung cấp đang là gemini nhưng key có dạng OpenAI. Hãy chọn đúng nhà cung cấp.")
        missing = []
        if not key:
            missing.append("API Key")
        if not resolved_model:
            missing.append("model tạo ảnh")
        if effective_provider == "cloudflare" and not os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip():
            missing.append("CLOUDFLARE_ACCOUNT_ID")
        return {
            "api_key": key or None, "provider": effective_provider,
            "base_url": resolved_base, "model": resolved_model or None,
            "config_source": config_source if key else "missing",
            "image_gen_source": selected_source, "ready": not missing,
            "configuration_error": "Chưa cấu hình " + ", ".join(missing) + "." if missing else None,
        }

    @classmethod
    def test_image_configuration(cls, config: dict) -> dict:
        """Kiểm tra metadata của đúng bộ cấu hình, không sinh ảnh và không lưu key."""
        if not config["ready"]:
            return {"status": "error", "message": config["configuration_error"], "provider": config["provider"]}
        if config["provider"] in {"openai", "gemini"}:
            from backend.providers.factory import AiProviderFactory
            checker = AiProviderFactory.get_provider(config["provider"])
        else:
            from backend.providers.image_gen.factory import ImageGenProviderFactory
            checker = ImageGenProviderFactory.get_provider(config["provider"])
            if not callable(getattr(checker, "test_connection", None)):
                return {"status": "error", "provider": config["provider"],
                        "message": "Nhà cung cấp này chưa hỗ trợ kiểm tra kết nối trước khi lưu."}
        ok, message = checker.test_connection(
            api_key=config["api_key"], base_url=config["base_url"], model=config["model"])
        return {"status": "success" if ok else "error", "message": message,
                "provider": config["provider"], "model": config["model"]}
