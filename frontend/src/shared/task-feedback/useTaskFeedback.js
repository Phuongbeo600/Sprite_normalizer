import { useEffect, useId, useSyncExternalStore } from 'react';
import { taskFeedbackService } from './taskFeedbackService';

/** Pass active to adapt existing busy state; omit it to observe service.run(taskId, ...). */
export function useTaskFeedback({ active, taskId, title, description }) {
  const localId = useId();
  const id = taskId || localId;
  const tasks = useSyncExternalStore(taskFeedbackService.subscribe, taskFeedbackService.getSnapshot,
    taskFeedbackService.getSnapshot);
  useEffect(() => {
    if (!active) return undefined;
    const token = taskFeedbackService.start(id, { title, description });
    return () => taskFeedbackService.finish(id, token);
  }, [active, id, title, description]);
  return tasks.find(task => task.id === id) || null;
}
