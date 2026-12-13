
"""Static semantic analysis for NovaLang's integer-only source language."""

from dataclasses import dataclass

from . import ast_nodes as ast
from .int64 import INT64_MIN, INT64_MAX


class SemanticError(Exception):
    """An invalid program that is syntactically well formed."""


@dataclass(frozen=True)
class FunctionSignature:
    parameters: tuple[str, ...]
    return_type: str


class Scope:
    def __init__(self, parent=None):
        self.parent = parent
        self.symbols = {}

    def declare(self, name, type_name):
        if name in self.symbols:
            raise SemanticError(
                f"Duplicate declaration of '{name}' in the same scope"
            )
        self.symbols[name] = type_name

    def lookup(self, name):
        scope = self

        while scope is not None:
            if name in scope.symbols:
                return scope.symbols[name]
            scope = scope.parent

        raise SemanticError(f"Undeclared variable '{name}'")


class SemanticAnalyzer:
    def __init__(self):
        self.functions = {}

    def analyze(self, program):
        if not isinstance(program, ast.Program):
            raise SemanticError('Expected a Program AST')

        # First pass: register all function signatures.
        # This allows forward calls and recursion.
        for fn in program.functions:
            if fn.name in self.functions:
                raise SemanticError(
                    f"Duplicate function '{fn.name}'"
                )

            if fn.return_type != 'int':
                raise SemanticError(
                    f"Unsupported return type '{fn.return_type}'"
                )

            param_types = tuple(
                p.type_name for p in fn.parameters
            )

            if any(t != 'int' for t in param_types):
                raise SemanticError(
                    f"Unsupported parameter type in '{fn.name}'"
                )

            self.functions[fn.name] = FunctionSignature(
                param_types,
                fn.return_type
            )

        if 'main' not in self.functions:
            raise SemanticError(
                "Missing entry-point function 'main'"
            )

        if self.functions['main'] != FunctionSignature((), 'int'):
            raise SemanticError(
                "Entry-point function 'main' must have signature "
                "fn main() -> int"
            )

        # Second pass: analyze function bodies.
        for fn in program.functions:
            scope = Scope()

            for param in fn.parameters:
                scope.declare(
                    param.name,
                    param.type_name
                )

            if not self._block(
                fn.body,
                scope,
                fn.return_type,
                create_scope=False
            ):
                raise SemanticError(
                    f"Function '{fn.name}' may finish "
                    "without returning an int"
                )

        return self

    def _block(
        self,
        block,
        parent,
        expected_return,
        create_scope=True
    ):
        scope = Scope(parent) if create_scope else parent
        guaranteed_return = False

        for stmt in block.statements:
            returns = self._statement(
                stmt,
                scope,
                expected_return
            )

            # Still analyze unreachable statements
            # for semantic errors.
            guaranteed_return = guaranteed_return or returns

        return guaranteed_return

    def _statement(self, stmt, scope, expected_return):

        if isinstance(stmt, ast.VarDecl):
            if stmt.type_name != 'int':
                raise SemanticError(
                    f"Unsupported variable type '{stmt.type_name}'"
                )

            value_type = self._expression(
                stmt.initializer,
                scope
            )

            self._require(
                value_type,
                stmt.type_name,
                f"Initializer for '{stmt.name}'"
            )

            scope.declare(
                stmt.name,
                stmt.type_name
            )

            return False

        if isinstance(stmt, ast.Assign):
            target_type = scope.lookup(stmt.name)

            value_type = self._expression(
                stmt.value,
                scope
            )

            self._require(
                value_type,
                target_type,
                f"Assignment to '{stmt.name}'"
            )

            return False

        if isinstance(stmt, ast.Print):
            self._require(
                self._expression(stmt.value, scope),
                'int',
                'print argument'
            )
            return False

        if isinstance(stmt, ast.Return):
            self._require(
                self._expression(stmt.value, scope),
                expected_return,
                'Return value'
            )
            return True

        if isinstance(stmt, ast.ExprStmt):
            self._expression(
                stmt.expression,
                scope
            )
            return False

        if isinstance(stmt, ast.Block):
            return self._block(
                stmt,
                scope,
                expected_return
            )

        if isinstance(stmt, ast.If):
            self._require(
                self._expression(stmt.condition, scope),
                'bool',
                'if condition'
            )

            yes = self._block(
                stmt.then_branch,
                scope,
                expected_return
            )

            no = (
                self._block(
                    stmt.else_branch,
                    scope,
                    expected_return
                )
                if stmt.else_branch is not None
                else False
            )

            return yes and no

        if isinstance(stmt, ast.While):
            self._require(
                self._expression(stmt.condition, scope),
                'bool',
                'while condition'
            )

            self._block(
                stmt.body,
                scope,
                expected_return
            )

            # Conservatively, a while-loop
            # may execute zero times.
            return False

        raise SemanticError(
            f'Unsupported statement node: '
            f'{type(stmt).__name__}'
        )

    @staticmethod
    def _require(actual, expected, context):
        if actual != expected:
            raise SemanticError(
                f'{context}: expected {expected}, got {actual}'
            )

    def _expression(self, expr, scope):

        # ------------------------------------
        # Integer literals: signed 64-bit
        # ------------------------------------
        if isinstance(expr, ast.Integer):
            if not INT64_MIN <= expr.value <= INT64_MAX:
                raise SemanticError(
                    "Integer literal outside signed "
                    f"64-bit range: {expr.value}"
                )

            return 'int'

        # ------------------------------------
        # Variable references
        # ------------------------------------
        if isinstance(expr, ast.Variable):
            return scope.lookup(expr.name)

        # ------------------------------------
        # Unary negation
        # ------------------------------------
        if isinstance(expr, ast.Unary):
            if expr.operator != '-':
                raise SemanticError(
                    f"Unknown unary operator '{expr.operator}'"
                )

            # Special case:
            #
            # -9223372036854775808 is valid,
            # although its positive magnitude
            # is larger than INT64_MAX.
            #
            # Permit 2^63 only when directly
            # negated to form INT64_MIN.
            if (
                isinstance(expr.operand, ast.Integer)
                and expr.operand.value == -INT64_MIN
            ):
                return 'int'

            self._require(
                self._expression(expr.operand, scope),
                'int',
                'Unary minus operand'
            )

            return 'int'

        # ------------------------------------
        # Binary operations
        # ------------------------------------
        if isinstance(expr, ast.Binary):
            left = self._expression(
                expr.left,
                scope
            )

            right = self._expression(
                expr.right,
                scope
            )

            if expr.operator in ('+', '-', '*', '/'):
                self._require(
                    left,
                    'int',
                    f"Left operand of '{expr.operator}'"
                )

                self._require(
                    right,
                    'int',
                    f"Right operand of '{expr.operator}'"
                )

                # Division by zero and arithmetic
                # overflow are checked at runtime.
                return 'int'

            if expr.operator in (
                '<', '>', '<=', '>=', '==', '!='
            ):
                self._require(
                    left,
                    'int',
                    f"Left operand of '{expr.operator}'"
                )

                self._require(
                    right,
                    'int',
                    f"Right operand of '{expr.operator}'"
                )

                return 'bool'

            raise SemanticError(
                f"Unknown binary operator '{expr.operator}'"
            )

        # ------------------------------------
        # Function calls
        # ------------------------------------
        if isinstance(expr, ast.Call):
            signature = self.functions.get(expr.name)

            if signature is None:
                raise SemanticError(
                    f"Undefined function '{expr.name}'"
                )

            if len(expr.arguments) != len(signature.parameters):
                raise SemanticError(
                    f"Function '{expr.name}' expects "
                    f"{len(signature.parameters)} argument(s), "
                    f"got {len(expr.arguments)}"
                )

            for i, (arg, expected) in enumerate(
                zip(expr.arguments, signature.parameters),
                1
            ):
                self._require(
                    self._expression(arg, scope),
                    expected,
                    f"Argument {i} of '{expr.name}'"
                )

            return signature.return_type

        raise SemanticError(
            f'Unsupported expression node: '
            f'{type(expr).__name__}'
        )


def analyze(program):
    """Validate a parsed AST; return analyzer with function signatures."""
    return SemanticAnalyzer().analyze(program)
