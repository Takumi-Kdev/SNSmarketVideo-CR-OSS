import asyncio
import uuid
from datetime import datetime, timezone
from .websocket import manager as ws_manager


class BatchTask:
    def __init__(self, task_id: str, workspace_id: str, command: str, priority: int = 1):
        self.id = task_id
        self.workspace_id = workspace_id
        self.command = command
        self.priority = priority  # 1=high, 2=medium, 3=low
        self.status = "waiting"  # waiting, running, complete, error
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.finished_at = None
        self.error = None
        self.result = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "command": self.command[:80],
            "priority": self.priority,
            "status": self.status,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
            "error": self.error,
        }


class BatchManager:
    def __init__(self):
        self.tasks: dict[str, BatchTask] = {}
        self.queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.running = False
        self.current_task_id: str | None = None

    async def submit(self, workspace_id: str, command: str, priority: int = 2) -> BatchTask:
        task_id = str(uuid.uuid4())[:8]
        task = BatchTask(task_id, workspace_id, command, priority)
        self.tasks[task_id] = task
        await self.queue.put((priority, task_id))
        await self._broadcast_status()

        if not self.running:
            self.running = True
            asyncio.create_task(self._process())

        return task

    async def submit_batch(self, workspace_id: str, commands: list[str], priority: int = 2) -> list[BatchTask]:
        tasks = []
        for cmd in commands:
            task = await self.submit(workspace_id, cmd, priority)
            tasks.append(task)
        return tasks

    async def _process(self):
        while True:
            try:
                priority, task_id = await asyncio.wait_for(self.queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                if self.queue.empty():
                    self.running = False
                    self.current_task_id = None
                    await self._broadcast_status()
                    break
                continue

            task = self.tasks.get(task_id)
            if not task:
                continue

            self.current_task_id = task_id
            task.status = "running"
            await self._broadcast_status()

            try:
                from .main import _run_video_generation_from_analysis_sync
                await _run_video_generation_from_analysis_sync(task.workspace_id, task.command)
                task.status = "complete"
                task.finished_at = datetime.now(timezone.utc).isoformat()
            except Exception as e:
                task.status = "error"
                task.error = str(e)
                task.finished_at = datetime.now(timezone.utc).isoformat()

            await self._broadcast_status()

    async def _broadcast_status(self):
        active = [t.to_dict() for t in self.tasks.values() if t.status in ("waiting", "running")]
        await ws_manager.broadcast({
            "type": "batch_status",
            "current_task_id": self.current_task_id,
            "queue_length": len(active),
            "tasks": active[-20:],
        })

    def get_status(self) -> dict:
        all_tasks = [t.to_dict() for t in self.tasks.values()]
        waiting = sum(1 for t in all_tasks if t["status"] == "waiting")
        running = sum(1 for t in all_tasks if t["status"] == "running")
        complete = sum(1 for t in all_tasks if t["status"] == "complete")
        error = sum(1 for t in all_tasks if t["status"] == "error")
        return {
            "total": len(all_tasks),
            "waiting": waiting,
            "running": running,
            "complete": complete,
            "error": error,
            "current_task_id": self.current_task_id,
            "tasks": all_tasks[-30:],
        }


_batch_manager = BatchManager()


def get_batch_manager() -> BatchManager:
    return _batch_manager
