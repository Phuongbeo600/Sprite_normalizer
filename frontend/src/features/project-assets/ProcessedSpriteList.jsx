// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Dựng giao diện Kho Ảnh Xử Lý)
// ========================================================
import React, { useState } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Biểu tượng danh mục ảnh đơn, ảnh sheet, lưới/bảng và mở lại vào xưởng
import { Clock, Image as ImageIcon, Layers, LayoutGrid, List, RefreshCw, Wrench } from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Tài nguyên & Định dạng dùng chung)
// ========================================================
import { PixelCrystal } from '../../shared/ui/PixelArtIcons';
import { singleSpriteImageUrl, workspaceSheetFrameImageUrl } from './assetRequests';
import { formatBytes, formatDate } from './formatAssets';
import ProtectedAssetImage from './ProtectedAssetImage';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Kế thừa từ assets-atelier.css)
// ========================================================

const PROCESSED_CATEGORIES = {
  single: {
    label: 'Ảnh đơn',
    title: 'Chưa có ảnh đơn nào được lưu vào Kho Ảnh Đơn',
    description:
      'Khi bạn mở ảnh tại "Xử lý ảnh", thực hiện xử lý hoặc chỉnh sửa rồi bấm "Lưu vào hồ sơ", ảnh đơn ở trạng thái hiện tại sẽ xuất hiện tại đây.',
  },
  sheet: {
    label: 'Ảnh Sheet',
    title: 'Chưa có bộ ảnh Sheet nào trong Kho Ảnh Sheet',
    description:
      'Khi bạn cắt lưới Sprite Sheet trong "Xử lý ảnh" rồi bấm "Lưu bộ Frame vào Thư mục", các frame cắt rời sẽ được lưu trực tiếp tại đây.',
  },
};

/**
 * Hiển thị Kho Ảnh Xử Lý gồm mục Ảnh đơn (`workspace_single_sprites`) và Ảnh Sheet (`workspace_sheet_packs`).
 *
 * @param {Object} props Dự án, danh sách ảnh đơn, bộ frame Sheet, chế độ xem và callback mở lại vào xưởng.
 * @returns {React.ReactElement} Khung hiển thị Kho Ảnh Xử Lý.
 */
