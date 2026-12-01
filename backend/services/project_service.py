"""
Module: backend.services.project_service
Mục đích: Dịch vụ nghiệp vụ quản lý dự án (Project Service).
Ai gọi nó: API router `backend.api.v1.projects`.
Tại sao tồn tại: Đóng vai trò lớp trung gian độc lập kiểm tra tính hợp lệ dữ liệu, giải quyết thông tin xác thực API Key từ MySQL.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Cấu trúc & Kiểu dữ liệu)
# ========================================================
# typing: Khai báo kiểu danh sách, từ điển, tùy chọn, bộ giá trị
from typing import List, Optional, Dict, Any, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# sqlalchemy: Phiên làm việc cơ sở dữ liệu
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Repositories & Schemas)
# ========================================================
# naming: Chuẩn hóa tên dự án và xử lý ngoại lệ trùng tên
from backend.core.naming import (
    PROJECT_NAME_MAX_LENGTH,
    DuplicateNameError,
    name_comparison_key,
    normalize_display_name,
)
# ProjectRepository: Tầng truy cập dữ liệu bảng projects
from backend.repositories.project_repository import ProjectRepository

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
# ========================================================
# (Không áp dụng cho file backend)


class ImageConfigurationValidationError(ValueError):
    """Cấu hình tạo ảnh chưa hợp lệ, không được ghi vào CSDL."""


class ProjectService:
    """
    Dịch vụ nghiệp vụ Quản lý Dự án (Project Service).
    Đóng vai trò trung gian giữa Router và Repository:
    - Quản lý thông tin dự án (CRUD).
    - Quản lý cấu hình API Key độc lập theo từng dự án.
    """

    def __init__(
        self,
        repository: Optional[ProjectRepository] = None
    ):
        """Khởi tạo ProjectService với Dependency Injection."""
        self.repository = repository or ProjectRepository()

    def get_all_projects(self, db: Session, user_id: Optional[int] = None, role: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lấy danh sách dự án (phân quyền theo vai trò hoặc user_id)."""
        return self.repository.get_all(db, user_id=user_id, role=role)

    def get_project_by_id(self, db: Session, project_id: int) -> Optional[Dict[str, Any]]:
        """Lấy thông tin chi tiết của một dự án."""
        return self.repository.get_by_id(db, project_id)

    def create_project(self, db: Session, name: str, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Tạo một dự án mới kèm chuẩn hóa tên, kiểm tra trùng trong phạm vi chủ sở hữu và gắn user_id."""
        clean_name = normalize_display_name(name, max_length=PROJECT_NAME_MAX_LENGTH, label="Tên dự án")
        norm_key = name_comparison_key(clean_name)
        owner_scope = int(user_id) if user_id else 0
        if hasattr(self.repository, "exists_by_normalized_name") and self.repository.exists_by_normalized_name(
            db, owner_scope, norm_key
        ):
            raise DuplicateNameError(f"Tên dự án '{clean_name}' đã tồn tại.")
        return self.repository.create(db, name=clean_name, normalized_name=norm_key, user_id=user_id)

    def update_project(self, db: Session, project_id: int, name: str) -> bool:
        """Cập nhật tên dự án kèm chuẩn hóa tên và kiểm tra không trùng với dự án khác cùng chủ sở hữu."""
        clean_name = normalize_display_name(name, max_length=PROJECT_NAME_MAX_LENGTH, label="Tên dự án")
        existing = self.repository.get_by_id(db, project_id)
        if not existing:
            return False
        owner_scope = int(existing["user_id"]) if existing.get("user_id") else 0
        norm_key = name_comparison_key(clean_name)
        if hasattr(self.repository, "exists_by_normalized_name") and self.repository.exists_by_normalized_name(
            db, owner_scope, norm_key, exclude_id=project_id
        ):
            raise DuplicateNameError(f"Tên dự án '{clean_name}' đã tồn tại.")
        return self.repository.update(db, project_id, clean_name, normalized_name=norm_key)

    def delete_project(self, db: Session, project_id: int) -> bool:
        """Xóa dự án khỏi cơ sở dữ liệu."""
        return self.repository.delete(db, project_id)

    # ========================================================
    # NGHIỆP VỤ CẤU HÌNH API KEY THEO TỪNG DỰ ÁN
    # ========================================================
    def get_api_config(self, db: Session, project_id: int) -> Dict[str, Any]:
        """Lấy thông tin cấu hình API Key của một dự án."""
        config = self.repository.get_api_config(db, project_id)
        if not config:
            raise ValueError(f"Không tìm thấy dự án với ID = {project_id}")
        return config

    def resolve_project_credentials(
        self,
        db: Session,
        project_id: Optional[int],
        api_key: Optional[str] = None,
        provider: Optional[str] = None,
        base_url: Optional[str] = None
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """
        Xác định thông tin xác thực API hiệu lực (API Key, Provider, Base URL).
        Ưu tiên thông tin truyền trực tiếp từ client; nếu thiếu và có project_id sẽ tra cứu từ CSDL dự án.
        """
        eff_key = api_key
        eff_prov = provider
        eff_base = base_url

        if not eff_key and project_id:
            cfg = self.repository.get_api_config(db, project_id)
            if cfg:
                eff_prov = eff_prov or cfg.get("api_provider")
                if eff_prov == "openai":
                    eff_key = cfg.get("_openai_raw_key")
                else:
                    eff_key = cfg.get("_gemini_raw_key")

        return eff_key, eff_prov or "gemini", eff_base

    def update_api_config(
        self, db: Session, project_id: int, image_gen_source: str,
        gemini_api_key: Optional[str] = None, openai_api_key: Optional[str] = None,
        gemini_image_gen_model: Optional[str] = None, openai_image_gen_model: Optional[str] = None,
        api_provider: Optional[str] = None,
    ) -> bool:
        """Xác minh bộ cấu hình ứng viên trước khi lưu; lỗi không thay đổi dữ liệu dự án."""
        from backend.services.ai_credentials_service import AiCredentialsService

        config = self.get_api_config(db, project_id)
        candidate = dict(config)
        if image_gen_source not in {"system", "gemini", "openai"}:
            raise ImageConfigurationValidationError("Nguồn cấu hình tạo ảnh không được hỗ trợ.")
        updates = {"image_gen_source": image_gen_source,
                   "api_provider": api_provider or config.get("api_provider") or "gemini"}
        if image_gen_source != "system":
            key = gemini_api_key if image_gen_source == "gemini" else openai_api_key
            model = gemini_image_gen_model if image_gen_source == "gemini" else openai_image_gen_model
            if key and key.strip():
                candidate[f"_{image_gen_source}_raw_key"] = key.strip()
                updates[f"{image_gen_source}_api_key"] = key.strip()
            if model is not None:
                candidate[f"{image_gen_source}_image_gen_model"] = model.strip()
                updates[f"{image_gen_source}_image_gen_model"] = model.strip()
        try:
            resolved = AiCredentialsService.resolve_image_configuration(
                source=image_gen_source, project_config=candidate)
            checked = AiCredentialsService.test_image_configuration(resolved)
        except Exception as exc:
            raise ImageConfigurationValidationError(str(exc)) from exc
        if checked["status"] != "success":
            raise ImageConfigurationValidationError(checked["message"])
        return self.repository.update_api_config(db=db, project_id=project_id, **updates)

    def test_project_connection(
        self, db: Session, project_id: int, image_gen_source: Optional[str] = None,
        api_key: Optional[str] = None, model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Kiểm tra nguồn đang xem bằng cùng quy tắc với bước lưu và tạo ảnh."""
        from backend.services.ai_credentials_service import AiCredentialsService

        config = dict(self.get_api_config(db, project_id))
        source = image_gen_source or config.get("image_gen_source") or "system"
        if source in {"gemini", "openai"}:
            if api_key and api_key.strip():
                config[f"_{source}_raw_key"] = api_key.strip()
            if model is not None:
                config[f"{source}_image_gen_model"] = model.strip()
        resolved = AiCredentialsService.resolve_image_configuration(source=source, project_config=config)
        return AiCredentialsService.test_image_configuration(resolved)
