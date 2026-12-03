// 1. THƯ VIỆN NỀN TẢNG (Phiên chỉ tồn tại trong dự án đang mở)
import React, { createContext, useContext, useRef, useState, useEffect } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không gọi API tạo ảnh khi mở bản lưu)
import { listAiSessions, deleteAiSession } from './aiSessionApi.js';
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
  const [deleting, setDeleting] = useState(false);
  const [savingSession, setSavingSession] = useState(false);
  const mutation = useRef(null);
  const [analysisDraft, setAnalysisDraft] = useState({ image: null, data: {}, loading: false, error: '' });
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
    if (mutation.current) return false;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const timer = setTimeout(() => { setRestoreError('Mở bản lưu quá thời gian chờ. Vui lòng thử lại.'); controller.abort(); }, 30000);
    setOpening(true); setRestoreError('');
    try {
      const restored = await hydrateSession(session, projectId, controller.signal);
      if (controller.signal.aborted) return false;
      setRestoreRequest({ ...restored, token: Symbol('restore') });
      const restoredAnalysis = { image: restored.analysisImage || null, data: session.analysis_snapshot ?? session.analysis_data ?? {}, loading: false, error: '' };
      setAnalysisDraft(restoredAnalysis);
      setSavedSession({ id: session.id, name: session.name });
      setSavedSnapshot(buildSessionSnapshot({
        prompt: restored.session?.prompt || '',
        referenceImage: restored.referenceImage || null,
        generatedGallery: restored.gallery || [],
        analysisDraft: restoredAnalysis,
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
  const removeSession = async (id) => {
    if (opening || mutation.current) return false;
    mutation.current = 'delete';
    setDeleting(true);
    try {
      const result = await deleteAiSession(projectId, id);
      if (Number(result.id) !== Number(id) || Number(result.project_id) !== Number(projectId)) throw new Error('Phản hồi xoá phiên không hợp lệ.');
      setSessions((items) => items.filter((item) => Number(item.id) !== Number(id)));
      if (Number(savedSession?.id) === Number(id)) {
        setSavedSession(null);
        setSavedSnapshot('');
        setRestoreRequest(null);
      }
      reloadSessions();
      return true;
    } finally { mutation.current = null; setDeleting(false); }
  };
  // Một khoá dùng chung để phản hồi lưu chậm không khôi phục ID của phiên vừa xoá.
  const beginSave = () => {
    if (opening || mutation.current) return false;
    mutation.current = 'save';
    setSavingSession(true);
    return true;
  };
  const endSave = () => {
    if (mutation.current === 'save') { mutation.current = null; setSavingSession(false); }
  };
  return <AiSessionContext.Provider value={{
    projectId, restoreRequest, savedSession, savedSnapshot, saved,
    sessions, sessionsLoading, sessionsError, reloadSessions,
    refreshVersion, openSession, opening, restoreError,
    analysisDraft, setAnalysisDraft, removeSession, deleting,
    savingSession, beginSave, endSave,
  }}>{children}</AiSessionContext.Provider>;
}
