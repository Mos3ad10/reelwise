"""Isolated launcher checks and optional real localhost lifecycle tests."""

import os
import subprocess
import tempfile
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


def powershell(*arguments, env=None):
    # Windows background descendants can retain capture pipes after the launcher exits.
    with (
        tempfile.TemporaryFile(mode="w+", encoding="utf8") as out,
        tempfile.TemporaryFile(mode="w+", encoding="utf8") as err,
    ):
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "RemoteSigned",
                *arguments,
            ],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            text=True,
            timeout=210,
        )
        out.seek(0)
        err.seek(0)
        result.stdout = out.read()
        result.stderr = err.read()
        return result


def test_ollama_cold_start_branch():
    result = powershell("-File", str(ROOT / "tests/launcher_cold_mock.ps1"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Cold Ollama start branch passed" in result.stdout


def test_missing_model_diagnostic():
    result = powershell(
        "-File",
        str(ROOT / "tests/launcher_cold_mock.ps1"),
        env=dict(os.environ, REELWISE_MOCK_MISSING_MODEL="1"),
    )
    assert result.returncode == 1
    assert "qwen3:8b is not registered" in result.stdout
    assert "No download was started" in result.stdout


@pytest.mark.skipif(
    os.getenv("REELWISE_TEST_LAUNCHER") != "1",
    reason="Enable real localhost lifecycle checks explicitly",
)
@pytest.mark.parametrize("mode", ["Compact", "Frozen"])
def test_real_launcher_start_stop(mode):
    port = 8301
    try:
        result = powershell(
            "-File",
            str(ROOT / "launch.ps1"),
            "-Action",
            "Start",
            "-Port",
            str(port),
            "-Mode",
            mode,
            "-NoBrowser",
        )
        assert result.returncode == 0, result.stdout + result.stderr
        health = httpx.get(f"http://localhost:{port}/api/health").json()
        assert (
            health["mode"] == mode.lower()
            and health["qwen"]
            and health["rows"] == 100000
        )
        assert httpx.get(f"http://localhost:{port}/").status_code == 200
        again = powershell(
            "-File",
            str(ROOT / "launch.ps1"),
            "-Port",
            str(port),
            "-Mode",
            mode,
            "-NoBrowser",
        )
        assert again.returncode == 0 and "Reusing ready" in again.stdout
    finally:
        stop = powershell(
            "-File", str(ROOT / "launch.ps1"), "-Action", "Stop", "-Port", str(port)
        )
        assert stop.returncode == 0, stop.stdout + stop.stderr
    for _ in range(30):
        try:
            httpx.get(f"http://localhost:{port}/api/health", timeout=1)
        except httpx.HTTPError:
            break
        time.sleep(0.2)
    else:
        pytest.fail("Owned backend remained alive after Stop")
