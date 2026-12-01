"""Khảo sát và dọn dữ liệu đã được duyệt; mặc định chỉ đọc, không tự chạy khi import."""

# 1. THƯ VIỆN NỀN TẢNG (Tham số, kiểm tra sao lưu và mã băm)
import argparse
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

# 2. THƯ VIỆN BÊN NGOÀI (Truy vấn và kiểm tra schema)
from sqlalchemy import inspect, text

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Nạp kết nối chỉ trong main)

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Danh sách được duyệt)
OBSOLETE_COLUMNS = {
    "projects": ("ai_enabled", "ai_model", "groq_api_key", "image_gen_model"),
    "sprite_frames": ("bounding_box", "direction"),
}


def _metadata(value):
    """Đọc JSON cũ và giữ nguyên dữ liệu không theo dạng từ điển."""
    if not value:
        return {}
    if isinstance(value, dict):
        return dict(value)
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        parsed = value
    return parsed if isinstance(parsed, dict) else {"legacy_metadata": parsed}


def _frames_signature(frames):
    """So sánh trọn bộ frame, bao gồm ảnh, tên và metadata, không chỉ ảnh gốc."""
    return tuple((f["frame_index"], f.get("frame_name"),
                  hashlib.sha256(bytes(f["frame_image_data"])).hexdigest(),
                  json.dumps(_metadata(f.get("metadata")), sort_keys=True)) for f in frames)


def _other_references(conn, removed_ids):
    """Không hợp nhất khi bảng khác còn trỏ tới ID sắp xóa."""
    schema = inspect(conn)
    quote = conn.dialect.identifier_preparer.quote
    for table in schema.get_table_names():
        if table == "sprite_frames":
            continue
        for fk in schema.get_foreign_keys(table):
            if fk.get("referred_table") != "project_sprites":
                continue
            if fk["referred_columns"] != ["id"] or len(fk["constrained_columns"]) != 1:
                return True
            column = quote(fk["constrained_columns"][0])
            for entity_id in removed_ids:
                if conn.execute(text(f"SELECT COUNT(*) FROM {quote(table)} WHERE {column}=:id"), {"id": entity_id}).scalar():
                    return True
    return False


def _load_sprites(conn, lock=False):
    """Đọc cùng ảnh và frame; khi áp dụng, khóa hàng cho tới khi transaction kết thúc."""
    suffix = " FOR UPDATE" if lock and conn.dialect.name == "mysql" else ""
    rows = [dict(row) for row in conn.execute(text("SELECT * FROM project_sprites ORDER BY id" + suffix)).mappings()]
    frames = defaultdict(list)
    for row in conn.execute(text("SELECT * FROM sprite_frames ORDER BY sprite_id,frame_index,id" + suffix)).mappings():
        frames[row["sprite_id"]].append(dict(row))
    return rows, frames


def _plan(conn, rows, frames):
    """Lập kế hoạch từ dữ liệu đã đọc; chưa ghi hay xóa bất cứ hàng nào."""
    grouped = defaultdict(list)
    for row in rows:
        raw = row.get("raw_image_data")
        if raw:
            digest = hashlib.sha256(bytes(raw)).hexdigest()
            if row.get("file_hash") and row["file_hash"] != digest:
                raise ValueError("Có file_hash không khớp ảnh gốc; dừng để kiểm tra dữ liệu.")
            grouped[(row["project_id"], digest)].append(row)
    merges, skipped = [], []
    for group in grouped.values():
        if len(group) < 2:
            continue
        ids = [row["id"] for row in group]
        processed = {bytes(row["processed_image_data"]) for row in group if row.get("processed_image_data")}
        signatures = {_frames_signature(frames[row["id"]]) for row in group if frames[row["id"]]}
        frame_packs = sum(bool(frames[row["id"]]) for row in group)
        if len(processed) > 1 or len(signatures) > 1 or frame_packs > 1:
            skipped.append({"ids": ids, "reason": "Các biến thể ảnh xử lý/frame khác nhau"})
            continue
        keeper = max(group, key=lambda row: (bool(frames[row["id"]]), bool(row.get("processed_image_data")),
                                             bool(row.get("file_hash")), row["id"]))
        removed = [row["id"] for row in group if row["id"] != keeper["id"]]
        if _other_references(conn, removed):
            skipped.append({"ids": ids, "reason": "Bảng khác đang tham chiếu ID cũ"})
            continue
        merges.append({"keep_id": keeper["id"], "remove_ids": removed,
                       "raw_bytes_removed": sum(len(row["raw_image_data"]) for row in group if row["id"] in removed)})
    return {"merges": merges, "skipped_groups": skipped}


def plan_sprite_cleanup(conn):
    """Dry-run, chỉ trả ID và số byte, không xuất ảnh hoặc dữ liệu nhạy cảm."""
    rows, frames = _load_sprites(conn)
    return _plan(conn, rows, frames)


