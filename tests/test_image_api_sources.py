# 1. THƯ VIỆN NỀN TẢNG (Môi trường và kiểm thử)
import os
import unittest
from unittest.mock import patch

# 2. THƯ VIỆN BÊN NGOÀI (CSDL cô lập)
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Di chuyển dữ liệu và nghiệp vụ)
from backend.db_schema import ensure_project_columns
from backend.repositories.project_repository import ProjectRepository
from backend.services.project_service import ProjectService
from backend.services.ai_credentials_service import AiCredentialsService
from backend.api.v1.projects import update_project_api_config
from backend.schemas.project import ProjectApiConfigRequest

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Khóa giả phục vụ kiểm thử)
ENV = {"IMAGE_GEN_PROVIDER": "openai", "IMAGE_GEN_API_KEY": "system-test-key",
       "IMAGE_GEN_MODEL": "system-model", "IMAGE_GEN_BASE_URL": "https://system.example/v1"}


class TestImageApiSources(unittest.TestCase):
    """Bảo đảm nguồn được chọn rõ ràng, bảo toàn dữ liệu và xác minh trước lưu."""

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        self.db = Session(self.engine)
        self.db.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY, name TEXT, created_at TEXT)"))
        ensure_project_columns(self.db)
        self.db.execute(text("INSERT INTO projects (id, name) VALUES (1, 'Dự án thử')"))
        self.db.commit()
        self.repo = ProjectRepository()
        self.service = ProjectService(repository=self.repo)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def resolve(self, **kwargs):
        """Đọc cấu hình của dự án qua repository thật."""
        return AiCredentialsService.resolve_image_configuration(
            project_id=1, db=self.db, project_service=self.service, **kwargs)

    def test_legacy_migration_is_once_and_preserves_inactive_key(self):
        self.db.execute(text("ALTER TABLE projects ADD COLUMN image_gen_model VARCHAR(100) NULL"))
        self.db.execute(text("""UPDATE projects SET image_gen_source=NULL, api_provider='openai',
            openai_api_key='openai-test-key', gemini_api_key='gemini-test-key', image_gen_model='legacy-model' WHERE id=1"""))
        ensure_project_columns(self.db)
        cfg = self.repo.get_api_config(self.db, 1)
        self.assertEqual(cfg["image_gen_source"], "openai")
        self.assertEqual(cfg["openai_image_gen_model"], "legacy-model")
        self.assertEqual(cfg["gemini_image_gen_model"], "gemini-nano-banana-2.1")
        self.assertEqual(cfg["_gemini_raw_key"], "gemini-test-key")
        self.db.execute(text("UPDATE projects SET image_gen_source='system', image_gen_model='stale' WHERE id=1"))
        ensure_project_columns(self.db)
        self.assertEqual(self.repo.get_api_config(self.db, 1)["openai_image_gen_model"], "legacy-model")
        self.assertEqual(self.repo.get_api_config(self.db, 1)["image_gen_source"], "system")

    def test_new_schema_has_no_openai_base_column(self):
        columns = {row[1] for row in self.db.execute(text("PRAGMA table_info(projects)"))}
        self.assertNotIn("openai_base_url", columns)

    def test_new_project_starts_with_system(self):
        project = self.repo.create(self.db, name="Mới")
        self.assertEqual(self.repo.get_api_config(self.db, project["id"])["image_gen_source"], "system")

    def test_system_ignores_saved_project_keys_models_and_legacy_env(self):
        self.db.execute(text("""UPDATE projects SET image_gen_source='system', api_provider='gemini',
            gemini_api_key='project-key', gemini_image_gen_model='project-model' WHERE id=1"""))
        with patch.dict(os.environ, ENV, clear=True):
            cfg = self.resolve()
        self.assertEqual((cfg["api_key"], cfg["provider"], cfg["model"], cfg["base_url"]),
                         ("system-test-key", "openai", "system-model", "https://api.openai.com/v1"))

    def test_project_missing_key_never_uses_env(self):
        self.db.execute(text("UPDATE projects SET image_gen_source='openai', openai_api_key=NULL WHERE id=1"))
        with patch.dict(os.environ, ENV, clear=True):
            cfg = self.resolve()
        self.assertIsNone(cfg["api_key"])
        self.assertFalse(cfg["ready"])
        self.assertEqual(cfg["provider"], "openai")

    def test_project_missing_model_is_not_hidden_by_repository_defaults(self):
        self.db.execute(text("""UPDATE projects SET image_gen_source='openai',
            openai_api_key='project-test-key', openai_image_gen_model=NULL WHERE id=1"""))
        with patch.dict(os.environ, ENV, clear=True):
            cfg = self.resolve()
        self.assertFalse(cfg["ready"])
        self.assertIsNone(cfg["model"])

    def test_system_missing_model_never_uses_provider_default(self):
        self.db.execute(text("UPDATE projects SET image_gen_source='system' WHERE id=1"))
        with patch.dict(os.environ, {"IMAGE_GEN_PROVIDER": "openai", "IMAGE_GEN_API_KEY": "test-key"}, clear=True):
            cfg = self.resolve()
        self.assertFalse(cfg["ready"])
        self.assertIsNone(cfg["model"])

    def test_unknown_system_provider_is_rejected(self):
        with patch.dict(os.environ, {**ENV, "IMAGE_GEN_PROVIDER": "unknown"}, clear=True):
            with self.assertRaises(ValueError):
                self.resolve(source="system")

    def test_request_cannot_redirect_saved_key_or_replace_saved_model(self):
        with patch.dict(os.environ, ENV, clear=True):
            for overrides in ({"provider": "gemini"}, {"model": "other-model"}):
                with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                    self.resolve(source="system", **overrides)

    @patch("backend.providers.factory.AiProviderFactory.get_provider")
    def test_save_validates_then_switches_without_deleting_keys(self, factory):
        factory.return_value.test_connection.return_value = (True, "Hợp lệ")
        self.service.update_api_config(self.db, 1, image_gen_source="gemini", gemini_api_key="gemini-test-key", gemini_image_gen_model="gemini-custom")
        self.service.update_api_config(self.db, 1, image_gen_source="openai", openai_api_key="openai-test-key", openai_image_gen_model="openai-custom")
        with patch.dict(os.environ, ENV, clear=True):
            self.service.update_api_config(self.db, 1, image_gen_source="system")
        cfg = self.repo.get_api_config(self.db, 1)
        self.assertEqual(cfg["image_gen_source"], "system")
        self.assertEqual(cfg["_gemini_raw_key"], "gemini-test-key")
        self.assertEqual(cfg["_openai_raw_key"], "openai-test-key")
        self.assertEqual(cfg["gemini_image_gen_model"], "gemini-custom")
        self.assertEqual(cfg["openai_image_gen_model"], "openai-custom")
        self.assertEqual(factory.return_value.test_connection.call_args.kwargs["model"], "system-model")

    @patch("backend.providers.factory.AiProviderFactory.get_provider")
    def test_failed_validation_does_not_write_any_candidate_fields(self, factory):
        factory.return_value.test_connection.return_value = (False, "Key không hợp lệ")
        before = self.repo.get_api_config(self.db, 1)
        with self.assertRaises(ValueError):
            self.service.update_api_config(self.db, 1, image_gen_source="openai", openai_api_key="bad-key", openai_image_gen_model="bad-model")
        self.assertEqual(self.repo.get_api_config(self.db, 1), before)

    @patch("backend.providers.factory.AiProviderFactory.get_provider")
    def test_empty_key_keeps_saved_key_and_checks_it(self, factory):
        factory.return_value.test_connection.return_value = (True, "Hợp lệ")
        self.service.update_api_config(self.db, 1, image_gen_source="gemini", gemini_api_key="gemini-test-key", gemini_image_gen_model="gemini-custom")
        self.service.update_api_config(self.db, 1, image_gen_source="gemini", gemini_api_key="", gemini_image_gen_model="changed-model")
        self.assertEqual(factory.return_value.test_connection.call_args.kwargs["api_key"], "gemini-test-key")
        self.assertEqual(self.repo.get_api_config(self.db, 1)["_gemini_raw_key"], "gemini-test-key")

    def test_missing_key_blocks_save_without_network(self):
        with patch.dict(os.environ, ENV, clear=True), patch("backend.providers.factory.AiProviderFactory.get_provider") as factory:
            with self.assertRaises(ValueError):
                self.service.update_api_config(self.db, 1, image_gen_source="openai", openai_image_gen_model="model")
            factory.assert_not_called()

    @patch("backend.providers.factory.AiProviderFactory.get_provider")
    def test_manual_system_check_uses_env_even_if_private_keys_exist(self, factory):
        factory.return_value.test_connection.return_value = (True, "Hợp lệ")
        self.db.execute(text("UPDATE projects SET image_gen_source='openai', openai_api_key='private-key' WHERE id=1"))
        with patch.dict(os.environ, ENV, clear=True):
            result = self.service.test_project_connection(self.db, 1, image_gen_source="system")
        self.assertEqual(result["status"], "success")
        self.assertEqual(factory.return_value.test_connection.call_args.kwargs["api_key"], "system-test-key")
        self.assertEqual(self.repo.get_api_config(self.db, 1)["image_gen_source"], "openai")

    def test_api_reports_validation_error_as_400(self):
        with patch("backend.api.v1.projects.check_project_access"), patch("backend.api.v1.projects.project_service", self.service):
            with self.assertRaises(HTTPException) as caught:
                update_project_api_config(1, ProjectApiConfigRequest(image_gen_source="gemini"), current_user=None, db=self.db)
        self.assertEqual(caught.exception.status_code, 400)

    @patch("backend.providers.image_gen.base._get")
    def test_cloudflare_system_check_only_reads_model_metadata(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"success": True, "result": [{"name": "@cf/black-forest-labs/flux-1-schnell"}]}
        env = {"IMAGE_GEN_PROVIDER": "cloudflare", "CLOUDFLARE_API_TOKEN": "cf-test-token",
               "CLOUDFLARE_ACCOUNT_ID": "a" * 32, "CLOUDFLARE_MODEL_ID": "@cf/black-forest-labs/flux-1-schnell"}
        with patch.dict(os.environ, env, clear=True), patch("backend.providers.image_gen.base._post") as post:
            self.service.update_api_config(self.db, 1, image_gen_source="system")
        post.assert_not_called()
        self.assertTrue(get.call_args.args[0].endswith("/ai/models/search"))
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer cf-test-token")
