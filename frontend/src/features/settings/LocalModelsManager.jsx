// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý trạng thái & vòng đời)
// ========================================================
import React, { useCallback, useEffect, useMemo, useState } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng trạng thái gói AI, tải xuống, kiểm tra toàn vẹn và tài nguyên hệ thống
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
  Wrench,
} from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API Model Manager)
// ========================================================
import {
  cancelPackDownload,
  deleteAiPack,
  fetchLocalModels,
  startPackDownload,
  updateModelsStorageDir,
  verifyLocalModel,
} from './localModelsApi';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Hàm định dạng dung lượng)
// ========================================================
const STATUS_LABELS = {
  installed: 'Sẵn sàng',
  in_use: 'Đang chạy',
  downloading: 'Đang tải',
  verifying: 'Đang xác minh',
  paused: 'Đã tạm dừng',
  not_installed: 'Chưa cài đặt',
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
 * Giao diện Quản lý & Tải các gói AI Local theo chức năng trong Tab Cài đặt.
 * Thiết kế tối giản theo 3 gói chức năng (Chatbot RAG, Prompt Enhancer, Dịch thuật Offline),
 * tự động xử lý runtime llama.cpp và các tệp phụ thuộc chỉ bằng một nút bấm.
 *
 * @returns {React.ReactElement} Khu vực quản lý AI Local.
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

  // Tự động cập nhật tiến trình mỗi 1 giây khi đang có gói hoặc runtime tải nền
  useEffect(() => {
    if (!data?.has_active_download) return undefined;
    const timer = window.setInterval(() => {
      loadModels(false);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [data?.has_active_download, loadModels]);

  const modelsById = useMemo(() => {
    const map = {};
    for (const item of data?.models || []) {
      map[item.id] = item;
    }
    return map;
  }, [data?.models]);

  const runPackAction = async (packId, actionFn, successText) => {
    setBusyId(packId);
    setNotice(null);
    try {
      const payload = await actionFn(packId);
      if (payload?.packs) {
        setData(payload);
      } else {
        await loadModels(false);
      }
      if (successText) {
        setNotice({ type: 'success', text: successText });
      }
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setBusyId('');
    }
  };

  const handleVerifyPack = async (pack) => {
    setBusyId(pack.id);
    setNotice(null);
    try {
      const results = [];
      for (const mid of pack.model_ids) {
        if (modelsById[mid]?.installed) {
          results.push(await verifyLocalModel(mid));
        }
      }
      const failed = results.find((r) => r.valid === false);
      if (failed) {
        setNotice({ type: 'error', text: failed.message });
      } else {
        setNotice({ type: 'success', text: `Gói "${pack.title}" hợp lệ và nguyên vẹn 100%.` });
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
        text: 'Đã cập nhật thư mục lưu trữ và tự động nhận diện các model sẵn có.',
      });
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setSavingDir(false);
    }
  };

  const system = data?.system;
  const runtime = data?.runtime;
  const packs = data?.packs || [];
  const dirLocked = Boolean(data?.has_active_download || data?.any_model_in_use);

  return (
    <div className="atelier-settings-card atelier-models-section">
      <div className="atelier-models-header">
        <div>
          <h4 className="atelier-settings-card-title" style={{ margin: 0 }}>
            <HardDrive size={18} color="#c084fc" />
            <span>Quản Lý Gói AI Local (Tải Theo Nhu Cầu)</span>
          </h4>
          <p className="atelier-models-subtitle">
            Chọn gói AI bạn cần để tải trực tiếp về máy. Hệ thống tự động cài runtime và kiểm tra tính toàn vẹn, các công cụ xử lý ảnh khác luôn hoạt động độc lập.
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
              Ổ đĩa trống: <strong>{system.disk_free_gb.toFixed(1)} GB</strong>
            </span>
          </div>
          {runtime && (
            <div className="atelier-models-resource-pill">
              <Wrench size={14} color={runtime.installed ? '#34d399' : '#fbbf24'} />
              <span>
                Runtime AI Local:{' '}
                <strong>
                  {runtime.installed
                    ? 'Đã sẵn sàng'
                    : runtime.status === 'downloading'
                      ? `Đang tự cài (${runtime.percent}%)`
                      : 'Tự động cài khi tải gói'}
                </strong>
              </span>
            </div>
          )}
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
            placeholder="Nhập đường dẫn thư mục chứa model..."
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
            Đang có gói AI hoạt động hoặc đang tải xuống — tạm khóa đổi thư mục lưu trữ.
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
        <p className="atelier-models-subtitle">Đang quét trạng thái các gói AI Local...</p>
      ) : (
        <div className="atelier-models-list">
          {packs.map((pack) => {
            const isWorking = pack.status === 'downloading' || pack.status === 'verifying';
            const isBusy = busyId === pack.id;
            const memberModels = pack.model_ids.map((id) => modelsById[id]).filter(Boolean);
            return (
              <div key={pack.id} className="atelier-model-item">
                <div className="atelier-model-top">
                  <div>
                    <h5 className="atelier-model-name">{pack.title}</h5>
                  </div>
                  <span className={`atelier-model-badge status-${pack.status}`}>
                    {STATUS_LABELS[pack.status] || pack.status}
                  </span>
                </div>

                <p className="atelier-model-desc">{pack.description}</p>

                <div className="atelier-model-meta">
                  <span>Dung lượng: <strong>{formatBytes(pack.size_bytes)}</strong></span>
                  <span>RAM khuyến nghị: <strong>{(pack.min_ram_mb / 1024).toFixed(1)} GB</strong></span>
                  {pack.requires_runtime && !pack.runtime_ready && (
                    <span>Tự động tải kèm runtime llama-server</span>
                  )}
                </div>

                {(isWorking || pack.can_resume) && (
                  <div className="atelier-model-progress-wrap">
                    <div className="atelier-model-progress-track">
                      <div className="atelier-model-progress-fill" style={{ width: `${pack.percent}%` }} />
                    </div>
                    <div className="atelier-model-progress-text">
                      <span>
                        {pack.status === 'verifying'
                          ? 'Đang kiểm tra tính toàn vẹn SHA-256...'
                          : `${formatBytes(pack.downloaded_bytes)} / ${formatBytes(pack.total_bytes)} (${pack.percent}%)`}
                      </span>
                      {pack.status === 'downloading' && pack.speed_mbps > 0 && (
                        <span>{pack.speed_mbps} MB/s</span>
                      )}
                    </div>
                  </div>
                )}

                {pack.warnings?.length > 0 && (
                  <div className="atelier-model-warnings">
                    {pack.warnings.map((warn, idx) => (
                      <div key={idx} className="atelier-model-warning-line">
                        <AlertTriangle size={13} />
                        <span>{warn}</span>
                      </div>
                    ))}
                  </div>
                )}

                {pack.error && (
                  <div className="atelier-model-error-line">
                    <AlertTriangle size={13} />
                    <span>{pack.error}</span>
                  </div>
                )}

                <div className="atelier-model-actions">
                  {!pack.installed && !isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn primary"
                      disabled={isBusy}
                      onClick={() => runPackAction(pack.id, startPackDownload, `Đã bắt đầu tải gói "${pack.title}".`)}
                    >
                      <Download size={14} />
                      <span>{pack.can_resume ? 'Tiếp tục tải' : 'Tải gói'}</span>
                    </button>
                  )}

                  {isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn warning"
                      disabled={isBusy}
                      onClick={() => runPackAction(pack.id, cancelPackDownload, 'Đã tạm dừng tải xuống (có thể tiếp tục sau).')}
                    >
                      <Square size={14} />
                      <span>Hủy tải</span>
                    </button>
                  )}

                  {pack.models_installed && !isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn secondary"
                      disabled={isBusy}
                      onClick={() => handleVerifyPack(pack)}
                    >
                      <ShieldCheck size={14} />
                      <span>Kiểm tra toàn vẹn</span>
                    </button>
                  )}

                  {(pack.models_installed || pack.can_resume) && !isWorking && (
                    <button
                      type="button"
                      className="atelier-models-btn danger"
                      disabled={isBusy || pack.in_use}
                      title={pack.in_use ? 'Không thể xóa khi gói AI đang được sử dụng.' : 'Xóa các tệp model của gói này'}
                      onClick={() => {
                        if (window.confirm(`Xóa toàn bộ tệp model của gói "${pack.title}" khỏi ổ đĩa?`)) {
                          runPackAction(pack.id, deleteAiPack, `Đã xóa gói "${pack.title}".`);
                        }
                      }}
                    >
                      <Trash2 size={14} />
                      <span>{pack.in_use ? 'Đang sử dụng' : 'Xóa gói'}</span>
                    </button>
                  )}
                </div>

                {memberModels.length > 0 && (
                  <details className="atelier-model-details">
                    <summary>Chi tiết thành phần ({memberModels.length} model)</summary>
                    <div className="atelier-model-details-list">
                      {memberModels.map((m) => (
                        <div key={m.id} className="atelier-model-detail-row">
                          <span>{m.display_name} ({formatBytes(m.size_bytes)})</span>
                          <span className={`atelier-model-detail-state ${m.installed ? 'ok' : ''}`}>
                            {m.installed ? 'Đã cài' : STATUS_LABELS[m.status] || 'Chưa cài'}
                          </span>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
