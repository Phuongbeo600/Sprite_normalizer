"""Kiểm thử chế độ Online cho Chatbot RAG (Cloudflare Embedding + Groq 120B SSE + tách Index)."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử, Thư mục tạm & JSON)
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# 2. THƯ VIỆN BÊN NGOÀI (NumPy, FastAPI TestClient & SQLAlchemy in-memory)
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API, RAG, Embedding, Service & Security)
from backend.api.router import api_router
from backend.core.security import create_access_token
from backend.db_schema import bootstrap_schema
from backend.providers.base import AiProviderError
from backend.services.offline_chat.offline_chat_service import OfflineChatService
from backend.services.offline_chat.rag.embedding_service import CloudflareEmbeddingService
from backend.services.offline_chat.rag.indexer import KnowledgeIndexer
from backend.services.offline_chat.rag.rag_service import OfflineRagService

# 4. CẤU HÌNH KIỂM THỬ (Khóa giả lập, không gọi mạng thật)
_TEST_ACCOUNT_ID = "0123456789abcdef0123456789abcdef"
_ONLINE_ENV = {
    "GROQ_API_KEY": "gsk_test_online_chat",
    "ONLINE_CHAT_GROQ_MODEL": "openai/gpt-oss-120b",
    "CLOUDFLARE_API_TOKEN": "cf_test_token",
    "CLOUDFLARE_ACCOUNT_ID": _TEST_ACCOUNT_ID,
    "CLOUDFLARE_EMBEDDING_MODEL": "@cf/baai/bge-m3",
}


class TestCloudflareEmbeddingAndIndexIsolation(unittest.TestCase):
    """Kiểm thử Cloudflare Embedding và tách biệt Vector Index giữa Online và Local."""

    @patch("backend.services.offline_chat.rag.embedding_service.requests.post")
    def test_cloudflare_embed_texts_chuan_hoa_l2_va_bao_loi_429(self, mock_post):
        """Gọi đúng endpoint Cloudflare @cf/baai/bge-m3, trả vector L2 và báo lỗi 429 không retry."""
        ok_resp = MagicMock(status_code=200)
        ok_resp.json.return_value = {"success": True, "result": {"data": [[3.0, 4.0]]}}
        mock_post.return_value = ok_resp

        with patch.dict("os.environ", _ONLINE_ENV):
            mat = CloudflareEmbeddingService.embed_texts(["Sprite pixel art"])
        self.assertEqual(mat.shape, (1, 2))
        self.assertAlmostEqual(float(np.linalg.norm(mat[0])), 1.0, places=5)
        called_url = mock_post.call_args.args[0]
        self.assertIn(f"/accounts/{_TEST_ACCOUNT_ID}/ai/run/@cf/baai/bge-m3", called_url)

        err_resp = MagicMock(status_code=429)
        mock_post.return_value = err_resp
        with patch.dict("os.environ", _ONLINE_ENV), self.assertRaises(AiProviderError) as ctx:
            CloudflareEmbeddingService.embed_texts(["test"])
        self.assertEqual(ctx.exception.status_code, 429)

    def test_tach_rieng_index_online_va_local_cung_nguon_markdown(self):
        """Online và Local đọc chung docs/knowledge nhưng lưu index riêng, hỗ trợ đồng bộ tăng dần."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kb_dir = root / "knowledge"
            kb_dir.mkdir()
            (kb_dir / "guide.md").write_text("# Walk Cycle\nSprite có 15 khung hình 3x5.", encoding="utf-8")

            local_calls = []
            online_calls = []

            def fake_local_embed(texts):
                local_calls.append(len(texts))
                return np.tile(np.array([[1.0, 0.0]], dtype=np.float32), (len(texts), 1))

            def fake_online_embed(texts):
                online_calls.append(len(texts))
                return np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float32), (len(texts), 1))

            local_indexer = KnowledgeIndexer(
                knowledge_dir=kb_dir,
                index_dir=root / "index_local",
                embed_texts_fn=fake_local_embed,
            )
            online_indexer = KnowledgeIndexer(
                knowledge_dir=kb_dir,
                index_dir=root / "index_online",
                embedding_provider=CloudflareEmbeddingService.PROVIDER_ID,
                embedding_model_id="@cf/baai/bge-m3",
                embed_texts_fn=fake_online_embed,
            )

            res_local = local_indexer.sync_index()
            res_online = online_indexer.sync_index()
            self.assertEqual(res_local["status"], "synced")
            self.assertEqual(res_online["status"], "synced")
            self.assertEqual(local_indexer.get_status()["embedding_dim"], 2)
            self.assertEqual(online_indexer.get_status()["embedding_dim"], 3)
            self.assertEqual(online_indexer.get_status()["embedding_provider"], "cloudflare_workers_ai")

            # Lần 2 không thay đổi tài liệu -> không gọi embed lại
            self.assertEqual(online_indexer.sync_index()["status"], "up_to_date")
            self.assertEqual(len(online_calls), 1)

            # Thêm 1 file mới -> chỉ embed file mới, tái sử dụng file cũ
            (kb_dir / "export.md").write_text("# Godot 4\nXuất gói .zip tự động.", encoding="utf-8")
            inc = online_indexer.sync_index()
            self.assertEqual(inc["added"], 1)
            self.assertEqual(inc["reused"], 1)
            self.assertEqual(len(local_calls), 1)


