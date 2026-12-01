// 1. THƯ VIỆN NỀN TẢNG (Hợp đồng và khôi phục dữ liệu, không gọi server thật)
import assert from 'node:assert/strict';
import test from 'node:test';
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
import { buildSessionPayload, buildSessionSnapshot, hydrateSession } from '../../frontend/src/features/ai-sessions/sessionData.js';
import { listAiSessions, saveAiSession } from '../../frontend/src/features/ai-sessions/aiSessionApi.js';
import { validateUniqueName } from '../../frontend/src/shared/validation/nameValidation.js';
import { mountHook } from './helpers/hookHarness.mjs';
// 4. CẤU HÌNH (Dữ liệu kiểm thử, không chứa key thật)
const analysis = { native_size_wh: [96, 128], metrics: { height: 100 }, color_count: 2,
  profile_data: { palette_metrics: { total_colors: 2, colors: ['#000000', '#ffffff'] },
    manual_region_measurements: { measurements: { height: 100 } } } };

test('lưu đúng ô prompt và đủ số đo/màu, chỉ liên kết ID ảnh đã lưu', () => {
  const result = buildSessionPayload({ name: '  Knight ', prompt: '  edited\nprompt  ', referenceImage: 'data:image/png;base64,eA==',
    anatomyData: { analysis_data: analysis }, enhancedPrompt: 'không lưu',
    generatedGallery: [{ saved_to_project: true, saved_sprite_id: 8 }, { saved_to_project: true, saved_sprite_id: 8 }, { id: 'unsaved' }] });
  assert.equal(result.name, 'Knight');
  assert.equal(result.prompt, '  edited\nprompt  ');
  assert.deepEqual(result.analysis_data, analysis);
  assert.deepEqual(result.output_sprite_ids, [8]);
  assert.equal('enhanced_prompt' in result, false);
  assert.equal('api_key' in result, false);
});

test('API chưa có hoặc phản hồi thất bại không trở thành lưu thành công', async (t) => {
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => new Response('Not Found', { status: 404 }));
  await assert.rejects(listAiSessions(7), /backend chưa hỗ trợ/);
  fetchMock.mock.mockImplementation(async () => new Response(JSON.stringify({ status: 'failed' }), { status: 200 }));
  await assert.rejects(saveAiSession(7, { name: 'Knight', prompt: 'x' }), /Không thể xử lý/);
});

test('lưu mới dùng POST, cập nhật dùng PUT và chờ phản hồi có data', async (t) => {
  const calls = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push([url, options.method, JSON.parse(options.body)]);
    return new Response(JSON.stringify({ status: 'success', data: { id: 3, project_id: 7, name: 'Knight' } }));
  });
  await saveAiSession(7, { prompt: 'knight' });
  await saveAiSession(7, { prompt: 'edited' }, 3);
  assert.deepEqual(calls, [['/api/projects/7/ai-sessions', 'POST', { prompt: 'knight' }],
    ['/api/projects/7/ai-sessions/3', 'PUT', { prompt: 'edited' }]]);
});

test('khôi phục ảnh/frame từ kho, cảnh báo ảnh thiếu và không gọi API AI', async (t) => {
  const previousReader = globalThis.FileReader;
  globalThis.FileReader = class {
    readAsDataURL(blob) { blob.arrayBuffer().then((bytes) => {
      this.result = `data:${blob.type};base64,${Buffer.from(bytes).toString('base64')}`; this.onload();
    }); }
  };
  t.after(() => { if (previousReader) globalThis.FileReader = previousReader; else delete globalThis.FileReader; });
  const urls = [];
  t.mock.method(globalThis, 'fetch', async (url) => {
    urls.push(url);
    if (url.includes('/40/raw')) return new Response('', { status: 404 });
    if (url.endsWith('/frames')) return new Response(JSON.stringify({ frames: [{ id: 5, frame_name: 'idle.png' }] }));
    return new Response('image', { headers: { 'Content-Type': 'image/png' } });
  });
  const result = await hydrateSession({ id: 3, project_id: 7, reference_sprite_id: 40,
    outputs: [{ id: 8, has_raw: false, has_processed: true, frame_count: 1 }] }, 7);
  assert.equal(result.referenceImage, null);
  assert.equal(result.warnings.length, 1);
  assert.equal(result.gallery[0].has_raw, false);
  assert.equal(result.gallery[0].saved_sprite_id, 8);
  assert.equal(result.gallery[0].post_processing.frames.length, 1);
  assert.deepEqual(urls, ['/api/sprites/40/raw?project_id=7', '/api/sprites/8/processed?project_id=7',
    '/api/sprites/8/frames', '/api/sprites/frames/5/image']);
  const count = urls.length;
  await assert.rejects(hydrateSession({ project_id: 99 }, 7), /không thuộc dự án/);
  assert.equal(urls.length, count);
});

