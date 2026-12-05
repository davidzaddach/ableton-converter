"""Regression tests for the Milestone 3 conversion rules.

Every rule below was derived from the real Live 13/Live 12 fixture pairs
03-audio .. 07-arrangement.  Tests skip cleanly when those fixtures are not
available.
"""

from __future__ import annotations

from xml.etree.ElementTree import ElementTree

from livebridge.als_reader import read_als
from livebridge.rules.base import Risk, RuleContext
from livebridge.rules.live13_to_live12 import (
    DEFAULT_TARGET_PROFILE,
    AudioClipAraCloneIdRule,
    AudioClipAraMetadataRule,
    ChainSelectorLayoutRule,
    ClipTakeMetadataRule,
    NoteDispatchSettingsRule,
    PowerMacroMappingCurveRule,
    RackMacroLayoutRule,
    SampleDefaultChannelCountRule,
)

from .conftest import fixture


def make_context(
    source: str, template: str | None = None, mode: str = "strict"
) -> RuleContext:
    document = read_als(fixture(source))
    template_tree: ElementTree | None = None
    if template is not None:
        template_tree = read_als(fixture(template)).tree
    return RuleContext(
        root=document.root,
        target=DEFAULT_TARGET_PROFILE,
        mode=mode,
        target_template=template_tree,
    )


def test_lb017_removes_empty_ara_metadata() -> None:
    context = make_context("live13/03-audio.als")
    assert list(context.root.iter("AraPluginId"))
    assessment = AudioClipAraMetadataRule().assess(context)
    assert not assessment.blocking
    assert assessment.effective_risk is Risk.SAFE

    outcome = AudioClipAraMetadataRule().apply(context)
    assert outcome.changes > 0
    assert not list(context.root.iter("AraPluginId"))
    assert not list(context.root.iter("AraPluginName"))
    assert not list(context.root.iter("AraArchive"))


def test_lb017_preserves_and_blocks_non_empty_ara_metadata() -> None:
    document = read_als(fixture("live13/03-audio.als"))
    clip = next(document.root.iter("AudioClip"))
    clip.find("AraPluginName").set("Value", "Melodyne")
    context = RuleContext(
        root=document.root,
        target=DEFAULT_TARGET_PROFILE,
    )

    assessment = AudioClipAraMetadataRule().assess(context)
    assert assessment.blocking
    assert assessment.effective_risk is Risk.LOSSY


def test_lb018_removes_default_channel_count() -> None:
    context = make_context("live13/03-audio.als")
    assert list(context.root.iter("DefaultChannelCount"))
    outcome = SampleDefaultChannelCountRule().apply(context)
    assert outcome.changes > 0
    assert not list(context.root.iter("DefaultChannelCount"))


def test_lb019_removes_only_the_sentinel_clone_id() -> None:
    context = make_context("live13/03-audio.als")
    outcome = AudioClipAraCloneIdRule().apply(context)
    assert outcome.changes > 0
    assert not any(
        "AraCloneSrcPersistentId" in clip.attrib
        for clip in context.root.iter("AudioClip")
    )

    document = read_als(fixture("live13/03-audio.als"))
    clip = next(document.root.iter("AudioClip"))
    clip.set("AraCloneSrcPersistentId", "42")
    context = RuleContext(root=document.root, target=DEFAULT_TARGET_PROFILE)
    assessment = AudioClipAraCloneIdRule().assess(context)
    assert assessment.blocking
    outcome = AudioClipAraCloneIdRule().apply(context)
    assert clip.attrib["AraCloneSrcPersistentId"] == "42"
    assert "non-sentinel ARA clone references" in outcome.lossy_features


def test_lb020_converts_rack_macro_layout() -> None:
    context = make_context("live13/04-devices.als")
    outcome = RackMacroLayoutRule().apply(context)
    assert outcome.changes > 0

    assert not [
        container
        for container in context.root.iter("MacroControls")
        if any(child.tag.startswith("MacroControls.") for child in container)
    ]
    for device in context.root.iter():
        if device.tag not in {"DrumGroupDevice", "InstrumentGroupDevice"}:
            continue
        assert device.find("MacroControls.16") is None
        assert device.find("MacroControls.15") is not None
        assert device.find("ExcludeMacroFromSnapshots.16") is None
        flags = [
            child
            for child in device
            if child.tag.startswith("ForceDisplayGenericValue.")
        ]
        assert len(flags) == 16
        assert {flag.attrib["Value"] for flag in flags} == {"false"}


