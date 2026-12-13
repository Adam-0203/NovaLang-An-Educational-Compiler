"""Pure Graphviz DOT builders for NovaLang AST and three-address IR CFG."""
from dataclasses import fields, is_dataclass
import json

from novalang.optimizer import blocks


def _quote(value):
    return json.dumps(str(value), ensure_ascii=False)


def ast_to_dot(root):
    """Return a directed DOT tree for any NovaLang dataclass AST."""
    nodes, edges = [], []
    counter = 0

    def visit(value, parent=None, edge_label=None):
        nonlocal counter
        current = f'n{counter}'
        counter += 1
        if is_dataclass(value):
            title = type(value).__name__
            nodes.append(f'{current} [label={_quote(title)}, shape=box, style="rounded,filled", fillcolor="#dbeafe"];')
            if parent is not None:
                edges.append(f'{parent} -> {current} [label={_quote(edge_label or "")}];')
            for field in fields(value):
                child = getattr(value, field.name)
                if isinstance(child, (list, tuple)):
                    for i, item in enumerate(child):
                        visit(item, current, f'{field.name}[{i}]')
                elif child is not None:
                    visit(child, current, field.name)
        else:
            nodes.append(f'{current} [label={_quote(repr(value))}, shape=ellipse, style=filled, fillcolor="#f1f5f9"];')
            if parent is not None:
                edges.append(f'{parent} -> {current} [label={_quote(edge_label or "")}];')

    visit(root)
    return 'digraph AST { rankdir=TB; graph [bgcolor="transparent", nodesep=0.35, ranksep=0.6]; node [fontname="Helvetica", fontsize=10]; edge [fontname="Helvetica", fontsize=9];\n' + '\n'.join(nodes + edges) + '\n}'


def _cfg_function(fn, index):
    chunks = blocks(fn.instructions)
    if not chunks:
        return [], [], []
    prefix = f'f{index}_'
    names = [prefix + f'b{i}' for i in range(len(chunks))]
    labels = {}
    for i, chunk in enumerate(chunks):
        for ins in chunk:
            if ins.op == 'label':
                labels[ins.args[0]] = i
    nodes, edges = [], []
    for i, chunk in enumerate(chunks):
        body = '\\l'.join(str(ins) for ins in chunk) + '\\l'
        label = f'B{i}\\l{body}'
        nodes.append(f'{names[i]} [label={_quote(label)}, shape=box, style="rounded,filled", fillcolor="#e0f2fe"];')
        last = chunk[-1]
        if last.op == 'jump':
            target = labels.get(last.args[0])
            if target is not None:
                edges.append(f'{names[i]} -> {names[target]} [label="jump"];')
        elif last.op == 'branch_false':
            target = labels.get(last.args[1])
            if target is not None:
                edges.append(f'{names[i]} -> {names[target]} [label="false", color="#dc2626"];')
            if i + 1 < len(chunks):
                edges.append(f'{names[i]} -> {names[i+1]} [label="true", color="#15803d"];')
        elif last.op != 'return' and i + 1 < len(chunks):
            edges.append(f'{names[i]} -> {names[i+1]} [label="next"];')
    return nodes, edges, names


def cfg_to_dot(program):
    """Build per-function CFGs; branch targets and fallthroughs come from TAC."""
    lines = ['digraph CFG {', 'rankdir=TB;', 'graph [bgcolor="transparent", compound=true];',
             'node [fontname="Courier", fontsize=10];', 'edge [fontname="Helvetica", fontsize=9];']
    for index, fn in enumerate(program.functions):
        nodes, edges, _ = _cfg_function(fn, index)
        lines.append(f'subgraph cluster_{index} {{')
        lines.append(f'label={_quote("function " + fn.name)}; style=rounded; color="#94a3b8";')
        lines.extend(nodes)
        lines.extend(edges)
        lines.append('}')
    lines.append('}')
    return '\n'.join(lines)
