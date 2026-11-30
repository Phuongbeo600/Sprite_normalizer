// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý trạng thái & vòng đời)
// ========================================================
import React, { useCallback, useEffect, useState } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng trạng thái model, tải xuống, kiểm tra toàn vẹn và tài nguyên hệ thống
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Download,
  FolderOpen,
  HardDrive,
  RefreshCw,
  ShieldCheck,
  Square,
  Trash2,
} from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API Model Manager)
// ========================================================
import {
  cancelModelDownload,
  deleteLocalModel,
  fetchLocalModels,
  startModelDownload,
  updateModelsStorageDir,
  verifyLocalModel,
} from './localModelsApi';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Hàm định dạng dung lượng)
// ========================================================
const STATUS_LABELS = {
  installed: 'Đã cài đặt',
  in_use: 'Đang chạy',
  downloading: 'Đang tải',
  verifying: 'Đang xác minh SHA-256',
  paused: 'Đã tạm dừng',
  not_installed: 'Chưa cài',
  error: 'Lỗi tải',
};

/** Định dạng kích thước byte sang MB hoặc GB dễ đọc. */
function formatBytes(bytes) {
  const value = Number(bytes) || 0;
  if (value >= 1024 ** 3) return `${(value / 1024 ** 3).toFixed(2)} GB`;
  if (value >= 1024 ** 2) return `${(value / 1024 ** 2).toFixed(1)} MB`;
  if (value >= 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${value} B`;
}

/**
 * Thành phần quản lý và tải các gói Model AI Local trong Tab Cài đặt.
 * Dùng chung cho cả phiên bản Web và Desktop (Single Codebase).
 *
 * @returns {React.ReactElement} Khu vực quản lý Model AI Local.
 */
export default function LocalModelsManager() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState('');
  const [storageInput, setStorageInput] = useState('');
  const [savingDir, setSavingDir] = useState(false);
  const [notice, setNotice] = useState(null);

  const loadModels = useCallback(async (syncInput = false) => {
    try {
      const payload = await fetchLocalModels();
      setData(payload);
      if (syncInput && payload?.system?.models_dir) {
        setStorageInput(payload.system.models_dir);
      }
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadModels(true);
  }, [loadModels]);

  // Tự động cập nhật tiến trình mỗi 1 giây khi có ít nhất 1 model đang tải hoặc đang xác minh
  useEffect(() => {
    if (!data?.has_active_download) return undefined;
    const timer = window.setInterval(() => {
      loadModels(false);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [data?.has_active_download, loadModels]);

  const runAction = async (modelId, actionFn, successText) => {
    setBusyId(modelId);
    setNotice(null);
    try {
      const result = await actionFn(modelId);
      await loadModels(false);
      if (result?.message) {
        setNotice({ type: result.valid === false ? 'error' : 'success', text: result.message });
      } else if (successText) {
        setNotice({ type: 'success', text: successText });
      }
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setBusyId('');
    }
  };

  const handleSaveStorageDir = async (event) => {
    event.preventDefault();
    setSavingDir(true);
    setNotice(null);
    try {
      const updated = await updateModelsStorageDir(storageInput);
      setData(updated);
      setStorageInput(updated?.system?.models_dir || storageInput);
      setNotice({
        type: 'success',
        text: 'Đã cập nhật thư mục lưu trữ model AI Local và tự động quét lại các tệp sẵn có.',
      });
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setSavingDir(false);
    }
  };

  const system = data?.system;
  const models = data?.models || [];
  const dirLocked = Boolean(data?.has_active_download || data?.any_model_in_use);

  return (
    <div className="atelier-settings-card atelier-models-section">
      <div className="atelier-models-header">
        <div>
          <h4 className="atelier-settings-card-title" style={{ margin: 0 }}>
            <HardDrive size={18} color="#c084fc" />
            <span>Quản Lý Model AI Local (Tải Theo Nhu Cầu)</span>
          </h4>
          <p className="atelier-models-subtitle">
            Các model AI chạy cục bộ không đóng gói sẵn trong bộ cài. Chưa tải model chỉ tạm ẩn tính năng phụ thuộc, các công cụ xử lý Sprite vẫn chạy bình thường.
          </p>
        </div>
        <button
          type="button"
          className="atelier-models-btn secondary"
          onClick={() => loadModels(true)}
          disabled={loading}
        >
          <RefreshCw size={14} />
          <span>Làm mới</span>
        </button>
      </div>

      {system && (
        <div className="atelier-models-resources">
          <div className="atelier-models-resource-pill">
            <Cpu size={14} color="#c084fc" />
            <span>
              RAM trống: <strong>{(system.ram_available_mb / 1024).toFixed(1)} GB</strong> / {(system.ram_total_mb / 1024).toFixed(1)} GB
            </span>
          </div>
          <div className="atelier-models-resource-pill">
            <HardDrive size={14} color="#34d399" />
            <span>
              Ổ đĩa trống: <strong>{system.disk_free_gb.toFixed(1)} GB</strong> / {system.disk_total_gb.toFixed(1)} GB
            </span>
          </div>
        </div>
      )}

      <form className="atelier-models-storage-form" onSubmit={handleSaveStorageDir}>
        <label className="atelier-models-storage-label" htmlFor="models-dir-input">
          <FolderOpen size={14} />
          <span>Thư mục lưu trữ model AI Local</span>
        </label>
        <div className="atelier-models-storage-row">
          <input
            id="models-dir-input"
            type="text"
            className="atelier-models-storage-input"
            value={storageInput}
            onChange={(e) => setStorageInput(e.target.value)}
            disabled={savingDir || dirLocked}
            placeholder="Nhập đường dẫn thư mục chứa các tệp model..."
          />
          <button
            type="submit"
            className="atelier-models-btn primary"
            disabled={savingDir || dirLocked || !storageInput.trim()}
          >
            {savingDir ? 'Đang lưu...' : 'Lưu thư mục'}
          </button>
        </div>
        {dirLocked && (
          <span className="atelier-models-hint">
            Đang có model hoạt động hoặc đang tải xuống — tạm khóa đổi thư mục lưu trữ.
          </span>
        )}
      </form>

      {notice && (
        <div className={`atelier-models-notice ${notice.type}`}>
          {notice.type === 'error' ? <AlertTriangle size={15} /> : <CheckCircle2 size={15} />}
          <span>{notice.text}</span>
        </div>
      )}

      {loading && !data ? (
        <p className="atelier-models-subtitle">Đang quét danh sách model AI Local...</p>
      ) : (
        <div className="atelier-models-list">
          {models.map((item) => {
            const isWorking = item.status === 'downloading' || item.status === 'verifying';
            const isBusy = busyId === item.id;
            return (
              <div key={item.id} className="atelier-model-item">
                <div className="atelier-model-top">
                  <div>
                    <div className="atelier-model-group">{item.group_label}</div>
                    <h5 className="atelier-model-name">{item.display_name}</h5>
                  </div>
                  <span className={`atelier-model-badge status-${item.status}`}>
                    {STATUS_LABELS[item.status] || item.status}
                  </span>
                </div>

                <p className="atelier-model-desc">{item.description}</p>
                <div className="atelier-model-meta">
                  <span>Dung lượng: <strong>{formatBytes(item.installed ? item.installed_size_bytes : item.size_bytes)}</strong></span>
                  <span>RAM khuyến nghị: <strong>{(item.min_ram_mb / 1024).toFixed(1)} GB</strong></span>
                  <span>Phụ thuộc: {item.feature_dependency}</span>
                </div>

                {item.installed_path && (
                  <div className="atelier-model-path" title={item.installed_path}>
                    Tệp cục bộ: <code>{item.installed_path}</code>
                  </div>
                )}

                {(isWorking || item.can_resume) && (
                  <div className="atelier-model-progress-wrap">
                    <div className="atelier-model-progress-track">
                      <div className="atelier-model-progress-fill" style={{ width: `${item.percent}%` }} />
                    </div>
                    <div className="atelier-model-progress-text">
                      <span>
                        {formatBytes(item.downloaded_bytes)} / {formatBytes(item.total_bytes)} ({item.percent}%)
                      </span>
                      {item.status === 'downloading' && item.speed_mbps > 0 && (
                        <span>{item.speed_mbps} MB/s</span>
                      )}
                    </div>
                  </div>
                )}

                {item.warnings?.length > 0 && (
                  <div className="atelier-model-warnings">
                    {item.warnings.map((warn, idx) => (
                      <div key={idx} className="atelier-model-warning-line">
                        <AlertTriangle size={13} />
                        <span>{warn}</span>
                      </div>
                    ))}
                  </div>
                )}

                {item.error && (
                  <div className="atelier-model-error-line">
                    <AlertTriangle size={13} />
                    <span>{item.error}</span>
                  </div>
                )}

                <div className="atelier-model-actions">
                  {!item.installed && !isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn primary"
                      disabled={isBusy}
                      onClick={() => runAction(item.id, startModelDownload, `Đã bắt đầu tải ${item.display_name}.`)}
                    >
                      <Download size={14} />
                      <span>{item.can_resume ? 'Tiếp tục tải' : 'Tải xuống'}</span>
                    </button>
                  )}

                  {isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn warning"
                      disabled={isBusy}
                      onClick={() => runAction(item.id, cancelModelDownload, 'Đã tạm dừng tải xuống (có thể tiếp tục sau).')}
                    >
                      <Square size={14} />
                      <span>Hủy tải</span>
                    </button>
                  )}

                  {item.installed && !isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn secondary"
                      disabled={isBusy}
                      onClick={() => runAction(item.id, verifyLocalModel)}
                    >
                      <ShieldCheck size={14} />
                      <span>Kiểm tra toàn vẹn</span>
                    </button>
                  )}

                  {(item.installed || item.can_resume) && !isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn danger"
                      disabled={isBusy || item.in_use}
                      title={item.in_use ? 'Không thể xóa model đang được sử dụng.' : 'Xóa tệp model khỏi ổ đĩa'}
                      onClick={() => {
                        if (window.confirm(`Xóa tệp model "${item.display_name}" khỏi ổ đĩa?`)) {
                          runAction(item.id, deleteLocalModel, `Đã xóa ${item.display_name}.`);
                        }
                      }}
                    >
                      <Trash2 size={14} />
                      <span>{item.in_use ? 'Đang sử dụng' : 'Xóa'}</span>
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
