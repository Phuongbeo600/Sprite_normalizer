// 1. THƯ VIỆN NỀN TẢNG (Không sử dụng)

// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Xác thực quyền truy cập tài nguyên)
import { getAuthHeaders } from '../../shared/api/authHeaders.js';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/**
 * Tạo địa chỉ tải ảnh gốc hoặc ảnh đã xử lý của sprite.
 * @param {number} projectId Mã dự án.
 * @param {number} spriteId Mã sprite.
 * @param {boolean} [isProcessed=false] Có dùng ảnh đã xử lý hay không.
 * @returns {string} Địa chỉ tệp ảnh.
 */
export function spriteImageUrl(projectId, spriteId, isProcessed = false) {
  const variant = isProcessed ? 'processed' : 'raw';
  return `/api/sprites/${spriteId}/${variant}?project_id=${projectId}`;
}

/**
 * Tạo địa chỉ tải dữ liệu ảnh đơn nguyên bản từ Kho Ảnh Đơn.
 * @param {number|string} projectId Mã dự án.
 * @param {number|string} singleId Mã bản ghi ảnh đơn.
 * @returns {string} Đường dẫn tải ảnh đơn.
 */
export function singleSpriteImageUrl(projectId, singleId) {
  return `/api/workspace/single-sprites/${singleId}/image?project_id=${projectId}`;
}

/**
 * Tải nguyên vẹn tệp ảnh đơn từ Kho Ảnh Đơn (giữ nguyên độ phân giải và nền trong suốt).
 * @param {number|string} projectId Mã dự án.
 * @param {Object} singleItem Bản ghi ảnh đơn.
 * @returns {Promise<File>} Đối tượng File sẵn sàng mở lại vào Xưởng xử lý ảnh đơn.
 */
export async function fetchSingleAssetFile(projectId, singleItem) {
  const res = await fetch(singleSpriteImageUrl(projectId, singleItem.id), { headers: getAuthHeaders() });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || 'Không thể tải dữ liệu ảnh đơn từ máy chủ.');
  }
  const blob = await res.blob();
  return new File([blob], singleItem.name || 'sprite_single.png', {
    type: blob.type || 'image/png',
  });
}

/**
 * Tạo địa chỉ tải ảnh PNG của một frame trong Kho Ảnh Sheet.
 * @param {number|string} projectId Mã dự án.
 * @param {number|string} frameId Mã frame cắt rời.
 * @returns {string} Đường dẫn tải frame.
 */
export function workspaceSheetFrameImageUrl(projectId, frameId) {
  return `/api/workspace/sheet-packs/frames/${frameId}/image?project_id=${projectId}`;
}

/** Đọc thông tin bộ ảnh và danh sách frame từ Kho Ảnh Sheet. */
export function requestWorkspaceSheetPackFrames(projectId, packId) {
  return fetch(`/api/workspace/sheet-packs/${packId}/frames?project_id=${projectId}`, {
    headers: getAuthHeaders(),
  });
}

/**
 * Tải toàn bộ frame từ Kho Ảnh Sheet (kèm JWT) và dựng tệp ảnh nguồn tạm trên bộ nhớ trình duyệt
 * để mở lại trực tiếp trong chế độ Sprite Sheet mà không cần lưu sheet ghép ở backend.
 *
 * @param {number|string} projectId Mã dự án.
 * @param {Object} pack Thông tin bộ ảnh Sheet.
 * @returns {Promise<{ file: File, sheetPayload: Object }>} Tệp nguồn tạm và payload danh sách frame.
 */
