// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý component & trạng thái)
// ========================================================
// Không có phụ thuộc React.

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Các gói cài đặt thêm)
// ========================================================
// Dùng các API có sẵn của trình duyệt.

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Component và dữ liệu)
// ========================================================
// getAuthHeaders: Đính kèm JWT Bearer Token khi lưu tài nguyên vào dự án có chủ sở hữu.
import { getAuthHeaders } from '../../shared/api/authHeaders.js';
// gridRequestFields: Đồng bộ đường cắt giữa xem trước, ép kích thước và lưu kho.
import { gridRequestFields } from './sheetGrid';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Tệp kiểu giao diện)
// ========================================================
// Không dùng tệp kiểu giao diện.

/**
 * Gửi ảnh và thông số xử lý đến backend FastAPI.
 *
 * @param {File} file Ảnh nguồn cần xử lý.
 * @param {string} route Tuyến API backend xử lý ảnh.
 * @param {Object} fields Thông số cấu hình của thao tác.
 * @param {AbortSignal} [signal] Tín hiệu hủy yêu cầu khi ảnh nguồn thay đổi.
 * @returns {Promise<Response>} Phản hồi từ máy chủ chứa ảnh hoặc kết quả phân tách frame.
 */
export async function processImage(file, route, fields, signal) {
  const body = new FormData();
  body.append('file', file);
  Object.entries(fields).forEach(([name, value]) => body.append(name, String(value)));
  const response = await fetch(`/api/${route}`, { method: 'POST', body, signal });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(
      typeof payload?.detail === 'string'
        ? payload.detail
        : 'Không xử lý được ảnh. Kiểm tra thông số và kết nối backend.'
    );
  }
  return response;
}

/**
 * Phân tích và lấy toàn bộ bảng màu gốc của ảnh sprite qua backend.
 *
 * @param {File|Blob} file Tệp ảnh sprite cần phân tích màu.
 * @param {AbortSignal} [signal] Tín hiệu hủy yêu cầu mạng.
 * @returns {Promise<Object>} Báo cáo trắc lượng màu sắc gồm danh sách bảng màu chi tiết.
 */
export async function analyzeSpriteColors(file, signal) {
  const body = new FormData();
  body.append('file', file);

  const response = await fetch('/api/sprites/analyze-colors', { method: 'POST', body, signal });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(
      typeof payload?.detail === 'string'
        ? payload.detail
        : 'Không thể phân tích bảng màu của ảnh sprite.'
    );
  }
  return response.json();
}

/**
 * Lấy danh sách các bộ frame Sheet đã lưu trong Kho Ảnh Sheet của dự án hiện tại.
 *
 * @param {number|string} projectId Mã định danh dự án.
 * @param {AbortSignal} [signal] Tín hiệu hủy yêu cầu mạng.
 * @returns {Promise<Array<Object>>} Danh sách bộ frame thuộc Kho Ảnh Sheet.
 */
export async function fetchWorkspaceSheetPacks(projectId, signal) {
  const response = await fetch(`/api/workspace/sheet-packs?project_id=${projectId}`, {
    headers: getAuthHeaders(),
    signal,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => null);
    throw new Error(err?.detail || 'Không thể tải danh sách bộ ảnh Sheet của dự án.');
  }
  const payload = await response.json();
  return payload?.items || [];
}

/**
 * Lưu từng frame cắt rời hiện tại của Sprite Sheet vào Kho Ảnh Sheet (`workspace_sheet_packs` & `workspace_sheet_frames`).
 * Không gửi hoặc lưu ảnh Sheet tổng gốc hay ghép lại.
 *
 * @param {Object} params Thông số bộ frame cần lưu.
 * @param {Array<Object>} params.frames Danh sách frame hiện tại trên Workspace.
 * @param {number|string} params.projectId Mã định danh dự án.
 * @param {string} params.name Tên bộ ảnh Sheet.
 * @param {string} [params.folderName] Tên thư mục gom nhóm.
 * @param {number} params.rows Số hàng trong lưới cắt.
 * @param {number} params.columns Số cột trong lưới cắt.
 * @param {boolean} [params.autoAnchor=false] Cờ căn tâm & neo chân.
 * @param {number} [params.fps=6] Tốc độ khung hình hoạt họa.
 * @param {number|null} [params.targetWidth] Chiều rộng từng frame nếu đã ép kích thước.
 * @param {number|null} [params.targetHeight] Chiều cao từng frame nếu đã ép kích thước.
 * @returns {Promise<Object>} Phản hồi từ máy chủ.
 */
