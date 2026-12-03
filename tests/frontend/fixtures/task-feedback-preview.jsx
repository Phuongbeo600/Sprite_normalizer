import React, { useEffect, useState } from '../../../frontend/node_modules/react/index.js';
import { createRoot } from '../../../frontend/node_modules/react-dom/client.js';
import TaskFeedback from '../../../frontend/src/shared/task-feedback/TaskFeedback.jsx';
import { taskFeedbackService } from '../../../frontend/src/shared/task-feedback/taskFeedbackService.js';

function Preview() {
  const [active, setActive] = useState(true);
  const [checks, setChecks] = useState('');
  useEffect(() => {
    if (!window.__VERIFY_TASK_FEEDBACK__) return;
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
    const assert = (condition, message) => { if (!condition) throw new Error(message); };
    (async () => {
      await wait(1300);
      const content = document.querySelector('.task-feedback-content');
      const panel = document.querySelector('.task-feedback-panel');
      assert(content.inert, 'Editor must be inert');
      assert(document.activeElement === panel, 'Waiting panel receives focus');
      content.querySelector('textarea').focus();
      assert(document.activeElement === panel, 'Inert editor cannot take focus');
      assert(document.querySelector('time').textContent !== '00:00', 'Elapsed time advances');
      assert(taskFeedbackService.getSnapshot().length === 1, 'Activity registered');
      document.querySelector('.task-feedback-motion').click();
      await wait(50);
      assert(document.querySelector('.task-feedback-overlay').classList.contains('is-paused'), 'Motion can pause');
      assert(document.documentElement.scrollWidth <= window.innerWidth, 'No horizontal overflow');
      setActive(false);
      await wait(100);
      assert(!document.querySelector('.task-feedback-overlay'), 'Panel closes after work');
      assert(!content.inert, 'Editor unlocked');
      assert(taskFeedbackService.getSnapshot().length === 0, 'Task cleaned up');
      setActive(true);
      setChecks('PASS: inert, focus, timer, pause, layout, cleanup');
    })().catch(error => setChecks(`FAIL: ${error.message}`));
  }, []);
  return <main style={{ maxWidth: 1040, margin: '40px auto', padding: 16 }}>
    {checks && <p style={{ color: checks.startsWith('PASS') ? '#92dfa4' : '#ff8d8d' }}>{checks}</p>}
    <h1 style={{ fontSize: 24 }}>Phòng Rèn Ảnh AI</h1>
    <p style={{ color: '#ada2c0', marginBottom: 24 }}>Tạo nhân vật Pixel Art và Sprite Sheet</p>
    <TaskFeedback active={active} title="Đang rèn ảnh Sprite…" description="AI đang tạo ảnh từ mô tả của bạn">
      <div style={{ padding: 24, background: '#1c152c', border: '1px solid #6a527b', borderRadius: 12 }}>
        <label htmlFor="prompt">Mô tả nhân vật / Sprite cần tạo</label>
        <textarea id="prompt" defaultValue="Hiệp sĩ pixel 16-bit, mặc giáp bạc, cầm kiếm…" style={{ display: 'block', boxSizing: 'border-box', width: '100%', height: 160, margin: '16px 0', background: '#110e1b', color: '#f5f3ff', padding: 16 }} />
        <button onClick={() => setActive(true)}>Bắt Đầu Rèn Đúc Ảnh Sprite</button>
      </div>
    </TaskFeedback>
    <button style={{ marginTop: 20 }} onClick={() => setActive(value => !value)}>Chuyển trạng thái để kiểm tra</button>
  </main>;
}
document.body.style.cssText = 'margin:0;background:#100d19;color:#f5f3ff;font-family:Segoe UI,sans-serif';
createRoot(document.getElementById('root')).render(<Preview />);
