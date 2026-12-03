// 1. THƯ VIỆN NỀN TẢNG (Kiểm thử các phiên làm việc)
import assert from 'node:assert/strict';
import test from 'node:test';

// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Bộ chạy hook cô lập)
import { mountHook } from './helpers/hookHarness.mjs';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Đường dẫn tính năng)
const root = 'frontend/src/features/';
const tick = () => new Promise((resolve) => setImmediate(resolve));
const jsonResponse = (data, ok = true) => ({ ok, json: async () => data });

test('chỉ khôi phục phiên có JWT chưa hết hạn cho đúng tài khoản', () => {
  const data = new Map();
  const localStorage = { getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, value), removeItem: (key) => data.delete(key) };
  const mount = () => mountHook(
    `${root}authentication/useAuthSession.js`, 'useAuthSession', {}, { localStorage, atob }
  );
  const token = (exp, sub = '3') => {
    const claims = Buffer.from(JSON.stringify({ sub, exp })).toString('base64url');
    return ['header', claims, 'signature'].join('.');
  };
  const expires = Math.floor(Date.now() / 1000) + 600;
  const user = { id: 3, username: 'user', role: 'admin', access_token: token(expires) };

  assert.equal(mount().value.currentUser, null);
  data.set('sprite_current_user', JSON.stringify({ id: 2, username: 'demo' }));
  assert.equal(mount().value.currentUser, null);
  data.set('sprite_current_user', JSON.stringify({ ...user, access_token: token(1) }));
  assert.equal(mount().value.currentUser, null);
  data.set('sprite_current_user', JSON.stringify({ ...user, access_token: token(expires, '2') }));
  assert.equal(mount().value.currentUser, null);
  data.set('sprite_current_user', '{broken');
  assert.equal(mount().value.currentUser, null);

  const session = mount();
  session.value.loginUser(user);
  assert.equal(session.render().currentUser.id, 3);
  assert.equal(mount().value.currentUser.username, 'user');
  session.value.updateProfile({ id: 3, username: 'updated', role: 'admin' });
  assert.equal(mount().value.currentUser.username, 'updated');
  assert.equal(mount().value.currentUser.access_token, user.access_token);
  session.value.logoutUser();
  assert.equal(session.render().currentUser, null);
  assert.equal(mount().value.currentUser, null);
});

test('tạo ảnh giữ payload một ảnh vuông, đồng bộ prompt và thêm kết quả mới lên trước', async () => {
  const calls = [];
  let index = 0;
  const session = mountHook(`${root}image-generation/useImageGeneration.js`, 'useImageGeneration', {
    currentProject: { id: 7 }, incomingPrompt: '  Mage  ',
  }, { fetch: async (url, options) => {
    calls.push([url, options]);
    return jsonResponse(url.includes('/status') ? { provider: 'openai', ready: true }
      : { images: [{ id: ++index, data_url: 'data:image/png;base64,aW1hZ2U=' }], provider_used: 'openai', model_used: 'image-model' });
  } });
  session.flushEffects(); await tick(); session.render();
  assert.equal(calls[0][0], '/api/image-gen/status?project_id=7');
  assert.equal(session.value.prompt, 'Mage');
  await session.value.handleGenerateImage(); session.render();
  assert.deepEqual(JSON.parse(calls[1][1].body), { prompt: 'Mage', project_id: 7,
    aspect_ratio: '1:1', number_of_images: 1, image: null, native_size_wh: null, metrics: null, region_measurements: null, manual_region_measurements: null, color_count: null });
  await session.value.handleGenerateImage(); session.render();
  assert.equal(session.value.generatedGallery[0].id, 2);
  assert.equal(session.value.generatedGallery[1].id, 1);
  assert.match(session.value.successMsg, /openai.*image-model/);
  assert.equal(session.value.generating, false);
});

