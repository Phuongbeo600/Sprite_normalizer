// ========================================================
// 1. THƯ VIỆN NỀN TẢNG JAVASCRIPT
// ========================================================
// Dùng Fetch API, FileReader và Image có sẵn của trình duyệt.

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI
// ========================================================
// Không dùng thư viện bên ngoài.

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
// ========================================================
// getAuthHeaders: Đính kèm JWT Bearer Token khi truy cập tài nguyên sprite trong kho dự án.
import { getAuthHeaders } from '../../shared/api/authHeaders.js';
// SLOT_DEFINITIONS_3_ROWS: Thứ tự 15 slot animation chuẩn (5 slot/hướng) của Godot Testbed.
import { SLOT_DEFINITIONS_3_ROWS } from './slotDefinitions.js';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
// ========================================================
const GODOT_SUPPORTED_FRAME_COUNTS = new Set([5, 15]);

/**
 * Đọc metadata lưu dưới dạng đối tượng hoặc chuỗi JSON.
 * @param {*} metadata Giá trị metadata từ kho tài nguyên.
 * @returns {Object} Metadata có thể đọc thuộc tính.
 */
export function parseVaultMetadata(metadata) {
  let meta = metadata;
  if (typeof meta === 'string') {
    try {
      meta = JSON.parse(meta);
    } catch {
      meta = {};
    }
  }
  return meta || {};
}

/**
 * Chuyển đổi Blob PNG sang Data URL nguyên bản để tương thích cơ chế lưu nhân vật hiện có.
 * @param {Blob} blob Dữ liệu ảnh PNG đã tải từ máy chủ.
 * @returns {Promise<string>} Chuỗi Data URL dạng data:image/png;base64,...
 */
function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(new Error('Không thể đọc dữ liệu ảnh frame từ bộ nhớ.'));
    reader.readAsDataURL(blob);
  });
}

/**
 * Giải mã Data URL thành đối tượng Image giữ nguyên độ phân giải gốc.
 * @param {string} dataUrl Chuỗi Data URL của ảnh frame.
 * @returns {Promise<HTMLImageElement>} Đối tượng Image đã sẵn sàng để vẽ canvas.
 */
function decodeFrameImage(dataUrl) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('Không giải mã được một frame trong bộ ảnh Sheet.'));
    img.src = dataUrl;
  });
}

/**
 * Kiểm tra tính tương thích số lượng và thứ tự frame từ Kho Ảnh Sheet với các slot Godot Testbed (5 hoặc 15 frame).
 *
 * @param {Object} pack Thông tin bộ ảnh Sheet.
 * @param {Array<Object>|null} [frames=null] Danh sách frame chi tiết nếu đã tải từ máy chủ.
 * @returns {{ valid: boolean, reason: string, orderedFrames: Array<Object>, slotMode: '1_row'|'3_rows'|null }}
 */
export function validateSheetPackForGodot(pack, frames = null) {
  const count = frames ? frames.length : Number(pack?.frame_count || 0);
  if (!GODOT_SUPPORTED_FRAME_COUNTS.has(count)) {
    return {
      valid: false,
      reason: `Bộ ảnh có ${count} frame, chưa tương thích với Godot Testbed (cần đúng 5 frame cho 1 hướng hoặc 15 frame cho 3 hướng).`,
      orderedFrames: [],
      slotMode: null,
    };
  }

  const slotMode = count === 15 ? '3_rows' : '1_row';
  if (!frames) {
    return { valid: true, reason: '', orderedFrames: [], slotMode };
  }

  const orderedFrames = [...frames].sort(
    (a, b) => Number(a.frame_index) - Number(b.frame_index) || Number(a.id) - Number(b.id)
  );
  const seenIndices = new Set();
  for (let i = 0; i < orderedFrames.length; i += 1) {
    const frame = orderedFrames[i];
    const idx = Number(frame?.frame_index);
    if (!Number.isInteger(idx) || idx !== i + 1 || seenIndices.has(idx)) {
      return {
        valid: false,
        reason: `Thứ tự frame không hợp lệ hoặc bị gián đoạn tại vị trí ${i + 1} (yêu cầu chỉ số liên tục 1..${count}).`,
        orderedFrames: [],
        slotMode: null,
      };
    }
    if (!frame?.image_url) {
      return {
        valid: false,
        reason: `Frame thứ ${idx} thiếu đường dẫn tải ảnh hợp lệ.`,
        orderedFrames: [],
        slotMode: null,
      };
    }
    seenIndices.add(idx);
  }

  return { valid: true, reason: '', orderedFrames, slotMode };
}

/**
 * Tải danh sách tài nguyên từ Kho Ảnh Tạo AI (`project_sprites`).
 * @param {number|string} projectId Mã dự án.
 * @returns {Promise<Array<Object>>} Danh sách sprite thuộc Kho Ảnh Tạo AI.
 */
export async function loadAiVaultSprites(projectId) {
  const res = await fetch(`/api/sprites?project_id=${projectId}`, { headers: getAuthHeaders() });
  if (!res.ok) {
    const payload = await res.json().catch(() => null);
    throw new Error(payload?.detail || 'Không thể tải danh sách Kho Ảnh Tạo AI.');
  }
  const data = await res.json();
  return data?.sprites || [];
}

/**
 * Tải danh sách bộ frame từ Kho Ảnh Sheet (`workspace_sheet_packs`).
 * @param {number|string} projectId Mã dự án.
 * @returns {Promise<Array<Object>>} Danh sách bộ frame thuộc Kho Ảnh Sheet.
 */
