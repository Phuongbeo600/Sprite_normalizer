// ========================================================
// 1. THƯ VIỆN NỀN TẢNG (Fetch API trình duyệt)
// ========================================================
// (Sử dụng fetch gốc của trình duyệt, không cần import)

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// (Không sử dụng thư viện ngoài)

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Xác thực & Đường dẫn API)
// ========================================================
// getAuthHeaders: Đính kèm JWT Bearer token khi gọi API trên môi trường Web/Server
import { getAuthHeaders } from '../../shared/api/authHeaders';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Constants)
// ========================================================
const MODELS_API_BASE = '/api/models';

/**
 * Xử lý phản hồi JSON chuẩn hóa và ném lỗi tiếng Việt rõ ràng nếu HTTP không thành công.
 *
 * @param {Response} response Đối tượng phản hồi từ fetch.
 * @returns {Promise<any>} Dữ liệu JSON đã giải mã.
 */
async function parseApiResponse(response) {
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const detail = payload?.detail || payload?.message || `Lỗi máy chủ (${response.status})`;
    throw new Error(detail);
  }
  return payload;
}

/** Lấy danh sách model AI Local, tài nguyên hệ thống và trạng thái sẵn sàng từng tính năng. */
export async function fetchLocalModels() {
  const res = await fetch(MODELS_API_BASE, { headers: getAuthHeaders() });
  return parseApiResponse(res);
}

/** Bắt đầu tải mới hoặc tiếp tục tải gián đoạn một model AI Local. */
export async function startModelDownload(modelId) {
  const res = await fetch(`${MODELS_API_BASE}/${encodeURIComponent(modelId)}/download`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}

/** Hủy tiến trình đang tải xuống (giữ lại tệp tạm `.part` để tiếp tục sau). */
export async function cancelModelDownload(modelId) {
  const res = await fetch(`${MODELS_API_BASE}/${encodeURIComponent(modelId)}/cancel`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}

/** Kiểm tra tính toàn vẹn định dạng và mã băm SHA-256 của model đã cài. */
export async function verifyLocalModel(modelId) {
  const res = await fetch(`${MODELS_API_BASE}/${encodeURIComponent(modelId)}/verify`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}

/** Xóa tệp model khỏi ổ đĩa (bị chặn nếu model đang chạy hoặc đang tải). */
export async function deleteLocalModel(modelId) {
  const res = await fetch(`${MODELS_API_BASE}/${encodeURIComponent(modelId)}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}

/** Cập nhật thư mục lưu trữ các tệp model AI Local vào `config.json`. */
export async function updateModelsStorageDir(modelsDir) {
  const res = await fetch(`${MODELS_API_BASE}/storage`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ models_dir: modelsDir }),
  });
  return parseApiResponse(res);
}

/** Tải trọn gói một chức năng AI (tự động cài runtime nếu thiếu và tải các model thành phần). */
export async function startPackDownload(packId) {
  const res = await fetch(`${MODELS_API_BASE}/packs/${encodeURIComponent(packId)}/download`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}

/** Tạm dừng / hủy tiến trình tải của một gói AI (giữ lại phần đã tải để tiếp tục sau). */
export async function cancelPackDownload(packId) {
  const res = await fetch(`${MODELS_API_BASE}/packs/${encodeURIComponent(packId)}/cancel`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}

/** Xóa toàn bộ tệp model thuộc một gói AI khỏi ổ đĩa. */
export async function deleteAiPack(packId) {
  const res = await fetch(`${MODELS_API_BASE}/packs/${encodeURIComponent(packId)}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });
  return parseApiResponse(res);
}
