"""NovaLang compiler explorer: UI-independent compilation and execution helpers."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
import tempfile
from pprint import pformat

from novalang.lexer import tokenize
from novalang.parser import parse
from novalang.semantic import analyze
from novalang.ir import generate
from novalang.advanced_optimizer import statistics
from novalang.pipeline import optimize_ir
from novalang.codegen import emit_c
from visualization import ast_to_dot, cfg_to_dot


@dataclass
class Compilation:
    tokens: list
    ast: str
    original_ir: str
    optimized_ir: str
    c_code: str
    ast_dot: str = ""
    cfg_dot: str = ""
    optimized_cfg_dot: str = ""
    stats: object = None


def inspect(source: str, opt_level: int = 2) -> Compilation:
    """Compile at O0/O1/O2; all output views use the selected IR."""
    if opt_level not in (0, 1, 2):
        raise ValueError("Optimization level must be 0, 1, or 2")
    tokens = list(tokenize(source))
    tree = parse(source)
    analyze(tree)
    original = generate(tree)
    optimized = optimize_ir(original, opt_level)
    return Compilation(
        tokens=tokens,
        ast=pformat(tree, width=100, sort_dicts=False),
        original_ir=str(original),
        optimized_ir=str(optimized),
        c_code=emit_c(optimized),
        ast_dot=ast_to_dot(tree),
        cfg_dot=cfg_to_dot(original),
        optimized_cfg_dot=cfg_to_dot(optimized),
        stats=statistics(original, optimized),
    )


def execute(c_code: str, timeout: float = 3.0) -> dict:
    """Compile and execute locally. ONLY use for trusted programs, never as a public sandbox."""
    with tempfile.TemporaryDirectory(prefix="novalang-explorer-") as folder:
        root = Path(folder)
        source = root / "generated.c"
        binary = root / "program"
        source.write_text(c_code, encoding="utf-8")
        try:
            build = subprocess.run(
                ["gcc", "-std=c11", "-O0", "-Wall", str(source), "-o", str(binary)],
                capture_output=True, text=True, timeout=15,
            )
        except FileNotFoundError:
            return {"stage": "compile", "returncode": None, "stdout": "",
                    "stderr": "GCC not found. Install gcc to execute programs."}
        except subprocess.TimeoutExpired:
            return {"stage": "compile", "returncode": None, "stdout": "",
                    "stderr": "GCC compilation timed out."}
        if build.returncode:
            return {"stage": "compile", "returncode": build.returncode,
                    "stdout": build.stdout[-10000:], "stderr": build.stderr[-10000:]}
        try:
            run = subprocess.run([str(binary)], capture_output=True,
                                 text=True, timeout=timeout)
            return {"stage": "run", "returncode": run.returncode,
                    "stdout": run.stdout[:10000], "stderr": run.stderr[:10000],
                    "warnings": build.stderr[-10000:]}
        except subprocess.TimeoutExpired:
            return {"stage": "run", "returncode": None, "stdout": "",
                    "stderr": f"Execution exceeded {timeout:g} seconds and was stopped.",
                    "warnings": build.stderr[-10000:]}
