/** Frontend-only task registry. Tokens keep old finally/cleanup calls from ending newer work. */
export function createTaskFeedbackService() {
  let tasks = [];
  const listeners = new Set();
  const publish = (next) => {
    tasks = next;
    listeners.forEach(listener => listener());
  };
  const service = {
    getSnapshot: () => tasks,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    start(id, { title = 'Đang xử lý…', description = '' } = {}) {
      const token = Symbol(id);
      publish([...tasks.filter(task => task.id !== id), { id, token, title, description, startedAt: Date.now() }]);
      return token;
    },
    finish(id, token) {
      const next = tasks.filter(task => task.id !== id || task.token !== token);
      if (next.length !== tasks.length) publish(next);
    },
    async run(id, options, operation) {
      const token = service.start(id, options);
      try { return await operation(); }
      finally { service.finish(id, token); }
    },
  };
  return service;
}

export const taskFeedbackService = createTaskFeedbackService();
