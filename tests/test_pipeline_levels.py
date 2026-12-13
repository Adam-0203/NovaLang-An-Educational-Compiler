"""Regression tests for the unified optimization selector."""
import unittest
from novalang.parser import parse
from novalang.ir import generate
from novalang.pipeline import optimize_ir
from novalang.optimizer import optimize as local_optimize
from novalang.advanced_optimizer import optimize as advanced_optimize
from explorer import inspect

SOURCE = "fn main() -> int { let x: int = 10 + 20; print(x); return 0; }"

class PipelineLevelTests(unittest.TestCase):
    def test_levels_match_existing_optimizers(self):
        ir = generate(parse(SOURCE))
        self.assertEqual(str(optimize_ir(ir, 0)), str(ir))
        self.assertEqual(str(optimize_ir(ir, 1)), str(local_optimize(ir)))
        self.assertEqual(str(optimize_ir(ir, 2)), str(advanced_optimize(ir)))

    def test_invalid_level(self):
        with self.assertRaises(ValueError):
            optimize_ir(generate(parse(SOURCE)), 3)

    def test_explorer_accepts_levels(self):
        for level in (0, 1, 2):
            result = inspect(SOURCE, opt_level=level)
            self.assertIn('digraph CFG', result.optimized_cfg_dot)
