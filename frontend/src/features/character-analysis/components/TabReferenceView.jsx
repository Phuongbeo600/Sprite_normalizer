// 1. THƯ VIỆN NỀN TẢNG REACT (Tab kết quả, khung ảnh và độ phóng)
import React, { useEffect, useId, useRef, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Biểu tượng công cụ)
import { Image, LoaderCircle, Palette, Ruler, Crop, ArrowRight, AlertTriangle, CheckCircle2, Minus, Plus, Maximize2 } from 'lucide-react';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Giữ nguyên công cụ đo và phân tích màu hiện có)
import SpriteMeasurementEditor from './SpriteMeasurementEditor';
import PaletteMetricsSection from './PaletteMetricsSection';
import { ALL_ANATOMY_METRICS } from '../manualAnatomyConfig';
// 4. ĐỊNH DẠNG GIAO DIỆN (Một khung, hai cột cùng chiều cao)
import '../analysis-workbench.css';

const GROUPS = [
  { title: 'Tổng thể', keys: ['body_height'] },
  { title: 'Đầu và thân', keys: ['head_height', 'head_width', 'torso_height', 'torso_width', 'shoulder_width', 'hip_width'] },
  { title: 'Tay và chân', keys: ['arm_length', 'arm_width', 'leg_length', 'leg_width'] },
];
const isMeasured = (entry) => entry?.status === 'measured' || entry?.occluded;
const format = (value, suffix = '') => value == null ? 'Chưa có' : `${value}${suffix}`;

