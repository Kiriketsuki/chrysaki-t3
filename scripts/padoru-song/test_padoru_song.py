"""Tests for the checks in padoru-song.sh.

Each test runs `padoru-song.sh play` with a stub pw-play first on PATH, so no
test plays audio. A stub t3 reports a saved environment theme, so the tests
show that the watcher ignores it.

Run: python3 -m pytest scripts/padoru-song/test_padoru_song.py
"""

import os
import subprocess
import time
from pathlib import Path

import pytest

from leveldb_fixture import NIGHT, PADORU, write_app_storage

SCRIPT = Path(__file__).with_name("padoru-song.sh")


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    stubs = tmp_path / "bin"
    stubs.mkdir()
    played = tmp_path / "played"
    (stubs / "pw-play").write_text(f'#!/bin/sh\necho "$1" >> "{played}"\n')
    (stubs / "t3").write_text(
        '#!/bin/sh\necho \'Environment theme: "chrysaki-night-glass"\'\n'
    )
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    song = tmp_path / "song.ogg"
    song.write_bytes(b"not audio")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    return {
        "PATH": f"{stubs}:/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "XDG_RUNTIME_DIR": str(run_dir),
        "T3CODE_HOME": str(tmp_path / "t3"),
        "PADORU_SONG_FILE": str(song),
        "PADORU_SONG_CLIENT_STORAGE": str(tmp_path / "leveldb"),
        "PADORU_SONG_COOLDOWN": "10",
    }


def run(env: dict[str, str], command: str = "play") -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["bash", str(SCRIPT), command],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    # The player runs in a background subshell. Wait until it ends, so the
    # tmp folder stays until the subshell writes its end time.
    pid_file = Path(env["XDG_RUNTIME_DIR"]) / "chrysaki-t3-padoru-song" / "player.pid"
    deadline = time.monotonic() + 5
    while pid_file.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    return result


def storage(env: dict[str, str]) -> Path:
    return Path(env["PADORU_SONG_CLIENT_STORAGE"])


def test_app_padoru_plays_while_env_theme_is_night_glass(env: dict[str, str]) -> None:
    # The user-reported case: the saved theme is Night Glass, the app shows Padoru.
    write_app_storage(storage(env), PADORU)
    result = run(env)
    assert result.stdout.strip() == "padoru-song: played with pw-play"
    assert result.stderr == ""
    # The stub records each play, so the log line matches a real player start.
    played = Path(env["HOME"]).parent / "played"
    assert played.read_text().strip() == env["PADORU_SONG_FILE"]


def test_app_night_glass_stays_silent(env: dict[str, str]) -> None:
    write_app_storage(storage(env), NIGHT)
    result = run(env)
    assert "skipped: app shows 'chrysaki-night-glass'" in result.stdout


def test_unreadable_app_storage_stays_silent(env: dict[str, str]) -> None:
    write_app_storage(storage(env), None)
    result = run(env)
    assert "skipped: app shows 'unknown'" in result.stdout


def test_missing_app_storage_stays_silent(env: dict[str, str]) -> None:
    result = run(env)
    assert "skipped: app shows 'unknown'" in result.stdout


@pytest.mark.parametrize("content", ["", "garbage\n", "-5"])
def test_bad_ended_file_does_not_break_the_cooldown(
    env: dict[str, str], content: str
) -> None:
    write_app_storage(storage(env), PADORU)
    state = Path(env["XDG_RUNTIME_DIR"]) / "chrysaki-t3-padoru-song"
    state.mkdir()
    (state / "ended").write_text(content)
    result = run(env)
    assert result.stdout.strip() == "padoru-song: played with pw-play"
    assert result.stderr == ""


def test_recent_end_starts_the_cooldown(env: dict[str, str]) -> None:
    write_app_storage(storage(env), PADORU)
    state = Path(env["XDG_RUNTIME_DIR"]) / "chrysaki-t3-padoru-song"
    state.mkdir()
    (state / "ended").write_text(str(int(time.time())))
    result = run(env)
    assert "skipped: cooldown" in result.stdout


def test_status_names_only_the_app_theme(env: dict[str, str]) -> None:
    write_app_storage(storage(env), PADORU)
    out = run(env, "status").stdout
    assert "app:      chrysaki-padoru" in out
    assert "night-glass" not in out
    assert not any(line.startswith("env") for line in out.splitlines())


def test_status_reports_missing_storage(env: dict[str, str]) -> None:
    out = run(env, "status").stdout
    assert "no app storage" in out
    assert "stays silent" in out


def test_no_stub_leak_into_the_real_player(env: dict[str, str]) -> None:
    # The stub pw-play must shadow the real one, or a test would play audio.
    found = subprocess.run(
        ["bash", "-c", "command -v pw-play"], env=env, capture_output=True, text=True
    )
    assert found.stdout.strip() == os.path.join(env["PATH"].split(":")[0], "pw-play")
