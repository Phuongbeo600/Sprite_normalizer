// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý component & trạng thái)
// ========================================================
import React from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Bộ biểu tượng hiển thị cài đặt chung và thông báo hướng dẫn
import {
  Settings as SettingsIcon,
  Info
} from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Components & Dữ liệu)
// ========================================================
// LocalModelsManager: Giao diện quản lý, tải và kiểm tra toàn vẹn các gói model AI Local
import LocalModelsManager from './LocalModelsManager';
import AiModeSettings from './AiModeSettings';
import { useAiMode } from '../ai-settings/useAiMode';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
// ========================================================
// Kế thừa phong cách Dark Fantasy Atelier từ settings-atelier.css
import './settings-atelier.css';

/**
 * Màn hình Cài đặt Chung Toàn cục (Global Application Settings) — Dark Fantasy Atelier Edition.
 * Theo yêu cầu thiết kế mới:
 * - ĐÃ GỠ BỎ TOÀN BỘ CÁC Ô NHẬP API KEY Ở MÀN HÌNH NÀY.
 * - Chìa khóa API hiện được phân bổ và lưu trữ độc lập theo từng Dự án trong CSDL MySQL.
 * - Trang này chịu trách nhiệm hiển thị thông tin phiên bản, trạng thái hệ thống và hướng dẫn sử dụng.
 * 
 * @returns {React.ReactElement} Giao diện cài đặt chung của ứng dụng.
 */
export default function Settings() {
  const { mode } = useAiMode();
  return (
    <div className="atelier-settings-root">
      {/* ========================================================
          1. THANH TIÊU ĐỀ CÀI ĐẶT CHUNG
          ======================================================== */}
      <div className="atelier-settings-header">
        <div className="atelier-settings-header-title">
          <h2 className="atelier-settings-title-heading">
            <SettingsIcon size={22} color="#c084fc" />
            <span>Cài Đặt Hệ Thống &amp; Thông Tin Ứng Dụng</span>
          </h2>
          <p className="atelier-settings-title-subtext">
            Quản trị thông tin kiến trúc nền tảng Sprite Normalizer &amp; AI Studio.
          </p>
        </div>
      </div>

      {/* ========================================================
          2. THÔNG BÁO CHUYỂN ĐỔI QUẢN LÝ API KEY THEO DỰ ÁN
          ======================================================== */}
      <div
        className="atelier-settings-card"
        style={{
          borderLeft: '4px solid #c084fc',
          background: 'rgba(147, 51, 234, 0.08)'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '14px' }}>
          <Info size={22} color="#c084fc" style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            <h4 style={{ color: '#ffffff', margin: '0 0 6px', fontSize: '0.94rem', fontWeight: 700 }}>
              Quản lý Chìa khóa API đã được chuyển vào từng Dự án độc lập
            </h4>
            <p style={{ color: 'var(--atl-text-secondary)', fontSize: '0.825rem', margin: '0 0 10px', lineHeight: '1.5' }}>
              Mỗi dự án game đều có thể sử dụng API Key riêng (Google Gemini hoặc OpenAI) được lưu tách biệt trong MySQL.
            </p>
            <p style={{ color: '#d8b4fe', fontSize: '0.825rem', margin: 0, fontWeight: 600 }}>
              👉 <strong>Cách cấu hình API Key:</strong> Mở một dự án trong danh sách ➔ Chọn mục <strong>"Cài đặt dự án"</strong> trên thanh điều hướng bên trái để kiểm tra hoặc nhập key riêng cho dự án đó.
            </p>
          </div>
        </div>
      </div>

      {/* ========================================================
          3. QUẢN LÝ & TẢI MODEL AI LOCAL THEO NHU CẦU
          ======================================================== */}
      <AiModeSettings />
      {mode === 'local' && <LocalModelsManager />}
    </div>
  );
}
