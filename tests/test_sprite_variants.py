# 1. THƯ VIỆN NỀN TẢNG (Kiểm thử giao dịch xoá phiên bản)
import json
import unittest
from unittest.mock import patch

# 2. THƯ VIỆN BÊN NGOÀI (CSDL tạm, không dùng dữ liệu thật)
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI
from fastapi.testclient import TestClient

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Kho sprite)
from backend.repositories.sprite_repository import SpriteRepository
from backend.api.v1 import sprites_assets
from backend.api.dependencies import get_current_user_optional
from backend.db import get_db

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)


class TestSpriteVariants(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite:///:memory:', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)
        self.db.execute(text('''CREATE TABLE project_sprites (
            id INTEGER PRIMARY KEY, project_id INTEGER, name TEXT, file_hash TEXT,
            folder_name TEXT, is_sheet INTEGER, status TEXT, processing_metadata TEXT,
            created_at TEXT, updated_at TEXT, raw_image_data BLOB, processed_image_data BLOB)'''))
        self.db.execute(text('''CREATE TABLE sprite_frames (
            id INTEGER PRIMARY KEY, sprite_id INTEGER, project_id INTEGER, frame_image_data BLOB)'''))
        self.db.execute(text('''INSERT INTO project_sprites VALUES
            (1, 7, 'Knight', 'raw-hash', 'AI', 1, 'processed', :meta,
            '2026-12-01', '2026-12-01', :raw, :processed)'''), {
                'meta': json.dumps({'file_hash': 'raw-hash', 'frame_count': 1, 'rows': 3, 'prompt': 'knight'}),
                'raw': b'raw', 'processed': b'processed'})
        self.db.execute(text("INSERT INTO sprite_frames VALUES (1, 1, 7, X'01')"))
        self.db.commit()
        self.repo = SpriteRepository()

    def test_delete_raw_keeps_processed_frames_and_clears_dedup_hash(self):
        result = self.repo.delete_sprite_variant(self.db, 1, 7, 'raw')
        self.assertFalse(result['deleted'])
        self.assertFalse(result['sprite']['has_raw'])
        self.assertTrue(result['sprite']['has_processed'])
        self.assertEqual(result['sprite']['frame_count'], 1)
        row = self.repo.get_sprite_by_id(self.db, 1, 7)
        self.assertIsNone(row['raw_image_data'])
        self.assertEqual(row['processed_image_data'], b'processed')
        self.assertIsNone(row['file_hash'])
        self.assertNotIn('file_hash', json.loads(row['processing_metadata']))

    def test_delete_processed_keeps_raw_and_removes_frames(self):
        result = self.repo.delete_sprite_variant(self.db, 1, 7, 'processed')
        self.assertFalse(result['deleted'])
        self.assertTrue(result['sprite']['has_raw'])
        self.assertFalse(result['sprite']['has_processed'])
        self.assertEqual(result['sprite']['frame_count'], 0)
        row = self.repo.get_sprite_by_id(self.db, 1, 7)
        self.assertEqual(row['raw_image_data'], b'raw')
        self.assertEqual(row['file_hash'], 'raw-hash')
        self.assertEqual(row['status'], 'raw')
        self.assertEqual(json.loads(row['processing_metadata'])['prompt'], 'knight')

    def test_delete_last_variant_removes_record_and_frames(self):
        self.repo.delete_sprite_variant(self.db, 1, 7, 'raw')
        result = self.repo.delete_sprite_variant(self.db, 1, 7, 'processed')
        self.assertTrue(result['deleted'])
        self.assertIsNone(result['sprite'])
        self.assertIsNone(self.repo.get_sprite_by_id(self.db, 1, 7))
        self.assertEqual(self.db.execute(text('SELECT COUNT(*) FROM sprite_frames')).scalar(), 0)

    def test_invalid_project_or_missing_variant_does_not_remove_other_data(self):
        with self.assertRaises(LookupError):
            self.repo.delete_sprite_variant(self.db, 1, 99, 'raw')
        self.assertIsNotNone(self.repo.get_sprite_by_id(self.db, 1, 7))
        with self.assertRaises(ValueError):
            self.repo.delete_sprite_variant(self.db, 1, 7, 'other')
        self.repo.delete_sprite_variant(self.db, 1, 7, 'raw')
        with self.assertRaises(LookupError):
            self.repo.delete_sprite_variant(self.db, 1, 7, 'raw')
        self.assertEqual(self.repo.get_sprite_by_id(self.db, 1, 7)['processed_image_data'], b'processed')

    def test_error_after_frame_delete_rolls_back_everything(self):
        with patch.object(self.repo, 'get_sprites_by_project', side_effect=RuntimeError('test rollback')):
            with self.assertRaises(RuntimeError):
                self.repo.delete_sprite_variant(self.db, 1, 7, 'processed')
        self.assertEqual(self.repo.get_sprite_by_id(self.db, 1, 7)['processed_image_data'], b'processed')
        self.assertEqual(self.db.execute(text('SELECT COUNT(*) FROM sprite_frames')).scalar(), 1)

    def test_api_enforces_project_access_and_valid_variant(self):
        self.db.execute(text('CREATE TABLE projects (id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, created_at TEXT)'))
        self.db.execute(text('INSERT INTO projects (id, user_id) VALUES (7, 11), (8, 11), (9, 22)'))
        self.db.commit()
        app = FastAPI()
        app.include_router(sprites_assets.sprites_assets_router, prefix='/api')
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user_optional] = lambda: {'id': 11, 'role': 'user'}
        with patch.object(sprites_assets, 'sprite_repo', self.repo), TestClient(app) as client:
            self.assertEqual(client.delete('/api/sprites/1/raw?project_id=9').status_code, 403)
            self.assertEqual(client.delete('/api/sprites/1/raw?project_id=8').status_code, 404)
            self.assertEqual(client.delete('/api/sprites/1/other?project_id=7').status_code, 422)
            response = client.delete('/api/sprites/1/raw?project_id=7')
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json()['sprite']['has_raw'])
            self.assertTrue(response.json()['sprite']['has_processed'])
