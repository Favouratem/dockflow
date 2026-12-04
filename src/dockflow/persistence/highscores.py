"""High-score table stored as JSON; a missing or corrupt file starts an empty table."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class HighScore:
    name: str
    score: float
    difficulty: str
    on_time_rate_pct: float
    date: str


class HighScoreTable:
    """The best `size` scores, highest first."""

    def __init__(self, path: Path, size: int = 10) -> None:
        self.path = path
        self.size = size
        self.entries: list[HighScore] = self._load()

    def _load(self) -> list[HighScore]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            entries = [HighScore(**item) for item in data]
        except FileNotFoundError:
            return []
        except (OSError, ValueError, TypeError) as exc:
            log.warning("high-score file %s unusable (%s); starting empty", self.path, exc)
            return []
        return sorted(entries, key=lambda e: -e.score)[: self.size]

    def qualifies(self, score: float) -> bool:
        return len(self.entries) < self.size or score > self.entries[-1].score

    def add(self, entry: HighScore) -> int | None:
        """Insert an entry and save; returns its 0-based rank, or None if it did not qualify."""
        if not self.qualifies(entry.score):
            return None
        self.entries.append(entry)
        self.entries.sort(key=lambda e: -e.score)
        self.entries = self.entries[: self.size]
        self.save()
        return self.entries.index(entry)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(e) for e in self.entries]
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