/** Bàn phân tích dùng chiều cao chung; phần kết quả dài cuộn trong tab riêng. */
export default function TabReferenceView({ reference, referenceSize, onPickReference, onMeasure, localAction,
  metrics, regions, pixelReport, palette, colorError, onTransferToWorkspace, manualRegions, onManualReport }) {
  const [tab, setTab] = useState('dimensions');
  const [editingMeasurements, setEditingMeasurements] = useState(false);
  const [zoom, setZoom] = useState(null);
  const [natural, setNatural] = useState([0, 0]);
  const [stageSize, setStageSize] = useState([360, 420]);
  const stageRef = useRef(null);
  const tabRefs = useRef({});
  const id = useId();
  const busy = Boolean(localAction);
  const manualCount = ALL_ANATOMY_METRICS.filter((metric) => isMeasured(manualRegions?.measurements?.[metric.key])).length;
  const hasColours = Boolean(palette || pixelReport);
  const colours = palette || pixelReport?.palette;
  const swatches = colours?.dominant_colors?.slice(0, 12) || [];
  const dimensions = referenceSize || manualRegions?.image_size_px || (natural[0] ? natural : null);
  const fit = dimensions ? Math.min((stageSize[0] - 40) / dimensions[0], (stageSize[1] - 40) / dimensions[1]) : 1;
  const fitScale = Math.max(.01, fit >= 1 ? Math.floor(fit) : fit);
  const scale = zoom ?? fitScale;

  useEffect(() => {
    setZoom(null); setNatural([0, 0]); setEditingMeasurements(false); setTab('dimensions');
  }, [reference?.url]);
  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) return;
    const measure = () => setStageSize([stage.clientWidth || 360, stage.clientHeight || 420]);
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measure); observer.observe(stage);
    return () => observer.disconnect();
  }, [reference?.url, editingMeasurements]);

  const handleTabKey = (event) => {
    const keys = ['dimensions', 'colours'];
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === 'Home' ? keys[0] : event.key === 'End' ? keys[1] : keys[tab === keys[0] ? 1 : 0];
    setTab(next); tabRefs.current[next]?.focus();
  };
  const handleSendToWorkspace = () => {
    if (!reference?.file || !onTransferToWorkspace) return;
    const rawList = pixelReport?.palette?.libresprite_palette || palette?.libresprite_palette ||
      pixelReport?.palette?.colors?.map((colour) => typeof colour === 'string' ? colour : colour?.hex) ||
      palette?.dominant_colors?.map((colour) => typeof colour === 'string' ? colour : colour?.hex_code) || [];
    const extracted = (Array.isArray(rawList) ? rawList : []).map((colour) => typeof colour === 'string' ? colour : colour?.hex_code || colour?.hex || '')
      .filter((colour) => typeof colour === 'string' && colour.startsWith('#'));
    onTransferToWorkspace(reference.file, extracted.length ? extracted : null);
  };
  if (reference && editingMeasurements) return <SpriteMeasurementEditor key={reference.url}
    reference={reference} report={manualRegions} onReport={onManualReport} onBack={() => setEditingMeasurements(false)} />;

  return <div className="analysis-workbench">
    {/* Cột ảnh giữ cùng mép trên/dưới với vùng kết quả, không giãn theo bảng màu. */}
    <section className="analysis-preview" aria-label="Ảnh sprite tham chiếu">
      <header className="analysis-pane-header analysis-reference-heading">
        <h2>Ảnh tham chiếu</h2>
        <span title={reference?.name}>{reference ? `${reference.name}${dimensions ? ` · ${dimensions[0]} × ${dimensions[1]} px` : ''}` : 'Chưa nạp ảnh mẫu'}</span>
      </header>
      <div className={`analysis-preview-stage${reference ? ' has-image' : ''}`} ref={stageRef}>
        {reference ? <div className="analysis-image-frame"><img src={reference.url} alt={reference.name}
          onLoad={(event) => setNatural([event.currentTarget.naturalWidth, event.currentTarget.naturalHeight])}
          style={dimensions ? { width: dimensions[0] * scale, height: dimensions[1] * scale } : undefined} /></div>
          : <div className="analysis-empty"><Image size={36} /><h3>Chọn ảnh để bắt đầu</h3>
            <p>Nạp ảnh tham chiếu để đo kích thước và phân tích bảng màu.</p>
            {onPickReference && <button type="button" className="analysis-tool-button" onClick={onPickReference}>Chọn ảnh mẫu</button>}
          </div>}
      </div>
      <footer className="analysis-pane-footer analysis-zoom">
        <button type="button" className="analysis-icon-button" aria-label="Thu nhỏ ảnh" disabled={!reference || scale <= .125}
          onClick={() => setZoom(scale > 1 ? Math.max(1, Math.floor(scale) - 1) : Math.max(.125, scale / 2))}><Minus size={16} /></button>
        <output aria-label="Độ phóng ảnh">{reference ? `${Number(scale.toFixed(2))}×` : 'Vừa khung'}</output>
        <button type="button" className="analysis-icon-button" aria-label="Phóng to ảnh" disabled={!reference || scale >= 16}
          onClick={() => setZoom(Math.min(16, Math.max(1, Math.floor(scale) + 1)))}><Plus size={16} /></button>
        <button type="button" className="analysis-tool-button" disabled={!reference} onClick={() => setZoom(null)}><Maximize2 size={15} />Vừa khung</button>
      </footer>
    </section>

    <section className="analysis-inspector" aria-label="Kết quả phân tích" aria-busy={busy}>
      <div className="analysis-pane-header analysis-result-tabs" role="tablist" aria-label="Loại kết quả">
        {[['dimensions', 'Kích thước', Ruler], ['colours', 'Bảng màu', Palette]].map(([value, label, Icon]) =>
          <button type="button" role="tab" key={value} id={`${id}-${value}-tab`} aria-selected={tab === value}
            aria-controls={`${id}-${value}`} tabIndex={tab === value ? 0 : -1}
            ref={(element) => { tabRefs.current[value] = element; }} onKeyDown={handleTabKey} onClick={() => setTab(value)}>
            <Icon size={16} />{label}
          </button>)}
      </div>
      <div className="analysis-panel-body" role="tabpanel" id={`${id}-${tab}`} aria-labelledby={`${id}-${tab}-tab`} tabIndex={0}>
        {tab === 'dimensions' ? <>
          <div className="analysis-panel-toolbar">
            <span className={`analysis-measure-status${manualCount ? ' has-data' : ''}`}>
              {manualCount > 0 && <CheckCircle2 size={16} />}{manualCount ? `Đã đo ${manualCount}/11 thông số` : 'Chưa có số đo'}
            </span>
            <button type="button" className="analysis-tool-button" disabled={!reference || busy} onClick={() => setEditingMeasurements(true)}><Crop size={15} />Mở công cụ đo</button>
          </div>
          {manualCount > 0 ? <table className="analysis-measure-table"><thead><tr><th scope="col">Thông số</th><th scope="col">Giá trị</th></tr></thead>
            {GROUPS.map((group) => <tbody key={group.title}>
              <tr className="analysis-measure-group"><th colSpan={2} scope="colgroup">{group.title}</th></tr>
              {group.keys.map((key) => {
                const metric = ALL_ANATOMY_METRICS.find((item) => item.key === key);
                const entry = manualRegions?.measurements?.[key];
                return <tr key={key}><th scope="row"><i style={{ backgroundColor: `var(${metric.colorVar})` }} />{metric.label}</th>
                  <td className={entry?.occluded ? 'is-occluded' : ''}>{entry?.occluded ? 'Che khuất' : isMeasured(entry) ? format(entry.value_px, ' px') : 'Chưa đo'}</td></tr>;
              })}
            </tbody>)}
          </table> : <div className="analysis-empty analysis-result-empty"><Ruler size={30} />
            <h3>{reference ? 'Sẵn sàng đo kích thước' : 'Nạp ảnh để bắt đầu đo'}</h3>
            <p>{reference ? 'Mở công cụ đo để đánh dấu các đoạn trực tiếp trên ảnh. Kết quả sẽ được liệt kê ở đây.' : 'Các thông số chỉ xuất hiện sau khi bạn đo trên ảnh tham chiếu.'}</p>
          </div>}
          {metrics && <details className="analysis-details"><summary>Số đo hình học đã có</summary><dl className="analysis-stat-grid">
            <div><dt>Chiều cao nhân vật</dt><dd>{format(metrics.anatomical_height ?? metrics.visible_height, ' px')}</dd></div>
            <div><dt>Tỷ lệ vóc dáng</dt><dd>{format(metrics.heads_tall, ' đầu')}</dd></div>
            <div><dt>Khung đầu</dt><dd>{format(metrics.head_width ?? metrics.head_w)} × {format(metrics.head_height ?? metrics.head_h)} px</dd></div>
            <div><dt>Khung thân</dt><dd>{format(metrics.body_width ?? metrics.body_w)} × {format(metrics.body_height ?? metrics.body_h)} px</dd></div>
          </dl>{Object.entries(regions?.measurements || {}).map(([key, value]) => <p key={key}>{({ head: 'Đầu', neck: 'Cổ', torso: 'Thân trên' })[key] || key}: {value.width_px} px</p>)}</details>}
        </> : <>
          <div className="analysis-panel-toolbar"><span>Bảng màu và phong cách pixel art</span>
            <button type="button" className="analysis-tool-button is-primary" disabled={!reference || busy} onClick={() => onMeasure('colors')}>
              {busy ? <LoaderCircle size={15} className="atelier-ws-spinner-icon" /> : <Palette size={15} />}{busy ? 'Đang phân tích…' : 'Phân tích màu'}
            </button>
          </div>
          {colorError && <p className="analysis-error" role="alert">{colorError}</p>}
          {hasColours ? <>
            <dl className="analysis-stat-grid">
              <div><dt>Màu trên lưới</dt><dd>{format(pixelReport?.palette?.clean_colors_count ?? colours?.clean_colors_count ?? colours?.total_colors, ' màu')}</dd></div>
              <div><dt>Kích thước ảnh</dt><dd>{(pixelReport?.grid?.native_size_wh || dimensions)?.join(' × ') || 'Chưa có'}</dd></div>
              <div><dt>Độ tương phản</dt><dd>{format(pixelReport?.palette?.contrast_ratio_wcag ?? colours?.contrast_ratio, ':1')}</dd></div>
              <div><dt>Dải đổ bóng</dt><dd>{format(pixelReport?.shading?.n_ramps ?? colours?.shading_steps, ' dải')}</dd></div>
            </dl>
            {(pixelReport?.palette?.has_ai_noise_warning || colours?.has_ai_noise_warning) && <details className="analysis-colour-warning">
              <summary><AlertTriangle size={15} />Phát hiện màu trung gian — xem chi tiết</summary>
              <p>Ảnh có {pixelReport?.palette?.raw_colors_count ?? colours?.raw_colors_count} màu thô. Kết quả phân tích đã tách màu trên lưới khỏi màu trung gian và viền mờ; hãy kiểm tra bảng màu trước khi dùng.</p>
            </details>}
            {swatches.length > 0 && <div className="analysis-swatch-section"><h3>Màu chủ đạo</h3><ul className="analysis-swatch-list">
              {swatches.map((item, index) => { const hex = typeof item === 'string' ? item : item.hex_code || item.hex;
                return <li key={`${hex}-${index}`}><span style={{ backgroundColor: hex }} /><code>{hex}</code></li>; })}
            </ul></div>}
            {colours?.total_colors > 0 && <details className="analysis-details analysis-colour-details"><summary>Xem chi tiết phân tích màu sắc</summary>
              <PaletteMetricsSection paletteMetrics={colours} />
            </details>}
          </> : <div className="analysis-empty analysis-result-empty"><Palette size={30} /><h3>{busy ? 'Đang phân tích bảng màu' : reference ? 'Sẵn sàng phân tích màu' : 'Chưa có ảnh để phân tích'}</h3>
            <p>{reference ? 'Bấm Phân tích màu để xem màu chủ đạo và các chỉ số đo được.' : 'Nạp ảnh tham chiếu trước. Bảng màu sẽ hiển thị sau khi phân tích.'}</p>
          </div>}
        </>}
      </div>
      <footer className="analysis-pane-footer analysis-result-footer"><span>{tab === 'dimensions' ? 'Số đo được dùng khi tạo và chuẩn hoá ảnh.' : 'Màu được phân tích từ ảnh tham chiếu hiện tại.'}</span>
        {tab === 'colours' && reference && onTransferToWorkspace && <button type="button" className="analysis-tool-button" disabled={busy} onClick={handleSendToWorkspace}><ArrowRight size={14} />Mở Workspace</button>}
      </footer>
    </section>
  </div>;
}
