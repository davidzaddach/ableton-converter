"""Milestone 4 tests: residuals, template independence and real-project safety.

The tests use the real fixture pairs whenever they are available.  Synthetic
trees are only used to inject a feature into a real fixture tree so that the
strict-mode and content-preservation invariants can be exercised; no synthetic
ALS file is used to derive a conversion rule.
"""

from __future__ import annotations

import json
import plistlib
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from xml.etree.ElementTree import Element, ElementTree

import pytest

from livebridge.als_reader import read_als, sha256_file
from livebridge.als_writer import compress_als, serialize_als_xml
from livebridge.analyzer import analyze_document
from livebridge.cli import main
from livebridge.content import snapshot_document, verify_content
from livebridge.converter import (
    ConversionBlockedError,
    ConversionOptions,
    convert_document,
    convert_file,
)
from livebridge.diagnostics import default_report_base, report_paths
from livebridge.residuals import (
    ResidualClass,
    classify_comparison,
    classify_residual,
)
from livebridge.rules.base import RuleContext
from livebridge.rules.live13_to_live12 import (
    DEFAULT_TARGET_PROFILE,
    ChainSelectorLayoutRule,
    ClipTakeMetadataRule,
    ParameterRangeRestoreRule,
)

from .conftest import fixture


# ---------------------------------------------------------------------------
# helpers


def _tree_copy(source_name: str) -> tuple[ElementTree, ElementTree]:
    document = read_als(fixture(source_name))
    return document.tree, ElementTree(deepcopy(document.root))


def _write_mutated(
    tmp_path: Path,
    source_name: str,
    mutate,
    name: str = "project.als",
) -> Path:
    document = read_als(fixture(source_name))
    mutate(document.root)
    destination = tmp_path / name
    destination.write_bytes(
        compress_als(serialize_als_xml(ElementTree(document.root)))
    )
    return destination


def _context(source_name: str, template_name: str | None = None) -> RuleContext:
    document = read_als(fixture(source_name))
    template = (
        read_als(fixture(template_name)).tree
        if template_name is not None
        else None
    )
    return RuleContext(
        root=document.root,
        target=DEFAULT_TARGET_PROFILE,
        target_template=template,
    )


# ---------------------------------------------------------------------------
# 1. residual classification


def test_classify_float_rounding() -> None:
    classification = classify_residual(
        {
            "tag": "Manual",
            "path": "Ableton/LiveSet/Tracks/PluginDevice/PluginFloatParameter/ParameterValue/Manual",
            "change": "attribute_changed",
            "attribute": "Value",
            "old": "0.299987793",
            "new": "0.3000000119",
        }
    )
    assert classification.classification is ResidualClass.ROUNDING


def test_classify_blob_as_harmless_json_formatting() -> None:
    old = '{"live.text[4]": [0.0], "live.text[6]": [1]}'.encode() + b"\x00"
    new = '{"live.text[4]": [0.0], "live.text[6]": [1.0]}'.encode() + b"\x00"
    classification = classify_residual(
        {
            "tag": "Blob",
            "path": "Ableton/LiveSet/Tracks/MxDeviceAudioEffect/BlobSlot/Blob",
            "change": "text_changed",
            "old": old.hex(),
            "new": new.hex(),
        }
    )
    assert classification.classification is ResidualClass.HARMLESS_SERIALIZATION


def test_classify_samples_to_auto_warp_as_real_change() -> None:
    classification = classify_residual(
        {
            "tag": "SamplesToAutoWarp",
            "path": "Ableton/LiveSet/Tracks/AudioClip/SampleRef/SamplesToAutoWarp",
            "change": "attribute_changed",
            "attribute": "Value",
            "old": "0",
            "new": "1",
        }
    )
    assert classification.classification is ResidualClass.REAL_PARAMETER_CHANGE


