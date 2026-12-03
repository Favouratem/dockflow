import json

from dockflow.paths import user_data_dir
from dockflow.persistence.highscores import HighScore, HighScoreTable
from dockflow.persistence.settings import Settings, SettingsStore


def _entry(score, name="A"):
    return HighScore(name, score, "normal", 95.0, "2026-12-03")


def test_settings_round_trip(tmp_path):
    store = SettingsStore(tmp_path / "s" / "settings.json")
    store.save(Settings(sound_enabled=False, volume=0.3, speed=4, player_name="Ada"))
    assert store.load() == Settings(False, 0.3, 4, "Ada")


def test_missing_settings_give_defaults(tmp_path):
    assert SettingsStore(tmp_path / "none.json").load() == Settings()


def test_corrupt_settings_give_defaults(tmp_path):
    path = tmp_path / "settings.json"
    for content in ("{not json", "[1, 2]", json.dumps({"speed": "fast", "volume": "x"})):
        path.write_text(content)
        assert SettingsStore(path).load() == Settings()


def test_settings_values_are_clamped_and_unknown_keys_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"volume": 7, "speed": 3, "player_name": "x" * 30, "extra": 1}))
    s = SettingsStore(path).load()
    assert s.volume == 1.0 and s.speed == 1 and len(s.player_name) == 12


def test_highscores_sorted_capped_and_saved(tmp_path):
    path = tmp_path / "hs.json"
    table = HighScoreTable(path, size=3)
    for score in (10, 50, 30, 40):
        table.add(_entry(score))
    assert [e.score for e in table.entries] == [50, 40, 30]
    assert not table.qualifies(20)
    assert table.add(_entry(5)) is None
    assert table.add(_entry(45, "B")) == 1
    assert [e.score for e in HighScoreTable(path, size=3).entries] == [50, 45, 40]


def test_corrupt_or_missing_highscores_start_empty(tmp_path):
    path = tmp_path / "hs.json"
    assert HighScoreTable(path).entries == []
    path.write_bytes(b"\x00\xff garbage")
    assert HighScoreTable(path).entries == []
    path.write_text(json.dumps([{"name": "x"}]))
    assert HighScoreTable(path).entries == []


def test_user_data_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCKFLOW_USER_DATA", str(tmp_path))
    assert user_data_dir() == tmp_path
    monkeypatch.delenv("DOCKFLOW_USER_DATA")
    assert user_data_dir().name.lower() in {"dockflow", ".dockflow"}
