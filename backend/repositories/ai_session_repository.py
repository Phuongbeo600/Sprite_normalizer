"""
Module: backend.repositories.ai_session_repository
Mục đích: Kho lưu trữ truy vấn CSDL (MySQL/SQLite) cho bảng `project_ai_sessions` và `project_ai_session_sprites`.
Ai gọi nó: `backend.services.ai_session_service`, `backend.repositories.sprite_repository`.
Tại sao tồn tại: Cô lập toàn bộ câu lệnh SQL tham số hóa, hỗ trợ ghi nguyên tử trong transaction do Service điều phối.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Thời gian & Kiểu dữ liệu)
# ========================================================
# datetime: Chuẩn hóa dấu thời gian sang chuỗi ISO-8601 thống nhất giữa MySQL và SQLite
from datetime import datetime
# typing: Khai báo kiểu danh sách, từ điển, tập hợp và giá trị tùy chọn
from typing import Any, Dict, Iterable, List, Optional, Set

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# sqlalchemy: Thực thi câu lệnh SQL tham số hóa, kiểm tra bảng và bắt ngoại lệ toàn vẹn
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Base Repository & Serializers)
# ========================================================
# BaseRepository: Lớp cơ sở chuẩn hóa mẫu Repository
from .base import BaseRepository
# naming: Khóa so sánh chuẩn hóa tên
from backend.core.naming import name_comparison_key
# safe_json_dumps, safe_json_loads: Đọc/ghi dữ liệu JSON an toàn
from .serializers import safe_json_dumps, safe_json_loads

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# (Không áp dụng cho file backend)


def _format_timestamp(value: Any) -> Optional[str]:
    """Chuyển đổi dấu thời gian CSDL sang chuỗi ISO-8601 nhất quán."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _has_ai_session_tables(db: Session) -> bool:
    """Kiểm tra an toàn xem bảng phiên AI đã tồn tại trên đúng kết nối giao dịch hiện tại chưa."""
    try:
        connection = db.connection() if hasattr(db, "connection") else db.get_bind()
        table_names = set(inspect(connection).get_table_names())
        return {"project_ai_sessions", "project_ai_session_sprites"} <= table_names
    except Exception:
        return False


