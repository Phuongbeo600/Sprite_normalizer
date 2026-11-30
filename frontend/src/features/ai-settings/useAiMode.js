// 1. THƯ VIỆN NỀN TẢNG REACT (Ngữ cảnh dùng chung)
import { createContext, useContext } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không sử dụng)
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không dùng Local làm mặc định khi chưa đọc DB)
export const AiModeContext = createContext(null);

/** @returns {Object} Trạng thái chế độ AI của provider thuộc tài khoản hiện tại. */
export function useAiMode() {
  const context = useContext(AiModeContext);
  if (!context) throw new Error('Chế độ AI cần nằm trong AiModeProvider.');
  return context;
}
