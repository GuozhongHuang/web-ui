from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LLMSettings(BaseModel):
    provider: str = "openai"
    model_name: str = "gpt-4o"
    temperature: float = Field(default=0.6, ge=0, le=2)
    use_vision: bool = True
    base_url: str | None = None
    api_key: str | None = Field(default=None, exclude=True)
    ollama_num_ctx: int = Field(default=16000, ge=256, le=65536)


class PlannerSettings(LLMSettings):
    enabled: bool = False
    provider: str = "openai"
    use_vision: bool = False


class AgentSettings(BaseModel):
    llm: LLMSettings = Field(default_factory=LLMSettings)
    planner: PlannerSettings = Field(default_factory=PlannerSettings)
    override_system_prompt: str | None = None
    extend_system_prompt: str | None = None
    max_steps: int = Field(default=100, ge=1, le=1000)
    max_actions: int = Field(default=10, ge=1, le=100)
    max_input_tokens: int = Field(default=128000, ge=1024)
    tool_calling_method: str | None = "auto"
    mcp_server_config: dict[str, Any] | None = None


class BrowserSettings(BaseModel):
    use_own_browser: bool = False
    headless: bool = False
    disable_security: bool = False
    browser_binary_path: str | None = None
    browser_user_data_dir: str | None = None
    cdp_url: str | None = None
    wss_url: str | None = None
    window_width: int = Field(default=1280, ge=320, le=7680)
    window_height: int = Field(default=1100, ge=240, le=4320)
    recording_path: str | None = None
    trace_path: str | None = None
    history_path: str = "./tmp/agent_history"
    download_path: str = "./tmp/downloads"


class AppSettings(BaseModel):
    agent: AgentSettings = Field(default_factory=AgentSettings)
    browser: BrowserSettings = Field(default_factory=BrowserSettings)


class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    created_at: datetime = Field(default_factory=utc_now)
    step: int | None = None


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    paused = "paused"
    waiting_for_input = "waiting_for_input"
    stopping = "stopping"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class TaskCreate(BaseModel):
    task: str = Field(min_length=1, max_length=20000)
    settings: AppSettings | None = None

    @field_validator("task")
    @classmethod
    def strip_task(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("task cannot be blank")
        return value


class TaskView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task: str
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
    messages: list[Message] = Field(default_factory=list)
    screenshot: str | None = None
    result: str | None = None
    error: str | None = None
    history_url: str | None = None
    gif_url: str | None = None


class AssistanceResponse(BaseModel):
    response: str = Field(min_length=1, max_length=20000)
