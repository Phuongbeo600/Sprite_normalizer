# Task feedback

Frontend-only feedback; it does not call APIs, retry operations or cancel server work.

## Existing busy state

```jsx
import TaskFeedback from './TaskFeedback';

<TaskFeedback active={saving} title="Đang lưu…" description="Đang lưu phiên làm việc">
  <YourForm />
</TaskFeedback>
```

Only the content inside the boundary is inert. State changes and unmounts remove the task automatically. Each boundary gets its own ID by default.

## Wrap an asynchronous operation

```jsx
import TaskFeedback from './TaskFeedback';
import { taskFeedbackService } from './taskFeedbackService';

// Use a unique ID per operation/view. Omit active to observe this ID.
<TaskFeedback taskId="project-export"><ExportForm /></TaskFeedback>

const result = await taskFeedbackService.run('project-export', {
  title: 'Đang xuất tài nguyên…',
  description: 'Đang chuẩn bị tệp tải xuống',
}, () => exportAssets());
```

`run` returns the original result or throws the original error; feedback is removed in `finally`. Keep error/result handling in the calling feature. Do not combine `active` and `run` for the same task ID. For manual lifecycles, retain the token from `start(id, options)` and pass it to `finish(id, token)`; stale tokens cannot end newer tasks.

The timer is elapsed time, not progress. After 45 seconds the panel says it is waiting longer than usual. Animation can be paused independently of the operation, and respects `prefers-reduced-motion`. The forge is a standalone SVG component with CSS animations, requiring no generated bitmap or new dependencies.
