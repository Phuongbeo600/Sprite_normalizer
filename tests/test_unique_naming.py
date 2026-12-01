"""
Module: tests.test_unique_naming
Mục đích: Kiểm thử bộ chuẩn hóa tên thuần túy, ràng buộc UNIQUE theo phạm vi trong DB,
migration dữ liệu trùng lịch sử và mã lỗi HTTP 409 cho Project & AI Session.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Chuẩn hóa Unicode & Kiểm thử)
# ========================================================
import unicodedata
import unittest
from unittest.mock import patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Core, Schema, API & Services)
# ========================================================
from backend.api.dependencies import get_current_user_optional
from backend.api.v1.ai_sessions import ai_sessions_router
from backend.api.v1.projects import projects_router
from backend.core.naming import (
    AI_SESSION_NAME_MAX_LENGTH,
    PROJECT_NAME_MAX_LENGTH,
    name_comparison_key,
    normalize_display_name,
)
from backend.db import get_db
from backend.db_schema import bootstrap_schema, ensure_ai_session_columns, ensure_project_columns

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không dùng CSDL thật)
# ========================================================


class TestUniqueNaming(unittest.TestCase):
    """Kiểm thử chuẩn hóa NFC/khoảng trắng/hoa-thường, DB UNIQUE và HTTP 409."""

    def setUp(self):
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

        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)

        self.current_user = {"id": 11, "username": "alice", "role": "user"}
        self.app = FastAPI()
        self.app.include_router(projects_router, prefix="/api")
        self.app.include_router(ai_sessions_router, prefix="/api")
        self.app.dependency_overrides[get_db] = lambda: self.db
        self.app.dependency_overrides[get_current_user_optional] = lambda: self.current_user

    def test_core_normalize_nfc_whitespace_casefold_and_limits(self):
        """Chuẩn hóa NFC, gộp khoảng trắng thừa và kiểm tra giới hạn độ dài đúng chuẩn."""
        nfd = unicodedata.normalize("NFD", "  Hiệp   sĩ   Đỏ  ")
        nfc = unicodedata.normalize("NFC", "Hiệp sĩ Đỏ")
        self.assertEqual(normalize_display_name(nfd, max_length=255), nfc)
        self.assertEqual(name_comparison_key(nfd), name_comparison_key("HIỆP SĨ ĐỎ"))

        with self.assertRaises(ValueError):
            normalize_display_name("   \t\n  ", max_length=255, label="Tên dự án")
        with self.assertRaises(ValueError):
            normalize_display_name("a" * (PROJECT_NAME_MAX_LENGTH + 1), max_length=PROJECT_NAME_MAX_LENGTH, label="Tên dự án")
        with self.assertRaises(ValueError):
            normalize_display_name("a" * (AI_SESSION_NAME_MAX_LENGTH + 1), max_length=AI_SESSION_NAME_MAX_LENGTH, label="Tên phiên")

    def test_project_unique_name_by_owner_scope_and_409(self):
        """Chặn trùng tên dự án trong cùng chủ sở hữu (gồm public user_id IS NULL) bằng HTTP 409."""
        with TestClient(self.app) as client:
            # 1. Tạo dự án cho Alice (user 11)
            res1 = client.post("/api/projects", data={"name": "  Hiệp   Sĩ  "})
            self.assertEqual(res1.status_code, 200)
            p1_id = res1.json()["data"]["id"]
            self.assertEqual(res1.json()["data"]["name"], "Hiệp Sĩ")

            # Trùng theo NFD + khác hoa/thường + khoảng trắng -> 409 Conflict
            nfd_dup = unicodedata.normalize("NFD", "hiệp sĩ")
            res_dup = client.post("/api/projects", data={"name": nfd_dup})
            self.assertEqual(res_dup.status_code, 409)
            self.assertIsInstance(res_dup.json()["detail"], str)

            # Bob (user 22) tạo cùng tên vẫn hợp lệ
            self.current_user = {"id": 22, "username": "bob", "role": "user"}
            res_bob = client.post("/api/projects", data={"name": "Hiệp Sĩ"})
            self.assertEqual(res_bob.status_code, 200)

            # Đổi tên dự án Alice: tạo thêm dự án thứ 2 rồi đổi sang trùng dự án 1 -> 409
            self.current_user = {"id": 11, "username": "alice", "role": "user"}
            p2_id = client.post("/api/projects", data={"name": "Pháp Sư"}).json()["data"]["id"]
            res_rename_dup = client.put(f"/api/projects/{p2_id}", data={"name": "hiệp  sĩ"})
            self.assertEqual(res_rename_dup.status_code, 409)

            # Đổi tên chính dự án p1 sang chữ hoa khác (vẫn cùng normalized_name với chính mình) -> 200
            res_rename_self = client.put(f"/api/projects/{p1_id}", data={"name": "HIỆP SĨ"})
            self.assertEqual(res_rename_self.status_code, 200)

            # Dự án công khai (user_id=None -> owner_scope_id=0) cũng chặn trùng nhau
            self.current_user = None
            self.assertEqual(client.post("/api/projects", data={"name": "Mẫu chung"}).status_code, 200)
            self.assertEqual(client.post("/api/projects", data={"name": "mẫu  chung"}).status_code, 409)

    def test_ai_session_unique_name_by_project_scope_and_409(self):
        """Chặn trùng tên phiên AI trong cùng dự án bằng 409; cho phép trùng ở dự án khác và tự cập nhật chính mình."""
        with TestClient(self.app) as client:
            p1 = client.post("/api/projects", data={"name": "Dự án A"}).json()["data"]["id"]
            p2 = client.post("/api/projects", data={"name": "Dự án B"}).json()["data"]["id"]

            create_res = client.post(f"/api/projects/{p1}/ai-sessions", json={
                "name": "  Chiến   binh ",
                "prompt": "prompt 1",
            })
            self.assertEqual(create_res.status_code, 200)
            s1_id = create_res.json()["data"]["id"]
            self.assertEqual(create_res.json()["data"]["name"], "Chiến binh")

            # Trùng trong cùng p1 (NFD + hoa/thường) -> 409
            dup_res = client.post(f"/api/projects/{p1}/ai-sessions", json={
                "name": unicodedata.normalize("NFD", "chiến binh"),
                "prompt": "prompt 2",
            })
            self.assertEqual(dup_res.status_code, 409)
            self.assertIsInstance(dup_res.json()["detail"], str)

            # Cập nhật chính phiên s1 giữ nguyên tên -> 200
            update_self = client.put(f"/api/projects/{p1}/ai-sessions/{s1_id}", json={
                "name": "Chiến binh",
                "prompt": "prompt đã sửa",
            })
            self.assertEqual(update_self.status_code, 200)

            # Tạo thêm phiên s2 rồi đổi tên trùng s1 -> 409
            s2_id = client.post(f"/api/projects/{p1}/ai-sessions", json={
                "name": "Cung thủ",
                "prompt": "prompt cung",
            }).json()["data"]["id"]
            update_dup = client.put(f"/api/projects/{p1}/ai-sessions/{s2_id}", json={
                "name": "CHIẾN BINH",
                "prompt": "prompt cung",
            })
            self.assertEqual(update_dup.status_code, 409)

            # Dự án p2 tạo cùng tên vẫn thành công
            other_proj = client.post(f"/api/projects/{p2}/ai-sessions", json={
                "name": "Chiến binh",
                "prompt": "prompt p2",
            })
            self.assertEqual(other_proj.status_code, 200)

    def test_migration_handles_legacy_duplicates_safely_and_enforces_unique_index(self):
        """Migration dữ liệu trùng lịch sử không lỗi, giữ nguyên tên gốc và tạo được chỉ mục UNIQUE."""
        legacy_engine = create_engine("sqlite:///:memory:")
        self.addCleanup(legacy_engine.dispose)
        with legacy_engine.begin() as conn:
            conn.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY, name TEXT NOT NULL, user_id INTEGER NULL)"))
            conn.execute(text("""
                INSERT INTO projects (id, name, user_id) VALUES
                    (1, 'Dự án  A', 5),
                    (2, 'dự án a', 5),
                    (3, 'Dự án  A', NULL),
                    (4, 'dự án a', NULL)
            """))
            ensure_project_columns(conn)

            conn.execute(text("""
                CREATE TABLE project_ai_sessions (
                    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, name VARCHAR(150) NOT NULL, prompt TEXT NOT NULL
                )
            """))
            conn.execute(text("""
                INSERT INTO project_ai_sessions (id, project_id, name, prompt) VALUES
                    (1, 1, 'Phiên 1', 'p'),
                    (2, 1, 'phiên  1', 'p')
            """))
            ensure_ai_session_columns(conn)

            # Dữ liệu gốc giữ nguyên; bản ghi đầu giữ normalized_name, bản ghi trùng cũ giữ NULL
            proj_rows = conn.execute(text("SELECT id, name, owner_scope_id, normalized_name FROM projects ORDER BY id")).all()
            self.assertEqual([tuple(r) for r in proj_rows], [
                (1, "Dự án  A", 5, "dự án a"),
                (2, "dự án a", 5, None),
                (3, "Dự án  A", 0, "dự án a"),
                (4, "dự án a", 0, None),
            ])
            sess_rows = conn.execute(text("SELECT id, name, normalized_name FROM project_ai_sessions ORDER BY id")).all()
            self.assertEqual([tuple(r) for r in sess_rows], [
                (1, "Phiên 1", "phiên 1"),
                (2, "phiên  1", None),
            ])

            insp = inspect(conn)
            self.assertIn("uq_project_owner_normalized_name", {i["name"] for i in insp.get_indexes("projects")})
            self.assertIn("uq_ai_session_project_normalized_name", {i["name"] for i in insp.get_indexes("project_ai_sessions")})
