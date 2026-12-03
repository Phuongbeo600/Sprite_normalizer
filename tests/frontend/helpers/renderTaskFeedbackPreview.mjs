// Build a local visual fixture from the real components, without adding a production route.
import { build } from '../../../frontend/node_modules/esbuild/lib/main.js';
import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
const output = new URL('../../../frontend/temp/task-feedback-preview/', import.meta.url);
await mkdir(output, { recursive: true });
await build({
  entryPoints: [fileURLToPath(new URL('../fixtures/task-feedback-preview.jsx', import.meta.url))],
  outfile: fileURLToPath(new URL('preview.js', output)),
  bundle: true, format: 'esm', define: { 'process.env.NODE_ENV': '"development"' },
});
await writeFile(new URL('index.html', output), '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="preview.css"><title>Pixel loading preview</title><div id="root"></div><script type="module" src="preview.js"></script></html>');
await writeFile(new URL('verify.html', output), '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="preview.css"><title>Pixel loading checks</title><div id="root"></div><script>window.__VERIFY_TASK_FEEDBACK__=true;</script><script type="module" src="preview.js"></script></html>');
