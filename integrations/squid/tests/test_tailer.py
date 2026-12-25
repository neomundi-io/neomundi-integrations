from __future__ import annotations

from pathlib import Path

import pytest
from squid_neomundi.cursor_store import FileCursorStore
from squid_neomundi.tailer import AccessLogTailer


def _write(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_missing_file_raises(tmp_path: Path):
    tailer = AccessLogTailer(tmp_path / "does-not-exist.log")
    with pytest.raises(FileNotFoundError):
        tailer.read_new_lines()


def test_reads_all_lines_on_first_call(tmp_path, connect_line_factory, http_line_factory):
    log = tmp_path / "access.log"
    _write(log, [connect_line_factory(), http_line_factory()])

    result = AccessLogTailer(log).read_new_lines()

    assert len(result.lines) == 2
    assert not result.unparseable
    assert result.rotation_detected is False


def test_second_call_reads_only_new_lines(tmp_path, connect_line_factory):
    log = tmp_path / "access.log"
    cursor_path = tmp_path / "cursor.json"
    _write(log, [connect_line_factory()])

    tailer = AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path))
    first = tailer.read_new_lines()
    assert len(first.lines) == 1

    with log.open("a", encoding="utf-8") as handle:
        handle.write(connect_line_factory(client="10.0.0.9") + "\n")

    second = AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path)).read_new_lines()
    assert len(second.lines) == 1
    assert second.lines[0].client_address == "10.0.0.9"


def test_cursor_persists_across_process_restart(tmp_path, connect_line_factory):
    log = tmp_path / "access.log"
    cursor_path = tmp_path / "cursor.json"
    _write(log, [connect_line_factory(), connect_line_factory(client="10.0.0.7")])

    AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path)).read_new_lines()
    # A fresh tailer instance, same cursor file: a real restart.
    result = AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path)).read_new_lines()
    assert result.lines == ()


def test_unparseable_line_is_reported_not_raised(tmp_path, connect_line_factory):
    log = tmp_path / "access.log"
    _write(log, [connect_line_factory(), "this is not a squid log line"])

    result = AccessLogTailer(log).read_new_lines()

    assert len(result.lines) == 1
    assert result.unparseable == ("this is not a squid log line",)


def test_rotation_by_truncate_is_detected_and_restarts_from_top(tmp_path, connect_line_factory):
    log = tmp_path / "access.log"
    cursor_path = tmp_path / "cursor.json"
    _write(log, [connect_line_factory(), connect_line_factory(client="10.0.0.7")])
    AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path)).read_new_lines()

    # `copytruncate`-style rotation: same inode, file shortened then regrown.
    _write(log, [connect_line_factory(client="10.0.0.42")])

    result = AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path)).read_new_lines()
    assert result.rotation_detected is True
    assert len(result.lines) == 1
    assert result.lines[0].client_address == "10.0.0.42"


def test_partial_trailing_line_is_not_consumed(tmp_path, connect_line_factory):
    log = tmp_path / "access.log"
    cursor_path = tmp_path / "cursor.json"
    log.write_text(
        connect_line_factory() + "\n" + "CONNECT in progress, no newline yet", encoding="utf-8"
    )

    store = FileCursorStore(cursor_path)
    result = AccessLogTailer(log, cursor_store=store).read_new_lines()
    assert len(result.lines) == 1
    assert not result.unparseable  # the partial line was never read, not misread as garbage

    with log.open("a", encoding="utf-8") as handle:
        handle.write("\n")  # the writer finally flushes the trailing newline

    second = AccessLogTailer(log, cursor_store=FileCursorStore(cursor_path)).read_new_lines()
    assert len(second.unparseable) == 1
    assert second.unparseable[0] == "CONNECT in progress, no newline yet"