export async function saveSheetPackToWorkspaceVault({
  frames,
  projectId,
  name,
  folderName,
  rows,
  columns,
  autoAnchor = false,
  fps = 6,
  targetWidth = null,
  targetHeight = null,
}) {
  if (!Array.isArray(frames) || frames.length === 0) {
    throw new Error('Cần ít nhất 1 frame đã cắt để lưu vào Kho Ảnh Sheet.');
  }

  const body = new FormData();
  body.append('project_id', String(projectId));
  body.append('name', name);
  body.append('folder_name', folderName || name);

  const frameNames = [];
  const frameIndices = [];

  for (let i = 0; i < frames.length; i += 1) {
    const frame = frames[i];
    const index = Number(frame.index ?? i + 1);
    const frameName = frame.name || `frame_${String(index).padStart(3, '0')}.png`;
    let frameBlob = frame.blob;
    if (!frameBlob && frame.url) {
      const fetchOpts = frame.url.startsWith('/api/') ? { headers: getAuthHeaders() } : undefined;
      const res = await fetch(frame.url, fetchOpts);
      if (!res.ok) {
        throw new Error(`Không đọc được dữ liệu frame "${frameName}" để lưu.`);
      }
      frameBlob = await res.blob();
    }
    if (!frameBlob) {
      throw new Error(`Frame "${frameName}" không có dữ liệu ảnh hợp lệ.`);
    }
    body.append('files', frameBlob, frameName);
    frameNames.push(frameName);
    frameIndices.push(index);
  }

  body.append('frame_names_json', JSON.stringify(frameNames));
  body.append('frame_indices_json', JSON.stringify(frameIndices));
  body.append(
    'metadata_json',
    JSON.stringify({
      rows,
      columns,
      auto_anchor: Boolean(autoAnchor),
      fps,
      target_width: targetWidth || null,
      target_height: targetHeight || null,
      frame_width: targetWidth || frames[0]?.width || null,
      frame_height: targetHeight || frames[0]?.height || null,
      is_batch_resized: Boolean(targetWidth && targetHeight),
    })
  );

  const response = await fetch('/api/workspace/sheet-packs', {
    method: 'POST',
    headers: getAuthHeaders(),
    body,
  });

  if (!response.ok) {
    const err = await response.json().catch(() => null);
    throw new Error(err?.detail || 'Không thể lưu bộ frame vào Kho Ảnh Sheet.');
  }

  return response.json();
}

/**
 * Ép toàn bộ các frame trong Sprite Sheet về độ phân giải yêu cầu (Nearest Neighbor).
 *
 * @param {Object} params Tham số cấu hình ép hàng loạt.
 * @param {File|Blob} params.file Tệp ảnh Sprite Sheet gốc.
 * @param {number} params.rows Số hàng trong lưới cắt.
 * @param {number} params.columns Số cột trong lưới cắt.
 * @param {number} params.targetWidth Chiều rộng đích (pixel).
 * @param {number} params.targetHeight Chiều cao đích (pixel).
 * @param {boolean} [params.autoAnchor=false] Căn tâm và neo chân.
 * @returns {Promise<Object>} Danh sách frame mới đã ép độ phân giải.
 */
export async function batchResizeSheetFrames({ file, rows, columns, targetWidth, targetHeight, autoAnchor = false, cuts = null }) {
  const body = new FormData();
  body.append('file', file);
  body.append('rows', String(rows));
  body.append('columns', String(columns));
  body.append('target_width', String(targetWidth));
  body.append('target_height', String(targetHeight));
  Object.entries(gridRequestFields(cuts)).forEach(([name, value]) => body.append(name, value));
  body.append('auto_anchor', String(Boolean(autoAnchor)));

  const response = await fetch('/api/sprites/batch-resize-sheet', {
    method: 'POST',
    body
  });

  if (!response.ok) {
    const err = await response.json().catch(() => null);
    throw new Error(err?.detail || 'Không thể ép độ phân giải các frame.');
  }

  return response.json();
}

/**
 * Lấy danh sách ảnh đơn đã lưu trong Kho Ảnh Đơn của dự án hiện tại.
 *
 * @param {number|string} projectId Mã định danh dự án.
 * @param {AbortSignal} [signal] Tín hiệu hủy yêu cầu mạng.
 * @returns {Promise<Array<Object>>} Danh sách ảnh đơn thuộc dự án.
 */
export async function fetchWorkspaceSingleSprites(projectId, signal) {
  const response = await fetch(`/api/workspace/single-sprites?project_id=${projectId}`, {
    headers: getAuthHeaders(),
    signal,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => null);
    throw new Error(err?.detail || 'Không thể tải danh sách ảnh đơn của dự án.');
  }
  const payload = await response.json();
  return payload?.items || [];
}

/**
 * Lưu trạng thái ảnh đơn hiện tại vào Kho Ảnh Đơn (`workspace_single_sprites`).
 *
 * @param {Object} params Thông tin ảnh cần lưu.
 * @param {File|Blob} params.file Dữ liệu ảnh PNG hiện tại (giữ nguyên độ phân giải và nền trong suốt).
 * @param {number|string} params.projectId Mã định danh dự án.
 * @param {string} params.name Tên hiển thị của ảnh sau chuẩn hóa.
 * @returns {Promise<Object>} Bản ghi ảnh đơn đã lưu từ máy chủ.
 */
export async function saveSingleSpriteToVault({ file, projectId, name }) {
  const body = new FormData();
  body.append('file', file);
  body.append('project_id', String(projectId));
  body.append('name', name);

  const response = await fetch('/api/workspace/single-sprites', {
    method: 'POST',
    headers: getAuthHeaders(),
    body,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => null);
    throw new Error(err?.detail || 'Không thể lưu ảnh đơn vào hồ sơ.');
  }
  return response.json();
}
