from __future__ import annotations

from livebridge.als_reader import read_als
from livebridge.cli import main
from livebridge.volatility import audit_volatility, format_volatile_audit

from .conftest import fixture

CONVERTED = "live13/02-midi_Live12.als"
RESAVED = "live13/02-midi_Live12neu Project/02-midi_Live12neu.als"
EMPTY_RESAVED = "live13/01-empty_Live12neu Project/01-empty_Live12neu.als"


def test_audit_separates_volatile_and_unclassified() -> None:
    left = read_als(fixture(CONVERTED))
    right = read_als(fixture(RESAVED))
    audit = audit_volatility(left.tree, right.tree)

    assert audit.total_attribute_changes == 115
    assert audit.volatile_attribute_changes == 111
    assert audit.unclassified_attribute_changes == 4
    unclassified = {group.tag for group in audit.groups if not group.volatile}
    assert unclassified == {"Pattern", "PatternLength", "Selection", "TakeId"}


def test_audit_empty_project_resave_is_fully_classified() -> None:
    left = read_als(fixture("live13/01-empty_Live12.als"))
    right = read_als(fixture(EMPTY_RESAVED))
    audit = audit_volatility(left.tree, right.tree)

    assert audit.total_attribute_changes == 85
    assert audit.unclassified_attribute_changes == 0


def test_audit_format_is_human_readable() -> None:
    left = read_als(fixture(CONVERTED))
    right = read_als(fixture(RESAVED))
    text = format_volatile_audit(audit_volatility(left.tree, right.tree))
    assert "# LiveBridge volatile attribute audit" in text
    assert "Unclassified (review candidates): 4" in text
    assert "`TakeId`" in text
    assert "never lowered" in text


def test_audit_volatile_cli(capsys) -> None:
    code = main(
        [
            "audit-volatile",
            str(fixture(CONVERTED)),
            str(fixture(RESAVED)),
        ]
    )
    assert code == 0
    output = capsys.readouterr().out
    assert "Unclassified (review candidates): 4" in output
