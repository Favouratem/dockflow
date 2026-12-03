"""Generates DockFlow's own images and sounds (no third-party assets).

    python tools/make_assets.py

Writes assets/images/*.png (drawn with pygame) and assets/sounds/*.wav (synthesised tones).
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

import pygame

ROOT = Path(__file__).resolve().parents[1] / "assets"
RATE = 22050


def _truck(body, cab) -> pygame.Surface:
    s = pygame.Surface((96, 48), pygame.SRCALPHA)
    pygame.draw.rect(s, body, (2, 4, 66, 34), border_radius=4)
    pygame.draw.rect(s, cab, (70, 12, 24, 26), border_radius=5)
    pygame.draw.rect(s, (200, 230, 255), (78, 16, 12, 9), border_radius=2)
    for x in (16, 52, 82):
        pygame.draw.circle(s, (30, 30, 34), (x, 41), 6)
        pygame.draw.circle(s, (140, 140, 150), (x, 41), 2)
    return s


def _forklift() -> pygame.Surface:
    s = pygame.Surface((48, 48), pygame.SRCALPHA)
    pygame.draw.rect(s, (245, 180, 30), (8, 14, 26, 22), border_radius=4)
    pygame.draw.rect(s, (60, 60, 70), (14, 6, 14, 10), 2)
    pygame.draw.line(s, (60, 60, 70), (36, 6), (36, 40), 3)
    pygame.draw.line(s, (60, 60, 70), (36, 40), (46, 40), 3)
    for x in (14, 30):
        pygame.draw.circle(s, (30, 30, 34), (x, 40), 5)
    return s


def _tone(path: Path, notes: list[tuple[float, float]], volume: float = 0.5) -> None:
    frames = bytearray()
    for freq, seconds in notes:
        n = int(RATE * seconds)
        for i in range(n):
            fade = min(1.0, i / 200, (n - i) / 400)
            sample = volume * fade * math.sin(2 * math.pi * freq * i / RATE)
            frames += struct.pack("<h", int(sample * 32767))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(bytes(frames))


def main() -> None:
    pygame.init()
    (ROOT / "images").mkdir(parents=True, exist_ok=True)
    (ROOT / "sounds").mkdir(parents=True, exist_ok=True)
    pygame.image.save(_truck((70, 120, 200), (40, 80, 150)), str(ROOT / "images" / "truck_in.png"))
    pygame.image.save(_truck((90, 160, 90), (50, 110, 60)), str(ROOT / "images" / "truck_out.png"))
    pygame.image.save(_forklift(), str(ROOT / "images" / "forklift.png"))
    _tone(ROOT / "sounds" / "dock.wav", [(440, 0.08), (660, 0.10)])
    _tone(ROOT / "sounds" / "load.wav", [(880, 0.05)], volume=0.25)
    _tone(ROOT / "sounds" / "miss.wav", [(330, 0.12), (220, 0.18)])
    _tone(ROOT / "sounds" / "depart.wav", [(523, 0.08), (784, 0.12)], volume=0.35)
    pygame.quit()
    print(f"assets written to {ROOT}")


if __name__ == "__main__":
    main()
