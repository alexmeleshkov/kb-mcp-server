# Task Polling

**uses**: [[fastapi]], [[typescript]]

---

## Overview

Background task system for long-running queries that may exceed HTTP request timeouts. `POST /chat` (non-streaming) creates a background task and returns immediately with a `task_id`; the frontend polls `GET /tasks/{id}` every second until completion. The streaming endpoint (`POST /chat/stream`) is preferred in practice; task polling is the legacy/fallback mechanism.

**Key characteristics**:
- Singleton `TaskManager` (thread-safe double-checked locking)
- Each task runs in a daemon `threading.Thread`
- Task states: `pending` → `running` → `completed` | `failed`
- Progress: 0 → 10 (on start) → 100 (on completion)
- 24-hour max task age with hourly cleanup interval
- Frontend polls every 1 second with 5-minute (300s) timeout

---

## File Structure

```
backend/app/
  services/
    tasks.py               # TaskManager, Task, TaskStatus
  api/
    routes.py              # POST /chat (creates task), GET /tasks/{id}
frontend/src/
  services/
    api.ts                 # pollTaskStatus() — 1s interval, 300s timeout
```

---

## Implementation Patterns

### 1. TaskManager (tasks.py)

**Singleton pattern**:
```python
class TaskManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._tasks: dict[UUID, Task] = {}
                    cls._instance._cleanup_interval = 3600   # 1 hour
                    cls._instance._max_task_age = 86400      # 24 hours
        return cls._instance
```

**`run_task(task_id, func, *args, **kwargs)`**: Creates daemon thread, sets `task.progress = 10` on start, `task.progress = 100` on completion. Daemon thread exits when main process exits.

**`cleanup_old_tasks()`**: Iterates `_tasks`, removes tasks older than 86400 seconds. Called externally (not auto-scheduled in this codebase).

### 2. Non-Streaming Route (routes.py — `POST /chat`)

```python
task = task_manager.create_task()
task_manager.run_task(
    task.id,
    chat_service.process_message,
    user_message=chat_request.message,
    conversation_id=chat_request.conversation_id
)
return ChatResponse(
    conversation_id=...,
    message=ChatMessage(role=ASSISTANT, content="Processing your query..."),
    task_id=task.id,
    is_async=True
)
```

### 3. Task Status Route (routes.py — `GET /tasks/{task_id}`)

Returns `TaskStatusResponse` with `task_id`, `status`, `progress`, `error`, and `result` (when completed).
Returns HTTP 404 if task not found (unknown ID or cleaned up).

### 4. Frontend Polling (api.ts)

```typescript
async function pollTaskStatus(taskId: string): Promise<TaskResult> {
  const maxPolls = 300;  // 5 minutes at 1s interval
  for (let i = 0; i < maxPolls; i++) {
    const status = await getTaskStatus(taskId);
    if (status.status === 'completed') return status.result;
    if (status.status === 'failed') throw new Error(status.error);
    await sleep(1000);
  }
  throw new Error('Task timed out');
}
```

---

## ### db-chat-nl-master Implementation

- Task polling (`POST /chat`) is the legacy path; streaming (`POST /chat/stream`) is the primary path used by the React frontend
- `TaskManager` global instance at `tasks.py` module level: `task_manager = TaskManager()`
- `ChatService.process_message()` is the task function — non-streaming, returns `ChatResponse`
- Cleanup not auto-scheduled; 24-hour retention prevents memory growth for short-lived deployments
