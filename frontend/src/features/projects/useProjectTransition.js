// 1. THƯ VIỆN NỀN TẢNG REACT (Trạng thái và vòng đời yêu cầu)
import { useCallback, useEffect, useRef, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Đọc cấu hình dự án)
import { getProjectApiConfig } from '../../shared/api/projectApiConfig';
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Thời gian chờ dùng chung)
import { PROJECT_OPEN_TIMEOUT_MS, PROJECT_TRANSITION_EXIT_MS, PROJECT_TRANSITION_MIN_MS } from '../../constants/projectTransition';

/**
 * Chờ có thể hủy, không để bộ đếm sống sau khi đóng màn chuyển cảnh.
 * @param {number} duration Thời gian chờ; signal tín hiệu hủy yêu cầu.
 * @returns {Promise<void>} Hoàn tất khi đủ thời gian hoặc từ chối khi bị hủy.
 */
function waitForTransition(duration, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) { reject(new DOMException('Đã hủy mở dự án.', 'AbortError')); return; }
    const abort = () => {
      clearTimeout(timer);
      signal.removeEventListener('abort', abort);
      reject(new DOMException('Đã hủy mở dự án.', 'AbortError'));
    };
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', abort);
      resolve();
    }, duration);
    signal.addEventListener('abort', abort, { once: true });
  });
}

/**
 * Điều phối một lần mở dự án, chỉ chuyển vào sau khi cấu hình đã sẵn sàng.
 * @param {Object} options userId tài khoản hiện tại; onReady cập nhật dự án cùng cờ AI.
 * @returns {Object} Màn chuyển cảnh, thao tác mở và thao tác hủy.
 */
export function useProjectTransition({ userId, onReady }) {
  const [transition, setTransition] = useState(null);
  const requestRef = useRef(null);

  /** Hủy yêu cầu và bỏ lớp phủ khi người dùng rời luồng mở dự án. */
  const cancelTransition = useCallback(() => {
    requestRef.current?.abort();
    requestRef.current = null;
    setTransition(null);
  }, []);

  useEffect(() => {
    cancelTransition();
    return () => {
      requestRef.current?.abort();
      requestRef.current = null;
    };
  }, [userId, cancelTransition]);

  /** @param {Object} project Dự án được bấm mở. @returns {Promise<void>} Hoàn tất chuyển cảnh. */
  const openProject = async (project) => {
    if (!project?.id || requestRef.current) return;
    const controller = new AbortController();
    requestRef.current = controller;
    setTransition({ project, phase: 'loading', error: '' });
    let timedOut = false;
    const timeout = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, PROJECT_OPEN_TIMEOUT_MS);
    try {
      const configPromise = getProjectApiConfig(project.id, { signal: controller.signal })
        .then(async (response) => {
          const result = await response.json();
          if (!response.ok || !result.data) {
            throw new Error(typeof result.detail === 'string' ? result.detail : 'Không thể đọc cấu hình dự án. Vui lòng thử lại.');
          }
          return result.data;
        });
      const [config] = await Promise.all([
        configPromise, waitForTransition(PROJECT_TRANSITION_MIN_MS, controller.signal),
      ]);
      clearTimeout(timeout);
      if (controller.signal.aborted) return;
      onReady(project, config.ai_enabled !== false);
      setTransition({ project, phase: 'leaving', error: '' });
      await waitForTransition(PROJECT_TRANSITION_EXIT_MS, controller.signal);
      if (!controller.signal.aborted) setTransition(null);
    } catch (error) {
      if (requestRef.current !== controller) return;
      controller.abort();
      setTransition({ project, phase: 'error', error: timedOut
        ? 'Mở dự án quá thời gian chờ. Vui lòng quay lại và thử lại.'
        : 'Không thể mở dự án. Kiểm tra kết nối rồi thử lại.' });
    } finally {
      clearTimeout(timeout);
      if (requestRef.current === controller) requestRef.current = null;
    }
  };

  return { transition, openProject, cancelTransition };
}
