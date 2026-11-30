// 1. THƯ VIỆN NỀN TẢNG REACT (Hiển thị trạng thái)
import React from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Cấu hình AI dùng chung)
import { useAiMode } from './useAiMode';
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Màu kế thừa theme)
import './ai-mode-notice.css';

/** @returns {React.ReactElement|null} Trạng thái chờ cấu hình và đường dẫn đến Cài đặt. */
export default function AiModeNotice() {
  const { unavailableMessage, loading } = useAiMode();
  if (!unavailableMessage) return null;
  return (
    <div className="ai-mode-notice" role="status">
      <span>{unavailableMessage}</span>
      {!loading && <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('sprite:open-model-manager'))}>Mở Cài đặt</button>}
    </div>
  );
}