def test_classify_opaque_au_preset_as_plugin_state() -> None:
    old = plistlib.dumps({"data": b"\x01\x02\x03", "name": "Untitled"})
    new = plistlib.dumps({"data": b"\x01\x02\x04", "name": "Untitled"})
    classification = classify_residual(
        {
            "tag": "Buffer",
            "path": "Ableton/LiveSet/Tracks/AuPluginDevice/AuPreset/Buffer",
            "change": "text_changed",
            "old": old.hex(),
            "new": new.hex(),
        }
    )
    assert classification.classification is ResidualClass.PLUGIN_STATE_CHANGE


@pytest.mark.parametrize(
    "project,expected",
    [
        (
            "05-plugins",
            {
                "harmless_serialization": 1,
                "rounding": 2,
                "real_parameter_change": 2,
                "plugin_state_change": 0,
                "unknown": 0,
            },
        ),
        (
            "06-automation",
            {
                "harmless_serialization": 0,
                "rounding": 0,
                "real_parameter_change": 0,
                "plugin_state_change": 1,
                "unknown": 0,
            },
        ),
    ],
)
def test_real_fixture_residuals_are_classified(
    project: str, expected: dict[str, int]
) -> None:
    result = convert_file(
        fixture(f"live13/{project}.als"),
        ConversionOptions(
            target_template=fixture(f"live12/{project}.als"), dry_run=True
        ),
    )
    summary = classify_comparison(result.residual)
    assert summary.counts == expected


# ---------------------------------------------------------------------------
# 2. template independence


def test_lb024_does_not_copy_take_ids_from_unrelated_template() -> None:
    context = _context("live13/05-plugins.als", "live12/04-devices.als")
    assert ClipTakeMetadataRule().assess(context).applicable == 0
    outcome = ClipTakeMetadataRule().apply(context)
    assert outcome.changes == 0


def test_lb024_requires_matching_clip_identity() -> None:
    source = read_als(fixture("live13/05-plugins.als"))
    template = read_als(fixture("live12/05-plugins.als"))
    template_clip = next(template.root.iter("AudioClip"))
    template_clip.find("Name").set("Value", "Different clip")

    context = RuleContext(
        root=source.root,
        target=DEFAULT_TARGET_PROFILE,
        target_template=template.tree,
    )
    assessment = ClipTakeMetadataRule().assess(context)
    assert assessment.applicable == 0
    assert any("does not correspond" in detail for detail in assessment.details)
    assert ClipTakeMetadataRule().apply(context).changes == 0


def test_lb024_still_restores_matching_project_template() -> None:
    context = _context("live13/07-arrangement.als", "live12/07-arrangement.als")
    assessment = ClipTakeMetadataRule().assess(context)
    assert assessment.applicable > 0
    assert ClipTakeMetadataRule().apply(context).changes == assessment.applicable


def test_conversion_without_template_succeeds_for_plugin_project() -> None:
    result = convert_file(
        fixture("live13/05-plugins.als"), ConversionOptions(dry_run=True)
    )
    assert result.ok
    assert result.residual is None
    assert result.content.ok


def test_generic_template_does_not_copy_per_clip_take_state() -> None:
    source = read_als(fixture("live13/05-plugins.als"))
    before = [
        clip.find("TakeId").attrib["Value"]
        for clip in source.root.iter("AudioClip")
    ]
    result = convert_file(
        fixture("live13/05-plugins.als"),
        ConversionOptions(
            target_template=fixture("live12/04-devices.als"), dry_run=True
        ),
    )
    assert result.ok
    assert result.content.ok
    take_outcome = next(
        outcome
        for outcome in result.outcomes
        if outcome.rule_id == "LB024"
    )
    assert take_outcome.changes == 0
    assert [
        clip.find("TakeId").attrib["Value"]
        for clip in source.root.iter("AudioClip")
    ] == before


