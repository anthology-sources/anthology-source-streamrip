"""Download tasks. Placeholder: sprint 4 adds the runner, waiting, restart and the state on disk
(docs/sprint-plan.md). Until then every track fails with a message and nothing is written."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from anthology_source_streamrip.core.errors import NotFound

NOT_YET = "This version of the service cannot download yet."


@dataclass
class TaskItem:
    ref: str
    state: Literal["queued", "running", "waiting", "done", "failed"] = "queued"
    progress: float = 0.0
    file: str | None = None
    message: str | None = None


@dataclass
class Task:
    items: list[TaskItem]
    state: Literal["running", "waiting", "done", "failed"] = "running"
    waiting_until: datetime | None = None
    waiting_reason: Literal["rate_limited", "login_required"] | None = None


class Tasks:
    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}

    def create(self, refs: list[str]) -> str:
        task_id = str(uuid.uuid4())
        items = [TaskItem(ref, state="failed", message=NOT_YET) for ref in dict.fromkeys(refs)]
        self._tasks[task_id] = Task(items, state="failed")
        return task_id

    def get(self, task_id: str) -> Task:
        if task_id not in self._tasks:
            raise NotFound("There is no such task (any more).")
        return self._tasks[task_id]

    async def cancel(self, task_id: str) -> None:
        self.get(task_id)
