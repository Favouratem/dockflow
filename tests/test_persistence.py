import csv

import pytest

from dockflow.persistence.logger import (
    EVENT_COLUMNS,
    TIMESERIES_COLUMNS,
    CsvEventLogger,
    Event,
    NullLogger,
    append_run,
    write_timeseries,
)


def _read(path):
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_event_csv_has_header_and_rows(tmp_path):
    path = tmp_path / "sub" / "events_x.csv"
    with CsvEventLogger(path) as logger:
        logger.log(5, Event.DOCKED, truck_id=1, door_id=2)
    rows = _read(path)
    assert list(rows[0]) == EVENT_COLUMNS
    assert rows[0]["event"] == "DOCKED" and rows[0]["door_id"] == "2" and rows[0]["pallet_id"] == ""


def test_event_logger_rejects_unknown_columns(tmp_path):
    logger = CsvEventLogger(tmp_path / "e.csv")
    with pytest.raises(ValueError):
        logger.log(0, Event.DOCKED, colour="red")
    logger.close()
    logger.close()  # closing twice is harmless


def test_timeseries_csv(tmp_path):
    snap = dict.fromkeys(TIMESERIES_COLUMNS, 1)
    write_timeseries(tmp_path / "t.csv", [snap, snap])
    assert len(_read(tmp_path / "t.csv")) == 2


def test_append_run_writes_header_once(tmp_path):
    path = tmp_path / "runs.csv"
    append_run(path, {"run_id": "a", "score": 1})
    append_run(path, {"run_id": "b", "score": 2})
    assert [r["run_id"] for r in _read(path)] == ["a", "b"]


def test_null_logger_accepts_anything():
    NullLogger().log(0, Event.LOADED, pallet_id=1)
