"""Structural ALS comparator.

A plain text diff is not useful for Ableton files: element order, generated
ids and view state produce noise, while a single renamed container can move a
whole subtree.  This module compares *structural paths* (``tag[index]`` per
sibling) and reports:

* added and removed elements, including subtree size,
* possible renames (same parent, attributes and child shape),
* changed attributes and text values,
* changed nesting (added/removed containers with descendants),
* new device types and device parameter changes,
* reference and plugin-state changes,
* likely volatile differences (view state, generated ids) separately from
  potential schema changes.

The comparator is read-only and never edits either document.
"""

from __future__ import annotations

import difflib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable
from xml.etree.ElementTree import Element, ElementTree

from .als_reader import AlsDocument, read_als
from .inspector import PLUGIN_DEVICE_TAGS, VOLATILE_PATH_PARTS, VOLATILE_TAGS

REFERENCE_TAGS = {
    "FileRef",
    "SampleRef",
    "Path",
    "RelativePath",
    "Pointee",
    "PointeeId",
    "NextPointeeId",
    "OriginalFileRef",
    "LastPresetRef",
}

ID_ATTRIBUTES = {"Id", "LomId", "PointeeId"}

ROOT_VERSION_ATTRIBUTES = {
    "MajorVersion",
    "MinorVersion",
    "SchemaChangeCount",
    "Creator",
    "Revision",
}

# Attribute names whose values are generated per save.  Changes are reported,
# but classified as likely volatile rather than as a schema change.
GENERATED_ATTRIBUTES = {"Id", "LomId"}


@dataclass
class NodeRecord:
    path: str
    tag: str
    parent_path: str
    attributes: dict[str, str]
    text: str
    depth: int
    child_count: int
    descendant_count: int
    device_root_tag: str | None = None
    plugin_device: bool = False

    @property
    def parent_tag(self) -> str:
        if not self.parent_path:
            return ""
        return self.parent_path.rsplit("/", 1)[-1].split("[", 1)[0]

    @property
    def is_device_root(self) -> bool:
        return self.parent_tag == "Devices" and self.tag != "Devices"

    @property
    def is_container(self) -> bool:
        return self.child_count > 0

    @property
    def volatile(self) -> bool:
        if self.tag in VOLATILE_TAGS:
            return True
        for part in self.path.split("/"):
            tag = part.split("[", 1)[0]
            if tag in VOLATILE_PATH_PARTS or tag.startswith("ViewState"):
                return True
        return False

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "tag": self.tag,
            "parent": self.parent_path,
            "attributes": self.attributes,
            "text": self.text,
            "descendant_count": self.descendant_count,
            "volatile": self.volatile,
        }


@dataclass
class ComparisonReport:
    left: dict[str, Any]
    right: dict[str, Any]
    added: list[dict[str, Any]] = field(default_factory=list)
    removed: list[dict[str, Any]] = field(default_factory=list)
    renamed: list[dict[str, Any]] = field(default_factory=list)
    attribute_changes: list[dict[str, Any]] = field(default_factory=list)
    value_changes: list[dict[str, Any]] = field(default_factory=list)
    nesting_changes: list[dict[str, Any]] = field(default_factory=list)
    new_device_types: list[dict[str, Any]] = field(default_factory=list)
    device_parameter_changes: list[dict[str, Any]] = field(default_factory=list)
    reference_changes: list[dict[str, Any]] = field(default_factory=list)
    plugin_state_changes: list[dict[str, Any]] = field(default_factory=list)
    volatile_changes: list[dict[str, Any]] = field(default_factory=list)
    schema_changes: list[dict[str, Any]] = field(default_factory=list)

    @property
    def summary(self) -> dict[str, int]:
        return {
            "added_elements": len(self.added),
            "removed_elements": len(self.removed),
            "possible_renames": len(self.renamed),
            "attribute_changes": len(self.attribute_changes),
            "value_changes": len(self.value_changes),
            "nesting_changes": len(self.nesting_changes),
            "new_device_types": len(self.new_device_types),
            "device_parameter_changes": len(self.device_parameter_changes),
            "reference_changes": len(self.reference_changes),
            "plugin_state_changes": len(self.plugin_state_changes),
            "volatile_changes": len(self.volatile_changes),
            "schema_changes": len(self.schema_changes),
        }

    def as_dict(self) -> dict[str, Any]:
        return {
            "left": self.left,
            "right": self.right,
            "summary": self.summary,
            "added_elements": self.added,
            "removed_elements": self.removed,
            "possible_renames": self.renamed,
            "attribute_changes": self.attribute_changes,
            "value_changes": self.value_changes,
            "nesting_changes": self.nesting_changes,
            "new_device_types": self.new_device_types,
            "device_parameter_changes": self.device_parameter_changes,
            "reference_changes": self.reference_changes,
            "plugin_state_changes": self.plugin_state_changes,
            "volatile_changes": self.volatile_changes,
            "schema_changes": self.schema_changes,
        }