def test_lb020_blocks_non_default_extra_macros() -> None:
    document = read_als(fixture("live13/04-devices.als"))
    device = next(document.root.iter("DrumGroupDevice"))
    device.find("MacroDefaults.16").set("Value", "0")
    context = RuleContext(root=document.root, target=DEFAULT_TARGET_PROFILE)

    assessment = RackMacroLayoutRule().assess(context)
    assert assessment.blocking
    assert assessment.effective_risk is Risk.LOSSY


def test_lb022_flattens_chain_selector() -> None:
    context = make_context("live13/04-devices.als")
    outcome = ChainSelectorLayoutRule().apply(context)
    assert outcome.changes > 0
    selectors = list(context.root.iter("ChainSelector"))
    assert selectors
    for selector in selectors:
        assert selector.find("Timeable") is None
        assert selector.find("RelativePosition") is None
        assert selector.find("MidiControllerRange") is not None
    assert list(context.root.iter("ChainSelectorRelativePosition"))


def test_lb023_removes_default_note_dispatch_settings() -> None:
    context = make_context("live13/04-devices.als")
    assert list(context.root.iter("NoteDispatchSettings"))
    outcome = NoteDispatchSettingsRule().apply(context)
    assert outcome.changes == 1
    assert not list(context.root.iter("NoteDispatchSettings"))

    document = read_als(fixture("live13/04-devices.als"))
    enabled = next(document.root.iter("NoteDispatchSettings")).find(
        "RoundRobinEnabled"
    )
    enabled.find("Manual").set("Value", "true")
    context = RuleContext(root=document.root, target=DEFAULT_TARGET_PROFILE)
    assessment = NoteDispatchSettingsRule().assess(context)
    assert assessment.blocking
    NoteDispatchSettingsRule().apply(context)
    assert list(context.root.iter("NoteDispatchSettings"))


def test_lb021_converts_default_macro_mapping_curve() -> None:
    context = make_context("live13/05-plugins.als")
    assert list(context.root.iter("PowerMacroMappingCurve"))
    outcome = PowerMacroMappingCurveRule().apply(context)
    assert outcome.changes > 0
    assert not list(context.root.iter("PowerMacroMappingCurve"))
    ranges = list(context.root.iter("PowerMacroMappingRange"))
    assert len(ranges) == 3
    for mapping in ranges:
        assert mapping.find("Min").attrib["Value"] == "64"
        assert mapping.find("Max").attrib["Value"] == "127"


def test_lb021_blocks_non_default_curve() -> None:
    document = read_als(fixture("live13/05-plugins.als"))
    curve = next(document.root.iter("PowerMacroMappingCurve"))
    curve.find("OutMin").set("Value", "0.5")
    context = RuleContext(root=document.root, target=DEFAULT_TARGET_PROFILE)
    assessment = PowerMacroMappingCurveRule().assess(context)
    assert assessment.blocking
    assert assessment.effective_risk is Risk.LOSSY


def test_lb024_restores_take_id_from_template() -> None:
    context = make_context(
        "live13/05-plugins.als", template="live12/05-plugins.als"
    )
    source_values = [
        clip.find("TakeId").attrib["Value"]
        for clip in context.root.iter("AudioClip")
    ]
    assert source_values[0] == "0"

    outcome = ClipTakeMetadataRule().apply(context)
    assert outcome.changes > 0
    clip = next(context.root.iter("AudioClip"))
    template_document = read_als(fixture("live12/05-plugins.als"))
    template_clip = next(template_document.root.iter("AudioClip"))
    assert clip.find("TakeId").attrib["Value"] == template_clip.find(
        "TakeId"
    ).attrib["Value"]


def test_lb024_does_nothing_without_template() -> None:
    context = make_context("live13/05-plugins.als")
    before = [
        clip.find("TakeId").attrib["Value"]
        for clip in context.root.iter("AudioClip")
    ]
    outcome = ClipTakeMetadataRule().apply(context)
    assert outcome.changes == 0
    after = [
        clip.find("TakeId").attrib["Value"]
        for clip in context.root.iter("AudioClip")
    ]
    assert before == after
