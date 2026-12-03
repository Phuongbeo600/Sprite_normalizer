import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createTaskFeedbackService } from '../../frontend/src/shared/task-feedback/taskFeedbackService.js';

test('separate tasks and stale cleanup cannot dismiss a replacement', () => {
  const service = createTaskFeedbackService();
  const first = service.start('image', { title: 'First' });
  const other = service.start('save', { title: 'Save' });
  const replacement = service.start('image', { title: 'Second' });
  service.finish('image', first);
  assert.equal(service.getSnapshot().find(t => t.id === 'image').title, 'Second');
  service.finish('image', replacement);
  assert.deepEqual(service.getSnapshot().map(t => t.id), ['save']);
  service.finish('save', other);
  assert.equal(service.getSnapshot().length, 0);
});

test('run exposes pending work and cleans up after success', async () => {
  const service = createTaskFeedbackService();
  let resolve;
  const pending = service.run('image', {}, () => new Promise(r => { resolve = r; }));
  assert.equal(service.getSnapshot().length, 1);
  resolve('result');
  assert.equal(await pending, 'result');
  assert.equal(service.getSnapshot().length, 0);
});

test('run preserves errors and always removes failed tasks', async () => {
  const service = createTaskFeedbackService();
  const error = new Error('provider failed');
  await assert.rejects(service.run('image', {}, () => { throw error; }), e => e === error);
  assert.equal(service.getSnapshot().length, 0);
});

test('subscribers are notified of lifecycle changes and can unsubscribe', () => {
  const service = createTaskFeedbackService();
  let calls = 0;
  const unsubscribe = service.subscribe(() => calls++);
  const empty = service.getSnapshot();
  assert.equal(empty, service.getSnapshot());
  const token = service.start('image');
  assert.equal(calls, 1);
  unsubscribe();
  service.finish('image', token);
  assert.equal(calls, 1);
});
