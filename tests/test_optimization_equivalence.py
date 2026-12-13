"""Phase 10: end-to-end behavioral equivalence across optimization pipelines.

Requires GCC. Tests compare stdout, stderr and process exit status; they do
not claim formal equivalence for all possible NovaLang programs.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from novalang.parser import parse
from novalang.ir import generate
from novalang.optimizer import optimize as local_optimize
from novalang.advanced_optimizer import optimize as advanced_optimize
from novalang.codegen import emit_c


PROGRAMS = {
    'constant_folding': '''fn main() -> int {
        let x: int = 10; let y: int = 20;
        print(x + y * 2); return 0;
    }''',
    'branching': '''fn main() -> int {
        let x: int = 7;
        if (x > 3) { print(11); } else { print(22); }
        return 0;
    }''',
    'loop': '''fn main() -> int {
        let i: int = 0; let sum: int = 0;
        while (i < 6) { sum = sum + i; i = i + 1; }
        print(sum); return 0;
    }''',
    'nested_loop': '''fn main() -> int {
        let i: int = 0; let total: int = 0;
        while (i < 3) {
            let j: int = 0;
            while (j < 4) { total = total + i + j; j = j + 1; }
            i = i + 1;
        }
        print(total); return 0;
    }''',
    'recursion': '''fn factorial(n: int) -> int {
        if (n <= 1) { return 1; }
        else { return n * factorial(n - 1); }
    }
    fn main() -> int { print(factorial(6)); return 0; }''',
    'shadowing': '''fn main() -> int {
        let x: int = 9;
        { let x: int = 4; print(x); }
        print(x); return 0;
    }''',
    'forward_call': '''fn main() -> int { print(double(21)); return 0; }
    fn double(x: int) -> int { return x * 2; }''',
    'negative_division': '''fn main() -> int { print(-7 / 3); return 0; }''',
    'return_status': '''fn main() -> int { print(17); return 7; }''',
    'unreachable_code': '''fn main() -> int {
        print(1); return 0; print(999);
    }''',
        'branch_reassignment': '''fn main() -> int {
        let x: int = 5;
        if (x > 3) {
            x = 20;
        } else {
            x = 40;
        }
        print(x);
        return 0;
    }''',

    'loop_reassignment': '''fn main() -> int {
        let x: int = 1;
        let i: int = 0;
        while (i < 5) {
            x = x * 2;
            i = i + 1;
        }
        print(x);
        return 0;
    }''',

    'dead_assignment': '''fn main() -> int {
        let x: int = 10;
        x = 20;
        x = 30;
        print(x);
        return 0;
    }''',

    'division_truncation': '''fn main() -> int {
        print(-17 / 5);
        print(17 / -5);
        print(-17 / -5);
        return 0;
    }''',

    'nested_branches': '''fn main() -> int {
        let x: int = 10;
        let y: int = 0;
        if (x > 5) {
            if (x < 20) {
                y = 100;
            } else {
                y = 200;
            }
        } else {
            y = 300;
        }
        print(y);
        return 0;
    }''',
}


@unittest.skipUnless(shutil.which('gcc'), 'GCC is required for execution equivalence tests')
class OptimizationEquivalenceTests(unittest.TestCase):
    def execute(self, ir, directory, name):
        directory = Path(directory)
        c_file = directory / f'{name}.c'
        binary = directory / name
        c_file.write_text(emit_c(ir), encoding='utf-8')
        build = subprocess.run(
            ['gcc', '-std=c11', '-O0', str(c_file), '-o', str(binary)],
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(build.returncode, 0, f'GCC failed for {name}: {build.stderr}')
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        return (result.returncode, result.stdout, result.stderr)

    def check_equivalence(self, source):
        original = generate(parse(source))
        variants = {
            'unoptimized': original,
            'local': local_optimize(original),
            'advanced': advanced_optimize(original),
        }
        with tempfile.TemporaryDirectory() as tmp:
            outputs = {name: self.execute(ir, tmp, name) for name, ir in variants.items()}
        self.assertEqual(outputs['unoptimized'], outputs['local'], outputs)
        self.assertEqual(outputs['unoptimized'], outputs['advanced'], outputs)


# Separate named tests make individual cases visible in unittest -v output.
for _name, _source in PROGRAMS.items():
    def _test(self, source=_source):
        self.check_equivalence(source)
    setattr(OptimizationEquivalenceTests, f'test_{_name}', _test)
