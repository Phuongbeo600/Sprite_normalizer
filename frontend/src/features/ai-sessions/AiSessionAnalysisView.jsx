// 1. THƯ VIỆN NỀN TẢNG (Trình bày dữ liệu phân tích phiên AI)
import React from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không phụ thuộc logic ngoài)
// 4. ĐỊNH DẠNG GIAO DIỆN (Kế thừa ai-sessions.css)

const ANATOMY_LABELS = {
  body_height: 'Chiều cao toàn thân',
  head_height: 'Chiều cao đầu',
  head_width: 'Chiều rộng đầu',
  torso_height: 'Chiều cao thân',
  torso_width: 'Chiều rộng thân',
  shoulder_width: 'Chiều rộng vai',
  hip_width: 'Chiều rộng hông',
  arm_length: 'Chiều dài tay',
  arm_width: 'Độ dày tay',
  leg_length: 'Chiều dài chân',
  leg_width: 'Độ dày chân',
};

const FIELD_LABELS = {
  native_size_wh: 'Kích thước ảnh gốc',
  color_count: 'Tổng số màu',
  total_colors: 'Tổng số màu',
  raw_colors_count: 'Màu thô ban đầu',
  clean_colors_count: 'Màu Pixel Art chuẩn',
  ai_intermediate_colors: 'Màu trung gian (AI)',
  has_ai_noise_warning: 'Cảnh báo nhiễu AI',
  master_color_prompt: 'Mô tả bảng màu chuẩn',
  grid: 'Lưới pixel',
  palette: 'Bảng màu quét được',
  outline: 'Đường viền',
  pixel_size: 'Kích thước ô pixel',
  logical_width: 'Chiều rộng logic',
  logical_height: 'Chiều cao logic',
  width: 'Chiều rộng',
  height: 'Chiều cao',
  confidence: 'Độ tin cậy',
  is_pixel_art: 'Chuẩn Pixel Art',
};

function formatScalar(value) {
  if (value == null) return 'Chưa có dữ liệu';
  if (typeof value === 'boolean') return value ? 'Có' : 'Không';
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : value.toFixed(2).replace(/\.00$/, '');
  return String(value);
}

function formatDimension(wh) {
  if (!Array.isArray(wh) || wh.length < 2) return null;
  return `${wh[0]} × ${wh[1]} px`;
}

function formatFieldLabel(key) {
  return FIELD_LABELS[key] || ANATOMY_LABELS[key] || key.replaceAll('_', ' ');
}

/** Hiển thị danh sách key-value phẳng (1 cột nhãn cố định + 1 cột giá trị rộng rãi, không thụt lề lồng nhau). */
function FlatMetricList({ data }) {
  if (!data || typeof data !== 'object') return null;
  const entries = Object.entries(data).filter(([, v]) => v !== undefined && v !== null);
  if (!entries.length) return <p className="ai-session-muted">Chưa có dữ liệu chi tiết.</p>;

  return (
    <div className="ai-analysis-kv-grid">
      {entries.map(([key, value]) => {
        if (Array.isArray(value) && value.length === 2 && value.every((n) => typeof n === 'number')) {
          return (
            <div className="ai-analysis-kv-item" key={key}>
              <span>{formatFieldLabel(key)}</span>
              <strong>{value[0]} × {value[1]} px</strong>
            </div>
          );
        }
        if (typeof value === 'object') {
          return (
            <div className="ai-analysis-kv-item is-wide" key={key}>
              <span>{formatFieldLabel(key)}</span>
              <details className="ai-analysis-inline-details">
                <summary>Xem {Array.isArray(value) ? `${value.length} mục` : `${Object.keys(value).length} thuộc tính`}</summary>
                <pre className="ai-analysis-json-pre">{JSON.stringify(value, null, 2)}</pre>
              </details>
            </div>
          );
        }
        return (
          <div className="ai-analysis-kv-item" key={key}>
            <span>{formatFieldLabel(key)}</span>
            <strong>{formatScalar(value)}</strong>
          </div>
        );
      })}
    </div>
  );
}

/**
 * Hiển thị toàn bộ dữ liệu phân tích đã lưu (kích thước, số đo giải phẫu, bảng màu, đặc điểm pixel art)
 * theo bố cục thẻ phẳng, dễ đọc và không tự suy diễn dữ liệu còn thiếu.
 *
 * @param {Object} props Chứa `analysisData` đã chụp từ phiên phân tích.
 * @returns {React.ReactElement} Giao diện trình bày kết quả phân tích gọn gàng.
 */
