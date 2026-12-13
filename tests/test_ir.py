import unittest
from novalang.parser import parse
from novalang.ir import generate
from novalang.semantic import SemanticError


def ir(source):
    return generate(parse(source))


class IRTests(unittest.TestCase):
    def test_example(self):
        result = str(ir('fn main() -> int { let x: int = 10; print(x); return 0; }'))
        self.assertIn('function main():', result)
        self.assertIn('print ', result)
        self.assertIn('return ', result)

    def test_precedence(self):
        instructions = ir('fn main() -> int { print(1 + 2 * 3); return 0; }').functions[0].instructions
        ops = [i.args[1] for i in instructions if i.op == 'bin']
        self.assertEqual(ops, ['*', '+'])

    def test_while_condition_recomputed(self):
        instructions = ir('fn main() -> int { let x: int = 0; while (x < 3) { x = x + 1; } return x; }').functions[0].instructions
        self.assertEqual(sum(i.op == 'label' for i in instructions), 2)
        self.assertEqual(sum(i.op == 'branch_false' for i in instructions), 1)
        self.assertEqual(sum(i.op == 'jump' for i in instructions), 1)
        self.assertLess(next(j for j,i in enumerate(instructions) if i.op == 'label'), next(j for j,i in enumerate(instructions) if i.op == 'branch_false'))

    def test_if_else(self):
        program = 'fn main() -> int { let x: int = 1; if (x < 2) { print(1); } else { print(2); } return 0; }'
        instructions = ir(program).functions[0].instructions
        self.assertEqual(sum(i.op == 'print' for i in instructions), 2)
        self.assertTrue(any(i.op == 'branch_false' for i in instructions))

    def test_shadowing_unique_slots(self):
        program = 'fn main() -> int { let x: int = 1; { let x: int = 2; print(x); } print(x); return 0; }'
        instructions = ir(program).functions[0].instructions
        destinations = [i.args[0] for i in instructions if i.op == 'copy' and i.args[0].startswith('%v')]
        self.assertEqual(len(set(destinations)), 2)

    def test_function_calls(self):
        program = 'fn double(x: int) -> int { return x * 2; } fn main() -> int { return double(3); }'
        result = ir(program)
        self.assertEqual(len(result.functions), 2)
        self.assertEqual(len(result.functions[0].parameters), 1)
        self.assertTrue(any(i.op == 'call' and i.args[1] == 'double' for i in result.functions[1].instructions))

    def test_invalid_program(self):
        with self.assertRaises(SemanticError):
            ir('fn main() -> int { print(unknown); return 0; }')

    def test_left_to_right_snapshot(self):
        program = 'fn inc(x: int) -> int { return x + 1; } fn main() -> int { let x: int = 1; print(x + inc(x)); return 0; }'
        instructions = ir(program).functions[1].instructions
        bin_inst = next(i for i in instructions if i.op == 'bin' and i.args[1] == '+')
        self.assertTrue(bin_inst.args[2].startswith('%t'))


if __name__ == '__main__':
    unittest.main()
