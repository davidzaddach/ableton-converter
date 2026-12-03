from __future__ import annotations

import gzip
from pathlib import Path

import pytest

from livebridge.als_reader import (
    AlsFormatError,
    AlsLimitError,
    parse_als_xml,
    read_als,
)

from .conftest import minimal_als, write_gzip


def test_reads_minimal_als(tmp_path: Path) -> None:
    document = read_als(minimal_als(tmp_path))
    assert document.root.tag == "Ableton"
    assert document.version.family == 13
    assert document.version.is_beta
    assert document.sha256
    assert document.compressed_sha256


def test_rejects_plain_xml(tmp_path: Path) -> None:
    path = tmp_path / "plain.als"
    path.write_text("<Ableton><LiveSet /></Ableton>", encoding="utf-8")
    with pytest.raises(AlsFormatError, match="plain XML"):
        read_als(path)


def test_rejects_non_gzip_binary(tmp_path: Path) -> None:
    path = tmp_path / "binary.als"
    path.write_bytes(b"not a gzip stream")
    with pytest.raises(AlsFormatError, match="gzip"):
        read_als(path)


def test_rejects_doctype(tmp_path: Path) -> None:
    payload = b'<?xml version="1.0"?><!DOCTYPE Ableton><Ableton><LiveSet /></Ableton>'
    path = write_gzip(tmp_path, "doctype.als", payload)
    with pytest.raises(AlsFormatError, match="DOCTYPE"):
        read_als(path)


def test_rejects_entity(tmp_path: Path) -> None:
    payload = b'<?xml version="1.0"?><!ENTITY x "y"><Ableton><LiveSet /></Ableton>'
    path = write_gzip(tmp_path, "entity.als", payload)
    with pytest.raises(AlsFormatError, match="ENTITY"):
        read_als(path)


def test_rejects_wrong_root(tmp_path: Path) -> None:
    path = write_gzip(tmp_path, "wrong.als", b"<Project><LiveSet /></Project>")
    with pytest.raises(AlsFormatError, match="root"):
        read_als(path)


def test_rejects_truncated_gzip(tmp_path: Path) -> None:
    path = minimal_als(tmp_path)
    path.write_bytes(path.read_bytes()[:-8])
    with pytest.raises(AlsFormatError):
        read_als(path)


def test_rejects_decompression_limit(tmp_path: Path) -> None:
    path = minimal_als(tmp_path)
    with pytest.raises(AlsLimitError):
        read_als(path, max_decompressed=10)


def test_parse_limits_depth() -> None:
    payload = b"<Ableton><LiveSet><A><B /></A></LiveSet></Ableton>"
    with pytest.raises(AlsLimitError, match="depth"):
        parse_als_xml(payload, max_depth=2)


def test_preserves_comments() -> None:
    payload = b"<Ableton><LiveSet><!-- keep me --><Value /></LiveSet></Ableton>"
    tree = parse_als_xml(payload)
    comments = [
        child for child in tree.getroot().find("LiveSet") if not isinstance(child.tag, str)
    ]
    assert comments
