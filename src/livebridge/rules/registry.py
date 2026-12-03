"""Conversion rule registry.

Rules are grouped by a ``(source_family, target_family)`` pair.  Only the
13 -> 12 direction is implemented because that is the direction covered by the
supplied fixtures.  Unknown pairs fail loudly instead of falling back to
guessed transformations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .base import ConversionRule
from .live13_to_live12 import RULES as LIVE13_TO_LIVE12_RULES


class UnsupportedConversionError(ValueError):
    """No evidence-backed rule set exists for the requested direction."""


@dataclass(frozen=True)
class RuleSet:
    source_family: int
    target_family: int
    rules: tuple[ConversionRule, ...]

    def by_id(self, rule_id: str) -> ConversionRule:
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        raise KeyError(f"Unknown rule id: {rule_id}")

    def metadata(self) -> list[dict[str, object]]:
        return [rule.metadata() for rule in self.rules]


_RULE_SETS: dict[tuple[int, int], RuleSet] = {
    (13, 12): RuleSet(13, 12, LIVE13_TO_LIVE12_RULES),
}


def get_rule_set(source_family: int | None, target_family: int = 12) -> RuleSet:
    if source_family is None:
        raise UnsupportedConversionError(
            "Could not determine the source Live version; refusing to guess"
        )
    try:
        return _RULE_SETS[(source_family, target_family)]
    except KeyError as exc:
        supported = ", ".join(
            f"{source}->{target}" for source, target in sorted(_RULE_SETS)
        )
        raise UnsupportedConversionError(
            f"No rule set for Live {source_family} -> Live {target_family}. "
            f"Supported directions: {supported}"
        ) from exc


def supported_directions() -> Iterable[tuple[int, int]]:
    return tuple(sorted(_RULE_SETS))


def all_rules() -> tuple[ConversionRule, ...]:
    return LIVE13_TO_LIVE12_RULES
