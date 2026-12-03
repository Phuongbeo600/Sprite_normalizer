// 1. THƯ VIỆN NỀN TẢNG (Kiểm tra hợp đồng ảnh Phân tích và API xoá)
import assert from 'node:assert/strict';
import test from 'node:test';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Hàm sản phẩm và bộ chạy hook có sẵn)
import { buildSessionPayload, buildSessionSnapshot, hydrateSession } from '../../frontend/src/features/ai-sessions/sessionData.js';
import * as api from '../../frontend/src/features/ai-sessions/aiSessionApi.js';
import { mountHook } from './helpers/hookHarness.mjs';
// 4. CẤU HÌNH (Ảnh và dữ liệu giả lập, không dùng CSDL thật)
const draft = { image: 'data:image/png;base64,b3JpZ2luYWw=', data: { color_count: 9, native_size_wh: [12, 20] } };

test('lưu ảnh Phân tích và số đo độc lập khi xoá ảnh tham chiếu Tạo ảnh', () => {
  const payload = buildSessionPayload({ name: 'Mage', prompt: 'prompt', referenceImage: null, analysisDraft: draft, generatedGallery: [] });
  assert.equal(payload.reference_image, null);
  assert.equal(payload.analysis_image, draft.image);
  assert.deepEqual(payload.analysis_snapshot, draft.data);
  const before = buildSessionSnapshot({ prompt: 'prompt', analysisDraft: draft });
  assert.notEqual(before, buildSessionSnapshot({ prompt: 'prompt', analysisDraft: { ...draft, data: { color_count: 10 } } }));
  assert.notEqual(before, buildSessionSnapshot({ prompt: 'prompt', analysisDraft: { ...draft, image: 'other' } }));
});

test('API xoá chỉ gửi DELETE cho phiên trong dự án', async (t) => {
  assert.equal(typeof api.deleteAiSession, 'function');
  let request;
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    request = { url, method: options.method, body: options.body };
    return new Response(JSON.stringify({ status: 'success', data: { id: 3, project_id: 7 } }));
  });
  await api.deleteAiSession(7, 3);
  assert.deepEqual(request, { url: '/api/projects/7/ai-sessions/3', method: 'DELETE', body: undefined });
});

test('mở phiên mới tách ảnh hai tab, phiên cũ vẫn khôi phục bằng ảnh tham chiếu', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url) => new Response(url.includes('/10/') ? 'original' : 'generation', { headers: { 'Content-Type': 'image/png' } }));
  const previous = globalThis.FileReader;
  globalThis.FileReader = class {
    readAsDataURL(blob) { blob.arrayBuffer().then((bytes) => { this.result = `data:${blob.type};base64,${Buffer.from(bytes).toString('base64')}`; this.onload(); }); }
  };
  t.after(() => { if (previous) globalThis.FileReader = previous; else delete globalThis.FileReader; });
  const restored = await hydrateSession({ project_id: 7, reference_sprite_id: 20, analysis_sprite_id: 10, analysis_snapshot: draft.data, outputs: [] }, 7);
  assert.equal(await restored.analysisFile.text(), 'original');
  assert.equal(await restored.referenceFile.text(), 'generation');
  const legacy = await hydrateSession({ project_id: 7, reference_sprite_id: 20, analysis_data: { color_count: 2 }, outputs: [] }, 7);
  assert.equal(await legacy.analysisFile.text(), 'generation');
  const empty = await hydrateSession({ project_id: 7, reference_sprite_id: 20, analysis_sprite_id: null, analysis_snapshot: {}, outputs: [] }, 7);
  assert.equal(empty.analysisFile, null);
});

test('tab Phân tích khôi phục ảnh và số đo riêng thay cho tham chiếu Tạo ảnh', () => {
  const original = new File(['original'], 'original.png', { type: 'image/png' });
  const generated = new File(['generation'], 'reference.png', { type: 'image/png' });
  const hook = mountHook('frontend/src/features/character-analysis/useAnalysisSession.js', 'useAnalysisSession', {
    restoreRequest: { token: 1, analysisFile: original, referenceFile: generated,
      session: { analysis_snapshot: draft.data, analysis_data: { color_count: 2 } } },
  }, { URL: { createObjectURL: (file) => `blob:${file.name}`, revokeObjectURL() {} } });
  hook.flushEffects(); hook.render();
  assert.equal(hook.value.reference.file, original);
  assert.deepEqual(hook.value.referenceSize, [12, 20]);
  assert.equal(hook.value.restoredColorCount, 9);
});

test('bản nháp Phân tích chờ đọc ảnh, bỏ kết quả cũ và giữ số đo khi ảnh bị thiếu', () => {
  const readers = [];
  const snapshots = [];
  class Reader {
    constructor() { readers.push(this); }
    readAsDataURL() { this.readyState = 1; }
    abort() { this.readyState = 2; }
  }
  const onChange = (value) => snapshots.push(value);
  const props = { reference: { file: new File(['first'], 'first.png') }, referenceSize: [12, 20], metrics: { height: 18 },
    profileData: { palette_metrics: null }, restoredColorCount: 9, onChange };
  const hook = mountHook('frontend/src/features/character-analysis/useAnalysisDraft.js', 'useAnalysisDraft', props, { FileReader: Reader });
  hook.flushEffects();
  assert.equal(snapshots.at(-1).loading, true);
  const next = { ...props, reference: { file: new File(['second'], 'second.png') } };
  hook.render(next); hook.flushEffects();
  readers[0].result = 'old'; readers[0].onload();
  readers[1].result = 'new'; readers[1].onload();
  hook.render(next); hook.flushEffects();
  assert.equal(snapshots.at(-1).image, 'new');
  assert.equal(snapshots.at(-1).loading, false);
  hook.render({ ...next, referenceSize: null }); hook.flushEffects();
  assert.equal(snapshots.at(-1).loading, true, 'Phải chờ kích thước đúng của file mới trước khi lưu');
  hook.render({ ...props, reference: null }); hook.flushEffects();
  hook.render({ ...props, reference: null }); hook.flushEffects();
  assert.equal(snapshots.at(-1).image, null);
  assert.equal(snapshots.at(-1).data.color_count, 9);
  assert.deepEqual(snapshots.at(-1).data.metrics, { height: 18 });
});

