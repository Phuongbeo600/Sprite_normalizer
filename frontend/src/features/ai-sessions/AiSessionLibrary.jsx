// 1. THƯ VIỆN NỀN TẢNG (Tải theo dự án và huỷ khi chuyển màn hình)
import React, { useEffect, useRef, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Biểu tượng)
import { FolderOpen, RefreshCw, Trash2 } from 'lucide-react';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API mới, trình bày phân tích và tài nguyên ảnh đã có)
import { readAiSession } from './aiSessionApi.js';
import { useAiSession } from './AiSessionContext.jsx';
import AiSessionAnalysisView from './AiSessionAnalysisView.jsx';
import ProtectedAssetImage from '../project-assets/ProtectedAssetImage.jsx';
import AssetDetailModal from '../project-assets/AssetDetailModal.jsx';
import { formatDate } from '../project-assets/formatAssets.js';
// 4. ĐỊNH DẠNG GIAO DIỆN
import './ai-sessions.css';

export default function AiSessionLibrary({ onShowSprite }) {
  const context = useAiSession();
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');
  const detailRequest = useRef(null);
  const [deleteError, setDeleteError] = useState('');
  useEffect(() => () => detailRequest.current?.abort(), []);
  useEffect(() => { setDetail(null); setDetailError(''); setDeleteError(''); }, [context?.projectId]);

  const showDetail = async (id) => {
    detailRequest.current?.abort();
    const controller = new AbortController(); detailRequest.current = controller;
    setDetailError(''); setDetailLoading(true);
    try {
      const data = await readAiSession(context.projectId, id, controller.signal);
      if (!controller.signal.aborted) {
        if (Number(data.project_id) !== Number(context.projectId)) throw new Error('Phiên không thuộc dự án đang mở.');
        setDetail(data);
      }
    } catch (cause) { if (!controller.signal.aborted) setDetailError(cause.message); }
    finally { if (!controller.signal.aborted) setDetailLoading(false); }
  };
  if (!context) return null;
  const items = context.sessions || [];
  const loading = Boolean(context.sessionsLoading || detailLoading || context.deleting);
  const error = detailError || context.sessionsError || '';
  const removeDetail = async () => {
    if (!detail || context.opening || context.deleting || context.savingSession) return;
    if (!window.confirm(`Xoá phiên “${detail.name}”? Ảnh gốc và ảnh kết quả trong kho vẫn được giữ nguyên.`)) return;
    setDeleteError('');
    try {
      if (await context.removeSession(detail.id)) setDetail(null);
    } catch (cause) { setDeleteError(cause.message); }
  };

  return (
    <section className="ai-session-library">
      <div className="ai-session-toolbar">
        <h3>Phiên làm việc AI</h3>
        <button type="button" className="atelier-assets-btn-sub" disabled={loading} onClick={() => context.reloadSessions()}>
          <RefreshCw size={14} />Tải lại
        </button>
      </div>
      {error && <p role="alert" className="ai-session-error">{error}</p>}
      {loading && <p role="status">Đang tải bản lưu…</p>}
      {!loading && !error && !items.length && <p>Chưa có phiên nào. Vào Tạo ảnh, nhập tên rồi bấm “Lưu phiên AI”.</p>}
      <div className="ai-session-cards">
        {items.map((item) => (
          <button type="button" className="ai-session-card" key={item.id} disabled={loading} onClick={() => showDetail(item.id)}>
            <strong>{item.name}</strong>
            <span>{formatDate(item.updated_at || item.created_at)}</span>
            <span>Xem chi tiết</span>
          </button>
        ))}
      </div>

      {detail && (
        <AssetDetailModal onClose={() => { if (!context.opening && !context.deleting) { setDetail(null); setDeleteError(''); } }} boxStyle={{ maxWidth: '880px' }}>
          <div className="ai-session-detail-header">
            <div>
              <h2>{detail.name}</h2>
              {(detail.updated_at || detail.created_at) && (
                <span className="ai-session-detail-time">Cập nhật: {formatDate(detail.updated_at || detail.created_at)}</span>
              )}
            </div>
            <button type="button" className="atelier-assets-btn-sub" disabled={context.opening || context.deleting} onClick={() => { setDetail(null); setDeleteError(''); }}>
              Đóng
            </button>
          </div>

          <div className="ai-session-detail-hero">
            <div className="ai-session-ref-box">
              <span className="ai-session-section-label">Ảnh tham chiếu Tạo ảnh</span>
              {detail.reference_sprite_id ? (
                <ProtectedAssetImage
                  src={`/api/sprites/${detail.reference_sprite_id}/raw?project_id=${context.projectId}`}
                  alt="Ảnh tham chiếu đã lưu"
                  className="ai-session-reference"
                />
              ) : (
                <p className="ai-session-muted">Không còn ảnh tham chiếu trong kho.</p>
              )}
            </div>

            <div className="ai-session-prompt-box">
              <span className="ai-session-section-label">Nội dung prompt đã lưu</span>
              <div className="ai-session-prompt">{detail.prompt || 'Chưa có nội dung'}</div>
            </div>
          </div>

          <div className="ai-session-detail-section">
            <h3 className="ai-session-section-heading">Ảnh gốc Phân tích và số đo/màu</h3>
            {detail.analysis_snapshot != null ? <>
              {detail.analysis_sprite_id ? <ProtectedAssetImage
                src={`/api/sprites/${detail.analysis_sprite_id}/raw?project_id=${context.projectId}`}
                alt="Ảnh gốc đã nạp ở Phân tích" className="ai-session-reference" />
                : <p className="ai-session-muted">Chưa có hoặc không còn ảnh gốc Phân tích trong kho.</p>}
              <AiSessionAnalysisView analysisData={detail.analysis_snapshot} />
            </> : <p className="ai-session-muted">Phiên cũ chưa lưu riêng ảnh Phân tích; mở lại vẫn dùng ảnh tham chiếu như trước.</p>}
          </div>

          <div className="ai-session-detail-section">
            <h3 className="ai-session-section-heading">Số đo/màu đã chuyển sang Tạo ảnh</h3>
            <AiSessionAnalysisView analysisData={detail.analysis_data} />
          </div>

          <div className="ai-session-detail-section">
            <h3 className="ai-session-section-heading">Ảnh kết quả trong kho sprite</h3>
            {!detail.outputs?.length && <p className="ai-session-muted">Phiên này chưa liên kết ảnh kết quả.</p>}
            <div className="ai-session-output-links">
              {(detail.outputs || []).map((output) => (
                <button
                  type="button"
                  className="atelier-assets-btn-sub"
                  key={output.id}
                  disabled={context.opening || (!output.has_raw && !output.has_processed)}
                  onClick={() => { setDetail(null); onShowSprite(output.id); }}
                >
                  <FolderOpen size={14} />
                  {output.name || `Ảnh #${output.id}`}
                  {!output.has_raw && !output.has_processed ? ' — Không còn trong kho' : ''}
                </button>
              ))}
            </div>
          </div>

          {context.restoreError && <p role="alert" className="ai-session-error">{context.restoreError}</p>}
          {deleteError && <p role="alert" className="ai-session-error">{deleteError}</p>}

          <div className="ai-session-detail-footer">
            <button
              type="button"
              className="atelier-assets-btn-sub primary-link"
              disabled={context.opening || context.deleting || context.savingSession}
              onClick={async () => { if (await context.openSession(detail)) setDetail(null); }}
            >
              {context.opening ? 'Đang mở lại…' : 'Mở lại để chỉnh sửa'}
            </button>
            <button type="button" className="atelier-assets-btn-sub" disabled={context.opening || context.deleting || context.savingSession} onClick={removeDetail}>
              <Trash2 size={14} />{context.deleting ? 'Đang xoá…' : 'Xoá phiên'}
            </button>
          </div>
        </AssetDetailModal>
      )}
    </section>
  );
}
