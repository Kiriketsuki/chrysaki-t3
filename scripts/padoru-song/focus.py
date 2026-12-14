"""Links a turn start to its thread, and checks that the app shows that thread.

The T3 Code server writes one "ProviderTurnAnalytics.runStarted" span for each
turn that it starts. That span has no attributes. An earlier span of the same
trace, "orchestrationV2.EventSink.write", carries the attribute
"orchestration_v2.thread_id". In the trace files of 2026-11-29 to 2026-12-14,
each of 36 turn starts had exactly one thread id in its trace, always on a line
before the turn start.

The desktop app names its window "<project> / <thread>" for the thread that it
shows. The app builds that title from the route of the chat in view, so the
title names the chat that the user has open. Hyprland reports the title.

Usage:
  python3 -I focus.py filter         Read trace lines on stdin. For each turn
                                     start, print "<age in seconds> <thread id>".
                                     The thread id is "-" when the trace named none.
  python3 -I focus.py check THREAD   Exit 0 when the app window shows THREAD.
                                     Else print the reason and exit 1.
  python3 -I focus.py window         Print the title of the app window.

Settings (environment):
  T3CODE_HOME                 T3 Code data folder. Default: ~/.t3
  PADORU_SONG_STATE_DB        State database. Default: $T3CODE_HOME/userdata/statev2.sqlite
  PADORU_SONG_WINDOW_CLASS    Window class of the app. Default: com.t3tools.T3Code

Every failure is a "no": the caller stays silent.
"""

import json
import os
import sqlite3
import subprocess
import sys
import time
from collections import OrderedDict
from pathlib import Path

RUN_STARTED = "ProviderTurnAnalytics.runStarted"
THREAD_ATTR = "orchestration_v2.thread_id"
# One turn start needs only the trace ids of the last few seconds. The cap keeps
# the map small on a server that runs for weeks.
TRACE_CAP = 512
HYPRCTL_TIMEOUT_S = 2
DB_TIMEOUT_S = 2

TITLE_QUERY = (
    "SELECT t.title, p.title, t.project_id FROM orchestration_v2_projection_threads t "
    "JOIN projection_projects p ON p.project_id = t.project_id "
    "WHERE t.thread_id = ? AND t.deleted_at IS NULL"
)
# The window title names a thread only by its title. When another live thread
# in the same project has the same title, the title cannot show which chat is
# in view, so the check fails.
TWIN_QUERY = (
    "SELECT COUNT(*) FROM orchestration_v2_projection_threads "
    "WHERE project_id = ? AND trim(title) = ? AND thread_id != ? "
    "AND deleted_at IS NULL"
)


class NoFocus(Exception):
    """The check cannot show that the app shows the thread."""


def t3_home() -> Path:
    return Path(os.environ.get("T3CODE_HOME") or Path.home() / ".t3")


def state_db() -> Path:
    path = os.environ.get("PADORU_SONG_STATE_DB")
    return Path(path) if path else t3_home() / "userdata" / "statev2.sqlite"


def window_class() -> str:
    return os.environ.get("PADORU_SONG_WINDOW_CLASS") or "com.t3tools.T3Code"


def filter_lines(lines, out) -> None:
    """Prints one line for each turn start in the trace lines."""
    threads: OrderedDict[str, str] = OrderedDict()
    for line in lines:
        try:
            span = json.loads(line)
        except ValueError:
            continue
        if not isinstance(span, dict):
            continue
        trace = span.get("traceId")
        if not isinstance(trace, str):
            continue
        attrs = span.get("attributes")
        thread = attrs.get(THREAD_ATTR) if isinstance(attrs, dict) else None
        # The caller splits the output on white space, so an id with white space
        # could lose its place. The filter keeps only ids without it.
        if isinstance(thread, str) and valid_id(thread) and trace not in threads:
            threads[trace] = thread
            if len(threads) > TRACE_CAP:
                threads.popitem(last=False)
        if span.get("name") != RUN_STARTED:
            continue
        out.write(f"{span_age(span)} {threads.get(trace, '-')}\n")
        out.flush()