export async function fetchWorkspaceSheetReopenPayload(projectId, pack) {
  const res = await requestWorkspaceSheetPackFrames(projectId, pack.id);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || 'Không thể tải danh sách frame từ Kho Ảnh Sheet.');
  }
  const data = await res.json();
  const rawFrames = data?.frames || [];
  if (rawFrames.length === 0) {
    throw new Error('Bộ ảnh Sheet này chưa có frame nào để mở lại.');
  }

  const loadedFrames = await Promise.all(
    rawFrames.map(async (f, idx) => {
      const imgRes = await fetch(f.image_url || workspaceSheetFrameImageUrl(projectId, f.id), {
        headers: getAuthHeaders(),
      });
      if (!imgRes.ok) {
        throw new Error(`Không tải được frame "${f.frame_name || idx + 1}".`);
      }
      const blob = await imgRes.blob();
      const url = URL.createObjectURL(blob);
      const dims = await new Promise((resolve) => {
        const img = new Image();
        img.onload = () => resolve({ img, width: img.naturalWidth, height: img.naturalHeight });
        img.onerror = () => resolve({ img: null, width: pack.frame_width || 64, height: pack.frame_height || 64 });
        img.src = url;
      });
      return {
        id: f.id,
        index: f.frame_index ?? idx + 1,
        name: f.frame_name || `frame_${String(idx + 1).padStart(3, '0')}.png`,
        url,
        blob,
        width: dims.width,
        height: dims.height,
        _img: dims.img,
      };
    })
  );

  const meta = data?.pack?.metadata || pack.metadata || {};
  const cols = Math.max(1, Number(meta.columns || pack.columns || loadedFrames.length));
  const rows = Math.max(1, Number(meta.rows || pack.rows || Math.ceil(loadedFrames.length / cols)));
  const cellW = Math.max(1, ...loadedFrames.map((f) => f.width || 1));
  const cellH = Math.max(1, ...loadedFrames.map((f) => f.height || 1));

  let sourceFile = null;
  let initialFrameIndex = null;
  try {
    const canvas = document.createElement('canvas');
    canvas.width = cols * cellW;
    canvas.height = rows * cellH;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    loadedFrames.forEach((frame, idx) => {
      if (!frame._img) return;
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      if (row < rows) {
        ctx.drawImage(frame._img, col * cellW, row * cellH);
      }
    });
    const sheetBlob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
    if (sheetBlob) {
      sourceFile = new File([sheetBlob], `${pack.name || 'sheet_pack'}.png`, { type: 'image/png' });
    }
  } catch {
    sourceFile = null;
  }

  if (!sourceFile) {
    sourceFile = new File([loadedFrames[0].blob], `${pack.name || 'sheet_pack'}.png`, { type: 'image/png' });
    initialFrameIndex = 0;
  }

  const cleanFrames = loadedFrames.map(({ _img, ...rest }) => rest);
  return {
    file: sourceFile,
    sheetPayload: {
      targetMode: 'sheet',
      rows,
      columns: cols,
      autoAnchor: Boolean(meta.auto_anchor ?? pack.auto_anchor),
      fps: Number(meta.fps || pack.fps || 6),
      initialFrameIndex,
      frames: cleanFrames,
    },
  };
}

/**
 * Tạo địa chỉ bản đồ nền của dự án.
 * @param {number} projectId Mã dự án.
 * @returns {string} Địa chỉ bản đồ.
 */
export function testbedMapUrl(projectId) {
  return `/api/testbed/map?project_id=${projectId}`;
}

/**
 * Đọc danh sách tài nguyên và chuyển lỗi tải cho giao diện hiển thị.
 * @param {string} url Địa chỉ danh sách.
 * @param {string} key Trường chứa danh sách trong dữ liệu phản hồi.
 * @returns {Promise<Array>} Danh sách tài nguyên.
 */
export async function fetchAssetList(url, key) {
  const response = await fetch(url, { headers: getAuthHeaders() });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || 'Không thể tải danh sách tài nguyên.');
  }
  const body = await response.json();
  return body[key] || [];
}

/** Đọc các frame đã lưu của sprite. */
export function requestSpriteFrames(spriteId) {
  return fetch(`/api/sprites/${spriteId}/frames`, { headers: getAuthHeaders() });
}

/** Tải tệp sprite theo cùng quy tắc ưu tiên ảnh đã xử lý hiện tại. */
export async function fetchSpriteFile(projectId, sprite, fallbackName, variant = sprite.has_processed ? 'processed' : 'raw') {
  const res = await fetch(spriteImageUrl(projectId, sprite.id, variant === 'processed'), { headers: getAuthHeaders() });
  if (!res.ok) throw new Error('Không thể tải tệp ảnh từ máy chủ.');
  const blob = await res.blob();
  return new File([blob], sprite.name || fallbackName, { type: 'image/png' });
}

/** Xóa ảnh trong đúng phạm vi dự án. */
export function requestDeleteSprite(projectId, spriteId) {
  return fetch(`/api/sprites/${spriteId}?project_id=${projectId}`, { method: 'DELETE', headers: getAuthHeaders() });
}

/** Xoá đúng phiên bản được chọn, không tự đổi sang xoá cả bản lưu. */
export function requestDeleteSpriteVariant(projectId, spriteId, variant) {
  return fetch(`/api/sprites/${spriteId}/${variant}?project_id=${projectId}`, {
    method: 'DELETE', headers: getAuthHeaders(),
  });
}

/** Xóa nhân vật thử nghiệm trong đúng phạm vi dự án. */
export function requestDeleteCharacter(projectId, characterId) {
  return fetch(`/api/testbed/characters/${characterId}?project_id=${projectId}`, { method: 'DELETE', headers: getAuthHeaders() });
}

/** Xóa bản đồ của dự án. */
export function requestDeleteMap(projectId) {
  return fetch(testbedMapUrl(projectId), { method: 'DELETE', headers: getAuthHeaders() });
}

/** Đọc bản đồ, giữ quy tắc bỏ qua lỗi để các loại tài nguyên khác vẫn hiển thị. */
export function fetchAssetMap(projectId) {
  return fetch(testbedMapUrl(projectId), { headers: getAuthHeaders() })
    .then((r) => (r.ok ? r.json() : null))
    .then((j) => (j && j.status === 'success' && j.map_image_base64 ? j : null))
    .catch(() => null);
}
