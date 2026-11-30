// 1. THƯ VIỆN NỀN TẢNG REACT (Vòng đời và trạng thái tài khoản)
import React, { useCallback, useEffect, useRef, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API, ngữ cảnh và thông báo)
import { fetchAiMode, saveAiMode } from './aiModeApi';
import { AiModeContext } from './useAiMode';
import { AI_ONLINE_NOT_CONFIGURED } from '../../constants/aiModes';
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/**
 * Đồng bộ một nguồn trạng thái AI cho toàn ứng dụng, khởi tạo lại khi đổi tài khoản.
 * @param {Object} props Nội dung ứng dụng đã đăng nhập.
 * @returns {React.ReactElement} Ngữ cảnh chế độ đã được backend xác nhận.
 */
export default function AiModeProvider({ children }) {
  const [mode, setMode] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const loadRef = useRef(null);
  const saveRef = useRef(null);

  /** Tải lại cấu hình từ backend, hủy lượt đọc trước nếu còn chờ. */
  const reload = useCallback(async () => {
    loadRef.current?.abort();
    const controller = new AbortController();
    loadRef.current = controller;
    setLoading(true);
    setError('');
    try {
      const data = await fetchAiMode(controller.signal);
      if (!controller.signal.aborted) setMode(data.ai_mode);
    } catch (err) {
      if (!controller.signal.aborted) setError(err.message || 'Không thể đọc chế độ AI.');
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    reload();
    return () => {
      loadRef.current?.abort();
      saveRef.current?.abort();
    };
  }, [reload]);

  /** Chỉ cập nhật giao diện sau khi backend lưu thành công, tránh lưu chồng nhau. */
  const changeMode = async (nextMode) => {
    if (loading || saveRef.current || nextMode === mode) return;
    const controller = new AbortController();
    saveRef.current = controller;
    setSaving(true);
    setError('');
    try {
      const data = await saveAiMode(nextMode, controller.signal);
      if (!controller.signal.aborted) setMode(data.ai_mode);
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err.message || 'Không thể lưu chế độ AI.');
        // Không suy đoán trạng thái DB nếu request đã gửi nhưng mất phản hồi.
        setMode(null);
      }
    } finally {
      if (!controller.signal.aborted) {
        setSaving(false);
        saveRef.current = null;
      }
    }
  };

  const unavailableMessage = loading ? 'Đang đọc chế độ AI...'
    : !mode ? 'Chưa đọc được chế độ AI. Vui lòng tải lại cấu hình trong Cài đặt.'
      : mode === 'online' ? AI_ONLINE_NOT_CONFIGURED : '';
  return (
    <AiModeContext.Provider value={{ mode, loading, saving, error, reload, changeMode, unavailableMessage }}>
      {children}
    </AiModeContext.Provider>
  );
}
