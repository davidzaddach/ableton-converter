"""Deterministic writer for converted ALS files.

Safety rules implemented here:

* the source path is never written to,
* an existing destination is never overwritten,
* output is written atomically through a temporary file in the destination
  directory,
* gzip output is deterministic (``mtime=0``, no filename in the header).
"""

from __future__ import annotations

import gzip
import os
import tempfile
from pathlib import Path
from xml.etree.ElementTree import ElementTree

XML_DECLARATION = '<?xml version="1.0" encoding="UTF-8"?>\n'


class AlsWriteError(ValueError):
    """The output could not be written safely."""


def serialize_als_xml(tree: ElementTree) -> bytes:
    """Serialize an ALS tree with Ableton-style indentation."""
    import xml.etree.ElementTree as ET

    ET.indent(tree, space="\t")
    body = ET.tostring(tree.getroot(), encoding="unicode")
    return (XML_DECLARATION + body + "\n").encode("utf-8")


def compress_als(xml_bytes: bytes) -> bytes:
    """Compress XML deterministically as a gzip stream."""
    return gzip.compress(xml_bytes, compresslevel=6, mtime=0)


def unique_path(path: Path) -> Path:
    """Return ``path`` or ``path_1``, ``path_2`` ... if it already exists."""
    path = Path(path)
    if not path.exists():
        return path
    stem, suffix, parent = path.stem, path.suffix, path.parent
    index = 1
    while True:
        candidate = parent / f"{stem}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def default_output_path(
    source: str | Path,
    target_label: str = "12",
    output_directory: str | Path | None = None,
) -> Path:
    """Build ``<name>_Live<target>.als`` next to the source by default.

    Keeping the output in the source directory is the safest default because
    Ableton stores sample references relative to the project directory.  A
    different output directory is allowed but reported as a warning by the
    converter.
    """
    source = Path(source).expanduser()
    label = target_label.replace(".", "_")
    directory = Path(output_directory).expanduser() if output_directory else source.parent
    return unique_path(directory / f"{source.stem}_Live{label}.als")


def _assert_not_source(source: Path, destination: Path) -> None:
    try:
        same = destination.resolve() == source.resolve()
    except OSError:
        same = False
    if same:
        raise AlsWriteError("Refusing to overwrite the input file")


def write_als(
    destination: str | Path,
    xml_bytes: bytes,
    *,
    source: str | Path | None = None,
    overwrite: bool = False,
    compress: bool = True,
) -> Path:
    """Write a new ALS file atomically.

    ``overwrite=False`` (the default) fails if the destination exists.  Use
    :func:`unique_path` first if a unique name should be generated instead.
    """
    destination = Path(destination).expanduser()
    if source is not None:
        _assert_not_source(Path(source).expanduser(), destination)
    if destination.exists() and not overwrite:
        raise AlsWriteError(
            f"Output file already exists; refusing to overwrite: {destination}"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = compress_als(xml_bytes) if compress else xml_bytes

    handle, temp_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, destination)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return destination
