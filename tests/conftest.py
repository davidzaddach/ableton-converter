"""Shared test helpers."""

from __future__ import annotations

import gzip
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def fixture(path: str) -> Path:
    candidate = FIXTURES / path
    if not candidate.exists():
        pytest.skip(f"Real Ableton fixture not available: {candidate}")
    return candidate


def minimal_als(
    tmp_path: Path,
    *,
    name: str = "project.als",
    minor_version: str = "13.0_13014",
    creator: str = "Ableton Live 13.0b28",
    schema_change_count: str = "1",
) -> Path:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Ableton MajorVersion="5" MinorVersion="{minor_version}" '
        f'SchemaChangeCount="{schema_change_count}" Creator="{creator}">'
        "<LiveSet /></Ableton>\n"
    ).encode("utf-8")
    destination = tmp_path / name
    destination.write_bytes(gzip.compress(xml, mtime=0))
    return destination


def write_gzip(tmp_path: Path, name: str, payload: bytes) -> Path:
    destination = tmp_path / name
    destination.write_bytes(gzip.compress(payload, mtime=0))
    return destination
