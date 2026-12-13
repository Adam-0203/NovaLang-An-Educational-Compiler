"""Shared NovaLang optimization pipeline."""
from .optimizer import optimize as local_optimize
from .advanced_optimizer import optimize as advanced_optimize


def optimize_ir(program, level=1):
    """Select the optimization level without modifying the input IR."""
    if level == 0:
        return program
    if level == 1:
        return local_optimize(program)
    if level == 2:
        return advanced_optimize(program)
    raise ValueError(f"Unsupported optimization level: O{level}")
