"""Loads images and sounds with fallbacks, so missing or corrupt files never crash the game."""

from __future__ import annotations

import logging
from pathlib import Path

import pygame

log = logging.getLogger(__name__)


class SilentSound:
    """Stands in for a pygame Sound when audio is off or a file is unusable."""

    def play(self) -> None:
        return None

    def set_volume(self, volume: float) -> None:
        return None


class AssetManager:
    """Caches images and sounds; logs a warning and returns a placeholder on any failure."""

    def __init__(self, root: Path, sound_enabled: bool = True, volume: float = 0.6) -> None:
        self.root = root
        self.volume = volume
        self.warnings: list[str] = []
        self._images: dict[tuple[str, tuple[int, int]], pygame.Surface] = {}
        self._sounds: dict[str, pygame.mixer.Sound | SilentSound] = {}
        self.audio_available = False
        if sound_enabled:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                self.audio_available = True
            except pygame.error as exc:  # no audio device: play silently
                self._warn(f"audio disabled: {exc}")

    def _warn(self, message: str) -> None:
        self.warnings.append(message)
        log.warning(message)

    def image(
        self, name: str, size: tuple[int, int], fallback: tuple[int, int, int] = (200, 0, 200)
    ) -> pygame.Surface:
        """images/<name>.png scaled to size, or a plain coloured placeholder."""
        key = (name, size)
        if key not in self._images:
            path = self.root / "images" / f"{name}.png"
            try:
                surface = pygame.image.load(str(path))
                if pygame.display.get_surface() is not None:
                    surface = surface.convert_alpha()
                surface = pygame.transform.smoothscale(surface, size)
            except (FileNotFoundError, pygame.error, OSError) as exc:
                self._warn(f"image {path.name} unusable ({exc}); using a placeholder")
                surface = pygame.Surface(size)
                surface.fill(fallback)
            self._images[key] = surface
        return self._images[key]

    def sound(self, name: str) -> pygame.mixer.Sound | SilentSound:
        """sounds/<name>.wav, or a silent stand-in."""
        if name not in self._sounds:
            if not self.audio_available:
                self._sounds[name] = SilentSound()
            else:
                path = self.root / "sounds" / f"{name}.wav"
                try:
                    sound = pygame.mixer.Sound(str(path))
                    sound.set_volume(self.volume)
                    self._sounds[name] = sound
                except (FileNotFoundError, pygame.error, OSError) as exc:
                    self._warn(f"sound {path.name} unusable ({exc}); playing silence")
                    self._sounds[name] = SilentSound()
        return self._sounds[name]

    def play(self, name: str) -> None:
        self.sound(name).play()

    def set_volume(self, volume: float) -> None:
        self.volume = volume
        for sound in self._sounds.values():
            sound.set_volume(volume)
