
"""Regression tests for NovaLang optimizer correctness.

Compare observable behavior across O0, O1 and O2.
Arithmetic traps and function-call effects must be preserved.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def compile_and_run(
    source: str,
    level: int,
    tmp_path: Path,
):
    """Compile a NovaLang source file and execute the result."""

    source_path = tmp_path / f"test_O{level}.nova"
    executable = tmp_path / f"test_O{level}"

    source_path.write_text(source, encoding="utf-8")

    compile_result = subprocess.run(
        [
            "python",
            "-m",
            "novalang",
            str(source_path),
            "--compile",
            str(executable),
            f"-O{level}",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert compile_result.returncode == 0, (
        f"Compilation failed at O{level}\n"
        f"STDOUT:\n{compile_result.stdout}\n"
        f"STDERR:\n{compile_result.stderr}"
    )

    return subprocess.run(
        [str(executable)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )


@pytest.mark.parametrize("level", [0, 1, 2])
def test_copy_propagation_preserves_snapshot(level, tmp_path):
    """Changing x must not change a previously copied y."""

    source = """
fn main() -> int {
    let x: int = 10;
    let y: int = x;

    x = 20;

    print(y);
    return 0;
}
"""

    result = compile_and_run(source, level, tmp_path)

    assert result.returncode == 0
    assert result.stdout.strip() == "10"


@pytest.mark.parametrize("level", [0, 1, 2])
def test_branch_liveness(level, tmp_path):
    """A value needed after branching must remain available."""

    source = """
fn main() -> int {
    let x: int = 10;
    let y: int = x;

    x = 20;

    if (x > 15) {
        y = y + 5;
    } else {
        y = y + 100;
    }

    print(y);
    return 0;
}
"""

    result = compile_and_run(source, level, tmp_path)

    assert result.returncode == 0
    assert result.stdout.strip() == "15"


@pytest.mark.parametrize("level", [0, 1, 2])
def test_loop_carried_liveness(level, tmp_path):
    """Variables used across loop iterations must be preserved."""

    source = """
fn main() -> int {
    let i: int = 0;
    let total: int = 0;

    while (i < 5) {
        total = total + i;
        i = i + 1;
    }

    print(total);
    return 0;
}
"""

    result = compile_and_run(source, level, tmp_path)

    assert result.returncode == 0
    assert result.stdout.strip() == "10"


@pytest.mark.parametrize("level", [0, 1, 2])
def test_dead_result_does_not_remove_overflow(level, tmp_path):
    """An unused arithmetic result must still trigger overflow."""

    source = """
fn main() -> int {
    let x: int = 9223372036854775807;
    let y: int = x + 1;

    print(5);
    return 0;
}
"""

    result = compile_and_run(source, level, tmp_path)

    assert result.returncode != 0
    assert "integer overflow" in result.stderr
    assert result.stdout.strip() == ""


@pytest.mark.parametrize("level", [0, 1, 2])
def test_dead_result_does_not_remove_division_by_zero(
    level,
    tmp_path,
):
    """An unused division result must still trigger an error."""

    source = """
fn main() -> int {
    let x: int = 10;
    let y: int = x / 0;

    print(5);
    return 0;
}
"""

    result = compile_and_run(source, level, tmp_path)

    assert result.returncode != 0
    assert "division by zero" in result.stderr
    assert result.stdout.strip() == ""


@pytest.mark.parametrize("level", [0, 1, 2])
def test_unused_function_result_preserves_call(level, tmp_path):
    """A call must execute even when its result is unused."""

    source = """
fn helper() -> int {
    print(42);
    return 7;
}

fn main() -> int {
    let result: int = helper();

    print(5);
    return 0;
}
"""

    result = compile_and_run(source, level, tmp_path)

    assert result.returncode == 0
    assert result.stdout.strip().splitlines() == ["42", "5"]