def _iter_elements(root: Element) -> Iterable[Element]:
    for element in root.iter():
        if isinstance(element.tag, str):
            yield element


def build_records(tree: ElementTree) -> dict[str, NodeRecord]:
    """Build path-indexed records for every element in document order."""
    root = tree.getroot()
    records: dict[str, NodeRecord] = {}

    def walk(
        element: Element,
        parent_path: str,
        index: int,
        depth: int,
        device_root: str | None,
    ) -> int:
        tag = str(element.tag)
        path = f"{parent_path}/{tag}[{index}]" if parent_path else f"{tag}[0]"
        own_device = device_root
        parent_tag = (
            parent_path.rsplit("/", 1)[-1].split("[", 1)[0] if parent_path else ""
        )
        if parent_tag == "Devices":
            own_device = tag
        plugin = bool(own_device in PLUGIN_DEVICE_TAGS)
        child_tags: list[Element] = []
        for child in element:
            if not isinstance(child.tag, str):
                continue
            child_tags.append(child)
        descendants = 0
        record = NodeRecord(
            path=path,
            tag=tag,
            parent_path=parent_path,
            attributes=dict(element.attrib),
            text=(element.text or "").strip(),
            depth=depth,
            child_count=len(child_tags),
            descendant_count=0,
            device_root_tag=own_device,
            plugin_device=plugin,
        )
        records[path] = record
        counters: Counter[str] = Counter()
        for child in child_tags:
            index = counters[child.tag]
            counters[child.tag] += 1
            descendants += 1 + walk(
                child, path, index, depth + 1, own_device
            )
        record.descendant_count = descendants
        return descendants

    walk(root, "", 0, 0, None)
    return records


def _volatile_change(record: NodeRecord, attribute: str | None = None) -> bool:
    if record.volatile:
        return True
    if attribute in GENERATED_ATTRIBUTES and record.tag not in ROOT_VERSION_ATTRIBUTES:
        return True
    if attribute in ID_ATTRIBUTES:
        return True
    return False


def _change_category(record: NodeRecord, attribute: str | None = None) -> str:
    if record.is_device_root:
        return "device"
    if record.plugin_device:
        return "plugin_state"
    if record.device_root_tag is not None:
        return "device_parameter"
    if record.tag in REFERENCE_TAGS:
        return "reference"
    if attribute in ROOT_VERSION_ATTRIBUTES:
        return "version_metadata"
    return "schema"


def _describe(record: NodeRecord) -> str:
    attrs = " ".join(f'{key}="{value}"' for key, value in record.attributes.items())
    return f"<{record.tag}{(' ' + attrs) if attrs else ''}>"


def _pair_renames(
    added: dict[str, NodeRecord],
    removed: dict[str, NodeRecord],
    records_left: dict[str, NodeRecord],
    records_right: dict[str, NodeRecord],
) -> tuple[list[dict[str, Any]], set[str], set[str]]:
    """Detect probable renames conservatively.

    A rename is only reported when exactly one removed and one added element
    share the same parent, attributes, text and direct child-tag multiset.
    This avoids the many false positives caused by empty ``<Value />`` nodes.
    """

    children_left: dict[str, list[str]] = defaultdict(list)
    children_right: dict[str, list[str]] = defaultdict(list)
    for record in records_left.values():
        children_left[record.parent_path].append(record.tag)
    for record in records_right.values():
        children_right[record.parent_path].append(record.tag)

    def fast_signature(record: NodeRecord, children: dict[str, list[str]]) -> tuple:
        return (
            record.parent_path,
            tuple(sorted(record.attributes.items())),
            record.text,
            tuple(sorted(children.get(record.path, []))),
        )

    removed_by_sig: dict[tuple, list[NodeRecord]] = defaultdict(list)
    added_by_sig: dict[tuple, list[NodeRecord]] = defaultdict(list)
    for record in removed.values():
        removed_by_sig[fast_signature(record, children_left)].append(record)
    for record in added.values():
        added_by_sig[fast_signature(record, children_right)].append(record)

    renames: list[dict[str, Any]] = []
    used_added: set[str] = set()
    used_removed: set[str] = set()
    for sig, old_records in removed_by_sig.items():
        new_records = added_by_sig.get(sig, [])
        if len(old_records) != 1 or len(new_records) != 1:
            continue
        old = old_records[0]
        new = new_records[0]
        if old.tag == new.tag:
            continue
        # Empty leaves are too ambiguous to call a rename.
        if not old.attributes and not old.child_count:
            continue
        renames.append(
            {
                "old_tag": old.tag,
                "new_tag": new.tag,
                "old_path": old.path,
                "new_path": new.path,
                "parent": old.parent_path,
                "attributes": old.attributes,
                "child_count": old.child_count,
                "volatile": old.volatile or new.volatile,
            }
        )
        used_added.add(new.path)
        used_removed.add(old.path)
    return renames, used_added, used_removed


