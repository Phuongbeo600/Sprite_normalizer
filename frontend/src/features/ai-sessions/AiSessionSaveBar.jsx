// 1. THƯ VIỆN NỀN TẢNG (Nút bong bóng mở bảng lưu đúng nội dung ô prompt)
import React, { useEffect, useRef, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Biểu tượng)
import { Save, X } from 'lucide-react';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Điểm nối backend và kiểm tra trùng tên sơ bộ dùng chung)
import { useAiSession } from './AiSessionContext.jsx';
import { saveAiSession } from './aiSessionApi.js';
import { buildSessionPayload, buildSessionSnapshot } from './sessionData.js';
import { validateUniqueName } from '../../shared/validation/nameValidation.js';
// 4. ĐỊNH DẠNG GIAO DIỆN
import './ai-sessions.css';

/**
 * Nút bong bóng lưu/cập nhật phiên AI đặt cạnh nhãn nguồn API; bấm để mở khung lưu gọn.
 *
 * @param {Object} props Dữ liệu hiện tại của phiên tạo ảnh và cờ vô hiệu hóa khi đang bận.
 * @returns {React.ReactElement|null} Nút bong bóng kèm popover lưu phiên hoặc null ngoài ngữ cảnh dự án.
 */
export default function AiSessionSaveBar({ prompt, referenceImage, anatomyData, generatedGallery, disabled }) {
  const context = useAiSession();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const pending = useRef(null);
  const anchorRef = useRef(null);

  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => { setName(context?.savedSession?.name || ''); }, [context?.savedSession?.id]);
  useEffect(() => { setMessage(''); setError(''); }, [context?.restoreRequest?.token]);

  // Đóng popover khi người dùng bấm ra ngoài hoặc nhấn phím Escape (trừ lúc đang gửi lưu)
  useEffect(() => {
    if (!open) return undefined;
    const handlePointerDown = (event) => {
      if (saving) return;
      if (anchorRef.current && !anchorRef.current.contains(event.target)) setOpen(false);
    };
    const handleKeyDown = (event) => {
      if (event.key === 'Escape' && !saving) setOpen(false);
    };
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, saving]);

  if (!context) return null;

  const analysisDraft = context.analysisDraft;
  const currentSnapshot = buildSessionSnapshot({ prompt, referenceImage, generatedGallery, analysisDraft });
  const hasSavedSession = Boolean(context.savedSession?.id);
  const existingSessions = context.sessions || [];
  const primaryCheck = validateUniqueName({
    value: name,
    existingItems: existingSessions,
    currentId: hasSavedSession ? context.savedSession.id : null,
    label: 'Tên phiên',
    maxLength: 150,
  });
  const saveAsNewCheck = hasSavedSession
    ? validateUniqueName({
        value: name,
        existingItems: existingSessions,
        currentId: null,
        label: 'Tên phiên',
        maxLength: 150,
      })
    : primaryCheck;
  const duplicatePreviewError = primaryCheck.isDuplicate ? primaryCheck.error : '';

  // Sáng nổi bật khi đã có phiên lưu và nội dung hiện tại (prompt/ảnh) khác với bản chụp đã lưu
  const isDirty = hasSavedSession && Boolean(context.savedSnapshot) && currentSnapshot !== context.savedSnapshot;
  // Sáng nhẹ khi chưa lưu phiên nào nhưng người dùng đã nhập mô tả prompt
  const isReadyToSave = !hasSavedSession && Boolean(prompt?.trim());

  const save = async (asNew = false) => {
    const check = asNew ? saveAsNewCheck : primaryCheck;
    if (saving || disabled || context.deleting || !prompt.trim()) return;
    if (analysisDraft?.loading || analysisDraft?.error) {
      setError(analysisDraft.error || 'Đang đọc ảnh gốc Phân tích, vui lòng chờ rồi lưu lại.');
      return;
    }
    if (check.error) {
      setError(check.error);
      return;
    }
    if (context.beginSave && !context.beginSave()) return;
    const controller = new AbortController();
    pending.current = controller;
    setSaving(true);
    setError('');
    setMessage('');
    try {
      const result = await saveAiSession(
        context.projectId,
        buildSessionPayload({ name: check.cleanName, prompt, referenceImage, anatomyData, generatedGallery, analysisDraft }),
        asNew ? null : context.savedSession?.id,
        controller.signal
      );
      if (controller.signal.aborted) return;
      if (!result.id || Number(result.project_id) !== Number(context.projectId)) {
        throw new Error('Máy chủ trả về bản lưu không hợp lệ.');
      }
      setName(result.name || check.cleanName);
      context.saved(result, currentSnapshot);
      setMessage('Đã lưu phiên vào dự án. Các chỉnh sửa sau thời điểm này cần được lưu lại.');
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause.message);
    } finally {
      context.endSave?.();
      if (!controller.signal.aborted) setSaving(false);
    }
  };

  const triggerClass = [
    'ai-session-fab-pill',
    isDirty ? 'is-dirty' : isReadyToSave ? 'is-ready-save' : '',
    open ? 'is-open' : '',
  ].filter(Boolean).join(' ');

  const triggerLabel = isDirty
    ? 'Cập nhật phiên'
    : hasSavedSession
      ? 'Phiên đã lưu'
      : 'Lưu phiên AI';

  const triggerTitle = isDirty
    ? 'Nội dung phiên vừa thay đổi — bấm để cập nhật phiên đã lưu'
    : isReadyToSave
      ? 'Đã có prompt — bấm để lưu phiên AI vào dự án'
      : hasSavedSession
        ? `Đang mở phiên: ${context.savedSession.name}`
        : 'Lưu hoặc cập nhật phiên làm việc AI vào dự án';

  return (
    <div className="ai-session-anchor" ref={anchorRef}>
      <button
        type="button"
        className={triggerClass}
        aria-expanded={open}
        aria-haspopup="dialog"
        title={triggerTitle}
        onClick={() => setOpen((previous) => !previous)}
      >
        <span className="ai-session-fab-dot" aria-hidden="true" />
        <Save size={14} />
        <span>{triggerLabel}</span>
      </button>

      {open && (
        <section className="ai-session-popover" role="dialog" aria-label="Lưu phiên làm việc">
          <div className="ai-session-popover-head">
            <strong>{hasSavedSession ? `Phiên: ${context.savedSession.name}` : 'Lưu phiên làm việc AI'}</strong>
            <button
              type="button"
              className="ai-session-popover-close"
              aria-label="Đóng khung lưu phiên"
              disabled={saving}
              onClick={() => setOpen(false)}
            >
              <X size={14} />
            </button>
          </div>

          <div className="ai-session-save-row">
            <label>
              Tên bản lưu
              <input
                value={name}
                maxLength={150}
                placeholder="Ví dụ: Hiệp sĩ giáp đỏ"
                disabled={saving}
                onChange={(event) => { setName(event.target.value); setMessage(''); setError(''); }}
              />
            </label>
          </div>

          <div className="ai-session-popover-actions">
            <button
              type="button"
              className={`atelier-assets-btn-sub${isDirty || isReadyToSave ? ' ai-session-action-highlight' : ''}`}
              onClick={() => save(false)}
              disabled={saving || disabled || context.deleting || analysisDraft?.loading || Boolean(primaryCheck.error) || !prompt.trim()}
            >
              <Save size={15} />
              <span>{saving ? 'Đang lưu…' : hasSavedSession ? 'Cập nhật phiên' : 'Lưu phiên vào dự án'}</span>
            </button>

            {hasSavedSession && (
              <button
                type="button"
                className="atelier-assets-btn-sub"
                onClick={() => save(true)}
                disabled={saving || disabled || context.deleting || analysisDraft?.loading || Boolean(saveAsNewCheck.error) || !prompt.trim()}
                title={saveAsNewCheck.isDuplicate ? 'Đổi sang tên khác để lưu thành bản mới' : ''}
              >
                Lưu thành bản mới
              </button>
            )}
          </div>

          <p className="ai-session-popover-hint">
            Lưu riêng ảnh gốc Phân tích cùng số đo/màu, ảnh tham chiếu Tạo ảnh, prompt và liên kết ảnh kết quả.
          </p>
          {(error || duplicatePreviewError) && <p className="ai-session-error" role="alert">{error || duplicatePreviewError}</p>}
          {message && <p className="ai-session-success" role="status">{message}</p>}
        </section>
      )}
    </div>
  );
}