test('tạo ảnh báo lỗi API và không gửi prompt rỗng', async () => {
  let count = 0;
  const session = mountHook(`${root}image-generation/useImageGeneration.js`, 'useImageGeneration', {
    currentProject: null, incomingPrompt: '',
  }, { fetch: async () => { count++; return jsonResponse({ detail: 'provider error' }, false); } });
  await session.value.handleGenerateImage(); session.render();
  assert.equal(count, 0);
  session.value.setPrompt('Mage'); session.render();
  await session.value.handleGenerateImage(); session.render();
  assert.equal(count, 1);
  assert.equal(session.value.errorMsg, 'provider error');
  assert.equal(session.value.generating, false);
});

test('kho tài nguyên chỉ tải một đợt khi mở, tải lại khi quay lại tab và không tải khi ẩn', async () => {
  const calls = [];
  const props = { currentProject: { id: 4 }, isActive: true };
  const session = mountHook(`${root}project-assets/useProjectAssets.js`, 'useProjectAssets', props, {
    fetch: async (url) => {
      calls.push(url);
      if (url.startsWith('/api/sprites?')) return jsonResponse({ sprites: [{ id: 2 }] });
      if (url.startsWith('/api/testbed/characters?')) return jsonResponse({ characters: [{ id: 3 }] });
      if (url.startsWith('/api/testbed/map?')) return jsonResponse({ status: 'success', map_image_base64: 'map' });
      throw new Error(`Yêu cầu ngoài kho tài nguyên hiện tại: ${url}`);
    },
  });
  session.flushEffects(); await tick(); session.render(); session.flushEffects();
  assert.deepEqual(calls, ['/api/sprites?project_id=4', '/api/testbed/characters?project_id=4', '/api/testbed/map?project_id=4']);
  assert.equal(session.value.sprites[0].id, 2);
  assert.equal(session.value.characters[0].id, 3);
  assert.equal(session.value.mapData.map_image_base64, 'map');
  assert.equal(session.value.loading, false);
  session.render({ ...props, isActive: false }); session.flushEffects(); await tick();
  assert.equal(calls.length, 3);
  session.render(props); session.flushEffects(); await tick();
  assert.equal(calls.length, 6);
  assert.equal(calls.some((url) => url.includes('character-presets')), false);
});

test('phân tích ảnh mới gửi đúng tệp, đọc bảng màu và xóa kết quả khi đổi ảnh', async () => {
  const calls = [];
  const revoked = [];
  const session = mountHook(`${root}character-analysis/useAnalysisSession.js`, 'useAnalysisSession', {}, {
    FormData,
    URL: { createObjectURL: (file) => `blob:${file.name}`, revokeObjectURL: (url) => revoked.push(url) },
    fetch: async (url, options) => {
      calls.push([url, options]);
      return jsonResponse({ palette_metrics: { total_colors: 5 }, pixel_art_report: { score: 90 } });
    },
  });
  const first = new File(['sprite'], 'mage.png', { type: 'image/png' });
  session.flushEffects();
  const input = { files: [first], value: 'mage.png' };
  session.value.handleReferenceChange({ target: input });
  session.render(); session.flushEffects(); session.render();
  assert.equal(input.value, '');
  assert.equal(session.value.reference.file, first);
  await session.value.handleLocalMeasure(); session.render();
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], '/api/analyze-colors');
  assert.equal(calls[0][1].body.get('file').name, 'mage.png');
  assert.equal(session.value.palette.total_colors, 5);
  assert.equal(session.value.pixelReport.score, 90);
  assert.equal(session.value.localAction, null);
  const second = new File(['sprite2'], 'knight.png', { type: 'image/png' });
  session.value.handleReferenceChange({ target: { files: [second], value: 'knight.png' } });
  session.render(); session.flushEffects(); session.render();
  assert.equal(session.value.reference.file, second);
  assert.equal(session.value.palette, null);
  assert.equal(session.value.pixelReport, null);
  assert.equal(session.value.colorError, '');
  assert.deepEqual(revoked, ['blob:mage.png']);
  session.unmount();
  assert.deepEqual(revoked, ['blob:mage.png', 'blob:knight.png']);
});
