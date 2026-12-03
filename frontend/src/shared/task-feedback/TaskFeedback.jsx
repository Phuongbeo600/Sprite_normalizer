import React, { useEffect, useId, useRef, useState } from 'react';
import { useTaskFeedback } from './useTaskFeedback';
import PixelForgeLoader from './PixelForgeLoader';
import './task-feedback.css';

function WaitingPanel({ task, title, description }) {
  const [seconds, setSeconds] = useState(0);
  const [paused, setPaused] = useState(false);
  const startedAt = useRef(task?.startedAt || Date.now());
  const panelRef = useRef(null);
  const headingId = useId();
  useEffect(() => {
    const previousFocus = document.activeElement;
    const panel = panelRef.current;
    panel?.focus({ preventScroll: true });
    const timer = window.setInterval(() => setSeconds(Math.max(0, Math.floor((Date.now() - startedAt.current) / 1000))), 1000);
    return () => {
      window.clearInterval(timer);
      // Respect focus moved by the result stage or the user navigating elsewhere.
      if (previousFocus?.isConnected && (panel?.contains(document.activeElement) || document.activeElement === document.body)) {
        previousFocus.focus?.({ preventScroll: true });
      }
    };
  }, []);
  const elapsed = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
  return <div className={`task-feedback-overlay${paused ? ' is-paused' : ''}`}>
    <section className="task-feedback-panel" ref={panelRef} tabIndex={-1} aria-labelledby={headingId}>
      <PixelForgeLoader />
      <div role="status" aria-live="polite" aria-atomic="true">
        <h3 id={headingId}>{task?.title || title}</h3>
        {(task?.description || description) && <p className="task-feedback-description">{task?.description || description}</p>}
      </div>
      <div className="task-feedback-cells" aria-hidden="true">
        {Array.from({ length: 16 }, (_, index) => <i key={index} style={{ '--cell': index }} />)}
      </div>
      <p className="task-feedback-elapsed">Đã chờ <time>{elapsed}</time></p>
      <p className="task-feedback-hint" role="status">
        {seconds >= 45 ? 'Đang chờ phản hồi lâu hơn bình thường. Bạn giữ trang mở nhé.' : 'Bạn giữ trang mở trong lúc chờ nhé.'}
      </p>
      <button type="button" className="task-feedback-motion" aria-pressed={paused} onClick={() => setPaused(value => !value)}>
        {paused ? 'Bật hiệu ứng chuyển động' : 'Tạm dừng hiệu ứng chuyển động'}
      </button>
    </section>
  </div>;
}

/** Local boundary: blocks only its content, leaving navigation and the rest of the page usable. */
export default function TaskFeedback({ active, taskId, title = 'Đang xử lý…', description = '', children }) {
  const task = useTaskFeedback({ active, taskId, title, description });
  const busy = active === undefined ? Boolean(task) : Boolean(active);
  return <div className={`task-feedback-boundary${busy ? ' is-busy' : ''}`}>
    <div className="task-feedback-content" aria-busy={busy} inert={busy ? '' : undefined}>
      {children}
    </div>
    {busy && <WaitingPanel task={task} title={title} description={description} />}
  </div>;
}
