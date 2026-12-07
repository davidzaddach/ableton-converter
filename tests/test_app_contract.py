"""Contract tests for the macOS alpha app's engine integration.

The Swift app only shells out to the existing CLI and reads its JSON reports,
so these tests pin down that contract with real fixtures. They do not create
synthetic ALS files.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "fixtures"


def _fixture(relative: str) -> Path:
    path = FIXTURES / relative
    if not path.exists():
        pytest.skip(f"fixture not available: {relative}")
    return path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "livebridge", *arguments],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_dry_run_report_contract_without_template(tmp_path: Path) -> None:
    source = _fixture("live13/03-audio.als")
    report_base = tmp_path / "reports" / "03-audio"
    before = _sha256(source)

    result = _cli(
        "dry-run",
        str(source),
        "--mode",
        "strict",
        "--report",
        str(report_base),
    )

    assert result.returncode == 0, result.stderr
    report = _load(report_base.with_suffix(".json"))
    assert report["verdict"] == "STRICT READY"
    assert report["ok"] is True
    assert report["blocked"] is False
    analysis = report["analysis"]
    assert analysis["strict_ready"] is True
    assert analysis["features"]["track_count"] > 0
    assert analysis["features"]["audio_clip_count"] > 0
    assert analysis["source_version"]["family"] == 13
    assert report["conversion"] is not None
    assert _sha256(source) == before


def test_convert_without_template_creates_unique_output(tmp_path: Path) -> None:
    source = tmp_path / "03-audio.als"
    shutil.copy2(_fixture("live13/03-audio.als"), source)
    before = _sha256(source)

    first_base = tmp_path / "reports" / "first"
    first = _cli(
        "convert", str(source), "--mode", "strict", "--report", str(first_base)
    )
    assert first.returncode == 0, first.stderr
    first_report = _load(first_base.with_suffix(".json"))
    first_output = Path(first_report["output_path"])
    assert first_report["written"] is True
    assert first_output.exists()
    assert first_output.name == "03-audio_Live12.als"
    assert first_output != source
    assert first_report["source"]["unchanged"] is True

    second_base = tmp_path / "reports" / "second"
    second = _cli(
        "convert", str(source), "--mode", "strict", "--report", str(second_base)
    )
    assert second.returncode == 0, second.stderr
    second_report = _load(second_base.with_suffix(".json"))
    second_output = Path(second_report["output_path"])
    assert second_output.name == "03-audio_Live12_1.als"
    assert second_output.exists()
    assert first_output.exists()
    assert _sha256(source) == before


def test_batch_contract_keeps_every_source_untouched(tmp_path: Path) -> None:
    projects = ["01-empty", "02-midi", "04-devices"]
    sources: list[Path] = []
    hashes: dict[Path, str] = {}
    for project in projects:
        source = tmp_path / f"{project}.als"
        shutil.copy2(_fixture(f"live13/{project}.als"), source)
        sources.append(source)
        hashes[source] = _sha256(source)

    outputs: list[Path] = []
    for source in sources:
        base = tmp_path / "reports" / source.stem
        result = _cli(
            "convert", str(source), "--mode", "strict", "--report", str(base)
        )
        assert result.returncode == 0, result.stderr
        report = _load(base.with_suffix(".json"))
        assert report["content"]["ok"] is True
        outputs.append(Path(report["output_path"]))

    assert len(set(outputs)) == len(outputs)
    for source in sources:
        assert _sha256(source) == hashes[source]
        assert source not in outputs
        assert source.exists()