export async function loadSheetVaultPacks(projectId) {
  const res = await fetch(`/api/workspace/sheet-packs?project_id=${projectId}`, { headers: getAuthHeaders() });
  if (!res.ok) {
    const payload = await res.json().catch(() => null);
    throw new Error(payload?.detail || 'Không thể tải danh sách Kho Ảnh Sheet.');
  }
  const data = await res.json();
  return data?.items || [];
}

/**
 * Nạp đúng phiên bản ảnh (ảnh gốc hoặc ảnh đã xử lý) từ Kho Ảnh Tạo AI vào Godot Testbed.
 *
 * @param {Object} sprite Bản ghi sprite trong `project_sprites`.
 * @param {'raw'|'processed'} variant Phiên bản ảnh người dùng đã chọn.
 * @param {number|string} projectId Mã dự án.
 * @returns {Promise<Object>} Gói dữ liệu Sprite Sheet sẵn sàng nạp vào Godot Testbed.
 */
export async function loadAiVaultAsset(sprite, variant, projectId) {
  if (variant === 'raw' && !sprite?.has_raw) {
    throw new Error('Bộ ảnh này không có phiên bản ảnh gốc.');
  }
  if (variant === 'processed' && !sprite?.has_processed) {
    throw new Error('Bộ ảnh này không có phiên bản ảnh đã xử lý.');
  }
  if (variant !== 'raw' && variant !== 'processed') {
    throw new Error('Phiên bản ảnh được chọn không hợp lệ.');
  }

  const imgRes = await fetch(`/api/sprites/${sprite.id}/${variant}?project_id=${projectId}`, {
    headers: getAuthHeaders(),
  });
  if (!imgRes.ok) {
    const payload = await imgRes.json().catch(() => null);
    throw new Error(payload?.detail || 'Không thể tải dữ liệu ảnh từ Kho Ảnh Tạo AI.');
  }

  const blob = await imgRes.blob();
  const sheetUrl = URL.createObjectURL(blob);
  const meta = parseVaultMetadata(sprite.processing_metadata);

  return {
    sourceType: 'ai',
    variant,
    sprite,
    blob,
    sheetUrl,
    metadata: meta,
    rows: meta.rows || 3,
    columns: meta.columns || 5,
    targetWidth: variant === 'processed' ? meta.frame_width || null : null,
    targetHeight: variant === 'processed' ? meta.frame_height || null : null,
  };
}

/**
 * Nạp trực tiếp các frame rời từ Kho Ảnh Sheet (`workspace_sheet_packs` & `workspace_sheet_frames`)
 * theo đúng thứ tự vào `slotsData` mà không ghép Sheet, không cắt lại và không resize.
 *
 * @param {Object} pack Thông tin bộ ảnh Sheet đã chọn.
 * @param {number|string} projectId Mã dự án.
 * @returns {Promise<Object>} Dữ liệu các ô slot animation sẵn sàng nạp vào Godot Testbed.
 */
export async function loadSheetVaultAsset(pack, projectId) {
  const preCheck = validateSheetPackForGodot(pack);
  if (!preCheck.valid) {
    throw new Error(preCheck.reason);
  }

  const framesRes = await fetch(`/api/workspace/sheet-packs/${pack.id}/frames?project_id=${projectId}`, {
    headers: getAuthHeaders(),
  });
  if (!framesRes.ok) {
    const payload = await framesRes.json().catch(() => null);
    throw new Error(payload?.detail || 'Không thể tải danh sách frame từ Kho Ảnh Sheet.');
  }

  const framesJson = await framesRes.json();
  const check = validateSheetPackForGodot(pack, framesJson?.frames || []);
  if (!check.valid) {
    throw new Error(check.reason);
  }

  const orderedFrames = check.orderedFrames;
  const targetSlots = SLOT_DEFINITIONS_3_ROWS.slice(0, orderedFrames.length);
  const loadedEntries = await Promise.all(
    orderedFrames.map(async (frame, idx) => {
      const imgRes = await fetch(frame.image_url, { headers: getAuthHeaders() });
      if (!imgRes.ok) {
        throw new Error(`Không tải được dữ liệu frame "${frame.frame_name || frame.frame_index}".`);
      }
      const blob = await imgRes.blob();
      const dataUrl = await blobToDataUrl(blob);
      const img = await decodeFrameImage(dataUrl);
      const slotDef = targetSlots[idx];
      return [
        slotDef.id,
        {
          img,
          url: dataUrl,
          name: frame.frame_name || `${slotDef.label}.png`,
        },
      ];
    })
  );

  const slotsData = Object.fromEntries(loadedEntries);
  const firstImg = loadedEntries[0]?.[1]?.img;
  const maxWidth = Math.max(1, ...loadedEntries.map(([, slot]) => slot.img.naturalWidth || 1));
  const maxHeight = Math.max(1, ...loadedEntries.map(([, slot]) => slot.img.naturalHeight || 1));
  const meta = parseVaultMetadata(framesJson?.pack?.metadata || pack.metadata);

  return {
    sourceType: 'sheet_pack',
    pack,
    slotsData,
    slotMode: check.slotMode,
    rows: check.slotMode === '3_rows' ? 3 : 1,
    columns: 5,
    cellWidth: firstImg?.naturalWidth || maxWidth,
    cellHeight: firstImg?.naturalHeight || maxHeight,
    metadata: meta,
  };
}
