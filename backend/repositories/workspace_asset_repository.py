"""
Module: backend.repositories.workspace_asset_repository
Mục đích: Tầng Repository nền tảng cho 2 kho lưu trữ Workspace độc lập:
- `WorkspaceSingleRepository`: Kho Xử lý ảnh đơn (`workspace_single_sprites`, chỉ lưu `image_data` hiện tại).
- `WorkspaceSheetRepository`: Kho Xử lý ảnh Sheet & Frame (`workspace_sheet_packs` quản lý bộ ảnh,
  `workspace_sheet_frames` lưu trực tiếp dữ liệu nhị phân từng frame).
Ai gọi nó: `backend.services.sprite_workspace_service`.
Tại sao tồn tại: Tách biệt dữ liệu Workspace khỏi `project_sprites` (Kho Tạo ảnh AI & Phiên AI)
và loại bỏ lưu trùng ảnh gốc / sheet ghép lại.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Mã hóa & Kiểu dữ liệu)
# ========================================================
# hashlib: Tính mã băm SHA-256 cho ảnh đơn và bộ frame
import hashlib
# typing: Khai báo kiểu danh sách, từ điển và giá trị tùy chọn
from typing import Any, Dict, List, Optional

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# sqlalchemy: Thực thi SQL tham số hóa và xử lý IntegrityError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Base Repository, Naming & Serializers)
# ========================================================
# naming: Chuẩn hóa tên Unicode NFC và kiểm tra trùng tên dùng chung
from backend.core.naming import (
    PROJECT_NAME_MAX_LENGTH,
    DuplicateNameError,
    name_comparison_key,
    normalize_display_name,
)
# BaseRepository: Lớp cơ sở chuẩn hóa CRUD Repository
from .base import BaseRepository
# safe_json_dumps / safe_json_loads: Tuần tự hóa an toàn cột JSON giữa Python và CSDL
from .serializers import safe_json_dumps, safe_json_loads

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# (Không áp dụng cho file backend)


def _compute_hash(data: Optional[bytes]) -> Optional[str]:
    """Tính mã băm SHA-256 cho dữ liệu ảnh nhị phân nếu không rỗng."""
    return hashlib.sha256(data).hexdigest() if data else None


def compute_frames_bundle_hash(frames: List[Dict[str, Any]]) -> Optional[str]:
    """
    Tính mã băm SHA-256 đại diện cho toàn bộ danh sách frame theo thứ tự ổn định,
    phù hợp với mô hình chỉ lưu từng frame rời mà không ghép lại thành tấm Sheet tổng.
    """
    if not frames:
        return None
    hasher = hashlib.sha256()
    ordered = sorted(
        enumerate(frames, start=1),
        key=lambda pair: (int(pair[1].get("index", pair[0])), pair[0]),
    )
    for pos, item in ordered:
        frame_bytes = item.get("bytes") or b""
        frame_index = int(item.get("index", pos))
        hasher.update(f"{frame_index}:{len(frame_bytes)}:".encode("ascii"))
        hasher.update(frame_bytes)
        hasher.update(b"|")
    return hasher.hexdigest()


class WorkspaceSingleRepository(BaseRepository):
    """
    Kho lưu trữ nền tảng cho Ảnh đơn (`workspace_single_sprites`).
    Chỉ lưu ảnh hiện tại tại thời điểm người dùng bấm Lưu (`image_data`), không lưu ảnh gốc riêng.
    """

    @staticmethod
    def _format_single_row(row: Any, *, is_duplicate: Optional[bool] = None) -> Dict[str, Any]:
        """Chuẩn hóa bản ghi ảnh đơn trả về cho tầng Service/API (không bao gồm BLOB)."""
        record = dict(row)
        raw_meta = safe_json_loads(record.pop("processing_metadata", None), default={})
        meta = raw_meta if isinstance(raw_meta, dict) else {}
        created_at = record.get("created_at")
        updated_at = record.get("updated_at")
        summary = {
            "id": int(record["id"]),
            "project_id": int(record["project_id"]),
            "name": record["name"],
            "file_hash": record.get("file_hash"),
            "width": meta.get("width"),
            "height": meta.get("height"),
            "format": meta.get("format"),
            "has_alpha": meta.get("has_alpha"),
            "image_bytes_size": int(record.get("image_bytes_size") or meta.get("size_bytes") or 0),
            "metadata": meta,
            "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
            "updated_at": updated_at.isoformat() if hasattr(updated_at, "isoformat") else updated_at,
        }
        if is_duplicate is not None:
            summary["is_duplicate"] = is_duplicate
        return summary

    def get_all(self, db: Session) -> List[Dict[str, Any]]:
        """Lấy toàn bộ danh sách ảnh đơn Workspace (không kèm BLOB)."""
        sql = text("SELECT id, project_id, name, file_hash, created_at, updated_at FROM workspace_single_sprites ORDER BY id DESC;")
        return [dict(row) for row in db.execute(sql).mappings().all()]

    def list_by_project(self, db: Session, project_id: int) -> List[Dict[str, Any]]:
        """Lấy danh sách ảnh đơn đã lưu của một dự án, mới nhất lên đầu (tương thích MySQL & SQLite)."""
        sql = text("""
            SELECT
                id,
                project_id,
                name,
                file_hash,
                processing_metadata,
                LENGTH(image_data) AS image_bytes_size,
                created_at,
                updated_at
            FROM workspace_single_sprites
            WHERE project_id = :project_id
            ORDER BY id DESC;
        """)
        rows = db.execute(sql, {"project_id": project_id}).mappings().all()
        return [self._format_single_row(row) for row in rows]

    def get_by_id(self, db: Session, entity_id: int) -> Optional[Dict[str, Any]]:
        """Lấy thông tin cơ bản ảnh đơn theo ID."""
        sql = text("""
            SELECT
                id,
                project_id,
                name,
                file_hash,
                processing_metadata,
                LENGTH(image_data) AS image_bytes_size,
                created_at,
                updated_at
            FROM workspace_single_sprites
            WHERE id = :id
            LIMIT 1;
        """)
        row = db.execute(sql, {"id": entity_id}).mappings().first()
        return self._format_single_row(row) if row else None

    def get_by_id_in_project(self, db: Session, single_id: int, project_id: int) -> Optional[Dict[str, Any]]:
        """Lấy thông tin ảnh đơn theo ID trong đúng phạm vi dự án."""
        sql = text("""
            SELECT
                id,
                project_id,
                name,
                file_hash,
                processing_metadata,
                LENGTH(image_data) AS image_bytes_size,
                created_at,
                updated_at
            FROM workspace_single_sprites
            WHERE id = :id AND project_id = :project_id
            LIMIT 1;
        """)
        row = db.execute(sql, {"id": single_id, "project_id": project_id}).mappings().first()
        return self._format_single_row(row) if row else None

    def get_image_bytes(self, db: Session, single_id: int, project_id: int) -> Optional[bytes]:
        """Đọc dữ liệu nhị phân `image_data` của một ảnh đơn thuộc đúng dự án."""
        sql = text("""
            SELECT image_data
            FROM workspace_single_sprites
            WHERE id = :id AND project_id = :project_id
            LIMIT 1;
        """)
        row = db.execute(sql, {"id": single_id, "project_id": project_id}).first()
        return row[0] if row else None

    def get_by_hash(self, db: Session, project_id: int, file_hash: str) -> Optional[Dict[str, Any]]:
        """Tìm bản ghi ảnh đơn theo mã băm SHA-256 trong cùng dự án."""
        sql = text("""
            SELECT
                id,
                project_id,
                name,
                file_hash,
                processing_metadata,
                LENGTH(image_data) AS image_bytes_size,
                created_at,
                updated_at
            FROM workspace_single_sprites
            WHERE project_id = :project_id AND file_hash = :file_hash
            LIMIT 1;
        """)
        row = db.execute(sql, {"project_id": project_id, "file_hash": file_hash}).mappings().first()
        return dict(row) if row else None

    def exists_by_normalized_name(
        self,
        db: Session,
        project_id: int,
        normalized_key: str,
        exclude_id: Optional[int] = None,
    ) -> bool:
        """Kiểm tra tên ảnh đơn đã tồn tại trong dự án theo chuẩn Unicode NFC + không phân biệt hoa/thường."""
        sql = text("SELECT id, name FROM workspace_single_sprites WHERE project_id = :project_id;")
        rows = db.execute(sql, {"project_id": project_id}).mappings().all()
        for row in rows:
            if exclude_id is not None and int(row["id"]) == int(exclude_id):
                continue
            if name_comparison_key(row["name"] or "") == normalized_key:
                return True
        return False

    def create(self, db: Session, **kwargs) -> Dict[str, Any]:
        """Tạo bản ghi ảnh đơn qua giao diện BaseRepository."""
        return self.save_single(
            db=db,
            project_id=kwargs["project_id"],
            name=kwargs.get("name", "sprite_single.png"),
            image_bytes=kwargs["image_bytes"],
            metadata=kwargs.get("metadata"),
        )

    def delete(self, db: Session, entity_id: int) -> bool:
        """Xóa bản ghi ảnh đơn theo ID."""
        result = db.execute(text("DELETE FROM workspace_single_sprites WHERE id = :id;"), {"id": entity_id})
        db.commit()
        return result.rowcount > 0

    def save_single(
        self,
        db: Session,
        project_id: int,
        name: str,
        image_bytes: bytes,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Lưu ảnh đơn hiện tại vào bảng `workspace_single_sprites`:
        - Chuẩn hóa tên theo bộ naming dùng chung.
        - Chống trùng nhị phân theo `project_id, file_hash`.
        - Chặn trùng tên trong cùng dự án khi ảnh khác nội dung.
        """
        if not image_bytes:
            raise ValueError("Dữ liệu ảnh đơn không được rỗng.")

        clean_name = normalize_display_name(
            name if isinstance(name, str) else "",
            max_length=PROJECT_NAME_MAX_LENGTH,
            label="Tên ảnh",
        )
        file_hash = _compute_hash(image_bytes)
        existing = self.get_by_hash(db, project_id, file_hash) if file_hash else None
        if existing:
            return self._format_single_row(existing, is_duplicate=True)

        norm_key = name_comparison_key(clean_name)
        if self.exists_by_normalized_name(db, project_id, norm_key):
            raise DuplicateNameError(f"Tên ảnh '{clean_name}' đã tồn tại trong dự án này.")

        meta_dict = dict(metadata or {})
        if file_hash and "file_hash" not in meta_dict:
            meta_dict["file_hash"] = file_hash
        meta_json = safe_json_dumps(meta_dict)

        insert_sql = text("""
            INSERT INTO workspace_single_sprites (
                project_id, name, file_hash, image_data, processing_metadata
            )
            VALUES (
                :project_id, :name, :file_hash, :image_data, :processing_metadata
            );
        """)
        try:
            result = db.execute(insert_sql, {
                "project_id": project_id,
                "name": clean_name,
                "file_hash": file_hash,
                "image_data": image_bytes,
                "processing_metadata": meta_json,
            })
            db.commit()
            saved = self.get_by_id_in_project(db, int(result.lastrowid), project_id)
            if saved:
                saved["is_duplicate"] = False
                return saved
            return {
                "id": int(result.lastrowid),
                "project_id": project_id,
                "name": clean_name,
                "file_hash": file_hash,
                "image_bytes_size": len(image_bytes),
                "metadata": meta_dict,
                "is_duplicate": False,
            }
        except IntegrityError:
            db.rollback()
            existing = self.get_by_hash(db, project_id, file_hash) if file_hash else None
            if existing:
                return self._format_single_row(existing, is_duplicate=True)
            raise


