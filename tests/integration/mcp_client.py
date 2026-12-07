"""Minimal stdlib client for the LiveMCP remote script.

The conversion engine has no dependency on this module; it is only imported by
the optional integration tests.  The protocol is one JSON object per line over
TCP (default port 9877).
"""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass
from typing import Any

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9877


class LiveMCPError(RuntimeError):
    """Base error for LiveMCP communication."""


class LiveMCPUnavailable(LiveMCPError):
    """The remote script is not reachable."""


class LiveMCPCommandError(LiveMCPError):
    """The remote script rejected a command."""


@dataclass(frozen=True)
class CallResult:
    ok: bool
    value: Any = None
    error: str | None = None


class LiveMCPClient:
    def __init__(
        self,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        timeout: float = 60.0,
    ) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout

    def call(self, command: str, **params: Any) -> Any:
        payload = (
            json.dumps({"id": 1, "type": command, "params": params}).encode("utf-8")
            + b"\n"
        )
        try:
            with socket.create_connection(
                (self.host, self.port), timeout=self.timeout
            ) as sock:
                sock.sendall(payload)
                buffer = bytearray()
                while b"\n" not in buffer:
                    chunk = sock.recv(1 << 20)
                    if not chunk:
                        break
                    buffer.extend(chunk)
                    if len(buffer) > 64 * (1 << 20):
                        raise LiveMCPError(
                            f"response for {command!r} exceeds 64 MiB"
                        )
        except OSError as exc:
            raise LiveMCPUnavailable(
                f"LiveMCP is not reachable on {self.host}:{self.port}: {exc}"
            ) from exc

        line = bytes(buffer).split(b"\n", 1)[0]
        if not line:
            raise LiveMCPUnavailable(
                f"LiveMCP closed the connection without replying to {command!r}"
            )
        try:
            response = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LiveMCPError(
                f"invalid LiveMCP response for {command!r}: {line[:200]!r}"
            ) from exc

        if response.get("status") != "success":
            raise LiveMCPCommandError(
                f"{command}: {response.get('error', 'unknown LiveMCP error')}"
            )
        return response.get("result")

    def try_call(self, command: str, **params: Any) -> CallResult:
        try:
            return CallResult(True, self.call(command, **params))
        except LiveMCPCommandError as exc:
            return CallResult(False, error=str(exc))

    def available(self, timeout: float = 1.0) -> bool:
        previous = self.timeout
        self.timeout = timeout
        try:
            self.call("get_application_info")
            return True
        except LiveMCPError:
            return False
        finally:
            self.timeout = previous
