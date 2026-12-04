"""Player settings stored as JSON; a missing or corrupt file falls back to defaults."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, fields
from pathlib import Path

log = logging.getLogger(__name__)

SPEEDS = (1, 2, 4)


@dataclass
class Settings:
    sound_enabled: bool = True
    volume: float = 0.6
    speed: int = 1
    player_name: str = "Player"

    def __post_init__(self) -> None:
        self.volume = min(1.0, max(0.0, float(self.volume)))
        if self.speed not in SPEEDS:
            self.speed = 1
        self.player_name = str(self.player_name)[:12] or "Player"
        self.sound_enabled = bool(self.sound_enabled)


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Settings:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            known = {f.name for f in fields(Settings)}
            return Settings(**{k: v for k, v in data.items() if k in known})
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            log.warning("settings file %s unusable (%s); using defaults", self.path, exc)
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
