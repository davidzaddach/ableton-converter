"""Start, stop and wait for Ableton Live 12 while the tests drive LiveMCP.

LiveMCP has no handler for opening or saving Live sets, so the tests use the
macOS ``open`` command and a clean quit between projects.  If Live asks to save
unsaved changes, only the "Don't Save" button is pressed (index 0, verified
against a disposable copy); no test ever writes to a fixture.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Iterable

from .mcp_client import LiveMCPClient, LiveMCPUnavailable

APP_NAME = "Ableton Live 12 Suite"
APP_PATH = Path("/Applications/Ableton Live 12 Suite.app")
LIVE_BINARY_FRAGMENT = f"{APP_PATH}/Contents/MacOS/Live"

_SAVE_PROMPT_TOKENS = ("sichern", "save", "änderungen", "changes")


class LiveAppError(RuntimeError):
    """Ableton could not be started, stopped or queried reliably."""


class LiveUnavailable(LiveAppError):
    """Ableton or LiveMCP is not available for an automated run."""


def app_installed() -> bool:
    return APP_PATH.exists()


def process_running() -> bool:
    result = subprocess.run(
        ["pgrep", "-f", LIVE_BINARY_FRAGMENT],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def _dialog(client: LiveMCPClient) -> dict:
    return client.call("get_application_dialog")


def _press_dont_save(client: LiveMCPClient, message: str, button_count: int) -> None:
    if button_count != 3:
        raise LiveAppError(
            f"unexpected {button_count}-button Live dialog while quitting: {message!r}"
        )
    if not any(token in message.lower() for token in _SAVE_PROMPT_TOKENS):
        raise LiveAppError(f"unexpected Live dialog while quitting: {message!r}")
    # Index 0 is "Don't Save" in Live 12.4.16.  This was verified on a
    # disposable copy; index 2 is "Save" and must never be used here.
    try:
        client.call("press_current_dialog_button", index=0)
    except LiveMCPUnavailable:
        # Live can close the socket while it is already shutting down.  The
        # caller keeps polling the process state in that case.
        return


def quit_live(timeout: float = 45.0) -> None:
    """Quit Live, discarding unsaved changes in the disposable test set."""
    if not process_running():
        return

    proc = subprocess.Popen(
        ["osascript", "-e", f'tell application "{APP_NAME}" to quit'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            if not process_running():
                break
            client = LiveMCPClient(timeout=1.0)
            try:
                dialog = _dialog(client)
            except LiveMCPUnavailable:
                time.sleep(0.5)
                continue
            except Exception:
                time.sleep(0.5)
                continue
            if dialog.get("open_dialog_count", 0):
                _press_dont_save(
                    client,
                    str(dialog.get("current_dialog_message", "")),
                    int(dialog.get("current_dialog_button_count", 0)),
                )
            time.sleep(0.5)
        else:
            raise LiveAppError(
                f"Ableton Live did not quit within {timeout:.0f}s; "
                "a dialog may be blocking the application"
            )
    finally:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def open_project(
    path: str | Path,
    *,
    expected_track_names: Iterable[str] | None = None,
    timeout: float = 120.0,
) -> LiveMCPClient:
    """Open a Live set in a fresh Live process and return a ready client."""
    candidate = Path(path)
    if not candidate.exists():
        raise LiveAppError(f"project does not exist: {candidate}")
    if not app_installed():
        raise LiveUnavailable(f"{APP_PATH} is not installed")
    if process_running():
        raise LiveAppError(
            "Ableton Live is already running; call quit_live() before opening a project"
        )

    subprocess.run(
        ["open", "-a", APP_NAME, str(candidate)],
        check=True,
        capture_output=True,
        text=True,
    )

    expected = list(expected_track_names) if expected_track_names is not None else None
    client = LiveMCPClient(timeout=3.0)
    deadline = time.time() + timeout
    stable_signature: tuple | None = None
    stable_count = 0
    while time.time() < deadline:
        try:
            info = client.call("get_application_info")
            session = client.call("get_session_info")
            dialog = _dialog(client)
        except LiveMCPUnavailable:
            time.sleep(1.0)
            continue
        except Exception:
            time.sleep(1.0)
            continue

        if dialog.get("open_dialog_count", 0):
            raise LiveAppError(
                "Live opened a dialog instead of the project: "
                f"{dialog.get('current_dialog_message')!r}"
            )
        if int(info.get("major_version", 0)) != 12:
            raise LiveAppError(
                "expected Ableton Live 12, got "
                f"{info.get('major_version')}.{info.get('minor_version')}."
                f"{info.get('bugfix_version')}"
            )

        track_names = _track_names(client, int(session.get("track_count", 0)))
        loaded = expected is None or track_names == expected
        signature = (
            session.get("track_count"),
            session.get("return_track_count"),
            session.get("tempo"),
            tuple(track_names),
        )
        if loaded and signature == stable_signature:
            stable_count += 1
        else:
            stable_count = 0
            stable_signature = signature
        if loaded and stable_count >= 2:
            return client
        time.sleep(0.5)

    raise LiveUnavailable(
        f"Ableton Live did not finish loading {candidate.name!r} within "
        f"{timeout:.0f}s (LiveMCP or a startup dialog is blocking it)"
    )


def _track_names(client: LiveMCPClient, track_count: int) -> list[str]:
    names: list[str] = []
    for index in range(track_count):
        status = client.try_call("get_track_freeze_status", track_index=index)
        if not status.ok:
            return []
        names.append(str(status.value.get("name", "")))
    return names
