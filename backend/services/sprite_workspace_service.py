# 1. THƯ VIỆN NỀN TẢNG PYTHON (Bộ đệm và mã hóa)
import hashlib
import io
import json

# 2. THƯ VIỆN BÊN NGOÀI (Đọc và ghép ảnh)
from PIL import Image, ImageOps

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Xử lý và lưu trữ tách kho)
from backend.repositories.workspace_asset_repository import WorkspaceSheetRepository, WorkspaceSingleRepository
from backend.services.sprite_service import SpriteService
from backend.core.processing.sprite_editing import resize_sprite as resize_image

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
# Không áp dụng cho dịch vụ backend.


class SpriteWorkspaceService:
    """Điều phối dữ liệu ảnh và phân tách kho lưu trữ độc lập với HTTP."""

    def __init__(self, repository=None, single_repository=None, sheet_repository=None):
        """Nhận các kho lưu trữ từ ứng dụng để giữ quyền sở hữu phiên bên gọi."""
        self.repository = repository
        self.single_repository = single_repository or WorkspaceSingleRepository()
        self.sheet_repository = sheet_repository or WorkspaceSheetRepository()

    def save_raw(self, db, raw_bytes, filename, name, project_id):
        """Xử lý dữ liệu và trả kết quả theo hợp đồng workspace hiện tại."""
        sprite_name = name or filename or "sprite_raw"
        file_hash = hashlib.sha256(raw_bytes).hexdigest() if raw_bytes else None

        # Kiểm tra chống trùng lặp theo mã băm SHA-256
        existing = self.repository.get_by_hash(db, project_id, file_hash) if file_hash else None
        if existing:
            return {
                "status": "success",
                "id": existing["id"],
                "name": existing["name"],
                "file_hash": file_hash,
                "is_duplicate": True,
                "message": f"Ảnh này đã tồn tại trong dự án (Mã: {existing['id']}), hệ thống tự động tái sử dụng và chặn lưu trùng lặp."
            }

        sprite_id = self.repository.save_raw_sprite(
            db=db,
            project_id=project_id,
            name=sprite_name,
            raw_image_bytes=raw_bytes,
            metadata={"filename": filename, "size_bytes": len(raw_bytes), "file_hash": file_hash}
        )
        return {
            "status": "success",
            "id": sprite_id,
            "name": sprite_name,
            "file_hash": file_hash,
            "is_duplicate": False,
            "message": "Đã lưu ảnh gốc vào MySQL thành công!"
        }

    def save_processed(self, db, proc_bytes, filename, sprite_id, project_id):
        """Xử lý dữ liệu và trả kết quả theo hợp đồng workspace hiện tại."""
        success = self.repository.update_processed_sprite(
            db=db,
            sprite_id=sprite_id,
            project_id=project_id,
            processed_image_bytes=proc_bytes,
            metadata={"filename": filename, "size_bytes": len(proc_bytes)}
        )
        return {"status": "success" if success else "failed", "id": sprite_id, "message": "Đã lưu ảnh tối ưu vào MySQL thành công!"}

    @staticmethod
    def _extract_sliced_frames(image, rows, columns, auto_anchor, target_width, target_height, x_cuts, y_cuts):
        """Tái sử dụng thuật toán cắt/resize để trích xuất danh sách từng frame PNG độc lập."""
        is_batch_resized = bool(target_width and target_height and target_width > 0 and target_height > 0)
        frames_list = []

        for idx, (frame_name, frame_size, png_bytes) in enumerate(
            SpriteService.sheet_frames(
                image, rows=rows, columns=columns, auto_anchor=auto_anchor, x_cuts=x_cuts, y_cuts=y_cuts
            ),
            start=1,
        ):
            if is_batch_resized:
                with Image.open(io.BytesIO(png_bytes)) as frame_img:
                    resized = resize_image(frame_img, width=target_width, height=target_height)
                    try:
                        with io.BytesIO() as buf:
                            resized.save(buf, format="PNG")
                            final_png_bytes = buf.getvalue()
                    finally:
                        resized.close()
                final_size = [target_width, target_height]
            else:
                final_png_bytes = png_bytes
                final_size = list(frame_size)

            frames_list.append({
                "index": idx,
                "name": frame_name,
                "bytes": final_png_bytes,
                "size": final_size,
                "metadata": {
                    "width": final_size[0],
                    "height": final_size[1],
                    "row": (idx - 1) // columns + 1,
                    "col": (idx - 1) % columns + 1,
                },
            })

        frame_width = target_width if is_batch_resized else (frames_list[0]["size"][0] if x_cuts is not None else image.width // columns)
        frame_height = target_height if is_batch_resized else (frames_list[0]["size"][1] if y_cuts is not None else image.height // rows)
        return frames_list, is_batch_resized, frame_width, frame_height

    @classmethod
    def _build_sliced_pack_payload(cls, raw_bytes, filename, rows, columns, auto_anchor, fps, target_width, target_height, x_cuts, y_cuts):
        """Dựng payload tương thích ngược cho luồng lưu Sheet cũ (`project_sprites`, có ghép sheet)."""
        sheet_name = filename or f"sheet_{rows}x{columns}.png"
        raw_image = Image.open(io.BytesIO(raw_bytes))
        image = ImageOps.exif_transpose(raw_image)
        try:
            frames_list, is_batch_resized, frame_width, frame_height = cls._extract_sliced_frames(
                image, rows, columns, auto_anchor, target_width, target_height, x_cuts, y_cuts
            )

            if (is_batch_resized or x_cuts is not None) and frames_list:
                new_sheet_w = columns * frame_width
                new_sheet_h = rows * frame_height
                new_sheet_img = Image.new("RGBA", (new_sheet_w, new_sheet_h), (0, 0, 0, 0))
                try:
                    for f_idx, frame in enumerate(frames_list):
                        col_i = f_idx % columns
                        row_i = f_idx // columns
                        with Image.open(io.BytesIO(frame["bytes"])) as rf_img:
                            new_sheet_img.paste(rf_img, (col_i * frame_width, row_i * frame_height))

                    with io.BytesIO() as s_buf:
                        new_sheet_img.save(s_buf, format="PNG")
                        final_sheet_bytes = s_buf.getvalue()
                finally:
                    new_sheet_img.close()

                if is_batch_resized:
                    name_stem = sheet_name.rsplit(".", 1)[0]
                    sheet_name = f"{name_stem}_{target_width}x{target_height}.png"
            else:
                final_sheet_bytes = raw_bytes

            metadata = {
                "rows": rows,
                "columns": columns,
                "auto_anchor": auto_anchor,
                "fps": fps,
                "original_width": image.width,
                "original_height": image.height,
                "frame_width": frame_width,
                "frame_height": frame_height,
                "is_batch_resized": is_batch_resized,
                "frame_count": len(frames_list),
                "filename": sheet_name,
            }
            if x_cuts is not None:
                metadata.update({
                    "x_cuts": x_cuts,
                    "y_cuts": y_cuts,
                    "source_width": image.width,
                    "source_height": image.height,
                    "original_width": new_sheet_w,
                    "original_height": new_sheet_h,
                })

            return {
                "sheet_name": sheet_name,
                "sheet_bytes": final_sheet_bytes,
                "frames": frames_list,
                "metadata": metadata,
                "is_batch_resized": is_batch_resized,
                "frame_width": frame_width,
                "frame_height": frame_height,
            }
        finally:
            image.close()
            if image is not raw_image:
                raw_image.close()

    def save_single_asset(self, db, project_id, name, image_bytes, metadata=None):
        """
        Lưu ảnh đơn hiện tại vào kho `workspace_single_sprites`.
        Cho phép lưu ngay cả khi người dùng chưa thực hiện xử lý bổ sung, giữ nguyên từng byte ảnh (không nén lại).
        """
        if not image_bytes:
            raise ValueError("Dữ liệu ảnh đơn không được rỗng.")

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                width, height = img.size
                img_format = (img.format or "PNG").upper()
                has_alpha = ("A" in (img.mode or "")) or ("transparency" in img.info)
        except Exception as exc:
            raise ValueError("Tệp ảnh đơn không hợp lệ hoặc không thể giải mã.") from exc

        enriched_meta = dict(metadata or {})
        enriched_meta.update({
            "width": width,
            "height": height,
            "format": img_format,
            "has_alpha": has_alpha,
            "size_bytes": len(image_bytes),
        })
        return self.single_repository.save_single(
            db=db,
            project_id=project_id,
            name=name,
            image_bytes=image_bytes,
            metadata=enriched_meta,
        )

    def list_single_assets(self, db, project_id):
        """Lấy danh sách ảnh đơn đã lưu thuộc Kho Ảnh Đơn của dự án."""
        return self.single_repository.list_by_project(db, project_id)

    def get_single_asset_image_payload(self, db, single_id, project_id):
        """Đọc dữ liệu ảnh nhị phân nguyên bản và MIME type tương ứng của ảnh đơn trong dự án."""
        image_bytes = self.single_repository.get_image_bytes(db, single_id, project_id)
        if not image_bytes:
            return None, "image/png"
        record = self.single_repository.get_by_id_in_project(db, single_id, project_id)
        fmt = ((record or {}).get("format") or "PNG").upper()
        mime_map = {
            "PNG": "image/png",
            "WEBP": "image/webp",
            "JPEG": "image/jpeg",
            "JPG": "image/jpeg",
            "GIF": "image/gif",
            "BMP": "image/bmp",
        }
        return image_bytes, mime_map.get(fmt, "image/png")

    def save_sheet_asset_pack(
        self,
        db,
        project_id,
        folder_name="Mặc định",
        filename="sheet_pack",
        frames=None,
        raw_bytes=None,
        rows=3,
        columns=5,
        auto_anchor=False,
        fps=6,
        target_width=None,
        target_height=None,
        x_cuts=None,
        y_cuts=None,
        metadata=None,
    ):
        """
        Lưu bộ frame độc lập vào `workspace_sheet_packs` & `workspace_sheet_frames`:
        - Không lưu ảnh sheet gốc hoặc ghép lại ảnh sheet tổng.
        - Nhận trực tiếp danh sách `frames` hoặc cắt từ `raw_bytes` mà không ép buộc xử lý thêm.
        - Không giới hạn cứng số lượng frame.
        """
        sheet_name = filename or "sheet_pack"
        pack_meta = dict(metadata or {})
        frame_width = pack_meta.get("frame_width")
        frame_height = pack_meta.get("frame_height")
        is_batch_resized = bool(target_width and target_height and target_width > 0 and target_height > 0)

        if frames is not None:
            frames_list = list(frames)
            if frames_list and (not frame_width or not frame_height):
                first_bytes = frames_list[0].get("bytes")
                if first_bytes:
                    try:
                        with Image.open(io.BytesIO(first_bytes)) as first_img:
                            frame_width, frame_height = first_img.size
                    except Exception as exc:
                        raise ValueError("Dữ liệu frame PNG không hợp lệ hoặc bị hỏng.") from exc
                if frame_width and frame_height:
                    pack_meta.setdefault("frame_width", frame_width)
                    pack_meta.setdefault("frame_height", frame_height)
            pack_meta.setdefault("rows", rows)
            pack_meta.setdefault("columns", columns)
            pack_meta.setdefault("auto_anchor", auto_anchor)
            pack_meta.setdefault("fps", fps)
            pack_meta.setdefault("is_batch_resized", is_batch_resized)
        elif raw_bytes is not None:
            raw_image = Image.open(io.BytesIO(raw_bytes))
            image = ImageOps.exif_transpose(raw_image)
            try:
                frames_list, is_batch_resized, frame_width, frame_height = self._extract_sliced_frames(
                    image, rows, columns, auto_anchor, target_width, target_height, x_cuts, y_cuts
                )
            finally:
                image.close()
                if image is not raw_image:
                    raw_image.close()
            pack_meta.update({
                "rows": rows,
                "columns": columns,
                "auto_anchor": auto_anchor,
                "fps": fps,
                "frame_width": frame_width,
                "frame_height": frame_height,
                "is_batch_resized": is_batch_resized,
            })
        else:
            raise ValueError("Cần cung cấp danh sách frame hoặc dữ liệu ảnh nguồn để cắt frame.")

        result = self.sheet_repository.save_sheet_pack(
            db=db,
            project_id=project_id,
            folder_name=(folder_name or "").strip() or "Mặc định",
            sheet_name=sheet_name,
            frames=frames_list,
            metadata=pack_meta,
        )
        return {
            "status": "success",
            "pack_id": result["pack_id"],
            "folder_name": result["folder_name"],
            "sheet_name": result["sheet_name"],
            "frame_count": result["frame_count"],
            "file_hash": result["file_hash"],
            "is_duplicate": bool(result.get("is_duplicate", False)),
            "is_batch_resized": is_batch_resized,
            "frame_width": frame_width,
            "frame_height": frame_height,
        }

    def list_sheet_packs(self, db, project_id):
        """Lấy danh sách bộ frame Sheet trong Kho Ảnh Sheet của dự án."""
        return self.sheet_repository.list_by_project(db, project_id)

    def get_sheet_pack_frames(self, db, pack_id, project_id):
        """Lấy thông tin bộ ảnh Sheet cùng danh sách URL của các frame cắt rời trong đúng dự án."""
        pack = self.sheet_repository.get_by_id_in_project(db, pack_id, project_id)
        if not pack:
            return None
        frames = self.sheet_repository.get_pack_frames_metadata(db, pack_id, project_id)
        for frame in frames:
            frame["image_url"] = f"/api/workspace/sheet-packs/frames/{frame['id']}/image?project_id={project_id}"
        return {"status": "success", "pack": pack, "frames": frames}

    def get_sheet_frame_image(self, db, frame_id, project_id):
        """Đọc dữ liệu nhị phân PNG của một frame cắt rời trong Kho Ảnh Sheet."""
        return self.sheet_repository.get_frame_image_bytes(db, frame_id, project_id)

    def save_sliced_pack(self, db, raw_bytes, filename, project_id, rows, columns, folder_name, auto_anchor, fps, target_width, target_height, x_cuts, y_cuts):
        """Xử lý dữ liệu và trả kết quả theo hợp đồng workspace hiện tại (tương thích ngược)."""
        payload = self._build_sliced_pack_payload(
            raw_bytes, filename, rows, columns, auto_anchor, fps, target_width, target_height, x_cuts, y_cuts
        )
        result = self.repository.save_sliced_pack(
            db=db,
            project_id=project_id,
            folder_name=folder_name.strip() or "Mặc định",
            sheet_name=payload["sheet_name"],
            sheet_bytes=payload["sheet_bytes"],
            frames=payload["frames"],
            metadata=payload["metadata"],
        )

        return {
            "status": "success",
            "sprite_id": result["sprite_id"],
            "folder_name": result["folder_name"],
            "sheet_name": result["sheet_name"],
            "frame_count": result["frame_count"],
            "is_batch_resized": payload["is_batch_resized"],
            "frame_width": payload["frame_width"],
            "frame_height": payload["frame_height"],
            "message": f"Đã lưu thành công bộ {result['frame_count']} frame ({'đã ép ' + str(target_width) + '×' + str(target_height) + 'px' if payload['is_batch_resized'] else 'gốc'}) vào thư mục '{result['folder_name']}'!"
        }

    def get_frames(self, db, sprite_id):
        """Bổ sung URL và đọc metadata cho danh sách frame đã lưu."""
        frames = self.repository.get_sprite_frames(db, sprite_id)
        # Bổ sung URL tải ảnh cho từng frame
        for f in frames:
            f["image_url"] = f"/api/sprites/frames/{f['id']}/image"
            if isinstance(f.get("metadata"), str):
                try:
                    f["metadata"] = json.loads(f["metadata"])
                except Exception:
                    pass
        return {"status": "success", "sprite_id": sprite_id, "frames": frames}

    def list_sprites(self, db, project_id):
        """Lấy danh sách sprite đã lưu thuộc về dự án."""
        return self.repository.get_sprites_by_project(db, project_id)

    def get_raw_image(self, db, sprite_id, project_id):
        """Lấy dữ liệu nhị phân ảnh gốc từ kho lưu trữ."""
        sprite = self.repository.get_sprite_by_id(db, sprite_id, project_id)
        return sprite.get("raw_image_data") if sprite else None

    def get_processed_image(self, db, sprite_id, project_id):
        """Lấy dữ liệu nhị phân ảnh đã chuẩn hóa từ kho lưu trữ."""
        sprite = self.repository.get_sprite_by_id(db, sprite_id, project_id)
        return sprite.get("processed_image_data") if sprite else None

    def delete_sprite(self, db, sprite_id, project_id):
        """Xóa vĩnh viễn sprite và toàn bộ frame con liên quan."""
        return self.repository.delete_sprite(db, sprite_id, project_id)

    def list_affected_ai_sessions(self, db, sprite_id, project_id):
        """Tra cứu danh sách các phiên AI đang dùng sprite để cảnh báo không chặn khi xóa ảnh."""
        if not hasattr(self.repository, "list_ai_sessions_using_sprite"):
            return []
        return self.repository.list_ai_sessions_using_sprite(db, project_id, sprite_id)

    def delete_sprite_variant(self, db, sprite_id, project_id, variant):
        """Xoá riêng ảnh gốc hoặc ảnh đã xử lý trong đúng dự án."""
        return self.repository.delete_sprite_variant(db, sprite_id, project_id, variant)

    def get_frame_sprite_id(self, db, frame_id):
        """Tra cứu `sprite_id` sở hữu một frame cắt rời phục vụ kiểm tra quyền."""
        return self.repository.get_frame_sprite_id(db, frame_id)

    def get_frame_image(self, db, frame_id):
        """Lấy dữ liệu nhị phân PNG của một frame cắt rời."""
        return self.repository.get_frame_image(db, frame_id)
