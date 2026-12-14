"""Tests for app-theme.py against LevelDB log and table fixtures.

Run: python3 -m pytest scripts/padoru-song/test_app_theme.py
"""

import importlib.util
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from leveldb_fixture import (
    NIGHT,
    NIGHT_HALVES,
    PADORU,
    batch,
    batch_body,
    block,
    full_key,
    internal_key,
    log_file,
    snappy_literal,
    table_file,
    varint,
)

SCRIPT = Path(__file__).with_name("app-theme.py")
SPEC = importlib.util.spec_from_file_location("app_theme", SCRIPT)
app_theme = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(app_theme)


def run(folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), str(folder)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_newer_theme_key_wins_over_older_halves(tmp_path: Path) -> None:
    (tmp_path / "000010.log").write_bytes(
        batch(10, "t3code:theme-halves:v1", NIGHT_HALVES)
        + batch(20, "t3code:theme", PADORU)
    )
    result = run(tmp_path)
    assert result.returncode == 0
    assert result.stdout.strip() == "chrysaki-padoru"


def test_newer_halves_wins_over_older_theme_key(tmp_path: Path) -> None:
    (tmp_path / "000010.log").write_bytes(
        batch(10, "t3code:theme", PADORU)
        + batch(20, "t3code:theme-halves:v1", NIGHT_HALVES)
    )
    result = run(tmp_path)
    assert result.stdout.strip() == "chrysaki-night-glass"


def test_sequence_decides_across_files(tmp_path: Path) -> None:
    # A lower file number does not mean an older record. Only the sequence counts.
    (tmp_path / "000020.log").write_bytes(batch(5, "t3code:theme", PADORU))
    (tmp_path / "000010.log").write_bytes(
        batch(30, "t3code:theme-halves:v1", NIGHT_HALVES)
    )
    assert run(tmp_path).stdout.strip() == "chrysaki-night-glass"


def test_delete_hides_the_older_value(tmp_path: Path) -> None:
    (tmp_path / "000010.log").write_bytes(
        batch(10, "t3code:theme", PADORU) + batch(20, "t3code:theme", None)
    )
    result = run(tmp_path)
    assert result.returncode == 1
    assert result.stdout == ""


def test_delete_of_halves_keeps_the_theme_key(tmp_path: Path) -> None:
    # The real app writes t3code:theme, then deletes the halves key.
    (tmp_path / "000010.log").write_bytes(
        batch(10, "t3code:theme-halves:v1", NIGHT_HALVES)
        + batch(20, "t3code:theme", PADORU)
        + batch(21, "t3code:theme-halves:v1", None)
    )
    assert run(tmp_path).stdout.strip() == "chrysaki-padoru"


def test_unreadable_file_fails_closed(tmp_path: Path) -> None:
    (tmp_path / "000010.log").write_bytes(batch(10, "t3code:theme", PADORU))
    (tmp_path / "000011.ldb").write_bytes(b"not a table at all")
    result = run(tmp_path)
    assert result.returncode == 1
    assert result.stdout == ""


def test_empty_folder_prints_nothing(tmp_path: Path) -> None:
    assert run(tmp_path).returncode == 1


def test_fragmented_log_record_joins_across_blocks(tmp_path: Path) -> None:
    # A batch larger than two blocks splits into FIRST, MIDDLE and LAST records.
    filler = (full_key("other:key"), b"\x01" + b"x" * 70000)
    payload = batch_body(10, [filler, (full_key("t3code:theme"), PADORU)])
    data = log_file([batch_body(5, [(full_key("t3code:theme"), NIGHT)]), payload])
    # The FIRST record starts inside block 0. Blocks 1 and 2 start with MIDDLE and LAST.
    kinds = [data[offset + 6] for offset in range(0, len(data), 32768)]
    assert kinds == [1, 3, 4]
    (tmp_path / "000010.log").write_bytes(data)
    assert run(tmp_path).stdout.strip() == "chrysaki-padoru"


def padding(size: int) -> bytes:
    return batch_body(5, [(full_key("pad"), b"\x01" + b"y" * size)])


def test_log_skips_a_block_tail_shorter_than_a_header(tmp_path: Path) -> None:
    # The first record leaves 3 bytes in the block. The writer pads them with zeros.
    size = 32700
    while len(log_file([padding(size)])) < 32768 - 3:
        size += 1
    first = padding(size)
    assert len(log_file([first])) == 32768 - 3
    data = log_file([first, batch_body(9, [(full_key("t3code:theme"), PADORU)])])
    (tmp_path / "000010.log").write_bytes(data)
    assert run(tmp_path).stdout.strip() == "chrysaki-padoru"


@pytest.mark.parametrize("compress", [False, True])
def test_table_record_is_read(tmp_path: Path, compress: bool) -> None:
    (tmp_path / "000005.ldb").write_bytes(
        table_file([("t3code:theme", 7, 1, PADORU)], compress=compress)
    )
    assert run(tmp_path).stdout.strip() == "chrysaki-padoru"


def test_log_write_overrides_an_older_table_record(tmp_path: Path) -> None:
    (tmp_path / "000005.ldb").write_bytes(
        table_file([("t3code:theme", 7, 1, PADORU)], compress=True)
    )
    (tmp_path / "000010.log").write_bytes(batch(20, "t3code:theme", NIGHT))
    assert run(tmp_path).stdout.strip() == "chrysaki-night-glass"


def test_table_delete_hides_an_older_log_value(tmp_path: Path) -> None:
    (tmp_path / "000010.log").write_bytes(batch(3, "t3code:theme", PADORU))
    (tmp_path / "000005.ldb").write_bytes(
        table_file([("t3code:theme", 7, 0, b"")], compress=False)
    )
    assert run(tmp_path).returncode == 1


def test_snappy_copy_repeats_earlier_bytes() -> None:
    # A literal "abcd", then a 1-byte-offset copy of 4 bytes from 4 back.
    stream = varint(8) + bytes([3 << 2]) + b"abcd" + bytes([0x01, 4])
    assert app_theme.snappy_decompress(stream) == b"abcdabcd"


def test_snappy_long_literal_round_trips() -> None:
    data = bytes(range(256)) * 3
    assert app_theme.snappy_decompress(snappy_literal(data)) == data


def test_snappy_bad_offset_is_unreadable() -> None:
    stream = varint(4) + bytes([0x01, 9])
    with pytest.raises(app_theme.Unreadable):
        app_theme.snappy_decompress(stream)


def test_snappy_length_mismatch_is_unreadable() -> None:
    stream = varint(9) + bytes([3 << 2]) + b"abcd"
    with pytest.raises(app_theme.Unreadable):
        app_theme.snappy_decompress(stream)


def test_block_with_a_bad_restart_count_is_unreadable() -> None:
    good = block([(b"key", b"value")])
    bad = good[:-4] + struct.pack("<I", 1000)
    with pytest.raises(app_theme.Unreadable):
        list(app_theme.block_entries(bad))


def test_table_with_a_bad_restart_count_fails_closed(tmp_path: Path) -> None:
    data = bytearray(table_file([("t3code:theme", 7, 1, PADORU)], compress=False))
    # The data block starts at offset 0. Its last 4 bytes hold the restart count.
    count_at = len(block([(internal_key("t3code:theme", 7, 1), PADORU)])) - 4
    assert data[count_at : count_at + 4] == struct.pack("<I", 1)
    data[count_at : count_at + 4] = struct.pack("<I", 1000)
    (tmp_path / "000005.ldb").write_bytes(bytes(data))
    result = run(tmp_path)
    assert result.returncode == 1
    assert result.stdout == ""
