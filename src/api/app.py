from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.schemas import AppSettings, AssistanceResponse, TaskCreate, TaskView
from src.api.services.settings import SettingsService
from src.api.services.tasks import TaskService
from src.utils.config import model_names


def create_app(task_service: TaskService | None = None, settings_path: Path | None = None) -> FastAPI:
    tasks = task_service or TaskService()
    settings = SettingsService(settings_path or Path("./tmp/settings.json"))

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await tasks.shutdown()

    app = FastAPI(
        title="Browser Use API",
        version="2.0.0",
        description="API-first browser automation service",
        lifespan=lifespan,
    )
    app.state.tasks = tasks
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    api = APIRouter(prefix="/api")

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/meta/providers")
    async def providers() -> dict[str, list[str]]:
        return model_names

    @api.get("/settings", response_model=AppSettings)
    async def get_settings() -> AppSettings:
        return settings.load()

    @api.put("/settings", response_model=AppSettings)
    async def put_settings(value: AppSettings) -> AppSettings:
        return settings.save(value)

    @api.get("/tasks", response_model=list[TaskView])
    async def list_tasks() -> list[TaskView]:
        return tasks.list()

    @api.post("/tasks", response_model=TaskView, status_code=202)
    async def create_task(value: TaskCreate) -> TaskView:
        value.settings = value.settings or settings.load()
        return await tasks.create(value)

    def find_task(task_id: str) -> TaskView:
        task = tasks.get(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        return task

    @api.get("/tasks/{task_id}", response_model=TaskView)
    async def get_task(task_id: str) -> TaskView:
        return find_task(task_id)

    @api.post("/tasks/{task_id}/pause", response_model=TaskView)
    async def pause_task(task_id: str) -> TaskView:
        find_task(task_id)
        return await tasks.pause(task_id)  # type: ignore[return-value]

    @api.post("/tasks/{task_id}/resume", response_model=TaskView)
    async def resume_task(task_id: str) -> TaskView:
        find_task(task_id)
        return await tasks.resume(task_id)  # type: ignore[return-value]

    @api.post("/tasks/{task_id}/stop", response_model=TaskView)
    async def stop_task(task_id: str) -> TaskView:
        find_task(task_id)
        return await tasks.stop(task_id)  # type: ignore[return-value]

    @api.post("/tasks/{task_id}/answer", response_model=TaskView)
    async def answer_task(task_id: str, value: AssistanceResponse) -> TaskView:
        find_task(task_id)
        return await tasks.answer(task_id, value.response)  # type: ignore[return-value]

    @api.get("/tasks/{task_id}/artifacts/{kind}")
    async def task_artifact(task_id: str, kind: str) -> FileResponse:
        find_task(task_id)
        if kind not in {"history", "gif"}:
            raise HTTPException(status_code=404, detail="Artifact not found")
        path = tasks.artifact_path(task_id, kind)
        if not path:
            raise HTTPException(status_code=404, detail="Artifact not found")
        return FileResponse(path, filename=path.name)

    app.include_router(api)

    frontend = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend.exists():
        assets = frontend / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(request: Request, path: str) -> FileResponse:
            candidate = (frontend / path).resolve()
            if path and candidate.is_relative_to(frontend.resolve()) and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(frontend / "index.html")

    return app


app = create_app()
