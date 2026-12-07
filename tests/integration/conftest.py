"""Collection and reporting hooks for the optional LiveMCP tests."""

from __future__ import annotations

import os

import pytest

from .reporting import write_summary

ENV_FLAG = "LIVEBRIDGE_MCP_TESTS"


def pytest_collection_modifyitems(config, items):
    if os.environ.get(ENV_FLAG) == "1":
        return
    skip = pytest.mark.skip(
        reason=(
            "LiveMCP integration tests are opt-in; set "
            f"{ENV_FLAG}=1 and start Ableton Live 12"
        )
    )
    for item in items:
        if "mcp_integration" in item.keywords:
            item.add_marker(skip)


def pytest_sessionfinish(session, exitstatus):
    if os.environ.get(ENV_FLAG) == "1":
        write_summary()
