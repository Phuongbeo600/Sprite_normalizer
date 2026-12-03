// 1. THƯ VIỆN NỀN TẢNG (Fetch có huỷ và giới hạn thời gian)
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Xác thực API hiện có)
import { getAuthHeaders } from '../../shared/api/authHeaders.js';
// 4. CẤU HÌNH (Hợp đồng backend: docs/knowledge/07_ai_sessions_backend_contract.md)

/** TODO(BE): Các endpoint ai-sessions chưa được triển khai; không giả lập lưu thành công. */
async function request(projectId, suffix = '', { method = 'GET', body, signal } = {}) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, 15000);
  try {
    const response = await fetch(`/api/projects/${projectId}/ai-sessions${suffix}`, {
      method, signal: controller.signal,
      headers: { ...getAuthHeaders(), ...(body ? { 'Content-Type': 'application/json' } : {}) },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
    if ([404, 405, 501].includes(response.status)) {
      throw new Error('Chưa thể lưu hoặc tải phiên: backend chưa hỗ trợ API phiên AI, hoặc bản lưu không còn tồn tại.');
    }
    const data = await response.json().catch(() => null);
    if (!response.ok || data?.status !== 'success' || data.data == null) {
      throw new Error(typeof data?.detail === 'string' ? data.detail : 'Không thể xử lý bản lưu. Vui lòng thử lại.');
    }
    return data.data;
  } catch (error) {
    if (error.name === 'AbortError' && !signal?.aborted) throw new Error('Yêu cầu bản lưu quá thời gian chờ. Vui lòng thử lại.');
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}

export const listAiSessions = (projectId, signal) => request(projectId, '', { signal });
export const readAiSession = (projectId, id, signal) => request(projectId, `/${id}`, { signal });
export const deleteAiSession = (projectId, id, signal) => request(projectId, `/${id}`, { method: 'DELETE', signal });
export const saveAiSession = (projectId, body, id, signal) =>
  request(projectId, id ? `/${id}` : '', { method: id ? 'PUT' : 'POST', body, signal });

/** Đọc ảnh qua API đã có, giữ header xác thực; không lưu URL blob vào database. */
export async function readImageDataUrl(url, signal) {
  const response = await fetch(url, { headers: getAuthHeaders(), signal });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('Không thể tải ảnh đã lưu.');
  const blob = await response.blob();
  if (!blob.type.startsWith('image/')) throw new Error('Máy chủ không trả về dữ liệu ảnh hợp lệ.');
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error('Không thể đọc ảnh đã lưu.'));
    reader.readAsDataURL(blob);
  });
}
