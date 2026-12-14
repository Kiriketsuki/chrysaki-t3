"""Tests for app-theme.py against LevelDB log fixtures.

Run: python3 -m pytest scripts/padoru-song/test_app_theme.py
"""

import struct
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("app-theme.py")
ORIGIN = b"_t3code://app\x00\x01"
NIGHT_HALVES = b'\x01{"dark":"chrysaki-night-glass"}'
PADORU = b"\x01chrysaki-padoru"


def varint(n: int) -> bytes:
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def batch(sequence: int, key: str, value: bytes | None) -> bytes:
    """Builds one write batch with one put, or one delete when value is None."""
    full_key = ORIGIN + key.encode()
    body = struct.pack("<QI", sequence, 1)
    if value is None:
        body += b"\x00" + varint(len(full_key)) + full_key
    else:
        body += b"\x01" + varint(len(full_key)) + full_key + varint(len(value)) + value
    # The reader does not check the checksum, so the fixture leaves it zero.
    return struct.pack("<IHB", 0, len(body), 1) + body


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
