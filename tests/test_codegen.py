"""Backend tests; run from project root with unittest discover."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from novalang.parser import parse
from novalang.ir import generate
from novalang.optimizer import optimize
from novalang.codegen import emit_c


@unittest.skipUnless(shutil.which('gcc'), 'GCC required')
class CodegenTests(unittest.TestCase):
    def execute(self, source, optimized=True):
        ir = generate(parse(source))
        if optimized:
            ir = optimize(ir)
        with tempfile.TemporaryDirectory() as directory:
            cfile = Path(directory) / 'out.c'
            binary = Path(directory) / 'out'
            cfile.write_text(emit_c(ir), encoding='utf-8')
            subprocess.run(['gcc', '-std=c11', '-O0', str(cfile), '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            result = subprocess.run([str(binary)], check=True, capture_output=True, text=True)
            return result.stdout

    def check_both(self, source, expected):
        self.assertEqual(self.execute(source, False), expected)
        self.assertEqual(self.execute(source, True), expected)

    def test_simple(self):
        self.check_both('fn main() -> int { let x: int = 10; print(x + 20); return 0; }', '30\n')

    def test_precedence(self):
        self.check_both('fn main() -> int { print(2 + 3 * 4); return 0; }', '14\n')

    def test_if_else(self):
        self.check_both('fn main() -> int { if (2 < 3) { print(1); } else { print(2); } return 0; }', '1\n')

    def test_loop(self):
        self.check_both('fn main() -> int { let x: int = 0; while (x < 3) { print(x); x = x + 1; } return 0; }', '0\n1\n2\n')

    def test_forward_call(self):
        self.check_both('fn main() -> int { print(double(7)); return 0; } fn double(x: int) -> int { return x * 2; }', '14\n')

    def test_recursion(self):
        self.check_both('fn fact(n: int) -> int { if (n <= 1) { return 1; } else { return n * fact(n - 1); } } fn main() -> int { print(fact(5)); return 0; }', '120\n')

    def test_shadowing(self):
        self.check_both('fn main() -> int { let x: int = 1; { let x: int = 2; print(x); } print(x); return 0; }', '2\n1\n')

    def test_negative_division(self):
        self.check_both('fn main() -> int { print(-7 / 3); return 0; }', '-2\n')
