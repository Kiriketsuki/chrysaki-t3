"""Tests for focus.py and for the focus check in padoru-song.sh.

A stub hyprctl prints the window list, and a small SQLite file stands in for
the T3 Code state database. A stub pw-play records each play, so no test plays
audio.

Run: python3 -m pytest scripts/padoru-song/test_focus.py
"""

import importlib.util
import io
import json
import sqlite3
import subprocess
import time
from pathlib import Path

import pytest

from leveldb_fixture import PADORU, write_app_storage

HERE = Path(__file__).parent
FOCUS = HERE / "focus.py"
SCRIPT = HERE / "padoru-song.sh"
APP = "com.t3tools.T3Code"
THREAD = "a501d4e5-6e9c-4b85-b27d-9c52cbef99ad"
OTHER = "ccdb1cc9-bd44-4f6e-a85a-3d08ed7205f1"

spec = importlib.util.spec_from_file_location("focus", FOCUS)
focus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(focus)


def span(name: str, trace: str, thread: str | None = None, age_s: float = 0) -> str:
    attrs = {"orchestration_v2.thread_id": thread} if thread else {}
    start = int((time.time() - age_s) * 1e9)
    return json.dumps(
        {"name": name, "traceId": trace, "startTimeUnixNano": str(start), "attributes": attrs},
        # The server writes compact JSON, and the watcher greps for that form.
        separators=(",", ":"),
    )


def run_filter(lines: list[str]) -> list[str]:
    out = io.StringIO()
    focus.filter_lines(lines, out)
    return out.getvalue().splitlines()


def test_filter_links_the_turn_start_to_the_thread_of_its_trace() -> None:
    lines = [
        span("orchestrationV2.EventSink.write", "t1", THREAD),
        span("orchestrationV2.EventSink.write", "t2", OTHER),
        span(focus.RUN_STARTED, "t1"),
    ]
    assert run_filter(lines) == [f"0 {THREAD}"]


def test_filter_prints_a_dash_when_the_trace_names_no_thread() -> None:
    lines = [span("orchestrationV2.EventSink.write", "t2", OTHER), span(focus.RUN_STARTED, "t1")]
    assert run_filter(lines) == ["0 -"]


def test_filter_keeps_the_first_thread_of_a_trace() -> None:
    lines = [
        span("orchestrationV2.EventSink.write", "t1", THREAD),
        span("orchestrationV2.EventSink.write", "t1", OTHER),
        span(focus.RUN_STARTED, "t1"),
    ]
    assert run_filter(lines) == [f"0 {THREAD}"]


def test_filter_reports_the_age_of_an_old_span() -> None:
    lines = [span(focus.RUN_STARTED, "t1", age_s=120)]
    age, thread = run_filter(lines)[0].split()
    assert 119 <= int(age) <= 121
    assert thread == "-"


def test_filter_skips_bad_lines() -> None:
    lines = ["", "not json", "[1, 2]", '{"name": "x"}', span(focus.RUN_STARTED, "t1")]
    assert run_filter(lines) == ["0 -"]


def test_filter_forgets_the_oldest_trace_past_the_cap() -> None:
    lines = [span("w", f"t{i}", f"thread-{i}") for i in range(focus.TRACE_CAP + 1)]
    lines += [span(focus.RUN_STARTED, "t0"), span(focus.RUN_STARTED, f"t{focus.TRACE_CAP}")]
    assert run_filter(lines) == ["0 -", f"0 thread-{focus.TRACE_CAP}"]


