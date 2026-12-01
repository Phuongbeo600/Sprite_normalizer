// 1. THƯ VIỆN NỀN TẢNG (Kiểm thử và đọc mã nguồn)
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import test from 'node:test';

// 2. THƯ VIỆN BÊN NGOÀI (Dùng các gói sẵn có của frontend)
const require = createRequire(new URL('../../frontend/package.json', import.meta.url));
const React = require('react');
const { transformSync } = require('esbuild');

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Nạp component thật, cô lập giao tiếp máy chủ)
const source = readFileSync(new URL('../../frontend/src/features/settings/ProjectSettings.jsx', import.meta.url), 'utf8')
  .replace(/^import[\s\S]*?;\r?\n/gm, '').replace('export default function', 'function');
const code = transformSync(source, { loader: 'jsx', format: 'cjs' }).code;

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/** Tìm thành phần giao diện để kích hoạt sự kiện thật của component. */
function find(node, predicate) {
  if (!node || typeof node !== 'object') return null;
  if (predicate(node)) return node;
  for (const child of React.Children.toArray(node.props?.children)) {
    const found = find(child, predicate);
    if (found) return found;
  }
  return null;
}

/** Cô lập API ngoài, thao tác giao diện thật để kiểm tra hợp đồng nguồn cấu hình. */
function setup(source, outcome = 'success', { stored = false, statusError = false, delayFirstRead = false } = {}) {
  let cursor = 0;
  const state = [];
  const calls = [];
  let saved = source;
  let activeId = 1;
  let delayedRead;
  let reads = 0;
  let renderEffects = [];
  const useState = initial => {
    const index = cursor++;
    if (!(index in state)) state[index] = initial;
    return [state[index], value => { state[index] = typeof value === 'function' ? value(state[index]) : value; }];
  };
  const icons = ['Key', 'CheckCircle2', 'AlertCircle', 'Save', 'ExternalLink', 'Eye', 'EyeOff', 'Bot', 'Activity'];
  const response = (data, ok = true) => ({ ok, status: ok ? 200 : 400, json: async () => data });
  const status = selected => ({ provider: selected === 'system' ? 'cloudflare' : selected,
    image_gen_source: selected, config_source: selected === 'system' ? 'system' : 'project',
    model: selected === 'system' ? 'system-model' : `${selected}-saved-model` });
  const Component = new Function('React', 'useState', 'useEffect', 'useRef', 'ImageApiSource', 'testProjectApiConnection', 'saveProjectApiConfig', 'getProjectApiConfig', 'requestImageGenerationStatus', ...icons, code + '; return ProjectSettings;')(
    React, useState, callback => { renderEffects.push(callback); }, initial => {
      const index = cursor++;
      if (!(index in state)) state[index] = { current: initial };
      return state[index];
    }, () => null,
    async (id, payload) => { calls.push(['test', payload]); return response({ status: 'success', message: 'Hợp lệ' }); },
    async (id, payload) => {
      calls.push(['save', payload]);
      if (outcome === 'network') throw new Error('Mất kết nối mạng');
      if (outcome === 'schema') return response({ detail: [{ type: 'string_too_long', input: 'secret-input', loc: ['body', 'openai_image_gen_model'] }] }, false);
      if (outcome !== 'success') return response({ detail: 'Key hoặc model không hợp lệ' }, false);
      saved = payload.image_gen_source;
      return response({ status: 'success' });
    },
    async id => {
      if (delayFirstRead && reads++ === 0) return new Promise(resolve => { delayedRead = resolve; });
      return response({ data: { image_gen_source: id === 2 ? 'gemini' : saved, gemini_has_key: stored, openai_has_key: stored,
        gemini_image_gen_model: 'gemini-saved-model', openai_image_gen_model: 'openai-saved-model' } });
    },
    async (id, options) => {
      if (statusError) throw new Error('Không đọc được trạng thái');
      return status(options?.source || (id === 2 ? 'gemini' : saved));
    },
    ...icons.map(() => () => null),
  );
  const render = (projectId = activeId) => { activeId = projectId; cursor = 0; renderEffects = []; return Component({ currentProject: { id: projectId } }); };
  // Chạy hiệu ứng mở dự án như khi mount thật, thay vì dựa vào nút làm mới đã gỡ.
  const load = async () => {
    render();
    renderEffects[1]();
    await new Promise(resolve => setImmediate(resolve));
  };
  const select = value => find(render(), node => node.type === 'input' && node.props.value === value).props.onChange();
  const submit = () => find(render(), node => node.type === 'form').props.onSubmit({ preventDefault() {} });
  return { calls, render, load, select, submit, releaseRead: () => delayedRead(response({ data: { image_gen_source: 'system' } })) };
}

