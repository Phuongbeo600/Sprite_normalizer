"""Kiểm tra dịch Groq dùng cấu hình chung, không cần nhập hoặc lưu khóa theo dự án."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử và thay thế mạng)
import json
import unittest
from unittest.mock import patch
# 2. THƯ VIỆN BÊN NGOÀI (API và SQLite trong RAM)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Hợp đồng thật và phản hồi Groq giả)
from backend.api.router import api_router
from backend.core.security import create_access_token
from backend.db_schema import bootstrap_schema
from backend.services.translation_service import TranslationService
from backend.services.image_gen_prompts import build_prompt_from_request
from test_groq_translation import groq_response, CONFIG
# 4. CẤU HÌNH KIỂM THỬ (Không in hoặc gọi mạng bằng khóa thật)


class TestGroqTranslationApi(unittest.TestCase):
    """Xác minh API dịch đơn, batch, Local và tạo ảnh bằng cấu hình chung."""

    def setUp(self):
        """Tạo DB độc lập và thay khóa cấu hình bằng khóa giả cho unit test."""
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        self.sessions = sessionmaker(bind=self.engine)
        with self.engine.begin() as conn, patch.dict('os.environ', {'SPRITE_ENABLE_DEMO_ACCOUNTS': 'false'}):
            bootstrap_schema(conn)
            conn.execute(text("INSERT INTO users (id,username,password,ai_mode) VALUES (101,'alice','x','online'),(102,'bob','x','online')"))
            conn.execute(text("INSERT INTO projects (id,name,user_id,api_provider) VALUES (1,'A',101,'openai'),(2,'B',102,'gemini')"))
        app = FastAPI()
        app.include_router(api_router)
        self.client = TestClient(app)
        self.db_patch = patch('backend.db.SessionLocal', self.sessions)
        self.db_patch.start()
        self.key_patch = patch.dict('os.environ', {'GROQ_API_KEY': CONFIG['api_key']})
        self.key_patch.start()
        self.headers = {'Authorization': 'Bearer ' + create_access_token({'sub': '101'})}

    def tearDown(self):
        """Đóng DB tạm và trả lại cấu hình gốc."""
        self.key_patch.stop()
        self.db_patch.stop()
        self.client.close()
        self.engine.dispose()

    def test_single_works_without_project_or_key_setup(self):
        """Online dùng ngay khóa backend, không nạp Argos hoặc đọc khóa dự án."""
        with patch('requests.post', return_value=groq_response(json.dumps({'translation': 'pixel knight'}))) as post, patch.object(TranslationService, '_ensure_initialized', side_effect=AssertionError('Argos bị gọi')):
            response = self.client.post('/api/translate', headers=self.headers, json={'text': 'hiệp sĩ pixel', 'source_lang': 'vi', 'target_lang': 'en'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['translated_text'], 'pixel knight')
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer ' + CONFIG['api_key'])
        self.assertNotIn(CONFIG['api_key'], response.text)

    def test_key_management_endpoints_have_been_removed(self):
        """Không còn API xem, nhập, xóa hoặc thử khóa theo dự án."""
        self.assertEqual(self.client.get('/api/translate/config?project_id=1', headers=self.headers).status_code, 404)
        self.assertEqual(self.client.put('/api/translate/config', headers=self.headers, json={'project_id': 1, 'api_key': 'ignored'}).status_code, 404)
        self.assertEqual(self.client.post('/api/translate/test', headers=self.headers, json={'project_id': 1}).status_code, 404)

    def test_batch_works_without_setup_and_preserves_order(self):
        """Batch dùng chung khóa, giữ đủ mục trùng và rỗng."""
        with patch('requests.post', return_value=groq_response(json.dumps({'translation': 'xin chào'}))) as post:
            response = self.client.post('/api/translate/batch', headers=self.headers, json={'texts': ['hello', '', 'hello']})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['translated_texts'], ['xin chào', '', 'xin chào'])
        self.assertEqual(post.call_count, 1)

    def test_local_remains_public_and_does_not_call_groq(self):
        """Giữ nguyên hành vi Local của API cũ."""
        with patch.object(TranslationService, 'translate', return_value='xin chào') as translate:
            response = self.client.post('/api/translate', json={'text': 'hello'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('configuration', translate.call_args.kwargs)

    def test_image_access_is_still_checked_before_translation(self):
        """Cấu hình chung không bỏ kiểm tra quyền dự án khi tạo ảnh."""
        with patch('requests.post', side_effect=AssertionError('Không được gọi Groq')):
            response = self.client.post('/api/image-gen/generate', headers=self.headers, json={'project_id': 2, 'prompt': 'hiệp sĩ'})
        self.assertEqual(response.status_code, 403)

    def test_image_pipeline_translates_only_dynamic_text(self):
        """Tạo ảnh truyền cấu hình chung tới prompt builder, không gửi template hoặc ảnh tới Groq."""
        rendered = []
        def generate(request, *, translation_configuration):
            rendered.append(build_prompt_from_request(request, translation_configuration=translation_configuration))
            return {'status': 'success', 'provider_used': 'openai', 'model_used': 'image-test', 'images': []}
        with patch('requests.post', return_value=groq_response(json.dumps({'translation': 'a pixel knight'}))) as post, patch('backend.services.image_gen_service.ImageGenService.generate_images', side_effect=generate), patch('backend.services.image_gen_service.ImageGenService.save_generated_images'), patch.object(TranslationService, '_ensure_initialized', side_effect=AssertionError('Argos bị gọi')):
            response = self.client.post('/api/image-gen/generate', headers=self.headers, json={'project_id': 1, 'prompt': 'một hiệp sĩ pixel'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('a pixel knight', rendered[0])
        self.assertEqual(json.loads(post.call_args.kwargs['json']['messages'][1]['content']), {'source_text': 'một hiệp sĩ pixel'})
