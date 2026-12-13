import unittest
from novalang.parser import parse, ParseError
from novalang import ast_nodes as ast

class ParserTests(unittest.TestCase):
    def test_example(self):
        program = parse('fn main() -> int { let x: int = 10; print(x + 2); return 0; }')
        self.assertEqual(program.functions[0].name, 'main')
        self.assertIsInstance(program.functions[0].body.statements[1], ast.Print)

    def test_precedence(self):
        tree = parse('fn main() -> int { print(x + y * 2); return 0; }')
        expression = tree.functions[0].body.statements[0].value
        self.assertEqual(expression.operator, '+')
        self.assertEqual(expression.right.operator, '*')

    def test_left_associativity(self):
        tree = parse('fn main() -> int { print(10 - 3 - 2); return 0; }')
        expression = tree.functions[0].body.statements[0].value
        self.assertEqual(expression.left.operator, '-')

    def test_functions_and_control_flow(self):
        source = '''fn square(x: int) -> int { return x * x; }
        fn main() -> int { let a: int = square(3); while (a > 0) { a = a - 1; }
        if (a == 0) { print(a); } else { print(1); } return 0; }'''
        program = parse(source)
        self.assertEqual(len(program.functions), 2)
        self.assertIsInstance(program.functions[1].body.statements[1], ast.While)

    def test_missing_semicolon(self):
        with self.assertRaisesRegex(ParseError, 'expected ;'):
            parse('fn main() -> int { let x: int = 10 return 0; }')

    def test_unclosed_block(self):
        with self.assertRaisesRegex(ParseError, 'expected }'):
            parse('fn main() -> int { return 0;')

if __name__ == '__main__':
    unittest.main()
