import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402

from dockflow.assets import AssetManager, SilentSound  # noqa: E402
from dockflow.paths import asset_dir  # noqa: E402


@pytest.fixture(autouse=True)
def _pygame():
    pygame.init()
    yield
    pygame.quit()


def test_real_assets_load_without_warnings():
    assets = AssetManager(asset_dir())
    image = assets.image("truck_in", (88, 42))
    assert image.get_size() == (88, 42)
    assets.sound("dock")
    assert assets.warnings == []


def test_missing_image_gives_placeholder(tmp_path):
    assets = AssetManager(tmp_path, sound_enabled=False)
    image = assets.image("nope", (20, 10), fallback=(1, 2, 3))
    assert image.get_size() == (20, 10)
    assert image.get_at((5, 5))[:3] == (1, 2, 3)
    assert "nope.png" in assets.warnings[0]


def test_corrupt_image_and_sound_give_fallbacks(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "sounds").mkdir()
    (tmp_path / "images" / "bad.png").write_bytes(os.urandom(256))
    (tmp_path / "sounds" / "bad.wav").write_bytes(os.urandom(256))
    assets = AssetManager(tmp_path)
    assert assets.image("bad", (8, 8)).get_size() == (8, 8)
    sound = assets.sound("bad")
    if assets.audio_available:
        assert isinstance(sound, SilentSound)
        assert len(assets.warnings) == 2
    sound.play()  # never raises


def test_mixer_failure_disables_audio(tmp_path, monkeypatch):
    def broken_init(*args, **kwargs):
        raise pygame.error("no audio device")

    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    monkeypatch.setattr(pygame.mixer, "init", broken_init)
    assets = AssetManager(asset_dir())
    assert not assets.audio_available
    assert isinstance(assets.sound("dock"), SilentSound)
    assets.play("dock")
    assets.set_volume(0.2)


def test_sound_disabled_in_settings_plays_silence():
    assets = AssetManager(asset_dir(), sound_enabled=False)
    assert isinstance(assets.sound("dock"), SilentSound)
