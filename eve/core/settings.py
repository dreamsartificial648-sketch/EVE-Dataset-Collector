from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .secrets import protect_secret, unprotect_secret


DEFAULTS: dict[str, Any] = {
    "dataset_directory": str(Path.home() / "EVE_Datasets"),
    "export_directory": str(Path.home() / "EVE_Exports"),
    "acceptance_threshold": 0.72,
    "uncertain_threshold": 0.45,
    "duplicate_threshold": 0.94,
    "default_image_format": "Keep Original",
    "jpeg_quality": 92,
    "minimum_resolution": 512,
    "processing_device": "Auto",
    "model_backend": "Built-in (no AI model)",
    "web_contact": "",
    "google_cse_id": "",
    "google_api_key_encrypted": "",
}


class SettingsStore:
    def __init__(self) -> None:
        appdata = Path(os.getenv("APPDATA", Path.home()))
        self.path = appdata / "EVE Dataset Manager" / "settings.json"
        self.values = DEFAULTS.copy()
        self.load()

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.values.update(data)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.values, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    def update(self, values: dict[str, Any]) -> None:
        self.values.update(values)
        self.save()

    def get_secret(self, key: str) -> str:
        return unprotect_secret(str(self.values.get(f"{key}_encrypted", "")))

    def set_secret(self, key: str, value: str) -> None:
        self.values[f"{key}_encrypted"] = protect_secret(value)
