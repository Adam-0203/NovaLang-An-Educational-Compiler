import unittest
from novalang.parser import parse
from novalang.ir import generate
from novalang.advanced_optimizer import optimize, statistics
from novalang.codegen import emit_c


class AdvancedOptimizerTests(unittest.TestCase):
    def compile(self, body):
        source = 'fn main() -> int { ' + body + ' }'
        original = generate(parse(source))
        return original, optimize(original)

    def test_unused_variable_removed(self):
        a, b = self.compile('let x: int = 10; let y: int = 20; print(x + y); return 0;')
        self.assertNotIn('%v', str(b))
        self.assertIn('print 30', str(b))
        self.assertGreater(statistics(a, b).removed, 0)

    def test_loop_assignment_remains(self):
        _, b = self.compile('let x: int = 0; while (x < 3) { x = x + 1; } print(x); return 0;')
        self.assertIn('goto', str(b))
        self.assertIn('%v', str(b))

    def test_call_not_removed(self):
        source = '''fn f() -> int { print(7); return 9; }
                    fn main() -> int { f(); return 0; }'''
        b = optimize(generate(parse(source)))
        self.assertIn('call f', str(b))

    def test_unreachable_after_return(self):
        _, b = self.compile('return 0; print(999);')
        self.assertNotIn('print 999', str(b))

    def test_division_not_removed(self):
        _, b = self.compile('let x: int = 0; let y: int = 10 / x; return 0;')
        self.assertIn('/', str(b))

    def test_codegen_accepts_output(self):
        _, b = self.compile('print(1 + 2); return 0;')
        self.assertIn('printf', emit_c(b))


if __name__ == '__main__':
    unittest.main()
