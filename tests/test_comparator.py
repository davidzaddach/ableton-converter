from __future__ import annotations

from xml.etree.ElementTree import Element, ElementTree

from livebridge.comparator import build_records, compare_trees


def _tree(xml: str) -> ElementTree:
    import xml.etree.ElementTree as ET

    return ET.ElementTree(ET.fromstring(xml))


def test_identical_trees_have_no_changes() -> None:
    tree = _tree("<Ableton><LiveSet><Tracks /></LiveSet></Ableton>")
    report = compare_trees(tree, tree)
    assert report.summary["added_elements"] == 0
    assert report.summary["removed_elements"] == 0
    assert report.summary["schema_changes"] == 0


def test_repeated_siblings_get_distinct_paths() -> None:
    tree = _tree(
        "<Ableton><LiveSet><Tracks><MidiTrack Id='1' />"
        "<ReturnTrack Id='2' /><ReturnTrack Id='3' /></Tracks></LiveSet></Ableton>"
    )
    records = build_records(tree)
    paths = [path for path in records if path.endswith("ReturnTrack[0]") or path.endswith("ReturnTrack[1]")]
    assert len(paths) == 2
    assert len(set(paths)) == 2


def test_added_and_removed_elements() -> None:
    left = _tree("<Ableton><LiveSet><A /></LiveSet></Ableton>")
    right = _tree("<Ableton><LiveSet><B /></LiveSet></Ableton>")
    report = compare_trees(left, right)
    assert report.summary["added_elements"] == 1
    assert report.summary["removed_elements"] == 1
    assert report.added[0]["tag"] == "B"
    assert report.removed[0]["tag"] == "A"


def test_attribute_and_text_changes() -> None:
    left = _tree('<Ableton><LiveSet><Tempo Value="120">a</Tempo></LiveSet></Ableton>')
    right = _tree('<Ableton><LiveSet><Tempo Value="130">b</Tempo></LiveSet></Ableton>')
    report = compare_trees(left, right)
    assert report.summary["attribute_changes"] == 1
    assert report.summary["value_changes"] == 1
    assert report.attribute_changes[0]["old"] == "120"
    assert report.value_changes[0]["new"] == "b"


def test_volatile_changes_are_separated() -> None:
    left = _tree('<Ableton><LiveSet><ViewStates><A Value="1" /></ViewStates></LiveSet></Ableton>')
    right = _tree('<Ableton><LiveSet><ViewStates><A Value="2" /></ViewStates></LiveSet></Ableton>')
    report = compare_trees(left, right)
    assert report.summary["schema_changes"] == 0
    assert report.summary["volatile_changes"] == 1