def test_lb016_ignores_parameter_ranges_from_a_different_plugin() -> None:
    source = read_als(fixture("live13/06-automation.als"))
    template = read_als(fixture("live12/06-automation.als"))
    original_context = RuleContext(
        root=deepcopy(source.root),
        target=DEFAULT_TARGET_PROFILE,
        target_template=template.tree,
    )
    original_missing = len(ParameterRangeRestoreRule()._missing(original_context))
    assert original_missing > 0

    plugin_info = next(template.root.iter("Vst3PluginInfo"))
    plugin_info.find("Name").set("Value", "Different plugin")
    tampered_context = RuleContext(
        root=deepcopy(source.root),
        target=DEFAULT_TARGET_PROFILE,
        target_template=template.tree,
    )
    tampered_missing = len(ParameterRangeRestoreRule()._missing(tampered_context))
    assert tampered_missing < original_missing


# ---------------------------------------------------------------------------
# 3. strict mode blocks non-lossless features


def test_strict_blocks_non_empty_ara_archive() -> None:
    document = read_als(fixture("live13/03-audio.als"))
    archive = next(document.root.iter("AraArchive"))
    data = Element("AraData")
    data.set("Value", "1")
    archive.append(data)
    with pytest.raises(ConversionBlockedError, match="ARA"):
        convert_document(replace(document), ConversionOptions(dry_run=True))


def test_strict_blocks_melodyne_clip_ara_metadata() -> None:
    document = read_als(fixture("live13/03-audio.als"))
    clip = next(document.root.iter("AudioClip"))
    clip.find("AraPluginName").set("Value", "Melodyne")
    clip.find("AraPluginId").set("Value", "com.celemony.melodyne")
    clip.find("AraArchive").append(Element("AraData"))
    with pytest.raises(ConversionBlockedError, match="ARA"):
        convert_document(replace(document), ConversionOptions(dry_run=True))


def test_strict_blocks_non_default_macros_above_16() -> None:
    document = read_als(fixture("live13/04-devices.als"))
    device = next(document.root.iter("DrumGroupDevice"))
    device.find("MacroDefaults.16").set("Value", "0")
    with pytest.raises(ConversionBlockedError, match="LB020"):
        convert_document(replace(document), ConversionOptions(dry_run=True))


def test_strict_blocks_non_default_macro_mapping_curve() -> None:
    document = read_als(fixture("live13/05-plugins.als"))
    curve = next(document.root.iter("PowerMacroMappingCurve"))
    curve.find("OutMin").set("Value", "0.5")
    with pytest.raises(ConversionBlockedError, match="LB021"):
        convert_document(replace(document), ConversionOptions(dry_run=True))


def test_strict_blocks_unhandled_chain_selector_children() -> None:
    document = read_als(fixture("live13/04-devices.als"))
    selector = next(
        selector
        for selector in document.root.iter("ChainSelector")
        if selector.find("Timeable") is not None
    )
    selector.find("Timeable").append(Element("UnknownTimeableChild"))
    context = RuleContext(
        root=document.root, target=DEFAULT_TARGET_PROFILE, mode="strict"
    )
    assert ChainSelectorLayoutRule().assess(context).blocking
    with pytest.raises(ConversionBlockedError, match="LB022"):
        convert_document(replace(document), ConversionOptions(dry_run=True))


# ---------------------------------------------------------------------------
# 4. content preservation for the high-risk feature areas


def test_take_lanes_and_comping_are_snapshotted_and_protected() -> None:
    source = read_als(fixture("live13/07-arrangement.als"))
    snapshot = snapshot_document(source.tree)
    assert any(
        clip["kind"] == "take_lane" for clip in snapshot.arrangement_clips
    )

    _, converted = _tree_copy("live13/07-arrangement.als")
    lane = next(converted.getroot().iter("TakeLane"))
    clip = next(lane.iter("AudioClip"))
    clip.find("CurrentStart").set("Value", "999")
    verification = verify_content(source.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "arrangement"
        for difference in verification.differences
    )


