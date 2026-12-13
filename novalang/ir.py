
"""Three-address intermediate representation (TAC) for semantically valid NovaLang."""

from dataclasses import dataclass

from . import ast_nodes as ast
from .semantic import analyze
from .int64 import INT64_MIN


@dataclass(frozen=True)
class Instruction:
    op: str
    args: tuple

    def __str__(self):
        op, a = self.op, self.args

        if op == 'const':
            return f'{a[0]} = {a[1]}'
        if op == 'copy':
            return f'{a[0]} = {a[1]}'
        if op == 'bin':
            return f'{a[0]} = {a[2]} {a[1]} {a[3]}'
        if op == 'unary':
            return f'{a[0]} = {a[1]}{a[2]}'
        if op == 'call':
            return f'{a[0]} = call {a[1]}({", ".join(map(str, a[2]))})'
        if op == 'label':
            return f'{a[0]}:'
        if op == 'jump':
            return f'goto {a[0]}'
        if op == 'branch_false':
            return f'if_false {a[0]} goto {a[1]}'
        if op == 'print':
            return f'print {a[0]}'
        if op == 'return':
            return f'return {a[0]}'

        raise ValueError(op)


@dataclass
class IRFunction:
    name: str
    parameters: list[str]
    instructions: list[Instruction]

    def __str__(self):
        lines = [
            f'function {self.name}({", ".join(self.parameters)}):'
        ]

        lines.extend(
            ('  ' if ins.op != 'label' else '') + str(ins)
            for ins in self.instructions
        )

        return '\n'.join(lines)


@dataclass
class IRProgram:
    functions: list[IRFunction]

    def __str__(self):
        return '\n\n'.join(map(str, self.functions))


class Generator:
    def __init__(self):
        self.counter = 0
        self.label_counter = 0
        self.instructions = []
        self.scopes = []

    def fresh(self, prefix):
        self.counter += 1
        return f'%{prefix}{self.counter}'

    def label(self):
        self.label_counter += 1
        return f'L{self.label_counter}'

    def emit(self, op, *args):
        self.instructions.append(
            Instruction(op, tuple(args))
        )

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]

        raise ValueError(
            f'Unresolved name {name}; run semantic analysis first'
        )

    def block(self, block, new_scope=True):
        if new_scope:
            self.scopes.append({})

        for statement in block.statements:
            self.statement(statement)

        if new_scope:
            self.scopes.pop()

    def statement(self, node):

        if isinstance(node, ast.VarDecl):
            value = self.expr(node.initializer)
            slot = self.fresh('v')

            self.scopes[-1][node.name] = slot
            self.emit('copy', slot, value)

        elif isinstance(node, ast.Assign):
            value = self.expr(node.value)
            self.emit(
                'copy',
                self.lookup(node.name),
                value
            )

        elif isinstance(node, ast.Print):
            self.emit(
                'print',
                self.expr(node.value)
            )

        elif isinstance(node, ast.Return):
            self.emit(
                'return',
                self.expr(node.value)
            )

        elif isinstance(node, ast.ExprStmt):
            self.expr(node.expression)

        elif isinstance(node, ast.Block):
            self.block(node)

        elif isinstance(node, ast.If):
            else_label = self.label()
            end_label = self.label()

            condition = self.expr(node.condition)

            self.emit(
                'branch_false',
                condition,
                else_label
            )

            self.block(node.then_branch)

            self.emit('jump', end_label)
            self.emit('label', else_label)

            if node.else_branch is not None:
                self.block(node.else_branch)

            self.emit('label', end_label)

        elif isinstance(node, ast.While):
            start_label = self.label()
            end_label = self.label()

            self.emit('label', start_label)

            condition = self.expr(node.condition)

            self.emit(
                'branch_false',
                condition,
                end_label
            )

            self.block(node.body)

            self.emit('jump', start_label)
            self.emit('label', end_label)

        else:
            raise ValueError(
                f'Unsupported statement {type(node).__name__}'
            )

    def expr(self, node):

        # ------------------------------------
        # Integer constants
        # ------------------------------------
        if isinstance(node, ast.Integer):
            result = self.fresh('t')

            self.emit(
                'const',
                result,
                node.value
            )

            return result

        # ------------------------------------
        # Variable references
        # ------------------------------------
        if isinstance(node, ast.Variable):
            # Snapshot the variable's value so later
            # assignments cannot change earlier operands.
            result = self.fresh('t')

            self.emit(
                'copy',
                result,
                self.lookup(node.name)
            )

            return result

        # ------------------------------------
        # Unary negation
        # ------------------------------------
        if isinstance(node, ast.Unary):

            # Special case:
            #
            # -9223372036854775808 is valid.
            #
            # Its positive magnitude (2^63) is
            # outside the signed 64-bit range.
            #
            # Emit INT64_MIN directly rather than
            # generating an invalid intermediate
            # positive constant.
            if (
                node.operator == '-'
                and isinstance(node.operand, ast.Integer)
                and node.operand.value == -INT64_MIN
            ):
                result = self.fresh('t')

                self.emit(
                    'const',
                    result,
                    INT64_MIN
                )

                return result

            value = self.expr(node.operand)
            result = self.fresh('t')

            self.emit(
                'unary',
                result,
                node.operator,
                value
            )

            return result

        # ------------------------------------
        # Binary operations
        # ------------------------------------
        if isinstance(node, ast.Binary):
            left = self.expr(node.left)
            right = self.expr(node.right)
            result = self.fresh('t')

            self.emit(
                'bin',
                result,
                node.operator,
                left,
                right
            )

            return result

        # ------------------------------------
        # Function calls
        # ------------------------------------
        if isinstance(node, ast.Call):
            arguments = tuple(
                self.expr(arg)
                for arg in node.arguments
            )

            result = self.fresh('t')

            self.emit(
                'call',
                result,
                node.name,
                arguments
            )

            return result

        raise ValueError(
            f'Unsupported expression {type(node).__name__}'
        )

    def function(self, fn):
        self.instructions = []
        self.scopes = [{}]

        parameters = []

        for parameter in fn.parameters:
            slot = self.fresh('v')

            self.scopes[0][parameter.name] = slot
            parameters.append(slot)

        self.block(
            fn.body,
            new_scope=False
        )

        return IRFunction(
            fn.name,
            parameters,
            self.instructions.copy()
        )


def generate(program):
    """Check semantics, then lower AST to IR; no optimization is performed."""
    analyze(program)

    generator = Generator()

    return IRProgram([
        generator.function(fn)
        for fn in program.functions
    ])
