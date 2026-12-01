// 1. THƯ VIỆN NỀN TẢNG (Kiểm thử hợp đồng tạo ảnh)
import assert from 'node:assert/strict';
import test from 'node:test';

// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Chạy hook thật với chế độ AI xác định)
import { mountHook } from './helpers/hookHarness.mjs';
import { streamEnhancePromptApi } from '../../frontend/src/features/image-generation/imageGenerationApi.js';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

test('tạo ảnh chỉ gửi prompt chính, ảnh và số đo, bỏ negative/style riêng', async () => {
  const calls = [];
  const reference = 'data:image/png;base64,c3ByaXRl';
  const anatomy = { metrics: { height: 20 }, color_count: 8 };
  const session = mountHook('frontend/src/features/image-generation/useImageGeneration.js', 'useImageGeneration', {
    currentProject: { id: 9 }, incomingPrompt: 'pixel knight',
    incomingImage: reference, incomingAnatomyData: anatomy,
  }, {
    fetch: async (url, options) => {
      calls.push({ url, ...options });
      return { ok: true, json: async () => url.includes('/status')
        ? { ready: true, provider: 'openai', config_source: 'system' }
        : { images: [{ id: 'new', data_url: reference }], provider_used: 'openai', model_used: 'test-image' } };
    },
  }, { '../ai-settings/useAiMode': { useAiMode: () => ({ mode: 'online' }) } });
  try {
    session.flushEffects();
    await new Promise((resolve) => setImmediate(resolve));
    session.render();
    await session.value.handleGenerateImage();
    session.render();
    const body = JSON.parse(calls.find(({ url }) => url === '/api/image-gen/generate').body);
    assert.equal(body.prompt, 'pixel knight');
    assert.equal(body.image, reference);
    assert.deepEqual(body.metrics, anatomy.metrics);
    assert.equal(body.color_count, 8);
    assert.equal('negative_prompt' in body, false);
    assert.equal('style_preset' in body, false);
    assert.equal(session.value.generatedGallery[0].id, 'new');
  } finally {
    session.unmount();
  }
});

test('nâng cấp prompt giữ luồng SSE và auto_start sau khi bỏ style riêng', async (t) => {
  let sentBody;
  let completed = false;
  const chunks = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/api/image-gen/enhance-prompt/stream');
    sentBody = JSON.parse(options.body);
    return new Response('data: {"text":"Silver knight"}\n\ndata: [DONE]\n\n');
  });
  await streamEnhancePromptApi({
    prompt: 'knight', autoStart: false,
    onChunk: (text) => chunks.push(text),
    onDone: () => { completed = true; },
    onError: (message) => assert.fail(message),
  });
  assert.deepEqual(sentBody, { prompt: 'knight', auto_start: false });
  assert.deepEqual(chunks, ['Silver knight']);
  assert.equal(completed, true);
});
