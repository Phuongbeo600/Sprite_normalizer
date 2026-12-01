// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý trạng thái)
// ========================================================
import { useEffect, useRef, useState } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// (Không có phụ thuộc bên ngoài)

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (API dịch thuật offline Backend)
// ========================================================
import { requestTranslatePrompt } from './imageGenerationApi';
import { useAiMode } from '../ai-settings/useAiMode';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & CẤU HÌNH (Hai bộ đệm RAM tách biệt cho Local và Online)
// ========================================================
export const VIETNAMESE_CHAR_PATTERN = /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]/i;
const MAX_TRANSLATION_CACHE_ENTRIES = 256;
// Hai bộ đệm RAM hoàn toàn tách biệt: Local (Argos) không bao giờ dùng chung dữ liệu với Online (Groq)
const localTranslationCache = new Map();
const onlineTranslationCache = new Map();

/** Trả về đúng Map bộ đệm RAM theo chế độ AI hiện tại ('online' hoặc 'local'). */
function getCacheStoreForMode(mode) {
  return mode === 'online' ? onlineTranslationCache : localTranslationCache;
}

/** Lưu cặp dịch vào đúng bộ đệm RAM của chế độ tương ứng theo giới hạn LRU cố định. */
function saveCacheEntry(cacheStore, key, value) {
  if (cacheStore.has(key)) cacheStore.delete(key);
  if (cacheStore.size >= MAX_TRANSLATION_CACHE_ENTRIES) {
    const oldestKey = cacheStore.keys().next().value;
    cacheStore.delete(oldestKey);
  }
  cacheStore.set(key, value);
}

/**
 * Ưu tiên lấy bản tiếng Anh đã lưu trong RAM nếu văn bản hiện tại đang là tiếng Việt.
 * Tách biệt hoàn toàn kho lưu tạm giữa chế độ Online (Groq) và Local (Argos).
 *
 * @param {string} text Văn bản hiện có trong ô Prompt.
 * @param {string|number} projectId Mã dự án hiện tại.
 * @param {'online'|'local'} [mode='local'] Chế độ AI đang kích hoạt.
 * @returns {string} Bản tiếng Anh từ RAM tương ứng với chế độ, hoặc nguyên bản để Backend tự xử lý.
 */
export function resolveEnglishPromptFromCache(text, projectId, mode = 'local') {
  const cleanText = (text || '').trim();
  if ((mode !== 'local' && mode !== 'online') || !cleanText || !VIETNAMESE_CHAR_PATTERN.test(cleanText)) {
    return cleanText;
  }
  const store = getCacheStoreForMode(mode);
  const lookupText = mode === 'online' ? text : cleanText;
  return store.get(`${projectId || 'none'}:vi->en:${lookupText}`)
    || store.get(`${projectId || 'none'}:vi->en:${cleanText}`)
    || cleanText;
}

/**
 * Custom Hook dùng chung cho nút dịch 2 chiều (EN ⇄ VI) kèm bộ đệm RAM.
 * Lưu song song cả 2 chiều (giữ nguyên câu gốc ban đầu) để đổi qua lại tức thì không cần dịch lại.
 *
 * @param {Object} params Cấu hình văn bản hiện tại, hàm cập nhật và hướng đích mặc định.
 * @returns {Object} Trạng thái hướng dịch, cờ đang dịch và hàm bật/tắt dịch.
 */
export function useBidirectionalTranslation({
  text,
  onTextChange,
  defaultTargetLang = 'en',
  onError,
  projectId,
}) {
  const { mode, loading } = useAiMode();
  const [targetLang, setTargetLang] = useState(defaultTargetLang);
  const [translatingDirection, setTranslatingDirection] = useState('');
  const controllerRef = useRef(null);
  useEffect(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setTranslatingDirection('');
    return () => controllerRef.current?.abort();
  }, [mode, projectId]);

  /** Đổi hướng dịch tiếp theo của nút (ví dụ 'en' hoặc 'vi'). */
  const cancelTranslation = () => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setTranslatingDirection('');
  };

  const resetTargetLang = (nextLang = defaultTargetLang) => {
    setTargetLang(nextLang);
  };

  /** Thực thi dịch theo hướng hiện tại; ưu tiên đọc bản gốc/bản dịch từ RAM trước khi gọi API. */
  const handleToggleTranslate = async () => {
    const cleanText = (text || '').trim();
    if (!cleanText || translatingDirection) return;
    // Kiểm tra trước cache để Online không dùng nhầm kết quả dịch Local đã lưu.
    if (loading || !mode) { onError?.('Chưa đọc được chế độ AI. Vui lòng tải lại cấu hình.'); return; }
    if (controllerRef.current) return;

    const currentTarget = targetLang;
    const sourceLang = currentTarget === 'en' ? 'vi' : 'en';
    const nextTarget = sourceLang;
    // Tách biệt hoàn toàn 2 kho đệm: Online chỉ đọc/ghi onlineTranslationCache, Local chỉ đọc/ghi localTranslationCache
    const cacheStore = getCacheStoreForMode(mode);
    const cacheText = mode === 'online' ? text : cleanText;
    const cacheKey = `${projectId || 'none'}:${sourceLang}->${currentTarget}:${cacheText}`;
    const cached = cacheStore.get(cacheKey);

    if (cached) {
      onTextChange(cached);
      setTargetLang(nextTarget);
      onError?.('');
      return;
    }

    setTranslatingDirection(`${sourceLang}->${currentTarget}`);
    const controller = new AbortController();
    controllerRef.current = controller;
    onError?.('');
    try {
      const data = await requestTranslatePrompt({
        text: mode === 'online' ? text : cleanText,
        sourceLang,
        targetLang: currentTarget,
      }, { signal: controller.signal });
      if (controller.signal.aborted) return;
      const translated = mode === 'online' ? (data?.translated_text || '') : (data?.translated_text || '').trim();
      if (!translated.trim()) {
        throw new Error('Không nhận được kết quả dịch hợp lệ.');
      }
      // Lưu song song cả 2 chiều vào đúng bộ đệm của chế độ đang dùng (giữ nguyên văn bản gốc ban đầu)
      saveCacheEntry(cacheStore, cacheKey, translated);
      saveCacheEntry(cacheStore, `${projectId || 'none'}:${currentTarget}->${sourceLang}:${translated}`, cacheText);
      onTextChange(translated);
      setTargetLang(nextTarget);
    } catch (err) {
      if (!controller.signal.aborted) onError?.(err.message || 'Không thể dịch nội dung lúc này.');
    } finally {
      if (controllerRef.current === controller) {
        setTranslatingDirection('');
        controllerRef.current = null;
      }
    }
  };

  return {
    translateTargetLang: targetLang,
    translatingDirection,
    resetTargetLang,
    cancelTranslation,
    handleToggleTranslate,
  };
}
