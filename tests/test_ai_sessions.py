"""
Module: tests.test_ai_sessions
Mục đích: Kiểm thử tích hợp toàn diện cho API lưu, cập nhật, liệt kê, mở lại phiên AI và phối hợp xóa ảnh kho.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Mã hóa, Bộ đệm & Kiểm thử)
# ========================================================
# base64: Mã hóa ảnh PNG hợp lệ sang chuỗi Data URL
import base64
# io: Tạo tệp ảnh PNG trong bộ nhớ
import io
# unittest: Khung kiểm thử chuẩn Python
import unittest
from unittest.mock import patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# fastapi: Khởi tạo ứng dụng kiểm thử và TestClient
from fastapi import FastAPI
from fastapi.testclient import TestClient
# PIL: Sinh ảnh PNG hợp lệ kích thước nhỏ cho kiểm thử
from PIL import Image
# sqlalchemy: Cơ sở dữ liệu SQLite trong bộ nhớ cô lập
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Schema, API Routers & Repositories)
# ========================================================
# dependencies: Ghi đè người dùng đăng nhập trong kiểm thử
from backend.api.dependencies import get_current_user_optional
# ai_sessions_router, sprites_assets: Hai phân hệ API cần kiểm thử phối hợp
from backend.api.v1 import sprites_assets
from backend.api.v1.ai_sessions import ai_sessions_router
# get_db: Ghi đè phiên kết nối CSDL trong kiểm thử
from backend.db import get_db
# bootstrap_schema: Khởi tạo lược đồ đầy đủ gồm bảng project_ai_sessions
from backend.db_schema import bootstrap_schema
# SpriteRepository: Tương tác kho sprite trong cùng CSDL tạm
from backend.repositories.sprite_repository import SpriteRepository

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Stylesheets / Config)
# ========================================================
# (Không sử dụng cấu hình CSDL thật)


def _make_png_bytes(color=(220, 40, 60, 255), size=(16, 16)) -> bytes:
    """Sinh dữ liệu ảnh PNG hợp lệ trong bộ nhớ."""
    buf = io.BytesIO()
    img = Image.new("RGBA", size, color)
    try:
        img.save(buf, format="PNG")
    finally:
        img.close()
    return buf.getvalue()


def _to_data_url(raw_bytes: bytes, mime: str = "image/png") -> str:
    """Chuyển đổi dữ liệu ảnh nhị phân sang chuỗi Data URL Base64."""
    return f"data:{mime};base64,{base64.b64encode(raw_bytes).decode('ascii')}"


class TestAiSessionsBackend(unittest.TestCase):
    """Bộ kiểm thử xác minh toàn bộ hợp đồng backend phiên AI và bảo mật sở hữu theo dự án."""

    def setUp(self):
        """Khởi tạo CSDL SQLite in-memory, dữ liệu mẫu dự án/sprite và FastAPI TestClient."""
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        with self.engine.begin() as conn:
            with patch("backend.db_schema.seed_development_users"):
                bootstrap_schema(conn)
            conn.execute(text("""
                INSERT INTO users (id, username, password, role)
                VALUES (11, 'alice', 'hash', 'user'), (22, 'bob', 'hash', 'user')
            """))
            conn.execute(text("""
                INSERT INTO projects (id, name, user_id, api_provider, gemini_api_key, image_gen_source)
                VALUES
                    (7, 'Dự án Alice 1', 11, 'gemini', 'secret-key-alice', 'gemini'),
                    (8, 'Dự án Alice 2', 11, 'gemini', 'secret-key-2', 'system'),
                    (9, 'Dự án Bob', 22, 'openai', 'secret-key-bob', 'openai')
            """))

        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)

        self.sprite_repo = SpriteRepository()
        self.current_user = {"id": 11, "username": "alice", "role": "user"}

        self.app = FastAPI()
        self.app.include_router(ai_sessions_router, prefix="/api")
        self.app.include_router(sprites_assets.sprites_assets_router, prefix="/api")
        self.app.dependency_overrides[get_db] = lambda: self.db
        self.app.dependency_overrides[get_current_user_optional] = lambda: self.current_user

        self.ref_bytes = _make_png_bytes((200, 30, 30, 255))
        self.ref_data_url = _to_data_url(self.ref_bytes)
        self.out_raw_1 = _make_png_bytes((30, 200, 30, 255))
        self.out_proc_1 = _make_png_bytes((40, 210, 40, 255))
        self.out_raw_2 = _make_png_bytes((30, 30, 200, 255))
        self.other_proj_raw = _make_png_bytes((200, 200, 30, 255))

        # Tạo 2 sprite kết quả trong dự án 7 (sprite 1 có cả raw + processed + 2 frame) và 1 sprite trong dự án 9
        pack_1 = self.sprite_repo.save_generated_sprite_pack(
            self.db,
            project_id=7,
            name="knight_sheet.png",
            raw_image_bytes=self.out_raw_1,
            processed_image_bytes=self.out_proc_1,
            frames=[
                {"index": 1, "name": "frame_001.png", "bytes": _make_png_bytes((1, 2, 3, 255)), "size": [16, 16]},
                {"index": 2, "name": "frame_002.png", "bytes": _make_png_bytes((4, 5, 6, 255)), "size": [16, 16]},
            ],
        )
        self.sprite_1_id = pack_1["sprite_id"]
        self.sprite_2_id = self.sprite_repo.save_raw_sprite(
            self.db, project_id=7, name="knight_raw.png", raw_image_bytes=self.out_raw_2
        )
        self.other_project_sprite_id = self.sprite_repo.save_raw_sprite(
            self.db, project_id=9, name="bob_sprite.png", raw_image_bytes=self.other_proj_raw
        )

    def _client(self):
        """Trả về TestClient đã gắn đúng `sprite_repo` cô lập."""
        return patch.object(sprites_assets, "sprite_repo", self.sprite_repo)

    def test_create_list_get_and_update_session_full_contract(self):
        """Tạo mới, tái sử dụng ảnh tham chiếu theo hash, lấy chi tiết và cập nhật nguyên tử đúng hợp đồng."""
        analysis_snapshot = {
            "native_size_wh": [96, 128],
            "metrics": {"width": 96, "height": 128},
            "profile_data": {
                "palette_metrics": {"total_colors": 12, "dominant_colors": [{"hex": "#c81e1e", "percentage": 45.2}]},
                "pixel_art_report": {"outline": "dark"},
                "region_measurements": {"head_height_px": 24},
                "manual_region_measurements": {"sword": 40},
            },
            "color_count": 12,
        }
        multiline_prompt = "Dòng 1: Hiệp sĩ giáp đỏ\n  Dòng 2: Giữ nguyên khoảng trắng và xuống dòng\n"

        with self._client(), TestClient(self.app) as client:
            # 1. Tạo phiên trước khi tạo ảnh kết quả (output_sprite_ids rỗng)
            create_res = client.post("/api/projects/7/ai-sessions", json={
                "name": "  Hiệp sĩ giáp đỏ  ",
                "prompt": multiline_prompt,
                "reference_image": self.ref_data_url,
                "analysis_data": analysis_snapshot,
                "output_sprite_ids": [],
                "enhanced_prompt": "Không được lưu trường thừa này",
            })
            self.assertEqual(create_res.status_code, 200)
            created_body = create_res.json()
            self.assertEqual(created_body["status"], "success")
            session_id = created_body["data"]["id"]
            self.assertEqual(created_body["data"], {
                "id": session_id,
                "project_id": 7,
                "name": "Hiệp sĩ giáp đỏ",
            })

            # 2. Tạo bản lưu mới thứ hai với cùng ảnh tham chiếu -> tái sử dụng đúng reference_sprite_id theo hash
            create_second = client.post("/api/projects/7/ai-sessions", json={
                "name": "Hiệp sĩ bản 2",
                "prompt": "Prompt bản 2",
                "reference_image": self.ref_data_url,
                "analysis_data": None,
                "output_sprite_ids": [self.sprite_2_id, self.sprite_1_id, self.sprite_2_id],
            })
            self.assertEqual(create_second.status_code, 200)
            second_id = create_second.json()["data"]["id"]
            self.assertNotEqual(second_id, session_id)

            detail_1 = client.get(f"/api/projects/7/ai-sessions/{session_id}").json()["data"]
            detail_2 = client.get(f"/api/projects/7/ai-sessions/{second_id}").json()["data"]
            self.assertIsNotNone(detail_1["reference_sprite_id"])
            self.assertEqual(detail_1["reference_sprite_id"], detail_2["reference_sprite_id"])
            self.assertEqual(detail_1["prompt"], multiline_prompt)
            self.assertEqual(detail_1["analysis_data"], analysis_snapshot)
            self.assertEqual(detail_1["outputs"], [])
            # Bản 2 loại trùng ID và giữ nguyên thứ tự truyền vào [sprite_2_id, sprite_1_id]
            self.assertEqual([item["id"] for item in detail_2["outputs"]], [self.sprite_2_id, self.sprite_1_id])
            self.assertEqual(detail_2["outputs"][1], {
                "id": self.sprite_1_id,
                "name": "knight_sheet.png",
                "has_raw": True,
                "has_processed": True,
                "frame_count": 2,
            })

            # 3. PUT cập nhật phiên 1 gắn output_sprite_ids và bỏ ảnh tham chiếu -> thay liên kết nguyên tử, không xóa sprite
            update_res = client.put(f"/api/projects/7/ai-sessions/{session_id}", json={
                "name": "Hiệp sĩ giáp đỏ v2",
                "prompt": "Prompt sau cập nhật",
                "reference_image": None,
                "analysis_data": None,
                "output_sprite_ids": [self.sprite_1_id],
            })
            self.assertEqual(update_res.status_code, 200)
            self.assertEqual(update_res.json()["data"]["name"], "Hiệp sĩ giáp đỏ v2")

            updated_detail = client.get(f"/api/projects/7/ai-sessions/{session_id}").json()["data"]
            self.assertIsNone(updated_detail["reference_sprite_id"])
            self.assertEqual([item["id"] for item in updated_detail["outputs"]], [self.sprite_1_id])
            # Ảnh tham chiếu cũ trong kho vẫn được giữ nguyên (không bị xóa khi PUT bỏ reference_image)
            self.assertIsNotNone(self.sprite_repo.get_sprite_by_id(self.db, detail_1["reference_sprite_id"], 7))

            # 4. Danh sách chỉ chứa phiên của dự án 7 với đúng các trường tóm tắt
            list_res = client.get("/api/projects/7/ai-sessions")
            self.assertEqual(list_res.status_code, 200)
            items = list_res.json()["data"]
            self.assertEqual(len(items), 2)
            self.assertEqual(set(items[0].keys()), {"id", "project_id", "name", "created_at", "updated_at"})
            self.assertEqual(client.get("/api/projects/8/ai-sessions").json()["data"], [])

            # 5. Đảm bảo không làm thay đổi cấu hình API / khóa của dự án
            proj_row = self.db.execute(
                text("SELECT api_provider, gemini_api_key, image_gen_source FROM projects WHERE id = 7")
            ).mappings().first()
            self.assertEqual(dict(proj_row), {
                "api_provider": "gemini",
                "gemini_api_key": "secret-key-alice",
                "image_gen_source": "gemini",
            })

    def test_security_ownership_and_validation_rejections(self):
        """Ngăn truy cập trái phép, liên kết ảnh chéo dự án và dữ liệu ảnh/prompt không hợp lệ."""
        with self._client(), TestClient(self.app) as client:
            # 1. Truy cập dự án của người khác -> 403
            res_forbidden = client.get("/api/projects/9/ai-sessions")
            self.assertEqual(res_forbidden.status_code, 403)
            self.assertIsInstance(res_forbidden.json()["detail"], str)

            # 2. Chưa đăng nhập -> 401
            self.current_user = None
            res_unauth = client.get("/api/projects/7/ai-sessions")
            self.assertEqual(res_unauth.status_code, 401)
            self.current_user = {"id": 11, "username": "alice", "role": "user"}

            # 3. Gắn output_sprite_id thuộc dự án 9 vào phiên của dự án 7 -> 400 và không tạo bản ghi
            res_cross = client.post("/api/projects/7/ai-sessions", json={
                "name": "Phiên chéo dự án",
                "prompt": "test",
                "output_sprite_ids": [self.other_project_sprite_id],
            })
            self.assertEqual(res_cross.status_code, 400)
            self.assertIsInstance(res_cross.json()["detail"], str)
            self.assertEqual(client.get("/api/projects/7/ai-sessions").json()["data"], [])

            # 4. Từ chối URL bên ngoài hoặc dữ liệu ảnh giả mạo trong reference_image
            for bad_ref in [
                "https://example.com/evil.png",
                "C:\\Windows\\win.ini",
                "data:image/png;base64,not-a-valid-image!!!",
                "data:image/png;base64," + base64.b64encode(b"plain text not png").decode("ascii"),
            ]:
                bad_res = client.post("/api/projects/7/ai-sessions", json={
                    "name": "Ảnh lỗi",
                    "prompt": "prompt hợp lệ",
                    "reference_image": bad_ref,
                })
                self.assertIn(bad_res.status_code, (400, 422))
                self.assertIsInstance(bad_res.json()["detail"], str)

            # 5. Từ chối tên rỗng, tên quá 150 ký tự, prompt rỗng
            for bad_body in [
                {"name": "   ", "prompt": "ok"},
                {"name": "a" * 151, "prompt": "ok"},
                {"name": "ok", "prompt": "   \n  "},
            ]:
                bad_res = client.post("/api/projects/7/ai-sessions", json=bad_body)
                self.assertEqual(bad_res.status_code, 422)
                self.assertIsInstance(bad_res.json()["detail"], str)

            # 6. Phiên thuộc dự án 7 không thể xem/cập nhật từ dự án 8
            created_id = client.post("/api/projects/7/ai-sessions", json={
                "name": "Phiên dự án 7",
                "prompt": "prompt 7",
            }).json()["data"]["id"]
            self.assertEqual(client.get(f"/api/projects/8/ai-sessions/{created_id}").status_code, 404)
            self.assertEqual(client.put(f"/api/projects/8/ai-sessions/{created_id}", json={
                "name": "Sửa chéo",
                "prompt": "prompt",
            }).status_code, 404)

    def test_sprite_deletion_preserves_session_and_reports_affected_sessions(self):
        """Xóa bản raw hoặc xóa toàn bộ sprite không xóa ngược phiên AI, tự tách liên kết và trả cảnh báo."""
        with self._client(), TestClient(self.app) as client:
            # Dùng chính ảnh raw của sprite_1 làm ảnh tham chiếu (trùng hash) và đồng thời gắn sprite_1, sprite_2 làm outputs
            session_id = client.post("/api/projects/7/ai-sessions", json={
                "name": "Phiên đang dùng ảnh",
                "prompt": "prompt giữ phiên",
                "reference_image": _to_data_url(self.out_raw_1),
                "output_sprite_ids": [self.sprite_1_id, self.sprite_2_id],
            }).json()["data"]["id"]

            before = client.get(f"/api/projects/7/ai-sessions/{session_id}").json()["data"]
            self.assertEqual(before["reference_sprite_id"], self.sprite_1_id)

            # 1. Xóa riêng bản raw của sprite_1 (còn bản processed + 2 frame)
            del_raw = client.delete(f"/api/sprites/{self.sprite_1_id}/raw?project_id=7")
            self.assertEqual(del_raw.status_code, 200)
            del_raw_body = del_raw.json()
            self.assertFalse(del_raw_body["deleted"])
            self.assertEqual(len(del_raw_body["affected_ai_sessions"]), 1)
            self.assertEqual(del_raw_body["affected_ai_sessions"][0]["id"], session_id)
            self.assertIn("warning", del_raw_body)

            # Phiên vẫn tồn tại: reference_sprite_id trở thành null, nhưng output sprite_1 vẫn mở được qua processed
            after_raw_del = client.get(f"/api/projects/7/ai-sessions/{session_id}").json()["data"]
            self.assertIsNone(after_raw_del["reference_sprite_id"])
            self.assertEqual(after_raw_del["outputs"][0], {
                "id": self.sprite_1_id,
                "name": "knight_sheet.png",
                "has_raw": False,
                "has_processed": True,
                "frame_count": 2,
            })

            # 2. Xóa toàn bộ sprite_2 khỏi kho -> phiên vẫn giữ nguyên, chỉ gỡ liên kết sprite_2 và trả cảnh báo
            del_full = client.delete(f"/api/sprites/{self.sprite_2_id}?project_id=7")
            self.assertEqual(del_full.status_code, 200)
            del_full_body = del_full.json()
            self.assertEqual(del_full_body["status"], "success")
            self.assertEqual(len(del_full_body["affected_ai_sessions"]), 1)
            self.assertIn("warning", del_full_body)

            after_full_del = client.get(f"/api/projects/7/ai-sessions/{session_id}").json()["data"]
            self.assertEqual([item["id"] for item in after_full_del["outputs"]], [self.sprite_1_id])

    def test_commit_failure_rolls_back_and_does_not_return_200(self):
        """Lỗi khi commit phải rollback toàn bộ (không để sót ảnh tham chiếu) và trả 500."""
        with self._client(), TestClient(self.app) as client:
            sprite_count_before = self.db.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar()
            with patch.object(self.db, "commit", side_effect=RuntimeError("db commit failed")):
                res = client.post("/api/projects/7/ai-sessions", json={
                    "name": "Phiên lỗi commit",
                    "prompt": "prompt test rollback",
                    "reference_image": self.ref_data_url,
                })
            self.assertEqual(res.status_code, 500)
            self.assertIsInstance(res.json()["detail"], str)
            self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM project_sprites")).scalar(), sprite_count_before)
            self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM project_ai_sessions")).scalar(), 0)

    def test_delete_session_keeps_images_and_checks_project(self):
        """Xoá đúng phiên và liên kết, không xoá ảnh hoặc cho phép truy cập chéo dự án."""
        with self._client(), TestClient(self.app) as client:
            result = client.post("/api/projects/7/ai-sessions", json={
                "name": "Phiên để xoá", "prompt": "knight", "reference_image": self.ref_data_url,
                "analysis_image": _to_data_url(self.out_raw_2), "analysis_snapshot": {"color_count": 5},
                "output_sprite_ids": [self.sprite_1_id],
            })
            sid = result.json()["data"]["id"]
            before = list(self.db.execute(text("SELECT * FROM project_sprites ORDER BY id")).all())
            self.assertEqual(client.delete(f"/api/projects/8/ai-sessions/{sid}").status_code, 404)
            self.assertEqual(client.delete(f"/api/projects/9/ai-sessions/{sid}").status_code, 403)
            response = client.delete(f"/api/projects/7/ai-sessions/{sid}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(client.get(f"/api/projects/7/ai-sessions/{sid}").status_code, 404)
            self.assertEqual(list(self.db.execute(text("SELECT * FROM project_sprites ORDER BY id")).all()), before)
            self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM project_ai_session_sprites WHERE session_id=:id"), {"id": sid}).scalar(), 0)

    def test_separate_analysis_survives_reference_changes_and_legacy_updates(self):
        """Ảnh và số đo Phân tích độc lập, client cũ không ghi đè các trường bổ sung."""
        with self._client(), TestClient(self.app) as client:
            payload = {"name": "Hai ảnh", "prompt": "knight", "reference_image": self.ref_data_url,
                       "analysis_image": _to_data_url(self.out_raw_2), "analysis_snapshot": {"color_count": 9},
                       "analysis_data": {"color_count": 2}}
            sid = client.post("/api/projects/7/ai-sessions", json=payload).json()["data"]["id"]
            detail = client.get(f"/api/projects/7/ai-sessions/{sid}").json()["data"]
            self.assertIsNotNone(detail.get("analysis_sprite_id"))
            self.assertNotEqual(detail["reference_sprite_id"], detail["analysis_sprite_id"])
            self.assertEqual(detail["analysis_snapshot"], {"color_count": 9})
            old_id = detail["analysis_sprite_id"]
            legacy = {"name": "Hai ảnh", "prompt": "edited", "reference_image": None, "analysis_data": None}
            self.assertEqual(client.put(f"/api/projects/7/ai-sessions/{sid}", json=legacy).status_code, 200)
            detail = client.get(f"/api/projects/7/ai-sessions/{sid}").json()["data"]
            self.assertIsNone(detail["reference_sprite_id"])
            self.assertEqual(detail["analysis_sprite_id"], old_id)
            self.assertEqual(detail["analysis_snapshot"], {"color_count": 9})
            # Xoá ảnh raw trong kho vẫn gỡ liên kết Phân tích và giữ bản lưu phiên.
            deleted = client.delete(f"/api/sprites/{old_id}/raw?project_id=7")
            self.assertEqual(deleted.status_code, 200)
            detail = client.get(f"/api/projects/7/ai-sessions/{sid}").json()["data"]
            self.assertIsNone(detail["analysis_sprite_id"])
            self.assertEqual(detail["analysis_snapshot"], {"color_count": 9})

    def test_analysis_column_migration_preserves_legacy_rows(self):
        """Chỉ thêm cột nullable, chạy hai lần vẫn giữ nguyên toàn bộ giá trị hàng cũ."""
        from backend.db_schema import ensure_ai_session_columns
        legacy_engine = create_engine("sqlite:///:memory:")
        self.addCleanup(legacy_engine.dispose)
        with legacy_engine.begin() as conn:
            conn.execute(text("CREATE TABLE project_ai_sessions (id INTEGER PRIMARY KEY, project_id INTEGER, name TEXT, normalized_name TEXT, reference_sprite_id INTEGER, analysis_data TEXT, prompt TEXT)"))
            conn.execute(text("INSERT INTO project_ai_sessions VALUES (1, 7, 'Cũ', 'cũ', 20, :analysis, 'prompt cũ')"), {"analysis": '{"color_count":2}'})
            before = conn.execute(text("SELECT * FROM project_ai_sessions")).first()
            ensure_ai_session_columns(conn)
            ensure_ai_session_columns(conn)
            after = conn.execute(text("SELECT id,project_id,name,normalized_name,reference_sprite_id,analysis_data,prompt FROM project_ai_sessions")).first()
            self.assertEqual(tuple(before), tuple(after))
            self.assertEqual(tuple(conn.execute(text("SELECT analysis_sprite_id,analysis_snapshot FROM project_ai_sessions")).first()), (None, None))

    def test_delete_failure_rolls_back_links_and_session(self):
        """Commit lỗi khi xoá phải hoàn lại cả phiên lẫn liên kết ảnh."""
        with self._client(), TestClient(self.app) as client:
            sid = client.post("/api/projects/7/ai-sessions", json={"name": "Xoá lỗi", "prompt": "knight", "output_sprite_ids": [self.sprite_1_id]}).json()["data"]["id"]
            with patch.object(self.db, "commit", side_effect=RuntimeError("commit failed")):
                self.assertEqual(client.delete(f"/api/projects/7/ai-sessions/{sid}").status_code, 500)
            self.assertEqual(client.get(f"/api/projects/7/ai-sessions/{sid}").status_code, 200)
            self.assertEqual(self.db.execute(text("SELECT COUNT(*) FROM project_ai_session_sprites WHERE session_id=:id"), {"id": sid}).scalar(), 1)
