// 1. THƯ VIỆN NỀN TẢNG (Tiện ích chuỗi thuần túy không phụ thuộc giao diện hay API)
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không phụ thuộc nội bộ)
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/**
 * Chuẩn hóa tên hiển thị bằng Unicode NFC, cắt khoảng trắng đầu/cuối và gộp khoảng trắng liên tiếp.
 *
 * @param {string} value Giá trị thô người dùng nhập.
 * @returns {string} Chuỗi tên đã làm sạch.
 */
export function normalizeDisplayName(value) {
  if (typeof value !== 'string') return '';
  return value.normalize('NFC').trim().replace(/\s+/g, ' ');
}

/**
 * Sinh khóa so sánh tên chống trùng (Unicode NFC + gộp khoảng trắng + chữ thường).
 *
 * @param {string} value Chuỗi tên cần tạo khóa so sánh.
 * @returns {string} Khóa chuẩn hóa dùng kiểm tra trùng sơ bộ trên frontend.
 */
export function nameComparisonKey(value) {
  return normalizeDisplayName(value).toLocaleLowerCase();
}

/**
 * Kiểm tra sơ bộ tên thực thể trước khi gửi lên backend (backend vẫn là nguồn chân lý).
 *
 * @param {Object} params Tham số kiểm tra.
 * @param {string} params.value Giá trị tên người dùng nhập.
 * @param {Array<Object>} [params.existingItems=[]] Danh sách bản ghi hiện có trong cùng phạm vi.
 * @param {number|string|null} [params.currentId=null] Mã bản ghi đang sửa để loại trừ chính nó.
 * @param {string} [params.label='Tên'] Nhãn đối tượng hiển thị trong thông báo lỗi.
 * @param {number} [params.maxLength=255] Giới hạn độ dài khớp với cột CSDL.
 * @returns {{ cleanName: string, error: string, isDuplicate: boolean }} Kết quả kiểm tra sơ bộ.
 */
export function validateUniqueName({
  value,
  existingItems = [],
  currentId = null,
  label = 'Tên',
  maxLength = 255,
}) {
  const cleanName = normalizeDisplayName(value);
  if (!cleanName) {
    return { cleanName: '', error: `${label} không được để trống.`, isDuplicate: false };
  }
  if (Array.from(cleanName).length > maxLength) {
    return {
      cleanName,
      error: `${label} không được vượt quá ${maxLength} ký tự.`,
      isDuplicate: false,
    };
  }
  const key = cleanName.toLocaleLowerCase();
  const duplicated = (existingItems || []).some((item) => {
    if (!item || (currentId != null && Number(item.id) === Number(currentId))) return false;
    return nameComparisonKey(item.name) === key;
  });
  if (duplicated) {
    return {
      cleanName,
      error: `${label} '${cleanName}' đã tồn tại.`,
      isDuplicate: true,
    };
  }
  return { cleanName, error: '', isDuplicate: false };
}
