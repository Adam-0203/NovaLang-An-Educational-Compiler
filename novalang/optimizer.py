
"""Conservative optimizations for NovaLang three-address IR."""

from .ir import Instruction, IRFunction, IRProgram
from .int64 import calculate, IntegerOverflowError


def blocks(instructions):
    """Split instructions into basic blocks."""
    result, current = [], []

    for ins in instructions:
        if ins.op == 'label' and current:
            result.append(current)
            current = []

        current.append(ins)

        if ins.op in ('jump', 'branch_false', 'return'):
            result.append(current)
            current = []

    if current:
        result.append(current)

    return result


def _resolve(value, env):
    """Resolve a register through known aliases or constants."""
    seen = set()

    while (
        isinstance(value, str)
        and value in env
        and value not in seen
    ):
        seen.add(value)
        replacement = env[value]

        if replacement == value:
            break

        value = replacement

    return value


def _calculate(op, left, right):
    """Fold arithmetic only when it cannot trap."""
    try:
        return calculate(op, left, right)
    except (IntegerOverflowError, ZeroDivisionError):
        return None


def _written(ins):
    if ins.op in ('const', 'copy', 'bin', 'unary', 'call'):
        return ins.args[0]
    return None


def _reads(ins):
    a = ins.args

    if ins.op == 'copy':
        return (a[1],)

    if ins.op == 'bin':
        return (a[2], a[3])

    if ins.op == 'unary':
        return (a[2],)

    if ins.op == 'call':
        return tuple(a[2])

    if ins.op in ('print', 'return', 'branch_false'):
        return (a[0],)

    return ()


def _register_reads(ins):
    """Return registers read by an instruction."""
    return {
        value
        for value in _reads(ins)
        if isinstance(value, str) and value.startswith('%')
    }


def _local_propagation(block):
    """Perform conservative propagation within one basic block."""
    env, out = {}, []

    for ins in block:
        op, a = ins.op, ins.args
        dest = _written(ins)

        if op == 'const':
            new = ins

        elif op == 'copy':
            src = _resolve(a[1], env)

            if type(src) is int:
                new = Instruction('const', (a[0], src))
            else:
                new = Instruction('copy', (a[0], src))

        elif op == 'unary':
            src = _resolve(a[2], env)

            if (
                a[1] == '-'
                and type(src) is int
                and -(2**63) <= -src < 2**63
            ):
                new = Instruction('const', (a[0], -src))
            else:
                new = Instruction('unary', (a[0], a[1], src))

        elif op == 'bin':
            left = _resolve(a[2], env)
            right = _resolve(a[3], env)

            folded = (
                _calculate(a[1], left, right)
                if type(left) is int and type(right) is int
                else None
            )

            if folded is not None:
                new = Instruction('const', (a[0], folded))
            else:
                new = Instruction(
                    'bin',
                    (a[0], a[1], left, right)
                )

        elif op == 'call':
            new = Instruction(
                'call',
                (
                    a[0],
                    a[1],
                    tuple(_resolve(x, env) for x in a[2])
                )
            )

        elif op == 'branch_false':
            new = Instruction(
                op,
                (_resolve(a[0], env), a[1])
            )

        elif op in ('print', 'return'):
            new = Instruction(
                op,
                (_resolve(a[0], env),)
            )

        else:
            new = ins

        # Calls may affect state in future extensions.
        if op == 'call':
            env.clear()

        if dest is not None:
            # Invalidate aliases that depend on this register.
            for key, value in list(env.items()):
                if value == dest:
                    env.pop(key)

            env.pop(dest, None)

            if new.op == 'const':
                env[dest] = new.args[1]

            elif (
                new.op == 'copy'
                and new.args[1] != dest
            ):
                env[dest] = new.args[1]

        out.append(new)

    return out


def _successors(block_list):
    """Build basic-block successor relationships."""
    label_to_block = {}

    for index, block in enumerate(block_list):
        if block and block[0].op == 'label':
            label_to_block[block[0].args[0]] = index

    successors = [set() for _ in block_list]

    for index, block in enumerate(block_list):
        if not block:
            continue

        last = block[-1]

        if last.op == 'jump':
            target = last.args[0]
            successors[index].add(label_to_block[target])

        elif last.op == 'branch_false':
            target = last.args[1]
            successors[index].add(label_to_block[target])

            if index + 1 < len(block_list):
                successors[index].add(index + 1)

        elif last.op == 'return':
            pass

        elif index + 1 < len(block_list):
            successors[index].add(index + 1)

    return successors


def _block_use_def(block):
    """Compute USE and DEF sets for a basic block."""
    used = set()
    defined = set()

    for ins in block:
        reads = _register_reads(ins)

        used.update(reads - defined)

        dest = _written(ins)

        if dest is not None:
            defined.add(dest)

    return used, defined


def _liveness(block_list):
    """Compute live-in/live-out sets to a fixed point."""
    successors = _successors(block_list)

    use_def = [
        _block_use_def(block)
        for block in block_list
    ]

    count = len(block_list)

    live_in = [set() for _ in range(count)]
    live_out = [set() for _ in range(count)]

    changed = True

    while changed:
        changed = False

        for index in reversed(range(count)):
            used, defined = use_def[index]

            new_out = set()

            for successor in successors[index]:
                new_out.update(live_in[successor])

            new_in = used | (new_out - defined)

            if (
                new_in != live_in[index]
                or new_out != live_out[index]
            ):
                live_in[index] = new_in
                live_out[index] = new_out
                changed = True

    return live_out


def _remove_dead_stores(block_list):
    """Remove dead pure assignments using global liveness.

    Arithmetic and calls are retained because they may
    trap or produce observable side effects.
    """
    live_out = _liveness(block_list)
    optimized = []

    for index, block in enumerate(block_list):
        live = set(live_out[index])
        kept = []

        for ins in reversed(block):
            dest = _written(ins)

            # Constants and copies are pure.
            # Never remove arithmetic or function calls here.
            removable = ins.op in ('const', 'copy')

            if (
                removable
                and dest is not None
                and dest not in live
            ):
                continue

            if dest is not None:
                live.discard(dest)

            live.update(_register_reads(ins))
            kept.append(ins)

        optimized.append(list(reversed(kept)))

    return optimized


def optimize(program: IRProgram) -> IRProgram:
    """Return a new optimized program without mutating the original."""
    optimized = []

    for fn in program.functions:
        propagated = []

        for block in blocks(fn.instructions):
            propagated.extend(_local_propagation(block))

        block_list = blocks(propagated)

        # Repeat because removing one assignment can make
        # an earlier assignment unnecessary.
        while True:
            new_blocks = _remove_dead_stores(block_list)

            if new_blocks == block_list:
                break

            block_list = new_blocks

        instructions = [
            ins
            for block in block_list
            for ins in block
        ]

        optimized.append(
            IRFunction(
                fn.name,
                list(fn.parameters),
                instructions
            )
        )

    return IRProgram(optimized)
