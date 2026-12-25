from __future__ import annotations

from pathlib import Path

from squid_neomundi.cursor_store import FileCursorStore, InMemoryCursorStore, TailCursor


def test_in_memory_store_round_trips():
    store = InMemoryCursorStore()
    assert store.load() is None
    store.save(TailCursor(inode=1, offset=42))
    assert store.load() == TailCursor(inode=1, offset=42)


def test_in_memory_store_does_not_survive_a_new_instance():
    store_a = InMemoryCursorStore()
    store_a.save(TailCursor(inode=1, offset=42))
    store_b = InMemoryCursorStore()
    assert store_b.load() is None


def test_file_store_missing_file_returns_none(tmp_path: Path):
    store = FileCursorStore(tmp_path / "cursor.json")
    assert store.load() is None


def test_file_store_round_trips_across_instances(tmp_path: Path):
    path = tmp_path / "cursor.json"
    FileCursorStore(path).save(TailCursor(inode=99, offset=1234))

    reloaded = FileCursorStore(path).load()
    assert reloaded == TailCursor(inode=99, offset=1234)


def test_file_store_write_is_atomic_no_tmp_file_left_behind(tmp_path: Path):
    path = tmp_path / "cursor.json"
    FileCursorStore(path).save(TailCursor(inode=1, offset=1))
    assert path.exists()
    assert not path.with_suffix(".json.tmp").exists()


def test_file_store_overwrite_replaces_previous_value(tmp_path: Path):
    path = tmp_path / "cursor.json"
    store = FileCursorStore(path)
    store.save(TailCursor(inode=1, offset=10))
    store.save(TailCursor(inode=2, offset=20))
    assert store.load() == TailCursor(inode=2, offset=20)
