"""
Module: backend.services.ai_session_service
Mục đích: Tầng dịch vụ nghiệp vụ cho lưu, cập nhật và mở lại các phiên làm việc AI theo dự án.
Ai gọi nó: `backend.api.v1.ai_sessions`.
Tại sao tồn tại: Xác thực an toàn ảnh tham chiếu Base64, tái sử dụng ảnh theo mã băm SHA-256,
kiểm tra quyền sở hữu mọi ID trong dự án và điều phối transaction nguyên tử trước khi commit.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Mã hóa, Bộ đệm, Hệ thống & Kiểu)
# ========================================================
# base64, binascii: Giải mã an toàn dữ liệu ảnh Base64 từ Data URL
import base64
import binascii
# hashlib: Tính mã băm SHA-256 chống lưu trùng lặp ảnh tham chiếu
import hashlib
# io: Đọc dữ liệu byte ảnh vào bộ nhớ để xác minh qua Pillow
import io
# os: Đọc giới hạn dung lượng tải lên từ biến môi trường
import os
# typing: Khai báo kiểu danh sách, từ điển và giá trị tùy chọn
from typing import Any, Dict, List, Optional, Tuple

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# PIL: Xác minh ảnh giải mã là tệp ảnh hợp lệ và không vượt giới hạn điểm ảnh
from PIL import Image, UnidentifiedImageError
# sqlalchemy: Phiên làm việc cơ sở dữ liệu và bắt lỗi toàn vẹn UNIQUE
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Repository & Schema)
# ========================================================
# naming: Khóa so sánh chuẩn hóa tên và ngoại lệ trùng tên
from backend.core.naming import DuplicateNameError, name_comparison_key
# AiSessionRepository: Kho lưu trữ phiên AI và liên kết ảnh kết quả
from backend.repositories.ai_session_repository import AiSessionRepository
# AiSessionUpsertRequest: Lược đồ dữ liệu yêu cầu tạo/cập nhật phiên
from backend.schemas.ai_session import AiSessionUpsertRequest

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# Giới hạn dung lượng tối đa cho ảnh tham chiếu giải mã (mặc định 15 MB) và giới hạn điểm ảnh
MAX_REFERENCE_IMAGE_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
MAX_REFERENCE_IMAGE_BYTES = MAX_REFERENCE_IMAGE_MB * 1024 * 1024
MAX_REFERENCE_IMAGE_PIXELS = 8192 * 8192
ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP", "GIF", "BMP"}


class AiSessionValidationError(ValueError):
    """Ngoại lệ khi dữ liệu đầu vào phiên AI không hợp lệ hoặc vi phạm quyền sở hữu trong dự án."""


class AiSessionNotFoundError(LookupError):
    """Ngoại lệ khi không tìm thấy phiên AI trong phạm vi dự án."""


def decode_and_validate_reference_image(data_url: str) -> Tuple[bytes, str]:
    """
    Giải mã và xác minh chuỗi Data URL ảnh tham chiếu một cách an toàn.
    - Kiểm tra dung lượng tối đa trước và sau khi giải mã Base64.
    - Xác minh bằng Pillow để chắc chắn là ảnh hợp lệ thuộc định dạng cho phép.

    @param data_url Chuỗi `data:image/...;base64,...` từ frontend.
    @returns Bộ `(raw_bytes, extension)` gồm dữ liệu byte ảnh và đuôi tệp chuẩn hóa.
    """
    header, sep, b64_payload = data_url.partition(",")
    if not sep or ";base64" not in header.lower():
        raise AiSessionValidationError("Ảnh tham chiếu không đúng định dạng Data URL Base64.")

    compact_b64 = "".join(b64_payload.split())
    estimated_bytes = (len(compact_b64) * 3) // 4
    if estimated_bytes > MAX_REFERENCE_IMAGE_BYTES:
        raise AiSessionValidationError(
            f"Dung lượng ảnh tham chiếu vượt quá giới hạn cho phép ({MAX_REFERENCE_IMAGE_MB}MB)."
        )

    try:
        raw_bytes = base64.b64decode(compact_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AiSessionValidationError("Dữ liệu Base64 của ảnh tham chiếu không hợp lệ.") from exc

    if not raw_bytes:
        raise AiSessionValidationError("Ảnh tham chiếu rỗng, không thể lưu.")
    if len(raw_bytes) > MAX_REFERENCE_IMAGE_BYTES:
        raise AiSessionValidationError(
            f"Dung lượng ảnh tham chiếu vượt quá giới hạn cho phép ({MAX_REFERENCE_IMAGE_MB}MB)."
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width <= 0 or height <= 0 or (width * height) > MAX_REFERENCE_IMAGE_PIXELS:
                raise AiSessionValidationError("Kích thước ảnh tham chiếu vượt giới hạn an toàn.")
            img_format = (img.format or "").upper()
            if img_format not in ALLOWED_IMAGE_FORMATS:
                raise AiSessionValidationError("Định dạng ảnh tham chiếu không được hỗ trợ.")
            img.verify()
    except AiSessionValidationError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AiSessionValidationError("Tệp ảnh tham chiếu bị hỏng hoặc không phải định dạng ảnh hợp lệ.") from exc

    ext = "jpg" if img_format == "JPEG" else img_format.lower()
    return raw_bytes, ext


class AiSessionService:
    """
    Dịch vụ điều phối toàn bộ nghiệp vụ lưu trữ và khôi phục Phiên làm việc AI theo dự án.
    Đảm bảo toàn vẹn giao dịch (atomic commit/rollback) và không thay đổi cấu hình AI của dự án.
    """

    def __init__(self, repository: Optional[AiSessionRepository] = None):
        """Khởi tạo dịch vụ với kho lưu trữ có thể tiêm khi kiểm thử."""
        self.repository = repository or AiSessionRepository()

    def list_sessions(self, db: Session, project_id: int) -> List[Dict[str, Any]]:
        """Lấy danh sách tóm tắt các phiên AI thuộc về dự án."""
        return self.repository.list_by_project(db, project_id)

    def get_session(self, db: Session, project_id: int, session_id: int) -> Dict[str, Any]:
        """Lấy chi tiết đầy đủ một phiên AI thuộc dự án; báo lỗi nếu không tồn tại."""
        session = self.repository.get_detail_by_project(db, project_id, session_id)
        if not session:
            raise AiSessionNotFoundError("Không tìm thấy phiên AI trong dự án này.")
        return session

    def _resolve_reference_sprite_in_tx(
        self,
        db: Session,
        project_id: int,
        session_name: str,
        reference_image: Optional[str],
    ) -> Optional[int]:
        """Giải mã ảnh tham chiếu (nếu có) và tái sử dụng hoặc tạo mới bản ghi trong `project_sprites`."""
        if not reference_image:
            return None

        raw_bytes, ext = decode_and_validate_reference_image(reference_image)
        file_hash = hashlib.sha256(raw_bytes).hexdigest()
        existing_id = self.repository.find_raw_sprite_by_hash_in_tx(db, project_id, file_hash)
        if existing_id is not None:
            return existing_id

        safe_prefix = session_name[:180].strip() or "phien_ai"
        sprite_name = f"{safe_prefix} - ảnh tham chiếu.{ext}"
        return self.repository.insert_reference_sprite_in_tx(
            db=db,
            project_id=project_id,
            name=sprite_name,
            file_hash=file_hash,
            raw_image_bytes=raw_bytes,
            metadata={
                "source": "ai_session_reference",
                "file_hash": file_hash,
                "size_bytes": len(raw_bytes),
            },
        )

    def _verify_output_sprites_ownership(
        self,
        db: Session,
        project_id: int,
        output_sprite_ids: List[int],
    ) -> None:
        """Kiểm tra toàn bộ mã ảnh kết quả đều tồn tại và thuộc đúng dự án (chống liên kết chéo dự án)."""
        if not output_sprite_ids:
            return
        owned_ids = self.repository.find_project_sprite_ids(db, project_id, output_sprite_ids)
        missing_ids = [sid for sid in output_sprite_ids if sid not in owned_ids]
        if missing_ids:
            raise AiSessionValidationError(
                "Một hoặc nhiều ảnh kết quả không thuộc dự án này hoặc không còn tồn tại trong kho."
            )

    def _analysis_fields(self, db: Session, project_id: int, payload: AiSessionUpsertRequest, session_id: Optional[int] = None) -> Dict[str, Any]:
        """Chỉ ghi dữ liệu Phân tích khi client gửi trường mới; giữ bản lưu khi client cũ cập nhật."""
        fields = payload.model_fields_set
        if not {"analysis_image", "analysis_snapshot"}.intersection(fields):
            return {}
        previous = self.get_session(db, project_id, session_id) if session_id is not None else {}
        sprite_id = previous.get("analysis_sprite_id")
        if "analysis_image" in fields:
            sprite_id = self._resolve_reference_sprite_in_tx(db, project_id, payload.name + " - Phân tích", payload.analysis_image)
        snapshot = payload.analysis_snapshot if "analysis_snapshot" in fields else previous.get("analysis_snapshot")
        return {"analysis_sprite_id": sprite_id, "analysis_snapshot": snapshot if snapshot is not None else {}}

    def delete_session(self, db: Session, project_id: int, session_id: int) -> None:
        """Xoá phiên thuộc dự án cùng liên kết, tuyệt đối giữ nguyên mọi ảnh trong kho."""
        try:
            if not self.repository.delete_session_in_project_in_tx(db, project_id, session_id):
                raise AiSessionNotFoundError("Không tìm thấy phiên AI trong dự án này.")
            db.commit()
        except Exception:
            db.rollback()
            raise

    def create_session(
        self,
        db: Session,
        project_id: int,
        payload: AiSessionUpsertRequest,
    ) -> Dict[str, Any]:
        """Tạo mới phiên AI, ảnh tham chiếu (nếu cần) và liên kết ảnh kết quả trong cùng một transaction."""
        norm_key = name_comparison_key(payload.name)
        try:
            if self.repository.exists_by_normalized_name(db, project_id, norm_key):
                raise DuplicateNameError(f"Tên phiên '{payload.name}' đã tồn tại trong dự án này.")
            self._verify_output_sprites_ownership(db, project_id, payload.output_sprite_ids)
            reference_sprite_id = self._resolve_reference_sprite_in_tx(
                db, project_id, payload.name, payload.reference_image
            )
            session_id = self.repository.create_session_in_tx(
                db=db,
                project_id=project_id,
                name=payload.name,
                normalized_name=norm_key,
                reference_sprite_id=reference_sprite_id,
                analysis_data=payload.analysis_data,
                prompt=payload.prompt,
                **self._analysis_fields(db, project_id, payload),
            )
            self.repository.replace_session_sprites_in_tx(db, session_id, payload.output_sprite_ids)
            db.commit()
            return {"id": session_id, "project_id": project_id, "name": payload.name}
        except IntegrityError as exc:
            db.rollback()
            raise DuplicateNameError(f"Tên phiên '{payload.name}' đã tồn tại trong dự án này.") from exc
        except Exception:
            db.rollback()
            raise

    def update_session(
        self,
        db: Session,
        project_id: int,
        session_id: int,
        payload: AiSessionUpsertRequest,
    ) -> Dict[str, Any]:
        """Cập nhật nguyên tử phiên AI và thay thế danh sách liên kết ảnh kết quả trong cùng một transaction."""
        norm_key = name_comparison_key(payload.name)
        try:
            if not self.repository.session_exists_in_project(db, project_id, session_id):
                raise AiSessionNotFoundError("Không tìm thấy phiên AI cần cập nhật trong dự án này.")
            if self.repository.exists_by_normalized_name(db, project_id, norm_key, exclude_id=session_id):
                raise DuplicateNameError(f"Tên phiên '{payload.name}' đã tồn tại trong dự án này.")

            self._verify_output_sprites_ownership(db, project_id, payload.output_sprite_ids)
            reference_sprite_id = self._resolve_reference_sprite_in_tx(
                db, project_id, payload.name, payload.reference_image
            )
            updated = self.repository.update_session_in_tx(
                db=db,
                project_id=project_id,
                session_id=session_id,
                name=payload.name,
                normalized_name=norm_key,
                reference_sprite_id=reference_sprite_id,
                analysis_data=payload.analysis_data,
                prompt=payload.prompt,
                update_analysis=bool({"analysis_image", "analysis_snapshot"}.intersection(payload.model_fields_set)),
                **self._analysis_fields(db, project_id, payload, session_id),
            )
            if not updated:
                raise AiSessionNotFoundError("Không tìm thấy phiên AI cần cập nhật trong dự án này.")

            self.repository.replace_session_sprites_in_tx(db, session_id, payload.output_sprite_ids)
            db.commit()
            return {"id": session_id, "project_id": project_id, "name": payload.name}
        except IntegrityError as exc:
            db.rollback()
            raise DuplicateNameError(f"Tên phiên '{payload.name}' đã tồn tại trong dự án này.") from exc
        except Exception:
            db.rollback()
            raise
