from __future__ import annotations

from opengatellm_neomundi.cursor_store import FileCursorStore, InMemoryCursorStore


def test_in_memory_store_starts_empty():
    store = InMemoryCursorStore()
    assert store.load() is None


def test_in_memory_store_round_trips():
    store = InMemoryCursorStore()

    store.save(42)

    assert store.load() == 42


def test_file_store_returns_none_when_file_does_not_exist(tmp_path):
    store = FileCursorStore(tmp_path / "cursor.json")
    assert store.load() is None


def test_file_store_round_trips_across_instances(tmp_path):
    path = tmp_path / "cursor.json"

    FileCursorStore(path).save(7)

    # A fresh instance -- simulates a process restart.
    reloaded = FileCursorStore(path).load()
    assert reloaded == 7


def test_file_store_overwrite_keeps_latest_value(tmp_path):
    path = tmp_path / "cursor.json"
    store = FileCursorStore(path)

    store.save(1)
    store.save(2)

    assert store.load() == 2


def test_file_store_never_leaves_a_stray_temp_file(tmp_path):
    path = tmp_path / "cursor.json"
    FileCursorStore(path).save(1)

    assert sorted(p.name for p in tmp_path.iterdir()) == ["cursor.json"]
