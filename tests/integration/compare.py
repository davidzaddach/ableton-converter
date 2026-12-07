"""Semantic comparison of two LiveMCP snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

IGNORED_KEYS = frozenset(
    {
        "color",
        "color_index",
        "is_playing",
        "is_recording",
        "is_triggered",
        "current_song_time",
        "is_modified",
        "current_cpu_load",
        "display_value",
        "available_input_routing_types",
        "available_output_routing_types",
        "cpu_load",
    }
)

MISSING = "<missing>"


@dataclass(frozen=True)
class Difference:
    path: str
    reference: Any
    converted: Any
    category: str

    @property
    def message(self) -> str:
        return (
            f"{self.path}: reference={self.reference!r} "
            f"converted={self.converted!r}"
        )


def compare_snapshots(
    reference: dict[str, Any],
    converted: dict[str, Any],
    *,
    tolerance: float = 1e-4,
) -> list[Difference]:
    differences: list[Difference] = []
    _compare(reference, converted, path="", tolerance=tolerance, out=differences)
    return differences


def _compare(
    reference: Any,
    converted: Any,
    *,
    path: str,
    tolerance: float,
    out: list[Difference],
) -> None:
    if isinstance(reference, dict) and isinstance(converted, dict):
        keys = sorted(set(reference) | set(converted))
        for key in keys:
            if key in IGNORED_KEYS or key == "coverage":
                continue
            child = f"{path}.{key}" if path else key
            if key not in reference:
                out.append(Difference(child, MISSING, converted[key], _category(child)))
            elif key not in converted:
                out.append(Difference(child, reference[key], MISSING, _category(child)))
            else:
                _compare(
                    reference[key],
                    converted[key],
                    path=child,
                    tolerance=tolerance,
                    out=out,
                )
        return

    if isinstance(reference, list) and isinstance(converted, list):
        if len(reference) != len(converted):
            child = f"{path}.length" if path else "length"
            out.append(
                Difference(child, len(reference), len(converted), _category(child))
            )
        for index in range(min(len(reference), len(converted))):
            child = f"{path}[{index}]"
            _compare(
                reference[index],
                converted[index],
                path=child,
                tolerance=tolerance,
                out=out,
            )
        return

    if isinstance(reference, bool) or isinstance(converted, bool):
        if reference is not converted:
            out.append(Difference(path, reference, converted, _category(path)))
        return

    if _is_number(reference) and _is_number(converted):
        if abs(float(reference) - float(converted)) > tolerance:
            out.append(Difference(path, reference, converted, _category(path)))
        return

    if reference != converted:
        out.append(Difference(path, reference, converted, _category(path)))


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _category(path: str) -> str:
    if "parameters[" in path:
        return "parameter"
    return "structural"
