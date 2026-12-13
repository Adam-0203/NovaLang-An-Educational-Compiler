import unittest
from novalang.parser import parse
from novalang.ir import generate
from novalang.optimizer import optimize, blocks


def optimized(source):
    return optimize(generate(parse(source)))


class OptimizerTests(unittest.TestCase):
    def test_constant_folding(self):
        result = str(optimized('fn main() -> int { print(10 + 20 * 2); return 0; }'))
        self.assertIn('print 50', result)

    def test_propagation(self):
        result = str(optimized('fn main() -> int { let x: int = 10; let y: int = x + 5; print(y); return 0; }'))
        self.assertIn('print 15', result)

    def test_negative_division(self):
        result = str(optimized('fn main() -> int { print(-7 / 2); return 0; }'))
        self.assertIn('print -3', result)

    def test_division_by_zero_not_folded(self):
        result = str(optimized('fn main() -> int { print(1 / 0); return 0; }'))
        self.assertIn(' / 0', result)

    def test_branch_not_propagated_into_merge(self):
        src = 'fn main() -> int { let x: int = 1; if (x < 2) { x = 3; } else { x = 4; } print(x); return 0; }'
        result = str(optimized(src))
        self.assertNotIn('print 1', result)
        self.assertNotIn('print 3', result)
        self.assertNotIn('print 4', result)

    def test_loop_condition_not_frozen(self):
        src = 'fn main() -> int { let x: int = 0; while (x < 3) { x = x + 1; } print(x); return 0; }'
        result = str(optimized(src))
        self.assertIn('if_false', result)
        self.assertNotIn('print 0', result)

    def test_calls_preserved(self):
        src = 'fn side() -> int { print(8); return 3; } fn main() -> int { side(); return 0; }'
        result = str(optimized(src))
        self.assertIn('call side(', result)

    def test_original_unchanged(self):
        src = 'fn main() -> int { print(1 + 2); return 0; }'
        ir = generate(parse(src))
        before = str(ir)
        optimize(ir)
        self.assertEqual(str(ir), before)

    def test_shadowing(self):
        src = 'fn main() -> int { let x: int = 1; { let x: int = 2; print(x); } print(x); return 0; }'
        result = str(optimized(src))
        self.assertIn('print 2', result)
        self.assertIn('print 1', result)

    def test_basic_block_split(self):
        src = 'fn main() -> int { let x: int = 0; while (x < 2) { x = x + 1; } return x; }'
        ir = generate(parse(src))
        self.assertGreater(len(blocks(ir.functions[0].instructions)), 1)
