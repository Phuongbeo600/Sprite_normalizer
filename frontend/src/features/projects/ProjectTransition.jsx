// 1. THƯ VIỆN NỀN TẢNG REACT (Hiển thị và quản lý tiêu điểm)
import React, { useEffect, useRef } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Biểu tượng pixel hiện có)
import { PixelChest } from '../../shared/ui/PixelArtIcons';
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Màu kế thừa Atelier và thời gian đóng)
import { PROJECT_TRANSITION_EXIT_MS } from '../../constants/projectTransition';
import './project-transition.css';

/**
 * Màn chuyển cảnh thuần hiển thị; không đọc API hoặc điều khiển dự án.
 * @param {Object} props Trạng thái chuyển cảnh và hàm quay lại.
 * @returns {React.ReactElement|null} Lớp phủ chờ mở dự án hoặc thông báo lỗi.
 */
export default function ProjectTransition({ transition, onCancel }) {
  const panelRef = useRef(null);
  const active = Boolean(transition);
  useEffect(() => {
    if (!active) return undefined;
    panelRef.current?.focus();
    return () => document.querySelector('main')?.focus({ preventScroll: true });
  }, [active]);
  if (!transition) return null;
  const { project, phase, error } = transition;
  return (
    <div
      className={`atelier-app-layout project-transition ${phase === 'leaving' ? 'is-leaving' : ''}`}
      style={{ '--project-transition-exit': `${PROJECT_TRANSITION_EXIT_MS}ms` }}
      role="dialog" aria-modal="true" aria-labelledby="project-transition-title"
      aria-describedby="project-transition-message" tabIndex={-1} ref={panelRef}
      onKeyDown={(event) => {
        if (event.key === 'Escape') onCancel();
        if (event.key === 'Tab') {
          event.preventDefault();
          (panelRef.current?.querySelector('button') || panelRef.current)?.focus();
        }
      }}
    >
      <div className="project-transition-content">
        <div className="project-transition-mark" aria-hidden="true"><PixelChest size={56} /></div>
        <h2 id="project-transition-title">{project.name}</h2>
        <p id="project-transition-message" role={error ? 'alert' : 'status'}>
          {error || 'Đang mở không gian làm việc…'}
        </p>
        {!error && <div className="project-transition-dots" aria-hidden="true"><i /><i /><i /></div>}
        {error && <button type="button" className="project-transition-back" onClick={onCancel}>Quay lại danh sách</button>}
      </div>
    </div>
  );
}
