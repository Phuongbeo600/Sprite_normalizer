// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý component & trạng thái)
// ========================================================
import React, { useState, useEffect } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng kho ảnh AI, kho ảnh Sheet, tìm kiếm và đóng hộp thoại
import {
  AlertTriangle,
  Archive,
  FolderOpen,
  Gamepad2,
  Layers,
  LoaderCircle,
  Search,
  Sparkles,
  X,
} from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Components & API Kho Tài Nguyên)
// ========================================================
// ProtectedAssetImage: Tải ảnh xem trước an toàn với JWT header
import ProtectedAssetImage from '../project-assets/ProtectedAssetImage';
// Đường dẫn ảnh xem trước dùng chung từ Kho Tài Nguyên
import { spriteImageUrl, workspaceSheetFrameImageUrl } from '../project-assets/assetRequests';
// Tải danh sách, kiểm tra tương thích và nạp tài nguyên từ 2 nguồn hợp lệ
import {
  loadAiVaultSprites,
  loadSheetVaultPacks,
  loadAiVaultAsset,
  loadSheetVaultAsset,
  parseVaultMetadata,
  validateSheetPackForGodot,
} from './vaultPickerApi';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
// ========================================================
// Kế thừa các lớp modal Atelier từ godot-atelier.css

/**
 * Hộp thoại chọn tài nguyên vào phòng Thử nghiệm Godot 4 từ 2 nguồn duy nhất:
 * 1. Kho Ảnh Tạo AI (`project_sprites`): cho chọn ảnh gốc hoặc ảnh đã xử lý nếu phiên bản tồn tại.
 * 2. Kho Ảnh Sheet (`workspace_sheet_packs`): nhập trực tiếp các frame cắt rời theo đúng thứ tự (5 hoặc 15 frame).
 *
 * @param {Object} props Thuộc tính điều khiển modal và callback nạp nhân vật.
 * @returns {React.ReactElement|null} Giao diện hộp thoại chọn tài nguyên.
 */
