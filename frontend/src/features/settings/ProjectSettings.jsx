// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý component & trạng thái)
// ========================================================
import React, { useState, useEffect, useRef } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Bộ biểu tượng chìa khóa, kiểm tra thành công, cảnh báo, lưu và làm mới
import {
  Key,
  CheckCircle2,
  AlertCircle,
  Save,
  ExternalLink,
  Eye,
  EyeOff,
  Bot,
  Activity
} from 'lucide-react';

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Components & Dữ liệu)
// ========================================================
// (Không có component nội bộ phụ thuộc)

// Yêu cầu đọc và lưu cấu hình API theo dự án, kiểm tra kết nối máy chủ AI.
import {
  getProjectApiConfig,
  saveProjectApiConfig,
  testProjectApiConnection
} from '../../shared/api/projectApiConfig';
// requestImageGenerationStatus: Đọc nguồn key tạo ảnh thực tế, không gọi API tạo ảnh.
import { requestImageGenerationStatus } from '../image-generation/imageGenerationApi';
// ImageApiSource: Nhãn nguồn key đã lưu, dùng chung với màn tạo ảnh.
import ImageApiSource from '../../shared/components/ImageApiSource';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
// ========================================================
// Kế thừa phong cách Dark Fantasy Atelier từ settings-atelier.css
import './settings-atelier.css';

// Bảng model tạo ảnh mặc định hiển thị theo từng nhà cung cấp khi dự án dùng key riêng
const DEFAULT_PROJECT_IMAGE_MODELS = {
  openai: 'gpt-image-2.6-sunburst',
  gemini: 'gemini-nano-banana-2.1',
};

/**
 * Màn hình Cài đặt Cấu hình API của Dự án (Project API Configuration) — Dark Fantasy Atelier Edition.
 * Quản lý chìa khóa API (Google Gemini / OpenAI ChatGPT) độc lập cho từng dự án:
 * - Tự động kiểm tra trong CSDL MySQL xem dự án này đã có API Key chưa.
 * - Nếu đã có: Hiển thị trạng thái "Đã có API Key" (dạng masked an toàn) kèm nút "Thay đổi Key".
 * - Cho phép chuyển đổi nhà cung cấp và lưu key mới trực tiếp vào MySQL của dự án.
 * 
 * @param {Object} props Thuộc tính truyền vào component.
 * @param {Object} props.currentProject Dự án hiện tại đang mở (chứa id, name).
 * @returns {React.ReactElement} Giao diện cài đặt API của dự án.
 */
