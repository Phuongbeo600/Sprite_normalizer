// 1. THƯ VIỆN NỀN TẢNG (Đồng bộ ảnh gốc và số đo theo vòng đời React)
import { useEffect, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không sử dụng)
// 4. CẤU HÌNH (Không gửi ảnh sang AI hoặc tự lưu CSDL)

/** Cung cấp bản nháp Phân tích độc lập; huỷ kết quả đọc ảnh cũ khi đổi file. */
export function useAnalysisDraft({ reference, referenceSize, metrics, profileData, restoredColorCount, referenceSizeError = '', onChange }) {
  const file = reference?.file || null;
  const [source, setSource] = useState({ file: null, image: null, error: '' });
  useEffect(() => {
    if (!file) { setSource({ file: null, image: null, error: '' }); return undefined; }
    let canceled = false;
    const reader = new FileReader();
    reader.onload = () => { if (!canceled) setSource({ file, image: reader.result, error: '' }); };
    reader.onerror = () => { if (!canceled) setSource({ file, image: null, error: 'Không đọc được ảnh gốc Phân tích. Hãy chọn lại ảnh trước khi lưu phiên.' }); };
    reader.readAsDataURL(file);
    return () => { canceled = true; if (reader.readyState === 1) reader.abort(); };
  }, [file]);

  useEffect(() => {
    if (!onChange) return;
    const matches = source.file === file;
    const error = (matches ? source.error : '') || referenceSizeError;
    onChange({ image: matches ? source.image : null, loading: !matches || Boolean(file && !referenceSize && !error), error,
      data: { native_size_wh: referenceSize || null, metrics: metrics || null,
        profile_data: profileData,
        color_count: profileData?.palette_metrics?.total_colors ?? profileData?.pixel_art_report?.palette?.total_colors ?? restoredColorCount ?? null } });
  }, [file, source, referenceSize, metrics, profileData, restoredColorCount, referenceSizeError, onChange]);
}
