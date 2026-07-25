import asyncio
from .workspace import add_log
from .websocket import manager as ws_manager


class AgentTaskQueue:
    """Pipeline-based task queue for multi-agent video generation."""

    def __init__(self):
        self.queues: dict[str, asyncio.Queue] = {}
        self.running: dict[str, bool] = {}

    async def submit(self, workspace_id: str, command: str, script_data: dict, on_complete_async=None):
        """Submit a new video generation task."""
        if workspace_id not in self.queues:
            self.queues[workspace_id] = asyncio.Queue()
            self.running[workspace_id] = True

        task = {
            "workspace_id": workspace_id,
            "command": command,
            "script_data": script_data,
            "on_complete_async": on_complete_async,
        }
        await self.queues[workspace_id].put(task)

        if self.running.get(workspace_id):
            asyncio.create_task(self._process_queue(workspace_id))

    async def _process_queue(self, workspace_id: str):
        queue = self.queues.get(workspace_id)
        if not queue:
            return

        while self.running.get(workspace_id):
            try:
                task = await asyncio.wait_for(queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            try:
                await self._process_task(task)
            except Exception as e:
                await self._broadcast_log(task["workspace_id"], "error", "タスクキュー", str(e))

    async def _process_task(self, task: dict):
        ws_id = task["workspace_id"]
        agents = [
            ("トレンドアナリスト", self._agent_trend),
            ("脚本家", self._agent_script),
            ("ディレクター", self._agent_director),
            ("編集者", self._agent_editor),
            ("品質評価者", self._agent_quality),
        ]

        context = {**task["script_data"]}

        for agent_name, agent_func in agents:
            await self._broadcast_log(ws_id, "info", agent_name, f"処理を開始しました...")
            try:
                context = await agent_func(ws_id, context)
                await self._broadcast_log(ws_id, "info", agent_name, f"処理が完了しました")
            except Exception as e:
                await self._broadcast_log(ws_id, "error", agent_name, f"エラー: {str(e)}")
                break

        if task.get("on_complete_async"):
            try:
                await task["on_complete_async"](context)
            except Exception:
                pass

        await ws_manager.broadcast({
            "type": "agent_pipeline_complete",
            "workspace_id": ws_id,
        })

    async def _agent_trend(self, ws_id: str, ctx: dict) -> dict:
        from .scheduler import get_cached_trends
        trends = get_cached_trends()
        top_trends = trends[:5] if trends else []
        titles = [t["title"] for t in top_trends]
        ctx["trends"] = titles
        await self._broadcast_log(ws_id, "info", "トレンドアナリスト", f"トップトレンド: {', '.join(titles[:3])}" if titles else "トレンドデータなし")
        await asyncio.sleep(0.5)
        return ctx

    async def _agent_script(self, ws_id: str, ctx: dict) -> dict:
        narration = ctx.get("narration", ctx.get("command", ""))
        ctx["script"] = {
            "lines": [narration],
            "bgm_mood": ctx.get("bgm_mood", "calm"),
            "duration": ctx.get("duration_seconds", 5),
        }
        await self._broadcast_log(ws_id, "info", "脚本家", f"台本生成: {narration[:50]}...")
        await asyncio.sleep(0.5)
        return ctx

    async def _agent_director(self, ws_id: str, ctx: dict) -> dict:
        ctx["direction"] = {
            "style": ctx.get("style", "3d"),
            "subject": ctx.get("subject", "character"),
            "action": ctx.get("action", "idle"),
            "camera": ctx.get("camera_movement", "static"),
            "color": ctx.get("color_scheme", "bright"),
        }
        await self._broadcast_log(ws_id, "info", "ディレクター", f"演出決定: {ctx['direction']['action']} by {ctx['direction']['subject']}")
        await asyncio.sleep(0.3)
        return ctx

    async def _agent_editor(self, ws_id: str, ctx: dict) -> dict:
        await self._broadcast_log(ws_id, "info", "編集者", "編集パラメータを設定中...")
        ctx["edit_params"] = {
            "resolution": [1080, 1920],
            "fps": 30,
            "codec": "h264",
        }
        await asyncio.sleep(0.3)
        return ctx

    async def _agent_quality(self, ws_id: str, ctx: dict) -> dict:
        issues = []
        if not ctx.get("narration"):
            issues.append("ナレーションが空です")
        if len(ctx.get("narration", "")) > 200:
            issues.append("ナレーションが長すぎます")
        ctx["quality_report"] = {
            "score": 8 if not issues else 5,
            "issues": issues,
        }
        msg = f"品質チェック: スコア={ctx['quality_report']['score']}/10" + (f" 警告: {', '.join(issues)}" if issues else "")
        await self._broadcast_log(ws_id, "info", "品質評価者", msg)
        await asyncio.sleep(0.3)
        return ctx

    async def _broadcast_log(self, ws_id: str, level: str, agent: str, message: str):
        log = await add_log(ws_id, level, agent, message)
        await ws_manager.broadcast({
            "type": "log",
            "workspace_id": ws_id,
            "log": log.model_dump(),
        })


_task_queue = AgentTaskQueue()


def get_task_queue() -> AgentTaskQueue:
    return _task_queue