def make_db(path: Path) -> Path:
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE projection_projects (project_id TEXT, title TEXT);
        CREATE TABLE orchestration_v2_projection_threads (
          thread_id TEXT, project_id TEXT, title TEXT, deleted_at TEXT);
        INSERT INTO projection_projects VALUES ('p1', 'chrysaki-t3'), ('p2', 'AutoConnect');
        """
    )
    con.executemany(
        "INSERT INTO orchestration_v2_projection_threads VALUES (?, ?, ?, ?)",
        [
            (THREAD, "p1", "Build: padoru", None),
            (OTHER, "p2", "Owner: AutoConnect", None),
            ("gone", "p1", "Gone", "2026-12-01"),
            ("blank", "p1", "  ", None),
        ],
    )
    con.commit()
    con.close()
    return path


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    stubs = tmp_path / "bin"
    stubs.mkdir()
    played = tmp_path / "played"
    (stubs / "pw-play").write_text(f'#!/bin/sh\necho "$1" >> "{played}"\n')
    # The stub hyprctl prints the file that a test writes, or fails without it.
    clients = tmp_path / "clients.json"
    (stubs / "hyprctl").write_text(f'#!/bin/sh\nexec cat "{clients}"\n')
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    runtime = tmp_path / "run"
    (runtime / "hypr" / "sig").mkdir(parents=True)
    (runtime / "hypr" / "sig" / ".socket.sock").touch()
    song = tmp_path / "song.ogg"
    song.write_bytes(b"not audio")
    return {
        "PATH": f"{stubs}:/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "XDG_RUNTIME_DIR": str(runtime),
        "HYPRLAND_INSTANCE_SIGNATURE": "sig",
        "T3CODE_HOME": str(tmp_path / "t3"),
        "PADORU_SONG_FILE": str(song),
        "PADORU_SONG_CLIENT_STORAGE": str(tmp_path / "leveldb"),
        "PADORU_SONG_STATE_DB": str(make_db(tmp_path / "state.sqlite")),
        "PADORU_SONG_COOLDOWN": "10",
    }


def windows(env: dict[str, str], *entries: tuple[str, str, int]) -> None:
    data = [{"class": c, "title": t, "focusHistoryID": f} for c, t, f in entries]
    (Path(env["XDG_RUNTIME_DIR"]).parent / "clients.json").write_text(json.dumps(data))


def check(env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["python3", "-I", str(FOCUS), *args], check=False, env=env, capture_output=True, text=True, timeout=30
    )


def test_check_passes_when_the_app_shows_the_thread(env: dict[str, str]) -> None:
    windows(env, ("kitty", "zsh", 0), (APP, "chrysaki-t3 / Build: padoru", 1))
    result = check(env, "check", THREAD)
    assert result.returncode == 0, result.stdout


def test_check_fails_when_the_app_shows_another_thread(env: dict[str, str]) -> None:
    windows(env, (APP, "AutoConnect / Owner: AutoConnect", 0))
    result = check(env, "check", THREAD)
    assert result.returncode == 1
    assert "the app shows 'AutoConnect / Owner: AutoConnect'" in result.stdout


def test_check_uses_the_app_window_that_had_focus_last(env: dict[str, str]) -> None:
    windows(env, (APP, "AutoConnect / Owner: AutoConnect", 3), (APP, "chrysaki-t3 / Build: padoru", 2))
    assert check(env, "check", THREAD).returncode == 0
    assert check(env, "check", OTHER).returncode == 1


def test_check_needs_the_project_title_too(env: dict[str, str]) -> None:
    # Two projects can hold threads with the same title.
    windows(env, (APP, "other-project / Build: padoru", 0))
    assert check(env, "check", THREAD).returncode == 1


@pytest.mark.parametrize(
    "title",
    [
        "Working: Build: padoru - chrysaki-t3",  # the screen reader title format
        "T3 Code (Nightly)",  # no thread in view
        "",
    ],
)
def test_check_fails_on_other_title_forms(env: dict[str, str], title: str) -> None:
    windows(env, (APP, title, 0))
    assert check(env, "check", THREAD).returncode == 1


@pytest.mark.parametrize("thread", ["unknown", "gone", "blank"])
def test_check_fails_without_a_thread_title(env: dict[str, str], thread: str) -> None:
    windows(env, (APP, "chrysaki-t3 / Gone", 0))
    result = check(env, "check", thread)
    assert result.returncode == 1
    assert "no title for thread" in result.stdout


def test_check_fails_without_an_app_window(env: dict[str, str]) -> None:
    windows(env, ("kitty", "chrysaki-t3 / Build: padoru", 0))
    result = check(env, "check", THREAD)
    assert result.returncode == 1
    assert "no app window" in result.stdout


def test_check_fails_when_hyprctl_fails(env: dict[str, str]) -> None:
    result = check(env, "check", THREAD)  # no clients.json, so the stub exits 1
    assert result.returncode == 1
    assert "hyprctl" in result.stdout


def test_check_fails_without_a_hyprland_instance(env: dict[str, str]) -> None:
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    (Path(env["XDG_RUNTIME_DIR"]) / "hypr" / "sig" / ".socket.sock").unlink()
    result = check(env, "check", THREAD)
    assert result.returncode == 1
    assert "no Hyprland instance" in result.stdout


def test_check_finds_a_live_instance_when_the_signature_is_stale(env: dict[str, str]) -> None:
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    assert check(env | {"HYPRLAND_INSTANCE_SIGNATURE": "old"}, "check", THREAD).returncode == 0


def test_check_fails_without_a_state_database(env: dict[str, str]) -> None:
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    result = check(env | {"PADORU_SONG_STATE_DB": "/nonexistent.sqlite"}, "check", THREAD)
    assert result.returncode == 1
    assert "no state database" in result.stdout


def test_check_fails_on_a_database_without_the_tables(env: dict[str, str], tmp_path: Path) -> None:
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    empty = tmp_path / "empty.sqlite"
    con = sqlite3.connect(empty)
    con.execute("CREATE TABLE x (a)")
    con.commit()
    con.close()
    result = check(env | {"PADORU_SONG_STATE_DB": str(empty)}, "check", THREAD)
    assert result.returncode == 1
    assert "state database" in result.stdout


def play(env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["bash", str(SCRIPT), "play", *args], check=False, env=env, capture_output=True, text=True, timeout=30
    )
    pid_file = Path(env["XDG_RUNTIME_DIR"]) / "chrysaki-t3-padoru-song" / "player.pid"
    deadline = time.monotonic() + 5
    while pid_file.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    return result


def played(env: dict[str, str]) -> Path:
    return Path(env["XDG_RUNTIME_DIR"]).parent / "played"


def test_watcher_plays_for_the_thread_in_view(env: dict[str, str]) -> None:
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    result = play(env, THREAD)
    assert result.stdout.strip() == "padoru-song: played with pw-play"
    assert played(env).read_text().strip() == env["PADORU_SONG_FILE"]


def test_watcher_stays_silent_for_a_thread_out_of_view(env: dict[str, str]) -> None:
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    result = play(env, OTHER)
    assert "skipped: the app shows 'chrysaki-t3 / Build: padoru'" in result.stdout
    assert not played(env).exists()


def test_watcher_stays_silent_when_the_trace_named_no_thread(env: dict[str, str]) -> None:
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    result = play(env, "-")
    assert "skipped: the trace named no thread" in result.stdout
    assert not played(env).exists()


def test_watcher_stays_silent_when_the_focus_check_breaks(env: dict[str, str]) -> None:
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    result = play(env, THREAD)  # hyprctl fails
    assert "skipped: hyprctl failed" in result.stdout
    assert not played(env).exists()


def test_status_names_the_chat_in_view(env: dict[str, str]) -> None:
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    out = subprocess.run(
        ["bash", str(SCRIPT), "status"], check=False, env=env, capture_output=True, text=True, timeout=30
    ).stdout
    assert "focus:    the app shows 'chrysaki-t3 / Build: padoru'" in out


def test_status_reports_a_missing_window(env: dict[str, str]) -> None:
    out = subprocess.run(
        ["bash", str(SCRIPT), "status"], check=False, env=env, capture_output=True, text=True, timeout=30
    ).stdout
    assert "focus:    hyprctl failed, so the sound stays silent" in out


def test_watch_pipeline_plays_once_for_the_thread_in_view(env: dict[str, str], tmp_path: Path) -> None:
    # The full watch path: tail, grep, the filter and try_play.
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    trace = tmp_path / "t3" / "userdata" / "logs" / "server.trace.ndjson"
    trace.parent.mkdir(parents=True)
    trace.write_text("")
    proc = subprocess.Popen(
        ["bash", str(SCRIPT), "watch"], env=env, stdout=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        time.sleep(1)
        with trace.open("a") as f:
            f.write(span("orchestrationV2.EventSink.write", "t9", OTHER) + "\n")
            f.write(span(focus.RUN_STARTED, "t9") + "\n")
            f.write(span("orchestrationV2.EventSink.write", "t1", THREAD) + "\n")
            f.write(span(focus.RUN_STARTED, "t1") + "\n")
        deadline = time.monotonic() + 10
        while not played(env).exists() and time.monotonic() < deadline:
            time.sleep(0.1)
    finally:
        subprocess.run(["pkill", "-TERM", "-s", str(proc.pid)], check=False)
        out = proc.communicate(timeout=10)[0]
    assert played(env).read_text().strip() == env["PADORU_SONG_FILE"]
    assert "skipped: the app shows 'chrysaki-t3 / Build: padoru'" in out
    assert "played with pw-play" in out


@pytest.mark.parametrize("bad", [" ", "a b", "a\tb", "a\x00b"])
def test_filter_drops_thread_ids_with_white_space(bad: str) -> None:
    lines = [span("orchestrationV2.EventSink.write", "t1", bad), span(focus.RUN_STARTED, "t1")]
    assert run_filter(lines) == ["0 -"]


def test_filter_survives_bytes_that_are_not_utf8() -> None:
    stream = [b"\xff\xfe broken\n", span(focus.RUN_STARTED, "t1").encode() + b"\n"]
    assert run_filter(list(focus.text_lines(stream))) == ["0 -"]


def test_filter_process_survives_bytes_that_are_not_utf8() -> None:
    data = b"\xff\xfe broken\n" + span(focus.RUN_STARTED, "t1").encode() + b"\n"
    result = subprocess.run(
        ["python3", "-I", str(FOCUS), "filter"],
        input=data,
        capture_output=True,
        check=False,
        timeout=30,
        env={"LC_ALL": "C.UTF-8", "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0
    assert result.stdout.decode().split() == ["0", "-"]


def test_check_fails_when_another_thread_has_the_same_title(env: dict[str, str]) -> None:
    con = sqlite3.connect(env["PADORU_SONG_STATE_DB"])
    con.execute(
        "INSERT INTO orchestration_v2_projection_threads VALUES ('twin', 'p1', 'Build: padoru ', NULL)"
    )
    con.commit()
    con.close()
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    result = check(env, "check", THREAD)
    assert result.returncode == 1
    assert "another thread in the project has the title 'Build: padoru'" in result.stdout


def test_check_ignores_a_deleted_twin_and_a_twin_in_another_project(env: dict[str, str]) -> None:
    con = sqlite3.connect(env["PADORU_SONG_STATE_DB"])
    con.executemany(
        "INSERT INTO orchestration_v2_projection_threads VALUES (?, ?, 'Build: padoru', ?)",
        [("old", "p1", "2026-12-01"), ("elsewhere", "p2", None)],
    )
    con.commit()
    con.close()
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    assert check(env, "check", THREAD).returncode == 0


def watch_lines(env: dict[str, str], tmp_path: Path, lines: list[str], wait_s: float = 3) -> str:
    """Runs the real watch pipeline over the lines and returns its log."""
    trace = tmp_path / "t3" / "userdata" / "logs" / "server.trace.ndjson"
    trace.parent.mkdir(parents=True, exist_ok=True)
    trace.write_text("")
    proc = subprocess.Popen(
        ["bash", str(SCRIPT), "watch"], env=env, stdout=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        time.sleep(1)
        with trace.open("a") as f:
            f.write("".join(line + "\n" for line in lines))
        time.sleep(wait_s)
    finally:
        subprocess.run(["pkill", "-TERM", "-s", str(proc.pid)], check=False)
        out = proc.communicate(timeout=10)[0]
    return out


def test_watch_stays_silent_for_a_turn_without_a_thread(env: dict[str, str], tmp_path: Path) -> None:
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    lines = [span("orchestrationV2.EventSink.write", "t1", " "), span(focus.RUN_STARTED, "t1")]
    out = watch_lines(env, tmp_path, lines)
    assert "skipped: the trace named no thread" in out
    assert not played(env).exists()


def test_watch_ignores_an_old_turn_start(env: dict[str, str], tmp_path: Path) -> None:
    write_app_storage(Path(env["PADORU_SONG_CLIENT_STORAGE"]), PADORU)
    windows(env, (APP, "chrysaki-t3 / Build: padoru", 0))
    lines = [
        span("orchestrationV2.EventSink.write", "t1", THREAD),
        span(focus.RUN_STARTED, "t1", age_s=60),
    ]
    out = watch_lines(env, tmp_path, lines)
    assert "skipped" not in out and "played" not in out
    assert not played(env).exists()
