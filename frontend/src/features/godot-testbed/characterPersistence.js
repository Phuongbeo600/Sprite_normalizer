// 1. THƯ VIỆN NỀN TẢNG JAVASCRIPT
// Không cần thư viện nền tảng bổ sung.

// 2. THƯ VIỆN BÊN NGOÀI
// Không dùng thư viện bên ngoài.

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
// Dùng chung phép cắt, ghép ảnh và API lưu nhân vật.
import {extractSlotsFromSheet, stitchSlotsToSheet} from './spriteSheets.js';
import {createTestbedCharacter} from './testbedApi.js';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
// Không có cấu hình bổ sung.

/**
 * Lưu ảnh sheet hiện tại thành các ô PNG độc lập để tải lại được sau khi đóng trang.
 * @param {Object} character Nhân vật có ảnh sheet đã tải xong.
 * @param {Object} options Mã dự án, vị trí và thứ tự đội hình.
 * @returns {Promise<Object>} Nhân vật kèm mã lưu trữ và các ô ảnh mới.
 */
export async function saveCharacterSheet(character, {projectId, posX = 260, orderIndex = 0}) {
  const cleanName = typeof character?.name === 'string' ? character.name.trim() : '';
  if (!cleanName) throw new Error('Vui lòng nhập tên nhân vật trước khi lưu.');
  const slotsData = (character?.slotsData && Object.keys(character.slotsData).length > 0)
    ? character.slotsData
    : extractSlotsFromSheet(character);
  const slotsPayload = Object.fromEntries(Object.entries(slotsData).map(([key, slot]) => [key, slot.url]));
  const response = await createTestbedCharacter({
    ...(character.dbId ? {id: character.dbId} : {}),
    project_id: projectId,
    name: cleanName,
    cell_width: character.cellWidth,
    cell_height: character.cellHeight,
    scale_ratio: character.scale ?? 1,
    fps: character.fps ?? 8,
    pos_x: Math.round(posX),
    order_index: orderIndex,
    slots_data: slotsPayload
  });
  if (!response.ok) {
    const errPayload = await response.json?.().catch(() => null);
    const detail = typeof errPayload?.detail === 'string' && errPayload.detail.trim() ? errPayload.detail : '';
    throw new Error(detail || 'Không thể lưu ảnh nhân vật vào dự án.');
  }
  const data = await response.json();
  if (!data.id) throw new Error('Máy chủ chưa trả mã lưu nhân vật.');
  return {...character, name: cleanName, dbId: data.id, slotsData, hasUnsavedChanges: false};
}

/**
 * Chờ ảnh giải mã xong trước khi dùng làm nguồn vẽ canvas.
 * @param {string} url Đường dẫn ảnh cần tải.
 * @returns {Promise<HTMLImageElement>} Ảnh đã tải hoặc lỗi giải mã.
 */
function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('Không thể đọc ảnh nhân vật đã lưu.'));
    image.src = url;
  });
}

/**
 * Khôi phục các ô lưu trữ rồi ghép sheet sau khi toàn bộ ảnh đã sẵn sàng.
 * @param {Object} character Bản ghi nhân vật từ API.
 * @returns {Promise<Object>} Nhân vật dùng được cho canvas và bộ sửa ô.
 */
export async function restoreCharacterSheet(character) {
  const entries = await Promise.all(Object.entries(character.slots_data || {}).filter(([, url]) => url).map(async ([key, url]) => [key, {img: await loadImage(url), url, name: `${key}.png`}]));
  const slotsData = Object.fromEntries(entries);
  const stitched = stitchSlotsToSheet(slotsData, true, true);
  return {
    id: `char_db_${character.id}`, dbId: character.id,
    name: character.name, icon: '🦸‍♂️',
    sheetImage: await loadImage(stitched.dataUrl), sheetUrl: stitched.dataUrl,
    sheetFileName: `${character.name.toLowerCase()}_sheet.png`,
    rows: stitched.rows, columns: stitched.columns,
    cellWidth: stitched.cellW, cellHeight: stitched.cellH,
    fps: character.fps ?? 8, moveSpeed: 140,
    scale: character.scale_ratio ?? 1, isCustom: true,
    slotsData, slotMode: '3_rows',
    hasUnsavedChanges: false
  };
}