def compare_trees(left: ElementTree, right: ElementTree) -> ComparisonReport:
    left_records = build_records(left)
    right_records = build_records(right)

    left_paths = set(left_records)
    right_paths = set(right_records)
    added_paths = right_paths - left_paths
    removed_paths = left_paths - right_paths
    added = {path: right_records[path] for path in added_paths}
    removed = {path: left_records[path] for path in removed_paths}

    renames, renamed_added, renamed_removed = _pair_renames(
        added, removed, left_records, right_records
    )
    for path in renamed_added:
        added.pop(path, None)
    for path in renamed_removed:
        removed.pop(path, None)

    report = ComparisonReport(
        left={
            "element_count": len(left_records),
            "root_attributes": dict(left.getroot().attrib),
        },
        right={
            "element_count": len(right_records),
            "root_attributes": dict(right.getroot().attrib),
        },
        renamed=renames,
    )

    def register(
        entry: dict[str, Any], category: str, *, container: bool = False
    ) -> None:
        if entry["volatile"]:
            report.volatile_changes.append(entry)
        else:
            report.schema_changes.append(entry)
        if category == "device":
            report.new_device_types.append(entry)
        elif category == "device_parameter":
            report.device_parameter_changes.append(entry)
        elif category == "plugin_state":
            report.plugin_state_changes.append(entry)
        elif category == "reference":
            report.reference_changes.append(entry)
        if container:
            report.nesting_changes.append(entry)

    for record in added.values():
        entry = {
            **record.as_dict(),
            "change": "added",
            "description": _describe(record),
            "category": _change_category(record),
        }
        entry["volatile"] = record.volatile
        report.added.append(entry)
        register(entry, entry["category"], container=record.is_container)

    for record in removed.values():
        entry = {
            **record.as_dict(),
            "change": "removed",
            "description": _describe(record),
            "category": _change_category(record),
        }
        entry["volatile"] = record.volatile
        report.removed.append(entry)
        register(entry, entry["category"], container=record.is_container)

    for path in left_paths & right_paths:
        old = left_records[path]
        new = right_records[path]
        for attribute in sorted(set(old.attributes) | set(new.attributes)):
            old_value = old.attributes.get(attribute)
            new_value = new.attributes.get(attribute)
            if old_value == new_value:
                continue
            entry = {
                "path": path,
                "tag": old.tag,
                "attribute": attribute,
                "old": old_value,
                "new": new_value,
                "change": "attribute_changed",
                "category": _change_category(old, attribute),
                "volatile": _volatile_change(old, attribute),
            }
            report.attribute_changes.append(entry)
            register(entry, "attribute")
        if old.text != new.text:
            entry = {
                "path": path,
                "tag": old.tag,
                "old": old.text,
                "new": new.text,
                "change": "text_changed",
                "category": _change_category(old),
                "volatile": _volatile_change(old),
            }
            report.value_changes.append(entry)
            register(entry, "value")

    # A child count change is also a nesting change even when the added or
    # removed children are leaves.
    for path in left_paths & right_paths:
        old = left_records[path]
        new = right_records[path]
        if old.child_count == new.child_count:
            continue
        entry = {
            "path": path,
            "tag": old.tag,
            "old_child_count": old.child_count,
            "new_child_count": new.child_count,
            "change": "child_count_changed",
            "category": _change_category(old),
            "volatile": old.volatile,
        }
        register(entry, "nesting", container=True)

    return report


