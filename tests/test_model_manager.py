"""
Kiểm thử đơn vị và tích hợp cho ModelManagerService và API `/api/models`:
- Tự nhận diện model có sẵn, không bắt tải lại.
- Tải xuống có nối tiếp (HTTP Range), hủy tải giữ `.part`, kiểm tra toàn vẹn SHA-256 & header GGUF.
- Chặn xóa hoặc đổi thư mục lưu trữ khi model đang được sử dụng.
- Cách ly trạng thái tính năng khi thiếu model phụ thuộc.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử, Hệ thống & Băm)
# ========================================================
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# TestClient: Kiểm thử trực tiếp tuyến API FastAPI `/api/models`
from fastapi.testclient import TestClient

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (App, Runtime & Model Manager)
# ========================================================
from backend.main import app
from backend.services.ai_runtime_manager import AiRuntimeManager
from backend.services.model_manager_service import ModelManagerError, ModelManagerService

# ========================================================
# 4. ĐỊNH DẠNG GIAO DIỆN & CẤU HÌNH (Constants)
# ========================================================
VALID_GGUF_BYTES = b"GGUF\x03\x00\x00\x00sample-model-payload-for-testing"
VALID_GGUF_SHA256 = hashlib.sha256(VALID_GGUF_BYTES).hexdigest()


class _FakeStreamResponse:
    """Giả lập phản hồi HTTP stream hỗ trợ mã 200 và 206 Partial Content."""

    def __init__(self, status_code: int, body: bytes):
        self.status_code = status_code
        self._body = body
        self.headers = {"Content-Length": str(len(body))}

    def iter_content(self, chunk_size: int = 1024):
        for idx in range(0, len(self._body), chunk_size):
            yield self._body[idx:idx + chunk_size]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestModelManager(unittest.TestCase):
    """Bộ kiểm thử cho phân hệ quản lý và tải model AI Local."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="sprite_model_mgr_test_"))
        self.data_dir = self.tmp_dir / "user_data"
        self.models_dir = self.data_dir / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.tmp_dir / "models_manifest.json"
        self.manifest_data = {
            "schema_version": 2,
            "runtime": {
                "id": "llama_cpp_runtime",
                "display_name": "Runtime AI Local (llama-server)",
                "archive_filename": "llama-cpp-win-x64.zip",
                "download_url": "https://example.test/llama-cpp-win-x64.zip",
                "target_relative_dir": "tools/llama-cpp",
                "sha256": "",
                "required_files": ["llama-server.exe", "llama.dll"],
            },
            "packs": [
                {
                    "id": "prompt_enhancer",
                    "title": "Prompt Enhancer Offline",
                    "description": "Test pack",
                    "model_ids": ["hunyuan_enhancer"],
                    "requires_runtime": True,
                },
                {
                    "id": "rag_chatbot",
                    "title": "Chatbot RAG Offline",
                    "description": "Test rag pack",
                    "model_ids": ["qwen_chat"],
                    "requires_runtime": True,
                },
            ],
            "models": [
                {
                    "id": "hunyuan_enhancer",
                    "group": "prompt_enhancer",
                    "group_label": "Prompt Enhancer Offline",
                    "display_name": "Hunyuan Test",
                    "description": "Test model",
                    "feature_dependency": "Prompt Enhancer",
                    "kind": "gguf",
                    "slot_id": "hunyuan_enhancer",
                    "filename": "hunyuan-test.gguf",
                    "subpath": "prompt_enhancer/hunyuan-test.gguf",
                    "dev_relative_path": "nonexistent/hunyuan-test.gguf",
                    "env_var": "",
                    "download_url": "https://example.test/hunyuan-test.gguf",
                    "size_bytes": len(VALID_GGUF_BYTES),
                    "sha256": VALID_GGUF_SHA256,
                    "min_ram_mb": 1024,
                },
                {
                    "id": "qwen_chat",
                    "group": "rag_chatbot",
                    "group_label": "Chatbot RAG Offline",
                    "display_name": "Qwen Test",
                    "description": "Test chat",
                    "feature_dependency": "Chatbot RAG",
                    "kind": "gguf",
                    "slot_id": "qwen_chat",
                    "filename": "qwen-test.gguf",
                    "subpath": "rag_chatbot/llm/qwen-test.gguf",
                    "dev_relative_path": "nonexistent/qwen-test.gguf",
                    "env_var": "",
                    "download_url": "https://example.test/qwen-test.gguf",
                    "size_bytes": len(VALID_GGUF_BYTES),
                    "sha256": VALID_GGUF_SHA256,
                    "min_ram_mb": 1024,
                },
            ],
        }
        self.manifest_path.write_text(json.dumps(self.manifest_data), encoding="utf-8")
        ModelManagerService._tasks.clear()

        self.env_patcher = patch.dict(
            os.environ,
            {
                "SPRITE_DATA_DIR": str(self.data_dir),
            },
            clear=False,
        )
        self.manifest_patcher = patch(
            "backend.services.model_manager_service.get_models_manifest_path",
            return_value=self.manifest_path,
        )
        self.runtime_dir = self.tmp_dir / "tools" / "llama-cpp"
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        (self.runtime_dir / "llama-server.exe").write_bytes(b"MZ")
        (self.runtime_dir / "llama.dll").write_bytes(b"DLL")
        self.llama_patcher = patch(
            "backend.services.model_manager_service.get_llama_server_exe",
            return_value=self.runtime_dir / "llama-server.exe",
        )
        self.in_use_patcher = patch.object(AiRuntimeManager, "is_slot_in_use", return_value=False)
        self.any_in_use_patcher = patch.object(AiRuntimeManager, "is_any_slot_in_use", return_value=False)
        self.env_patcher.start()
        self.manifest_patcher.start()
        self.llama_patcher.start()
        self.in_use_patcher.start()
        self.any_in_use_patcher.start()

    def tearDown(self):
        self.any_in_use_patcher.stop()
        self.in_use_patcher.stop()
        self.llama_patcher.stop()
        self.manifest_patcher.stop()
        self.env_patcher.stop()
        ModelManagerService._tasks.clear()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_auto_detect_existing_model_and_feature_isolation(self):
        """Tự nhận diện model đã có sẵn và chỉ báo thiếu đúng tính năng chưa có model."""
        (self.models_dir / "hunyuan-test.gguf").write_bytes(VALID_GGUF_BYTES)
        listing = ModelManagerService.list_models()
        by_id = {m["id"]: m for m in listing["models"]}

        self.assertTrue(by_id["hunyuan_enhancer"]["installed"])
        self.assertFalse(by_id["qwen_chat"]["installed"])
        self.assertTrue(listing["features"]["prompt_enhancer"]["available"])
        self.assertFalse(listing["features"]["rag_chatbot"]["available"])

        verify = ModelManagerService.verify_model("hunyuan_enhancer")
        self.assertTrue(verify["valid"])
        self.assertEqual(verify["sha256"], VALID_GGUF_SHA256)

    def test_download_resume_from_partial_and_verify_sha256(self):
        """Tiếp tục tải gián đoạn qua HTTP Range 206 vào đúng thư mục con, xác minh SHA-256 và đổi tên nguyên tử."""
        dest_file = self.models_dir / "rag_chatbot" / "llm" / "qwen-test.gguf"
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        part_file = dest_file.with_name("qwen-test.gguf.part")
        split_at = 10
        part_file.write_bytes(VALID_GGUF_BYTES[:split_at])
        remainder = VALID_GGUF_BYTES[split_at:]

        with patch("backend.services.model_manager_service.requests.get", return_value=_FakeStreamResponse(206, remainder)) as mock_get:
            task = ModelManagerService._get_task("qwen_chat")
            entry = ModelManagerService._get_entry("qwen_chat")
            ModelManagerService._download_worker(entry, task)

        self.assertEqual(mock_get.call_args.kwargs["headers"].get("Range"), f"bytes={split_at}-")
        self.assertEqual(task.status, "installed")
        self.assertTrue(dest_file.is_file())
        self.assertFalse(part_file.exists())
        self.assertEqual(dest_file.read_bytes(), VALID_GGUF_BYTES)

    def test_auto_download_and_extract_missing_llama_runtime(self):
        """Khi thiếu runtime llama-server, hệ thống tự tải và giải nén an toàn vào tools/llama-cpp/."""
        empty_rt_dir = self.tmp_dir / "empty_runtime"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("llama-server.exe", b"MZ-server")
            zf.writestr("llama.dll", b"DLL-core")
        zip_bytes = buf.getvalue()

        with patch("backend.services.model_manager_service.get_llama_server_exe", return_value=empty_rt_dir / "llama-server.exe"), \
             patch("backend.services.model_manager_service.requests.get", return_value=_FakeStreamResponse(200, zip_bytes)):
            self.assertFalse(ModelManagerService._get_runtime_status()["installed"])
            ModelManagerService._ensure_runtime_installed(MagicMock(is_set=lambda: False))
            self.assertTrue(ModelManagerService._get_runtime_status()["installed"])
            self.assertEqual((empty_rt_dir / "llama-server.exe").read_bytes(), b"MZ-server")

    def test_download_rejects_corrupted_sha256_and_cleans_part(self):
        """Từ chối tệp tải bị sai SHA-256 và tự động xóa tệp tạm hỏng."""
        bad_bytes = b"GGUF\x03\x00\x00\x00corrupted-bytes"
        with patch("backend.services.model_manager_service.requests.get", return_value=_FakeStreamResponse(200, bad_bytes)):
            task = ModelManagerService._get_task("qwen_chat")
            entry = ModelManagerService._get_entry("qwen_chat")
            ModelManagerService._download_worker(entry, task)

        self.assertEqual(task.status, "error")
        self.assertIn("SHA-256", task.error)
        self.assertFalse((self.models_dir / "qwen-test.gguf").exists())
        self.assertFalse((self.models_dir / "qwen-test.gguf.part").exists())

    def test_block_delete_and_storage_change_while_in_use(self):
        """Chặn xóa model hoặc đổi thư mục lưu trữ khi model đang được sử dụng."""
        (self.models_dir / "hunyuan-test.gguf").write_bytes(VALID_GGUF_BYTES)
        with patch.object(AiRuntimeManager, "is_slot_in_use", return_value=True):
            with self.assertRaises(ModelManagerError) as ctx:
                ModelManagerService.delete_model("hunyuan_enhancer")
            self.assertEqual(ctx.exception.status_code, 409)

        with patch.object(AiRuntimeManager, "is_any_slot_in_use", return_value=True):
            with self.assertRaises(ModelManagerError) as ctx2:
                ModelManagerService.set_models_dir(str(self.tmp_dir / "new_models"))
            self.assertEqual(ctx2.exception.status_code, 409)

        # Khi đã dừng model thì cho phép đổi thư mục và lưu vào config.json
        new_dir = self.tmp_dir / "custom_models"
        res = ModelManagerService.set_models_dir(str(new_dir))
        self.assertEqual(Path(res["system"]["models_dir"]), new_dir.resolve())
        saved_cfg = json.loads((self.data_dir / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(saved_cfg["models_dir"]), new_dir.resolve())

    def test_api_endpoints_and_gguf_header_guard(self):
        """Kiểm tra tuyến API /api/models và cơ chế chặn tệp hỏng trước khi nạp vào AiRuntimeManager."""
        bad_file = self.tmp_dir / "bad.gguf"
        bad_file.write_bytes(b"NOT_GGUF_DATA")
        with self.assertRaises(RuntimeError):
            AiRuntimeManager._verify_gguf_header(bad_file)

        client = TestClient(app)
        resp = client.get("/api/models")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("models", body)
        self.assertIn("system", body)
        self.assertIn("features", body)


if __name__ == "__main__":
    unittest.main()
