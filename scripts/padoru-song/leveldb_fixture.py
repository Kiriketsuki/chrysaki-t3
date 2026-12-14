"""Writes small LevelDB log and table files for the Padoru song tests.

The writers follow the LevelDB file formats that app-theme.py reads. They
leave every checksum zero, because the reader does not check checksums.
"""

import struct
from pathlib import Path

ORIGIN = b"_t3code://app\x00\x01"
NIGHT_HALVES = b'\x01{"dark":"chrysaki-night-glass"}'
NIGHT = b"\x01chrysaki-night-glass"
PADORU = b"\x01chrysaki-padoru"
BLOCK_SIZE = 32768
HEADER_SIZE = 7
TABLE_MAGIC = b"\x57\xfb\x80\x8b\x24\x75\x47\xdb"
FULL, FIRST, MIDDLE, LAST = 1, 2, 3, 4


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


def full_key(key: str) -> bytes:
    return ORIGIN + key.encode()


def batch_body(sequence: int, entries: list[tuple[bytes, bytes | None]]) -> bytes:
    """Builds one write batch. A value of None makes a delete entry."""
    body = struct.pack("<QI", sequence, len(entries))
    for key, value in entries:
        if value is None:
            body += b"\x00" + varint(len(key)) + key
        else:
            body += b"\x01" + varint(len(key)) + key + varint(len(value)) + value
    return body


def batch(sequence: int, key: str, value: bytes | None) -> bytes:
    """Builds one FULL log record that holds one put, or one delete."""
    body = batch_body(sequence, [(full_key(key), value)])
    return struct.pack("<IHB", 0, len(body), FULL) + body


def log_file(payloads: list[bytes]) -> bytes:
    """Builds a log file as the LevelDB log writer does.

    A payload that does not fit in the rest of a block splits into FIRST,
    MIDDLE and LAST records. A block tail shorter than a header holds zeros.
    """
    out = bytearray()
    for payload in payloads:
        rest = payload
        begin = True
        while True:
            room = BLOCK_SIZE - len(out) % BLOCK_SIZE
            if room < HEADER_SIZE:
                out += b"\x00" * room
                room = BLOCK_SIZE
            size = min(len(rest), room - HEADER_SIZE)
            end = size == len(rest)
            if begin and end:
                kind = FULL
            elif begin:
                kind = FIRST
            elif end:
                kind = LAST
            else:
                kind = MIDDLE
            out += struct.pack("<IHB", 0, size, kind) + rest[:size]
            rest = rest[size:]
            begin = False
            if end:
                break
    return bytes(out)


def snappy_literal(data: bytes) -> bytes:
    """Encodes data as one Snappy stream of literal runs only."""
    out = bytearray(varint(len(data)))
    for start in range(0, len(data), 60000):
        chunk = data[start : start + 60000]
        size = len(chunk) - 1
        if size < 60:
            out.append(size << 2)
        elif size < 256:
            out += bytes([60 << 2, size])
        else:
            out += bytes([61 << 2]) + size.to_bytes(2, "little")
        out += chunk
    return bytes(out)


def block(entries: list[tuple[bytes, bytes]]) -> bytes:
    """Builds one table block. Each entry is a restart point, with no key sharing."""
    out = bytearray()
    restarts = []
    for key, value in entries:
        restarts.append(len(out))
        out += varint(0) + varint(len(key)) + varint(len(value)) + key + value
    for offset in restarts:
        out += struct.pack("<I", offset)
    out += struct.pack("<I", len(restarts))
    return bytes(out)


def internal_key(key: str, sequence: int, kind: int) -> bytes:
    return full_key(key) + struct.pack("<Q", (sequence << 8) | kind)


def table_file(records: list[tuple[str, int, int, bytes]], compress: bool) -> bytes:
    """Builds an .ldb table with one data block and one index block.

    Each record is (key, sequence, type, value). With compress, the data
    block is Snappy encoded, as Chromium writes it.
    """
    entries = sorted(
        (internal_key(key, seq, kind), value) for key, seq, kind, value in records
    )
    data = block(entries)
    if compress:
        data, kind = snappy_literal(data), 1
    else:
        kind = 0
    out = bytearray(data + bytes([kind]) + b"\x00" * 4)
    data_handle = varint(0) + varint(len(data))
    index = block([(entries[-1][0], data_handle)])
    index_offset = len(out)
    out += index + b"\x00" + b"\x00" * 4
    meta_handle = varint(0) + varint(0)
    index_handle = varint(index_offset) + varint(len(index))
    handles = meta_handle + index_handle
    out += handles + b"\x00" * (40 - len(handles)) + TABLE_MAGIC
    return bytes(out)


def write_app_storage(folder: Path, value: bytes | None) -> Path:
    """Makes an app storage folder whose t3code:theme holds value.

    A value of None makes an empty folder, which the reader cannot decide.
    """
    folder.mkdir(parents=True, exist_ok=True)
    if value is not None:
        (folder / "000010.log").write_bytes(batch(10, "t3code:theme", value))
    return folder