def valid_id(thread: str) -> bool:
    return bool(thread) and thread.isprintable() and not any(c.isspace() for c in thread)


def text_lines(stream):
    """Yields each line as text. A byte that is not UTF-8 must not end the filter."""
    for raw in stream:
        yield raw.decode("utf-8", errors="replace")


def span_age(span: dict) -> int:
    """Returns the age of the span in whole seconds, or 0 without a start time."""
    try:
        start_ns = int(span["startTimeUnixNano"])
    except (KeyError, TypeError, ValueError):
        return 0
    return max(0, int(time.time() - start_ns / 1e9))


def hypr_env() -> dict[str, str]:
    """Returns the environment for hyprctl.

    A service keeps the instance signature from its start. After a compositor
    restart that signature is stale, so this picks the newest live instance.
    """
    env = dict(os.environ)
    runtime = Path(env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    hypr = runtime / "hypr"
    current = env.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    if current and (hypr / current / ".socket.sock").exists():
        return env
    try:
        live = [d for d in hypr.iterdir() if (d / ".socket.sock").exists()]
    except OSError:
        live = []
    if not live:
        raise NoFocus("no Hyprland instance")
    env["HYPRLAND_INSTANCE_SIGNATURE"] = max(live, key=lambda d: d.stat().st_mtime).name
    return env


def app_window_title() -> str:
    """Returns the title of the app window that had focus last."""
    try:
        result = subprocess.run(
            ["hyprctl", "-j", "clients"],
            env=hypr_env(),
            capture_output=True,
            text=True,
            timeout=HYPRCTL_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise NoFocus(f"hyprctl failed: {error}") from error
    if result.returncode != 0:
        raise NoFocus("hyprctl failed")
    try:
        clients = json.loads(result.stdout)
    except ValueError as error:
        raise NoFocus("hyprctl printed no JSON") from error
    if not isinstance(clients, list):
        raise NoFocus("hyprctl printed no client list")
    windows = [
        c
        for c in clients
        if isinstance(c, dict)
        and c.get("class") == window_class()
        and isinstance(c.get("focusHistoryID"), int)
    ]
    if not windows:
        raise NoFocus("no app window")
    title = min(windows, key=lambda c: c["focusHistoryID"]).get("title")
    if not isinstance(title, str) or not title.strip():
        raise NoFocus("the app window has no title")
    return title


def thread_title(thread: str) -> str:
    """Returns the window title that the app shows for the thread."""
    db = state_db()
    if not db.is_file():
        raise NoFocus(f"no state database at {db}")
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=DB_TIMEOUT_S)
        try:
            row = con.execute(TITLE_QUERY, (thread,)).fetchone()
            twins = 0
            if row is not None and isinstance(row[0], str):
                twins = con.execute(TWIN_QUERY, (row[2], row[0].strip(), thread)).fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error as error:
        raise NoFocus(f"state database: {error}") from error
    if row is None or not all(isinstance(v, str) and v.strip() for v in row[:2]):
        raise NoFocus(f"no title for thread {thread}")
    if twins:
        raise NoFocus(f"another thread in the project has the title '{row[0].strip()}'")
    # The app trims both titles and joins them like this in its desktop window.
    return f"{row[1].strip()} / {row[0].strip()}"


def check(thread: str) -> None:
    want = thread_title(thread)
    shown = app_window_title()
    if shown != want:
        raise NoFocus(f"the app shows '{shown}', the turn is in '{want}'")


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    try:
        if command == "filter":
            filter_lines(text_lines(sys.stdin.buffer), sys.stdout)
            return 0
        if command == "check" and len(argv) == 3:
            check(argv[2])
            return 0
        if command == "window":
            print(app_window_title())
            return 0
    except NoFocus as reason:
        print(reason)
        return 1
    print("usage: focus.py filter | check THREAD | window", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