for (const source of ['system', 'openai', 'gemini']) {
  test(`${source}: lưu đúng nguồn qua backend, không kiểm tra mạng hai lần ở frontend`, async () => {
    const app = setup(source);
    await app.load();
    await app.submit();
    assert.deepEqual(app.calls.map(([action]) => action), ['save']);
    const payload = app.calls[0][1];
    assert.equal(payload.image_gen_source, source);
    assert.equal(payload.image_gen_model, undefined);
    if (source === 'system') assert.deepEqual(payload, { image_gen_source: 'system' });
    else assert.equal(payload[`${source}_image_gen_model`], `${source}-saved-model`);
    const badge = find(app.render(), node => node.props?.config?.config_source);
    assert.equal(badge.props.config.image_gen_source, source);
    assert(find(app.render(), node => node.props?.className === 'atelier-settings-api-model'));
  });

  for (const outcome of ['invalid', 'network']) {
    test(`${source}: lỗi ${outcome} giữ cấu hình đang dùng và mở hộp thoại nhỏ`, async () => {
      const app = setup(source, outcome, { stored: true });
      await app.load();
      app.select(source === 'gemini' ? 'openai' : 'gemini');
      await app.submit();
      assert.equal(app.calls.length, 1);
      assert(find(app.render(), node => node.props?.id === 'project-key-validation-detail').props.children);
      const badge = find(app.render(), node => node.props?.config?.config_source);
      assert.equal(badge.props.config.image_gen_source, source);
      if (outcome === 'invalid') assert(find(app.render(), node => node.type === 'input' && node.props.type === 'password'));
    });
  }
}

test('đổi lựa chọn chưa lưu giữ thanh nguồn thực tế và model của từng bên', async () => {
  const app = setup('system');
  await app.load();
  app.select('gemini');
  const model = () => find(app.render(), node => node.props?.id === 'project-image-gen-model-display');
  model().props.onChange({ target: { value: 'gemini-draft' } });
  app.select('openai');
  assert.equal(model().props.value, 'openai-saved-model');
  model().props.onChange({ target: { value: 'openai-draft' } });
  app.select('gemini');
  assert.equal(model().props.value, 'gemini-draft');
  const badge = find(app.render(), node => node.props?.config?.config_source);
  assert.equal(badge.props.config.image_gen_source, 'system');
  await app.submit();
  assert.equal(app.calls[0][1].gemini_image_gen_model, 'gemini-draft');
  assert.equal(app.calls[0][1].openai_image_gen_model, undefined);
});

test('chọn mặc định ẩn key, kiểm tra thủ công gửi nguồn system thay vì key dự án', async () => {
  const app = setup('openai');
  await app.load();
  app.select('system');
  assert.equal(find(app.render(), node => node.type === 'input' && node.props.type === 'password'), null);
  await find(app.render(), node => node.props?.className === 'atelier-settings-btn-test').props.onClick();
  assert.deepEqual(app.calls, [['test', { image_gen_source: 'system' }]]);
});

test('lỗi đọc trạng thái không hiển thị cấu hình giả', async () => {
  const app = setup('system', 'success', { statusError: true });
  await app.load();
  assert.equal(find(app.render(), node => node.props?.config?.config_source).props.config.config_source, 'error');
  assert.equal(find(app.render(), node => node.props?.className === 'atelier-settings-api-model'), null);
});

test('phản hồi tải chậm của dự án cũ không ghi đè lựa chọn và trạng thái dự án mới', async () => {
  const app = setup('system', 'success', { delayFirstRead: true });
  const oldLoad = app.load();
  app.render(2);
  await app.load();
  app.releaseRead();
  await oldLoad;
  await new Promise(resolve => setImmediate(resolve));
  assert(find(app.render(), node => node.type === 'input' && node.props.value === 'gemini').props.checked);
  assert.equal(find(app.render(), node => node.props?.config?.config_source).props.config.image_gen_source, 'gemini');
});

test('lỗi schema dạng mảng được chuyển thành thông báo chữ, không phản chiếu input nhạy cảm', async () => {
  const app = setup('openai', 'schema');
  await app.load();
  await app.submit();
  const message = find(app.render(), node => node.props?.id === 'project-key-validation-detail').props.children;
  assert.equal(typeof message, 'string');
  assert(!message.includes('secret-input'));
});
