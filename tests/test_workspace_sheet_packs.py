"""
Module: tests.test_workspace_sheet_packs
Mục đích: Kiểm thử trọng tâm API Kho Ảnh Sheet (`workspace_sheet_packs`, `workspace_sheet_frames`):
lưu bộ frame cắt rời không ghi sang `project_sprites`, bảo toàn PNG từng frame, kiểm tra tên/chống trùng và phân quyền.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Bộ đệm, JSON & Kiểm thử)
# ========================================================
import io
import json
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


def _make_frame_png(width: int = 8, height: int = 10, pixel_rgba=(200, 90, 255, 255)) -> bytes:
    """Tạo frame PNG nền trong suốt có điểm màu xác định để kiểm tra bảo toàn dữ liệu."""
    buf = io.BytesIO()
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    try:
        img.putpixel((width // 2, height // 2), pixel_rgba)
        img.save(buf, format="PNG")
    finally:
        img.close()
    return buf.getvalue()


class TestWorkspaceSheetPacksApi(unittest.TestCase):
    """Kiểm thử API lưu, liệt kê và mở lại bộ ảnh Sheet trong Kho Ảnh Sheet."""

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

    def test_save_list_reopen_isolates_from_project_sprites_and_preserves_frames(self):
        """Lưu bộ frame chỉ ghi vào workspace_sheet_* (không ghi vào project_sprites) và trả đúng PNG từng frame."""
        f1 = _make_frame_png(8, 10, (255, 10, 10, 255))
        f2 = _make_frame_png(8, 10, (10, 255, 10, 255))

        res = self.client.post(
            "/api/workspace/sheet-packs",
            data={
                "project_id": "1",
                "name": "  Pháp   sư_1x2  ",
                "metadata_json": json.dumps({"rows": 1, "columns": 2, "fps": 8, "auto_anchor": True}),
                "frame_names_json": json.dumps(["f1.png", "f2.png"]),
                "frame_indices_json": json.dumps([1, 2]),
            },
            files=[
                ("files", ("f1.png", f1, "image/png")),
                ("files", ("f2.png", f2, "image/png")),
            ],
        )
        self.assertEqual(res.status_code, 200, res.text)
        saved = res.json()
        self.assertEqual(saved["sheet_name"], "Pháp sư_1x2")
        self.assertEqual(saved["frame_count"], 2)
        self.assertFalse(saved["is_duplicate"])

        # Tuyệt đối không ghi vào Kho Ảnh Tạo (project_sprites / sprite_frames)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), 0)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM sprite_frames")).scalar(), 0)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM workspace_sheet_packs")).scalar(), 1)
        self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM workspace_sheet_frames")).scalar(), 2)

        # Kiểm tra liệt kê & xem khung hình
        list_res = self.client.get("/api/workspace/sheet-packs", params={"project_id": 1})
        self.assertEqual(list_res.status_code, 200)
        items = list_res.json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Pháp sư_1x2")
        self.assertEqual(items[0]["frame_count"], 2)
        self.assertEqual(items[0]["fps"], 8)
        self.assertIsNotNone(items[0]["preview_frame_id"])

        frames_res = self.client.get(f"/api/workspace/sheet-packs/{saved['pack_id']}/frames", params={"project_id": 1})
        self.assertEqual(frames_res.status_code, 200)
        frames = frames_res.json()["frames"]
        self.assertEqual([item["frame_name"] for item in frames], ["f1.png", "f2.png"])

        img_res = self.client.get(frames[1]["image_url"])
        self.assertEqual(img_res.status_code, 200)
        self.assertEqual(img_res.content, f2)

    def test_duplicate_name_duplicate_bundle_and_access_control(self):
        """Kiểm tra trùng tên 409, chống trùng bộ frame theo hash và bảo vệ quyền 401/403/404."""
        f1 = _make_frame_png(6, 6, (10, 20, 30, 255))
        f2 = _make_frame_png(6, 6, (40, 50, 60, 255))

        first = self.client.post(
            "/api/workspace/sheet-packs",
            data={"project_id": "1", "name": "Hiệp sĩ"},
            files=[("files", ("f1.png", f1, "image/png"))],
        )
        self.assertEqual(first.status_code, 200)

        # Trùng tên chuẩn hóa với bộ frame khác -> 409
        dup_name = self.client.post(
            "/api/workspace/sheet-packs",
            data={"project_id": "1", "name": "hiệp   sĩ"},
            files=[("files", ("f2.png", f2, "image/png"))],
        )
        self.assertEqual(dup_name.status_code, 409)

        # Trùng nội dung bộ frame -> tái sử dụng bản lưu
        dup_hash = self.client.post(
            "/api/workspace/sheet-packs",
            data={"project_id": "1", "name": "Hiệp sĩ bản 2"},
            files=[("files", ("f1.png", f1, "image/png"))],
        )
        self.assertEqual(dup_hash.status_code, 200)
        self.assertTrue(dup_hash.json()["is_duplicate"])

        # Kiểm tra quyền sở hữu
        self.active_user = {"id": 20, "username": "other", "role": "user"}
        self.assertEqual(self.client.get("/api/workspace/sheet-packs", params={"project_id": 1}).status_code, 403)
        self.assertEqual(
            self.client.get(f"/api/workspace/sheet-packs/{first.json()['pack_id']}/frames", params={"project_id": 2}).status_code,
            404,
        )
        self.active_user = None
        self.assertEqual(self.client.get("/api/workspace/sheet-packs", params={"project_id": 1}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
