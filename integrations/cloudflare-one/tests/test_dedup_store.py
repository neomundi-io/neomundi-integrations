from __future__ import annotations

from pathlib import Path

from cloudflare_one_neomundi.dedup_store import FileDedupStore, InMemoryDedupStore


def test_in_memory_store_round_trips():
    store = InMemoryDedupStore()
    assert store.seen("req-1") is False
    store.mark_seen("req-1")
    assert store.seen("req-1") is True


def test_in_memory_store_does_not_survive_a_new_instance():
    store_a = InMemoryDedupStore()
    store_a.mark_seen("req-1")
    store_b = InMemoryDedupStore()
    assert store_b.seen("req-1") is False


def test_in_memory_store_evicts_oldest_beyond_capacity():
    store = InMemoryDedupStore(capacity=2)
    store.mark_seen("a")
    store.mark_seen("b")
    store.mark_seen("c")
    assert store.seen("a") is False
    assert store.seen("b") is True
    assert store.seen("c") is True


def test_marking_the_same_id_twice_is_a_no_op():
    store = InMemoryDedupStore(capacity=2)
    store.mark_seen("a")
    store.mark_seen("a")
    store.mark_seen("b")
    assert store.snapshot() == ["a", "b"]


def test_file_store_missing_file_starts_empty(tmp_path: Path):
    store = FileDedupStore(tmp_path / "dedup.json")
    assert store.seen("req-1") is False


def test_file_store_round_trips_across_instances(tmp_path: Path):
    path = tmp_path / "dedup.json"
    FileDedupStore(path).mark_seen("req-1")

    reloaded = FileDedupStore(path)
    assert reloaded.seen("req-1") is True


def test_file_store_write_is_atomic_no_tmp_file_left_behind(tmp_path: Path):
    path = tmp_path / "dedup.json"
    FileDedupStore(path).mark_seen("req-1")
    assert path.exists()
    assert not path.with_suffix(".json.tmp").exists()


def test_file_store_respects_capacity_across_restart(tmp_path: Path):
    path = tmp_path / "dedup.json"
    store = FileDedupStore(path, capacity=2)
    store.mark_seen("a")
    store.mark_seen("b")
    store.mark_seen("c")

    reloaded = FileDedupStore(path, capacity=2)
    assert reloaded.seen("a") is False
    assert reloaded.seen("c") is True
