// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT
// ========================================================
import React from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng làm mới, bật/tắt model và cập nhật chỉ mục
import { Database, Play, RefreshCw, Square } from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
// ========================================================
// (Dữ liệu slot, RAM và handler điều khiển do OfflineChatWidget truyền xuống)

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & CẤU HÌNH
// ========================================================
const STATUS_LABELS = {
  unloaded: 'Chưa khởi động',
  loading: 'Đang tải',
  ready: 'Sẵn sàng',
  error: 'Lỗi',
};

/** Hiển thị nhãn trạng thái gọn cho một slot mô hình AI Local. */
export function OfflineModelStatusPill({ slot }) {
  const code = slot?.status || 'unloaded';
  const cls =
    code === 'ready'
      ? 'is-ready'
      : code === 'loading'
        ? 'is-loading'
        : code === 'error'
          ? 'is-error'
          : '';
  return <span className={`atelier-offline-pill ${cls}`}>{STATUS_LABELS[code] || 'Chưa khởi động'}</span>;
}

/**
 * Ngăn kéo thông số Trợ lý AI:
 * - Chế độ Local: hiển thị Qwen3.5-4B, BGE-M3, RAM khả dụng và điều khiển bật/tắt model.
 * - Chế độ Online: ẩn toàn bộ phần Local, hiển thị trạng thái API Groq/Cloudflare và đồng bộ kho tri thức.
 *
 * @param {Object} props Thông số runtime/online và callback điều khiển.
 * @returns {React.ReactElement} Bảng thông số Trợ lý AI trong widget.
 */
export default function OfflineInspectorDrawer({
  aiMode = 'local',
  onlineApi = null,
  effectiveQwenSlot,
  qwenSlot,
  bgeSlot,
  knowledge,
  memory,
  isKnowledgeEmpty,
  modelActionBusy,
  isStreaming,
  reindexing,
  onRefreshStatus,
  onStartModel,
  onStopModel,
  onReindex,
}) {
  if (aiMode === 'online') {
    const groqReady = Boolean(onlineApi?.groq_configured);
    const cfReady = Boolean(onlineApi?.cloudflare_configured);
    const kbSynced = Boolean(knowledge && knowledge.index_exists && !knowledge.needs_sync);

    return (
      <section className="atelier-offline-drawer" aria-label="Bảng thông số AI Online">
        <div className="atelier-offline-status-grid">
          <div className="atelier-offline-status-card">
            <div className="atelier-offline-status-top">
              <span>LLM (Groq)</span>
              <span className={`atelier-offline-pill ${groqReady ? 'is-ready' : 'is-error'}`}>
                {groqReady ? 'Sẵn sàng' : 'Thiếu API Key'}
              </span>
            </div>
            <div className="atelier-offline-status-meta">
              {onlineApi?.groq_model || 'openai/gpt-oss-120b'}
            </div>
          </div>

          <div className="atelier-offline-status-card">
            <div className="atelier-offline-status-top">
              <span>Embedding (Cloudflare)</span>
              <span className={`atelier-offline-pill ${cfReady ? 'is-ready' : 'is-error'}`}>
                {cfReady ? 'Sẵn sàng' : 'Chưa cấu hình'}
              </span>
            </div>
            <div className="atelier-offline-status-meta">
              {onlineApi?.cloudflare_model || '@cf/baai/bge-m3'}
            </div>
          </div>

          <div className="atelier-offline-status-card">
            <div className="atelier-offline-status-top">
              <span>Kho tri thức</span>
              <span className={`atelier-offline-pill ${isKnowledgeEmpty ? 'is-error' : (kbSynced ? 'is-ready' : 'is-loading')}`}>
                {isKnowledgeEmpty ? 'Trống' : (kbSynced ? 'Đã đồng bộ' : 'Cần đồng bộ')}
              </span>
            </div>
            <div className="atelier-offline-status-meta">
              {knowledge ? `${knowledge.doc_count} tệp · ${knowledge.chunk_count} đoạn` : 'Đang đọc kho tri thức...'}
            </div>
          </div>
        </div>

        <div className="atelier-offline-drawer-actions">
          <button
            type="button"
            className="atelier-offline-btn"
            onClick={onRefreshStatus}
            disabled={isStreaming}
          >
            <RefreshCw size={13} /> Làm mới
          </button>
          <button
            type="button"
            className="atelier-offline-btn is-primary"
            onClick={onReindex}
            disabled={reindexing || isStreaming}
          >
            <Database size={13} /> {reindexing ? 'Đang đồng bộ chỉ mục...' : 'Cập nhật chỉ mục'}
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="atelier-offline-drawer" aria-label="Bảng thông số AI Local">
      <div className="atelier-offline-status-grid">
        <div className="atelier-offline-status-card">
          <div className="atelier-offline-status-top">
            <span>Qwen3.5-4B</span>
            <OfflineModelStatusPill slot={effectiveQwenSlot} />
          </div>
          <div className="atelier-offline-status-meta">
            {qwenSlot.rss_mb ? `${qwenSlot.rss_mb} MB RAM` : 'Q4_K_M · Tự nạp khi gửi câu hỏi'}
          </div>
        </div>

        <div className="atelier-offline-status-card">
          <div className="atelier-offline-status-top">
            <span>BGE-M3</span>
            <OfflineModelStatusPill slot={bgeSlot} />
          </div>
          <div className="atelier-offline-status-meta">
            {bgeSlot.rss_mb ? `${bgeSlot.rss_mb} MB RAM` : 'Tự nạp khi tìm kiếm/index'}
          </div>
        </div>

        <div className="atelier-offline-status-card">
          <div className="atelier-offline-status-top">
            <span>RAM</span>
            <span className="atelier-offline-pill is-ready">
              {memory ? `${memory.used_percent}%` : '...'}
            </span>
          </div>
          <div className="atelier-offline-status-meta">
            {memory
              ? `RAM trống: ${memory.available_mb} / ${memory.total_mb} MB`
              : 'Đang đọc thông số RAM...'}
          </div>
        </div>
      </div>

      <div className="atelier-offline-drawer-actions">
        <button
          type="button"
          className="atelier-offline-btn"
          onClick={onRefreshStatus}
          disabled={Boolean(modelActionBusy) || isStreaming}
        >
          <RefreshCw size={13} /> Làm mới
        </button>
        {qwenSlot.running ? (
          <button
            type="button"
            className="atelier-offline-btn is-danger"
            onClick={onStopModel}
            disabled={Boolean(modelActionBusy) || isStreaming}
          >
            <Square size={13} /> {modelActionBusy === 'stopping' ? 'Đang tắt...' : 'Giải phóng RAM'}
          </button>
        ) : (
          <button
            type="button"
            className="atelier-offline-btn is-primary"
            onClick={onStartModel}
            disabled={Boolean(modelActionBusy) || isStreaming}
          >
            <Play size={13} /> {modelActionBusy === 'starting' ? 'Đang nạp...' : 'Khởi động Qwen3.5-4B'}
          </button>
        )}
        <button
          type="button"
          className="atelier-offline-btn"
          onClick={onReindex}
          disabled={reindexing || isStreaming}
        >
          <Database size={13} /> {reindexing ? 'Đang lập chỉ mục...' : 'Cập nhật chỉ mục'}
        </button>
      </div>
    </section>
  );
}
