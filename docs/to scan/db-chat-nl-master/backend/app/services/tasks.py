"""
Background task manager for long-running queries.
"""

import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
from uuid import UUID, uuid4

from ..core.logging import get_logger

logger = get_logger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    id: UUID
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: int = 0  # 0-100


class TaskManager:
    """Manages background tasks for long-running operations."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._tasks: dict[UUID, Task] = {}
                    cls._instance._cleanup_interval = 3600  # 1 hour
                    cls._instance._max_task_age = 86400  # 24 hours
        return cls._instance

    def create_task(self) -> Task:
        """Create a new task."""
        task = Task(id=uuid4())
        self._tasks[task.id] = task
        logger.info(f"Created task {task.id}")
        return task

    def get_task(self, task_id: UUID) -> Optional[Task]:
        """Get a task by ID."""
        return self._tasks.get(task_id)

    def run_task(self, task_id: UUID, func: Callable, *args, **kwargs) -> None:
        """Run a function in background thread."""
        task = self._tasks.get(task_id)
        if not task:
            logger.error(f"Task {task_id} not found")
            return

        def _run():
            try:
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.now()
                task.progress = 10
                logger.info(f"Task {task_id} started")

                # Execute the function
                result = func(*args, **kwargs)

                task.result = result
                task.status = TaskStatus.COMPLETED
                task.progress = 100
                task.completed_at = datetime.now()

                duration = (task.completed_at - task.started_at).total_seconds()
                logger.info(f"Task {task_id} completed in {duration:.2f}s")

            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                task.completed_at = datetime.now()
                logger.error(f"Task {task_id} failed: {e}")

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()

    def cleanup_old_tasks(self) -> int:
        """Remove tasks older than max_task_age."""
        now = datetime.now()
        removed = 0

        for task_id, task in list(self._tasks.items()):
            age = (now - task.created_at).total_seconds()
            if age > self._max_task_age:
                del self._tasks[task_id]
                removed += 1

        if removed > 0:
            logger.info(f"Cleaned up {removed} old tasks")

        return removed


# Global task manager instance
task_manager = TaskManager()