class TestOnlineRagChatbotApi(unittest.TestCase):
    """Kiểm thử end-to-end API /api/offline-chat/* ở chế độ Online (SSE, trích dẫn nguồn, không nạp Local)."""

    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.sessions = sessionmaker(bind=self.engine)
        with self.engine.begin() as conn, patch.dict("os.environ", {"SPRITE_ENABLE_DEMO_ACCOUNTS": "false"}):
            bootstrap_schema(conn)
            conn.execute(text("INSERT INTO users (id, username, password, ai_mode) VALUES (201, 'online@test.com', 'x', 'online')"))
        app = FastAPI()
        app.include_router(api_router)
        self.client = TestClient(app)
        self.db_patch = patch("backend.db.SessionLocal", self.sessions)
        self.rag_db_patch = patch("backend.api.v1.offline_chat._get_db_factory", return_value=self.sessions)
        self.db_patch.start()
        self.rag_db_patch.start()
        self.headers = {"Authorization": f"Bearer {create_access_token({'sub': '201'})}"}

    def tearDown(self):
        self.rag_db_patch.stop()
        self.db_patch.stop()
        self.client.close()
        self.engine.dispose()

    @patch("backend.services.ai_runtime_manager.AiRuntimeManager.get_all_status", side_effect=AssertionError("Không được chạm Local"))
    def test_online_status_khong_cham_local_va_bao_thieu_key(self, _mock_runtime):
        """GET /status ở chế độ Online trả online_api + knowledge mà không đọc RAM/slot Local."""
        with patch.dict("os.environ", _ONLINE_ENV):
            res = self.client.get("/api/offline-chat/status", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["mode"], "online")
        self.assertTrue(data["online_api"]["ready"])
        self.assertEqual(data["online_api"]["groq_model"], "openai/gpt-oss-120b")
        self.assertEqual(data["online_api"]["cloudflare_model"], "@cf/baai/bge-m3")
        self.assertNotIn("runtime", data)

    @patch("backend.services.ai_runtime_manager.AiRuntimeManager.use_slot", side_effect=AssertionError("Không được nạp Local"))
    @patch("backend.services.ai_runtime_manager.AiRuntimeManager.get_slot_status", side_effect=AssertionError("Không được kiểm tra slot Local"))
    @patch("backend.providers.groq_translation_provider.requests.post")
    def test_online_stream_rag_va_groq_120b_sse_luu_lich_su_va_nguon(self, mock_groq_post, _mock_slot_status, _mock_use_slot):
        """POST /stream ở chế độ Online truy xuất vector Online, stream Groq 120B (bỏ reasoning), lưu DB + sources."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kb_dir = root / "knowledge"
            kb_dir.mkdir()
            (kb_dir / "walk.md").write_text("# Walk Cycle\nChu kỳ đi bộ gồm 15 khung hình theo lưới 3x5.", encoding="utf-8")

            online_indexer = KnowledgeIndexer(
                knowledge_dir=kb_dir,
                index_dir=root / "online_idx",
                embedding_provider=CloudflareEmbeddingService.PROVIDER_ID,
                embedding_model_id="@cf/baai/bge-m3",
                embed_texts_fn=lambda texts: np.tile(np.array([[1.0, 0.0]], dtype=np.float32), (len(texts), 1)),
            )
            online_rag = OfflineRagService(
                indexer=online_indexer,
                embed_query_fn=lambda _q: np.array([1.0, 0.0], dtype=np.float32),
            )
            online_service = OfflineChatService(rag_service=online_rag, mode="online")

            sse_lines = [
                'data: {"choices": [{"delta": {"reasoning": "suy luan an"}}]}',
                'data: {"choices": [{"delta": {"content": "<think>nhap</think>Chu kỳ đi bộ gồm "}}]}',
                'data: {"choices": [{"delta": {"content": "15 khung hình 3x5."}}]}',
                "data: [DONE]",
            ]
            fake_groq_resp = MagicMock(status_code=200)
            fake_groq_resp.iter_lines.return_value = iter(sse_lines)
            mock_groq_post.return_value = fake_groq_resp

            with patch.dict("os.environ", _ONLINE_ENV), patch("backend.api.v1.offline_chat._get_service", return_value=online_service):
                with self.client.stream(
                    "POST",
                    "/api/offline-chat/stream",
                    headers=self.headers,
                    json={"message": "Walk cycle có mấy khung hình?", "request_id": "online-req-001"},
                ) as resp:
                    self.assertEqual(resp.status_code, 200)
                    body = "".join(resp.iter_text())

        self.assertNotIn("loading_model", body)
        self.assertNotIn("suy luan an", body)
        self.assertNotIn("<think>", body)
        self.assertIn('"sources": [', body)
        self.assertIn("walk.md", body)
        streamed_text = "".join(
            json.loads(line[5:].strip()).get("text", "")
            for line in body.splitlines()
            if line.startswith("data:") and line[5:].strip() not in ("", "[DONE]")
        )
        self.assertEqual(streamed_text, "Chu kỳ đi bộ gồm 15 khung hình 3x5.")
        self.assertIn("data: [DONE]", body)

        sent_payload = mock_groq_post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["model"], "openai/gpt-oss-120b")
        self.assertTrue(sent_payload["stream"])
        self.assertFalse(sent_payload["include_reasoning"])

        # Xác nhận đã lưu vào DB kèm nguồn trích dẫn
        with self.sessions() as db:
            row = db.execute(
                text("SELECT content, sources_json, status FROM offline_chat_messages WHERE role = 'assistant'")
            ).mappings().first()
            self.assertEqual(row["status"], "completed")
            self.assertIn("15 khung hình 3x5.", row["content"])
            self.assertEqual(json.loads(row["sources_json"])[0]["doc_path"], "walk.md")

    @patch("backend.services.offline_chat.offline_chat_service.OfflineChatService.stream_llm_answer", side_effect=AssertionError("Không được fallback Offline"))
    @patch("backend.providers.groq_translation_provider.requests.post")
    def test_online_loi_groq_tra_sse_failed_khong_fallback_offline(self, mock_groq_post, _mock_local_llm):
        """Khi Groq lỗi 429, trả lỗi SSE và ghi status='failed', tuyệt đối không chuyển sang Qwen Local."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kb_dir = root / "knowledge"
            kb_dir.mkdir()
            (kb_dir / "walk.md").write_text("# Walk Cycle\nChu kỳ đi bộ 3x5.", encoding="utf-8")
            online_indexer = KnowledgeIndexer(
                knowledge_dir=kb_dir,
                index_dir=root / "online_idx",
                embedding_provider=CloudflareEmbeddingService.PROVIDER_ID,
                embedding_model_id="@cf/baai/bge-m3",
                embed_texts_fn=lambda texts: np.tile(np.array([[1.0, 0.0]], dtype=np.float32), (len(texts), 1)),
            )
            online_service = OfflineChatService(
                rag_service=OfflineRagService(
                    indexer=online_indexer,
                    embed_query_fn=lambda _q: np.array([1.0, 0.0], dtype=np.float32),
                ),
                mode="online",
            )
            mock_groq_post.return_value = MagicMock(status_code=429)

            with patch.dict("os.environ", _ONLINE_ENV), patch("backend.api.v1.offline_chat._get_service", return_value=online_service):
                with self.client.stream(
                    "POST",
                    "/api/offline-chat/stream",
                    headers=self.headers,
                    json={"message": "Walk cycle là gì?", "request_id": "online-req-err"},
                ) as resp:
                    self.assertEqual(resp.status_code, 200)
                    body = "".join(resp.iter_text())

        self.assertIn('"status": "failed"', body)
        self.assertIn("hạn mức", body)
        self.assertIn("data: [DONE]", body)


if __name__ == "__main__":
    unittest.main()
