
"""C backend for NovaLang's three-address IR."""

from __future__ import annotations

import re

from .ir import IRProgram


class CodegenError(Exception):
    pass


CHECKED_ARITHMETIC = r"""
/* Checked signed 64-bit arithmetic. */

static void nova_runtime_error(const char *message) {
    fprintf(stderr, "NovaLang runtime error: %s\n", message);
    exit(EXIT_FAILURE);
}

static int64_t nova_checked_add(int64_t a, int64_t b) {
    if ((b > 0 && a > INT64_MAX - b) ||
        (b < 0 && a < INT64_MIN - b)) {
        nova_runtime_error("integer overflow in addition");
    }
    return a + b;
}

static int64_t nova_checked_sub(int64_t a, int64_t b) {
    if ((b < 0 && a > INT64_MAX + b) ||
        (b > 0 && a < INT64_MIN + b)) {
        nova_runtime_error("integer overflow in subtraction");
    }
    return a - b;
}

static int64_t nova_checked_mul(int64_t a, int64_t b) {
    if (a > 0) {
        if (b > 0 && a > INT64_MAX / b) {
            nova_runtime_error("integer overflow in multiplication");
        }
        if (b < 0 && b < INT64_MIN / a) {
            nova_runtime_error("integer overflow in multiplication");
        }
    } else if (a < 0) {
        if (b > 0 && a < INT64_MIN / b) {
            nova_runtime_error("integer overflow in multiplication");
        }
        if (b < 0 && a < INT64_MAX / b) {
            nova_runtime_error("integer overflow in multiplication");
        }
    }
    return a * b;
}

static int64_t nova_checked_div(int64_t a, int64_t b) {
    if (b == 0) {
        nova_runtime_error("division by zero");
    }
    if (a == INT64_MIN && b == -1) {
        nova_runtime_error("integer overflow in division");
    }
    return a / b;
}

static int64_t nova_checked_neg(int64_t a) {
    if (a == INT64_MIN) {
        nova_runtime_error("integer overflow in negation");
    }
    return -a;
}
"""


ARITHMETIC_HELPERS = {
    '+': 'nova_checked_add',
    '-': 'nova_checked_sub',
    '*': 'nova_checked_mul',
    '/': 'nova_checked_div',
}


def _required_arithmetic_helpers(program: IRProgram) -> set[str]:
    """Determine which checked arithmetic helpers are required."""

    required = set()

    for fn in program.functions:
        for ins in fn.instructions:

            if ins.op == 'bin':
                operator = ins.args[1]

                if operator in ARITHMETIC_HELPERS:
                    required.add(
                        ARITHMETIC_HELPERS[operator]
                    )

            elif ins.op == 'unary':
                if ins.args[1] == '-':
                    required.add('nova_checked_neg')

    return required


def _select_arithmetic_helpers(required: set[str]) -> str:
    """Extract only required runtime helper definitions."""

    if not required:
        return ''

    helper_names = [
        'nova_runtime_error',
        'nova_checked_add',
        'nova_checked_sub',
        'nova_checked_mul',
        'nova_checked_div',
        'nova_checked_neg',
    ]

    selected = []

    for name in helper_names:

        if (
            name != 'nova_runtime_error'
            and name not in required
        ):
            continue

        return_type = (
            'void'
            if name == 'nova_runtime_error'
            else 'int64_t'
        )

        signature = f'static {return_type} {name}('

        start = CHECKED_ARITHMETIC.find(signature)

        if start == -1:
            raise CodegenError(
                f'Missing arithmetic helper: {name}'
            )

        opening = CHECKED_ARITHMETIC.find('{', start)

        if opening == -1:
            raise CodegenError(
                f'Missing opening brace for helper: {name}'
            )

        depth = 0
        end = None

        for position in range(
            opening,
            len(CHECKED_ARITHMETIC)
        ):
            character = CHECKED_ARITHMETIC[position]

            if character == '{':
                depth += 1

            elif character == '}':
                depth -= 1

                if depth == 0:
                    end = position + 1
                    break

        if end is None:
            raise CodegenError(
                f'Unterminated arithmetic helper: {name}'
            )

        selected.append(
            CHECKED_ARITHMETIC[start:end]
        )

    return '\n\n'.join(selected)


