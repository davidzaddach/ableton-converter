"""Classification of non-volatile structural residuals.

A residual is a difference between a converted project and the Live 12 target
fixture or template.  Some residuals are harmless serializer differences, some
are numeric rounding, and some are real parameter or opaque plugin state
changes.  This module never rewrites a document; it only labels residuals so
that reports do not present them as equivalent.

The classification is deliberately conservative: an opaque plugin payload is
reported as a plugin state change unless its decoded representation is
provably identical.  A small floating-point difference in a plugin parameter
is labelled as rounding only below a documented tolerance and with a note that
the musical impact is unverified.
"""

from __future__ import annotations

import json
import math
import plistlib
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable

from .comparator import ComparisonReport

# Plugin parameter values that differ by at most this amount are treated as
# serializer precision, not as a musical parameter change.  The real fixture
# residuals are 1.2e-5 and 1.8e-5.  The tolerance is intentionally far below
# any audible parameter step and never overrides a blocking rule.
ROUNDING_TOLERANCE = 1e-4

PLUGIN_PATH_PARTS = {
    "PluginDevice",
    "AuPluginDevice",
    "VstPluginDevice",
    "Vst3PluginDevice",
    "PluginDesc",
    "PluginFloatParameter",
    "PluginIntParameter",
    "PluginBoolParameter",
}

OPAQUE_STATE_TAGS = {"Blob", "Buffer"}


class ResidualClass(str, Enum):
    HARMLESS_SERIALIZATION = "harmless_serialization"
    ROUNDING = "rounding"
    REAL_PARAMETER_CHANGE = "real_parameter_change"
    PLUGIN_STATE_CHANGE = "plugin_state_change"
    UNKNOWN = "unknown"


@dataclass
class ResidualClassification:
    tag: str
    path: str
    change: str
    classification: ResidualClass
    confidence: str
    rationale: str
    old: str | None = None
    new: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "tag": self.tag,
            "path": self.path,
            "change": self.change,
            "classification": self.classification.value,
            "confidence": self.confidence,
            "rationale": self.rationale,
            "old": self.old,
            "new": self.new,
        }


@dataclass
class ResidualSummary:
    classifications: list[ResidualClassification] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        counts = {item.value: 0 for item in ResidualClass}
        for classification in self.classifications:
            counts[classification.classification.value] += 1
        return counts

    @property
    def unresolved(self) -> list[ResidualClassification]:
        return [
            item
            for item in self.classifications
            if item.classification
            in {
                ResidualClass.REAL_PARAMETER_CHANGE,
                ResidualClass.PLUGIN_STATE_CHANGE,
                ResidualClass.UNKNOWN,
            }
        ]

    def as_dict(self) -> dict[str, Any]:
        return {
            "counts": self.counts,
            "classifications": [item.as_dict() for item in self.classifications],
        }


def _short(value: Any, limit: int = 160) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "…"


def _hex_bytes(text: str | None) -> bytes | None:
    if not text:
        return None
    cleaned = re.sub(r"\s+", "", text)
    try:
        return bytes.fromhex(cleaned)
    except ValueError:
        return None