def test_take_lanes_survive_conversion() -> None:
    result = convert_file(
        fixture("live13/07-arrangement.als"),
        ConversionOptions(
            target_template=fixture("live12/07-arrangement.als"), dry_run=True
        ),
    )
    assert result.content.ok
    source_lanes = [
        clip
        for clip in result.content.source.arrangement_clips
        if clip["kind"] == "take_lane"
    ]
    converted_lanes = [
        clip
        for clip in result.content.converted.arrangement_clips
        if clip["kind"] == "take_lane"
    ]
    assert source_lanes
    assert converted_lanes == source_lanes


def test_sidechain_routing_is_part_of_device_state() -> None:
    source = read_als(fixture("live13/04-devices.als"))
    _, converted = _tree_copy("live13/04-devices.als")
    sidechain = next(converted.getroot().iter("SideChain"))
    sidechain.find("DryWet/Manual").set("Value", "0")
    verification = verify_content(source.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "devices" for difference in verification.differences
    )


@pytest.mark.parametrize("project", ["05-plugins", "06-automation"])
def test_vst3_and_au_state_is_preserved(project: str) -> None:
    result = convert_file(
        fixture(f"live13/{project}.als"),
        ConversionOptions(
            target_template=fixture(f"live12/{project}.als"), dry_run=True
        ),
    )
    assert result.content.ok

    source_plugins = {
        key: value
        for key, value in result.content.source.devices.items()
        if value["kind"] == "plugin"
    }
    converted_plugins = {
        key: value
        for key, value in result.content.converted.devices.items()
        if value["kind"] == "plugin"
    }
    assert source_plugins
    assert {
        key: value["state_sha256"] for key, value in source_plugins.items()
    } == {
        key: value["state_sha256"] for key, value in converted_plugins.items()
    }


def test_opaque_plugin_payload_change_is_detected() -> None:
    source = read_als(fixture("live13/06-automation.als"))
    _, converted = _tree_copy("live13/06-automation.als")
    buffer = next(converted.getroot().iter("AuPreset")).find("Buffer")
    buffer.text = (buffer.text or "") + "00"
    verification = verify_content(source.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "devices" for difference in verification.differences
    )


def test_relative_sample_paths_are_preserved_and_detected() -> None:
    source = read_als(fixture("live13/03-audio.als"))
    relative_paths = [
        element.attrib.get("Value")
        for element in source.root.iter("RelativePath")
        if element.attrib.get("Value")
    ]
    assert any(
        value.startswith("../Samples/") for value in relative_paths
    )

    result = convert_file(
        fixture("live13/03-audio.als"),
        ConversionOptions(
            target_template=fixture("live12/03-audio.als"), dry_run=True
        ),
    )
    assert result.content.ok
    assert result.content.converted.sample_references == (
        result.content.source.sample_references
    )

    _, converted = _tree_copy("live13/03-audio.als")
    reference = next(converted.getroot().iter("FileRef"))
    reference.find("RelativePath").set("Value", "../Samples/missing.wav")
    verification = verify_content(source.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "references"
        for difference in verification.differences
    )


def test_missing_external_reference_is_reported() -> None:
    document = read_als(fixture("live13/03-audio.als"))
    reference = next(document.root.iter("FileRef"))
    reference.find("Path").set("Value", "/nonexistent/livebridge/missing.wav")
    reference.find("RelativePath").set(
        "Value", "../Samples/livebridge-missing.wav"
    )
    analysis = analyze_document(document, DEFAULT_TARGET_PROFILE)
    assert analysis.features["missing_sample_count"] >= 1
    assert any(issue.category == "reference" for issue in analysis.issues)


def test_automation_breakpoints_are_protected() -> None:
    source = read_als(fixture("live13/06-automation.als"))
    _, converted = _tree_copy("live13/06-automation.als")
    event = next(converted.getroot().iter("BoolEvent"))
    event.set("Value", "false" if event.attrib.get("Value") == "true" else "true")
    verification = verify_content(source.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "automation"
        for difference in verification.differences
    )


