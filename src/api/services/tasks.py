from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Protocol

from src.api.schemas import AppSettings, Message, TaskCreate, TaskStatus, TaskView, utc_now

logger = logging.getLogger(__name__)
Emit = Callable[[str, dict[str, Any]], Awaitable[None]]


class TaskControl:
    def __init__(self) -> None:
        self.agent: Any = None
        self.assistance_event = asyncio.Event()
        self.assistance_response: str | None = None

    def bind(self, agent: Any) -> None:
        self.agent = agent

    def pause(self) -> None:
        if self.agent:
            self.agent.pause()

    def resume(self) -> None:
        if self.agent:
            self.agent.resume()

    def stop(self) -> None:
        if self.agent:
            self.agent.state.stopped = True
            self.agent.state.paused = False

    def answer(self, response: str) -> None:
        self.assistance_response = response
        self.assistance_event.set()


class AgentRunner(Protocol):
    async def run(self, task_id: str, request: TaskCreate, control: TaskControl, emit: Emit) -> None: ...


class BrowserUseRunner:
    """Adapter around browser-use; imports heavy optional dependencies only for a real run."""

    async def run(self, task_id: str, request: TaskCreate, control: TaskControl, emit: Emit) -> None:
        from browser_use.browser.browser import BrowserConfig
        from browser_use.browser.context import BrowserContextConfig

        from src.agent.browser_use.browser_use_agent import BrowserUseAgent
        from src.browser.custom_browser import CustomBrowser
        from src.controller.custom_controller import CustomController
        from src.utils.llm_provider import get_llm_model

        settings = request.settings or AppSettings()
        agent_settings = settings.agent
        browser_settings = settings.browser

        def create_llm(llm_settings: Any) -> Any:
            return get_llm_model(
                provider=llm_settings.provider,
                model_name=llm_settings.model_name,
                temperature=llm_settings.temperature,
                base_url=llm_settings.base_url,
                api_key=llm_settings.api_key,
                num_ctx=llm_settings.ollama_num_ctx if llm_settings.provider == "ollama" else None,
            )

        llm = create_llm(agent_settings.llm)
        planner = create_llm(agent_settings.planner) if agent_settings.planner.enabled else None
        paths = [browser_settings.history_path, browser_settings.download_path]
        paths += [path for path in (browser_settings.recording_path, browser_settings.trace_path) if path]
        for path in paths:
            Path(path).mkdir(parents=True, exist_ok=True)

        async def ask_for_help(query: str, _context: Any) -> dict[str, str]:
            control.assistance_event.clear()
            control.assistance_response = None
            await emit("help", {"content": query})
            try:
                await asyncio.wait_for(control.assistance_event.wait(), timeout=3600)
            except asyncio.TimeoutError:
                return {"response": "No user response was received before timeout."}
            return {"response": control.assistance_response or ""}

        controller = CustomController(ask_assistant_callback=ask_for_help)
        await controller.setup_mcp_client(agent_settings.mcp_server_config)
        browser: Any = None
        context: Any = None
        try:
            extra_args: list[str] = []
            binary = browser_settings.browser_binary_path
            if browser_settings.use_own_browser:
                binary = os.getenv("BROWSER_PATH") or binary
                user_data = browser_settings.browser_user_data_dir or os.getenv("BROWSER_USER_DATA")
                if user_data:
                    extra_args.append(f"--user-data-dir={user_data}")
            else:
                binary = None

            browser = CustomBrowser(config=BrowserConfig(
                headless=browser_settings.headless,
                disable_security=browser_settings.disable_security,
                browser_binary_path=binary,
                extra_browser_args=extra_args,
                wss_url=browser_settings.wss_url,
                cdp_url=browser_settings.cdp_url,
                new_context_config=BrowserContextConfig(
                    window_width=browser_settings.window_width,
                    window_height=browser_settings.window_height,
                ),
            ))
            context = await browser.new_context(config=BrowserContextConfig(
                trace_path=browser_settings.trace_path,
                save_recording_path=browser_settings.recording_path,
                save_downloads_path=browser_settings.download_path,
                window_width=browser_settings.window_width,
                window_height=browser_settings.window_height,
            ))

            async def on_step(state: Any, output: Any, step: int) -> None:
                output_data = output.model_dump(mode="json", exclude_none=True) if hasattr(output, "model_dump") else str(output)
                await emit("step", {
                    "step": step,
                    "content": json.dumps(output_data, ensure_ascii=False, indent=2),
                    "screenshot": getattr(state, "screenshot", None),
                })

            async def on_done(history: Any) -> None:
                await emit("result", {
                    "content": history.final_result() or "Task completed",
                    "duration": history.total_duration_seconds(),
                    "tokens": history.total_input_tokens(),
                })

            def done_callback(history: Any) -> None:
                asyncio.create_task(on_done(history))

            output_dir = Path(browser_settings.history_path) / task_id
            output_dir.mkdir(parents=True, exist_ok=True)
            history_file = output_dir / f"{task_id}.json"
            gif_file = output_dir / f"{task_id}.gif"
            agent = BrowserUseAgent(
                task=request.task,
                llm=llm,
                browser=browser,
                browser_context=context,
                controller=controller,
                register_new_step_callback=on_step,
                register_done_callback=done_callback,
                use_vision=agent_settings.llm.use_vision,
                override_system_message=agent_settings.override_system_prompt,
                extend_system_message=agent_settings.extend_system_prompt,
                max_input_tokens=agent_settings.max_input_tokens,
                max_actions_per_step=agent_settings.max_actions,
                tool_calling_method=agent_settings.tool_calling_method,
                planner_llm=planner,
                use_vision_for_planner=agent_settings.planner.use_vision if planner else False,
                source="fastapi",
            )
            agent.state.agent_id = task_id
            agent.settings.generate_gif = str(gif_file)
            control.bind(agent)
            history = await agent.run(max_steps=agent_settings.max_steps)
            agent.save_history(str(history_file))
            await emit("artifacts", {"history": str(history_file), "gif": str(gif_file) if gif_file.exists() else None})
        finally:
            if context:
                await context.close()
            if browser:
                await browser.close()
            await controller.close_mcp_client()