export default function ProcessedSpriteList({
  currentProject,
  singleSprites = [],
  sheetPacks = [],
  loading = false,
  viewMode,
  setViewMode,
  onSelectTab,
  onReopenSingleInWorkspace,
  onReopenSheetPackInWorkspace,
}) {
  const [category, setCategory] = useState('single');
  const [reopeningKey, setReopeningKey] = useState(null);
  const activeMeta = PROCESSED_CATEGORIES[category];
  const activeItems = category === 'single' ? singleSprites : sheetPacks;

  const handleReopen = async (type, item) => {
    const handler = type === 'single' ? onReopenSingleInWorkspace : onReopenSheetPackInWorkspace;
    const key = `${type}-${item.id}`;
    if (!handler || reopeningKey === key) return;
    setReopeningKey(key);
    try {
      await handler(item);
    } finally {
      setReopeningKey(null);
    }
  };

  const renderSingleResolution = (item) => {
    const w = item.width ?? item.metadata?.width;
    const h = item.height ?? item.metadata?.height;
    return w && h ? `${w} × ${h} px` : 'PNG';
  };

  const renderSheetFrameSize = (pack) => {
    const w = pack.frame_width ?? pack.metadata?.frame_width;
    const h = pack.frame_height ?? pack.metadata?.frame_height;
    return w && h ? `${w} × ${h} px` : 'Frame PNG';
  };

  return (
    <div>
      {/* Thanh công cụ phụ: Chọn Ảnh đơn / Ảnh Sheet và chế độ Lưới / Bảng */}
      <div className="atelier-assets-toolbar-sub">
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          <div className="atelier-assets-viewmode-toggle" role="tablist" aria-label="Phân loại ảnh đã xử lý">
            <button
              type="button"
              role="tab"
              aria-selected={category === 'single'}
              className={`atelier-assets-viewmode-btn ${category === 'single' ? 'active' : ''}`}
              onClick={() => setCategory('single')}
            >
              <ImageIcon size={13} />
              <span>Ảnh đơn</span>
              <span className="atelier-assets-tab-badge">{singleSprites.length}</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={category === 'sheet'}
              className={`atelier-assets-viewmode-btn ${category === 'sheet' ? 'active' : ''}`}
              onClick={() => setCategory('sheet')}
            >
              <Layers size={13} />
              <span>Ảnh Sheet</span>
              <span className="atelier-assets-tab-badge">{sheetPacks.length}</span>
            </button>
          </div>

          <span style={{ fontSize: '0.75rem', color: 'var(--atl-text-tertiary)' }}>
            {activeMeta.label} • {activeItems.length} bản lưu trong dự án
          </span>
        </div>

        <div className="atelier-assets-viewmode-toggle">
          <button
            type="button"
            className={`atelier-assets-viewmode-btn ${viewMode === 'grid' ? 'active' : ''}`}
            onClick={() => setViewMode('grid')}
          >
            <LayoutGrid size={13} />
            <span>Dạng Lưới</span>
          </button>

          <button
            type="button"
            className={`atelier-assets-viewmode-btn ${viewMode === 'list' ? 'active' : ''}`}
            onClick={() => setViewMode('list')}
          >
            <List size={13} />
            <span>Dạng Bảng</span>
          </button>
        </div>
      </div>

      {loading && activeItems.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '48px 16px', color: 'var(--atl-text-secondary)' }}>
          <RefreshCw size={24} className="spin" style={{ margin: '0 auto 8px', display: 'block' }} />
          <span>Đang tải danh sách {activeMeta.label.toLowerCase()} từ CSDL…</span>
        </div>
      ) : activeItems.length === 0 ? (
        <div className="atelier-assets-empty">
          <div className="pixel-empty-icon-wrap">
            <div className="pixel-empty-circle-aura" />
            <PixelCrystal size={60} className="pixel-art-glow pixel-art-float" />
          </div>
          <h3>{activeMeta.title}</h3>
          <p>{activeMeta.description}</p>
          {onSelectTab && (
            <button
              type="button"
              className="atelier-assets-btn-sub primary-link"
              onClick={() => onSelectTab('workspace')}
              style={{ marginTop: '8px', padding: '8px 16px' }}
            >
              <Wrench size={14} />
              <span>Đi đến Xử lý ảnh</span>
            </button>
          )}
        </div>
      ) : viewMode === 'grid' ? (
        <div className="atelier-assets-grid">
          {category === 'single'
            ? singleSprites.map((item) => {
                const thumbUrl = singleSpriteImageUrl(currentProject.id, item.id);
                const isBusy = reopeningKey === `single-${item.id}`;
                return (
                  <div key={item.id} className="atelier-assets-card" style={{ padding: 0, overflow: 'hidden' }}>
                    <div className="atelier-assets-thumb-frame">
                      <ProtectedAssetImage src={thumbUrl} alt={item.name} />
                      <div style={{ position: 'absolute', top: '8px', left: '8px', display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
                        <span className="atelier-assets-metric-pill emerald" style={{ fontSize: '0.65rem' }}>
                          Ảnh đơn
                        </span>
                        <span className="atelier-assets-metric-pill indigo" style={{ fontSize: '0.65rem' }}>
                          {renderSingleResolution(item)}
                        </span>
                      </div>
                    </div>

                    <div style={{ padding: '14px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                      <div
                        style={{
                          fontSize: '0.88rem',
                          color: 'var(--atl-text-pure)',
                          fontWeight: 600,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                        title={item.name}
                      >
                        {item.name}
                      </div>

                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.725rem', color: 'var(--atl-text-secondary)' }}>
                        <span>{formatBytes(item.image_bytes_size || 0)}</span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', color: 'var(--atl-text-tertiary)' }}>
                          <Clock size={11} />
                          {formatDate(item.updated_at || item.created_at)}
                        </span>
                      </div>

                      <div className="atelier-assets-card-actions">
                        <button
                          type="button"
                          className="atelier-assets-btn-sub primary-link"
                          style={{ width: '100%', justifyContent: 'center' }}
                          disabled={isBusy}
                          onClick={() => handleReopen('single', item)}
                        >
                          <Wrench size={13} className={isBusy ? 'spin' : ''} />
                          <span>{isBusy ? 'Đang mở…' : 'Mở lại vào xưởng'}</span>
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            : sheetPacks.map((pack) => {
                const thumbUrl = pack.preview_frame_id
                  ? workspaceSheetFrameImageUrl(currentProject.id, pack.preview_frame_id)
                  : '';
                const isBusy = reopeningKey === `sheet-${pack.id}`;
                return (
                  <div key={pack.id} className="atelier-assets-card" style={{ padding: 0, overflow: 'hidden' }}>
                    <div className="atelier-assets-thumb-frame">
                      <ProtectedAssetImage src={thumbUrl} alt={pack.name} />
                      <div style={{ position: 'absolute', top: '8px', left: '8px', display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
                        <span className="atelier-assets-metric-pill purple" style={{ fontSize: '0.65rem' }}>
                          {pack.frame_count} frame
                        </span>
                        <span className="atelier-assets-metric-pill indigo" style={{ fontSize: '0.65rem' }}>
                          {renderSheetFrameSize(pack)}
                        </span>
                      </div>
                    </div>

                    <div style={{ padding: '14px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                      <div
                        style={{
                          fontSize: '0.88rem',
                          color: 'var(--atl-text-pure)',
                          fontWeight: 600,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                        title={pack.name}
                      >
                        {pack.name}
                      </div>

                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.725rem', color: 'var(--atl-text-secondary)' }}>
                        <span>{pack.fps ? `${pack.fps} FPS` : 'Bộ frame'}</span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', color: 'var(--atl-text-tertiary)' }}>
                          <Clock size={11} />
                          {formatDate(pack.updated_at || pack.created_at)}
                        </span>
                      </div>

                      <div className="atelier-assets-card-actions">
                        <button
                          type="button"
                          className="atelier-assets-btn-sub primary-link"
                          style={{ width: '100%', justifyContent: 'center' }}
                          disabled={isBusy}
                          onClick={() => handleReopen('sheet', pack)}
                        >
                          <Wrench size={13} className={isBusy ? 'spin' : ''} />
                          <span>{isBusy ? 'Đang mở…' : 'Mở lại vào xưởng'}</span>
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
        </div>
      ) : (
        <div className="atelier-assets-table-box">
          <div className="atelier-assets-table-header">
            <span>Ảnh</span>
            <span>{category === 'single' ? 'Tên ảnh' : 'Tên bộ ảnh Sheet'}</span>
            <span>Kích thước</span>
            <span>{category === 'single' ? 'Dung lượng' : 'Số frame'}</span>
            <span>Ngày lưu</span>
            <span style={{ textAlign: 'right' }}>Thao tác</span>
          </div>

          <div>
            {category === 'single'
              ? singleSprites.map((item) => {
                  const thumbUrl = singleSpriteImageUrl(currentProject.id, item.id);
                  const isBusy = reopeningKey === `single-${item.id}`;
                  return (
                    <div key={item.id} className="atelier-assets-table-row">
                      <div
                        style={{
                          width: '42px',
                          height: '42px',
                          background: 'var(--atl-void)',
                          borderRadius: '6px',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          overflow: 'hidden',
                          border: '1px solid var(--atl-border-amethyst)',
                        }}
                      >
                        <ProtectedAssetImage
                          src={thumbUrl}
                          alt={item.name}
                          style={{ maxWidth: '90%', maxHeight: '90%', objectFit: 'contain', imageRendering: 'pixelated' }}
                        />
                      </div>

                      <div style={{ color: 'var(--atl-text-pure)', fontWeight: 500, paddingRight: '12px', wordBreak: 'break-word' }}>
                        {item.name}
                      </div>

                      <div>
                        <span className="atelier-assets-metric-pill indigo" style={{ fontSize: '0.68rem' }}>
                          {renderSingleResolution(item)}
                        </span>
                      </div>

                      <div style={{ color: 'var(--atl-text-secondary)', fontSize: '0.75rem' }}>
                        {formatBytes(item.image_bytes_size || 0)}
                      </div>

                      <div style={{ color: 'var(--atl-text-tertiary)', fontSize: '0.725rem' }}>
                        {formatDate(item.updated_at || item.created_at)}
                      </div>

                      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                        <button
                          type="button"
                          className="atelier-assets-btn-sub primary-link"
                          disabled={isBusy}
                          onClick={() => handleReopen('single', item)}
                        >
                          <Wrench size={12} className={isBusy ? 'spin' : ''} />
                          <span>{isBusy ? 'Đang mở…' : 'Mở lại vào xưởng'}</span>
                        </button>
                      </div>
                    </div>
                  );
                })
              : sheetPacks.map((pack) => {
                  const thumbUrl = pack.preview_frame_id
                    ? workspaceSheetFrameImageUrl(currentProject.id, pack.preview_frame_id)
                    : '';
                  const isBusy = reopeningKey === `sheet-${pack.id}`;
                  return (
                    <div key={pack.id} className="atelier-assets-table-row">
                      <div
                        style={{
                          width: '42px',
                          height: '42px',
                          background: 'var(--atl-void)',
                          borderRadius: '6px',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          overflow: 'hidden',
                          border: '1px solid var(--atl-border-amethyst)',
                        }}
                      >
                        <ProtectedAssetImage
                          src={thumbUrl}
                          alt={pack.name}
                          style={{ maxWidth: '90%', maxHeight: '90%', objectFit: 'contain', imageRendering: 'pixelated' }}
                        />
                      </div>

                      <div style={{ color: 'var(--atl-text-pure)', fontWeight: 500, paddingRight: '12px', wordBreak: 'break-word' }}>
                        {pack.name}
                      </div>

                      <div>
                        <span className="atelier-assets-metric-pill indigo" style={{ fontSize: '0.68rem' }}>
                          {renderSheetFrameSize(pack)}
                        </span>
                      </div>

                      <div style={{ color: 'var(--atl-text-secondary)', fontSize: '0.75rem' }}>
                        {pack.frame_count} frame
                      </div>

                      <div style={{ color: 'var(--atl-text-tertiary)', fontSize: '0.725rem' }}>
                        {formatDate(pack.updated_at || pack.created_at)}
                      </div>

                      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                        <button
                          type="button"
                          className="atelier-assets-btn-sub primary-link"
                          disabled={isBusy}
                          onClick={() => handleReopen('sheet', pack)}
                        >
                          <Wrench size={12} className={isBusy ? 'spin' : ''} />
                          <span>{isBusy ? 'Đang mở…' : 'Mở lại vào xưởng'}</span>
                        </button>
                      </div>
                    </div>
                  );
                })}
          </div>
        </div>
      )}
    </div>
  );
}
