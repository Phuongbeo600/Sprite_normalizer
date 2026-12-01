// 1. THƯ VIỆN NỀN TẢNG JAVASCRIPT
// Kiểm thử hợp đồng lưu ảnh và khôi phục bất đồng bộ.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

// 2. THƯ VIỆN BÊN NGOÀI
// Không dùng thư viện bổ sung.

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN
// Chạy luồng lưu thật với mạng và canvas được cách ly.
import * as persistence from '../../frontend/src/features/godot-testbed/characterPersistence.js';
import {createRosterState} from '../../frontend/src/features/godot-testbed/testbedSimulation.js';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH
// Ảnh thử chỉ tồn tại trong bộ nhớ, không dùng API thật.
function browserImages(t) {
  t.after(() => {delete globalThis.Image; delete globalThis.document;});
  globalThis.Image = class {
    set src(value) { this.naturalWidth = value.startsWith('blob:') ? 200 : 40; this.naturalHeight = value.startsWith('blob:') ? 180 : 60; this.url = value; queueMicrotask(() => {this.width = 40; this.height = 60; this.onload?.();}); }
  };
  globalThis.document = {createElement() {
    let image;
    return {getContext: () => ({drawImage(source) {image = source;}}), toDataURL: () => {
      assert.ok(image.width > 0, 'Ảnh phải được tải trước khi ghép');
      return 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==';
    }};
  }};
}

test('lưu sheet tạo mới chứa đủ 15 ảnh cùng kích thước và trả về id máy chủ', async (t) => {
  browserImages(t);
  let saved;
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/api/testbed/characters');
    saved = JSON.parse(options.body);
    return {ok: true, json: async () => ({id: 27})};
  });
  const character = {id: 'local', name: 'Mage', sheetImage: {width: 200, height: 180}, rows: 3, columns: 5, cellWidth: 40, cellHeight: 60, scale: 0.5, fps: 9};
  const result = await persistence.saveCharacterSheet(character, {projectId: 3, posX: 0, orderIndex: 2});
  assert.deepEqual({...saved, slots_data: undefined}, {project_id: 3, name: 'Mage', cell_width: 40, cell_height: 60, scale_ratio: 0.5, fps: 9, pos_x: 0, order_index: 2, slots_data: undefined});
  assert.equal(Object.keys(saved.slots_data).length, 15);
  assert.equal(saved.slots_data.up_4, 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==');
  assert.equal(result.dbId, 27);
});

test('thay sheet ghi ảnh mới theo id cũ và dữ liệu đã lưu ghép được sau tải lại', async (t) => {
  browserImages(t);
  let saved;
  t.mock.method(globalThis, 'fetch', async (_, options) => {
    saved = JSON.parse(options.body);
    return {ok: true, json: async () => ({id: 7})};
  });
  await persistence.saveCharacterSheet({dbId: 7, name: 'New', sheetImage: {width: 200, height: 180}, rows: 3, columns: 5, cellWidth: 40, cellHeight: 60, slotsData: {down_0: {url: 'old'}}}, {projectId: 3, posX: 120, orderIndex: 0});
  assert.equal(saved.id, 7);
  assert.notEqual(saved.slots_data.down_0, 'old');
  const restored = await persistence.restoreCharacterSheet({...saved, id: 7});
  assert.equal(restored.dbId, 7);
  assert.equal(restored.sheetUrl, 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==');
  assert.equal(restored.cellWidth, 40);
  assert.equal(restored.cellHeight, 60);
  assert.equal(Object.keys(restored.slotsData).length, 15);
});

test('lưu thất bại phát sinh lỗi theo detail máy chủ hoặc thông báo dự phòng', async (t) => {
  browserImages(t);
  t.mock.method(globalThis, 'fetch', async () => ({ok: false, status: 401, json: async () => ({detail: 'Yêu cầu đăng nhập'})}));
  await assert.rejects(persistence.saveCharacterSheet({name: 'Mage', sheetImage: {width: 200, height: 180}, rows: 3, columns: 5}, {projectId: 3}), /Yêu cầu đăng nhập/);
  t.mock.method(globalThis, 'fetch', async () => ({ok: false, status: 500}));
  await assert.rejects(persistence.saveCharacterSheet({name: 'Mage', sheetImage: {width: 200, height: 180}, rows: 3, columns: 5}, {projectId: 3}), /Không thể lưu ảnh nhân vật/);
});

test('nhận sheet không tự lưu; chỉ lưu khi người dùng bấm Lưu nhân vật và giữ id cũ khi cập nhật', async (t) => {
  browserImages(t);
  t.mock.method(URL, 'createObjectURL', () => 'blob:sheet');
  const source = readFileSync(new URL('../../frontend/src/features/godot-testbed/GodotTestbed.jsx', import.meta.url), 'utf8');
  const handlers = source.slice(source.indexOf('  const handleSaveCharacter'), source.indexOf('  const handleSwapCharacterOrder'));
  const requests = [];
  t.mock.method(globalThis, 'fetch', async (_, options) => {
    requests.push(JSON.parse(options.body));
    return {ok: true, json: async () => ({id: 12})};
  });
  for (const mode of ['vault-new', 'vault-replace', 'upload', 'incoming']) {
    const existing = {id: 'existing', dbId: 7, name: 'Mage', rows: 3, columns: 5, cellWidth: 40, cellHeight: 60, slotsData: {down_0: {url: 'old'}}};
    let characters = mode === 'vault-replace' ? [existing] : [];
    const effects = [];
    const file = {name: 'hero.png'};
    const scope = {
      saveCharacterSheet: persistence.saveCharacterSheet,
      currentProject: {id: 3}, characters, groundY: 540,
      savingCharId: null, setSavingCharId() {}, setSaveSuccessMsg() {},
      rosterStateRef: {current: mode === 'vault-replace' ? [createRosterState(120, 540)] : []},
      setCharacters(next) {characters = typeof next === 'function' ? next(characters) : next;},
      setActiveCharIdx() {}, setErrorMsg(message) {assert.equal(message, '');},
      useEffect(callback) {effects.push(callback);},
      incomingFile: mode === 'incoming' ? file : null,
      vaultPickerTargetCharIdx: mode === 'vault-replace' ? 0 : null,
      createRosterState, Image: globalThis.Image
    };
    const run = new Function(...Object.keys(scope), `${handlers}; return {handleSaveCharacter, handleAddCharacterSheet, handleSelectVaultAsset};`)(...Object.values(scope));
    const countBefore = requests.length;
    if (mode === 'incoming') effects.forEach((callback) => callback());
    else if (mode === 'upload') run.handleAddCharacterSheet({target: {files: [file]}});
    else run.handleSelectVaultAsset({sheetUrl: 'blob:vault', rows: 3, columns: 5});
    await new Promise((resolve) => setImmediate(resolve));

    // Không tự động gọi API lưu trước khi người dùng bấm nút Lưu nhân vật
    assert.equal(requests.length, countBefore);
    assert.equal(characters.length, 1);
    assert.equal(characters[0].hasUnsavedChanges, true);

    await run.handleSaveCharacter(characters[0], 0);
    const payload = requests.at(-1);
    assert.equal(requests.length, countBefore + 1);
    assert.equal(Object.keys(payload.slots_data).length, 15);
    assert.equal(payload.id, mode === 'vault-replace' ? 7 : undefined);
    assert.equal(characters[0].dbId, 12);
    assert.equal(characters[0].hasUnsavedChanges, false);
    assert.equal(characters[0].slotsData.down_0.url, 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==');
  }
});
