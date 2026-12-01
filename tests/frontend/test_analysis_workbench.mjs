// 1. THƯ VIỆN NỀN TẢNG (Hành vi của bàn phân tích)
import assert from 'node:assert/strict';
import test from 'node:test';
// 2. THƯ VIỆN BÊN NGOÀI (Tạo cây React, không gọi API thật)
import React from '../../frontend/node_modules/react/index.js';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Bộ chạy hook)
import { mountHook } from './helpers/hookHarness.mjs';
// 4. CẤU HÌNH (Dữ liệu tham chiếu mẫu)
const flatten = (node) => !node ? [] : Array.isArray(node) ? node.flatMap(flatten)
  : typeof node === 'object' ? [node, ...flatten(node.props?.children)] : [];
const text = (node) => !node ? '' : Array.isArray(node) ? node.map(text).join(' ')
  : typeof node === 'object' ? text(node.props?.children) : String(node);
const mount = (props = {}) => mountHook('frontend/src/features/character-analysis/components/TabReferenceView.jsx', 'default', props, {}, {
  react: { createElement: React.createElement, Fragment: React.Fragment, useId: () => 'analysis-test' },
  'lucide-react': Object.fromEntries(['FolderOpen', 'LoaderCircle', 'Palette', 'Ruler', 'Crop', 'ArrowRight', 'AlertTriangle', 'CheckCircle2', 'Minus', 'Plus', 'Maximize2', 'Image'].map((name) => [name, () => null])),
  './SpriteMeasurementEditor': () => null, './PaletteMetricsSection': () => null,
  '../../../shared/ui/PixelArtIcons': { PixelCrystal: () => null },
  '../analysis-atelier.css': {}, '../analysis-workbench.css': {},
});

test('chưa có ảnh vẫn có hai tab, không tạo số đo/màu giả và khoá công cụ đo', () => {
  const session = mount();
  const nodes = flatten(session.value);
  assert.equal(nodes.filter((node) => node.props?.role === 'tab').length, 2);
  assert.equal(nodes.find((node) => node.type === 'button' && text(node).includes('Mở công cụ đo')).props.disabled, true);
  assert.equal(text(session.value).includes('--:1'), false);
  assert.equal(nodes.some((node) => node.type === 'table'), false);
});

test('số đo thủ công và trạng thái che khuất hiển thị đúng trong bảng', () => {
  const session = mount({ reference: { name: 'knight.png', url: 'blob:knight' }, referenceSize: [96, 128],
    manualRegions: { measurements: { body_height: { status: 'measured', value_px: 106 }, head_width: { occluded: true } } } });
  assert.ok(flatten(session.value).some((node) => node.type === 'table'));
  assert.match(text(session.value), /106 px/);
  assert.match(text(session.value), /Che khuất/);
  assert.match(text(session.value), /2\/11/);
});

test('chuyển tab màu giữ dữ liệu, gọi đúng phân tích và chuyển tệp/bảng màu sang Workspace', () => {
  const calls = [];
  const file = new File(['x'], 'knight.png');
  const session = mount({ reference: { name: file.name, file, url: 'blob:knight' },
    palette: { total_colors: 2, dominant_colors: [{ hex_code: '#112233' }, { hex_code: '#ffffff' }] },
    onMeasure: (action) => calls.push(action), onTransferToWorkspace: (...args) => calls.push(args) });
  flatten(session.value).find((node) => node.props?.role === 'tab' && text(node).includes('Bảng màu')).props.onClick(); session.render();
  const nodes = flatten(session.value);
  assert.match(text(session.value), /2 màu/);
  nodes.find((node) => node.type === 'button' && text(node).includes('Phân tích màu')).props.onClick();
  assert.equal(calls[0], 'colors');
  nodes.find((node) => node.type === 'button' && text(node).includes('Workspace')).props.onClick();
  assert.deepEqual(calls[1], [file, ['#112233', '#ffffff']]);
});
