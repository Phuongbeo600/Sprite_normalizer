// 1. THƯ VIỆN NỀN TẢNG (Quản lý phiên làm việc React)
import { useState, useEffect, useRef } from "react";

// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Dữ liệu và yêu cầu của tính năng)
import { requestAnalysis } from './analysisApi';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/** Sở hữu trạng thái và thao tác của phiên đo đạc Python hiện tại. */
export function useAnalysisSession({ restoreRequest = null } = {}) {
  // ========================================================
  // TRẠNG THÁI ẢNH THAM CHIẾU & ĐO ĐẠC MÀU SẮC
  // ========================================================
  const [reference, setReference] = useState(null);
  const [referenceSize, setReferenceSize] = useState(null);
  const [restoredColorCount, setRestoredColorCount] = useState(null);
  const [referenceSizeError, setReferenceSizeError] = useState('');
  const referenceVersion = useRef(0);

  // Trạng thái dữ liệu đo đạc giải phẫu hình học
  const [metrics, setMetrics] = useState(null);
  const [colorError, setColorError] = useState('');
  const [localAction, setLocalAction] = useState(null);

  const [profileData, setProfileData] = useState({
    palette_metrics: null,
    pixel_art_report: null,
    region_measurements: null,
    manual_region_measurements: null,
  });

  // Nạp nguyên bộ kết quả đã lưu; tăng phiên bản để kết quả đo cũ không ghi đè.
  useEffect(() => {
    if (!restoreRequest) return;
    referenceVersion.current += 1;
    const analysis = restoreRequest.session.analysis_snapshot ?? restoreRequest.session.analysis_data ?? {};
    const file = 'analysisFile' in restoreRequest ? restoreRequest.analysisFile : restoreRequest.referenceFile;
    setReference(file ? { file, name: file.name, url: URL.createObjectURL(file) } : null);
    setReferenceSize(analysis.native_size_wh || null);
    setRestoredColorCount(analysis.color_count ?? null);
    setReferenceSizeError('');
    setMetrics(analysis.metrics || null);
    setProfileData({ palette_metrics: null, pixel_art_report: null, region_measurements: null,
      manual_region_measurements: null, ...(analysis.profile_data || {}) });
    setColorError(''); setLocalAction(null);
  }, [restoreRequest?.token]);

  // Dọn dẹp bộ nhớ URL tạm và tự động đọc kích thước pixel gốc (W × H) của ảnh mẫu
  useEffect(() => {
    if (!reference?.url) {
      return undefined;
    }
    let cancelled = false;
    const version = referenceVersion.current;
    let preview = null;
    if (typeof Image !== 'undefined') {
      preview = new Image();
      preview.onload = () => {
        if (!cancelled && version === referenceVersion.current && preview.naturalWidth > 0 && preview.naturalHeight > 0) {
          setReferenceSize([preview.naturalWidth, preview.naturalHeight]);
        }
      };
      preview.onerror = () => {
        if (!cancelled && version === referenceVersion.current) {
          setReferenceSize(null);
          setReferenceSizeError('Không đọc được kích thước ảnh Phân tích. Vui lòng chọn lại ảnh hợp lệ.');
        }
      };
      preview.src = reference.url;
    }
    return () => {
      cancelled = true;
      if (preview) {
        preview.onload = null;
        preview.onerror = null;
      }
      URL.revokeObjectURL(reference.url);
    };
  }, [reference]);

  /**
   * Xử lý nạp ảnh nhân vật mẫu từ máy tính của người dùng.
   * 
   * @param {React.ChangeEvent<HTMLInputElement>} event Sự kiện chọn tệp.
   */
  const handleReferenceChange = (event) => {
    const file = event.target.files[0];
    if (file) {
      referenceVersion.current += 1;
      setRestoredColorCount(null);
      setReferenceSize(null);
      setReferenceSizeError('');
      setReference({
        file,
        name: file.name,
        url: URL.createObjectURL(file),// tạo một đường dẫn từ file nhị phân được lưu trong ram
      });
      setMetrics(null);
      setColorError('');
      setProfileData({
        palette_metrics: null,
        pixel_art_report: null,
        region_measurements: null,
        manual_region_measurements: null,
      });
    }
    event.target.value = '';
  };

  /**
   * Chạy phân tích bảng màu cục bộ bằng thuật toán Python.
   * 
   * @param {'colors'} [action='colors'] Phép đo Python được yêu cầu.
   */
  const handleLocalMeasure = async (action = 'colors') => {
    if (!reference || localAction || action !== 'colors') return; //reference là biến lưu nạp ảnh , localAction lưu trạng thái đo đạc hiện tại
    const version = referenceVersion.current; // kiểm tra xem nếu người dùng đột ngột huỷ ảnh đang nạp mà nạp ảnh khác thì tính lại
    setLocalAction('colors');// đánh dấu trên màn hình là đang làm
    setColorError('');
    try {
      const result = await requestAnalysis(reference.file, '/api/analyze-colors');
      if (version !== referenceVersion.current) return;
      setProfileData((previous) => ({ ...previous, ...result }));
    } catch (error) {
      if (version === referenceVersion.current) setColorError(error.message);
    } finally {
      if (version === referenceVersion.current) setLocalAction(null);
    }
  };

  const palette = profileData.palette_metrics;
  const pixelReport = profileData.pixel_art_report;
  const progress = localAction === 'colors' ? 'Đang phân tích màu bằng Python…' : '';

  return {
    reference,
    restoredColorCount,
    referenceSizeError,
    referenceSize,
    metrics,
    colorError,
    localAction,
    profileData,
    setProfileData,
    handleReferenceChange,
    handleLocalMeasure,
    palette,
    pixelReport,
    progress,
  };
}
