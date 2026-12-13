
"""Advanced CFG-aware optimizations for NovaLang TAC.

Features:
- Local constant folding and copy propagation
- Constant-condition branch simplification
- Unreachable basic-block elimination
- Redundant fallthrough jump elimination
- Unreferenced-label elimination
- CFG-aware liveness analysis
- Safe dead-store elimination
- Optimization statistics

Potentially trapping arithmetic operations and function calls
are preserved, even when their results are unused.
"""

from __future__ import annotations

from dataclasses import dataclass

from .ir import Instruction, IRFunction, IRProgram
from .optimizer import (
    optimize as local_optimize,
    blocks,
    _written,
    _reads,
)


def _reg(value):
    """Return True if a value represents an IR register."""
    return isinstance(value, str) and value.startswith('%')


def _flatten(parts):
    """Flatten basic blocks into an instruction list."""
    return [
        ins
        for part in parts
        for ins in part
    ]


def _successors(parts):
    """Construct the control-flow graph for basic blocks."""

    labels = {
        part[0].args[0]: i
        for i, part in enumerate(parts)
        if part and part[0].op == 'label'
    }

    successors = []

    for i, part in enumerate(parts):
        if not part:
            successors.append(set())
            continue

        last = part[-1]

        nxt = (
            [i + 1]
            if i + 1 < len(parts)
            else []
        )

        if last.op == 'jump':
            nxt = [labels[last.args[0]]]

        elif last.op == 'branch_false':
            nxt = nxt + [labels[last.args[1]]]

        elif last.op == 'return':
            nxt = []

        successors.append(set(nxt))

    return successors


def _reachable(parts, successors):
    """Remove blocks unreachable from the entry block."""

    if not parts:
        return []

    seen = set()
    todo = [0]

    while todo:
        i = todo.pop()

        if i in seen:
            continue

        seen.add(i)
        todo.extend(successors[i] - seen)

    return [
        parts[i]
        for i in range(len(parts))
        if i in seen
    ]


def _simplify_constant_branches(parts):
    """Simplify branches whose conditions are integer constants.

    branch_false 0, L1 -> jump L1
    branch_false 1, L1 -> removed

    Any nonzero integer condition is considered true.
    """

    result = []

    for part in parts:
        simplified = []

        for ins in part:
            if ins.op == 'branch_false':
                condition, target = ins.args

                if type(condition) is int:
                    if condition == 0:
                        simplified.append(
                            Instruction(
                                'jump',
                                (target,)
                            )
                        )

                    # A nonzero condition is true,
                    # so the false branch is not taken.
                    continue

            simplified.append(ins)

        if simplified:
            result.append(simplified)

    return result


def _remove_fallthrough_jumps(parts):
    """Remove jumps to the immediately following block.

    Example:

        jump L1
        L1:

    becomes:

        L1:

    Execution naturally falls through to the next block.
    """

    result = []

    for i, part in enumerate(parts):
        current = list(part)

        if (
            current
            and current[-1].op == 'jump'
            and i + 1 < len(parts)
        ):
            target = current[-1].args[0]
            next_part = parts[i + 1]

            if (
                next_part
                and next_part[0].op == 'label'
                and next_part[0].args[0] == target
            ):
                current.pop()

        if current:
            result.append(current)

    return result


def _remove_unreferenced_labels(instructions):
    """Remove labels not targeted by any remaining jump.

    Labels are referenced by:
    - jump
    - branch_false

    A label is retained whenever an instruction
    still uses it as a control-flow target.
    """

    referenced = set()

    for ins in instructions:
        if ins.op == 'jump':
            referenced.add(ins.args[0])

        elif ins.op == 'branch_false':
            referenced.add(ins.args[1])

    return [
        ins
        for ins in instructions
        if (
            ins.op != 'label'
            or ins.args[0] in referenced
        )
    ]