def _identifier(name: str) -> str:
    if not re.fullmatch(
        r'[A-Za-z_][A-Za-z_0-9]*',
        name
    ):
        raise CodegenError(
            f'Invalid function name: {name!r}'
        )

    return 'nova_' + name


def _register(name: str) -> str:
    if (
        not isinstance(name, str)
        or not re.fullmatch(r'%[tv][0-9]+', name)
    ):
        raise CodegenError(
            f'Invalid IR register: {name!r}'
        )

    return 'r_' + name[1:]


def _operand(value):
    if type(value) is int:

        if not -(2**63) <= value < 2**63:
            raise CodegenError(
                "Integer literal outside signed "
                f"64-bit range: {value}"
            )

        if value == -(2**63):
            return "INT64_MIN"

        if value >= 0:
            return f"INT64_C({value})"

        return f"(-INT64_C({-value}))"

    return _register(value)


def _registers(fn):
    names = set(fn.parameters)

    for ins in fn.instructions:
        a = ins.args

        if ins.op in {
            'const',
            'copy',
            'bin',
            'unary',
            'call'
        }:
            names.add(a[0])

        if ins.op == 'copy':
            if isinstance(a[1], str):
                names.add(a[1])

        elif ins.op == 'bin':
            for value in (a[2], a[3]):
                if isinstance(value, str):
                    names.add(value)

        elif ins.op == 'unary':
            if isinstance(a[2], str):
                names.add(a[2])

        elif ins.op == 'call':
            for value in a[2]:
                if isinstance(value, str):
                    names.add(value)

        elif ins.op in {
            'print',
            'return',
            'branch_false'
        }:
            if isinstance(a[0], str):
                names.add(a[0])

    return names


