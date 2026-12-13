# NovaLang

### An optimizing educational compiler with an interactive Compiler Explorer

NovaLang is a small, statically typed programming language and a compiler written in **Python**. It implements a compiler pipeline from source code to **three-address intermediate representation (IR)**, applies configurable optimization passes, generates **C11**, and uses **GCC** to produce native executables.

An accompanying **Streamlit Compiler Explorer** helps inspect the compilation process, including source code, syntax structures, IR, control-flow graphs, generated C, and execution results.

> **Project status:** Educational / experimental. The most recent local regression run reported **129 tests passing**. NovaLang is not intended for running untrusted programs as a public code-execution service.

## Highlights

- **Lexer:** tokens with source positions and lexical error reporting.
- **Parser:** recursive-descent parsing with precedence and associativity, producing an abstract syntax tree (AST).
- **Semantic analysis:** declaration and scope checking, function-call validation, and type checking.
- **IR:** three-address instructions, temporaries, variable slots, labels, and branches.
- **Three optimization levels:** `-O0`, `-O1`, and `-O2`.
- **Advanced optimization:** control-flow analysis, unreachable-block removal, constant-branch simplification, liveness-based dead-store elimination, redundant-jump removal, and unused-label elimination.
- **Checked integer arithmetic:** signed 64-bit arithmetic with runtime checks for overflow and division by zero.
- **C11 backend:** emits C and compiles to native executables using GCC.
- **Compiler Explorer:** interactive inspection of compiler stages and visualizations.
- **Regression tests:** 129 tests passed in the latest reported local run.

## Compiler architecture

```mermaid
flowchart TD
    A["NovaLang source (.nova)"] --> B["Lexer"]
    B --> C["Parser / AST"]
    C --> D["Semantic analysis"]
    D --> E["Three-address IR"]
    E --> F{"Optimization level"}
    F -->|O0| G["Original IR"]
    F -->|O1| H["Local optimization"]
    F -->|O2| I["CFG-aware optimization"]
    G --> J["C11 code generation"]
    H --> J
    I --> J
    J --> K["GCC"]
    K --> L["Native executable"]
```

NovaLang uses a real intermediate representation and transformation passes rather than simply replacing source-language text with C text.

## Language overview

The currently documented source language supports:

| Construct | Example |
| --- | --- |
| Function | `fn square(x: int) -> int { return x * x; }` |
| Variable declaration | `let x: int = 10;` |
| Assignment | `x = x + 1;` |
| Output | `print(x);` |
| Return | `return 0;` |
| Conditional | `if (x > 0) { ... } else { ... }` |
| Loop | `while (x < 5) { ... }` |
| Function call | `square(5)` |
| Arithmetic | `+`, `-`, `*`, `/`, unary `-` |
| Comparison | `<`, `>`, `<=`, `>=`, `==`, `!=` |

The current declared source type is `int`. Comparisons produce boolean-valued conditions internally; conditionals and loops require suitable conditions. Do not assume that standalone `bool` variables, arrays, strings, or floating-point values are implemented in this repository.

### Example: Hello, arithmetic

Save as `example.nova`:

```text
fn main() -> int {
    let x: int = 10;
    let y: int = 20;
    print(x + y);
    return 0;
}
```

Expected output:

```text
30
```

### Example: Recursion

```text
fn factorial(n: int) -> int {
    if (n <= 1) {
        return 1;
    } else {
        return n * factorial(n - 1);
    }
}

fn main() -> int {
    print(factorial(5));
    return 0;
}
```

Expected output: `120`.

### Example: Loops and branches

```text
fn main() -> int {
    let x: int = 0;
    while (x < 5) {
        if (x == 2) {
            print(100);
        } else {
            print(x);
        }
        x = x + 1;
    }
    return 0;
}
```

Expected output:

```text
0
1
100
3
4
```

## Requirements

- Python **3.10+**
- GCC with C11 support (for native compilation)
- `pytest` (for the test suite)
- Streamlit and the packages in `requirements-explorer.txt` (for the Explorer)

### Setup on Ubuntu / WSL

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip gcc

git clone https://github.com/tarikouabrk1/novalang.git
cd novalang

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pytest
python -m pip install -r requirements-explorer.txt
```

Run the following commands from the repository root. The Python package is imported directly from this directory; an editable package installation is not required for these examples.

## Command-line usage

```bash
# Display tokens
python -m novalang example.nova

# Display the AST
python -m novalang example.nova --ast

# Run semantic checks
python -m novalang example.nova --check

# Display unoptimized IR
python -m novalang example.nova --ir

# Compare optimized IR
python -m novalang example.nova --opt-ir -O0
python -m novalang example.nova --opt-ir -O1
python -m novalang example.nova --opt-ir -O2

# Generate C11 source
python -m novalang example.nova --emit-c output.c -O2

# Compile to a native executable
python -m novalang example.nova --compile program -O2
./program
```

You can also compile generated C manually:

```bash
gcc -std=c11 output.c -o program
./program
```

Use `python -m novalang --help` to inspect the exact options supported by the checked-out version.

## Optimization levels

| Level | Purpose | Main behavior |
| --- | --- | --- |
| **O0** | Baseline | Preserve original IR without optimization |
| **O1** | Local optimization | Constant folding, constant/copy propagation, and local dead-assignment elimination |
| **O2** | CFG-aware optimization | O1 plus reachability, constant-branch simplification, liveness-based dead-store elimination, redundant jump removal, and unreferenced-label elimination |

### Example: O1 vs. O2

For `optimizer_branch.nova`:

```text
fn main() -> int {
    let x: int = 10;
    if (x > 5) {
        print(100);
    } else {
        print(200);
    }
    return 0;
}
```

Compare:

```bash
python -m novalang optimizer_branch.nova --opt-ir -O1
python -m novalang optimizer_branch.nova --opt-ir -O2
```

**Observed O1 output:**

```text
function main():
  if_false 1 goto L1
  print 100
  goto L2
