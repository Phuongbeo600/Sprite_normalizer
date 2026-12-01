// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý trạng thái hộp thoại)
// ========================================================
import React from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng lưu hồ sơ, đóng hộp thoại và thông báo trạng thái
import { AlertCircle, Check, LoaderCircle, Save, X } from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Bộ kiểm tra & chuẩn hóa tên dùng chung)
// ========================================================
// validateUniqueName: Chuẩn hóa Unicode NFC, khoảng trắng và kiểm tra trùng tên sơ bộ
import { validateUniqueName } from '../../../shared/validation/nameValidation';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
// ========================================================
// Kế thừa các lớp modal Atelier từ workspace-atelier.css

/**
 * Hộp thoại đặt tên và lưu ảnh đơn ở trạng thái hiện tại vào Kho Ảnh Đơn của dự án.
 *
 * @param {Object} props Thuộc tính điều khiển hộp thoại và dữ liệu kiểm tra tên.
 * @returns {React.ReactElement} Giao diện hộp thoại lưu ảnh đơn.
 */
export default function SaveSingleSpriteDialog({
  singleName,
  setSingleName,
  existingSingleSprites,
  imageWidth,
  imageHeight,
  savingSingle,
  saveSingleStatus,
  onClose,
  onConfirmSave,
}) {
  // Tái sử dụng bộ chuẩn hóa và kiểm tra tên dùng chung với tên miền tối đa 255 ký tự của CSDL
  const nameCheck = validateUniqueName({
    value: singleName,
    existingItems: existingSingleSprites,
    label: 'Tên ảnh',
    maxLength: 255,
  });

  const handleSubmit = (event) => {
    event.preventDefault();
    if (savingSingle || nameCheck.error) return;
    onConfirmSave(nameCheck.cleanName);
  };

  return (
    <div
      className="atelier-ws-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label="Lưu ảnh đơn vào hồ sơ"
      onClick={() => !savingSingle && onClose()}
    >
      <form
        className="atelier-ws-modal-panel"
        onSubmit={handleSubmit}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="atelier-ws-modal-header">
          <div className="atelier-ws-modal-title-wrap">
            <Save size={18} />
            <h3>Lưu ảnh đơn vào hồ sơ</h3>
          </div>
          <button
            type="button"
            className="atelier-ws-modal-close"
            onClick={() => !savingSingle && onClose()}
            aria-label="Đóng hộp thoại"
          >
            <X size={16} />
          </button>
        </div>

        <div className="atelier-ws-modal-body">
          <div>
            <label className="atelier-ws-modal-label" htmlFor="single-sprite-save-name">
              Tên ảnh trong Kho Ảnh Đơn:
            </label>
            <input
              id="single-sprite-save-name"
              type="text"
              className="atelier-inspector-input"
              value={singleName}
              onChange={(e) => setSingleName(e.target.value)}
              placeholder="Ví dụ: Hiệp sĩ tím_64x64"
              disabled={savingSingle}
              autoFocus
            />
          </div>

          {nameCheck.error && (
            <div className="atelier-ws-modal-status is-error" role="alert">
              <AlertCircle size={15} />
              <span>{nameCheck.error}</span>
            </div>
          )}

          <div className="atelier-ws-modal-summary">
            <div>
              <strong>Trạng thái lưu:</strong> Chỉ lưu ảnh hiện tại đã chỉnh sửa (không lưu ảnh gốc).
            </div>
            <div>
              <strong>Độ phân giải thực tế:</strong> {imageWidth || 0} × {imageHeight || 0} px (PNG nền trong suốt)
            </div>
          </div>

          {saveSingleStatus.message && (
            <div
              className={`atelier-ws-modal-status ${saveSingleStatus.success ? 'is-success' : 'is-error'}`}
              role="status"
            >
              {saveSingleStatus.success ? <Check size={15} /> : <AlertCircle size={15} />}
              <span>{saveSingleStatus.message}</span>
            </div>
          )}
        </div>

        <div className="atelier-ws-modal-footer">
          <button
            type="button"
            className="atelier-btn-secondary-action"
            onClick={onClose}
            disabled={savingSingle}
            style={{ margin: 0 }}
          >
            Hủy
          </button>
          <button
            type="submit"
            className="atelier-btn-primary-action"
            disabled={savingSingle || Boolean(nameCheck.error)}
            style={{ margin: 0 }}
          >
            {savingSingle ? (
              <>
                <LoaderCircle size={14} className="atelier-ws-spinner-icon" />
                <span>Đang lưu…</span>
              </>
            ) : (
              <>
                <Save size={14} />
                <span>Lưu vào hồ sơ</span>
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
