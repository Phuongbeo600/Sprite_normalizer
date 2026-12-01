// 1. THƯ VIỆN NỀN TẢNG (Phiên chỉ tồn tại trong dự án đang mở)
import React, { createContext, useContext, useRef, useState, useEffect } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không gọi API tạo ảnh khi mở bản lưu)
import { listAiSessions } from './aiSessionApi.js';
import { buildSessionSnapshot, hydrateSession } from './sessionData.js';
// 4. ĐỊNH DẠNG GIAO DIỆN (Không sử dụng)

const AiSessionContext = createContext(null);
export const useAiSession = () => useContext(AiSessionContext);

export function AiSessionProvider({ projectId, onSelectTab, children }) {
  const [restoreRequest, setRestoreRequest] = useState(null);
  const [savedSession, setSavedSession] = useState(null);
  const [savedSnapshot, setSavedSnapshot] = useState('');
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [sessions, setSessions] = useState([]);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [sessionsError, setSessionsError] = useState('');
  const [restoreError, setRestoreError] = useState('');
  const [opening, setOpening] = useState(false);
  const pending = useRef(null);
  useEffect(() => () => pending.current?.abort(), []);

  // Tải một lần danh sách tóm tắt phiên theo dự án để dùng chung cho thư viện và kiểm tra trùng tên sơ bộ
  useEffect(() => {
    if (!projectId) return undefined;
    const controller = new AbortController();
    setSessionsLoading(true);
    setSessionsError('');
    listAiSessions(projectId, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        if (!Array.isArray(data)) throw new Error('Danh sách phiên không hợp lệ.');
        setSessions(data);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setSessionsError(cause.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setSessionsLoading(false);
      });
    return () => controller.abort();
  }, [projectId, refreshVersion]);

  const reloadSessions = () => setRefreshVersion((value) => value + 1);

  const openSession = async (session) => {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const timer = setTimeout(() => { setRestoreError('Mở bản lưu quá thời gian chờ. Vui lòng thử lại.'); controller.abort(); }, 30000);
    setOpening(true); setRestoreError('');
    try {
      const restored = await hydrateSession(session, projectId, controller.signal);
      if (controller.signal.aborted) return false;
      setRestoreRequest({ ...restored, token: Symbol('restore') });
      setSavedSession({ id: session.id, name: session.name });
      setSavedSnapshot(buildSessionSnapshot({
        prompt: restored.session?.prompt || '',
        referenceImage: restored.referenceImage || null,
        generatedGallery: restored.gallery || [],
      }));
      onSelectTab('image_gen');
      return true;
    } catch (error) {
      if (!controller.signal.aborted) setRestoreError(error.message);
      return false;
    } finally { clearTimeout(timer); if (pending.current === controller) setOpening(false); }
  };
  const saved = (session, snapshot = '') => {
    setSavedSession({ id: session.id, name: session.name });
    setSavedSnapshot(snapshot);
    setRefreshVersion((value) => value + 1);
  };
  return <AiSessionContext.Provider value={{
    projectId, restoreRequest, savedSession, savedSnapshot, saved,
    sessions, sessionsLoading, sessionsError, reloadSessions,
    refreshVersion, openSession, opening, restoreError,
  }}>{children}</AiSessionContext.Provider>;
}
