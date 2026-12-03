from __future__ import annotations

import json
from pathlib import Path

from livebridge.cli import main

from .conftest import fixture


def test_inspect_command(capsys) -> None:
    assert main(["inspect", str(fixture("live13/01-empty.als"))]) == 0
    output = capsys.readouterr().out
    assert "# LiveBridge inspection" in output
    assert "Ableton Live 13.0b28" in output


def test_compare_command_json(capsys) -> None:
    code = main(
        [
            "compare",
            str(fixture("live12/01-empty.als")),
            str(fixture("live13/01-empty.als")),
            "--json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert "summary" in payload
    assert payload["summary"]["added_elements"] > 0


def test_analyze_command(capsys) -> None:
    code = main(["analyze", str(fixture("live13/01-empty.als"))])
    assert code == 0
    assert "# LiveBridge analysis" in capsys.readouterr().out


def test_rules_command(capsys) -> None:
    assert main(["rules"]) == 0
    output = capsys.readouterr().out
    assert "LB001" in output
    assert "13->12" in output


def test_convert_dry_run(capsys) -> None:
    code = main(
        [
            "convert",
            str(fixture("live13/01-empty.als")),
            "--target-template",
            str(fixture("live12/01-empty.als")),
            "--dry-run",
        ]
    )
    assert code == 0
    assert "Status: **PASS**" in capsys.readouterr().out


def test_convert_lossy_requires_opt_in(capsys) -> None:
    code = main(
        [
            "convert",
            str(fixture("live13/01-empty.als")),
            "--mode",
            "lossy",
            "--dry-run",
        ]
    )
    assert code == 2
    assert "allow-lossy" in capsys.readouterr().err


def test_convert_writes_report(tmp_path: Path) -> None:
    report = tmp_path / "report"
    output = tmp_path / "converted.als"
    code = main(
        [
            "convert",
            str(fixture("live13/01-empty.als")),
            "--target-template",
            str(fixture("live12/01-empty.als")),
            "-o",
            str(output),
            "--report",
            str(report),
        ]
    )
    assert code == 0
    assert output.exists()
    assert (tmp_path / "report.json").exists()
    assert (tmp_path / "report.md").exists()