def test_warp_markers_are_protected() -> None:
    source = read_als(fixture("live13/03-audio.als"))
    _, converted = _tree_copy("live13/03-audio.als")
    marker = next(converted.getroot().iter("WarpMarker"))
    marker.set("BeatTime", "123.456")
    verification = verify_content(source.tree, converted)
    assert not verification.ok
    assert any(
        difference.category in {"arrangement", "clips"}
        for difference in verification.differences
    )


# ---------------------------------------------------------------------------
# 5. dry-run workflow


def _copy_source(tmp_path: Path, project: str) -> Path:
    destination = tmp_path / f"{project}.als"
    destination.write_bytes(fixture(f"live13/{project}.als").read_bytes())
    return destination


def test_report_paths_keep_the_full_report_base_name() -> None:
    json_path, markdown_path = report_paths(
        Path("/tmp/project.livebridge-report")
    )
    assert json_path == Path("/tmp/project.livebridge-report.json")
    assert markdown_path == Path("/tmp/project.livebridge-report.md")

    json_path, markdown_path = report_paths(Path("/tmp/report.json"))
    assert json_path == Path("/tmp/report.json")
    assert markdown_path == Path("/tmp/report.md")

    json_path, markdown_path = report_paths(Path("/tmp/report.md"))
    assert json_path == Path("/tmp/report.json")
    assert markdown_path == Path("/tmp/report.md")


def test_dry_run_writes_report_next_to_source_and_no_project(
    tmp_path: Path,
) -> None:
    source = _copy_source(tmp_path, "05-plugins")
    before = sha256_file(source)
    template = fixture("live12/05-plugins.als")

    assert main(
        ["dry-run", str(source), "--target-template", str(template)]
    ) == 0

    report_base = default_report_base(source)
    json_path, markdown_path = report_paths(report_base)
    assert json_path == tmp_path / "05-plugins.livebridge-report.json"
    assert markdown_path == tmp_path / "05-plugins.livebridge-report.md"
    assert json_path.exists()
    assert markdown_path.exists()
    assert not (tmp_path / "05-plugins_Live12.als").exists()
    assert sha256_file(source) == before

    payload = json.loads(json_path.read_text())
    assert payload["verdict"] == "STRICT READY"
    assert payload["ok"] is True
    assert payload["residual_classification"]["counts"]["rounding"] == 2
    assert payload["residual_classification"]["counts"][
        "real_parameter_change"
    ] == 2


def test_dry_run_reports_blocked_project_without_writing_als(
    tmp_path: Path,
) -> None:
    def mutate(root: Element) -> None:
        root.find(".//MacroMappingMode").set("Value", "1")

    source = _write_mutated(tmp_path, "live13/02-midi.als", mutate)
    before = sha256_file(source)
    report = tmp_path / "blocked"

    assert main(
        [
            "dry-run",
            str(source),
            "--target-template",
            str(fixture("live12/02-midi.als")),
            "--report",
            str(report),
        ]
    ) == 2

    json_path, _ = report_paths(report)
    assert json_path.exists()
    payload = json.loads(json_path.read_text())
    assert payload["verdict"] == "BLOCKED"
    assert payload["ok"] is False
    assert any(
        "LB005" in (issue.get("rule_id") or "")
        for issue in payload["analysis"]["issues"]
    )
    assert not (tmp_path / "project_Live12.als").exists()
    assert sha256_file(source) == before


def test_dry_run_can_skip_report_files(tmp_path: Path, capsys) -> None:
    source = _copy_source(tmp_path, "01-empty")
    code = main(
        [
            "dry-run",
            str(source),
            "--target-template",
            str(fixture("live12/01-empty.als")),
            "--no-report",
        ]
    )
    assert code == 0
    json_path, markdown_path = report_paths(default_report_base(source))
    assert not json_path.exists()
    assert not markdown_path.exists()
    assert "LiveBridge dry-run incompatibility report" in capsys.readouterr().out
