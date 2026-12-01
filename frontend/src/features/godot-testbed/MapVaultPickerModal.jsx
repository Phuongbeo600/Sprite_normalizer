// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý component & trạng thái)
// ========================================================
import React, { useEffect, useState } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng bản đồ, kho lưu trữ, tải và đóng hộp thoại
import { Archive, FolderOpen, LoaderCircle, Map as MapIcon, X } from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API Kho Map)
// ========================================================
// loadTestbedMap: Tải bản đồ nền đã lưu trong Kho Map (bảng testbed_maps) của dự án
import { loadTestbedMap } from './testbedApi';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
// ========================================================
// Kế thừa các lớp modal Atelier từ godot-atelier.css

/**
 * Hộp thoại chọn bản đồ nền từ Kho Map của dự án (`testbed_maps`);
 * hiển thị thông báo rõ ràng nếu kho hiện chưa có bản đồ nào.
 *
 * @param {Object} props Thuộc tính điều khiển modal và callback nạp map.
 * @returns {React.ReactElement|null} Giao diện hộp thoại chọn map từ kho.
 */
export default function MapVaultPickerModal({ isOpen, onClose, projectId, onSelectMap }) {
  const [loading, setLoading] = useState(false);
  const [mapRecord, setMapRecord] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen || !projectId) return undefined;
    let cancelled = false;
    setLoading(true);
    setError('');
    setMapRecord(null);

    loadTestbedMap(projectId)
      .then(async (res) => {
        if (!res.ok) {
          const err = await res.json().catch(() => null);
          throw new Error(err?.detail || 'Không thể kiểm tra Kho Map của dự án.');
        }
        return res.json();
      })
      .then((data) => {
        if (cancelled) return;
        if (data && data.status === 'success' && data.map_image_base64) {
          setMapRecord(data);
        } else {
          setMapRecord(null);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Lỗi khi tải bản đồ từ Kho.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, projectId]);

  if (!isOpen) return null;

  return (
    <div className="atelier-godot-modal-overlay" onClick={onClose}>
      <div
        className="atelier-godot-modal-box"
        style={{ maxWidth: '580px', padding: 0, gap: 0, overflow: 'hidden' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          className="atelier-godot-modal-header"
          style={{ padding: '16px 20px', background: 'var(--atl-amethyst-soft)' }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <Archive size={18} color="#c084fc" />
            <div>
              <h3 style={{ margin: 0, fontSize: '0.98rem', fontWeight: 700, color: 'var(--atl-text-pure)' }}>
                Nhập Map nền từ Kho
              </h3>
              <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--atl-text-secondary)' }}>
                Bản đồ nền đã lưu trong Kho Tài Nguyên của dự án hiện tại
              </p>
            </div>
          </div>
          <button type="button" className="atelier-godot-btn-sub" onClick={onClose} aria-label="Đóng">
            <X size={16} />
          </button>
        </div>

        <div style={{ padding: '18px 20px' }}>
          {loading ? (
            <div style={{ textAlign: 'center', padding: '32px 16px', color: 'var(--atl-text-secondary)' }}>
              <LoaderCircle size={26} className="atelier-ws-spinner-icon" style={{ margin: '0 auto 10px' }} />
              <div style={{ fontSize: '0.84rem' }}>Đang kiểm tra bản đồ trong Kho…</div>
            </div>
          ) : error ? (
            <div
              style={{
                padding: '10px 14px',
                borderRadius: '8px',
                border: '1px solid var(--atl-rose)',
                background: 'rgba(244, 63, 94, 0.14)',
                color: '#fecdd3',
                fontSize: '0.8rem',
              }}
              role="alert"
            >
              {error}
            </div>
          ) : !mapRecord ? (
            <div style={{ textAlign: 'center', padding: '36px 16px', color: 'var(--atl-text-secondary)' }}>
              <FolderOpen size={36} style={{ margin: '0 auto 10px', opacity: 0.65 }} />
              <div style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--atl-text-pure)' }}>
                Kho hiện không có bản đồ nền nào
              </div>
              <p style={{ fontSize: '0.78rem', color: 'var(--atl-text-secondary)', margin: '6px 0 0' }}>
                Bạn có thể chọn <strong>Nhập từ máy</strong> để tải ảnh map lên sân khấu rồi bấm <strong>Lưu Map</strong> để lưu vào kho.
              </p>
            </div>
          ) : (
            <div className="atelier-godot-vault-card" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
              <div
                style={{
                  width: '100%',
                  height: '200px',
                  borderRadius: '8px',
                  background: 'var(--atl-void)',
                  border: '1px solid var(--atl-border-subtle)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  overflow: 'hidden',
                }}
              >
                <img
                  src={mapRecord.map_image_base64}
                  alt={mapRecord.name}
                  style={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain' }}
                />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px', flexWrap: 'wrap' }}>
                <div>
                  <div style={{ fontSize: '0.88rem', fontWeight: 700, color: 'var(--atl-text-pure)' }}>
                    {mapRecord.name}
                  </div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--atl-text-secondary)', marginTop: '3px' }}>
                    Độ cao mặt đất (ground_y): {mapRecord.ground_y} px
                  </div>
                </div>

                <button
                  type="button"
                  className="atelier-godot-btn-sub"
                  onClick={() => {
                    onSelectMap(mapRecord);
                    onClose();
                  }}
                  style={{
                    borderColor: 'var(--atl-border-hover)',
                    background: 'var(--atl-amethyst-soft)',
                    color: 'var(--atl-text-pure)',
                  }}
                >
                  <MapIcon size={14} />
                  <span>Nạp Map từ kho</span>
                </button>
              </div>
            </div>
          )}
        </div>

        <div
          style={{
            padding: '12px 20px',
            borderTop: '1px solid var(--atl-border-subtle)',
            display: 'flex',
            justifyContent: 'flex-end',
            background: 'var(--atl-bg-panel)',
          }}
        >
          <button type="button" className="atelier-godot-btn-sub" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}
