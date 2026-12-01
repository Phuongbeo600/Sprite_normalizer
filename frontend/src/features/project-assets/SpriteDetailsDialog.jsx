// 1. THƯ VIỆN NỀN TẢNG REACT (Lựa chọn trong từng lần mở chi tiết)
import React, { useEffect, useState } from 'react';

// 2. THƯ VIỆN BÊN NGOÀI (Biểu tượng thao tác)
import { Check, Download, Gamepad2, Trash2, Wrench, X } from 'lucide-react';

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Ảnh có xác thực và khung chi tiết)
import { formatBytes, formatDate } from './formatAssets';
import { spriteImageUrl } from './assetRequests';
import AssetDetailModal from './AssetDetailModal';
import SpriteFramesViewer from './SpriteFramesViewer';
import ProtectedAssetImage from './ProtectedAssetImage';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Kế thừa assets-atelier.css)

/** Chọn một phiên bản trước khi tải, mở hoặc xoá; không tự chọn hộ người dùng. */
export default function SpriteDetailsDialog({
  selectedSprite, projectId, handleDeleteSpriteVariant, handleDownloadSprite,
  onLoadSpriteToWorkspace, handleOpenInWorkspace, handleOpenInGodot, onClose,
}) {
  const [selectedVariant, setSelectedVariant] = useState(null);
  const [busy, setBusy] = useState(false);
  const hasRaw = selectedSprite.has_raw == null ? Boolean(selectedSprite.raw_bytes) : Boolean(selectedSprite.has_raw);
  const hasProcessed = Boolean(selectedSprite.has_processed);
  useEffect(() => { setSelectedVariant(null); }, [selectedSprite.id, hasRaw, hasProcessed]);
  const available = selectedVariant === 'raw' ? hasRaw : selectedVariant === 'processed' ? hasProcessed : false;
  const disabled = !available || busy;
  const selectedLabel = selectedVariant === 'raw' ? 'Ảnh gốc' : 'Ảnh đã xử lý';
  const variants = [
    { value: 'raw', label: 'Ảnh gốc', bytes: selectedSprite.raw_bytes, exists: hasRaw },
    { value: 'processed', label: 'Ảnh đã xử lý', bytes: selectedSprite.processed_bytes, exists: hasProcessed },
  ].filter((variant) => variant.exists);
  const runAction = async (action) => {
    if (disabled) return;
    setBusy(true);
    try { await action(); } finally { setBusy(false); }
  };
  return (
    <AssetDetailModal onClose={() => { if (!busy) onClose(); }} boxStyle={{ maxWidth: '900px' }}>
      <div className="sprite-detail-heading">
        <div>
          <h2>{selectedSprite.name}</h2>
          <span>Lưu ngày: {formatDate(selectedSprite.created_at)}</span>
        </div>
        <button type="button" className="atelier-assets-btn-delete" disabled={busy} onClick={onClose} aria-label="Đóng chi tiết">
          <X size={18} />
        </button>
      </div>
      <div className="sprite-variant-grid">
        {variants.map(({ value, label, bytes }) => (
          <button type="button" key={value} data-variant={value}
            className="sprite-variant-choice" aria-pressed={selectedVariant === value}
            disabled={busy} onClick={() => setSelectedVariant(value)}>
            <span className="sprite-variant-heading">
              <span>{label}</span>
              <span className="sprite-variant-check" aria-hidden="true">{selectedVariant === value && <Check size={15} />}</span>
            </span>
            <span className="sprite-variant-preview">
              <ProtectedAssetImage src={spriteImageUrl(projectId, selectedSprite.id, value === 'processed')}
                alt={label} style={{ maxWidth: '95%', maxHeight: '95%', objectFit: 'contain', imageRendering: 'pixelated' }} />
            </span>
            <span className="sprite-variant-size">Dung lượng: {formatBytes(bytes)}</span>
          </button>
        ))}
      </div>
      {selectedSprite.frame_count > 0 && <SpriteFramesViewer key={`${selectedSprite.id}-${selectedSprite.frame_count}`}
        spriteId={selectedSprite.id} frameCount={selectedSprite.frame_count} />}
      <div className="sprite-variant-hint" aria-live="polite">
        {busy ? 'Đang xử lý…' : available ? `Đang chọn: ${selectedLabel}` : 'Chọn ảnh gốc hoặc ảnh đã xử lý để thao tác'}
      </div>
      <div className="sprite-detail-actions">
        <button type="button" className="atelier-assets-btn-delete" disabled={disabled}
          onClick={() => runAction(async () => {
            if (await handleDeleteSpriteVariant(selectedSprite, selectedVariant)) setSelectedVariant(null);
          })}>
          <Trash2 size={14} />
          <span>{available ? selectedVariant === 'raw' ? 'Xoá ảnh gốc' : 'Xoá ảnh đã xử lý' : 'Xoá ảnh đã chọn'}</span>
        </button>
        <div className="sprite-detail-action-buttons">
          <button type="button" className="atelier-assets-btn-sub" disabled={disabled}
            onClick={() => runAction(() => handleDownloadSprite(selectedSprite, selectedVariant === 'processed'))}>
            <Download size={14} /><span>Tải PNG về</span>
          </button>
          {onLoadSpriteToWorkspace && <button type="button" className="atelier-assets-btn-sub primary-link" disabled={disabled}
            onClick={() => runAction(async () => {
              if (await handleOpenInWorkspace(selectedSprite, selectedVariant)) onClose();
            })}>
            <Wrench size={14} /><span>Mở vào Workspace</span>
          </button>}
          {handleOpenInGodot && <button type="button" className="atelier-assets-btn-sub" disabled={disabled}
            onClick={() => runAction(async () => {
              if (await handleOpenInGodot(selectedSprite, selectedVariant)) onClose();
            })}>
            <Gamepad2 size={14} /><span>Thử trong Godot</span>
          </button>}
        </div>
      </div>
    </AssetDetailModal>
  );
}
