from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from xml.etree.ElementTree import ElementTree

import pytest

from livebridge.als_reader import read_als, sha256_file
from livebridge.als_writer import AlsWriteError
from livebridge.converter import (
    ConversionBlockedError,
    ConversionOptions,
    ConversionValidationError,
    convert_document,
    convert_file,
)
from livebridge.rules.base import RuleContext
from livebridge.rules.live13_to_live12 import (
    DEFAULT_TARGET_PROFILE,
    ParameterRangeRestoreRule,
)

from .conftest import fixture

PAIRS = [
    ("live13/01-empty.als", "live12/01-empty.als"),
    ("live13/02-midi.als", "live12/02-midi.als"),
]


def test_fixture_versions() -> None:
    source = read_als(fixture("live13/01-empty.als"))
    target = read_als(fixture("live12/01-empty.als"))
    assert source.version.family == 13
    assert source.version.is_beta
    assert target.version.family == 12
    assert target.version.minor_version == "12.0_12402"


@pytest.mark.parametrize("source_name,target_name", PAIRS)
def test_conversion_matches_target_structure(
    source_name: str, target_name: str, tmp_path: Path
) -> None:
    source = fixture(source_name)
    target = fixture(target_name)
    output = tmp_path / "converted.als"
    before = sha256_file(source)

    result = convert_file(
        source,
        ConversionOptions(
            target_template=target,
            output=output,
            compare_to_template=True,
        ),
    )

    assert result.ok
    assert result.written
    assert result.output_path == output
    assert output.exists()
    assert sha256_file(source) == before
    assert result.source["unchanged"]
    assert result.residual is not None
    summary = result.residual.summary
    assert summary["added_elements"] == 0
    assert summary["removed_elements"] == 0
    assert summary["nesting_changes"] == 0
    assert summary["schema_changes"] == 0
    assert result.validation.ok


def test_source_is_never_overwritten(tmp_path: Path) -> None:
    source = fixture("live13/01-empty.als")
    target = fixture("live12/01-empty.als")
    before = sha256_file(source)
    with pytest.raises(AlsWriteError, match="input file"):
        convert_file(
            source,
            ConversionOptions(
                target_template=target,
                output=source,
                overwrite=True,
            ),
        )
    assert sha256_file(source) == before


def test_existing_output_is_not_overwritten(tmp_path: Path) -> None:
    source = fixture("live13/01-empty.als")
    target = fixture("live12/01-empty.als")
    output = tmp_path / "converted.als"
    output.write_bytes(b"keep me")
    with pytest.raises(Exception, match="already exists"):
        convert_file(
            source,
            ConversionOptions(target_template=target, output=output),
        )
    assert output.read_bytes() == b"keep me"


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    source = fixture("live13/01-empty.als")
    target = fixture("live12/01-empty.als")
    result = convert_file(
        source,
        ConversionOptions(target_template=target, dry_run=True),
    )
    assert result.ok
    assert not result.written
    assert result.output_path is None


def test_conversion_without_template_is_validated() -> None:
    source = fixture("live13/01-empty.als")
    result = convert_file(source, ConversionOptions(dry_run=True))
    assert result.ok
    assert result.residual is None
    assert any(
        issue.category == "metadata" and issue.severity == "warning"
        for issue in result.analysis.issues
    )


def test_strict_mode_blocks_non_default_macro_mapping() -> None:
    source = read_als(fixture("live13/02-midi.als"))
    root = source.tree.getroot()
    macro = root.find(".//MacroMappingMode")
    assert macro is not None
    macro.set("Value", "1")
    modified = replace(source, tree=ElementTree(root))

    with pytest.raises(ConversionBlockedError, match="MacroMappingMode"):
        convert_document(modified, ConversionOptions(dry_run=True))


def test_best_effort_preserves_blocking_data() -> None:
    source = read_als(fixture("live13/02-midi.als"))
    root = source.tree.getroot()
    macro = root.find(".//MacroMappingMode")
    assert macro is not None
    macro.set("Value", "1")
    modified = replace(source, tree=ElementTree(root))

    result = convert_document(
        modified, ConversionOptions(mode="best-effort", dry_run=True)
    )
    assert result.ok
    assert any(
        issue.category == "lossy" for issue in result.analysis.issues
    )
    assert result.validation.ok
    assert any("MacroMappingMode" in warning for warning in result.validation.warnings)


def test_lossy_mode_removes_blocking_data() -> None:
    source = read_als(fixture("live13/02-midi.als"))
    root = source.tree.getroot()
    macro = root.find(".//MacroMappingMode")
    assert macro is not None
    macro.set("Value", "1")
    modified = replace(source, tree=ElementTree(root))

    result = convert_document(
        modified, ConversionOptions(mode="lossy", dry_run=True)
    )
    assert result.ok
    assert result.validation.ok


def test_content_difference_blocks_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    source = fixture("live13/02-midi.als")
    target = fixture("live12/02-midi.als")
    output = tmp_path / "converted.als"

    def fake_verify_content(source_tree, converted_tree):
        return SimpleNamespace(
            ok=False,
            differences=[
                SimpleNamespace(
                    key="MidiTrack:12/scene[0]",
                    message="notes[0].velocity changed",
                )
            ],
        )

    monkeypatch.setattr(
        "livebridge.converter.verify_content", fake_verify_content
    )
    with pytest.raises(ConversionValidationError, match="content"):
        convert_file(
            source,
            ConversionOptions(target_template=target, output=output),
        )
    assert not output.exists()


def test_parameter_range_rule_uses_template() -> None:
    source = read_als(fixture("live13/02-midi.als"))
    target = read_als(fixture("live12/02-midi.als"))
    context = RuleContext(
        root=source.tree.getroot(),
        target=DEFAULT_TARGET_PROFILE,
        mode="strict",
        target_template=target.tree,
    )
    rule = ParameterRangeRestoreRule()
    assessment = rule.assess(context)
    assert assessment.applicable > 0
    outcome = rule.apply(context)
    assert outcome.changes == assessment.applicable
    assert len(list(source.tree.getroot().iter("MidiControllerRange"))) == len(
        list(target.tree.getroot().iter("MidiControllerRange"))
    )


MILESTONE3_PAIRS = [
    ("live13/03-audio.als", "live12/03-audio.als", set()),
    ("live13/04-devices.als", "live12/04-devices.als", set()),
    ("live13/05-plugins.als", "live12/05-plugins.als", {"SamplesToAutoWarp", "Manual", "Blob"}),
    ("live13/06-automation.als", "live12/06-automation.als", {"Buffer"}),
    ("live13/07-arrangement.als", "live12/07-arrangement.als", set()),
]


@pytest.mark.parametrize("source_name,target_name,allowed_tags", MILESTONE3_PAIRS)
def test_milestone3_conversions_only_leave_documented_residuals(
    source_name: str,
    target_name: str,
    allowed_tags: set[str],
    tmp_path: Path,
) -> None:
    """Structural residuals are limited to plugin/sample state we cannot map."""
    source = fixture(source_name)
    target = fixture(target_name)
    output = tmp_path / "converted.als"
    before = sha256_file(source)

    result = convert_file(
        source,
        ConversionOptions(
            target_template=target,
            output=output,
            compare_to_template=True,
        ),
    )

    assert result.ok
    assert result.written
    assert sha256_file(source) == before
    assert result.residual is not None
    summary = result.residual.summary
    assert summary["added_elements"] == 0
    assert summary["removed_elements"] == 0
    assert summary["nesting_changes"] == 0
    residual_tags = {change["tag"] for change in result.residual.schema_changes}
    assert residual_tags <= allowed_tags

