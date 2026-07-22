from __future__ import annotations

import json
from pathlib import Path

from src.api.schemas import AppSettings


class SettingsService:
    """Persist non-secret UI settings in one predictable location."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> AppSettings:
        if not self._path.exists():
            return AppSettings()
        return AppSettings.model_validate_json(self._path.read_text(encoding="utf-8"))

    def save(self, settings: AppSettings) -> AppSettings:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = settings.model_dump(mode="json", exclude={"agent": {"llm": {"api_key"}, "planner": {"api_key"}}})
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self._path)
        return settings

