"""Secure reader for Ableton Live Set (``.als``) files.

An ``.als`` file is a single gzip stream whose payload is UTF-8 XML.  The
reader treats the file as untrusted input:

* gzip magic is verified before decompression,
* decompression is streamed with size and ratio limits (zip-bomb guard),
* XML ``DOCTYPE``/``ENTITY`` declarations are rejected (XXE guard),
* element count and nesting depth are capped,
* the root must be ``<Ableton>`` with a ``<LiveSet>`` child.

The parsed tree keeps element order, attributes and unknown elements.  XML
comments are retained through ``TreeBuilder(insert_comments=True)``.  The
original bytes are kept untouched and hashed with SHA-256 so callers can prove
that a source file was not modified.
"""

from __future__ import annotations

import hashlib
import re
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree.ElementTree import Element, ElementTree, TreeBuilder, XMLParser

from .version import LiveVersion, parse_version

GZIP_MAGIC = b"\x1f\x8b"

DEFAULT_MAX_COMPRESSED_BYTES = 512 * 1024 * 1024  # 512 MiB
DEFAULT_MAX_DECOMPRESSED_BYTES = 1024 * 1024 * 1024  # 1 GiB
DEFAULT_MAX_RATIO = 200
DEFAULT_MAX_ELEMENTS = 2_000_000
DEFAULT_MAX_DEPTH = 512
DEFAULT_CHUNK_SIZE = 1024 * 1024

_DOCTYPE_RE = re.compile(rb"<!DOCTYPE", re.IGNORECASE)
_ENTITY_RE = re.compile(rb"<!ENTITY", re.IGNORECASE)


class AlsError(ValueError):
    """Base class for all ALS reader errors."""


class AlsFormatError(AlsError):
    """The container or XML is malformed, unsafe or unsupported."""


class AlsLimitError(AlsFormatError):
    """A configured safety limit was exceeded."""


@dataclass
class AlsDocument:
    """A parsed ALS document plus provenance information."""

    path: Path
    compressed_bytes: bytes
    xml_bytes: bytes
    tree: ElementTree
    version: LiveVersion
    sha256: str
    compressed_sha256: str
    source_size: int
    warnings: list[str] = field(default_factory=list)

    @property
    def root(self) -> Element:
        return self.tree.getroot()

    @property
    def live_set(self) -> Element:
        live_set = self.root.find("LiveSet")
        if live_set is None:  # guarded by the reader; defensive for callers
            raise AlsFormatError("Missing required <LiveSet> child")
        return live_set


def _reject_unsafe_declarations(xml_bytes: bytes) -> None:
    if _DOCTYPE_RE.search(xml_bytes):
        raise AlsFormatError("XML contains a DOCTYPE declaration (blocked for safety)")
    if _ENTITY_RE.search(xml_bytes):
        raise AlsFormatError("XML contains an ENTITY declaration (blocked for safety)")


def _decompress(
    data: bytes,
    *,
    max_decompressed: int,
    max_ratio: int,
) -> bytes:
    if not data:
        raise AlsFormatError("Empty file")
    if data[:2] != GZIP_MAGIC:
        if data.lstrip().startswith(b"<?xml") or data.lstrip().startswith(b"<Ableton"):
            raise AlsFormatError(
                "File is plain XML, not a gzip-compressed ALS container"
            )
        raise AlsFormatError("Not a gzip-compressed ALS file (missing gzip magic)")

    compressed_len = max(len(data), 1)
    decompressor = zlib.decompressobj(wbits=31)  # gzip wrapper
    out = bytearray()
    try:
        for offset in range(0, len(data), DEFAULT_CHUNK_SIZE):
            chunk = data[offset : offset + DEFAULT_CHUNK_SIZE]
            while chunk:
                piece = decompressor.decompress(chunk, DEFAULT_CHUNK_SIZE)
                chunk = decompressor.unconsumed_tail
                if not piece:
                    break
                out.extend(piece)
                if len(out) > max_decompressed:
                    raise AlsLimitError(
                        f"Decompressed XML exceeds limit of {max_decompressed} bytes"
                    )
                if len(out) / compressed_len > max_ratio:
                    raise AlsLimitError(
                        "Suspicious compression ratio (possible decompression bomb)"
                    )
            if decompressor.eof:
                break
        # Drain any buffered output after the final input chunk.
        while not decompressor.eof:
            piece = decompressor.decompress(b"", DEFAULT_CHUNK_SIZE)
            if not piece:
                break
            out.extend(piece)
            if len(out) > max_decompressed:
                raise AlsLimitError(
                    f"Decompressed XML exceeds limit of {max_decompressed} bytes"
                )
    except zlib.error as exc:
        raise AlsFormatError(f"gzip decompression failed: {exc}") from exc

    if not decompressor.eof:
        raise AlsFormatError("Truncated gzip stream")
    if decompressor.unused_data:
        raise AlsFormatError("Unexpected trailing data after gzip stream")
    if not out:
        raise AlsFormatError("gzip stream contains no XML payload")
    return bytes(out)