def apply_sprite_cleanup(conn, expected_plan=None):
    """Hợp nhất trong transaction do bên gọi sở hữu; không tự commit."""
    rows, frames = _load_sprites(conn, lock=True)
    plan = _plan(conn, rows, frames)
    if expected_plan is not None and plan != expected_plan:
        raise ValueError("Dữ liệu đã thay đổi so với dry-run được duyệt; chưa hợp nhất ảnh.")
    by_id = {row["id"]: row for row in rows}
    deleted = []
    for merge in plan["merges"]:
        keeper = by_id[merge["keep_id"]]
        metadata = _metadata(keeper.get("processing_metadata"))
        history = metadata.setdefault("cleanup_merged_sprites", [])
        if not isinstance(history, list):
            raise ValueError("Lịch sử hợp nhất không đúng định dạng; chưa thay đổi dữ liệu.")
        processed = keeper.get("processed_image_data")
        for old_id in merge["remove_ids"]:
            old = by_id[old_id]
            old_metadata = _metadata(old.get("processing_metadata"))
            history.append({key: old.get(key) for key in ("id", "name", "folder_name", "status", "is_sheet", "created_at", "updated_at")})
            history[-1]["processing_metadata"] = old_metadata
            for key, value in old_metadata.items():
                if key not in metadata:
                    metadata[key] = value
            if not processed and old.get("processed_image_data"):
                processed = old["processed_image_data"]
            # Bộ frame đã được so sánh đầy đủ; chỉ xóa bản frame trùng hoặc rỗng.
            conn.execute(text("DELETE FROM sprite_frames WHERE sprite_id=:id"), {"id": old_id})
            conn.execute(text("DELETE FROM project_sprites WHERE id=:id"), {"id": old_id})
            deleted.append(old_id)
        conn.execute(text("UPDATE project_sprites SET processed_image_data=:processed,processing_metadata=:metadata WHERE id=:id"),
                     {"id": keeper["id"], "processed": processed,
                      "metadata": json.dumps(metadata, ensure_ascii=False, default=str)})
    # Bỏ qua nhóm có biến thể cần giữ riêng để không vi phạm UNIQUE(project_id,file_hash).
    skipped_ids = {entity_id for group in plan["skipped_groups"] for entity_id in group["ids"]}
    backfilled = []
    for row in rows:
        if row["id"] in deleted or row["id"] in skipped_ids or row.get("file_hash") or not row.get("raw_image_data"):
            continue
        digest = hashlib.sha256(bytes(row["raw_image_data"])).hexdigest()
        conn.execute(text("UPDATE project_sprites SET file_hash=:hash WHERE id=:id"), {"id": row["id"], "hash": digest})
        backfilled.append(row["id"])
    return {**plan, "deleted_sprite_ids": deleted, "hash_backfilled_ids": backfilled}


def drop_legacy_schema(conn):
    """Gỡ đúng sáu cột đã duyệt và chỉ mục thường trùng; DDL MySQL có commit riêng."""
    if conn.execute(text("SELECT COUNT(*) FROM projects WHERE image_gen_source IS NULL")).scalar():
        raise ValueError("Còn dự án chưa chuyển nguồn API; không được xóa cột cũ.")
    quote = conn.dialect.identifier_preparer.quote
    dropped = []
    for table, candidates in OBSOLETE_COLUMNS.items():
        existing = {col["name"] for col in inspect(conn).get_columns(table)}
        for name in candidates:
            if name in existing:
                conn.execute(text(f"ALTER TABLE {quote(table)} DROP COLUMN {quote(name)}"))
                dropped.append(f"{table}.{name}")
    indexes = inspect(conn).get_indexes("project_sprites")
    unique = next((item for item in indexes if item["name"] == "uq_project_sprite_hash"), None)
    duplicate = next((item for item in indexes if item["name"] == "idx_project_sprite_hash"), None)
    dropped_index = False
    if unique and unique.get("unique") and duplicate and not duplicate.get("unique") and unique["column_names"] == duplicate["column_names"]:
        suffix = " ON project_sprites" if conn.dialect.name == "mysql" else ""
        conn.execute(text("DROP INDEX idx_project_sprite_hash" + suffix))
        dropped_index = True
    return {"dropped_columns": dropped, "dropped_redundant_index": dropped_index}


def verify_backup(manifest_path):
    """Xác minh file sao lưu trước mọi thao tác ghi của công cụ dòng lệnh."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    archive = Path(manifest["archive"])
    if not manifest.get("verified") or hashlib.sha256(archive.read_bytes()).hexdigest() != manifest["sha256_gzip"]:
        raise ValueError("Bản sao lưu thiếu hoặc không khớp checksum.")
    digest = hashlib.sha256()
    with gzip.open(archive, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != manifest["sha256_sql"]:
        raise ValueError("Nội dung sao lưu chưa được xác minh.")
    return manifest


def database_identity(url):
    """Định danh máy chủ và CSDL bằng hash, không ghi thông tin đăng nhập."""
    identity = [url.get_backend_name(), url.host or "", url.port or 3306, url.database]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode("utf-8")).hexdigest()


def verify_backup_target(manifest, url):
    """Chặn dùng nhầm bản sao lưu của CSDL cùng tên trên máy chủ khác."""
    if manifest.get("database") != url.database or manifest.get("server_identity_sha256") != database_identity(url):
        raise ValueError("Backup không thuộc máy chủ và CSDL đang được cấu hình.")


def main():
    """Chỉ áp dụng khi người vận hành bật --apply và cung cấp backup đã kiểm tra."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup-manifest")
    parser.add_argument("--expected-plan")
    parser.add_argument("--drop-legacy-schema", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from backend.db import engine
    if args.apply:
        if not args.backup_manifest:
            parser.error("--apply bắt buộc có --backup-manifest")
        if not args.expected_plan:
            parser.error("--apply bắt buộc có --expected-plan từ lần dry-run đã xem")
        manifest = verify_backup(args.backup_manifest)
        verify_backup_target(manifest, engine.url)
        expected_plan = json.loads(Path(args.expected_plan).read_text(encoding="utf-8"))
        with engine.begin() as conn:
            result = apply_sprite_cleanup(conn, expected_plan=expected_plan)
        if args.drop_legacy_schema:
            with engine.begin() as conn:
                result["schema"] = drop_legacy_schema(conn)
    else:
        with engine.connect() as conn:
            result = plan_sprite_cleanup(conn)
    print(json.dumps(result, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
