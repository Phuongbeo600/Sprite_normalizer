"""Kiểm tra chế độ AI theo tài khoản và ngăn Online chạy nhầm model Local."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử và thay thế tài nguyên)
import unittest
from unittest.mock import patch

# 2. THƯ VIỆN BÊN NGOÀI (HTTP và CSDL trong bộ nhớ)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Lược đồ, tài khoản và API)
from backend.db_schema import bootstrap_schema, ensure_user_columns
from backend.repositories.user_repository import UserRepository
from backend.core.security import create_access_token
from backend.api.router import api_router

# 4. CẤU HÌNH KIỂM THỬ (CSDL độc lập, không dùng DB thật)


class TestAiMode(unittest.TestCase):
    """Xác nhận lưu cấu hình, nâng cấp dữ liệu cũ và bảo vệ các điểm thực thi AI."""

    def setUp(self):
        """Tạo hai tài khoản và API chạy trên SQLite tạm trong RAM."""
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        )
        self.sessions = sessionmaker(bind=self.engine)
        with self.engine.begin() as conn, patch.dict("os.environ", {"SPRITE_ENABLE_DEMO_ACCOUNTS": "false"}):
            bootstrap_schema(conn)
            conn.execute(text("INSERT INTO users (id, username, password) VALUES (101, 'first@gmail.com', 'x'), (102, 'second@gmail.com', 'x')"))
        app = FastAPI()
        app.include_router(api_router)
        self.client = TestClient(app)
        self.session_patch = patch("backend.db.SessionLocal", self.sessions)
        self.session_patch.start()
        self.rag_session_patch = patch("backend.api.v1.offline_chat._get_db_factory", return_value=self.sessions)
        self.rag_session_patch.start()
        self.headers = {"Authorization": f"Bearer {create_access_token({'sub': '101'})}"}

    def tearDown(self):
        """Đóng tài nguyên kiểm thử, không tác động dữ liệu ứng dụng."""
        self.session_patch.stop()
        self.rag_session_patch.stop()
        self.client.close()
        self.engine.dispose()

    def test_existing_accounts_keep_local_and_choice_is_persistent(self):
        """Tài khoản cũ giữ Local; lựa chọn đã lưu được đọc lại ở request khác."""
        self.assertEqual(self.client.get('/api/ai-settings/mode', headers=self.headers).json()['ai_mode'], 'local')
        response = self.client.put('/api/ai-settings/mode', headers=self.headers, json={'ai_mode': 'online'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get('/api/ai-settings/mode', headers=self.headers).json()['ai_mode'], 'online')
        other = {"Authorization": f"Bearer {create_access_token({'sub': '102'})}"}
        self.assertEqual(self.client.get('/api/ai-settings/mode', headers=other).json()['ai_mode'], 'local')

    def test_invalid_mode_and_missing_jwt_are_rejected(self):
        """Không nhận mode tùy ý, query giả danh hay cấu hình không có JWT."""
        self.assertEqual(self.client.put('/api/ai-settings/mode', headers=self.headers, json={'ai_mode': 'custom'}).status_code, 422)
        self.assertEqual(self.client.get('/api/ai-settings/mode?user_id=101').status_code, 401)
        self.assertEqual(self.client.put('/api/ai-settings/mode', json={'ai_mode': 'online'}).status_code, 401)

    def test_online_is_blocked_before_local_inference_or_chat_persistence(self):
        """Online không khởi động GGUF, dịch Argos, reindex hay tạo tin nhắn dở dang."""
        self.client.put('/api/ai-settings/mode', headers=self.headers, json={'ai_mode': 'online'})
        cases = [
            ('/api/translate', {'text': 'hello'}),
            ('/api/translate/batch', {'texts': ['hello']}),
            ('/api/image-gen/enhance-prompt/stream', {'prompt': 'a knight'}),
            ('/api/image-gen/local-enhancer/start', None),
            ('/api/offline-chat/model/start', None),
            ('/api/offline-chat/knowledge/reindex', {'force_rebuild': False}),
            ('/api/offline-chat/stream', {'message': 'hello', 'request_id': 'test-001'}),
            ('/api/image-gen/generate', {'prompt': 'một hiệp sĩ'}),
            ('/api/image-gen/generate', {'prompt': 'a knight', 'style_preset': 'áo giáp bạc'}),
        ]
        with patch('backend.services.ai_runtime_manager.AiRuntimeManager.use_slot', side_effect=AssertionError('Không được nạp Local')), patch('backend.services.ai_runtime_manager.AiRuntimeManager.ensure_started', side_effect=AssertionError('Không được bật model')), patch('backend.services.translation_service.TranslationService.translate', side_effect=AssertionError('Không được dịch Local')), patch('backend.services.image_gen_service.ImageGenService.generate_images', side_effect=AssertionError('Chưa được chạy pipeline cần dịch')):
            for path, payload in cases:
                with self.subTest(path=path):
                    response = self.client.post(path, headers=self.headers, json=payload)
                    self.assertEqual(response.status_code, 501)
                    self.assertEqual(response.headers.get('X-AI-Error-Code'), 'AI_ONLINE_NOT_CONFIGURED')
        with self.sessions() as db:
            count = db.execute(text('SELECT COUNT(*) FROM offline_chat_messages')).scalar()
            self.assertEqual(count, 0)

    def test_switching_back_to_local_uses_existing_translation_pipeline(self):
        """Chuyển lại Local gọi service dịch sẵn có và giữ cấu trúc phản hồi."""
        self.client.put('/api/ai-settings/mode', headers=self.headers, json={'ai_mode': 'online'})
        self.client.put('/api/ai-settings/mode', headers=self.headers, json={'ai_mode': 'local'})
        with patch('backend.services.translation_service.TranslationService.translate', return_value='xin chào'):
            response = self.client.post('/api/translate', headers=self.headers, json={'text': 'hello'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['translated_text'], 'xin chào')

    def test_online_does_not_block_image_generation_without_translation(self):
        """Online vẫn dùng tạo ảnh hiện tại nếu đầu vào không cần bước dịch Local."""
        self.client.put('/api/ai-settings/mode', headers=self.headers, json={'ai_mode': 'online'})
        result = {'status': 'success', 'provider_used': 'openai', 'model_used': 'test-image', 'images': []}
        with patch('backend.services.image_gen_service.ImageGenService.generate_images', return_value=result):
            response = self.client.post('/api/image-gen/generate', headers=self.headers, json={'prompt': 'a knight'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['model_used'], 'test-image')

    def test_new_accounts_start_online(self):
        """Tài khoản mới dùng chế độ mặc định Online, không thay mặc định migration."""
        with self.sessions() as db:
            user = UserRepository().create(db, 'new@gmail.com', 'hashed')
            mode = db.execute(text('SELECT ai_mode FROM users WHERE id=:id'), {'id': user['id']}).scalar()
        self.assertEqual(mode, 'online')

    def test_existing_public_translation_stays_local_without_authentication(self):
        """Giữ tương thích endpoint Local công khai; cấu hình tài khoản vẫn bắt buộc JWT."""
        with patch('backend.services.translation_service.TranslationService.translate', return_value='xin chào'):
            response = self.client.post('/api/translate', json={'text': 'hello'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['translated_text'], 'xin chào')

    def test_legacy_schema_migration_is_repeatable(self):
        """Migration cột mới giữ Local cho tài khoản có sẵn và không ghi đè lựa chọn."""
        legacy = create_engine('sqlite://')
        try:
            with legacy.begin() as conn:
                conn.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY)'))
                conn.execute(text('INSERT INTO users (id) VALUES (1)'))
                ensure_user_columns(conn)
                self.assertEqual(conn.execute(text('SELECT ai_mode FROM users')).scalar(), 'local')
                conn.execute(text("UPDATE users SET ai_mode='online'"))
                ensure_user_columns(conn)
                self.assertEqual(conn.execute(text('SELECT ai_mode FROM users')).scalar(), 'online')
        finally:
            legacy.dispose()