class TaskService:
    def __init__(self, runner: AgentRunner | None = None, max_concurrent_tasks: int = 1) -> None:
        self._runner = runner or BrowserUseRunner()
        self._tasks: dict[str, TaskView] = {}
        self._controls: dict[str, TaskControl] = {}
        self._jobs: dict[str, asyncio.Task[None]] = {}
        self._artifacts: dict[str, dict[str, Path]] = {}
        self._semaphore = asyncio.Semaphore(max_concurrent_tasks)
        self._lock = asyncio.Lock()

    async def create(self, request: TaskCreate) -> TaskView:
        task_id = str(uuid.uuid4())
        now = utc_now()
        view = TaskView(
            id=task_id,
            task=request.task,
            status=TaskStatus.queued,
            created_at=now,
            updated_at=now,
            messages=[Message(role="user", content=request.task)],
        )
        async with self._lock:
            self._tasks[task_id] = view
            self._controls[task_id] = TaskControl()
            self._jobs[task_id] = asyncio.create_task(self._execute(task_id, request))
        return view.model_copy(deep=True)

    async def _execute(self, task_id: str, request: TaskCreate) -> None:
        async with self._semaphore:
            await self._set_status(task_id, TaskStatus.running)

            async def emit(event: str, payload: dict[str, Any]) -> None:
                view = self._tasks[task_id]
                if event == "step":
                    view.messages.append(Message(role="assistant", content=payload["content"], step=payload.get("step")))
                    view.screenshot = payload.get("screenshot")
                elif event == "help":
                    view.status = TaskStatus.waiting_for_input
                    view.messages.append(Message(role="assistant", content=payload["content"]))
                elif event == "result":
                    view.result = payload["content"]
                    view.messages.append(Message(role="assistant", content=payload["content"]))
                elif event == "artifacts":
                    self._artifacts[task_id] = {
                        kind: Path(path).resolve()
                        for kind, path in payload.items()
                        if path
                    }
                    view.history_url = f"/api/tasks/{task_id}/artifacts/history" if payload.get("history") else None
                    view.gif_url = f"/api/tasks/{task_id}/artifacts/gif" if payload.get("gif") else None
                view.updated_at = utc_now()

            try:
                await self._runner.run(task_id, request, self._controls[task_id], emit)
                current = self._tasks[task_id].status
                await self._set_status(task_id, TaskStatus.cancelled if current == TaskStatus.stopping else TaskStatus.completed)
            except asyncio.CancelledError:
                await self._set_status(task_id, TaskStatus.cancelled)
                raise
            except Exception as exc:
                logger.exception("Task %s failed", task_id)
                view = self._tasks[task_id]
                view.error = f"{type(exc).__name__}: {exc}"
                view.messages.append(Message(role="assistant", content=f"Task failed: {view.error}"))
                await self._set_status(task_id, TaskStatus.failed)

    async def _set_status(self, task_id: str, status: TaskStatus) -> None:
        view = self._tasks[task_id]
        view.status = status
        view.updated_at = utc_now()

    def get(self, task_id: str) -> TaskView | None:
        view = self._tasks.get(task_id)
        return view.model_copy(deep=True) if view else None

    def list(self) -> list[TaskView]:
        return [item.model_copy(deep=True) for item in sorted(self._tasks.values(), key=lambda value: value.created_at, reverse=True)]

    async def pause(self, task_id: str) -> TaskView | None:
        if task_id not in self._tasks:
            return None
        self._controls[task_id].pause()
        await self._set_status(task_id, TaskStatus.paused)
        return self.get(task_id)

    async def resume(self, task_id: str) -> TaskView | None:
        if task_id not in self._tasks:
            return None
        self._controls[task_id].resume()
        await self._set_status(task_id, TaskStatus.running)
        return self.get(task_id)

    async def stop(self, task_id: str) -> TaskView | None:
        if task_id not in self._tasks:
            return None
        self._controls[task_id].stop()
        await self._set_status(task_id, TaskStatus.stopping)
        return self.get(task_id)

    async def answer(self, task_id: str, response: str) -> TaskView | None:
        if task_id not in self._tasks:
            return None
        view = self._tasks[task_id]
        view.messages.append(Message(role="user", content=response))
        self._controls[task_id].answer(response)
        await self._set_status(task_id, TaskStatus.running)
        return self.get(task_id)

    def artifact_path(self, task_id: str, kind: str) -> Path | None:
        path = self._artifacts.get(task_id, {}).get(kind)
        return path if path and path.is_file() else None

    async def shutdown(self) -> None:
        for control in self._controls.values():
            control.stop()
        running = [job for job in self._jobs.values() if not job.done()]
        if running:
            done, pending = await asyncio.wait(running, timeout=5)
            for job in pending:
                job.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
