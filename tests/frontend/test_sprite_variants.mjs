// 1. THƯ VIỆN NỀN TẢNG (Kiểm thử lựa chọn phiên bản)
import assert from 'node:assert/strict';
import test from 'node:test';

// 2. THƯ VIỆN BÊN NGOÀI (Chỉ tạo cây phần tử, không tải ảnh thật)
import React from '../../frontend/node_modules/react/index.js';

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Chạy component với hook cô lập)
import { mountHook } from './helpers/hookHarness.mjs';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Bản lưu mẫu)
const sprite = { id: 1, name: 'Knight', has_raw: 1, has_processed: 1, frame_count: 15 };
const flatten = (node) => !node ? [] : Array.isArray(node) ? node.flatMap(flatten)
  : typeof node === 'object' ? [node, ...flatten(node.props?.children)] : [];
const label = (node) => flatten(node).filter((item) => item.type === 'span')
  .map((item) => item.props.children).flat().join(' ');

test('chi tiết bắt buộc chọn ảnh và chuyển đúng phiên bản cho tải/Workspace/Godot', async () => {
  const calls = [];
  const session = mountHook('frontend/src/features/project-assets/SpriteDetailsDialog.jsx', 'default', {
    selectedSprite: sprite, projectId: 7, onClose: () => calls.push('close'),
    onLoadSpriteToWorkspace() {},
    handleDownloadSprite: (...args) => calls.push(['download', ...args]),
    handleOpenInWorkspace: async (...args) => { calls.push(['workspace', ...args]); return true; },
    handleOpenInGodot: async (...args) => { calls.push(['godot', ...args]); return true; },
    handleDeleteSpriteVariant: async (...args) => { calls.push(['delete', ...args]); return true; },
  }, {}, { react: { createElement: React.createElement }, 'lucide-react': new Proxy({}, { get: () => () => null }), './AssetDetailModal': () => null, './SpriteFramesViewer': () => null, './ProtectedAssetImage': () => null });
  const nodes = () => flatten(session.value);
  const button = (text) => nodes().find((node) => node.type === 'button' && label(node).includes(text));
  const choose = (variant) => nodes().find((node) => node.type === 'button' && node.props['data-variant'] === variant);
  session.flushEffects(); session.render();
  assert.equal(button('Tải PNG').props.disabled, true);
  assert.equal(button('Workspace').props.disabled, true);
  choose('raw').props.onClick(); session.render();
  assert.equal(choose('raw').props['aria-pressed'], true);
  assert.equal(button('Tải PNG').props.disabled, false);
  await button('Tải PNG').props.onClick(); session.render();
  assert.deepEqual(calls[0], ['download', sprite, false]);
  await button('Workspace').props.onClick(); session.render();
  assert.deepEqual(calls[1], ['workspace', sprite, 'raw']);
  choose('processed').props.onClick(); session.render();
  await button('Godot').props.onClick(); session.render();
  assert.ok(calls.some((call) => Array.isArray(call) && call[0] === 'godot' && call[2] === 'processed'));
  await button('Xoá ảnh đã xử lý').props.onClick(); session.render();
  assert.ok(calls.some((call) => Array.isArray(call) && call[0] === 'delete' && call[2] === 'processed'));
  assert.equal(button('Tải PNG').props.disabled, true);
});

test('mục chỉ còn ảnh đã xử lý vẫn chọn được, mở lại chi tiết không giữ lựa chọn', () => {
  const mount = () => mountHook('frontend/src/features/project-assets/SpriteDetailsDialog.jsx', 'default', {
    selectedSprite: { ...sprite, has_raw: 0 }, projectId: 7,
  }, {}, { react: { createElement: React.createElement },
    'lucide-react': new Proxy({}, { get: () => () => null }),
    './AssetDetailModal': () => null, './SpriteFramesViewer': () => null, './ProtectedAssetImage': () => null });
  const session = mount();
  session.flushEffects(); session.render();
  const choices = flatten(session.value).filter((node) => node.type === 'button' && node.props['data-variant']);
  assert.equal(choices.length, 1);
  assert.equal(choices[0].props['data-variant'], 'processed');
  choices[0].props.onClick(); session.render();
  assert.equal(flatten(session.value).find((node) => node.props?.['data-variant']).props['aria-pressed'], true);
  const reopened = mount();
  assert.equal(flatten(reopened.value).find((node) => node.props?.['data-variant']).props['aria-pressed'], false);
});

