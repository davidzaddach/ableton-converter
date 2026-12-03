"""Rule primitives for the LiveBridge conversion engine.

Every rule is independently testable and carries its own evidence, risk and
validation metadata.  Rules never write files; they transform an in-memory
ElementTree and return a structured outcome.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable
from xml.etree.ElementTree import Element, ElementTree


class Risk(str, Enum):
    SAFE = "SAFE"
    WARNING = "WARNING"
    LOSSY = "LOSSY"
    UNSUPPORTED = "UNSUPPORTED"


class Category(str, Enum):
    VERSION_METADATA = "version_metadata"
    ATTRIBUTE = "attribute"
    RENAME = "rename"
    RESTRUCTURE = "restructure"
    PARAMETER = "parameter"
    DEVICE = "device"
    REFERENCE = "reference"
    UNSUPPORTED = "unsupported"


@dataclass
class TargetProfile:
    """Exact target root metadata plus structural defaults.

    Values are either taken from an authentic target fixture or from a
    user-supplied ``--target-template``.  No project content is copied.
    """

    major_version: str
    minor_version: str
    schema_change_count: str
    creator: str
    revision: str = ""
    source: str = ""
    view_state_fx_slot_count: str = "4"
    overwrite_protection_number: str | None = None
    source_app_resources: str = (
        "/Applications/Ableton Live 13 Beta.app/Contents/App-Resources"
    )
    target_app_resources: str = (
        "/Applications/Ableton Live 12 Suite.app/Contents/App-Resources"
    )

    def root_attributes(self) -> dict[str, str]:
        attributes = {
            "MajorVersion": self.major_version,
            "MinorVersion": self.minor_version,
            "SchemaChangeCount": self.schema_change_count,
            "Creator": self.creator,
        }
        if self.revision:
            attributes["Revision"] = self.revision
        return attributes

    def as_dict(self) -> dict[str, Any]:
        return {
            "major_version": self.major_version,
            "minor_version": self.minor_version,
            "schema_change_count": self.schema_change_count,
            "creator": self.creator,
            "revision": self.revision,
            "source": self.source,
            "view_state_fx_slot_count": self.view_state_fx_slot_count,
            "overwrite_protection_number": self.overwrite_protection_number,
            "source_app_resources": self.source_app_resources,
            "target_app_resources": self.target_app_resources,
        }


@dataclass
class RuleContext:
    root: Element
    target: TargetProfile
    mode: str = "strict"
    target_template: ElementTree | None = None
    project_dir: str | None = None

    def find_all(self, tag: str) -> list[Element]:
        return [element for element in self.root.iter(tag)]

    def parent_map(self) -> dict[Element, Element]:
        return {child: parent for parent in self.root.iter() for child in parent}

    def path_of(self, element: Element) -> list[str]:
        parents = self.parent_map()
        chain: list[str] = []
        current = parents.get(element)
        while current is not None:
            chain.append(current.tag)
            current = parents.get(current)
        return list(reversed(chain))


@dataclass
class RuleAssessment:
    """Result of checking a rule without mutating the document."""

    rule_id: str
    applicable: int = 0
    blocking: bool = False
    effective_risk: Risk = Risk.SAFE
    details: list[str] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)

    @property
    def has_work(self) -> bool:
        return self.applicable > 0


@dataclass
class RuleOutcome:
    rule_id: str
    applied: bool = False
    changes: int = 0
    details: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    lossy_features: list[str] = field(default_factory=list)
    removed_paths: list[str] = field(default_factory=list)


class ConversionRule:
    """Base class for a single, evidence-backed transformation."""

    id: str = "base"
    description: str = ""
    evidence: str = ""
    risk: Risk = Risk.SAFE
    category: Category = Category.RESTRUCTURE
    modes: tuple[str, ...] = ("strict", "best-effort", "lossy")
    source: str = "13.x"
    target: str = "12.x"

    def assess(self, context: RuleContext) -> RuleAssessment:
        raise NotImplementedError

    def apply(self, context: RuleContext) -> RuleOutcome:
        raise NotImplementedError

    def validate(
        self, before: Any, after: Any, outcome: RuleOutcome
    ) -> list[str]:
        """Return validation messages; empty means the rule's invariant held."""
        return []

    def metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "evidence": self.evidence,
            "risk": self.risk.value,
            "category": self.category.value,
            "modes": list(self.modes),
            "source": self.source,
            "target": self.target,
        }


def remove_element(parent_map: dict[Element, Element], element: Element) -> bool:
    parent = parent_map.get(element)
    if parent is None:
        return False
    try:
        parent.remove(element)
    except ValueError:
        return False
    return True


def remove_by_tag(root: Element, tag: str) -> int:
    parents = {child: parent for parent in root.iter() for child in parent}
    removed = 0
    for element in list(root.iter(tag)):
        if remove_element(parents, element):
            removed += 1
    return removed


def element_path(element: Element, parent_map: dict[Element, Element]) -> str:
    parts: list[str] = []
    current: Element | None = element
    while current is not None:
        parent = parent_map.get(current)
        if parent is None:
            parts.append(f"{current.tag}[0]")
        else:
            same = [child for child in parent if child.tag == current.tag]
            index = same.index(current)
            parts.append(f"{current.tag}[{index}]")
        current = parent
    return "/".join(reversed(parts))


def has_descendant(element: Element, tags: Iterable[str]) -> bool:
    wanted = set(tags)
    return any(child.tag in wanted for child in element.iter())


def has_content(element: Element) -> bool:
    """True if an element carries anything beyond empty containers."""
    if (element.text or "").strip():
        return True
    if element.attrib:
        # Structural attributes such as LomId are not content; Value is.
        if any(key not in {"LomId", "Id"} for key in element.attrib):
            return True
    return any(has_content(child) for child in element)
