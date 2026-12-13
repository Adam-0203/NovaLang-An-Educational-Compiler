import unittest
from novalang.parser import parse
from novalang.semantic import analyze, SemanticError


class SemanticTests(unittest.TestCase):
    def check(self, code):
        return analyze(parse(code))

    def rejected(self, code, message):
        with self.assertRaisesRegex(SemanticError, message):
            self.check(code)

    def test_valid_program(self):
        self.check('fn main() -> int { let x: int = 10; print(x); return 0; }')

    def test_undeclared_variable(self):
        self.rejected('fn main() -> int { y = 3; return 0; }', 'Undeclared variable')

    def test_duplicate_variable(self):
        self.rejected('fn main() -> int { let x: int = 1; let x: int = 2; return 0; }', 'Duplicate declaration')

    def test_nested_shadowing(self):
        self.check('fn main() -> int { let x: int = 1; { let x: int = 2; print(x); } return x; }')

    def test_block_scope(self):
        self.rejected('fn main() -> int { { let x: int = 1; } print(x); return 0; }', 'Undeclared variable')

    def test_duplicate_function(self):
        self.rejected('fn main() -> int { return 0; } fn main() -> int { return 0; }', 'Duplicate function')

    def test_forward_function_call(self):
        self.check('fn main() -> int { return twice(4); } fn twice(n: int) -> int { return n * 2; }')

    def test_wrong_arity(self):
        self.rejected('fn f(x: int) -> int { return x; } fn main() -> int { return f(); }', 'expects 1')

    def test_undefined_function(self):
        self.rejected('fn main() -> int { return missing(2); }', 'Undefined function')

    def test_boolean_condition(self):
        self.check('fn main() -> int { if (2 < 3) { return 1; } else { return 0; } }')

    def test_integer_condition_rejected(self):
        self.rejected('fn main() -> int { if (1) { return 1; } return 0; }', 'if condition: expected bool')

    def test_boolean_initializer_rejected(self):
        self.rejected('fn main() -> int { let x: int = 1 < 2; return 0; }', 'Initializer.*expected int')

    def test_missing_return(self):
        self.rejected('fn main() -> int { let x: int = 3; }', 'may finish without returning')

    def test_if_without_else_missing_return(self):
        self.rejected('fn main() -> int { if (1 < 2) { return 1; } }', 'may finish without returning')

    def test_duplicate_parameter(self):
        self.rejected('fn f(x: int, x: int) -> int { return x; } fn main() -> int { return 0; }', 'Duplicate declaration')

    def test_wrong_print_type(self):
        self.rejected('fn main() -> int { print(2 == 2); return 0; }', 'print argument: expected int')

    def test_while_condition(self):
        self.check('fn main() -> int { let x: int = 0; while (x < 3) { x = x + 1; } return x; }')

    def test_missing_main(self):
        self.rejected('fn f() -> int { return 0; }', 'Missing entry-point')


if __name__ == '__main__':
    unittest.main()
