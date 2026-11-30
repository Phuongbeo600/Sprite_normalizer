// 1. THƯ VIỆN NỀN TẢNG REACT (Hiển thị bộ chọn)
import React from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Biểu tượng chế độ)
import { Cloud, Cpu } from 'lucide-react';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Trạng thái và nhãn dùng chung)
import { useAiMode } from '../ai-settings/useAiMode';
import { AI_MODES } from '../../constants/aiModes';
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Biến màu Atelier)
import './ai-mode-settings.css';

/** @returns {React.ReactElement} Bộ chọn chế độ AI, không chứa API hoặc logic lưu DB. */
export default function AiModeSettings() {
  const { mode, loading, saving, error, reload, changeMode } = useAiMode();
  return (
    <section className="atelier-settings-card ai-mode-settings" aria-labelledby="ai-mode-title" aria-busy={loading || saving}>
      <h3 id="ai-mode-title">Chế độ AI</h3>
      <p>Áp dụng cho dịch thuật, gợi ý prompt và chatbot trong các dự án của tài khoản này.</p>
      <fieldset className="ai-mode-options" disabled={loading || saving || !mode}>
        <legend className="ai-mode-legend">Chọn cách chạy AI</legend>
        {AI_MODES.map((option) => {
          const Icon = option.value === 'online' ? Cloud : Cpu;
          return (
            <label key={option.value} className={`ai-mode-option ${mode === option.value ? 'is-selected' : ''}`}>
              <input type="radio" name="ai-mode" value={option.value} checked={mode === option.value} onChange={() => changeMode(option.value)} />
              <Icon size={21} aria-hidden="true" />
              <span>
                <strong>{option.title} <small>{option.label}</small></strong>
                <span className="ai-mode-description">{option.description}</span>
              </span>
            </label>
          );
        })}
      </fieldset>
      <p className="ai-mode-feedback" role="status">
        {loading ? 'Đang đọc cấu hình...' : saving ? 'Đang lưu chế độ...' : mode ? 'Lựa chọn đã lưu theo tài khoản. Áp dụng từ yêu cầu AI tiếp theo.' : ''}
      </p>
      {mode === 'online' && <p>Dịch Online qua Groq đã sẵn sàng, không cần nhập khóa. Gợi ý prompt và chatbot Online sẽ được tích hợp sau.</p>}
      {error && <div role="alert" className="ai-mode-error"><span>{error}</span><button type="button" onClick={reload} disabled={loading || saving}>Tải lại cấu hình</button></div>}
    </section>
  );
}