class AiSessionRepository(BaseRepository):
    """
    Kho lưu trữ dữ liệu Phiên làm việc AI (AI Session Repository).
    Quản lý truy xuất và cập nhật bảng `project_ai_sessions` và bảng liên kết `project_ai_session_sprites`.
    """

    def get_all(self, db: Session) -> List[Dict[str, Any]]:
        """Lấy toàn bộ danh sách phiên AI trong hệ thống."""
        sql = text("""
            SELECT id, project_id, name, created_at, updated_at
            FROM project_ai_sessions
            ORDER BY updated_at DESC, id DESC;
        """)
        rows = db.execute(sql).mappings().all()
        return [self._serialize_summary(row) for row in rows]

    def get_by_id(self, db: Session, entity_id: int) -> Optional[Dict[str, Any]]:
        """Lấy thông tin cơ bản của một phiên AI theo mã định danh."""
        sql = text("""
            SELECT id, project_id, name, reference_sprite_id, analysis_data, prompt, created_at, updated_at
            FROM project_ai_sessions
            WHERE id = :id
            LIMIT 1;
        """)
        row = db.execute(sql, {"id": entity_id}).mappings().first()
        return dict(row) if row else None

    def create(self, db: Session, **kwargs) -> Dict[str, Any]:
        """Tạo mới một phiên AI và commit ngay (đáp ứng giao diện BaseRepository)."""
        session_id = self.create_session_in_tx(
            db=db,
            project_id=kwargs["project_id"],
            name=kwargs["name"],
            reference_sprite_id=kwargs.get("reference_sprite_id"),
            analysis_data=kwargs.get("analysis_data"),
            prompt=kwargs["prompt"],
        )
        db.commit()
        return {"id": session_id, "project_id": kwargs["project_id"], "name": kwargs["name"]}

    def delete(self, db: Session, entity_id: int) -> bool:
        """Xóa phiên AI theo ID (chỉ xóa liên kết ảnh, giữ nguyên ảnh trong kho)."""
        db.execute(text("DELETE FROM project_ai_session_sprites WHERE session_id = :id;"), {"id": entity_id})
        result = db.execute(text("DELETE FROM project_ai_sessions WHERE id = :id;"), {"id": entity_id})
        db.commit()
        return result.rowcount > 0

    @staticmethod
    def _serialize_summary(row: Any) -> Dict[str, Any]:
        """Định dạng dòng tóm tắt phiên AI cho API danh sách."""
        return {
            "id": int(row["id"]),
            "project_id": int(row["project_id"]),
            "name": row["name"],
            "created_at": _format_timestamp(row["created_at"]),
            "updated_at": _format_timestamp(row["updated_at"]),
        }

    def list_by_project(self, db: Session, project_id: int) -> List[Dict[str, Any]]:
        """Lấy danh sách các phiên AI thuộc về một dự án cụ thể."""
        sql = text("""
            SELECT id, project_id, name, created_at, updated_at
            FROM project_ai_sessions
            WHERE project_id = :project_id
            ORDER BY updated_at DESC, id DESC;
        """)
        rows = db.execute(sql, {"project_id": project_id}).mappings().all()
        return [self._serialize_summary(row) for row in rows]

    def get_detail_by_project(self, db: Session, project_id: int, session_id: int) -> Optional[Dict[str, Any]]:
        """
        Đọc chi tiết phiên AI trong phạm vi dự án, kèm kiểm tra tồn tại ảnh raw tham chiếu
        và danh sách ảnh kết quả (`outputs`) hiện có trong kho `project_sprites`.
        """
        session_sql = text("""
            SELECT
                s.id,
                s.project_id,
                s.name,
                s.prompt,
                s.reference_sprite_id,
                s.analysis_data,
                s.analysis_sprite_id,
                s.analysis_snapshot,
                s.created_at,
                s.updated_at,
                (ref.id IS NOT NULL AND ref.project_id = s.project_id AND ref.raw_image_data IS NOT NULL) AS ref_has_raw,
                (original.id IS NOT NULL AND original.project_id = s.project_id AND original.raw_image_data IS NOT NULL) AS analysis_has_raw
            FROM project_ai_sessions s
            LEFT JOIN project_sprites ref ON ref.id = s.reference_sprite_id
            LEFT JOIN project_sprites original ON original.id = s.analysis_sprite_id
            WHERE s.id = :session_id AND s.project_id = :project_id
            LIMIT 1;
        """)
        row = db.execute(session_sql, {"session_id": session_id, "project_id": project_id}).mappings().first()
        if not row:
            return None

        outputs_sql = text("""
            SELECT
                sp.id,
                sp.name,
                (sp.raw_image_data IS NOT NULL) AS has_raw,
                (sp.processed_image_data IS NOT NULL) AS has_processed,
                (SELECT COUNT(*) FROM sprite_frames sf WHERE sf.sprite_id = sp.id) AS frame_count
            FROM project_ai_session_sprites link
            INNER JOIN project_sprites sp ON sp.id = link.sprite_id
            WHERE link.session_id = :session_id AND sp.project_id = :project_id
            ORDER BY link.id ASC;
        """)
        output_rows = db.execute(outputs_sql, {"session_id": session_id, "project_id": project_id}).mappings().all()
        outputs = [
            {
                "id": int(item["id"]),
                "name": item["name"],
                "has_raw": bool(item["has_raw"]),
                "has_processed": bool(item["has_processed"]),
                "frame_count": int(item["frame_count"] or 0),
            }
            for item in output_rows
        ]

        raw_analysis = row["analysis_data"]
        analysis_data = safe_json_loads(raw_analysis, default=None) if isinstance(raw_analysis, str) else raw_analysis
        reference_sprite_id = int(row["reference_sprite_id"]) if (row["reference_sprite_id"] is not None and bool(row["ref_has_raw"])) else None

        return {
            "id": int(row["id"]),
            "project_id": int(row["project_id"]),
            "name": row["name"],
            "prompt": row["prompt"],
            "reference_sprite_id": reference_sprite_id,
            "analysis_data": analysis_data,
            "analysis_sprite_id": int(row["analysis_sprite_id"]) if row["analysis_sprite_id"] is not None and row["analysis_has_raw"] else None,
            "analysis_snapshot": safe_json_loads(row["analysis_snapshot"], default=None) if isinstance(row["analysis_snapshot"], str) else row["analysis_snapshot"],
            "outputs": outputs,
            "created_at": _format_timestamp(row["created_at"]),
            "updated_at": _format_timestamp(row["updated_at"]),
        }

    def session_exists_in_project(self, db: Session, project_id: int, session_id: int) -> bool:
        """Kiểm tra phiên AI có tồn tại và thuộc đúng dự án hay không."""
        sql = text("SELECT 1 FROM project_ai_sessions WHERE id = :session_id AND project_id = :project_id LIMIT 1;")
        return db.execute(sql, {"session_id": session_id, "project_id": project_id}).first() is not None

    def delete_session_in_project_in_tx(self, db: Session, project_id: int, session_id: int) -> bool:
        """Xoá trong transaction của service, giới hạn cả phiên và liên kết theo dự án."""
        params = {"session_id": session_id, "project_id": project_id}
        db.execute(text("""
            DELETE FROM project_ai_session_sprites WHERE session_id = :session_id
            AND EXISTS (SELECT 1 FROM project_ai_sessions WHERE id = :session_id AND project_id = :project_id)
        """), params)
        result = db.execute(text("DELETE FROM project_ai_sessions WHERE id = :session_id AND project_id = :project_id"), params)
        return result.rowcount > 0

    def exists_by_normalized_name(
        self,
        db: Session,
        project_id: int,
        normalized_name: str,
        exclude_id: Optional[int] = None,
    ) -> bool:
        """Kiểm tra tên chuẩn hóa đã tồn tại trong cùng dự án hay chưa (loại trừ phiên đang sửa nếu có)."""
        params: Dict[str, Any] = {
            "project_id": project_id,
            "normalized_name": normalized_name,
        }
        exclude_clause = ""
        if exclude_id is not None:
            exclude_clause = " AND id != :exclude_id"
            params["exclude_id"] = exclude_id
        sql = text(
            "SELECT 1 FROM project_ai_sessions "
            "WHERE project_id = :project_id AND normalized_name = :normalized_name"
            f"{exclude_clause} LIMIT 1;"
        )
        return db.execute(sql, params).first() is not None

    def find_project_sprite_ids(self, db: Session, project_id: int, sprite_ids: Iterable[int]) -> Set[int]:
        """Trả về tập các mã sprite thực sự tồn tại và thuộc về đúng `project_id`."""
        ids = list(sprite_ids)
        if not ids:
            return set()
        placeholders = ", ".join(f":id_{idx}" for idx in range(len(ids)))
        params: Dict[str, Any] = {"project_id": project_id}
        for idx, sid in enumerate(ids):
            params[f"id_{idx}"] = sid
        sql = text(f"SELECT id FROM project_sprites WHERE project_id = :project_id AND id IN ({placeholders});")
        return {int(row[0]) for row in db.execute(sql, params).all()}

    def find_raw_sprite_by_hash_in_tx(self, db: Session, project_id: int, file_hash: str) -> Optional[int]:
        """Tìm mã sprite có sẵn ảnh gốc (`raw_image_data`) trùng mã băm SHA-256 trong cùng dự án."""
        sql = text("""
            SELECT id
            FROM project_sprites
            WHERE project_id = :project_id AND file_hash = :file_hash AND raw_image_data IS NOT NULL
            LIMIT 1;
        """)
        row = db.execute(sql, {"project_id": project_id, "file_hash": file_hash}).first()
        return int(row[0]) if row else None

    def insert_reference_sprite_in_tx(
        self,
        db: Session,
        project_id: int,
        name: str,
        file_hash: str,
        raw_image_bytes: bytes,
        metadata: Dict[str, Any],
    ) -> int:
        """
        Lưu ảnh tham chiếu mới vào bảng `project_sprites` trong giao dịch hiện tại (chưa commit).
        Sử dụng savepoint để xử lý an toàn trường hợp hai yêu cầu chèn trùng mã băm đồng thời.
        """
        insert_sql = text("""
            INSERT INTO project_sprites (
                project_id, name, file_hash, folder_name, is_sheet,
                raw_image_data, processing_metadata, status
            )
            VALUES (
                :project_id, :name, :file_hash, 'Ảnh tham chiếu', 0,
                :raw_image_data, :processing_metadata, 'raw'
            );
        """)
        meta_json = safe_json_dumps(metadata)
        try:
            result = db.execute(insert_sql, {
                "project_id": project_id,
                "name": name,
                "file_hash": file_hash,
                "raw_image_data": raw_image_bytes,
                "processing_metadata": meta_json,
            })
            return int(result.lastrowid)
        except IntegrityError:
            existing_id = self.find_raw_sprite_by_hash_in_tx(db, project_id, file_hash)
            if existing_id is not None:
                return existing_id
            raise

    def create_session_in_tx(
        self,
        db: Session,
        project_id: int,
        name: str,
        reference_sprite_id: Optional[int],
        analysis_data: Optional[Dict[str, Any]],
        prompt: str,
        normalized_name: Optional[str] = None,
        analysis_sprite_id: Optional[int] = None,
        analysis_snapshot: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Chèn bản ghi phiên AI mới trong giao dịch hiện tại (chưa commit)."""
        sql = text("""
            INSERT INTO project_ai_sessions (
                project_id, name, normalized_name, reference_sprite_id, analysis_data, prompt, analysis_sprite_id, analysis_snapshot
            )
            VALUES (
                :project_id, :name, :normalized_name, :reference_sprite_id, :analysis_data, :prompt, :analysis_sprite_id, :analysis_snapshot
            );
        """)
        norm_key = normalized_name or name_comparison_key(name)
        analysis_json = safe_json_dumps(analysis_data) if analysis_data is not None else None
        result = db.execute(sql, {
            "project_id": project_id,
            "name": name,
            "normalized_name": norm_key,
            "reference_sprite_id": reference_sprite_id,
            "analysis_data": analysis_json,
            "analysis_sprite_id": analysis_sprite_id,
            "analysis_snapshot": safe_json_dumps(analysis_snapshot) if analysis_snapshot is not None else None,
            "prompt": prompt,
        })
        return int(result.lastrowid)

    def update_session_in_tx(
        self,
        db: Session,
        project_id: int,
        session_id: int,
        name: str,
        reference_sprite_id: Optional[int],
        analysis_data: Optional[Dict[str, Any]],
        prompt: str,
        normalized_name: Optional[str] = None,
        analysis_sprite_id: Optional[int] = None,
        analysis_snapshot: Optional[Dict[str, Any]] = None,
        update_analysis: bool = False,
    ) -> bool:
        """Cập nhật bản ghi phiên AI hiện có trong giao dịch hiện tại (chưa commit)."""
        sql = text("""
            UPDATE project_ai_sessions
            SET name = :name,
                normalized_name = :normalized_name,
                reference_sprite_id = :reference_sprite_id,
                analysis_data = :analysis_data,
                analysis_sprite_id = CASE WHEN :update_analysis THEN :analysis_sprite_id ELSE analysis_sprite_id END,
                analysis_snapshot = CASE WHEN :update_analysis THEN :analysis_snapshot ELSE analysis_snapshot END,
                prompt = :prompt,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :session_id AND project_id = :project_id;
        """)
        norm_key = normalized_name or name_comparison_key(name)
        analysis_json = safe_json_dumps(analysis_data) if analysis_data is not None else None
        result = db.execute(sql, {
            "session_id": session_id,
            "project_id": project_id,
            "name": name,
            "normalized_name": norm_key,
            "reference_sprite_id": reference_sprite_id,
            "analysis_data": analysis_json,
            "analysis_sprite_id": analysis_sprite_id,
            "analysis_snapshot": safe_json_dumps(analysis_snapshot) if analysis_snapshot is not None else None,
            "update_analysis": update_analysis,
            "prompt": prompt,
        })
        return result.rowcount > 0

    def replace_session_sprites_in_tx(self, db: Session, session_id: int, sprite_ids: List[int]) -> None:
        """Thay thế toàn bộ danh sách ảnh kết quả liên kết của phiên AI một cách nguyên tử (không xóa sprite)."""
        db.execute(
            text("DELETE FROM project_ai_session_sprites WHERE session_id = :session_id;"),
            {"session_id": session_id},
        )
        if not sprite_ids:
            return
        insert_sql = text("""
            INSERT INTO project_ai_session_sprites (session_id, sprite_id)
            VALUES (:session_id, :sprite_id);
        """)
        for sprite_id in sprite_ids:
            db.execute(insert_sql, {"session_id": session_id, "sprite_id": sprite_id})

    def list_sessions_using_sprite(self, db: Session, project_id: int, sprite_id: int) -> List[Dict[str, Any]]:
        """
        Tra cứu các phiên AI trong dự án đang tham chiếu một sprite (làm ảnh tham chiếu hoặc ảnh kết quả).
        Trả danh sách rỗng nếu bảng phiên AI chưa được khởi tạo trong phiên bản CSDL tạm.
        """
        if not _has_ai_session_tables(db):
            return []
        sql = text("""
            SELECT
                s.id,
                s.name,
                (s.reference_sprite_id = :sprite_id OR s.analysis_sprite_id = :sprite_id) AS is_reference,
                EXISTS (
                    SELECT 1 FROM project_ai_session_sprites l
                    WHERE l.session_id = s.id AND l.sprite_id = :sprite_id
                ) AS is_output
            FROM project_ai_sessions s
            WHERE s.project_id = :project_id
              AND (
                  s.reference_sprite_id = :sprite_id
                  OR s.analysis_sprite_id = :sprite_id
                  OR EXISTS (
                      SELECT 1 FROM project_ai_session_sprites l
                      WHERE l.session_id = s.id AND l.sprite_id = :sprite_id
                  )
              )
            ORDER BY s.id ASC;
        """)
        rows = db.execute(sql, {"project_id": project_id, "sprite_id": sprite_id}).mappings().all()
        affected: List[Dict[str, Any]] = []
        for row in rows:
            is_ref = bool(row["is_reference"])
            is_out = bool(row["is_output"])
            usage = "both" if (is_ref and is_out) else ("reference" if is_ref else "output")
            affected.append({"id": int(row["id"]), "name": row["name"], "usage": usage})
        return affected

    def detach_sprite_references_in_tx(
        self,
        db: Session,
        project_id: int,
        sprite_id: int,
        clear_reference_only: bool = False,
    ) -> None:
        """
        Gỡ liên kết của một sprite khỏi các phiên AI trong giao dịch hiện tại (không bao giờ xóa phiên AI).
        - Nếu `clear_reference_only=True`: chỉ đặt `reference_sprite_id = NULL` khi xóa riêng bản `raw`.
        - Nếu `clear_reference_only=False`: đặt `reference_sprite_id = NULL` và xóa liên kết bảng nối khi xóa hẳn sprite.
        """
        if not _has_ai_session_tables(db):
            return
        db.execute(
            text("""
                UPDATE project_ai_sessions
                SET reference_sprite_id = NULL
                WHERE project_id = :project_id AND reference_sprite_id = :sprite_id;
            """),
            {"project_id": project_id, "sprite_id": sprite_id},
        )
        db.execute(text("""
            UPDATE project_ai_sessions SET analysis_sprite_id = NULL
            WHERE project_id = :project_id AND analysis_sprite_id = :sprite_id
        """), {"project_id": project_id, "sprite_id": sprite_id})
        if not clear_reference_only:
            db.execute(
                text("DELETE FROM project_ai_session_sprites WHERE sprite_id = :sprite_id;"),
                {"sprite_id": sprite_id},
            )
