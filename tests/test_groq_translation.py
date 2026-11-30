"""Kiểm tra dịch Groq mà không gọi mạng hoặc khởi tạo Argos."""

# 1. THƯ VIỆN NỀN TẢNG PYTHON (Kiểm thử và phản hồi JSON)
import json
import unittest
from unittest.mock import patch

# 2. THƯ VIỆN BÊN NGOÀI (Mô phỏng HTTP)
import requests

# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Service dịch hiện tại)
from backend.services.translation_service import TranslationService

# 4. CẤU HÌNH KIỂM THỬ (Khóa giả, không dùng bí mật thật)
CONFIG = {'mode': 'online', 'api_key': 'gsk_test_only_not_a_real_key'}


def groq_response(content, status=200, finish='stop'):
    """Tạo phản hồi HTTP mô phỏng theo hợp đồng Groq."""
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps({'choices': [{'finish_reason': finish, 'message': {'content': content}}]}).encode()
    response._content_consumed = True
    return response


class TestGroqSingleTranslation(unittest.TestCase):
    """Xác minh dịch đơn trước khi mở rộng batch và tạo ảnh."""

    def test_single_sends_only_short_prompt_and_text_without_argos(self):
        """Online bọc JSON chặt, giữ xuống dòng, giới hạn token và không nạp Argos."""
        single_json = json.dumps({'translation': 'Nhân vật pixel\nMắt xanh'})
        with patch('requests.post', return_value=groq_response(single_json)) as post, patch.object(TranslationService, '_ensure_initialized', side_effect=AssertionError('Không được nạp Argos')):
            result = TranslationService.translate('Pixel character\nBlue eyes', 'en', 'vi', configuration=CONFIG)
        self.assertEqual(result, 'Nhân vật pixel\nMắt xanh')
        self.assertEqual(post.call_args.args[0], 'https://api.groq.com/openai/v1/chat/completions')
        payload = post.call_args.kwargs['json']
        self.assertEqual(payload['model'], 'openai/gpt-oss-20b')
        self.assertEqual(len(payload['messages']), 2)
        self.assertEqual(json.loads(payload['messages'][1]['content']), {'source_text': 'Pixel character\nBlue eyes'})
        self.assertEqual(payload['response_format']['json_schema']['strict'], True)
        self.assertLess(payload['max_completion_tokens'], 400)
        self.assertLess(len(payload['messages'][0]['content']), 600)
        self.assertEqual(payload['reasoning_effort'], 'low')

    def test_online_errors_do_not_return_original_or_leak_key(self):
        """Khóa lỗi, quota, timeout hoặc đầu ra cụt đều báo lỗi thay vì giả thành công."""
        from backend.providers.base import AiProviderError
        for status in (401, 403, 429, 500):
            with self.subTest(status=status), patch('requests.post', return_value=groq_response(CONFIG['api_key'], status)):
                with self.assertRaises(AiProviderError) as caught:
                    TranslationService.translate('pixel art', configuration=CONFIG)
                self.assertNotIn(CONFIG['api_key'], str(caught.exception))
        with patch('requests.post', side_effect=requests.Timeout('secret ' + CONFIG['api_key'])):
            with self.assertRaises(AiProviderError) as caught:
                TranslationService.translate('pixel art', configuration=CONFIG)
            self.assertEqual(caught.exception.status_code, 504)
        with patch('requests.post', return_value=groq_response('partial', finish='length')):
            with self.assertRaises(AiProviderError):
                TranslationService.translate('pixel art', configuration=CONFIG)


class TestGroqBatchTranslation(unittest.TestCase):
    """Kiểm tra batch độc lập sau khi dịch đơn đã qua."""

    def test_batch_deduplicates_and_restores_order_with_empty_items(self):
        """Chỉ gửi hai nội dung khác nhau; phục hồi đủ mục kể cả phản hồi bị đảo thứ tự."""
        content = json.dumps({'translations': [{'id': 1, 'text': 'Mắt xanh'}, {'id': 0, 'text': 'Nhân vật pixel'}]})
        with patch('requests.post', return_value=groq_response(content)) as post, patch.object(TranslationService, '_ensure_initialized', side_effect=AssertionError('Không được nạp Argos')):
            result = TranslationService.translate_batch(['Pixel character', '', 'Blue eyes', 'Pixel character', '  '], configuration=CONFIG)
        self.assertEqual(result, ['Nhân vật pixel', '', 'Mắt xanh', 'Nhân vật pixel', ''])
        sent = json.loads(post.call_args.kwargs['json']['messages'][1]['content'])
        self.assertEqual(len(sent), 2)
        self.assertEqual(post.call_args.kwargs['json']['response_format']['json_schema']['strict'], True)

    def test_batch_rejects_missing_duplicate_or_invalid_results(self):
        """Không trả mảng lệch hoặc trả thành công khi bản dịch không đầy đủ."""
        from backend.providers.base import AiProviderError
        invalid = [
            {'translations': [{'id': 0, 'text': 'A'}]},
            {'translations': [{'id': 0, 'text': 'A'}, {'id': 0, 'text': 'B'}]},
            {'translations': [{'id': 0, 'text': ''}, {'id': 1, 'text': 'B'}]},
            {'translations': [{'id': 0, 'text': 'A'}, {'id': 9, 'text': 'B'}]},
        ]
        for value in invalid:
            with self.subTest(value=value), patch('requests.post', return_value=groq_response(json.dumps(value))):
                with self.assertRaises(AiProviderError):
                    TranslationService.translate_batch(['one', 'two'], configuration=CONFIG)

    def test_empty_same_language_and_bounds_do_not_call_groq(self):
        """Đầu vào rỗng/cùng ngôn ngữ không tốn token; từ chối batch vượt giới hạn."""
        with patch('requests.post', side_effect=AssertionError('Không được gọi mạng')):
            self.assertEqual(TranslationService.translate_batch(['', '  '], configuration=CONFIG), ['', ''])
            self.assertEqual(TranslationService.translate_batch(['sprite'], 'en', 'en', configuration=CONFIG), ['sprite'])
            with self.assertRaises(ValueError):
                TranslationService.translate_batch(['x'] * 65, configuration=CONFIG)

    def test_large_batch_is_split_and_keeps_global_order(self):
        """17 mục được gửi thành hai request, mục cuối dùng luồng dịch đơn để tiết kiệm token."""
        content = json.dumps({'translations': [{'id': index, 'text': f'VI {index}'} for index in reversed(range(16))]})
        last_single = json.dumps({'translation': 'VI 16'})
        with patch('requests.post', side_effect=[groq_response(content), groq_response(last_single)]) as post:
            result = TranslationService.translate_batch([f'Text {index}' for index in range(17)], configuration=CONFIG)
        self.assertEqual(result, [f'VI {index}' for index in range(17)])
        self.assertEqual(post.call_count, 2)
