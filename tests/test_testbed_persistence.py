# 1. THƯ VIỆN NỀN TẢNG PYTHON
# Tạo dữ liệu ảnh và kiểm tra giao dịch trong bộ nhớ.
import base64
import io
import unittest

# 2. THƯ VIỆN BÊN NGOÀI
# SQLite cô lập hoàn toàn; Pillow tạo ảnh PNG hợp lệ.
from PIL import Image
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
# Chạy dịch vụ và repository thật, không kết nối CSDL dự án.
from backend.services.testbed.testbed_service import TestbedService
from backend.schemas.testbed import TestbedCharacterSaveRequest

# 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
# Không dùng cấu hình môi trường hay dịch vụ bên ngoài.


class TestTestbedPersistence(unittest.TestCase):
    """Bảo toàn ảnh cũ khi thay toàn bộ sheet gặp lỗi."""

    def setUp(self):
        """Tạo schema tối thiểu và một nhân vật có hai ô ảnh."""
        self.engine = create_engine('sqlite:///:memory:')
        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)
        self.db.execute(text('''CREATE TABLE testbed_characters (
            id INTEGER PRIMARY KEY, project_id INTEGER, name TEXT,
            cell_width INTEGER, cell_height INTEGER, fps INTEGER, scale_ratio REAL,
            pos_x INTEGER, order_index INTEGER, created_at TEXT)'''))
        self.db.execute(text('''CREATE TABLE testbed_character_frames (
            id INTEGER PRIMARY KEY, character_id INTEGER, project_id INTEGER,
            slot_key TEXT, frame_image_data BLOB, direction TEXT, frame_index INTEGER,
            duration_ms INTEGER, updated_at TEXT, UNIQUE(character_id, slot_key))'''))
        self.db.commit()
        self.service = TestbedService()
        output = io.BytesIO()
        Image.new('RGBA', (4, 6), (255, 0, 0, 255)).save(output, format='PNG')
        self.png = 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()
        self.char_id = self.service.save_character(self.db, TestbedCharacterSaveRequest(
            project_id=3, name='Original', slots_data={'down_0': self.png, 'up_0': self.png}
        ))['id']

    def request(self, **kwargs):
        """Dựng yêu cầu cập nhật nhân vật đã tạo, giữ tách biệt trường bị bỏ qua."""
        return TestbedCharacterSaveRequest(id=self.char_id, project_id=3, name='Changed', **kwargs)

    def slots(self):
        """Đọc ảnh lưu thật để xác nhận dữ liệu còn lại sau thao tác."""
        return {row['slot_key']: row['frame_image_data'] for row in self.service.repo.get_character_slots(self.db, self.char_id)}

    def test_full_save_removes_absent_slots_and_metadata_only_preserves(self):
        """Thay bộ ô bỏ ảnh cũ; cập nhật metadata không làm mất ảnh."""
        self.service.save_character(self.db, self.request(slots_data={'down_0': self.png}))
        self.assertEqual(set(self.slots()), {'down_0'})
        self.service.save_character(self.db, self.request())
        self.assertEqual(set(self.slots()), {'down_0'})
        self.service.save_character(self.db, self.request(slots_data={}))
        self.assertEqual(self.slots(), {})

    def test_invalid_image_is_rejected_before_metadata_or_frames_change(self):
        """Ảnh sai hoặc URL tạm không được xóa dữ liệu đã lưu."""
        original = self.slots()
        for invalid in ['blob:temporary', 'data:image/png;base64,%%%invalid', 'data:image/png;base64,bm90LWltYWdl']:
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.service.save_character(self.db, self.request(slots_data={'down_0': self.png, 'side_0': invalid}))
                self.assertEqual(self.slots(), original)
                self.assertEqual(self.service.repo.get_by_id(self.db, self.char_id)['name'], 'Original')

    def test_failed_insert_rolls_back_metadata_deletion_and_earlier_insert(self):
        """Lỗi ghi ô thứ hai phải khôi phục cả tên và các ảnh gốc."""
        original = self.slots()

        # SQLite từ chối ô thứ hai sau khi ô đầu đã được ghi trong cùng đợt.
        self.db.execute(text("""CREATE TRIGGER fail_second_slot
            BEFORE INSERT ON testbed_character_frames WHEN NEW.slot_key = 'side_0'
            BEGIN SELECT RAISE(ABORT, 'Lỗi ghi ảnh thử nghiệm'); END"""))
        self.db.commit()
        with self.assertRaises(IntegrityError):
            self.service.save_character(self.db, self.request(slots_data={'down_0': self.png, 'side_0': self.png}))
        self.assertEqual(self.slots(), original)
        self.assertEqual(self.service.repo.get_by_id(self.db, self.char_id)['name'], 'Original')
