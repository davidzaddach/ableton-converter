from __future__ import annotations

import gzip
from pathlib import Path
from xml.etree.ElementTree import ElementTree

import pytest

from livebridge.als_reader import read_als
from livebridge.als_writer import (
    AlsWriteError,
    compress_als,
    default_output_path,
    serialize_als_xml,
    unique_path,
    write_als,
)

from .conftest import minimal_als


def test_serialization_is_deterministic(tmp_path: Path) -> None:
    document = read_als(minimal_als(tmp_path))
    first = serialize_als_xml(document.tree)
    second = serialize_als_xml(document.tree)
    assert first == second
    assert first.startswith(b'<?xml version="1.0" encoding="UTF-8"?>')
    assert b"<LiveSet" in first


def test_compression_is_deterministic() -> None:
    payload = b"<Ableton><LiveSet /></Ableton>"
    assert compress_als(payload) == compress_als(payload)
    header = gzip.decompress(compress_als(payload))
    assert header == payload


def test_unique_path(tmp_path: Path) -> None:
    target = tmp_path / "out.als"
    assert unique_path(target) == target
    target.write_bytes(b"x")
    assert unique_path(target) == tmp_path / "out_1.als"
    (tmp_path / "out_1.als").write_bytes(b"x")
    assert unique_path(target) == tmp_path / "out_2.als"


def test_default_output_next_to_source(tmp_path: Path) -> None:
    source = tmp_path / "Song.als"
    source.write_bytes(b"x")
    output = default_output_path(source)
    assert output == tmp_path / "Song_Live12.als"


def test_refuses_to_overwrite_source(tmp_path: Path) -> None:
    source = minimal_als(tmp_path)
    xml = serialize_als_xml(read_als(source).tree)
    with pytest.raises(AlsWriteError, match="input file"):
        write_als(source, xml, source=source, overwrite=True)


def test_refuses_existing_destination(tmp_path: Path) -> None:
    source = minimal_als(tmp_path)
    destination = tmp_path / "converted.als"
    destination.write_bytes(b"existing")
    xml = serialize_als_xml(read_als(source).tree)
    with pytest.raises(AlsWriteError, match="already exists"):
        write_als(destination, xml, source=source)
    assert destination.read_bytes() == b"existing"


def test_writes_atomically_and_reads_back(tmp_path: Path) -> None:
    source = minimal_als(tmp_path)
    destination = tmp_path / "converted.als"
    xml = serialize_als_xml(read_als(source).tree)
    written = write_als(destination, xml, source=source)
    assert written == destination
    assert read_als(destination).root.tag == "Ableton"
    assert source.read_bytes() != destination.read_bytes()