def compare_documents(left: AlsDocument, right: AlsDocument) -> ComparisonReport:
    return compare_trees(left.tree, right.tree)


def compare_files(left_path: str | Path, right_path: str | Path) -> ComparisonReport:
    return compare_documents(read_als(left_path), read_als(right_path))


def _format_entry(entry: dict[str, Any]) -> str:
    if "old_tag" in entry and "new_tag" in entry:
        return (
            f"- possible rename: `<{entry['old_tag']}>` → "
            f"`<{entry['new_tag']}>` under `{entry['parent']}`"
        )
    path = entry.get("path", "")
    change = entry.get("change", "")
    if change == "attribute_changed":
        return (
            f"- `{path}` `{entry['attribute']}`: "
            f"`{entry['old']}` → `{entry['new']}`"
        )
    if change == "text_changed":
        return f"- `{path}` text: `{entry['old']}` → `{entry['new']}`"
    if change == "child_count_changed":
        return (
            f"- `{path}` children: {entry['old_child_count']} → "
            f"{entry['new_child_count']}"
        )
    if change in {"added", "removed"}:
        descendants = entry.get("descendant_count", 0)
        suffix = f" (+{descendants} descendants)" if descendants else ""
        return f"- {change}: `{entry['description']}` at `{path}`{suffix}"
    return f"- `{path}`"


def _section(title: str, entries: list[dict[str, Any]], limit: int = 80) -> list[str]:
    lines = [f"### {title}", ""]
    if not entries:
        return lines + ["None.", ""]
    for entry in entries[:limit]:
        lines.append(_format_entry(entry))
    if len(entries) > limit:
        lines.append(f"- … {len(entries) - limit} more (see JSON report)")
    return lines + [""]


def format_comparison_markdown(report: ComparisonReport) -> str:
    left = report.left
    right = report.right
    summary = report.summary
    lines = [
        "# LiveBridge structural comparison",
        "",
        "This report separates likely volatile differences from potential schema "
        "changes. Classification is heuristic; verify every rule against fixtures.",
        "",
        "## Files",
        "",
        f"- Left: {left['element_count']} elements, root attributes "
        f"`{left['root_attributes']}`",
        f"- Right: {right['element_count']} elements, root attributes "
        f"`{right['root_attributes']}`",
        "",
        "## Summary",
        "",
        "| Metric | Count |",
        "| --- | ---: |",
    ]
    for key, value in summary.items():
        lines.append(f"| {key} | {value} |")
    lines += [""]

    version_changes = [
        entry
        for entry in report.attribute_changes
        if entry.get("attribute") in ROOT_VERSION_ATTRIBUTES
        or entry.get("category") == "version_metadata"
    ]
    lines += _section("Version metadata", version_changes)

    lines += _section("Added elements", report.added)
    lines += _section("Removed elements", report.removed)
    lines += _section("Possible renames", report.renamed)
    lines += _section("Changed nesting", report.nesting_changes)
    lines += _section("New device types", report.new_device_types)
    lines += _section("Device parameter changes", report.device_parameter_changes)
    lines += _section("Reference changes", report.reference_changes)
    lines += _section("Plugin state changes", report.plugin_state_changes)
    lines += _section("Attribute changes", report.attribute_changes)
    lines += _section("Value changes", report.value_changes)
    lines += _section("Likely volatile differences", report.volatile_changes)
    lines += _section("Potential schema changes", report.schema_changes)

    lines += [
        "## Caveat",
        "",
        "A difference being absent from this report does not prove that the "
        "project is compatible. Only opening the converted file in the target "
        "Ableton version can establish compatibility.",
        "",
    ]
    return "\n".join(lines)


def canonical_xml(tree: ElementTree) -> list[str]:
    """Return a stable, indented XML representation for unified diffs."""
    import xml.etree.ElementTree as ET

    clone = ET.fromstring(ET.tostring(tree.getroot(), encoding="unicode"))
    ET.indent(clone, space="  ")
    return ET.tostring(clone, encoding="unicode").splitlines()


def unified_xml_diff(left: ElementTree, right: ElementTree, left_label: str, right_label: str) -> str:
    return "\n".join(
        difflib.unified_diff(
            canonical_xml(left),
            canonical_xml(right),
            fromfile=left_label,
            tofile=right_label,
            lineterm="",
            n=3,
        )
    )


def write_comparison_json(report: ComparisonReport, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report.as_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return destination
