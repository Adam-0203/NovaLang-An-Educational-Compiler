import unittest
from novalang.parser import parse
from novalang.ir import generate
from novalang.optimizer import optimize
from visualization import ast_to_dot, cfg_to_dot
from explorer import inspect

SOURCE = '''fn main() -> int {
    let x: int = 0;
    while (x < 3) {
        if (x == 1) { print(x); } else { print(0); }
        x = x + 1;
    }
    return 0;
}'''

class VisualizationTests(unittest.TestCase):
    def test_ast_contains_structure(self):
        dot = ast_to_dot(parse(SOURCE))
        self.assertIn('digraph AST', dot)
        self.assertIn('While', dot)
        self.assertIn('If', dot)
        self.assertIn('VarDecl', dot)

    def test_cfg_branch_and_backedge(self):
        dot = cfg_to_dot(generate(parse(SOURCE)))
        self.assertIn('digraph CFG', dot)
        self.assertIn('label="false"', dot)
        self.assertIn('label="true"', dot)
        self.assertIn('label="jump"', dot)

    def test_optimized_cfg(self):
        ir = generate(parse(SOURCE))
        dot = cfg_to_dot(optimize(ir))
        self.assertIn('function main', dot)

    def test_explorer_graphs(self):
        result = inspect(SOURCE)
        self.assertIn('digraph AST', result.ast_dot)
        self.assertIn('digraph CFG', result.cfg_dot)
        self.assertIn('digraph CFG', result.optimized_cfg_dot)

if __name__ == '__main__':
    unittest.main()