test('xoá phiên đang mở bỏ trạng thái đã lưu và làm mới danh sách, không xoá ảnh', async () => {
  const calls = [];
  const hook = mountHook('frontend/src/features/ai-sessions/AiSessionContext.jsx', 'AiSessionProvider', { projectId: 7, onSelectTab() {} }, {}, {
    react: { createContext: () => ({ Provider: 'provider' }), createElement: (type, props) => ({ type, props }) },
    './aiSessionApi.js': { listAiSessions: async () => [{ id: 3, name: 'Mage' }], deleteAiSession: async (pid, id) => { calls.push([pid, id]); return { project_id: pid, id }; } },
  });
  const context = () => hook.value.props.value;
  hook.flushEffects(); await new Promise((resolve) => setImmediate(resolve)); hook.render();
  context().saved({ id: 3, name: 'Mage' }, 'snapshot'); hook.render();
  assert.equal(context().savedSession.id, 3);
  assert.equal(typeof context().beginSave, 'function');
  assert.equal(context().beginSave(), true);
  assert.equal(await context().removeSession(3), false, 'Không xoá khi phản hồi lưu chưa về');
  assert.equal(calls.length, 0);
  context().endSave();
  await context().removeSession(3); hook.render();
  assert.equal(context().savedSession, null);
  assert.equal(context().savedSnapshot, '');
  assert.equal(context().sessions.length, 0);
  assert.deepEqual(calls, [[7, 3]]);
  hook.unmount();
});

test('đổi ảnh Phân tích xoá kích thước cũ ngay, không chờ browser đọc ảnh mới', () => {
  const props = { restoreRequest: { token: 1, analysisFile: new File(['old'], 'old.png'), session: { analysis_snapshot: draft.data } } };
  const hook = mountHook('frontend/src/features/character-analysis/useAnalysisSession.js', 'useAnalysisSession', props,
    { URL: { createObjectURL: (file) => `blob:${file.name}`, revokeObjectURL() {} } });
  hook.flushEffects(); hook.render();
  assert.deepEqual(hook.value.referenceSize, [12, 20]);
  hook.value.handleReferenceChange({ target: { files: [new File(['new'], 'new.png')], value: 'new.png' } });
  hook.render();
  assert.equal(hook.value.referenceSize, null);
});

test('thư viện hiển thị hai nguồn ảnh và chỉ xoá sau khi xác nhận', async () => {
  let confirmed = false;
  let deleted = 0;
  const context = { projectId: 7, sessions: [{ id: 3, name: 'Mage' }], reloadSessions() {},
    removeSession: async () => { deleted++; return true; } };
  const detail = { id: 3, project_id: 7, name: 'Mage', reference_sprite_id: 20,
    analysis_sprite_id: 10, analysis_snapshot: draft.data, outputs: [] };
  const element = (type, props, ...children) => ({ type, props: { ...props, children } });
  const hook = mountHook('frontend/src/features/ai-sessions/AiSessionLibrary.jsx', 'default', {},
    { window: { confirm: () => confirmed } }, {
      react: { createElement: element }, 'lucide-react': { FolderOpen: 'icon', RefreshCw: 'icon', Trash2: 'icon' },
      './AiSessionContext.jsx': { useAiSession: () => context }, './aiSessionApi.js': { readAiSession: async () => detail },
      './AiSessionAnalysisView.jsx': { __esModule: true, default: 'analysis' }, './ai-sessions.css': {},
      '../project-assets/ProtectedAssetImage.jsx': { __esModule: true, default: 'image' }, '../project-assets/AssetDetailModal.jsx': { __esModule: true, default: 'modal' },
    });
  const nodes = (node) => Array.isArray(node) ? node.flatMap(nodes) : node && typeof node === 'object' ? [node, ...nodes(node.props?.children)] : [];
  const text = (node) => Array.isArray(node) ? node.map(text).join('') : node && typeof node === 'object' ? text(node.props?.children) : String(node ?? '');
  await nodes(hook.value).find((node) => node.props?.className === 'ai-session-card').props.onClick();
  hook.render();
  assert.deepEqual(nodes(hook.value).filter((node) => node.type === 'image').map((node) => node.props.src),
    ['/api/sprites/20/raw?project_id=7', '/api/sprites/10/raw?project_id=7']);
  const remove = nodes(hook.value).find((node) => node.type === 'button' && text(node).includes('Xoá phiên'));
  await remove.props.onClick();
  assert.equal(deleted, 0);
  confirmed = true;
  await remove.props.onClick(); hook.render();
  assert.equal(deleted, 1);
  assert.equal(nodes(hook.value).some((node) => node.type === 'modal'), false);
  hook.unmount();
});
