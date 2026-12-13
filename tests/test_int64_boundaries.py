
"""Regression tests for signed 64-bit integer semantics."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("level", [0, 1, 2])
@pytest.mark.parametrize(
    "expression, expected",
    [
        ("9223372036854775807", "9223372036854775807"),
        ("-9223372036854775808", "-9223372036854775808"),
        ("-7 / 3", "-2"),
    ],
)
def test_valid_arithmetic(tmp_path, level, expression, expected):
    source = tmp_path / "test.nova"
    executable = tmp_path / "program"

    source.write_text(
        f"fn main() -> int {{ print({expression}); return 0; }}"
    )

    compile_result = subprocess.run(
        [
            sys.executable, "-m", "novalang",
            str(source), "--compile", str(executable),
            f"-O{level}",
        ],
        capture_output=True,
        text=True,
    )

    assert compile_result.returncode == 0, compile_result.stderr

    result = subprocess.run(
        [str(executable)],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == expected


@pytest.mark.parametrize("level", [0, 1, 2])
@pytest.mark.parametrize(
    "expression, error",
    [
        ("9223372036854775807 + 1", "overflow"),
        ("(-9223372036854775808) - 1", "overflow"),
        ("9223372036854775807 * 2", "overflow"),
        ("10 / 0", "division by zero"),
        ("(-9223372036854775808) / -1", "overflow"),
        ("-(-9223372036854775808)", "overflow"),
    ],
)
def test_runtime_errors(tmp_path, level, expression, error):
    source = tmp_path / "test.nova"
    executable = tmp_path / "program"

    source.write_text(
        f"fn main() -> int {{ print({expression}); return 0; }}"
    )

    compile_result = subprocess.run(
        [
            sys.executable, "-m", "novalang",
            str(source), "--compile", str(executable),
            f"-O{level}",
        ],
        capture_output=True,
        text=True,
    )

    assert compile_result.returncode == 0, compile_result.stderr

    result = subprocess.run(
        [str(executable)],
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert error in result.stderr.lower()


@pytest.mark.parametrize(
    "expression",
    [
        "9223372036854775808",
        "-9223372036854775809",
    ],
)
def test_invalid_literals(tmp_path, expression):
    source = tmp_path / "invalid.nova"

    source.write_text(
        f"fn main() -> int {{ print({expression}); return 0; }}"
    )

    result = subprocess.run(
        [
            sys.executable, "-m", "novalang",
            str(source), "--check",
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "64-bit range" in (result.stderr + result.stdout)
