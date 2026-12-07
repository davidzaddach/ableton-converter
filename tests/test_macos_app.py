"""Opt-in checks for the local macOS alpha .app bundle.

These tests build the Swift app with `scripts/build_app.sh` and verify the
bundle layout plus the engine self-test. They need the Xcode command line
tools and are skipped unless ``LIVEBRIDGE_APP_TESTS=1`` is set.
"""

from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
APP = REPO_ROOT / "dist" / "LiveBridge.app"
BINARY = APP / "Contents/MacOS/LiveBridgeMac"

pytestmark = [
    pytest.mark.macos_app,
    pytest.mark.skipif(
        os.environ.get("LIVEBRIDGE_APP_TESTS") != "1",
        reason="macOS app bundle tests are opt-in; set LIVEBRIDGE_APP_TESTS=1",
    ),
    pytest.mark.skipif(
        shutil.which("swift") is None,
        reason="swift toolchain is not installed",
    ),
]


@pytest.fixture(scope="module")
def app_bundle() -> Path:
    result = subprocess.run(
        [str(REPO_ROOT / "scripts/build_app.sh")],
        env={**os.environ, "LIVEBRIDGE_BUILD_CONFIG": "debug"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert APP.is_dir(), result.stdout
    return APP


def test_bundle_layout_and_metadata(app_bundle: Path) -> None:
    binary = app_bundle / "Contents/MacOS/LiveBridgeMac"
    assert binary.is_file()
    assert os.access(binary, os.X_OK)

    plist = plistlib.loads((app_bundle / "Contents/Info.plist").read_bytes())
    assert plist["CFBundleIdentifier"] == "local.livebridge.alpha"
    assert plist["CFBundleExecutable"] == "LiveBridgeMac"
    assert plist["CFBundleShortVersionString"].endswith("-alpha")
    assert plist["LSMinimumSystemVersion"] == "13.0"


def _fixture(relative: str) -> Path:
    path = REPO_ROOT / "fixtures" / relative
    if not path.exists():
        pytest.skip(f"fixture not available: {relative}")
    return path


def test_engine_smoke_runs_dry_run_and_conversion(
    app_bundle: Path, tmp_path: Path
) -> None:
    source = tmp_path / "03-audio.als"
    shutil.copy2(_fixture("live13/03-audio.als"), source)
    before = source.read_bytes()

    environment = {
        key: value
        for key, value in os.environ.items()
        if key != "LIVEBRIDGE_ENGINE"
    }
    result = subprocess.run(
        [str(app_bundle / "Contents/MacOS/LiveBridgeMac"), "--engine-smoke", str(source)],
        cwd="/",
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["dry_run_status"] == "ready"
    assert payload["convert_status"] == "converted"
    output = Path(payload["output_path"])
    assert output.exists()
    assert output != source
    assert output.name == "03-audio_Live12.als"
    assert source.read_bytes() == before
    assert Path(payload["report_path"]).exists()


def test_self_test_finds_engine_from_bundle(app_bundle: Path) -> None:
    environment = {
        key: value
        for key, value in os.environ.items()
        if key != "LIVEBRIDGE_ENGINE"
    }
    result = subprocess.run(
        [str(app_bundle / "Contents/MacOS/LiveBridgeMac"), "--self-test"],
        cwd="/",
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["version"].startswith("livebridge")
    assert Path(payload["engine"]).exists()
    assert payload["root"] == str(REPO_ROOT)