export default function ProjectSettings({ currentProject }) {
  // Nguồn tạo ảnh đang xem: 'system' | 'gemini' | 'openai', tách khỏi cấu hình đã lưu.
  const [provider, setProvider] = useState('system');

  // Trạng thái Google Gemini của dự án này
  const [geminiHasKey, setGeminiHasKey] = useState(false);
  const [geminiMaskedKey, setGeminiMaskedKey] = useState('');
  const [geminiKeyInput, setGeminiKeyInput] = useState('');
  const [showGeminiInput, setShowGeminiInput] = useState(false);

  // Trạng thái OpenAI của dự án này
  const [openaiHasKey, setOpenaiHasKey] = useState(false);
  const [openaiMaskedKey, setOpenaiMaskedKey] = useState('');
  const [openaiKeyInput, setOpenaiKeyInput] = useState('');
  const [showOpenaiInput, setShowOpenaiInput] = useState(false);

  // Trạng thái kiểm tra kết nối API
  const [testingConnection, setTestingConnection] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState(null); // { success: boolean, message: string }

  // Trạng thái hiển thị mật khẩu
  const [showPassword, setShowPassword] = useState(false);

  // Trạng thái thanh Model Tạo Ảnh (chế độ mặc định hoặc Custom tự nhập — chỉ phục vụ giao diện)
  const [imageModels, setImageModels] = useState({ ...DEFAULT_PROJECT_IMAGE_MODELS });
  const [customModelProviders, setCustomModelProviders] = useState({ gemini: false, openai: false });
  const isCustomImageModel = Boolean(customModelProviders[provider]);
  const customImageModel = imageModels[provider] || '';

  // Trạng thái tải và lưu
  const [loading, setLoading] = useState(true);
  const [imageGenStatus, setImageGenStatus] = useState(null);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState(null); // { type: 'success' | 'error', message: string }
  const [validationError, setValidationError] = useState(null);
  const validationDialogRef = useRef(null);
  const keyInputRef = useRef(null);
  const activeProjectRef = useRef(currentProject?.id);
  const configLoadRef = useRef(0);
  activeProjectRef.current = currentProject?.id;

  // Hộp thoại gốc giữ tiêu điểm bên trong cho đến khi người dùng quay lại nhập key.
  useEffect(() => {
    if (validationError) validationDialogRef.current?.showModal();
    else if (validationDialogRef.current?.open) validationDialogRef.current.close();
  }, [validationError]);

  // Tải cấu hình API của dự án từ MySQL khi mở trang
  useEffect(() => {
    setGeminiKeyInput('');
    setOpenaiKeyInput('');
    setConnectionStatus(null);
    setValidationError(null);
    if (currentProject?.id) fetchProjectApiConfig();
    return () => { configLoadRef.current += 1; };
  }, [currentProject?.id]);

  /**
   * Gọi API GET /api/projects/{id}/api-config để đọc cấu hình từ CSDL MySQL.
   */
  const fetchProjectApiConfig = async () => {
    const projectId = currentProject.id;
    const loadId = ++configLoadRef.current;
    const isCurrent = () => activeProjectRef.current === projectId && configLoadRef.current === loadId;
    setLoading(true);
    setImageGenStatus(null);
    setFeedback(null);
    try {
      const [response, imageStatus] = await Promise.all([
        getProjectApiConfig(projectId),
        requestImageGenerationStatus(projectId).catch(() => null),
      ]);
      if (!response.ok) {
        throw new Error('Không thể đọc cấu hình API của dự án.');
      }
      const resJson = await response.json();
      if (!isCurrent()) return;
      const data = resJson.data || {};
      // API trạng thái đã giải mã JSON; dùng trực tiếp cấu hình có hiệu lực.
      setImageGenStatus(imageStatus || { config_source: 'error' });

      setProvider(data.image_gen_source || 'system');
      setGeminiHasKey(Boolean(data.gemini_has_key));
      setGeminiMaskedKey(data.gemini_masked_key || '');
      setOpenaiHasKey(Boolean(data.openai_has_key));
      setOpenaiMaskedKey(data.openai_masked_key || '');

      // Đồng bộ model tạo ảnh tùy chỉnh đã lưu trong CSDL dự án (nếu có)
      const savedModels = {
        gemini: data.gemini_image_gen_model || DEFAULT_PROJECT_IMAGE_MODELS.gemini,
        openai: data.openai_image_gen_model || DEFAULT_PROJECT_IMAGE_MODELS.openai,
      };
      setImageModels(savedModels);
      setCustomModelProviders({
        gemini: savedModels.gemini !== DEFAULT_PROJECT_IMAGE_MODELS.gemini,
        openai: savedModels.openai !== DEFAULT_PROJECT_IMAGE_MODELS.openai,
      });

      // Nếu chưa có key thì tự động mở ô input
      setShowGeminiInput(!data.gemini_has_key);
      setShowOpenaiInput(!data.openai_has_key);
    } catch (err) {
      if (!isCurrent()) return;
      setImageGenStatus({ config_source: 'error' });
      setFeedback({ type: 'error', message: err.message || 'Lỗi kết nối máy chủ.' });
    } finally {
      if (isCurrent()) setLoading(false);
    }
  };

  /**
   * Kiểm tra kết nối tới AI Provider với API Key đã nhập hoặc đã lưu trong MySQL.
   */
  const handleTestConnection = async () => {
    setTestingConnection(true);
    setConnectionStatus(null);
    const testContext = { provider, projectId: currentProject.id };
    // Trả cùng kết quả cho nút kiểm tra thủ công và bước xác minh trước khi lưu.
    const publishResult = (result) => {
      const status = { ...testContext, ...result };
      if (activeProjectRef.current === testContext.projectId) setConnectionStatus(status);
      return status;
    };

    const activeKey = provider === 'gemini'
      ? (geminiKeyInput.trim() || undefined)
      : (openaiKeyInput.trim() || undefined);

    const hasStoredKey = provider === 'gemini' ? geminiHasKey : openaiHasKey;
    if (provider !== 'system' && !activeKey && !hasStoredKey) {
      setTestingConnection(false);
      return publishResult({
        success: false,
        message: 'Vui lòng nhập API Key trước khi kiểm tra kết nối.'
      });
    }

    try {
      const targetModel = customImageModel.trim();

      const payload = {
        image_gen_source: provider,
        ...(provider !== 'system' ? { api_key: activeKey, model: targetModel } : {}),
      };

      const response = await testProjectApiConnection(currentProject.id, payload);
      const resJson = await response.json();

      if (response.ok && resJson.status === 'success') {
        return publishResult({
          success: true,
          message: resJson.message || `Kết nối thành công tới ${provider === 'gemini' ? 'Google Gemini' : 'OpenAI'}! Khóa API và quyền truy cập model đều hợp lệ.`
        });
      } else {
        const detail = resJson.detail || resJson.message;
        const errorDetail = typeof detail === 'string' ? detail : `Lỗi kiểm tra kết nối (${response.status})`;
        return publishResult({
          success: false,
          message: errorDetail
        });
      }
    } catch (err) {
      return publishResult({
        success: false,
        message: `Lỗi kết nối mạng: ${err.message || 'Không thể gửi yêu cầu kiểm tra.'}`
      });
    } finally {
      setTestingConnection(false);
    }
  };

  /**
   * Lưu cấu hình API Key và các model chuyên biệt mới vào CSDL MySQL của dự án.
   * @param {React.FormEvent} e Sự kiện gửi form
   */
  const handleSaveConfig = async (e) => {
    e.preventDefault();
    if (saving || testingConnection || loading) return;
    const projectId = currentProject.id;
    setSaving(true);
    setFeedback(null);

    const payload = {
      image_gen_source: provider,
      ...(provider === 'gemini' ? {
        gemini_api_key: geminiKeyInput.trim() || undefined,
        gemini_image_gen_model: imageModels.gemini.trim(),
      } : provider === 'openai' ? {
        openai_api_key: openaiKeyInput.trim() || undefined,
        openai_image_gen_model: imageModels.openai.trim(),
      } : {}),
    };

    try {
      // Backend xác minh trước khi ghi; không gọi kiểm tra hai lần từ frontend.
      const response = await saveProjectApiConfig(projectId, payload);
      if (activeProjectRef.current !== projectId) return;
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        if (activeProjectRef.current !== projectId) return;
        setConnectionStatus(null);
        setValidationError(typeof error.detail === 'string'
          ? error.detail
          : 'Dữ liệu cấu hình không hợp lệ. Kiểm tra API Key và tên model (tối đa 100 ký tự).');
        if (provider === 'gemini') setShowGeminiInput(true);
        if (provider === 'openai') setShowOpenaiInput(true);
        return;
      }
      setConnectionStatus(null);
      // Tải lại để cập nhật masked key
      setGeminiKeyInput('');
      setOpenaiKeyInput('');
      await fetchProjectApiConfig();
    } catch (err) {
      if (activeProjectRef.current !== projectId) return;
      setValidationError(err.message || 'Mất kết nối máy chủ. Cấu hình chưa được lưu.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="atelier-settings-root">
      {/* Thanh API cố định phản ánh cấu hình đang có hiệu lực trên máy chủ. */}
      <div className="atelier-settings-api-bar" role="status" aria-label="API tạo ảnh đang dùng" aria-live="polite" aria-busy={loading}>
        <div className="atelier-settings-api-field">
          <span className="atelier-settings-api-label">Nguồn API</span>
          <ImageApiSource config={imageGenStatus} />
        </div>
        {imageGenStatus?.provider && (
          <>
            <div className="atelier-settings-api-field">
              <span className="atelier-settings-api-label">Nhà cung cấp</span>
              <span className="atelier-settings-api-provider">
                {({ openai: 'OpenAI / API tương thích', gemini: 'Google Gemini', cloudflare: 'Cloudflare' })[imageGenStatus.provider] || imageGenStatus.provider}
              </span>
            </div>
            <div className="atelier-settings-api-field">
              <span className="atelier-settings-api-label">Model</span>
              <span className="atelier-settings-api-model" title={imageGenStatus.model || 'Chưa có model'}>
                <code>{imageGenStatus.model || 'Chưa có model'}</code>
              </span>
            </div>
          </>
        )}
      </div>

      {/* Thông báo kết quả thao tác */}
      {feedback?.type === 'error' && (
        <div className="atelier-settings-api-error" role="alert">
          <AlertCircle size={14} aria-hidden="true" />
          <span>{feedback.message}</span>
        </div>
      )}

      {/* ========================================================
          2. FORM CẤU HÌNH API KEY CỦA DỰ ÁN
          ======================================================== */}
      <form onSubmit={handleSaveConfig} className="atelier-settings-card">
        <fieldset className="atelier-settings-fields" disabled={saving}>
        {/* Chọn nhà cung cấp AI */}
        <div>
          <label style={{ display: 'block', fontSize: '0.825rem', color: '#ffffff', fontWeight: 600, marginBottom: '8px' }}>
            Nguồn cấu hình tạo ảnh:
          </label>
          <div className="atelier-settings-provider-pills">
            <label className={`atelier-settings-provider-label ${provider === 'system' ? 'selected' : ''}`}>
              <input type="radio" name="provider" value="system" checked={provider === 'system'} onChange={() => setProvider('system')} />
              <span>Mặc định hệ thống</span>
            </label>
            <label className={`atelier-settings-provider-label ${provider === 'gemini' ? 'selected' : ''}`}>
              <input
                type="radio"
                name="provider"
                value="gemini"
                checked={provider === 'gemini'}
                onChange={() => setProvider('gemini')}
                style={{ accentColor: '#c084fc' }}
              />
              <span>Google Gemini</span>
            </label>

            <label className={`atelier-settings-provider-label ${provider === 'openai' ? 'selected' : ''}`}>
              <input
                type="radio"
                name="provider"
                value="openai"
                checked={provider === 'openai'}
                onChange={() => setProvider('openai')}
                style={{ accentColor: '#c084fc' }}
              />
              <span>OpenAI</span>
            </label>
          </div>
        </div>

        {/* Khối cấu hình Google Gemini */}
        {provider === 'gemini' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <h4 className="atelier-settings-card-title">
              <Key size={16} color="#c084fc" />
              <span>Google Gemini API Key</span>
            </h4>

            {/* Trạng thái key hiện tại trong MySQL */}
            {geminiHasKey && !showGeminiInput ? (
              <div style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '12px 16px',
                background: 'rgba(16, 185, 129, 0.08)',
                border: '1px solid rgba(16, 185, 129, 0.25)',
                borderRadius: '10px'
              }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: '#10b981', fontSize: '0.825rem', fontWeight: 600 }}>
                    <CheckCircle2 size={15} />
                    <span>Dự án này đã có API Key trong MySQL</span>
                  </div>
                  <div style={{ fontSize: '0.775rem', color: 'var(--atl-text-secondary)', marginTop: '2px', fontFamily: 'monospace' }}>
                    Khóa hiện tại: {geminiMaskedKey}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="atelier-assets-btn-sub"
                    disabled={saving || loading}
                    onClick={() => setShowGeminiInput(true)}
                  >
                    Thay đổi Key
                  </button>
                </div>
              </div>
            ) : (
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--atl-text-secondary)', marginBottom: '6px' }}>
                  {geminiHasKey ? 'Nhập khóa API mới để thay thế khóa hiện tại:' : 'Nhập API Key riêng để sử dụng nhà cung cấp này:'}
                </label>
                <div className="atelier-settings-input-group">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={geminiKeyInput}
                    ref={keyInputRef}
                    placeholder="Dán mã khóa AIzaSy... vào đây"
                    onChange={(e) => setGeminiKeyInput(e.target.value)}
                    className="atelier-settings-input"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="atelier-settings-input-btn-eye"
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
                {geminiHasKey && (
                  <button
                    type="button"
                    onClick={() => { setShowGeminiInput(false); setGeminiKeyInput(''); }}
                    style={{ background: 'transparent', border: 'none', color: '#a39bc2', fontSize: '0.75rem', marginTop: '6px', cursor: 'pointer', textDecoration: 'underline' }}
                  >
                    Hủy thay đổi (Giữ nguyên khóa cũ)
                  </button>
                )}
              </div>
            )}
            <p style={{ margin: '4px 0 0', fontSize: '0.75rem', color: '#6e658a' }}>
              Chưa có khóa? Lấy miễn phí tại{' '}
              <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noreferrer" style={{ color: '#c084fc' }}>
                Google AI Studio <ExternalLink size={11} style={{ display: 'inline' }} />
              </a>
            </p>
          </div>
        )}

        {/* Khối cấu hình OpenAI ChatGPT */}
        {provider === 'openai' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <h4 className="atelier-settings-card-title">
              <Key size={16} color="#c084fc" />
              <span>OpenAI API Key</span>
            </h4>

            {openaiHasKey && !showOpenaiInput ? (
              <div style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '12px 16px',
                background: 'rgba(16, 185, 129, 0.08)',
                border: '1px solid rgba(16, 185, 129, 0.25)',
                borderRadius: '10px'
              }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: '#10b981', fontSize: '0.825rem', fontWeight: 600 }}>
                    <CheckCircle2 size={15} />
                    <span>Dự án này đã có OpenAI API Key trong MySQL</span>
                  </div>
                  <div style={{ fontSize: '0.775rem', color: 'var(--atl-text-secondary)', marginTop: '2px', fontFamily: 'monospace' }}>
                    Khóa hiện tại: {openaiMaskedKey}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="atelier-assets-btn-sub"
                    disabled={saving || loading}
                    onClick={() => setShowOpenaiInput(true)}
                  >
                    Thay đổi Key
                  </button>
                </div>
              </div>
            ) : (
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--atl-text-secondary)', marginBottom: '6px' }}>
                  {openaiHasKey ? 'Nhập khóa OpenAI mới để thay thế khóa hiện tại:' : 'Nhập API Key riêng để sử dụng nhà cung cấp này:'}
                </label>
                <div className="atelier-settings-input-group">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={openaiKeyInput}
                    ref={keyInputRef}
                    placeholder="Dán mã khóa sk-... vào đây"
                    onChange={(e) => setOpenaiKeyInput(e.target.value)}
                    className="atelier-settings-input"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="atelier-settings-input-btn-eye"
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
                {openaiHasKey && (
                  <button
                    type="button"
                    onClick={() => { setShowOpenaiInput(false); setOpenaiKeyInput(''); }}
                    style={{ background: 'transparent', border: 'none', color: '#a39bc2', fontSize: '0.75rem', marginTop: '6px', cursor: 'pointer', textDecoration: 'underline' }}
                  >
                    Hủy thay đổi (Giữ nguyên khóa cũ)
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {/* Thanh hiển thị Model tạo ảnh, giữ nháp độc lập cho từng nhà cung cấp. */}
        {provider === 'system' ? (
          <div className="atelier-settings-system-config">
            <span>Hệ thống mặc định</span>
          </div>
        ) : (
          <div className="atelier-settings-model-field">
            <div className="atelier-settings-model-heading">
              <label htmlFor="project-image-gen-model-display"><Bot size={15} /> Model Tạo Ảnh</label>
              <button type="button" className="atelier-assets-btn-sub" onClick={() => {
                if (isCustomImageModel) setImageModels(prev => ({ ...prev, [provider]: DEFAULT_PROJECT_IMAGE_MODELS[provider] }));
                setCustomModelProviders(prev => ({ ...prev, [provider]: !isCustomImageModel }));
                setConnectionStatus(null);
              }}>
                {isCustomImageModel ? 'Model mặc định' : 'Custom'}
              </button>
            </div>
            <input
              id="project-image-gen-model-display"
              type="text"
              value={customImageModel}
              maxLength={100}
              readOnly={!isCustomImageModel}
              onChange={e => {
                setImageModels(prev => ({ ...prev, [provider]: e.target.value }));
                setConnectionStatus(null);
              }}
              placeholder="Nhập tên model tạo ảnh"
              className="atelier-settings-input"
            />
          </div>
        )}

        {/* Hàng nút thao tác Kiểm tra kết nối */}
        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center', marginTop: '6px' }}>
          <button
            type="button"
            className="atelier-settings-btn-test"
            onClick={handleTestConnection}
            disabled={testingConnection || loading || saving}
            title="Kiểm tra tính hợp lệ của API Key và quyền gọi model"
          >
            <Activity size={14} className={testingConnection ? 'spin' : ''} />
            <span>{testingConnection ? 'Đang kiểm tra kết nối…' : 'Kiểm Tra Kết Nối'}</span>
          </button>
        </div>

        {/* Hiển thị kết quả kiểm tra kết nối chi tiết */}
        {connectionStatus?.provider === provider && connectionStatus.projectId === currentProject?.id && (
          <div
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '10px',
              padding: '12px 16px',
              borderRadius: '10px',
              fontSize: '0.825rem',
              background: connectionStatus.success ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)',
              border: `1px solid ${connectionStatus.success ? 'rgba(16, 185, 129, 0.35)' : 'rgba(239, 68, 68, 0.35)'}`,
              color: connectionStatus.success ? '#6ee7b7' : '#fca5a5'
            }}
          >
            {connectionStatus.success ? (
              <CheckCircle2 size={16} style={{ marginTop: '2px', flexShrink: 0 }} />
            ) : (
              <AlertCircle size={16} style={{ marginTop: '2px', flexShrink: 0 }} />
            )}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
              <span style={{ fontWeight: 600 }}>
                {connectionStatus.success ? 'Trạng thái kết nối: Hoạt động tốt' : 'Trạng thái kết nối: Thất bại'}
              </span>
              <span>{connectionStatus.message}</span>
            </div>
          </div>
        )}

        {/* Nút lưu cấu hình */}
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', paddingTop: '10px', borderTop: '1px solid rgba(255,255,255,0.06)' }}>
          <button
            type="submit"
            className="atelier-settings-btn-save"
            disabled={saving || loading || testingConnection}
          >
            <Save size={15} className={saving ? 'spin' : ''} />
            <span>{saving ? 'Đang kiểm tra và lưu…' : 'Lưu và sử dụng'}</span>
          </button>
        </div>
        </fieldset>
      </form>

      <dialog
        ref={validationDialogRef}
        className="atelier-settings-validation-dialog"
        aria-labelledby="project-key-validation-title"
        aria-describedby="project-key-validation-detail"
        onClose={() => {
          setValidationError(null);
          keyInputRef.current?.focus();
        }}
      >
        <h3 id="project-key-validation-title">Chưa thể lưu cấu hình</h3>
        <p>{provider === 'system' ? 'Chưa xác minh được cấu hình hệ thống. Vui lòng kiểm tra cấu hình hoặc thử lại.' : 'API Key hoặc model chưa được xác minh hợp lệ. Hãy kiểm tra và nhập lại.'}</p>
        <p id="project-key-validation-detail" className="atelier-settings-validation-detail">{validationError}</p>
        <button type="button" className="atelier-settings-btn-save" autoFocus onClick={() => validationDialogRef.current?.close()}>
          {provider === 'system' ? 'Đã hiểu' : 'Nhập lại API Key'}
        </button>
      </dialog>
    </div>
  );
}
