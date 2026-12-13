"""Command-line entry point for NovaLang."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from pprint import pprint
from .lexer import tokenize, LexError
from .parser import parse, ParseError
from .semantic import analyze, SemanticError
from .ir import generate
from .pipeline import optimize_ir
from .codegen import emit_c, CodegenError


def main():
    cli = argparse.ArgumentParser(description='NovaLang compiler')
    cli.add_argument('source', type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--ast', action='store_true')
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--ir', action='store_true')
    mode.add_argument('--opt-ir', action='store_true')
    mode.add_argument('--emit-c', type=Path, metavar='FILE')
    mode.add_argument('--compile', type=Path, metavar='EXECUTABLE')
    cli.add_argument('-O', '--opt-level', type=int, choices=(0, 1, 2), default=None, metavar='{0,1,2}', help='IR optimization level (default: O1)')
    cli.add_argument('--no-opt', action='store_true', help='Legacy alias for -O0')
    args = cli.parse_args()
    if args.no_opt and args.opt_level not in (None, 0):
        cli.error('--no-opt conflicts with -O1 or -O2')
    level = 0 if args.no_opt else (1 if args.opt_level is None else args.opt_level)
    try:
        source = args.source.read_text(encoding='utf-8')
        if args.emit_c or args.compile:
            program = generate(parse(source))
            program = optimize_ir(program, level)
            c_source = emit_c(program)
            if args.emit_c:
                args.emit_c.write_text(c_source, encoding='utf-8')
                print(f'Generated C: {args.emit_c}')
            else:
                with tempfile.TemporaryDirectory() as temp:
                    c_file = Path(temp) / 'generated.c'
                    c_file.write_text(c_source, encoding='utf-8')
                    result = subprocess.run(['gcc', '-std=c11', '-O0', '-Wall', '-Wextra',
                                             str(c_file), '-o', str(args.compile.resolve())],
                                            check=False)
                    if result.returncode:
                        cli.exit(result.returncode, 'error: GCC compilation failed\n')
                print(f'Compiled executable: {args.compile}')
        elif args.opt_ir:
            print(optimize_ir(generate(parse(source)), level))
        elif args.ir:
            print(generate(parse(source)))
        elif args.check:
            analyze(parse(source))
            print('Semantic analysis successful.\n0 errors found.')
        elif args.ast:
            pprint(parse(source), width=100, sort_dicts=False)
        else:
            for token in tokenize(source):
                print(f'{token.line}:{token.column}\t{token.kind:12}\t{token.value!r}')
    except (LexError, ParseError, SemanticError, CodegenError, OSError) as exc:
        cli.exit(1, f'error: {exc}\n')


if __name__ == '__main__':
    main()