def _json_equivalent(old: str | None, new: str | None) -> bool | None:
    old_bytes = _hex_bytes(old)
    new_bytes = _hex_bytes(new)
    if old_bytes is None or new_bytes is None:
        return None
    try:
        old_json = json.loads(old_bytes.rstrip(b"\x00").decode("utf-8"))
        new_json = json.loads(new_bytes.rstrip(b"\x00").decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return old_json == new_json


def _plist_equivalent(old: str | None, new: str | None) -> bool | None:
    old_bytes = _hex_bytes(old)
    new_bytes = _hex_bytes(new)
    if old_bytes is None or new_bytes is None:
        return None
    try:
        old_plist = plistlib.loads(old_bytes)
        new_plist = plistlib.loads(new_bytes)
    except (plistlib.InvalidFileException, ValueError):
        return None
    return old_plist == new_plist


def _float_value(value: Any) -> float | None:
    if value is None:
        return None
    try:
        result = float(str(value))
    except (TypeError, ValueError):
        return None
    if math.isnan(result) or math.isinf(result):
        return None
    return result


def _is_plugin_path(path: str) -> bool:
    return any(part.split("[", 1)[0] in PLUGIN_PATH_PARTS for part in path.split("/"))


def _is_float_parameter(entry: dict[str, Any]) -> bool:
    if entry.get("change") != "attribute_changed":
        return False
    if entry.get("attribute") != "Value":
        return False
    path = str(entry.get("path", ""))
    return _is_plugin_path(path) or entry.get("tag") in {
        "Manual",
        "Max",
        "Min",
        "Value",
    }


def classify_residual(entry: dict[str, Any]) -> ResidualClassification:
    """Classify one non-volatile residual entry from a comparison report."""
    tag = str(entry.get("tag", ""))
    path = str(entry.get("path", ""))
    change = str(entry.get("change", ""))
    old = entry.get("old")
    new = entry.get("new")

    if tag == "Blob":
        equivalent = _json_equivalent(old, new)
        if equivalent:
            return ResidualClassification(
                tag,
                path,
                change,
                ResidualClass.HARMLESS_SERIALIZATION,
                "high",
                "Decoded JSON payloads are semantically equal; only number "
                "formatting differs.",
                _short(old),
                _short(new),
            )
        return ResidualClassification(
            tag,
            path,
            change,
            ResidualClass.PLUGIN_STATE_CHANGE,
            "medium",
            "Opaque Max for Live JSON payload changed; LiveBridge does not "
            "rewrite it.",
            _short(old),
            _short(new),
        )

    if tag == "Buffer":
        equivalent = _plist_equivalent(old, new)
        if equivalent:
            return ResidualClassification(
                tag,
                path,
                change,
                ResidualClass.HARMLESS_SERIALIZATION,
                "high",
                "Decoded plugin preset plist payloads are equal.",
                _short(old),
                _short(new),
            )
        return ResidualClassification(
            tag,
            path,
            change,
            ResidualClass.PLUGIN_STATE_CHANGE,
            "medium",
            "Opaque AU/VST preset payload differs; LiveBridge preserves the "
            "Live 13 payload and does not interpret it.",
            _short(old),
            _short(new),
        )

    if tag == "SamplesToAutoWarp":
        return ResidualClassification(
            tag,
            path,
            change,
            ResidualClass.REAL_PARAMETER_CHANGE,
            "high",
            "SamplesToAutoWarp changes audio warp behaviour and is preserved "
            "from the Live 13 source.",
            _short(old),
            _short(new),
        )

    if _is_float_parameter(entry):
        old_float = _float_value(old)
        new_float = _float_value(new)
        if old_float is not None and new_float is not None:
            difference = abs(old_float - new_float)
            if difference <= ROUNDING_TOLERANCE:
                return ResidualClassification(
                    tag,
                    path,
                    change,
                    ResidualClass.ROUNDING,
                    "medium",
                    f"Floating-point difference {difference:.3g} is below the "
                    f"{ROUNDING_TOLERANCE:g} tolerance; likely serializer "
                    "precision. Musical impact is unverified.",
                    _short(old),
                    _short(new),
                )
            return ResidualClassification(
                tag,
                path,
                change,
                ResidualClass.REAL_PARAMETER_CHANGE,
                "medium",
                f"Floating-point difference {difference:.3g} exceeds the "
                f"{ROUNDING_TOLERANCE:g} tolerance.",
                _short(old),
                _short(new),
            )

    if _is_plugin_path(path) or tag in OPAQUE_STATE_TAGS:
        return ResidualClassification(
            tag,
            path,
            change,
            ResidualClass.PLUGIN_STATE_CHANGE,
            "low",
            "Difference lies inside a plugin device subtree and cannot be "
            "interpreted safely.",
            _short(old),
            _short(new),
        )

    return ResidualClassification(
        tag,
        path,
        change,
        ResidualClass.UNKNOWN,
        "low",
        "No evidence-backed classification rule matches this residual.",
        _short(old),
        _short(new),
    )


def classify_comparison(report: ComparisonReport | None) -> ResidualSummary:
    if report is None:
        return ResidualSummary()
    return ResidualSummary(
        [classify_residual(entry) for entry in report.schema_changes]
    )


def format_residual_classification_markdown(summary: ResidualSummary) -> str:
    lines = [
        "## Residual classification",
        "",
        "| Class | Count |",
        "| --- | ---: |",
    ]
    for name, count in summary.counts.items():
        lines.append(f"| `{name}` | {count} |")
    lines.append("")
    if not summary.classifications:
        lines.append("No non-volatile residuals.")
        lines.append("")
        return "\n".join(lines)
    lines += [
        "| Tag | Class | Confidence | Rationale |",
        "| --- | --- | --- | --- |",
    ]
    for item in summary.classifications:
        lines.append(
            f"| `{item.tag}` | `{item.classification.value}` | "
            f"{item.confidence} | {item.rationale} |"
        )
    lines.append("")
    if summary.unresolved:
        lines.append(
            "Unresolved parameter or plugin-state residuals are preserved, "
            "not silently normalised. Verify them in the target Live version."
        )
        lines.append("")
    return "\n".join(lines)


def summarize_entries(entries: Iterable[dict[str, Any]]) -> ResidualSummary:
    return ResidualSummary([classify_residual(entry) for entry in entries])
