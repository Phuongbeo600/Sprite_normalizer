"""
Module: tests.test_workspace_single_sprites
Mục đích: Kiểm thử API lưu, liệt kê, đọc lại ảnh đơn Workspace (`workspace_single_sprites`),
kiểm tra quyền truy cập dự án, chuẩn hóa tên, chống trùng lặp và bảo toàn độ phân giải/nền trong suốt.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Bộ đệm & Kiểm thử)
# ========================================================
import io
import unittest

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API Router, Auth & Schema)
# ========================================================
from backend.api.dependencies import get_current_user_optional
from backend.api.router import api_router
from backend.db import get_db
from backend.db_schema import bootstrap_schema

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng CSDL thật)
# ========================================================


def _make_transparent_png(width: int = 16, height: int = 24, center_rgba=(120, 40, 220, 255)) -> bytes:
    """Tạo ảnh RGBA có nền trong suốt và một điểm ảnh màu ở tâm để kiểm chứng giữ nguyên chất lượng."""
    buf = io.BytesIO()
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    try:
        img.putpixel((width // 2, height // 2), center_rgba)
        img.save(buf, format="PNG")
    finally:
        img.close()
    return buf.getvalue()


class TestWorkspaceSingleSpritesApi(unittest.TestCase):
    """Kiểm thử luồng Backend & API hoàn chỉnh cho nghiệp vụ Ảnh đơn Workspace."""

    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        with self.engine.begin() as conn:
            bootstrap_schema(conn)
            conn.execute(text(
                "INSERT INTO users (id, username, password, role) VALUES "
                "(10, 'owner', 'hash', 'user'), (20, 'other', 'hash', 'user')"
            ))
            conn.execute(text("INSERT INTO projects (id, name, user_id) VALUES (1, 'Du an A', 10), (2, 'Du an B', 20)"))

        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)

        self.active_user = {"id": 10, "username": "owner", "role": "user"}
        app = FastAPI()
        app.include_router(api_router)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user_optional] = lambda: self.active_user
        self.client = TestClient(app)

    def test_save_list_reopen_preserves_exact_png_and_isolates_vaults(self):
        """Lưu ảnh đơn giữ nguyên từng byte PNG, độ phân giải, alpha và không ghi vào kho khác."""
        png_bytes = _make_transparent_png(16, 24, (90, 210, 140, 255))
        save_res = self.client.post(
            "/api/workspace/single-sprites",
            data={"project_id": "1", "name": "  Hiệp   sĩ  tím  "},
            files={"file": ("knight.png", png_bytes, "image/png")},
        )
        self.assertEqual(save_res.status_code, 200, save_res.text)
        saved = save_res.json()
        self.assertEqual(saved["name"], "Hiệp sĩ tím")
        self.assertFalse(saved["is_duplicate"])
        self.assertEqual(saved["width"], 16)
        self.assertEqual(saved["height"], 24)

        # Kiểm tra không ghi dữ liệu sang project_sprites hay workspace_sheet_packs
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 0)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM workspace_sheet_packs")).scalar(), 0)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM workspace_single_sprites")).scalar(), 1)

        # Lấy danh sách Kho Ảnh Đơn
        list_res = self.client.get("/api/workspace/single-sprites", params={"project_id": 1})
        self.assertEqual(list_res.status_code, 200)
        items = list_res.json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Hiệp sĩ tím")
        self.assertEqual(items[0]["width"], 16)
        self.assertEqual(items[0]["height"], 24)
        self.assertEqual(items[0]["image_bytes_size"], len(png_bytes))

        # Mở lại: tải đúng nhị phân ban đầu, giữ nguyên độ phân giải và nền trong suốt
        img_res = self.client.get(
            f"/api/workspace/single-sprites/{saved['id']}/image",
            params={"project_id": 1},
        )
        self.assertEqual(img_res.status_code, 200)
        self.assertEqual(img_res.content, png_bytes)
        with Image.open(io.BytesIO(img_res.content)) as reopened:
            self.assertEqual(reopened.size, (16, 24))
            self.assertEqual(reopened.getpixel((0, 0)), (0, 0, 0, 0))
            self.assertEqual(reopened.getpixel((8, 12)), (90, 210, 140, 255))

    def test_name_validation_and_duplicate_handling(self):
        """Từ chối tên rỗng/trùng tên đã chuẩn hóa và tái sử dụng bản ghi khi trùng hash ảnh."""
        png_a = _make_transparent_png(12, 12, (255, 0, 0, 255))
        png_b = _make_transparent_png(12, 12, (0, 255, 0, 255))

        res_ok = self.client.post(
            "/api/workspace/single-sprites",
            data={"project_id": "1", "name": "Kiếm sĩ"},
            files={"file": ("a.png", png_a, "image/png")},
        )
        self.assertEqual(res_ok.status_code, 200)
        first_id = res_ok.json()["id"]

        # Tên rỗng -> 422
        res_empty = self.client.post(
            "/api/workspace/single-sprites",
            data={"project_id": "1", "name": "   "},
            files={"file": ("b.png", png_b, "image/png")},
        )
        self.assertEqual(res_empty.status_code, 422)

        # Trùng tên chuẩn hóa (khác hoa/thường và khoảng trắng) với ảnh khác nội dung -> 409 Conflict
        res_dup_name = self.client.post(
            "/api/workspace/single-sprites",
            data={"project_id": "1", "name": "kiếm   sĩ"},
            files={"file": ("b.png", png_b, "image/png")},
        )
        self.assertEqual(res_dup_name.status_code, 409)

        # Trùng mã băm nhị phân với tên khác -> tái sử dụng bản lưu cũ (is_duplicate=True)
        res_dup_hash = self.client.post(
            "/api/workspace/single-sprites",
            data={"project_id": "1", "name": "Kiếm sĩ bản sao"},
            files={"file": ("a_copy.png", png_a, "image/png")},
        )
        self.assertEqual(res_dup_hash.status_code, 200)
        self.assertTrue(res_dup_hash.json()["is_duplicate"])
        self.assertEqual(res_dup_hash.json()["id"], first_id)

    def test_project_access_control_and_cross_project_isolation(self):
        """Kiểm tra quyền sở hữu dự án 401/403/404 và chặn đọc chéo ảnh giữa các dự án."""
        png_bytes = _make_transparent_png(8, 8)
        save_res = self.client.post(
            "/api/workspace/single-sprites",
            data={"project_id": "1", "name": "Riêng tư"},
            files={"file": ("p.png", png_bytes, "image/png")},
        )
        self.assertEqual(save_res.status_code, 200)
        single_id = save_res.json()["id"]

        # Người dùng khác không có quyền truy cập dự án 1 -> 403
        self.active_user = {"id": 20, "username": "other", "role": "user"}
        self.assertEqual(self.client.get("/api/workspace/single-sprites", params={"project_id": 1}).status_code, 403)
        self.assertEqual(
            self.client.get(f"/api/workspace/single-sprites/{single_id}/image", params={"project_id": 1}).status_code,
            403,
        )
        # Không thể đọc ảnh thuộc dự án 1 thông qua project_id=2 -> 404
        self.assertEqual(
            self.client.get(f"/api/workspace/single-sprites/{single_id}/image", params={"project_id": 2}).status_code,
            404,
        )

        # Chưa đăng nhập -> 401
        self.active_user = None
        self.assertEqual(self.client.get("/api/workspace/single-sprites", params={"project_id": 1}).status_code, 401)
        # Dự án không tồn tại -> 404
        self.assertEqual(self.client.get("/api/workspace/single-sprites", params={"project_id": 999}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