L1:
  print 200
L2:
  return 0
```

**Observed O2 output:**

```text
function main():
  print 100
  return 0
```

For this particular example, O2 reduces the displayed IR from **7 to 2 instructions** (counting labels), a **71.4% reduction in IR size**. This is **not** a claim of a 71.4% runtime speedup.

## Intermediate representation

NovaLang's three-address IR includes:

| Instruction | Meaning |
| --- | --- |
| `const` | Assign an integer constant |
| `copy` | Copy a value |
| `bin` | Binary operation |
| `unary` | Unary operation |
| `call` | Function invocation |
| `label` | Control-flow target |
| `jump` | Unconditional jump |
| `branch_false` | Conditional jump |
| `print` | Output a value |
| `return` | Return from a function |

Distinct variable slots support shadowing; temporaries make evaluation order explicit.

## Arithmetic semantics and optimization correctness

NovaLang uses **signed 64-bit integer semantics**. Its C backend includes checked arithmetic helpers for operations that can overflow, as well as division-by-zero handling. The compiler also handles the minimum signed 64-bit integer boundary.

The optimizer is deliberately conservative: operations that may trap, and calls that may have side effects, are not removed merely because their return values appear unused.

For example, a dead assignment containing a potentially overflowing multiplication must not silently disappear if the unoptimized program would report a runtime error.

The test suite includes optimization-equivalence and boundary-value checks. Passing tests increases confidence, but does not constitute a formal proof of compiler correctness.

## Interactive Compiler Explorer

Start the local Streamlit application:

```bash
python -m streamlit run app.py
```

Open the address Streamlit displays (commonly `http://localhost:8501`).

The Explorer is designed to make compiler internals inspectable:

- Source editing and analysis
- Tokens with positions
- AST and AST graph
- Original IR and control-flow graph
- Optimized IR and optimized CFG
- Optimization statistics
- Generated C
- Compiled execution results

> **Security:** Use the execution feature only with trusted, local source programs. A timeout is not a sandbox. Do **not** expose unrestricted compilation/execution to public users without robust process and filesystem isolation.

### Screenshots

Add screenshots captured from the actual running application, for example under `docs/images/`, then reference them here:

```markdown
![NovaLang Compiler Explorer](docs/images/compiler-explorer.png)
```

The screenshot is intentionally not embedded yet because no verified repository image path has been provided.

## Testing

Run the complete suite:

```bash
python -m pytest -q
```

**Latest reported local result:**

```text
129 passed in 41.95s
```

The tests cover lexical and syntactic analysis, semantic validation, IR, code generation, integer boundaries, optimizer behavior, optimization equivalence, and visualization.

Before releasing a change, run the tests again and compile a representative `.nova` example at each optimization level.

## Repository structure

```text
novalang/
├── novalang/
│   ├── __init__.py
│   ├── __main__.py              # CLI
│   ├── lexer.py                 # Tokenizer
│   ├── parser.py                # Recursive-descent parser
│   ├── ast_nodes.py             # AST definitions
│   ├── semantic.py              # Semantic checks
│   ├── int64.py                 # Integer boundaries / semantics
│   ├── ir.py                    # Three-address IR
│   ├── optimizer.py             # O1 local optimizer
│   ├── advanced_optimizer.py    # O2 CFG-aware optimizer
│   ├── pipeline.py              # Compiler pipeline helpers
│   └── codegen.py               # C11 backend
├── tests/                       # Automated tests
├── app.py                       # Streamlit application
├── explorer.py                  # Explorer integration
├── visualization.py             # AST / CFG visualization
├── example.nova                 # Sample program
├── optimizer_branch.nova        # Optimization demonstration
├── optimizer_control_flow.nova  # Control-flow demonstration
├── boundary_valid.nova          # Integer boundary example
├── overflow_test.nova           # Runtime arithmetic example
├── requirements-explorer.txt
├── .gitignore
└── README.md
```

This reflects the most recently shared staged-file listing. Update the tree if you reorganize the examples into a separate directory.

## Known limitations

NovaLang is an educational language and compiler, not a production-ready toolchain.

- The documented source type system centers on `int` and boolean-valued conditions.
- Arrays, strings, floating-point types, and general-purpose boolean declarations/operators are not established as supported in the current repository.
- Optimization statistics describe IR instruction counts, not measured execution speed.
- The Streamlit execution feature is not a secure sandbox for arbitrary public submissions.
- The project has regression tests but no formal correctness proof.

## Potential future work

- Expanded source-language types and data structures
- More sophisticated global data-flow optimizations
- Improved diagnostics and source-location reporting
- Benchmarks comparing O0, O1, and O2
- Continuous integration for automated tests
- A more polished Compiler Explorer with side-by-side optimization views
- Language specification and documented grammar

## Educational objectives

NovaLang demonstrates how a compiler can:

1. Turn source text into tokens and an AST.
2. Enforce semantic rules before code generation.
3. Lower structured constructs into three-address IR.
4. Build and analyze control-flow graphs.
5. Apply local and CFG-aware optimization passes.
6. Preserve important runtime behavior while optimizing.
7. Generate C11 and compile native executables with GCC.
8. Validate transformations with automated regression tests.

## Contributing

Issues and focused pull requests are welcome. Please include a minimal `.nova` reproduction for compiler bugs and add regression tests for behavior changes. Run `python -m pytest -q` before submitting a change.

## License

**No license has been selected yet.** Until a license is added, standard copyright restrictions apply. If you want others to reuse or modify NovaLang, add a `LICENSE` file and update this section to name the chosen license.