def emit_c(program: IRProgram) -> str:
    """Translate a semantically checked IRProgram into C11 source.

    NovaLang uses signed 64-bit integers.
    Arithmetic operations are checked for overflow and division by zero.
    Comparisons produce 0 or 1.
    Only required arithmetic runtime helpers are emitted.
    """

    if not program.functions:
        raise CodegenError(
            'Program contains no functions'
        )

    names = [
        fn.name for fn in program.functions
    ]

    if len(set(names)) != len(names):
        raise CodegenError(
            'Duplicate function names'
        )

    if 'main' not in names:
        raise CodegenError(
            'Missing main function'
        )

    function_names = set(names)

    # Determine which arithmetic helpers are required
    # by the IR supplied to the C backend.
    required_helpers = _required_arithmetic_helpers(
        program
    )

    runtime_helpers = _select_arithmetic_helpers(
        required_helpers
    )

    # ------------------------------------
    # C headers and runtime
    # ------------------------------------

    lines = [
        '/* Generated by NovaLang. Do not edit. */',
        '#include <stdint.h>',
        '#include <inttypes.h>',
        '#include <stdio.h>',
        '#include <stdlib.h>',
        '',
    ]

    if runtime_helpers:
        lines.append(runtime_helpers)
        lines.append('')

    lines.append(
        '/* Forward declarations allow recursion and forward calls. */'
    )

    # ------------------------------------
    # Function forward declarations
    # ------------------------------------

    for fn in program.functions:
        params = (
            ', '.join(
                'int64_t ' + _register(p)
                for p in fn.parameters
            )
            or 'void'
        )

        lines.append(
            f'static int64_t {_identifier(fn.name)}({params});'
        )

    lines.append('')

    # ------------------------------------
    # Generate function definitions
    # ------------------------------------

    for fn in program.functions:

        params = (
            ', '.join(
                'int64_t ' + _register(p)
                for p in fn.parameters
            )
            or 'void'
        )

        lines.append(
            f'static int64_t {_identifier(fn.name)}({params}) {{'
        )

        parameter_set = set(fn.parameters)
        registers = _registers(fn)

        for reg in sorted(registers):
            if reg not in parameter_set:
                lines.append(
                    f'    int64_t {_register(reg)} = 0;'
                )

        if registers - parameter_set:
            lines.append('')

        labels = {
            ins.args[0]
            for ins in fn.instructions
            if ins.op == 'label'
        }

        if any(
            not re.fullmatch(r'L[0-9]+', label)
            for label in labels
        ):
            raise CodegenError(
                'Invalid IR label'
            )

        # ------------------------------------
        # Translate IR instructions
        # ------------------------------------

        for ins in fn.instructions:
            op, a = ins.op, ins.args

            if op == 'const':
                stmt = (
                    f'{_register(a[0])} = '
                    f'{_operand(a[1])};'
                )

            elif op == 'copy':
                stmt = (
                    f'{_register(a[0])} = '
                    f'{_operand(a[1])};'
                )

            elif op == 'bin':
                comparisons = {
                    '<', '>', '<=', '>=', '==', '!='
                }

                operator = a[1]
                dest = _register(a[0])
                left = _operand(a[2])
                right = _operand(a[3])

                if operator in ARITHMETIC_HELPERS:
                    function = ARITHMETIC_HELPERS[operator]

                    stmt = (
                        f'{dest} = '
                        f'{function}({left}, {right});'
                    )

                elif operator in comparisons:
                    stmt = (
                        f'{dest} = '
                        f'({left} {operator} {right});'
                    )

                else:
                    raise CodegenError(
                        f'Unsupported binary operator: {operator}'
                    )

            elif op == 'unary':
                if a[1] != '-':
                    raise CodegenError(
                        f'Unsupported unary operator: {a[1]}'
                    )

                stmt = (
                    f'{_register(a[0])} = '
                    f'nova_checked_neg({_operand(a[2])});'
                )

            elif op == 'call':
                if a[1] not in function_names:
                    raise CodegenError(
                        f'Unknown function: {a[1]}'
                    )

                args = ', '.join(
                    _operand(x)
                    for x in a[2]
                )

                stmt = (
                    f'{_register(a[0])} = '
                    f'{_identifier(a[1])}({args});'
                )

            elif op == 'label':
                lines.append(
                    f'  nova_{a[0]}: ;'
                )
                continue

            elif op == 'jump':
                if a[0] not in labels:
                    raise CodegenError(
                        f'Unknown label: {a[0]}'
                    )

                stmt = f'goto nova_{a[0]};'

            elif op == 'branch_false':
                if a[1] not in labels:
                    raise CodegenError(
                        f'Unknown label: {a[1]}'
                    )

                stmt = (
                    f'if (!({_operand(a[0])})) '
                    f'goto nova_{a[1]};'
                )

            elif op == 'print':
                stmt = (
                    f'printf("%" PRId64 "\\n", '
                    f'{_operand(a[0])});'
                )

            elif op == 'return':
                stmt = (
                    f'return {_operand(a[0])};'
                )

            else:
                raise CodegenError(
                    f'Unsupported IR instruction: {op}'
                )

            lines.append(
                '    ' + stmt
            )

        lines.append('}')
        lines.append('')

    # ------------------------------------
    # C program entry point
    # ------------------------------------

    main_fn = next(
        fn
        for fn in program.functions
        if fn.name == 'main'
    )

    if main_fn.parameters:
        raise CodegenError(
            'main must have no parameters'
        )

    lines.extend([
        'int main(void) {',
        '    return (int)nova_main();',
        '}',
        '',
    ])

    return '\n'.join(lines)