test('tab phân tích nạp nguyên bộ số đo/màu mà không phân tích lại', () => {
  const file = new File(['reference'], 'reference.png', { type: 'image/png' });
  const session = mountHook('frontend/src/features/character-analysis/useAnalysisSession.js', 'useAnalysisSession', {
    restoreRequest: { token: 1, referenceFile: file, session: { analysis_data: analysis } },
  }, { fetch: () => assert.fail('Không được phân tích lại') });
  session.flushEffects(); session.render(); session.flushEffects(); session.render();
  assert.equal(session.value.reference.file.name, 'reference.png');
  assert.deepEqual(session.value.metrics, analysis.metrics);
  assert.deepEqual(session.value.palette, analysis.profile_data.palette_metrics);
  assert.deepEqual(session.value.profileData.manual_region_measurements, analysis.profile_data.manual_region_measurements);
  session.unmount();
});

test('tab tạo ảnh khôi phục prompt/gallery và không tự tạo ảnh, nâng cao hay dịch', async () => {
  const urls = [];
  const session = mountHook('frontend/src/features/image-generation/useImageGeneration.js', 'useImageGeneration', {
    currentProject: { id: 7 }, incomingPrompt: 'old prompt',
    restoreRequest: { token: 1, session: { prompt: 'saved prompt', analysis_data: analysis },
      referenceImage: 'data:image/png;base64,eA==', gallery: [{ id: 'saved-8', saved_sprite_id: 8 }], warnings: [] },
  }, { fetch: async (url) => { urls.push(url); return { ok: true, json: async () => ({ ready: true }) }; } },
  { '../ai-settings/useAiMode': { useAiMode: () => ({ mode: 'online' }) } });
  session.flushEffects(); await new Promise((resolve) => setImmediate(resolve)); session.render();
  assert.equal(session.value.prompt, 'saved prompt');
  assert.equal(session.value.generatedGallery[0].saved_sprite_id, 8);
  assert.equal(session.value.anatomyData.analysis_data, analysis);
  assert.equal(session.value.resultExpanded, false);
  assert.ok(urls.every((url) => url.startsWith('/api/image-gen/status')));
  session.unmount();
});

test('snapshot phát hiện đúng thay đổi prompt hoặc ảnh đã lưu để nhắc cập nhật', () => {
  const base = buildSessionSnapshot({
    prompt: 'Hiệp sĩ giáp đỏ',
    referenceImage: 'data:image/png;base64,eA==',
    generatedGallery: [{ saved_to_project: true, saved_sprite_id: 8 }, { id: 'unsaved' }],
  });
  const same = buildSessionSnapshot({
    prompt: 'Hiệp sĩ giáp đỏ',
    referenceImage: 'data:image/png;base64,eA==',
    generatedGallery: [{ saved_to_project: true, saved_sprite_id: 8 }],
  });
  const editedPrompt = buildSessionSnapshot({
    prompt: 'Hiệp sĩ giáp vàng',
    referenceImage: 'data:image/png;base64,eA==',
    generatedGallery: [{ saved_to_project: true, saved_sprite_id: 8 }],
  });
  const addedOutput = buildSessionSnapshot({
    prompt: 'Hiệp sĩ giáp đỏ',
    referenceImage: 'data:image/png;base64,eA==',
    generatedGallery: [{ saved_to_project: true, saved_sprite_id: 8 }, { saved_to_project: true, saved_sprite_id: 9 }],
  });
  assert.equal(base, same);
  assert.notEqual(base, editedPrompt);
  assert.notEqual(base, addedOutput);
});

test('bộ kiểm tra trùng tên chuẩn hóa NFC, khoảng trắng, hoa thường và loại trừ bản ghi đang sửa', () => {
  const existing = [{ id: 1, name: 'Hiệp sĩ Đỏ' }, { id: 2, name: 'Pháp sư' }];
  const nfdInput = '  hiệp   sĩ   đỏ  '.normalize('NFD');
  const dup = validateUniqueName({ value: nfdInput, existingItems: existing, label: 'Tên phiên', maxLength: 150 });
  assert.equal(dup.isDuplicate, true);
  assert.match(dup.error, /đã tồn tại/);

  const selfUpdate = validateUniqueName({
    value: nfdInput,
    existingItems: existing,
    currentId: 1,
    label: 'Tên phiên',
    maxLength: 150,
  });
  assert.equal(selfUpdate.isDuplicate, false);
  assert.equal(selfUpdate.error, '');
  assert.equal(selfUpdate.cleanName, 'hiệp sĩ đỏ'.normalize('NFC'));

  const tooLong = validateUniqueName({ value: 'a'.repeat(151), existingItems: existing, label: 'Tên phiên', maxLength: 150 });
  assert.match(tooLong.error, /150/);
});
