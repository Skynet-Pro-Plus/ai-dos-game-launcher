"""App config stored in the project-local config.json (never reads repo .env)."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "library_path": str(PROJECT_ROOT / "games"),
    "dosbox_path": str(PROJECT_ROOT / "dosbox"),
    "window": {"x": 100, "y": 100, "width": 1100, "height": 720},
    "llm": {
        "enabled": False,
        "base_url": "https://openrouter.ai/api/v1",
        "api_key": "",
        "model": "openai/gpt-4o-mini",
        "timeout_seconds": 20,
    },
}


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        cfg = deepcopy(DEFAULT_CONFIG)
        save_config(cfg, cfg_path)
        return cfg
    with cfg_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    merged = deepcopy(DEFAULT_CONFIG)
    _deep_update(merged, data)
    return merged


def save_config(config: dict[str, Any], path: Path | None = None) -> None:
    cfg_path = path or DEFAULT_CONFIG_PATH
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    with cfg_path.open("w", encoding="utf-8") as fh:
        json.dump(config, fh, indent=2)


def _deep_update(base: dict[str, Any], patch: dict[str, Any]) -> None:
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value