export default function VaultAssetPickerModal({
  isOpen,
  onClose,
  projectId,
  targetChar = null,
  onSelectAsset,
}) {
  const [sourceTab, setSourceTab] = useState('ai');
  const [aiSprites, setAiSprites] = useState([]);
  const [sheetPacks, setSheetPacks] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [loadingKey, setLoadingKey] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen || !projectId) return undefined;
    let cancelled = false;
    setLoading(true);
    setError('');

    Promise.all([loadAiVaultSprites(projectId), loadSheetVaultPacks(projectId)])
      .then(([aiItems, packItems]) => {
        if (cancelled) return;
        setAiSprites(aiItems);
        setSheetPacks(packItems);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Lỗi khi tải dữ liệu từ Kho tài nguyên.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, projectId]);

  if (!isOpen) return null;

  const query = searchTerm.trim().toLowerCase();
  const filteredAi = aiSprites.filter((item) => {
    if (!query) return true;
    return `${item.name || ''} ${item.folder_name || ''}`.toLowerCase().includes(query);
  });
  const filteredPacks = sheetPacks.filter((pack) => {
    if (!query) return true;
    return `${pack.name || ''} ${pack.folder_name || ''}`.toLowerCase().includes(query);
  });

  const handlePickAi = async (sprite, variant) => {
    if (loadingKey) return;
    setLoadingKey(`ai-${sprite.id}-${variant}`);
    setError('');
    try {
      const assetData = await loadAiVaultAsset(sprite, variant, projectId);
      onSelectAsset(assetData);
      onClose();
    } catch (err) {
      setError(err.message || 'Không thể nạp ảnh từ Kho Ảnh Tạo AI.');
    } finally {
      setLoadingKey('');
    }
  };

  const handlePickSheetPack = async (pack) => {
    if (loadingKey) return;
    const preCheck = validateSheetPackForGodot(pack);
    if (!preCheck.valid) {
      setError(preCheck.reason);
      return;
    }
    setLoadingKey(`sheet-${pack.id}`);
    setError('');
    try {
      const assetData = await loadSheetVaultAsset(pack, projectId);
      onSelectAsset(assetData);
      onClose();
    } catch (err) {
      setError(err.message || 'Không thể nạp bộ frame từ Kho Ảnh Sheet.');
    } finally {
      setLoadingKey('');
    }
  };

  const activeCount = sourceTab === 'ai' ? filteredAi.length : filteredPacks.length;

  return (
    <div className="atelier-godot-modal-overlay" onClick={() => !loadingKey && onClose()}>
      <div
        className="atelier-godot-modal-box"
        style={{ maxWidth: '760px', maxHeight: '85vh', padding: 0, gap: 0, overflow: 'hidden' }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* 1. Tiêu đề Modal */}
        <div
          className="atelier-godot-modal-header"
          style={{ padding: '16px 20px', background: 'var(--atl-amethyst-soft)' }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <Archive size={20} color="#c084fc" />
            <div>
              <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: 'var(--atl-text-pure)' }}>
                {targetChar ? `Nạp từ Kho vào: ${targetChar.name}` : 'Nhập Nhân Vật từ Kho tài nguyên'}
              </h3>
              <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--atl-text-secondary)' }}>
                Chỉ hỗ trợ nạp từ Kho Ảnh Tạo AI hoặc Kho Ảnh Sheet thuộc dự án hiện tại.
              </p>
            </div>
          </div>
          <button
            type="button"
            className="atelier-godot-btn-sub"
            onClick={() => !loadingKey && onClose()}
            aria-label="Đóng"
          >
            <X size={16} />
          </button>
        </div>

        {/* 2. Chọn nguồn tài nguyên (Kho Ảnh Tạo AI | Kho Ảnh Sheet) */}
        <div className="atelier-godot-vault-tabs" role="tablist" aria-label="Nguồn kho tài nguyên">
          <button
            type="button"
            role="tab"
            aria-selected={sourceTab === 'ai'}
            className={`atelier-godot-vault-tab ${sourceTab === 'ai' ? 'active' : ''}`}
            onClick={() => {
              setSourceTab('ai');
              setError('');
            }}
          >
            <Sparkles size={14} />
            <span>Kho Ảnh Tạo AI</span>
            <span className="atelier-godot-vault-badge">{aiSprites.length}</span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={sourceTab === 'sheet'}
            className={`atelier-godot-vault-tab ${sourceTab === 'sheet' ? 'active' : ''}`}
            onClick={() => {
              setSourceTab('sheet');
              setError('');
            }}
          >
            <Layers size={14} />
            <span>Kho Ảnh Sheet</span>
            <span className="atelier-godot-vault-badge">{sheetPacks.length}</span>
          </button>
        </div>

        {/* 3. Thanh tìm kiếm */}
        <div style={{ padding: '12px 20px', borderBottom: '1px solid var(--atl-border-subtle)' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              background: 'var(--atl-bg-input)',
              border: '1px solid var(--atl-border-amethyst)',
              borderRadius: '8px',
              padding: '7px 11px',
            }}
          >
            <Search size={14} color="#94a3b8" />
            <input
              type="text"
              placeholder={sourceTab === 'ai' ? 'Tìm ảnh theo tên hoặc thư mục…' : 'Tìm bộ frame Sheet theo tên…'}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{
                background: 'none',
                border: 'none',
                color: 'var(--atl-text-pure)',
                fontSize: '0.8rem',
                outline: 'none',
                width: '100%',
              }}
            />
            {searchTerm && (
              <button
                type="button"
                onClick={() => setSearchTerm('')}
                style={{ background: 'none', border: 'none', color: 'var(--atl-text-secondary)', cursor: 'pointer', padding: 0 }}
              >
                <X size={13} />
              </button>
            )}
          </div>
        </div>

        {/* 4. Danh sách tài nguyên theo nguồn */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '16px 20px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {loading && (
            <div style={{ textAlign: 'center', padding: '40px', color: 'var(--atl-text-secondary)' }}>
              <LoaderCircle size={26} className="atelier-ws-spinner-icon" style={{ margin: '0 auto 10px' }} />
              <div style={{ fontSize: '0.85rem' }}>Đang tải tài nguyên từ dự án…</div>
            </div>
          )}

          {error && (
            <div
              style={{
                padding: '10px 14px',
                borderRadius: '8px',
                border: '1px solid var(--atl-rose)',
                background: 'rgba(244, 63, 94, 0.14)',
                color: '#fecdd3',
                fontSize: '0.8rem',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
              role="alert"
            >
              <AlertTriangle size={15} />
              <span>{error}</span>
            </div>
          )}

          {!loading && activeCount === 0 && (
            <div style={{ textAlign: 'center', padding: '44px 16px', color: 'var(--atl-text-tertiary)' }}>
              <FolderOpen size={34} style={{ margin: '0 auto 10px', opacity: 0.6 }} />
              <div style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--atl-text-secondary)' }}>
                {sourceTab === 'ai'
                  ? 'Không tìm thấy ảnh nào trong Kho Ảnh Tạo AI'
                  : 'Không tìm thấy bộ frame nào trong Kho Ảnh Sheet'}
              </div>
            </div>
          )}

          {!loading &&
            sourceTab === 'ai' &&
            filteredAi.map((s) => {
              const meta = parseVaultMetadata(s.processing_metadata);
              const thumbUrl = spriteImageUrl(projectId, s.id, Boolean(s.has_processed));
              const hasRaw = Boolean(s.has_raw);
              const hasProcessed = Boolean(s.has_processed);
              const pickRawKey = `ai-${s.id}-raw`;
              const pickProcKey = `ai-${s.id}-processed`;

              return (
                <div key={s.id} className="atelier-godot-vault-card">
                  <div className="atelier-godot-vault-thumb">
                    <ProtectedAssetImage src={thumbUrl} alt={s.name} />
                  </div>

                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: '0.86rem', fontWeight: 700, color: 'var(--atl-text-pure)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {s.name}
                    </div>
                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', fontSize: '0.72rem', color: 'var(--atl-text-secondary)', marginTop: '4px' }}>
                      {hasRaw && <span className="atelier-godot-vault-pill-ok">Có ảnh gốc</span>}
                      {hasProcessed && <span className="atelier-godot-vault-pill-ok">Có ảnh đã xử lý</span>}
                      {!hasRaw && !hasProcessed && <span className="atelier-godot-vault-pill-warn">Chưa có ảnh khả dụng</span>}
                      {meta.frame_width && meta.frame_height && (
                        <span>• {meta.frame_width}×{meta.frame_height} px/ô</span>
                      )}
                    </div>
                  </div>

                  <div className="atelier-godot-vault-actions">
                    <button
                      type="button"
                      className="atelier-godot-btn-sub"
                      disabled={!hasRaw || Boolean(loadingKey)}
                      onClick={() => handlePickAi(s, 'raw')}
                      title={hasRaw ? 'Nạp từ ảnh gốc trong Kho Ảnh Tạo AI' : 'Bộ ảnh này chưa có bản ảnh gốc'}
                    >
                      {loadingKey === pickRawKey ? (
                        <LoaderCircle size={13} className="atelier-ws-spinner-icon" />
                      ) : (
                        <Gamepad2 size={13} />
                      )}
                      <span>Nhập từ ảnh gốc</span>
                    </button>

                    <button
                      type="button"
                      className="atelier-godot-btn-sub"
                      disabled={!hasProcessed || Boolean(loadingKey)}
                      onClick={() => handlePickAi(s, 'processed')}
                      title={hasProcessed ? 'Nạp từ ảnh đã xử lý trong Kho Ảnh Tạo AI' : 'Bộ ảnh này chưa có bản đã xử lý'}
                      style={
                        hasProcessed
                          ? { borderColor: 'var(--atl-border-hover)', background: 'var(--atl-amethyst-soft)', color: 'var(--atl-text-pure)' }
                          : undefined
                      }
                    >
                      {loadingKey === pickProcKey ? (
                        <LoaderCircle size={13} className="atelier-ws-spinner-icon" />
                      ) : (
                        <Sparkles size={13} />
                      )}
                      <span>Nhập từ ảnh đã xử lý</span>
                    </button>
                  </div>
                </div>
              );
            })}

          {!loading &&
            sourceTab === 'sheet' &&
            filteredPacks.map((pack) => {
              const check = validateSheetPackForGodot(pack);
              const thumbUrl = pack.preview_frame_id
                ? workspaceSheetFrameImageUrl(projectId, pack.preview_frame_id)
                : '';
              const frameDim = pack.frame_width && pack.frame_height ? `${pack.frame_width}×${pack.frame_height} px` : 'Frame PNG';
              const isBusy = loadingKey === `sheet-${pack.id}`;

              return (
                <div key={pack.id} className="atelier-godot-vault-card">
                  <div className="atelier-godot-vault-thumb">
                    <ProtectedAssetImage src={thumbUrl} alt={pack.name} />
                  </div>

                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: '0.86rem', fontWeight: 700, color: 'var(--atl-text-pure)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {pack.name}
                    </div>
                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center', fontSize: '0.72rem', color: 'var(--atl-text-secondary)', marginTop: '4px' }}>
                      <span>{pack.frame_count} frame</span>
                      <span>• {frameDim}</span>
                      {pack.fps && <span>• {pack.fps} FPS</span>}
                      {check.valid ? (
                        <span className="atelier-godot-vault-pill-ok">
                          {check.slotMode === '3_rows' ? 'Tương thích 3 hướng (15 slot)' : 'Tương thích 1 hướng (5 slot)'}
                        </span>
                      ) : (
                        <span className="atelier-godot-vault-pill-warn" title={check.reason}>
                          Không tương thích (cần 5 hoặc 15 frame)
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="atelier-godot-vault-actions">
                    <button
                      type="button"
                      className="atelier-godot-btn-sub"
                      disabled={!check.valid || Boolean(loadingKey)}
                      onClick={() => handlePickSheetPack(pack)}
                      title={check.valid ? 'Nhập trực tiếp các frame đã lưu vào Godot Testbed' : check.reason}
                      style={
                        check.valid
                          ? { borderColor: 'var(--atl-border-hover)', background: 'var(--atl-amethyst-soft)', color: 'var(--atl-text-pure)' }
                          : undefined
                      }
                    >
                      {isBusy ? (
                        <>
                          <LoaderCircle size={13} className="atelier-ws-spinner-icon" />
                          <span>Đang nạp…</span>
                        </>
                      ) : (
                        <>
                          <Gamepad2 size={13} />
                          <span>{targetChar ? 'Gán frame vào nhân vật' : 'Nhập bộ frame'}</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              );
            })}
        </div>

        {/* 5. Footer Modal */}
        <div
          style={{
            padding: '12px 20px',
            borderTop: '1px solid var(--atl-border-subtle)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '0.75rem',
            color: 'var(--atl-text-secondary)',
            background: 'var(--atl-bg-panel)',
          }}
        >
          <span>Hiển thị {activeCount} mục trong {sourceTab === 'ai' ? 'Kho Ảnh Tạo AI' : 'Kho Ảnh Sheet'}</span>
          <button type="button" className="atelier-godot-btn-sub" onClick={() => !loadingKey && onClose()}>
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}
