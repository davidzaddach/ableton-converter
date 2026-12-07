"""Optional Ableton Live integration tests driven by the LiveMCP remote script.

These tests are excluded from the normal unit-test run.  Enable them with:

    LIVEBRIDGE_MCP_TESTS=1 uv run pytest tests/integration -q

They never modify repository fixtures; every project opened in Live is a copy
inside the pytest temporary directory.
"""
