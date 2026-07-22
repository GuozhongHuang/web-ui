from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.services.tasks import TaskControl, TaskService


class FakeRunner:
    async def run(self, task_id: str, request: Any, control: TaskControl, emit: Any) -> None:
        await emit("step", {"step": 1, "content": "opened example.com", "screenshot": None})
        await emit("result", {"content": "done"})


def create_client(tmp_path: Path) -> TestClient:
    service = TaskService(runner=FakeRunner())
    return TestClient(create_app(task_service=service, settings_path=tmp_path / "settings.json"))


def test_health_and_provider_metadata(tmp_path: Path) -> None:
    with create_client(tmp_path) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        providers = client.get("/api/meta/providers").json()
        assert "openai" in providers
        assert "qwen3-vl:8b" in providers["ollama"]


def test_settings_round_trip_does_not_persist_api_key(tmp_path: Path) -> None:
    with create_client(tmp_path) as client:
        settings = client.get("/api/settings").json()
        settings["agent"]["llm"]["api_key"] = "secret"
        response = client.put("/api/settings", json=settings)
        assert response.status_code == 200
        assert "api_key" not in response.json()["agent"]["llm"]
        assert "secret" not in (tmp_path / "settings.json").read_text(encoding="utf-8")


def test_task_lifecycle(tmp_path: Path) -> None:
    with create_client(tmp_path) as client:
        response = client.post("/api/tasks", json={"task": "Open example.com"})
        assert response.status_code == 202
        task_id = response.json()["id"]

        for _ in range(50):
            task = client.get(f"/api/tasks/{task_id}").json()
            if task["status"] == "completed":
                break
            asyncio.run(asyncio.sleep(0.01))

        assert task["status"] == "completed"
        assert task["result"] == "done"
        assert any(message.get("step") == 1 for message in task["messages"])


def test_blank_task_is_rejected(tmp_path: Path) -> None:
    with create_client(tmp_path) as client:
        response = client.post("/api/tasks", json={"task": "   "})
        assert response.status_code == 422