for (const viewMode of ['grid', 'list']) {
  test(`danh sách ${viewMode} giữ chi tiết/tải/xoá bản lưu và bỏ Workspace/Godot`, () => {
    const session = mountHook('frontend/src/features/project-assets/SpriteAssetList.jsx', 'default', {
      currentProject: { id: 7 }, sprites: [sprite], viewMode,
    }, {}, { react: { createElement: React.createElement },
      'lucide-react': new Proxy({}, { get: () => () => null }),
      './ProtectedAssetImage': () => null, '../../shared/ui/PixelArtIcons': { PixelCrystal: () => null } });
    const titles = flatten(session.value).filter((node) => node.type === 'button').map((node) => node.props.title || '');
    assert.equal(titles.some((title) => /Workspace|Godot/.test(title)), false);
    assert.ok(titles.some((title) => /chi tiết/.test(title)));
    assert.ok(titles.some((title) => /Xoá bản lưu/.test(title)));
  });
}

test('Workspace raw không nhận frame processed; processed khôi phục frame; Godot nhận đúng ảnh', async () => {
  const calls = [], workspace = [], godot = [];
  const session = mountHook('frontend/src/features/project-assets/useProjectAssets.js', 'useProjectAssets', {
    currentProject: { id: 7 }, onLoadSpriteToWorkspace: (...args) => workspace.push(args),
    onTransferToGodot: (file) => godot.push(file),
  }, { fetch: async (url) => {
    calls.push(url);
    return { ok: true, blob: async () => new Blob([url]),
      json: async () => ({ frames: [{ frame_name: 'one.png', image_url: '/frame/1', frame_index: 0 }] }) };
  } });
  await session.value.handleOpenInWorkspace(sprite, 'raw');
  assert.match(await workspace[0][0].text(), /\/raw\?/);
  assert.equal(workspace[0][2], null);
  assert.equal(calls.some((url) => url.endsWith('/frames')), false);
  await session.value.handleOpenInWorkspace(sprite, 'processed');
  assert.match(await workspace[1][0].text(), /\/processed\?/);
  assert.equal(workspace[1][2].frames.length, 1);
  await session.value.handleOpenInGodot(sprite, 'raw');
  assert.match(await godot[0].text(), /\/raw\?/);
});

test('xoá riêng cập nhật danh sách và chi tiết; xoá bản cuối đóng chi tiết', async () => {
  let remaining = { ...sprite, has_raw: 0 };
  const urls = [];
  const session = mountHook('frontend/src/features/project-assets/useProjectAssets.js', 'useProjectAssets', {
    currentProject: { id: 7 },
  }, { window: { confirm: () => true }, alert: (text) => assert.fail(text), fetch: async (url, options) => {
    urls.push(url);
    if (options?.method === 'DELETE') return { ok: true, json: async () => ({ status: 'success', sprite: remaining, deleted: !remaining }) };
    return { ok: true, json: async () => ({ sprites: [sprite], characters: [] }) };
  } });
  await session.value.fetchAllAssets(); session.render();
  session.value.setSelectedSprite(sprite); session.render();
  await session.value.handleDeleteSpriteVariant(sprite, 'raw'); session.render();
  assert.equal(session.value.sprites[0].has_raw, 0);
  assert.equal(session.value.selectedSprite.has_raw, 0);
  remaining = null;
  await session.value.handleDeleteSpriteVariant(session.value.selectedSprite, 'processed'); session.render();
  assert.equal(session.value.sprites.length, 0);
  assert.equal(session.value.selectedSprite, null);
  assert.ok(urls.includes('/api/sprites/1/raw?project_id=7'));
  assert.ok(urls.includes('/api/sprites/1/processed?project_id=7'));
});
