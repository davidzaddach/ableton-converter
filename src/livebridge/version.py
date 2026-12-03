"""Ableton Live version metadata extracted from the ALS root element.

Observed root attributes (verified against the supplied fixtures):

    <Ableton MajorVersion="5" MinorVersion="12.0_12402"
             SchemaChangeCount="5" Creator="Ableton Live 12.4.16"
             Revision="e332...">

``MajorVersion`` is an internal document major (5 for both Live 12 and 13),
``MinorVersion`` carries the marketing major and a build token, and
``Creator`` is the human readable product/build string.  The fields are
deliberately parsed independently instead of assuming a fixed layout.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from xml.etree.ElementTree import Element

_MINOR_RE = re.compile(r"^(?P<major>\d+)\.(?P<minor>\d+)_(?P<build>\d+)$")
_CREATOR_RE = re.compile(
    r"Ableton\s+Live\s+(?P<major>\d+)\.(?P<minor>\d+)(?:\.(?P<patch>\d+))?"
    r"(?P<beta>\s*[bB]eta|\s*[bB]\d*)?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LiveVersion:
    """Parsed version information from an ``<Ableton>`` root element."""

    creator: str = ""
    major_version: str = ""
    minor_version: str = ""
    schema_change_count: str = ""
    revision: str = ""
    marketing_major: int | None = None
    marketing_minor: int | None = None
    marketing_patch: int | None = None
    minor_token_major: int | None = None
    minor_token_minor: int | None = None
    build_token: str | None = None
    is_beta: bool = False

    @property
    def family(self) -> int | None:
        """Best-effort marketing major used for compatibility checks."""
        if self.marketing_major is not None:
            return self.marketing_major
        return self.minor_token_major

    @property
    def label(self) -> str:
        if self.marketing_major is None:
            return "UNKNOWN"
        parts = [str(self.marketing_major)]
        if self.marketing_minor is not None:
            parts.append(str(self.marketing_minor))
        if self.marketing_patch is not None:
            parts.append(str(self.marketing_patch))
        return ".".join(parts)

    @property
    def build(self) -> str | None:
        return self.build_token

    def as_dict(self) -> dict[str, object]:
        return {
            "creator": self.creator,
            "major_version": self.major_version,
            "minor_version": self.minor_version,
            "schema_change_count": self.schema_change_count,
            "revision": self.revision,
            "marketing_major": self.marketing_major,
            "marketing_minor": self.marketing_minor,
            "marketing_patch": self.marketing_patch,
            "minor_token_major": self.minor_token_major,
            "minor_token_minor": self.minor_token_minor,
            "build_token": self.build_token,
            "is_beta": self.is_beta,
            "family": self.family,
            "label": self.label,
        }


def parse_version(root: Element) -> LiveVersion:
    """Extract version metadata without assuming attribute presence."""
    creator = root.attrib.get("Creator", "")
    minor_version = root.attrib.get("MinorVersion", "")
    major_version = root.attrib.get("MajorVersion", "")
    schema = root.attrib.get("SchemaChangeCount", "")
    revision = root.attrib.get("Revision", "")

    mmajor = mminor = mpatch = None
    is_beta = "beta" in creator.lower() or bool(re.search(r"\d+b\d+", creator, re.I))
    creator_match = _CREATOR_RE.search(creator)
    if creator_match:
        mmajor = int(creator_match.group("major"))
        mminor = int(creator_match.group("minor"))
        patch = creator_match.group("patch")
        mpatch = int(patch) if patch is not None else None

    tmajor = tminor = None
    build = None
    minor_match = _MINOR_RE.match(minor_version.strip())
    if minor_match:
        tmajor = int(minor_match.group("major"))
        tminor = int(minor_match.group("minor"))
        build = minor_match.group("build")

    if mmajor is None and tmajor is not None:
        mmajor, mminor = tmajor, tminor

    return LiveVersion(
        creator=creator,
        major_version=major_version,
        minor_version=minor_version,
        schema_change_count=schema,
        revision=revision,
        marketing_major=mmajor,
        marketing_minor=mminor,
        marketing_patch=mpatch,
        minor_token_major=tmajor,
        minor_token_minor=tminor,
        build_token=build,
        is_beta=is_beta,
    )
