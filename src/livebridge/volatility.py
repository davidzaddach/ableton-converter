"""Audit of attributes classified as volatile.

The structural comparator separates likely generated/view-state differences
from potential schema changes.  That classification is heuristic.  This module
makes it reviewable: it groups attribute changes by tag and attribute and shows
which ones are currently treated as volatile and which ones are not.

The audit is informational.  It never changes a document, and volatile
attributes are always preserved by the converter.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from xml.etree.ElementTree import ElementTree

from .comparator import compare_trees


@dataclass
class AttributeGroup:
    tag: str
    attribute: str
    volatile: bool
    count: int
    examples: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tag": self.tag,
            "attribute": self.attribute,
            "volatile": self.volatile,
            "count": self.count,
            "examples": self.examples,
        }


@dataclass
class VolatileAudit:
    left: dict[str, Any]
    right: dict[str, Any]
    total_attribute_changes: int
    volatile_attribute_changes: int
    unclassified_attribute_changes: int
    groups: list[AttributeGroup]

    def as_dict(self) -> dict[str, Any]:
        return {
            "left": self.left,
            "right": self.right,
            "total_attribute_changes": self.total_attribute_changes,
            "volatile_attribute_changes": self.volatile_attribute_changes,
            "unclassified_attribute_changes": self.unclassified_attribute_changes,
            "groups": [group.as_dict() for group in self.groups],
        }


def audit_volatility(
    left: ElementTree, right: ElementTree
) -> VolatileAudit:
    """Group attribute changes and expose unclassified ones."""
    report = compare_trees(left, right)
    grouped: dict[tuple[str, str, bool], list[dict[str, Any]]] = defaultdict(list)
    for entry in report.attribute_changes:
        key = (
            str(entry.get("tag", "")),
            str(entry.get("attribute", "")),
            bool(entry.get("volatile")),
        )
        grouped[key].append(entry)

    groups = [
        AttributeGroup(
            tag=tag,
            attribute=attribute,
            volatile=volatile,
            count=len(entries),
            examples=[
                {
                    "path": entry["path"],
                    "old": entry.get("old"),
                    "new": entry.get("new"),
                }
                for entry in entries[:3]
            ],
        )
        for (tag, attribute, volatile), entries in grouped.items()
    ]
    groups.sort(key=lambda group: (group.volatile, -group.count, group.tag))

    total = len(report.attribute_changes)
    volatile = sum(1 for entry in report.attribute_changes if entry.get("volatile"))
    return VolatileAudit(
        left=report.left,
        right=report.right,
        total_attribute_changes=total,
        volatile_attribute_changes=volatile,
        unclassified_attribute_changes=total - volatile,
        groups=groups,
    )


def _short_path(path: str, limit: int = 120) -> str:
    return path if len(path) <= limit else "…" + path[-limit:]


def _group_lines(groups: list[AttributeGroup]) -> list[str]:
    lines = [
        "| Tag | Attribute | Changes | Example |",
        "| --- | --- | ---: | --- |",
    ]
    for group in groups:
        example = ""
        if group.examples:
            first = group.examples[0]
            example = (
                f"`{_short_path(first['path'])}`: "
                f"`{first['old']}` → `{first['new']}`"
            )
        lines.append(
            f"| `{group.tag}` | `{group.attribute}` | {group.count} | {example} |"
        )
    return lines


def format_volatile_audit(audit: VolatileAudit) -> str:
    unclassified = [group for group in audit.groups if not group.volatile]
    volatile = [group for group in audit.groups if group.volatile]
    lines = [
        "# LiveBridge volatile attribute audit",
        "",
        "This report reviews the heuristic separation between generated/UI values "
        "and potential schema changes. It does not prove that an attribute has no "
        "function.",
        "",
        "## Summary",
        "",
        f"- Left elements: {audit.left['element_count']}",
        f"- Right elements: {audit.right['element_count']}",
        f"- Attribute changes: {audit.total_attribute_changes}",
        f"- Currently classified volatile: {audit.volatile_attribute_changes}",
        f"- Unclassified (review candidates): {audit.unclassified_attribute_changes}",
        "",
        "## Unclassified attribute changes",
        "",
    ]
    if unclassified:
        lines += _group_lines(unclassified)
    else:
        lines.append("None.")
    lines += ["", "## Classified volatile attribute changes", ""]
    if volatile:
        lines += _group_lines(volatile)
    else:
        lines.append("None.")
    lines += [
        "",
        "## Interpretation",
        "",
        "- A change that appears after a pure open/save without user edits is a "
        "candidate for volatile classification, but not proof.",
        "- Classification only affects comparison and reporting. LiveBridge "
        "preserves every attribute unless a documented rule changes it.",
        "- `OverwriteProtectionNumber` is mapped as version metadata, not "
        "discarded; `NextPointeeId` is preserved and never lowered.",
        "",
    ]
    return "\n".join(lines)


def format_volatile_audit_json(audit: VolatileAudit) -> str:
    return json.dumps(audit.as_dict(), indent=2, ensure_ascii=False) + "\n"