def _check_tree_limits(
    root: Element,
    *,
    max_elements: int,
    max_depth: int,
) -> int:
    count = 0
    stack: list[tuple[Element, int]] = [(root, 1)]
    while stack:
        element, depth = stack.pop()
        count += 1
        if count > max_elements:
            raise AlsLimitError(f"XML exceeds element limit of {max_elements}")
        if depth > max_depth:
            raise AlsLimitError(f"XML exceeds nesting depth limit of {max_depth}")
        for child in element:
            stack.append((child, depth + 1))
    return count


def parse_als_xml(
    xml_bytes: bytes,
    *,
    max_elements: int = DEFAULT_MAX_ELEMENTS,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> ElementTree:
    """Parse ALS XML with XXE, element-count and depth protections."""
    if not xml_bytes or not xml_bytes.strip():
        raise AlsFormatError("Empty XML payload")
    _reject_unsafe_declarations(xml_bytes)

    builder = TreeBuilder(insert_comments=True, insert_pis=True)
    parser = XMLParser(target=builder)
    try:
        parser.feed(xml_bytes)
        root = parser.close()
    except Exception as exc:  # ElementTree raises ParseError, but be defensive
        raise AlsFormatError(f"XML parse failed: {exc}") from exc

    if root is None:
        raise AlsFormatError("XML contains no root element")
    if root.tag != "Ableton":
        raise AlsFormatError(f"Expected root <Ableton>, got <{root.tag}>")
    if root.find("LiveSet") is None:
        raise AlsFormatError("Missing required <LiveSet> child")
    _check_tree_limits(root, max_elements=max_elements, max_depth=max_depth)
    return ElementTree(root)


def read_als(
    path: str | Path,
    *,
    max_compressed: int = DEFAULT_MAX_COMPRESSED_BYTES,
    max_decompressed: int = DEFAULT_MAX_DECOMPRESSED_BYTES,
    max_ratio: int = DEFAULT_MAX_RATIO,
    max_elements: int = DEFAULT_MAX_ELEMENTS,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> AlsDocument:
    """Read and parse an ALS file without modifying it."""
    source = Path(path).expanduser()
    if not source.exists():
        raise AlsFormatError(f"Input file does not exist: {source}")
    if not source.is_file():
        raise AlsFormatError(f"Input path is not a regular file: {source}")

    size = source.stat().st_size
    if size > max_compressed:
        raise AlsLimitError(
            f"Compressed file exceeds limit ({size} > {max_compressed} bytes)"
        )
    compressed = source.read_bytes()
    if len(compressed) > max_compressed:
        raise AlsLimitError("Compressed file exceeds limit after read")

    xml_bytes = _decompress(
        compressed, max_decompressed=max_decompressed, max_ratio=max_ratio
    )
    tree = parse_als_xml(
        xml_bytes, max_elements=max_elements, max_depth=max_depth
    )
    version = parse_version(tree.getroot())

    warnings: list[str] = []
    if version.family is None:
        warnings.append("Could not determine Live version from root attributes")
    if not version.is_beta and version.family == 13:
        warnings.append(
            "File declares Live 13 but not a Beta build; conversion evidence was "
            "derived from Live 13.0b28 fixtures"
        )

    return AlsDocument(
        path=source.resolve(),
        compressed_bytes=compressed,
        xml_bytes=xml_bytes,
        tree=tree,
        version=version,
        sha256=hashlib.sha256(xml_bytes).hexdigest(),
        compressed_sha256=hashlib.sha256(compressed).hexdigest(),
        source_size=size,
        warnings=warnings,
    )


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 checksum of a file's bytes."""
    digest = hashlib.sha256()
    with open(Path(path).expanduser(), "rb") as handle:
        for chunk in iter(lambda: handle.read(DEFAULT_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()
