// 1. THƯ VIỆN NỀN TẢNG (Chuyển đổi bản chụp dữ liệu)
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API ảnh hiện có)
import { getAuthHeaders } from '../../shared/api/authHeaders.js';
import { readImageDataUrl } from './aiSessionApi.js';
// 4. CẤU HÌNH (Không lưu gợi ý nâng cao hay thông tin xác thực)

export function buildSessionSnapshot({ prompt = '', referenceImage = null, generatedGallery = [], analysisDraft = null } = {}) {
  const outputIds = [...new Set(
    (generatedGallery || [])
      .filter((item) => item?.saved_to_project && item?.saved_sprite_id)
      .map((item) => Number(item.saved_sprite_id))
  )];
  return JSON.stringify({
    prompt: typeof prompt === 'string' ? prompt : '',
    referenceImage: referenceImage || null,
    analysisImage: analysisDraft?.image || null,
    analysisSnapshot: analysisDraft ? normalizeAnalysisSnapshot(analysisDraft.data) : null,
    outputIds,
  });
}

export function buildSessionPayload({ name, prompt, referenceImage, anatomyData, generatedGallery, analysisDraft }) {
  const analysis = anatomyData?.analysis_data || {
    native_size_wh: anatomyData?.native_size_wh || null,
    metrics: anatomyData?.metrics || null,
    profile_data: {
      region_measurements: anatomyData?.region_measurements || null,
      manual_region_measurements: anatomyData?.manual_region_measurements || null,
    },
    color_count: anatomyData?.color_count || null,
  };
  return {
    name: name.trim(), prompt, analysis_data: referenceImage ? analysis : null,
    // TODO(BE): Lưu/tái sử dụng ảnh này bằng hash, trả reference_sprite_id; không chép ảnh kết quả.
    reference_image: referenceImage || null,
    ...(analysisDraft ? { analysis_image: analysisDraft.image || null, analysis_snapshot: analysisDraft.data || {} } : {}),
    output_sprite_ids: [...new Set((generatedGallery || []).filter((item) => item.saved_to_project && item.saved_sprite_id)
      .map((item) => item.saved_sprite_id))],
  };
}

export function anatomyFromSession(session) {
  const analysis = session.analysis_data || {};
  const profile = analysis.profile_data || {};
  return { native_size_wh: analysis.native_size_wh || null, metrics: analysis.metrics || null,
    region_measurements: profile.region_measurements || null,
    manual_region_measurements: profile.manual_region_measurements || null,
    color_count: analysis.color_count || profile.palette_metrics?.total_colors || null,
    analysis_data: analysis };
}

/** Khôi phục chỉ từ các ID thuộc dự án, không tự gọi phân tích hoặc tạo ảnh. */
export async function hydrateSession(session, projectId, signal) {
  if (Number(session.project_id) !== Number(projectId)) throw new Error('Bản lưu không thuộc dự án đang mở.');
  const warnings = [];
  const imageUrl = (id, variant) => `/api/sprites/${id}/${variant}?project_id=${projectId}`;
  const referenceImage = session.reference_sprite_id
    ? await readImageDataUrl(imageUrl(session.reference_sprite_id, 'raw'), signal) : null;
  if (!referenceImage && session.reference_sprite_id) warnings.push('Ảnh tham chiếu không còn trong kho.');
  // Phiên cũ giữ cách khôi phục cũ; phiên mới không lấy ảnh Tạo ảnh thay cho ảnh Phân tích bị thiếu.
  const separateAnalysis = session.analysis_snapshot != null;
  const analysisImage = separateAnalysis
    ? (session.analysis_sprite_id ? await readImageDataUrl(imageUrl(session.analysis_sprite_id, 'raw'), signal) : null)
    : referenceImage;
  if (separateAnalysis && session.analysis_sprite_id && !analysisImage) warnings.push('Ảnh Phân tích không còn trong kho.');
  const gallery = [];
  for (const output of session.outputs || []) {
    if (!output.has_raw && !output.has_processed) { warnings.push('Một ảnh kết quả không còn trong kho.'); continue; }
    const raw = output.has_raw ? await readImageDataUrl(imageUrl(output.id, 'raw'), signal) : null;
    const processed = output.has_processed ? await readImageDataUrl(imageUrl(output.id, 'processed'), signal) : null;
    if (!raw && !processed) { warnings.push('Một ảnh kết quả không còn trong kho.'); continue; }
    const frames = [];
    if (processed && output.frame_count > 0) {
      const response = await fetch(`/api/sprites/${output.id}/frames`, { headers: getAuthHeaders(), signal });
      if (!response.ok) throw new Error('Không thể tải các frame của ảnh đã lưu.');
      const body = await response.json();
      for (const frame of body.frames || []) {
        const data = await readImageDataUrl(`/api/sprites/frames/${frame.id}/image`, signal);
        if (data) frames.push({ id: String(frame.id), name: frame.frame_name, data_url: data, b64_data: data.split(',')[1] });
      }
    }
    const data = raw || processed;
    gallery.push({ id: `saved-${output.id}`, saved_sprite_id: output.id, saved_to_project: true,
      has_raw: Boolean(raw), data_url: data, b64_data: data.split(',')[1],
      post_processing: processed ? { status: 'success', sheet_data_url: processed,
        sheet_b64_data: processed.split(',')[1], frames, rows: 3, columns: 5 } : null });
  }
  const referenceFile = dataUrlToFile(referenceImage, 'reference.png');
  const analysisFile = dataUrlToFile(analysisImage, 'analysis.png');
  return { session, referenceImage, referenceFile, analysisImage, analysisFile, gallery, warnings };
}

/** Tạo File để khôi phục ảnh của đúng tab từ dữ liệu đã đọc qua API có xác thực. */
function dataUrlToFile(dataUrl, name) {
  if (!dataUrl) return null;
  const mime = dataUrl.slice(5, dataUrl.indexOf(';'));
  const bytes = Uint8Array.from(atob(dataUrl.split(',')[1]), (character) => character.charCodeAt(0));
  return new File([bytes], name, { type: mime });
}

/** Chuẩn hoá trường mặc định để mở bản lưu không bị nhận nhầm là vừa sửa số đo. */
function normalizeAnalysisSnapshot(data = {}) {
  const profile = data?.profile_data || {};
  return { ...data, native_size_wh: data?.native_size_wh || null, metrics: data?.metrics || null,
    profile_data: { palette_metrics: null, pixel_art_report: null, region_measurements: null, manual_region_measurements: null, ...profile },
    color_count: profile.palette_metrics?.total_colors ?? profile.pixel_art_report?.palette?.total_colors ?? data?.color_count ?? null };
}
