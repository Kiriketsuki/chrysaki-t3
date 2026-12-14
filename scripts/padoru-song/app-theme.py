"""Prints the theme that the T3 Code desktop app shows.

The app keeps its theme in localStorage, which Chromium stores in LevelDB.
Two keys can hold it: t3code:theme (a theme id) and the older
t3code:theme-halves:v1 (JSON such as {"dark": "chrysaki-night-glass"}). The app
deletes one key when it writes the other. This script reads every record of
both keys from the log and table files. For each key it keeps the record with
the highest sequence number. A delete record means that key has no value. Of
the keys that still hold a value, the one with the newest write wins.

Usage: python3 -I app-theme.py <leveldb folder> [--dump]

Prints nothing and exits 1 when it cannot decide. The caller then stays silent.
"""

import json
import os
import struct
import sys

ORIGIN = b"_t3code://app\x00"
KEYS = (b"t3code:theme", b"t3code:theme-halves:v1")
TYPE_DELETE = 0
TYPE_VALUE = 1


class Unreadable(Exception):
    """A file holds data that this reader does not understand."""


def varint(buf, pos):
    result = 0
    shift = 0
    while True:
        if pos >= len(buf):
            raise Unreadable("varint past the end")
        byte = buf[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, pos
        shift += 7


def snappy_decompress(data):
    length, pos = varint(data, 0)
    out = bytearray()
    while pos < len(data):
        tag = data[pos]
        pos += 1
        kind = tag & 3
        if kind == 0:
            size = tag >> 2
            if size >= 60:
                extra = size - 59
                size = int.from_bytes(data[pos : pos + extra], "little")
                pos += extra
            size += 1
            out += data[pos : pos + size]
            pos += size
            continue
        if kind == 1:
            size = ((tag >> 2) & 7) + 4
            offset = ((tag >> 5) << 8) | data[pos]
            pos += 1
        elif kind == 2:
            size = (tag >> 2) + 1
            offset = int.from_bytes(data[pos : pos + 2], "little")
            pos += 2
        else:
            size = (tag >> 2) + 1
            offset = int.from_bytes(data[pos : pos + 4], "little")
            pos += 4
        if offset == 0 or offset > len(out):
            raise Unreadable("bad snappy offset")
        for _ in range(size):
            out.append(out[-offset])
    if len(out) != length:
        raise Unreadable("snappy length mismatch")
    return bytes(out)


def block_entries(block):
    """Yields (key, value) from one table block."""
    if len(block) < 4:
        raise Unreadable("short block")
    restarts = struct.unpack_from("<I", block, len(block) - 4)[0]
    end = len(block) - 4 - 4 * restarts
    # A corrupt restart count makes end negative. The loop then yields nothing,
    # and a missing record looks like a valid answer. Fail closed instead.
    if end < 0:
        raise Unreadable("bad restart count")
    pos = 0
    key = b""
    while pos < end:
        shared, pos = varint(block, pos)
        unshared, pos = varint(block, pos)
        size, pos = varint(block, pos)
        key = key[:shared] + block[pos : pos + unshared]
        pos += unshared
        yield key, block[pos : pos + size]
        pos += size


def read_block(data, handle):
    offset, pos = varint(handle, 0)
    size, _ = varint(handle, pos)
    raw = data[offset : offset + size]
    kind = data[offset + size]
    if kind == 0:
        return raw
    if kind == 1:
        return snappy_decompress(raw)
    raise Unreadable(f"block compression {kind}")


def table_records(path):
    """Yields (user_key, sequence, type, value) from one .ldb table."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 48 or data[-8:] != b"\x57\xfb\x80\x8b\x24\x75\x47\xdb":
        raise Unreadable("not a table")
    footer = data[-48:]
    _, pos = varint(footer, 0)
    _, pos = varint(footer, pos)
    index_handle = footer[pos:]
    index = read_block(data, index_handle)
    for _, handle in block_entries(index):
        for ikey, value in block_entries(read_block(data, handle)):
            if len(ikey) < 8:
                raise Unreadable("short internal key")
            tag = struct.unpack("<Q", ikey[-8:])[0]
            yield ikey[:-8], tag >> 8, tag & 0xFF, value


def log_records(path):
    """Yields (user_key, sequence, type, value) from one .log write-ahead log."""
    with open(path, "rb") as f:
        data = f.read()
    block_size = 32768
    pos = 0
    pending = b""
    while pos + 7 <= len(data):
        room = block_size - pos % block_size
        if room < 7:
            pos += room
            continue
        length, kind = struct.unpack_from("<HB", data, pos + 4)
        payload = data[pos + 7 : pos + 7 + length]
        pos += 7 + length
        if kind == 0 and length == 0:
            # Zero fill at the end of a block or of the file.
            pos += block_size - pos % block_size if pos % block_size else 0
            continue
        if kind == 1:
            batch = payload
        elif kind == 2:
            pending = payload
            continue
        elif kind == 3:
            pending += payload
            continue
        elif kind == 4:
            batch = pending + payload
            pending = b""
        else:
            raise Unreadable(f"log record type {kind}")
        yield from batch_records(batch)


def batch_records(batch):
    sequence, count = struct.unpack_from("<QI", batch, 0)
    pos = 12
    for i in range(count):
        kind = batch[pos]
        pos += 1
        size, pos = varint(batch, pos)
        key = batch[pos : pos + size]
        pos += size
        value = b""
        if kind == TYPE_VALUE:
            size, pos = varint(batch, pos)
            value = batch[pos : pos + size]
            pos += size
        elif kind != TYPE_DELETE:
            raise Unreadable(f"batch entry type {kind}")
        yield key, sequence + i, kind, value


def decode_text(value):
    """Decodes a Chromium localStorage value: a format byte, then the text."""
    if not value:
        return ""
    if value[0] == 1:
        return value[1:].decode("latin-1")
    if value[0] == 0:
        return value[1:].decode("utf-16-le")
    raise Unreadable("unknown value format")


def theme_from(key, text):
    if key == b"t3code:theme":
        try:
            parsed = json.loads(text)
        except ValueError:
            return text
        return parsed if isinstance(parsed, str) else ""
    parsed = json.loads(text)
    return parsed.get("dark", "") if isinstance(parsed, dict) else ""


def main():
    if len(sys.argv) < 2:
        print("usage: app-theme.py <leveldb folder> [--dump]", file=sys.stderr)
        return 2
    folder = sys.argv[1]
    dump = "--dump" in sys.argv[2:]
    newest = {}
    names = sorted(os.listdir(folder))
    for name in names:
        path = os.path.join(folder, name)
        if name.endswith(".ldb"):
            records = table_records(path)
        elif name.endswith(".log"):
            records = log_records(path)
        else:
            continue
        for key, sequence, kind, value in records:
            if not key.startswith(ORIGIN):
                continue
            name_part = key[len(ORIGIN) :]
            # Chromium puts a format byte before the key name.
            if name_part[1:] not in KEYS:
                continue
            key_name = name_part[1:]
            if dump:
                print(
                    name,
                    sequence,
                    key_name.decode(),
                    "delete" if kind == TYPE_DELETE else decode_text(value),
                )
            if key_name not in newest or sequence > newest[key_name][0]:
                newest[key_name] = (sequence, kind, value)
    live = [
        (seq, key, value)
        for key, (seq, kind, value) in newest.items()
        if kind == TYPE_VALUE
    ]
    if not live:
        return 1
    _, key, value = max(live)
    theme = theme_from(key, decode_text(value))
    if not theme:
        return 1
    print(theme)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        Unreadable,
        OSError,
        ValueError,
        IndexError,
        struct.error,
        UnicodeDecodeError,
    ):
        sys.exit(1)