class WorkspaceSheetRepository(BaseRepository):
    """
    Kho lưu trữ nền tảng cho Bộ Frame Sheet (`workspace_sheet_packs`, `workspace_sheet_frames`).
    `workspace_sheet_packs` chỉ lưu thông tin quản lý; từng frame lưu trực tiếp trong `workspace_sheet_frames`.
    """

    @staticmethod
    def _format_pack_row(row: Any, *, is_duplicate: Optional[bool] = None) -> Dict[str, Any]:
        """Chuẩn hóa thông tin quản lý bộ ảnh Sheet trả về cho Service/API (không kèm BLOB)."""
        record = dict(row)
        raw_meta = safe_json_loads(record.pop("processing_metadata", None), default={})
        meta = raw_meta if isinstance(raw_meta, dict) else {}
        created_at = record.get("created_at")
        updated_at = record.get("updated_at")
        preview_frame_id = record.get("preview_frame_id")
        summary = {
            "id": int(record["id"]),
            "project_id": int(record["project_id"]),
            "name": record["name"],
            "folder_name": record.get("folder_name") or record["name"],
            "file_hash": record.get("file_hash"),
            "frame_count": int(record.get("frame_count") or meta.get("frame_count") or 0),
            "preview_frame_id": int(preview_frame_id) if preview_frame_id is not None else None,
            "frame_width": meta.get("frame_width"),
            "frame_height": meta.get("frame_height"),
            "rows": meta.get("rows"),
            "columns": meta.get("columns"),
            "fps": meta.get("fps"),
            "auto_anchor": bool(meta.get("auto_anchor", False)),
            "is_batch_resized": bool(meta.get("is_batch_resized", False)),
            "metadata": meta,
            "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
            "updated_at": updated_at.isoformat() if hasattr(updated_at, "isoformat") else updated_at,
        }
        if is_duplicate is not None:
            summary["is_duplicate"] = is_duplicate
        return summary

    def get_all(self, db: Session) -> List[Dict[str, Any]]:
        """Lấy danh sách thông tin quản lý các bộ frame Workspace."""
        sql = text("SELECT id, project_id, name, folder_name, file_hash, created_at, updated_at FROM workspace_sheet_packs ORDER BY id DESC;")
        return [dict(row) for row in db.execute(sql).mappings().all()]

    def list_by_project(self, db: Session, project_id: int) -> List[Dict[str, Any]]:
        """Lấy danh sách bộ frame Sheet đã lưu của dự án (kèm số lượng frame và frame xem trước)."""
        sql = text("""
            SELECT
                p.id,
                p.project_id,
                p.name,
                p.folder_name,
                p.file_hash,
                p.processing_metadata,
                p.created_at,
                p.updated_at,
                (SELECT COUNT(*) FROM workspace_sheet_frames f WHERE f.pack_id = p.id) AS frame_count,
                (
                    SELECT f2.id FROM workspace_sheet_frames f2
                    WHERE f2.pack_id = p.id
                    ORDER BY f2.frame_index ASC, f2.id ASC
                    LIMIT 1
                ) AS preview_frame_id
            FROM workspace_sheet_packs p
            WHERE p.project_id = :project_id
            ORDER BY p.id DESC;
        """)
        rows = db.execute(sql, {"project_id": project_id}).mappings().all()
        return [self._format_pack_row(row) for row in rows]

    def get_by_id(self, db: Session, entity_id: int) -> Optional[Dict[str, Any]]:
        """Lấy thông tin quản lý bộ frame theo ID."""
        sql = text("""
            SELECT id, project_id, name, folder_name, file_hash, processing_metadata, created_at, updated_at
            FROM workspace_sheet_packs
            WHERE id = :id
            LIMIT 1;
        """)
        row = db.execute(sql, {"id": entity_id}).mappings().first()
        return dict(row) if row else None

    def get_by_id_in_project(self, db: Session, pack_id: int, project_id: int) -> Optional[Dict[str, Any]]:
        """Lấy thông tin quản lý bộ frame thuộc đúng dự án."""
        sql = text("""
            SELECT
                p.id,
                p.project_id,
                p.name,
                p.folder_name,
                p.file_hash,
                p.processing_metadata,
                p.created_at,
                p.updated_at,
                (SELECT COUNT(*) FROM workspace_sheet_frames f WHERE f.pack_id = p.id) AS frame_count,
                (
                    SELECT f2.id FROM workspace_sheet_frames f2
                    WHERE f2.pack_id = p.id
                    ORDER BY f2.frame_index ASC, f2.id ASC
                    LIMIT 1
                ) AS preview_frame_id
            FROM workspace_sheet_packs p
            WHERE p.id = :pack_id AND p.project_id = :project_id
            LIMIT 1;
        """)
        row = db.execute(sql, {"pack_id": pack_id, "project_id": project_id}).mappings().first()
        return self._format_pack_row(row) if row else None

    def get_by_hash(self, db: Session, project_id: int, file_hash: str) -> Optional[Dict[str, Any]]:
        """Tìm bộ frame theo mã băm SHA-256 trong cùng dự án."""
        sql = text("""
            SELECT id, project_id, name, folder_name, file_hash, processing_metadata
            FROM workspace_sheet_packs
            WHERE project_id = :project_id AND file_hash = :file_hash
            LIMIT 1;
        """)
        row = db.execute(sql, {"project_id": project_id, "file_hash": file_hash}).mappings().first()
        return dict(row) if row else None

    def exists_by_normalized_name(
        self,
        db: Session,
        project_id: int,
        normalized_key: str,
        exclude_id: Optional[int] = None,
    ) -> bool:
        """Kiểm tra tên bộ ảnh Sheet đã tồn tại trong dự án theo chuẩn Unicode NFC + không phân biệt hoa/thường."""
        sql = text("SELECT id, name FROM workspace_sheet_packs WHERE project_id = :project_id;")
        rows = db.execute(sql, {"project_id": project_id}).mappings().all()
        for row in rows:
            if exclude_id is not None and int(row["id"]) == int(exclude_id):
                continue
            if name_comparison_key(row["name"] or "") == normalized_key:
                return True
        return False

    def get_pack_frames(self, db: Session, pack_id: int, project_id: int) -> List[Dict[str, Any]]:
        """Lấy danh sách các frame cắt rời thuộc một bộ ảnh trong đúng dự án."""
        sql = text("""
            SELECT id, pack_id, project_id, frame_index, frame_name, frame_image_data, metadata, created_at
            FROM workspace_sheet_frames
            WHERE pack_id = :pack_id AND project_id = :project_id
            ORDER BY frame_index ASC, id ASC;
        """)
        return [dict(row) for row in db.execute(sql, {"pack_id": pack_id, "project_id": project_id}).mappings().all()]

    def get_pack_frames_metadata(self, db: Session, pack_id: int, project_id: int) -> List[Dict[str, Any]]:
        """Lấy danh sách metadata các frame của bộ ảnh (không tải cột BLOB)."""
        sql = text("""
            SELECT
                id,
                pack_id,
                project_id,
                frame_index,
                frame_name,
                LENGTH(frame_image_data) AS frame_bytes_size,
                metadata,
                created_at
            FROM workspace_sheet_frames
            WHERE pack_id = :pack_id AND project_id = :project_id
            ORDER BY frame_index ASC, id ASC;
        """)
        rows = db.execute(sql, {"pack_id": pack_id, "project_id": project_id}).mappings().all()
        items: List[Dict[str, Any]] = []
        for row in rows:
            record = dict(row)
            created_at = record.get("created_at")
            meta = safe_json_loads(record.get("metadata"), default={})
            items.append({
                "id": int(record["id"]),
                "pack_id": int(record["pack_id"]),
                "project_id": int(record["project_id"]),
                "frame_index": int(record["frame_index"]),
                "frame_name": record.get("frame_name") or f"frame_{record['frame_index']:03}.png",
                "frame_bytes_size": int(record.get("frame_bytes_size") or 0),
                "metadata": meta if isinstance(meta, dict) else {},
                "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
            })
        return items

    def get_frame_image_bytes(self, db: Session, frame_id: int, project_id: int) -> Optional[bytes]:
        """Đọc dữ liệu nhị phân PNG của một frame cắt rời thuộc đúng dự án."""
        sql = text("""
            SELECT frame_image_data
            FROM workspace_sheet_frames
            WHERE id = :id AND project_id = :project_id
            LIMIT 1;
        """)
        row = db.execute(sql, {"id": frame_id, "project_id": project_id}).first()
        return row[0] if row else None

    def create(self, db: Session, **kwargs) -> Dict[str, Any]:
        """Tạo mới bộ frame qua giao diện BaseRepository."""
        return self.save_sheet_pack(
            db=db,
            project_id=kwargs["project_id"],
            folder_name=kwargs.get("folder_name", "Mặc định"),
            sheet_name=kwargs.get("name", "sheet_pack"),
            frames=kwargs.get("frames", []),
            metadata=kwargs.get("metadata"),
        )

    def delete(self, db: Session, entity_id: int) -> bool:
        """Xóa nguyên tử bộ quản lý và toàn bộ frame con thuộc bộ đó."""
        try:
            db.execute(text("DELETE FROM workspace_sheet_frames WHERE pack_id = :pack_id;"), {"pack_id": entity_id})
            result = db.execute(text("DELETE FROM workspace_sheet_packs WHERE id = :id;"), {"id": entity_id})
            db.commit()
            return result.rowcount > 0
        except Exception:
            db.rollback()
            raise

    def save_sheet_pack(
        self,
        db: Session,
        project_id: int,
        folder_name: str,
        sheet_name: str,
        frames: List[Dict[str, Any]],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Lưu nguyên tử thông tin quản lý bộ ảnh vào `workspace_sheet_packs` và toàn bộ frame cắt rời
        vào `workspace_sheet_frames` (không lưu ảnh sheet gốc hoặc ảnh sheet ghép lại, không giới hạn số lượng frame).
        """
        if not frames:
            raise ValueError("Cần ít nhất 1 frame hợp lệ để lưu bộ ảnh Sheet.")
        if any(not item.get("bytes") for item in frames):
            raise ValueError("Mỗi frame lưu trữ phải có dữ liệu ảnh nhị phân hợp lệ.")

        clean_name = normalize_display_name(
            sheet_name if isinstance(sheet_name, str) else "",
            max_length=PROJECT_NAME_MAX_LENGTH,
            label="Tên bộ ảnh Sheet",
        )
        raw_folder = folder_name if isinstance(folder_name, str) and folder_name.strip() else clean_name
        clean_folder = normalize_display_name(raw_folder, max_length=150, label="Tên thư mục")

        file_hash = compute_frames_bundle_hash(frames)
        meta_dict = dict(metadata or {})
        if file_hash:
            meta_dict["file_hash"] = file_hash
        meta_dict["frame_count"] = len(frames)
        meta_json = safe_json_dumps(meta_dict)

        try:
            existing = self.get_by_hash(db, project_id, file_hash) if file_hash else None
            is_duplicate = bool(existing)
            if existing:
                pack_id = int(existing["id"])
                db.execute(
                    text("""
                        UPDATE workspace_sheet_packs
                        SET folder_name = :folder_name,
                            name = :name,
                            processing_metadata = :processing_metadata,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = :id AND project_id = :project_id;
                    """),
                    {
                        "id": pack_id,
                        "project_id": project_id,
                        "folder_name": clean_folder,
                        "name": clean_name,
                        "processing_metadata": meta_json,
                    },
                )
            else:
                norm_key = name_comparison_key(clean_name)
                if self.exists_by_normalized_name(db, project_id, norm_key):
                    raise DuplicateNameError(f"Tên bộ ảnh Sheet '{clean_name}' đã tồn tại trong dự án này.")
                try:
                    res = db.execute(
                        text("""
                            INSERT INTO workspace_sheet_packs (
                                project_id, name, folder_name, file_hash, processing_metadata
                            )
                            VALUES (
                                :project_id, :name, :folder_name, :file_hash, :processing_metadata
                            );
                        """),
                        {
                            "project_id": project_id,
                            "name": clean_name,
                            "folder_name": clean_folder,
                            "file_hash": file_hash,
                            "processing_metadata": meta_json,
                        },
                    )
                    pack_id = int(res.lastrowid)
                except IntegrityError:
                    db.rollback()
                    existing = self.get_by_hash(db, project_id, file_hash) if file_hash else None
                    if not existing:
                        raise
                    pack_id = int(existing["id"])
                    is_duplicate = True

            db.execute(text("DELETE FROM workspace_sheet_frames WHERE pack_id = :pack_id;"), {"pack_id": pack_id})
            insert_frame_sql = text("""
                INSERT INTO workspace_sheet_frames (
                    pack_id, project_id, frame_index, frame_name, frame_image_data, metadata
                )
                VALUES (
                    :pack_id, :project_id, :frame_index, :frame_name, :frame_image_data, :metadata
                );
            """)
            for pos, item in enumerate(frames, start=1):
                frame_index = int(item.get("index", pos))
                frame_meta = item.get("metadata") if item.get("metadata") is not None else (
                    {"size": item.get("size")} if item.get("size") is not None else None
                )
                db.execute(insert_frame_sql, {
                    "pack_id": pack_id,
                    "project_id": project_id,
                    "frame_index": frame_index,
                    "frame_name": item.get("name", f"frame_{frame_index:03}.png"),
                    "frame_image_data": item["bytes"],
                    "metadata": safe_json_dumps(frame_meta),
                })

            db.commit()
            return {
                "pack_id": pack_id,
                "folder_name": clean_folder,
                "sheet_name": clean_name,
                "frame_count": len(frames),
                "file_hash": file_hash,
                "is_duplicate": is_duplicate,
            }
        except Exception:
            db.rollback()
            raise