export default function AiSessionAnalysisView({ analysisData }) {
  if (!analysisData || typeof analysisData !== 'object') {
    return <p className="ai-session-muted">Chưa có dữ liệu kích thước, số đo hoặc màu sắc được lưu.</p>;
  }

  const profile = analysisData.profile_data || {};
  const palette = profile.palette_metrics || null;
  const pixelReport = profile.pixel_art_report || null;
  const manual = profile.manual_region_measurements || null;
  const autoRegions = profile.region_measurements || null;
  const metrics = analysisData.metrics || null;

  const sizeText = formatDimension(analysisData.native_size_wh) || formatDimension(manual?.image_size_px);
  const colorCount = analysisData.color_count ?? palette?.total_colors ?? pixelReport?.palette?.total_colors ?? null;
  const manualEntries = Object.entries(manual?.measurements || {});
  const dominantColors = Array.isArray(palette?.dominant_colors) ? palette.dominant_colors : [];

  const technicalPayload = manual ? {
    schema_version: manual.schema_version,
    image_size_px: manual.image_size_px,
    keypoints_count: Array.isArray(manual.keypoints) ? manual.keypoints.length : 0,
    raw_anatomy_metrics: manual.raw_anatomy_metrics,
    keypoints: manual.keypoints,
  } : null;

  return (
    <div className="ai-analysis-stack">
      {/* 1. Dải tóm tắt nhanh 3 chỉ số cốt lõi */}
      <div className="ai-analysis-summary-grid">
        <div className="ai-analysis-stat-card">
          <span>Kích thước ảnh</span>
          <strong>{sizeText || 'Chưa xác định'}</strong>
        </div>
        <div className="ai-analysis-stat-card">
          <span>Số màu</span>
          <strong>{colorCount != null ? `${colorCount} màu` : 'Chưa đo'}</strong>
        </div>
        <div className="ai-analysis-stat-card">
          <span>Số đo giải phẫu</span>
          <strong>{manualEntries.length > 0 ? `${manualEntries.length} chỉ số` : autoRegions ? 'Có số đo tự động' : 'Chưa đo'}</strong>
        </div>
      </div>

      {/* 2. Khối số đo giải phẫu thủ công (Point-to-Point) */}
      {manual && (
        <div className="ai-analysis-panel">
          <div className="ai-analysis-panel-head">
            <h4>Số đo thủ công</h4>
            {manual.schema_version && <span className="ai-analysis-chip">{manual.schema_version}</span>}
          </div>

          {manualEntries.length > 0 ? (
            <div className="ai-analysis-measure-grid">
              {manualEntries.map(([key, item]) => {
                const isOccluded = Boolean(item?.occluded || item?.status === 'occluded' || item?.value_px == null);
                return (
                  <div className="ai-analysis-measure-card" key={key}>
                    <span>{ANATOMY_LABELS[key] || formatFieldLabel(key)}</span>
                    <strong className={isOccluded ? 'is-muted' : ''}>
                      {isOccluded ? 'Bị che' : `${formatScalar(item.value_px)} px`}
                    </strong>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="ai-session-muted">Chưa có điểm đo thủ công nào.</p>
          )}

          {manual.prompt_notes && (
            <div className="ai-analysis-note-box">
              <span>Ghi chú tỷ lệ cho prompt</span>
              <p>{manual.prompt_notes}</p>
            </div>
          )}

          {technicalPayload && (
            <details className="ai-analysis-tech-details">
              <summary>Xem chi tiết kỹ thuật (keypoints &amp; dữ liệu thô)</summary>
              <pre className="ai-analysis-json-pre">{JSON.stringify(technicalPayload, null, 2)}</pre>
            </details>
          )}
        </div>
      )}

      {/* 3. Khối bảng màu chủ đạo */}
      {palette && (
        <div className="ai-analysis-panel">
          <div className="ai-analysis-panel-head">
            <h4>Bảng màu phân tích</h4>
            {palette.total_colors != null && <span className="ai-analysis-chip">{palette.total_colors} màu</span>}
          </div>
          {dominantColors.length > 0 ? (
            <div className="ai-analysis-swatch-grid">
              {dominantColors.slice(0, 16).map((color, idx) => {
                const hex = color.hex_code || color.hex || '#000000';
                return (
                  <div className="ai-analysis-swatch" key={`${hex}-${idx}`}>
                    <span className="ai-analysis-swatch-color" style={{ backgroundColor: hex }} aria-hidden="true" />
                    <div className="ai-analysis-swatch-meta">
                      <strong>{hex}</strong>
                      {color.percentage != null && <span>{formatScalar(color.percentage)}%</span>}
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <FlatMetricList data={palette} />
          )}
        </div>
      )}

      {/* 4. Các khối bổ sung nếu có dữ liệu (Đặc điểm Pixel Art / Số đo tự động / Metrics) */}
      {pixelReport && (
        <div className="ai-analysis-panel">
          <div className="ai-analysis-panel-head">
            <h4>Đặc điểm Pixel Art</h4>
          </div>
          <FlatMetricList data={pixelReport} />
        </div>
      )}

      {autoRegions && (
        <div className="ai-analysis-panel">
          <div className="ai-analysis-panel-head">
            <h4>Số đo tự động</h4>
          </div>
          <FlatMetricList data={autoRegions} />
        </div>
      )}

      {metrics && (
        <div className="ai-analysis-panel">
          <div className="ai-analysis-panel-head">
            <h4>Thông số hình học</h4>
          </div>
          <FlatMetricList data={metrics} />
        </div>
      )}
    </div>
  );
}