def _liveness(parts, successors):
    """Compute live-out sets using backward data-flow analysis."""

    uses = []
    defs = []

    for part in parts:
        used = set()
        defined = set()

        for ins in part:
            for value in _reads(ins):
                if _reg(value) and value not in defined:
                    used.add(value)

            dest = _written(ins)

            if dest is not None:
                defined.add(dest)

        uses.append(used)
        defs.append(defined)

    live_in = [
        set()
        for _ in parts
    ]

    live_out = [
        set()
        for _ in parts
    ]

    changed = True

    while changed:
        changed = False

        for i in reversed(range(len(parts))):
            outgoing = set()

            for successor in successors[i]:
                outgoing.update(live_in[successor])

            incoming = (
                uses[i]
                | (outgoing - defs[i])
            )

            if (
                outgoing != live_out[i]
                or incoming != live_in[i]
            ):
                live_out[i] = outgoing
                live_in[i] = incoming
                changed = True

    return live_out


def _dce(parts, live_out):
    """Eliminate dead pure assignments.

    Only const and copy instructions are removable.

    Arithmetic and function calls are preserved because
    they may trap or have observable side effects.
    """

    result = []

    for part, outgoing in zip(parts, live_out):
        live = set(outgoing)
        kept = []

        for ins in reversed(part):
            dest = _written(ins)

            removable = ins.op in (
                'const',
                'copy',
            )

            if (
                dest is not None
                and dest not in live
                and removable
            ):
                continue

            if dest is not None:
                live.discard(dest)

            live.update(
                value
                for value in _reads(ins)
                if _reg(value)
            )

            kept.append(ins)

        result.append(
            list(reversed(kept))
        )

    return result


def _optimize_control_flow(instructions):
    """Simplify control flow until the instruction list stabilizes.

    Passes:
    1. Simplify constant branches
    2. Remove unreachable blocks
    3. Remove redundant jumps
    4. Remove unreferenced labels
    """

    current = list(instructions)

    while True:
        parts = blocks(current)

        if not parts:
            return []

        # Simplify constant-condition branches.
        parts = _simplify_constant_branches(parts)

        # Rebuild blocks after modifying terminators.
        parts = blocks(
            _flatten(parts)
        )

        # Eliminate unreachable blocks.
        parts = _reachable(
            parts,
            _successors(parts)
        )

        # Remove jumps to the next block.
        parts = _remove_fallthrough_jumps(parts)

        # Flatten before analyzing label references.
        updated = _flatten(parts)

        # Remove labels with no remaining incoming jumps.
        updated = _remove_unreferenced_labels(
            updated
        )

        if updated == current:
            return updated

        current = updated


def optimize(program: IRProgram) -> IRProgram:
    """Apply O2 optimizations without mutating the input program.

    Pipeline:
        1. Local optimization
        2. Constant branch simplification
        3. Unreachable-block elimination
        4. Redundant jump elimination
        5. Unreferenced-label elimination
        6. CFG-aware dead-store elimination
    """

    initial = local_optimize(program)
    functions = []

    for fn in initial.functions:
        instructions = _optimize_control_flow(
            fn.instructions
        )

        parts = blocks(instructions)

        if parts:
            # Repeat dead-store elimination until stable.
            while True:
                successors = _successors(parts)

                live_out = _liveness(
                    parts,
                    successors
                )

                next_parts = _dce(
                    parts,
                    live_out
                )

                if next_parts == parts:
                    break

                parts = blocks(
                    _flatten(next_parts)
                )

        optimized_instructions = _flatten(parts)

        functions.append(
            IRFunction(
                fn.name,
                list(fn.parameters),
                optimized_instructions
            )
        )

    return IRProgram(functions)


@dataclass(frozen=True)
class OptimizationStats:
    """Summary of optimization effectiveness."""

    before: int
    after: int
    removed: int
    reduction_percent: float


def statistics(
    before: IRProgram,
    after: IRProgram
) -> OptimizationStats:
    """Compare instruction counts before and after optimization."""

    original_count = sum(
        len(fn.instructions)
        for fn in before.functions
    )

    optimized_count = sum(
        len(fn.instructions)
        for fn in after.functions
    )

    removed = original_count - optimized_count

    reduction_percent = (
        round(
            100 * removed / original_count,
            1
        )
        if original_count
        else 0.0
    )

    return OptimizationStats(
        before=original_count,
        after=optimized_count,
        removed=removed,
        reduction_percent=reduction_percent,
    )
