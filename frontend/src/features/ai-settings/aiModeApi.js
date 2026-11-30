// 1. THƯ VIỆN NỀN TẢNG (Fetch API của trình duyệt)
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (JWT của tài khoản hiện tại)
import { getAuthHeaders } from '../../shared/api/authHeaders';
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Đường dẫn cấu hình)
const MODE_URL = '/api/ai-settings/mode';

/**
 * Đọc hoặc lưu cấu hình, có thời hạn chờ và hỗ trợ hủy khi đổi tài khoản.
 * @param {Object} options Phương thức, dữ liệu và tín hiệu hủy.
 * @returns {Promise<Object>} Cấu hình đã được backend xác nhận.
 */
async function requestMode({ method = 'GET', mode, signal } = {}) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal?.aborted) abort();
  else signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, 12000);
  try {
    const response = await fetch(MODE_URL, {
      method,
      headers: { ...getAuthHeaders(), 'Content-Type': 'application/json' },
      body: method === 'PUT' ? JSON.stringify({ ai_mode: mode }) : undefined,
      signal: controller.signal,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Không thể lưu hoặc đọc chế độ AI.');
    if (!['online', 'local'].includes(data.ai_mode)) throw new Error('Máy chủ trả chế độ AI không hợp lệ.');
    return data;
  } catch (error) {
    if (error.name === 'AbortError' && !signal?.aborted) throw new Error('Đọc hoặc lưu chế độ AI quá thời gian chờ. Vui lòng tải lại cấu hình.');
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}

/** @returns {Promise<Object>} Chế độ AI của tài khoản đang đăng nhập. */
export function fetchAiMode(signal) {
  return requestMode({ signal });
}

/** @param {string} mode Chế độ muốn lưu. @returns {Promise<Object>} Cấu hình đã lưu. */
export function saveAiMode(mode, signal) {
  return requestMode({ method: 'PUT', mode, signal });
}
